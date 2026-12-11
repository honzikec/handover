import { appOrigin, DEFAULT_ORIGIN } from './launcher.mjs';

const field = document.querySelector('#url');
const status = document.querySelector('#status');

async function showShortcut() {
  const commands = await chrome.commands.getAll();
  const command = commands.find(item => item.name === 'open-handover');
  document.querySelector('#shortcut').textContent = command?.shortcut || 'Unassigned';
}
window.addEventListener('focus', showShortcut);
showShortcut();

document.querySelector('#manage').addEventListener('click', async () => {
  const scheme = navigator.userAgent.includes('Edg/') ? 'edge' : 'chrome';
  const url = scheme + '://extensions/shortcuts';
  try {
    await chrome.tabs.create({ url });
  } catch {
    status.textContent = 'Open ' + url + ' in your browser.';
  }
});

document.querySelector('form').addEventListener('submit', async event => {
  event.preventDefault();
  status.className = 'error';
  let origin;
  try {
    origin = appOrigin(field.value.trim());
  } catch {
    status.textContent = 'Use an HTTPS site or a local server address without a path or credentials.';
    field.focus();
    return;
  }

  try {
    await chrome.storage.local.set({ origin });
    field.value = origin + '/';
    const opened = await chrome.runtime.sendMessage('launch');
    if (!opened) throw new Error();
    status.className = '';
    status.textContent = 'Address saved.';
  } catch {
    status.textContent = 'Couldn’t launch Handover. Reload this page and try again.';
  }
});

const { origin } = await chrome.storage.local.get({ origin: DEFAULT_ORIGIN });
field.value = origin + '/';
