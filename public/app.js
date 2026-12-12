import { Store } from './store.js';

const $ = selector => document.querySelector(selector);
const store = new Store();
const draft = $('#draft');
const settings = $('#settings-modal');
const shortcuts = $('#shortcuts-modal');
const historyPanel = $('#history-modal');
const defaultName = /Mac/.test(navigator.platform) ? 'Mac' :
  /Win/.test(navigator.platform) ? 'Windows PC' :
  /Android/.test(navigator.userAgent) ? 'Android' :
  /iPhone|iPad/.test(navigator.platform) ? navigator.platform : 'This device';
const params = new URLSearchParams(location.search);
const widget = params.get('widget') === '1';
const desktop = widget && params.get('desktop') === 'windows' && !!window.chrome?.webview?.postMessage;
const mac = defaultName === 'Mac';
const DRAFT = 'handover:draft';
const DEVICE = 'handover:device';
const CLOSE = 'handover:close';
const LIMIT = 8000;
let ready = false;
let saving = false;
let notes = [];
let visibleCount = 30;
let toastTimer;
let draftVersion = 0;

document.querySelectorAll('[data-mod]').forEach(node => node.textContent = mac ? '⌘' : 'Ctrl');
$('[data-hotkey]').textContent = mac ? '⌘ Shift 8' : 'Ctrl Shift 8';
$('#origin').textContent = location.origin;
if (desktop) {
  $('#launch-link').firstChild.textContent = 'Keyboard shortcuts ';
  $('#browser-launcher').hidden = true;
  $('#desktop-launcher').hidden = false;
}
$('#next').title = (mac ? '⌘' : 'Ctrl') + ' Shift Enter';

function notice(message = '') {
  $('#notice').textContent = message;
  $('#notice').hidden = !message;
}

function toast(message) {
  const box = $('#toast');
  clearTimeout(toastTimer);
  box.textContent = message;
  box.showPopover?.();
  toastTimer = setTimeout(() => {
    box.hidePopover?.();
    box.textContent = '';
  }, 2100);
}

function preference(name, fallback = '') {
  try { return localStorage.getItem(name) ?? fallback; }
  catch { return fallback; }
}

function persist(name, value) {
  try {
    if (value) localStorage.setItem(name, value);
    else localStorage.removeItem(name);
  } catch {
    notice('Browser storage is full or blocked. Keep this window open and copy your draft before leaving.');
  }
}

function focusDraft() {
  if (!$('dialog[open]')) draft.focus({ preventScroll: true });
}

function updateDraft(persistChange = true) {
  draftVersion++;
  if (persistChange) persist(DRAFT, draft.value);
  const length = [...draft.value].length;
  $('#count').hidden = length < LIMIT - 500;
  $('#count').textContent = length.toLocaleString('en-US') + ' / 8,000';
  $('#count').classList.toggle('excess', length > LIMIT);
  draft.setCustomValidity(length > LIMIT ? 'Shorten this note to 8,000 characters or fewer.' : '');
}

draft.value = preference(DRAFT);
updateDraft(false);
draft.addEventListener('input', () => updateDraft());
window.addEventListener('storage', event => {
  if (event.key === DRAFT && !saving && preference(DRAFT) === (event.newValue ?? '')) {
    draft.value = event.newValue ?? '';
    updateDraft(false);
  }
  if (event.key === DEVICE) $('#device-name').value = preference(DEVICE, defaultName);
  if (event.key === CLOSE) $('#auto-close').checked = preference(CLOSE) === 'yes';
});

function addStep() {
  focusDraft();
  const end = draft.value.length;
  const prefix = end && !draft.value.endsWith('\n') ? '\n' : '';
  if (!/(^|\n)Next: $/.test(draft.value)) {
    draft.setRangeText(prefix + 'Next: ', end, end, 'end');
    updateDraft();
  }
  draft.setSelectionRange(draft.value.length, draft.value.length);
  draft.scrollTop = draft.scrollHeight;
}
$('#next').onclick = addStep;

function dismissWidget() {
  if (desktop) window.chrome.webview.postMessage('hide');
  else window.close();
}

