const { spawn } = require('node:child_process');
const { once } = require('node:events');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { randomUUID } = require('node:crypto');
const { chromium } = require('playwright');

module.exports = async function setup(t, enableSync = true, serverEnv = {}) {
  const key = enableSync ? randomUUID() : '';
  const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'handover-'));
  const server = spawn(process.env.PYTHON || 'python3', ['server.py'], {
    cwd: path.join(__dirname, '..'),
    env: { ...process.env, ...serverEnv, HANDOVER_KEY: key, HANDOVER_DB: path.join(temp, 'db.sqlite'),
      HANDOVER_HOST: '127.0.0.1', HANDOVER_PORT: '0' },
    stdio: ['ignore', 'pipe', 'inherit'],
  });
  t.after(async () => {
    if (server.kill()) await once(server, 'exit');
    fs.rmSync(temp, { recursive: true, force: true });
  });
  const [line] = await Promise.race([
    once(server.stdout, 'data'),
    once(server, 'exit').then(() => { throw new Error('Test server failed to start.'); }),
  ]);
  const origin = line.toString().match(/http:\/\/127\.0\.0\.1:\d+/)[0];
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH });
  t.after(() => browser.close());

  return { origin, key, browser };
};
