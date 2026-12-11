// Notes are immutable. The only possible change to a saved UUID is a permanent
// tombstone. An indexed flag on that same row is our durable upload queue.
const PAGE = 50;
const UUID = /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/;

function validString(value, limit) {
  return typeof value === 'string' && value.trim() && value.length <= limit * 2 &&
    [...value].length <= limit && !/[\ud800-\udfff]/u.test(value);
}

function note(row) {
  const { id, text, device, createdAt, deleted = false } = row ?? {};
  if (typeof id !== 'string' || !UUID.test(id) || !validString(device, 64) ||
      typeof deleted !== 'boolean' || !(deleted ? text === '' : validString(text, 8000)) ||
      !Number.isSafeInteger(createdAt) || createdAt < 1 || createdAt > 8640000000000000) {
    throw new Error('Invalid Handover note. Check the file and try again.');
  }
  return { id, text, device, createdAt, deleted };
}

function request(req) {
  return new Promise((resolve, reject) => {
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

function syncError(state, message) {
  return Object.assign(new Error(message), { state });
}

async function exchange(key, cursor, changes, signal) {
  if (!isSecureContext) throw syncError('error', 'Open Handover over HTTPS or localhost to sync.');
  const body = JSON.stringify({ cursor, changes });
  let response;
  try {
    response = await fetch('/api/sync', {
      method: 'POST',
      headers: { Authorization: 'Bearer ' + key, 'Content-Type': 'application/json' },
      redirect: 'error', cache: 'no-store', signal, body,
      // Give a small save a chance to arrive even if the popup is closing.
      keepalive: changes.length > 0 && new TextEncoder().encode(body).length < 60000,
    });
  } catch {
    throw syncError('offline', 'Server unreachable. Notes are saved on this device.');
  }
  if (response.status === 401) throw syncError('unauthorized', 'Check your sync key and try again.');
  if (response.status === 409) throw syncError('error', 'Sync history conflicts. Reconnect to check the full history.');
  if (!response.ok) throw syncError('error', 'Sync failed. Check your server and try again.');
  try {
    const data = await response.json();
    if (!Number.isSafeInteger(data.cursor) || data.cursor < cursor ||
        typeof data.more !== 'boolean' || (data.more && data.cursor === cursor) ||
        !Array.isArray(data.changes)) throw new Error();
    return { cursor: data.cursor, more: data.more, changes: data.changes.map(note) };
  } catch {
    throw syncError('error', 'Unexpected response from the sync server.');
  }
}

export class Store extends EventTarget {
  #db;
  #channel;
  #status = { state: 'local', connected: false, pending: 0, message: '' };
  #running;
  #requested = false;
  #epoch = 0;
  #controller;

  get status() { return { ...this.#status }; }

  #set(state, pending = 0, message = '') {
    const connected = state !== 'local' && state !== 'available';
    if (this.#status.state === state && this.#status.pending === pending &&
        this.#status.message === message) return;
    this.#status = { state, connected, pending, message };
    this.dispatchEvent(new Event('status'));
  }

  async open() {
    const open = indexedDB.open('handover', 1);
    open.onupgradeneeded = () => {
      const notes = open.result.createObjectStore('notes', { keyPath: 'id' });
      notes.createIndex('pending', 'pending');
      open.result.createObjectStore('settings');
    };
    this.#db = await request(open);
    this.#db.onversionchange = () => this.#db.close();
    this.#channel = new BroadcastChannel('handover:store');
    this.#channel.onmessage = ({ data }) => {
      if (data === 'connection') return this.#refreshConnection();
      this.dispatchEvent(new Event('change'));
      if (data === 'local' && this.#status.connected) this.sync();
    };
    const refresh = () => {
      // A slow request can outlast the poll interval. Don't stack retries.
      if (!document.hidden && this.#status.connected && !this.#running) this.sync();
    };
    window.addEventListener('focus', refresh);
    window.addEventListener('online', refresh);
    document.addEventListener('visibilitychange', refresh);
    setInterval(refresh, 10000);
    await this.#refreshConnection();
  }

  // Wait for the transaction itself to commit before the UI clears the draft.
  async #transaction(mode, work) {
    const tx = this.#db.transaction(['notes', 'settings'], mode, { durability: 'strict' });
    const committed = new Promise((resolve, reject) => {
      tx.oncomplete = resolve;
      tx.onabort = () => reject(tx.error || new Error('Could not save your notes.'));
    });
    try {
      const result = await work(tx.objectStore('notes'), tx.objectStore('settings'));
      await committed;
      return result;
    } catch (error) {
      try { tx.abort(); } catch { /* Already aborted. */ }
      await committed.catch(() => {});
      throw error;
    }
  }

  async list() {
    const rows = await this.#transaction('readonly', notes => request(notes.getAll()));
    return rows.filter(row => !row.deleted).map(note)
      .sort((a, b) => b.createdAt - a.createdAt || b.id.localeCompare(a.id));
  }

  #changed(source) {
    this.dispatchEvent(new Event('change'));
    this.#channel.postMessage(source);
    if (source === 'local' && this.#status.connected) this.sync();
  }

  async save(text, device) {
    if (!validString(text, 8000)) throw new Error('Enter a note of up to 8,000 characters.');
    if (!validString(device, 64)) throw new Error('Enter a device name of up to 64 characters.');
    if (!crypto.randomUUID) throw new Error('Open Handover over HTTPS or localhost to save notes.');
    const row = { id: crypto.randomUUID(), text, device, createdAt: Date.now(), deleted: false };
    await this.#transaction('readwrite', notes => notes.add({ ...row, pending: 1 }));
    this.#changed('local');
    return row;
  }

  async remove(id) {
    const removed = await this.#transaction('readwrite', async notes => {
      const row = await request(notes.get(id));
      if (!row || row.deleted) return false;
      notes.put({ ...row, deleted: true, text: '', pending: 1 });
      return true;
    });
    if (removed) this.#changed('local');
    return removed;
  }

  async importNotes(rows) {
    if (!Array.isArray(rows)) throw new Error('Choose a Handover backup file.');
    const incoming = rows.map(note).filter(row => !row.deleted);
    const count = await this.#transaction('readwrite', async notes => {
      const ids = new Set(await request(notes.getAllKeys()));
      let added = 0;
      for (const row of incoming) {
        if (ids.has(row.id)) continue;
        notes.add({ ...row, pending: 1 });
        ids.add(row.id);
        added++;
      }
      return added;
    });
    if (count) this.#changed('local');
    return count;
  }

  async #discover(epoch) {
    try {
      const response = await fetch('/api/status', { cache: 'no-store', signal: AbortSignal.timeout(8000) });
      const data = await response.json();
      if (epoch === this.#epoch && !this.#status.connected && response.ok) {
        this.#set(data.sync === true ? 'available' : 'local');
      }
    } catch { /* A missing server is normal in local-only mode. */ }
  }

  async #refreshConnection() {
    const epoch = ++this.#epoch;
    this.#controller?.abort();
    const active = await this.#transaction('readonly', (_, settings) => request(settings.get('sync')));
    if (epoch !== this.#epoch) return;
    if (active) {
      this.#set('syncing');
      this.sync();
    } else {
      this.#set('local');
      this.#discover(epoch);
    }
  }

  async connect(key) {
    key = key.trim();
    if (!/^[!-~]{24,}$/.test(key)) throw new Error('Enter the full sync key from your server.');
    const epoch = this.#epoch;
    // Validate without uploading anything or replacing a working connection.
    await exchange(key, 0, [], AbortSignal.timeout(12000));
    if (epoch !== this.#epoch) throw new Error('Sync settings changed. Please try again.');
    await this.#transaction('readwrite', async (notes, settings) => {
      settings.put({ key, cursor: 0, session: crypto.randomUUID() }, 'sync');
      // A server may have been restored from backup. Replay all local UUIDs.
      for (const row of await request(notes.getAll())) {
        if (!row.pending) notes.put({ ...row, pending: 1 });
      }
    });
    this.#channel.postMessage('connection');
    await this.#refreshConnection();
  }

  async disconnect() {
    ++this.#epoch;
    this.#controller?.abort();
    await this.#transaction('readwrite', (_, settings) => settings.delete('sync'));
    this.#channel.postMessage('connection');
    await this.#refreshConnection();
  }

  sync() {
    if (!this.#status.connected) return this.#discover(this.#epoch).then(() => this.status);
    this.#requested = true;
    if (!this.#running) {
      this.#running = this.#flush().finally(() => { this.#running = null; });
    }
    return this.#running;
  }

  async #flush() {
    while (this.#requested) {
      this.#requested = false;
      const epoch = this.#epoch;
      try {
        const [config, queued, pending] = await this.#transaction('readonly', (notes, settings) =>
          Promise.all([
            request(settings.get('sync')),
            request(notes.index('pending').getAll(1, PAGE)),
            request(notes.index('pending').count(1)),
          ]));
        if (epoch !== this.#epoch || !config) continue;
        if (pending || this.#status.state !== 'synced') this.#set('syncing', pending);
        const changes = queued.map(note);
        this.#controller = new AbortController();
        const timeout = setTimeout(() => this.#controller.abort(), 12000);
        let page;
        try {
          page = await exchange(config.key, config.cursor, changes, this.#controller.signal);
        } finally {
          clearTimeout(timeout);
        }
        if (epoch !== this.#epoch) continue;
        const result = await this.#merge(config, changes, page);
        if (epoch !== this.#epoch) continue;
        if (!result) {
          this.#requested = true;
          continue;
        }
        if (result.changed) this.#changed('remote');
        this.#requested ||= page.more || result.pending > 0;
        this.#set(this.#requested ? 'syncing' : 'synced', result.pending);
      } catch (error) {
        if (epoch === this.#epoch) {
          this.#set(error.state || 'error', this.#status.pending, error.message);
        }
      }
    }
    return this.status;
  }

  #merge(config, sent, page) {
    return this.#transaction('readwrite', async (notes, settings) => {
      const current = await request(settings.get('sync'));
      // Another tab may already have advanced the cursor or disconnected.
      if (current?.session !== config.session || current.cursor !== config.cursor) return null;
      for (const row of sent) {
        const local = await request(notes.get(row.id));
        // A deletion made during this request still needs to be uploaded.
        if (local?.pending && local.deleted === row.deleted) notes.put(row);
      }
      let changed = false;
      for (const row of page.changes) {
        const local = await request(notes.get(row.id));
        if (!local || (row.deleted && !local.deleted)) {
          notes.put(row);
          changed = true;
        }
      }
      if (current.cursor !== page.cursor) settings.put({ ...current, cursor: page.cursor }, 'sync');
      return { changed, pending: await request(notes.index('pending').count(1)) };
    });
  }
}