async function save() {
  if (!draft.reportValidity()) return;
  if (!ready) await initialized;
  if (saving) return;
  const text = draft.value;
  if (!text.trim()) {
    focusDraft();
    toast('Write a note first.');
    return;
  }
  if (!ready) {
    if (!window.isSecureContext) return;
    notice('Local storage is unavailable. Keep a copy of your draft and reload to try again.');
    return;
  }
  saving = true;
  $('#save').disabled = true;
  const version = draftVersion;
  try {
    await store.save(text, preference(DEVICE, defaultName));
    if (version === draftVersion) {
      draft.value = '';
      updateDraft(preference(DRAFT) === text);
    }
    notice();
    $('#last').classList.remove('updated');
    requestAnimationFrame(() => $('#last').classList.add('updated'));
    toast(store.status.connected ? 'Saved on this device' : 'Note saved');
    focusDraft();
    if (widget && preference(CLOSE) === 'yes') {
      if (store.status.connected) {
        await Promise.race([store.sync(), new Promise(resolve => setTimeout(resolve, 1200))]);
      }
      // Never dismiss a new draft typed while a slow server is responding.
      if (!draft.value && !$('dialog[open]')) dismissWidget();
    }
  } catch {
    notice('Couldn’t save your note. Your draft is still here. Check browser storage and try again.');
  } finally {
    saving = false;
    $('#save').disabled = false;
  }
}
$('#composer').onsubmit = event => {
  event.preventDefault();
  save();
};

function confirmAction(title, message, action, danger = false) {
  const dialog = $('#confirm-modal');
  $('#confirm-title').textContent = title;
  $('#confirm-text').textContent = message;
  $('#confirm').textContent = action;
  $('#confirm').classList.toggle('danger', danger);
  dialog.returnValue = '';
  return new Promise(resolve => {
    dialog.addEventListener('close', () => resolve(dialog.returnValue === 'ok'), { once: true });
    dialog.showModal();
  });
}

function relativeTime(stamp) {
  const elapsed = Math.floor((Date.now() - stamp) / 60000);
  if (elapsed < -1) return new Date(stamp).toLocaleString();
  if (elapsed < 1) return 'Just now';
  if (elapsed < 60) return elapsed + ' min ago';
  const date = new Date(stamp);
  const now = new Date();
  const yesterday = new Date();
  yesterday.setDate(now.getDate() - 1);
  const clock = date.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });
  if (now.toDateString() === date.toDateString()) return 'Today, ' + clock;
  if (yesterday.toDateString() === date.toDateString()) return 'Yesterday, ' + clock;
  return date.toLocaleDateString([], {
    day: 'numeric', month: 'short',
    year: date.getFullYear() === now.getFullYear() ? undefined : 'numeric'
  }) + ', ' + clock;
}

function updateOverflow(content) {
  content.nextElementSibling.hidden = content.scrollHeight <= content.clientHeight + 1;
}

// A two-line handover on a monitor may be much longer in the widget.
window.addEventListener('resize', () => {
  document.querySelectorAll('.content.clipped').forEach(updateOverflow);
});

function noteCard(note) {
  const card = $('#note').content.firstElementChild.cloneNode(true);
  const time = card.querySelector('time');
  time.dateTime = new Date(note.createdAt).toISOString();
  time.textContent = relativeTime(note.createdAt);
  time.title = new Date(note.createdAt).toLocaleString();
  card.querySelector('.device').textContent = note.device;
  const content = card.querySelector('.content');
  content.textContent = note.text;
  content.classList.add('clipped');
  const more = card.querySelector('.more');
  requestAnimationFrame(() => updateOverflow(content));
  more.onclick = () => {
    const clipped = content.classList.toggle('clipped');
    more.textContent = clipped ? 'Show more' : 'Show less';
    more.setAttribute('aria-expanded', String(!clipped));
  };
  card.querySelector('.copy').onclick = async () => {
    try {
      await navigator.clipboard.writeText(note.text);
      toast('Note copied');
    } catch {
      content.classList.remove('clipped');
      more.hidden = true;
      window.getSelection().selectAllChildren(content);
      toast('Text selected. Press ' + (mac ? '⌘ C' : 'Ctrl C') + ' to copy.');
    }
  };
  card.querySelector('.resume').onclick = () => {
    if (historyPanel.open) historyPanel.close();
    // Append rather than discarding an unfinished draft.
    const start = draft.value.length;
    const value = (start ? '\n' : '') + note.text;
    draft.setRangeText(value, start, start, 'end');
    updateDraft();
    draft.focus();
    draft.scrollTop = draft.scrollHeight;
    draft.scrollIntoView({ block: 'nearest' });
  };
  card.querySelector('.delete').onclick = async () => {
    if (!await confirmAction('Delete this note?', 'The note will also be removed from synced devices. This can’t be undone.', 'Delete note', true)) return;
    try {
      await store.remove(note.id);
      toast('Note deleted');
    } catch {
      toast('Couldn’t delete this note. Try again.');
    }
  };
  return card;
}

