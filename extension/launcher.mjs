export const DEFAULT_ORIGIN = 'http://127.0.0.1:8765';

export function appOrigin(value) {
  const url = new URL(value);
  const local = ['127.0.0.1', 'localhost', '[::1]'].includes(url.hostname);
  if (url.protocol !== 'https:' && !(local && url.protocol === 'http:')) {
    throw new Error('Use HTTPS for a remote server.');
  }
  if (url.username || url.password || url.pathname !== '/' ||
      (url.search && url.search !== '?widget=1') || url.hash) {
    throw new Error('Use the site address only.');
  }
  return url.origin;
}

async function openWidget({ windows, storage }) {
  const { origin } = await storage.local.get({ origin: DEFAULT_ORIGIN });
  const url = appOrigin(origin) + '/?widget=1';
  // Session storage survives worker suspension and expires with the window IDs.
  const { popup } = await storage.session.get('popup');
  if (popup?.url === url) {
    try {
      const current = await windows.get(popup.id);
      if (current.type === 'popup') {
        const update = { focused: true };
        if (current.state === 'minimized') update.state = 'normal';
        await windows.update(popup.id, update);
        return;
      }
    } catch {
      // The widget was closed between launches.
    }
  }

  const widget = await windows.create({
    url, type: 'popup', focused: true, width: 560, height: 665,
  });
  await storage.session.set({ popup: { id: widget.id, url } });
}

export function createLauncher(browser) {
  // Rapid key repeats and toolbar clicks share one in-flight request.
  let opening;
  return () => {
    opening ??= openWidget(browser).finally(() => { opening = undefined; });
    return opening;
  };
}
