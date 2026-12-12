const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const setup = require('./browser.cjs');

const waitStatus = (page, state) => page.waitForSelector('#status[data-state="' + state + '"]');
const latest = (page, text) => page.waitForFunction(text =>
  document.querySelector('#last .content')?.textContent === text, text);

async function widget(page) {
  await page.click('#shortcuts');
  const opening = page.waitForEvent('popup');
  await page.click('#popup');
  const popup = await opening;
  await popup.waitForSelector('#draft');
  return popup;
}

test('capture, resume, history, offline restart, backups and quick launch', { timeout: 120000 }, async t => {
  const { origin, browser } = await setup(t, false);
  const errors = [];
  const page = await browser.newPage({ viewport: { width: 560, height: 610 } });
  page.on('pageerror', error => errors.push(error.message));
  page.setDefaultTimeout(9000);
  await page.goto(origin);
  await page.evaluate(async () => { await navigator.serviceWorker.ready; });
  await page.waitForFunction(() => !!navigator.serviceWorker.controller);
  assert.equal(await page.evaluate(() => document.activeElement.id), 'draft');
  await page.keyboard.press('Meta+Enter');
  assert.equal(await page.isVisible('#empty'), true);
  await page.fill('#draft', 'Vrátit se k faktuře');
  await page.keyboard.press('Control+Shift+Enter');
  await page.keyboard.insertText('Check <script> tags & spaces  ');
  const original = 'Vrátit se k faktuře\nNext: Check <script> tags & spaces  ';
  assert.equal(await page.inputValue('#draft'), original);

  await page.context().setOffline(true);
  await page.reload();
  await page.waitForFunction(() => document.querySelector('#draft').value.length > 0);
  assert.equal(await page.inputValue('#draft'), original);
  await page.keyboard.press('Meta+Enter');
  await latest(page, original);
  assert.equal(await page.locator('#last script').count(), 0);
  await page.reload();
  await latest(page, original);
  assert.equal(await page.inputValue('#draft'), '');
  await page.context().setOffline(false);
  await page.click('#last .resume');
  assert.equal(await page.inputValue('#draft'), original);
  await page.fill('#draft', 'Another note');
  await page.click('#save');
  await latest(page, 'Another note');

  await page.keyboard.press('Control+k');
  await page.fill('#query', 'FAKTUŘE');
  assert.deepEqual(await page.locator('#notes .content').allTextContents(), [original]);
  await page.fill('#query', '');
  await page.locator('#notes .delete').first().click();
  await page.click('#confirm-modal [value=cancel]');
  assert.equal(await page.locator('#notes article').count(), 2);
  await page.locator('#notes .delete').first().click();
  await page.click('#confirm');
  await latest(page, original);
  await page.keyboard.press('Escape');
  await page.click('#settings');
  const download = page.waitForEvent('download');
  await page.click('#export');
  const path = await (await download).path();
  const data = JSON.parse(await fs.readFile(path, 'utf8'));
  assert.equal(data.length, 1);
  assert.equal(data[0].text, original);
  await page.setInputFiles('#file', path);
  await page.waitForSelector('#backup-status:not([hidden])');
  assert.match(await page.textContent('#backup-status'), /^0 new/);
  await page.check('#auto-close');
  await page.click('#settings-modal .close');

  const popup = await widget(page);
  await latest(popup, original);
  await popup.fill('#draft', 'From popup');
  const closing = popup.waitForEvent('close');
  await popup.keyboard.down('Control');
  await popup.keyboard.down('Enter');
  await closing;
  await latest(page, 'From popup');
  assert.equal(await page.inputValue('#draft'), '');
  const other = await widget(page);
  await latest(other, 'From popup');
  await other.fill('#draft', 'unfinished');
  const dismissed = other.waitForEvent('close');
  await other.keyboard.down('Escape');
  await dismissed;
  await page.waitForFunction(() => document.querySelector('#draft').value === 'unfinished');
  assert.deepEqual(errors, []);
});

test('two devices sync through Settings and keep drafts private', { timeout: 120000 }, async t => {
  const { origin, browser, key } = await setup(t);
  const mac = await browser.newPage({ viewport: { width: 1100, height: 820 } });
  const pc = await browser.newPage({ viewport: { width: 560, height: 610 } });
  for (const [page, name] of [[mac, 'Mac'], [pc, 'Windows PC']]) {
    page.setDefaultTimeout(12000);
    await page.goto(origin);
    await waitStatus(page, 'available');
    await page.click('#status');
    await page.fill('#device-name', name);
    await page.fill('#key', key);
    await page.click('#pair button');
    await waitStatus(page, 'synced');
    await page.keyboard.press('Escape');
  }
  await mac.fill('#draft', 'Pending draft');
  await pc.fill('#draft', 'Handover from Windows');
  const uploaded = pc.waitForResponse(response => response.url().endsWith('/api/sync') &&
    response.request().postDataJSON().changes.length > 0);
  await pc.keyboard.press('Control+Enter');
  assert.equal((await uploaded).status(), 200);
  await mac.click('#status');
  await mac.click('#refresh');
  await latest(mac, 'Handover from Windows');
  assert.equal(await mac.textContent('#last .device'), 'Windows PC');
  assert.equal(await mac.inputValue('#draft'), 'Pending draft');
  assert.equal(await pc.inputValue('#draft'), '');
  await mac.click('#disconnect');
  await mac.click('#confirm');
  await waitStatus(mac, 'available');
  assert.equal(await mac.textContent('#last .content'), 'Handover from Windows');
});