function renderHistory() {
  const query = $('#query').value.trim().toLocaleLowerCase();
  const results = notes.filter(note =>
    !query || (note.text + '\n' + note.device).toLocaleLowerCase().includes(query));
  const rows = results.slice(0, visibleCount).map(noteCard);
  if (!rows.length) {
    const message = document.createElement('p');
    message.className = 'no-results';
    message.textContent = notes.length ? 'No matching notes.' : 'Your saved notes will appear here.';
    rows.push(message);
  }
  $('#notes').replaceChildren(...rows);
  $('#older').hidden = results.length <= visibleCount;
}

async function renderNotes() {
  try {
    const latest = notes[0];
    notes = await store.list();
    $('#empty').hidden = !!notes.length;
    $('#last').hidden = !notes.length;
    if (latest?.id !== notes[0]?.id) {
      $('#last').replaceChildren(...(notes.length ? [noteCard(notes[0])] : []));
    }
    if (historyPanel.open) renderHistory();
  } catch {
    notice('Couldn’t load your notes. Reload this page to try again.');
  }
}

function showHistory() {
  $('#query').value = '';
  visibleCount = 30;
  historyPanel.showModal();
  renderHistory();
  $('.results').scrollTop = 0;
}
$('#history').onclick = showHistory;
$('#query').oninput = () => {
  visibleCount = 30;
  renderHistory();
  $('.results').scrollTop = 0;
};
$('#older').onclick = () => {
  visibleCount += 30;
  renderHistory();
};
setInterval(() => {
  document.querySelectorAll('time').forEach(time => {
    time.textContent = relativeTime(Date.parse(time.dateTime));
  });
}, 30000);

function renderStatus() {
  const { state, connected, pending, message } = store.status;
  const labels = {
    local: 'Local only', available: 'Set up sync', syncing: 'Syncing…',
    synced: 'Synced', offline: 'Offline', unauthorized: 'Check key', error: 'Sync error',
  };
  const button = $('#status');
  button.dataset.state = state;
  button.classList.toggle('warn', ['offline', 'error', 'unauthorized'].includes(state));
  button.querySelector('span').textContent = labels[state];
  button.querySelector('use').setAttribute('href', '/icons/ui.svg#' + (state === 'local' ? 'local' : 'cloud'));
  button.title = message || 'Sync settings';
  button.setAttribute('aria-label', labels[state] + '. Sync settings');
  const detail = {
    local: 'Notes are stored only in this browser. Sync is off on this server.',
    available: 'This server supports sync. Connect your Mac and PC using the same key.',
    syncing: 'Syncing with ' + location.host + '…',
    synced: 'Your saved notes are synced with ' + location.host + '. Drafts stay on this device.',
  };
  $('#sync-info').textContent = (message || detail[state] || labels[state]) +
    (pending ? ' ' + pending + (pending === 1 ? ' change' : ' changes') + ' waiting to sync.' : '');
  $('#pair').hidden = !['available', 'unauthorized'].includes(state);
  $('#paired').hidden = !connected;
  $('#setup').hidden = connected;
  $('#refresh').disabled = state === 'syncing';
}

