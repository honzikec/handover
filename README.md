# Handover

Press a shortcut, type what you were doing, and save. The latest note is waiting below the editor when you come back. **Add next step** inserts a new line starting with `Next:` if you want a cue for getting started again.

## Mac desktop app

The [Mac menu bar app](macos/README.md) opens with **Control Shift H**. This works on Czech and English keyboards without the number row. Right-click its menu bar icon to change the shortcut or turn on **Open at Login**.

## Windows desktop app

If you use a shared server, the [Windows installer](windows/README.md) gives you a compact tray app with a global **Ctrl Shift 8** shortcut and optional startup at sign-in. Only the server needs Python or Docker.

## Use it now

1. For a local copy, double-click **Handover.command** on macOS or **Handover.cmd** on Windows. This needs Python 3.9 or newer. You can also run `python3 server.py` from this folder and open [Handover on this computer](http://127.0.0.1:8765/). Keep the terminal open while using the server.
2. Click the keyboard icon and choose **Open widget**. The editor is ready to type. Close the window whenever you like. An unfinished draft stays in the same browser profile.
3. For a shortcut from any app, [install the Chrome or Edge launcher](extension/README.md). Use the included `extension` directory or unzip the launcher from the keyboard menu. To dismiss the popup automatically, enable **Settings → Close the widget after saving**.

| Action | Mac | Windows |
| --- | --- | --- |
| Summon the widget with the launcher | ⌘ Shift 8 | Ctrl Shift 8 |
| Save note | ⌘ Enter | Ctrl Enter |
| Add next step | ⌘ Shift Enter | Ctrl Shift Enter |
| Search history | ⌘ K | Ctrl K |
| Dismiss a panel or widget | Esc | Esc |

The icons on a note let you copy, continue or delete it. Continuing appends its text to your current draft and keeps the original note intact. Search includes the device name. You can change that name under **Settings**.

## Share between Mac and PC

Use **one** [self-hosted Handover server](docs/server.md) behind HTTPS. Point both browsers and both launchers to that address. In **Settings → Sync**, enter the same key on each computer. Only the server needs Python or Docker. Running two separate local copies keeps the notebooks separate.

If you saved notes locally first, choose **Settings → Export notes** there. Open the hosted address and use **Import notes**. A browser keeps separate storage for each address, including `localhost` and `127.0.0.1`.

If most of your work happens inside Remote Desktop, you can start with just the Windows launcher. If a shortcut opens the wrong computer’s widget, assign a different shortcut on one machine or use the extension’s toolbar button inside the session.

## Storage and privacy

- IndexedDB holds saved notes. A draft stays in local storage and is shared by the widget and tabs for the same site in that browser profile. Clearing site data removes local copies, including unsynced notes and drafts.
- The app caches its interface after the first successful load over HTTPS or loopback. Notes save locally before any network request. When connected, the app syncs on changes, when it regains focus or connectivity, and every ten seconds while visible. Reopen the app to send pending changes if you closed it offline.
- Notes are ordered by the time recorded on the originating device. Each save has a unique ID, so concurrent saves keep both notes. Deleting a note propagates to connected devices. Imports skip existing and previously deleted IDs.
- The optional backend is for a single person. Anyone with the key can read and change the notebook. The key stays in the connected browser profile, and the server stores notes as plain text in SQLite. Disconnect removes the local key and keeps local notes. Export files are also plain text.

## Development

The server uses only Python’s standard library. The web app is plain JavaScript with bundled DM Sans and Newsreader variable fonts from Fontsource. The font licenses are in `public/fonts`.

Run the server and launcher unit tests from the project directory.

```sh
python3 -B -m unittest discover -s tests -v
node --test tests/extension.test.mjs
```

The optional browser tests use Node 20+, Playwright, Chromium and isolated local servers. Set `CHROME_PATH` to an installed Chrome executable or use Playwright’s Chromium. Set `PYTHON` if Python is on a different path.

```sh
npm install --no-save --package-lock=false playwright
npx playwright install chromium
node --test tests/app.cjs tests/store.cjs
```

When changing the offline shell, update its file list and cache version in `public/sw.js`. Close all tabs and widgets for an existing installation to pick up a waiting service worker. Run `python3 package.py` to refresh the downloadable launcher and create `dist/Handover.zip`.
