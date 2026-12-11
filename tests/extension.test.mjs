import test from 'node:test';
import assert from 'node:assert/strict';
import { appOrigin, DEFAULT_ORIGIN, createLauncher } from '../extension/launcher.mjs';

test('allow secure or local app addresses and reject credentials, keys and paths', () => {
  assert.equal(appOrigin('https://notes.example.com/?widget=1'), 'https://notes.example.com');
  assert.equal(appOrigin('http://localhost:8765/'), 'http://localhost:8765');
  assert.equal(appOrigin('http://[::1]:8765/'), 'http://[::1]:8765');
  for (const url of [
    'http://notes.example.com', 'http://localhost.example.com', 'javascript:alert(1)',
    'data:text/html,test', 'https://a:b@notes.example.com', 'https://notes.example.com/#token',
    'https://notes.example.com/?key=abc', 'https://notes.example.com/path',
  ]) assert.throws(() => appOrigin(url), url);
});

function mockBrowser() {
  const local = {};
  const session = {};
  const open = new Map();
  let nextId = 1;
  return {
    local, open,
    storage: {
      local: { get: async defaults => ({ ...defaults, ...local }) },
      session: {
        get: async () => ({ ...session }),
        set: async value => Object.assign(session, value),
      },
    },
    windows: {
      async get(id) {
        if (!open.has(id)) throw new Error('No such window');
        return open.get(id);
      },
      async update(id, values) { Object.assign(open.get(id), values); },
      async create(values) {
        const widget = { id: nextId++, ...values };
        open.set(widget.id, widget);
        return widget;
      },
    },
  };
}

test('repeated triggers, worker suspension and minimizing preserve the original popup', async () => {
  const browser = mockBrowser();
  const launch = createLauncher(browser);
  await Promise.all([launch(), launch(), launch()]);
  const popup = browser.open.get(1);
  assert.equal(popup.url, DEFAULT_ORIGIN + '/?widget=1');
  assert.equal(popup.type, 'popup');
  popup.state = 'minimized';
  popup.focused = false;
  await createLauncher(browser)();
  assert.equal(browser.open.size, 1);
  assert.equal(popup.state, 'normal');
  assert.equal(popup.focused, true);
});

test('closing a popup or switching to the shared server allows a new window', async () => {
  const browser = mockBrowser();
  const launch = createLauncher(browser);
  await launch();
  browser.open.clear();
  await launch();
  assert.equal(browser.open.get(2).url, DEFAULT_ORIGIN + '/?widget=1');
  browser.local.origin = 'https://notes.example.com';
  await launch();
  assert.equal(browser.open.get(3).url, 'https://notes.example.com/?widget=1');
});