function showSettings() {
  $('#pair-error').hidden = $('#backup-status').hidden = true;
  $('#device-name').value = preference(DEVICE, defaultName);
  $('#auto-close').checked = preference(CLOSE) === 'yes';
  settings.showModal();
  settings.querySelector('.modal-body').scrollTop = 0;
  if (!store.status.connected && ready) store.sync();
}
$('#settings').onclick = $('#status').onclick = showSettings;
$('#device-name').oninput = event => persist(DEVICE, event.target.value.trim() || defaultName);
$('#device-name').onblur = event => event.target.value = preference(DEVICE, defaultName);
$('#auto-close').onchange = event => persist(CLOSE, event.target.checked ? 'yes' : '');
$('#pair').onsubmit = async event => {
  event.preventDefault();
  const button = $('#pair button');
  button.disabled = true;
  $('#pair-error').hidden = true;
  try {
    await store.connect($('#key').value);
    $('#key').value = '';
    toast('Sync connected');
  } catch (error) {
    $('#pair-error').textContent = error.message;
    $('#pair-error').hidden = false;
  } finally {
    button.disabled = false;
  }
};
settings.addEventListener('close', () => $('#key').value = '');
$('#refresh').onclick = async () => {
  const status = await store.sync();
  toast(status.state === 'synced' ? 'Up to date' : status.message || 'Sync pending');
};
$('#disconnect').onclick = async () => {
  if (!await confirmAction('Disconnect this device?', 'Your notes stay in this browser and on the server. Changes will sync again when you reconnect.', 'Disconnect')) return;
  try {
    await store.disconnect();
    toast('Disconnected');
  } catch { toast('Couldn’t disconnect. Try again.'); }
};

$('#export').onclick = async () => {
  try {
    const data = await store.list();
    const file = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
    const link = document.createElement('a');
    link.href = URL.createObjectURL(file);
    link.download = 'handover-' + new Date().toISOString().slice(0, 10) + '.json';
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 30000);
  } catch { toast('Couldn’t export your notes. Try again.'); }
};
$('#import').onclick = () => $('#file').click();
$('#file').onchange = async event => {
  const file = event.target.files[0];
  const result = $('#backup-status');
  if (!file) return;
  try {
    const count = await store.importNotes(JSON.parse(await file.text()));
    result.textContent = count + (count === 1 ? ' new note imported.' : ' new notes imported.');
  } catch {
    result.textContent = 'Couldn’t import this file. Choose a valid Handover JSON backup.';
  } finally {
    event.target.value = '';
    result.hidden = false;
  }
};

function showShortcuts() {
  if (settings.open) settings.close();
  $('#blocked').hidden = true;
  $('#popup').closest('section').hidden = widget;
  shortcuts.showModal();
  shortcuts.querySelector('.modal-body').scrollTop = 0;
}
$('#launch-link').onclick = $('#shortcuts').onclick = showShortcuts;
let popup;
$('#popup').onclick = () => {
  if (!popup || popup.closed) {
    popup = window.open('/?widget=1', 'handover-widget', 'popup,width=560,height=665');
  }
  if (popup) {
    shortcuts.close();
    popup.focus();
  } else $('#blocked').hidden = false;
};

document.querySelectorAll('dialog').forEach(dialog => {
  dialog.querySelector('.close')?.addEventListener('click', () => dialog.close());
  dialog.addEventListener('click', event => {
    if (event.target !== dialog) return;
    const rect = dialog.getBoundingClientRect();
    if (event.clientX < rect.left || event.clientX > rect.right ||
        event.clientY < rect.top || event.clientY > rect.bottom) dialog.close();
  });
  dialog.addEventListener('close', focusDraft);
});

document.addEventListener('keydown', event => {
  if (event.isComposing || event.altKey || $('dialog[open]')) return;
  if (event.metaKey || event.ctrlKey) {
    if (event.key === 'Enter') {
      event.preventDefault();
      if (!event.repeat) event.shiftKey ? addStep() : save();
    } else if (event.key.toLowerCase() === 'k') {
      event.preventDefault();
      showHistory();
    }
  } else if (event.key === 'Escape' && widget) {
    dismissWidget();
  }
});
window.addEventListener('focus', () => {
  if (widget && !window.getSelection().toString()) focusDraft();
});

store.addEventListener('change', renderNotes);
store.addEventListener('status', renderStatus);
renderStatus();
async function initialize() {
  if (!window.isSecureContext) {
    notice('Open Handover over HTTPS or on localhost to save notes.');
    return;
  }
  try {
    await store.open();
    ready = true;
    await renderNotes();
  } catch {
    notice('Allow site storage in this browser to save notes. Copy any unsaved text before reloading.');
  }
  if ('serviceWorker' in navigator) {
    navigator.serviceWorker.register('/sw.js').catch(() => {
      notice('Offline launch isn’t available in this browser. Keep this window open to use it offline.');
    });
  }
}
const initialized = initialize();