test('Windows widget dismisses to the tray and keeps the editor alive', { timeout: 90000 }, async t => {
  const { browser, origin } = await setup(t, false);
  const win = await browser.newPage({ viewport: { width: 560, height: 665 } });
  win.setDefaultTimeout(13000);
  await win.addInitScript(() => {
    window.desktopMessages = [];
    window.chrome ??= {};
    window.chrome.webview = { postMessage: value => window.desktopMessages.push(value) };
  });
  await win.goto(origin + '/?widget=1&desktop=windows');
  await win.waitForSelector('#draft');
  await win.click('#shortcuts');
  assert.equal(await win.isVisible('#desktop-launcher'), true);
  assert.equal(await win.isVisible('#browser-launcher'), false);
  await win.keyboard.press('Escape');
  await win.click('#settings');
  await win.check('#auto-close');
  await win.click('#settings-modal .close');
  assert.deepEqual(await win.evaluate(() => window.desktopMessages), []);

  await win.fill('#draft', 'Draft left on PC');
  await win.keyboard.press('Escape');
  assert.equal(await win.inputValue('#draft'), 'Draft left on PC');
  await win.keyboard.press('Control+Enter');
  await latest(win, 'Draft left on PC');
  assert.deepEqual(await win.evaluate(() => window.desktopMessages), ['hide', 'hide']);
  await win.fill('#draft', 'Reused after saving');
  await win.click('#save');
  await latest(win, 'Reused after saving');
  assert.deepEqual(await win.evaluate(() => window.desktopMessages), ['hide', 'hide', 'hide']);
});

test('Mac widget receives new voice notes after an acknowledged retry and a failed clip', { timeout: 90000 }, async t => {
  const { createHash, randomUUID } = require('node:crypto');
  const { createServer } = require('node:http');
  const worker = createServer(async (req, res) => {
    const chunks = [];
    for await (const chunk of req) chunks.push(chunk);
    const text = Buffer.concat(chunks).toString();
    res.writeHead(text === 'broken' ? 422 : 200, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify({ text }));
  });
  await new Promise(resolve => worker.listen(0, '127.0.0.1', resolve));
  t.after(() => new Promise(resolve => worker.close(resolve)));
  const phoneKey = randomUUID();
  const { origin, browser, key } = await setup(t, true, {
    HANDOVER_VOICE_KEY_SHA256: createHash('sha256').update(phoneKey).digest('hex'),
    HANDOVER_VOICE_URL: 'http://127.0.0.1:' + worker.address().port + '/transcribe',
  });
  const mac = await browser.newPage({ viewport: { width: 560, height: 630 } });
  mac.setDefaultTimeout(13000);
  await mac.goto(origin + '/?widget=1&desktop=mac');
  await waitStatus(mac, 'available');
  await mac.click('#status');
  await mac.fill('#key', key);
  await mac.click('#pair button');
  await waitStatus(mac, 'synced');
  await mac.keyboard.press('Escape');
  await mac.fill('#draft', 'Draft on the Mac');

  async function send(index, body, expected = 200) {
    const response = await fetch(origin + '/api/voice', {
      method: 'POST', body,
      headers: { Authorization: 'Bearer ' + phoneKey, 'Content-Type': 'application/octet-stream',
        'X-Handover-Recording': 'Handover-20261212-12000' + index + '-500-+0100.m4a' },
    });
    assert.equal(response.status, expected);
    assert.equal((await response.text()) === 'saved', expected === 200);
  }
  await send(1, 'First recording');
  await mac.evaluate(() => window.dispatchEvent(new Event('focus')));
  await latest(mac, 'First recording');
  await send(1, 'First recording');
  await send(2, 'broken', 502);
  await send(3, 'Nová nahrávka');
  await mac.evaluate(() => window.dispatchEvent(new Event('focus')));
  await latest(mac, 'Nová nahrávka');
  assert.equal(await mac.textContent('#last .device'), 'iPhone Voice');
  assert.equal(await mac.inputValue('#draft'), 'Draft on the Mac');
  await mac.keyboard.press('Control+k');
  await mac.waitForSelector('#notes .content');
  assert.deepEqual(await mac.locator('#notes .content').allTextContents(), ['Nová nahrávka', 'First recording']);
});
