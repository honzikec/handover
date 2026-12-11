// Optional integration test. Run with Node 20+, Playwright, Chromium and Python 3.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const { randomUUID } = require('node:crypto');
const setup = require('./browser.cjs');

test('durable storage and sync between browser profiles', { timeout: 180000 }, async t => {
  const { origin, key, browser } = await setup(t);

  async function tab(context) {
    const page = await context.newPage();
    await page.route('**/fixture', route =>
      route.fulfill({ contentType: 'text/html', body: '<!doctype html><title>Store test</title>' }));
    await page.goto(origin + '/fixture');
    await page.evaluate(async () => {
      const { Store } = await import('/store.js');
      window.store = new Store();
      window.updates = 0;
      store.addEventListener('change', () => window.updates++);
      await store.open();
    });
    return page;
  }
  const sync = page => page.evaluate(() => store.sync());
  const list = page => page.evaluate(() => store.list());
  const mac = await browser.newContext();
  const pc = await browser.newContext();
  const a = await tab(mac);
  const b = await tab(pc);
  await a.waitForFunction(() => store.status.state === 'available');
  const original = await a.evaluate(() => store.save('  Příště… 🧠\n   Try this  ', 'Mac'));
  await assert.rejects(a.evaluate(() => store.connect('x'.repeat(28))), /sync key/);
  assert.equal((await sync(a)).connected, false);
  await b.evaluate(key => store.connect(key), key);
  await sync(b);
  assert.deepEqual(await list(b), []);

  // Validate atomically, deduplicate, then upload and pull more than two pages.
  const backup = Array.from({ length: 106 }, (_, i) => ({
    ...original, id: randomUUID(), text: 'Example ' + i, createdAt: 1000 + i,
  }));
  await assert.rejects(a.evaluate(rows => store.importNotes([...rows, {}]), backup), /Invalid/);
  assert.deepEqual(await list(a), [original]);
  assert.equal(await a.evaluate(rows => store.importNotes([...rows, ...rows]), backup), 106);
  await a.evaluate(key => store.connect(key), key);
  assert.equal((await sync(a)).state, 'synced');
  assert.equal((await sync(b)).state, 'synced');
  assert.deepEqual(await list(b), [original, ...backup.toReversed()]);

  // A local commit survives reload while offline. The other profile can delete
  // an older note in that interval, and importing its old backup cannot revive it.
  await mac.setOffline(true);
  const offline = await a.evaluate(() => store.save('Not lost', 'Mac'));
  assert.equal((await sync(a)).pending, 1);
  assert.equal((await sync(a)).state, 'offline');
  await a.close();
  await b.evaluate(id => store.remove(id), original.id);
  await sync(b);
  await mac.setOffline(false);
  const resumed = await tab(mac);
  await sync(resumed);
  await sync(b);
  assert.deepEqual(await list(b), [offline, ...backup.toReversed()]);
  assert.equal(await resumed.evaluate(row => store.importNotes([row]), original), 0);

  // Hold a creation response until after a deletion commits in the same store.
  let release;
  const held = new Promise(resolve => { release = resolve; });
  let received;
  const waiting = new Promise(resolve => { received = resolve; });
  await resumed.route('**/api/sync', async route => {
    const result = await route.fetch();
    if (route.request().postDataJSON().changes.some(row => row.text === 'Transient')) {
      received();
      await held;
    }
    await route.fulfill({ response: result });
  });
  const transient = await resumed.evaluate(() => store.save('Transient', 'Mac'));
  await waiting;
  await resumed.evaluate(id => store.remove(id), transient.id);
  release();
  await sync(resumed);
  await sync(b);
  assert.deepEqual(await list(b), [offline, ...backup.toReversed()]);

  const other = await tab(mac);
  await resumed.evaluate(() => store.save('Two tabs', 'Mac'));
  await other.waitForFunction(() => window.updates > 0);
  await Promise.all([sync(resumed), sync(other)]);
  await sync(b);
  assert.deepEqual(await list(b), await list(other));
  await other.evaluate(() => store.disconnect());
  await resumed.waitForFunction(() => !store.status.connected);
  await resumed.evaluate(() => store.save('Private again', 'Mac'));
  await sync(b);
  assert.equal((await list(b))[0].text, 'Two tabs');
});
