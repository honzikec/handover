# Handover quick launch

Press **⌘ Shift 8** on Mac or **Ctrl Shift 8** on Windows to open a small Handover window. Press again to bring it back with your draft intact. Keep Chrome or Edge running. The toolbar button works too.

## Choose an address

- **One computer** — With Python 3.9 or later installed, double-click `Handover.command` on Mac or `Handover.cmd` on Windows in the project folder. Keep the terminal open. The local address is `http://127.0.0.1:8765/`.
- **Mac and PC** — Open the same HTTPS site, such as `https://handover.example/`, on both machines. Running a local server on each keeps the notebooks separate.

## Install in Chrome or Edge

1. In Handover, click the keyboard icon, choose **Download launcher** and unzip it. If you already have the source, use the `extension` folder. Keep the folder somewhere permanent.
2. Open `chrome://extensions` or `edge://extensions` in the profile you use for Handover. Enable **Developer mode**, choose **Load unpacked**, and select the folder containing `manifest.json`.
3. In **Quick launch**, enter the site address without a path or sync key. Choose **Save & open widget**. To change it later, right-click the toolbar icon and choose **Options**.
4. Choose **Manage shortcuts** in Quick launch. Check that **Open or focus Handover** has a key assigned and its scope is **Global**. If the combination is taken or hard to type, choose another at `chrome://extensions/shortcuts` or `edge://extensions/shortcuts`.
5. To sync your own computers, open **Settings → Sync** inside each widget, enter your notebook's sync key and choose **Connect**. Save a note with **⌘ Return** or **Ctrl Enter**, wait for **Synced**, then open the other widget to check it arrived.

## Troubleshooting

**Remote Desktop** can forward shortcuts to Windows or keep them on the Mac. Try the hotkey with the remote session in focus. If you only need Windows, install there and use the Windows shortcut or toolbar icon inside the session. For both machines, different shortcuts can make it easier to choose which widget opens.

**Missing notes?** Check the browser profile and site address. A widget shares notes and drafts with tabs at the same address in the same profile. Even `localhost` and `127.0.0.1` have separate storage. Use **Settings → Export notes** in the old copy and **Import notes** in the new one. Drafts stay local.

**Local only** means sync is disabled on this server. To connect two computers, point both launchers to your sync-enabled HTTPS site. Keep your sync key private. It grants access to the entire notebook.

The launcher requests only storage access. It stores the app address in the browser profile and a temporary popup ID for the session.

See the [Chrome keyboard shortcut guide](https://developer.chrome.com/docs/extensions/reference/api/commands#scope) and [Edge installation guide](https://learn.microsoft.com/en-us/microsoft-edge/extensions/getting-started/extension-sideloading).
