# Handover

Press a shortcut, type what you were doing, and save. The latest note is waiting below the editor when you come back. **Add next step** inserts a new line starting with `Next:` if you want a cue for getting started again.

## Try it on one computer

You need Python 3.9 or later and a current browser. No account, Docker or Python packages are needed for a local notebook.

1. Clone the repository or choose **Code → Download ZIP** on GitHub and extract it. Open the folder containing `server.py`.
2. Run `python3 -B launch.py` from that folder on macOS or Linux, or `py -3 -B launch.py` on Windows. You can also double-click **Handover.command** on macOS or **Handover.cmd** on Windows. Keep the terminal open while you use the app.
3. At [the local address](http://127.0.0.1:8765/), type a short note and press **⌘ Return** or **Ctrl Enter**. Reload the page in the same browser profile. Your note should still appear under the editor. **Local only** is expected.
4. Click the keyboard icon and choose **Open widget**. To return to your previous app after saving, enable **Settings → Close the widget after saving**. Press **Ctrl C** in the terminal when you want to stop the server.

## Choose a setup

| Goal | Start here | What you need |
| --- | --- | --- |
| Open a widget from any app | [Chrome or Edge launcher](extension/README.md) | Local or hosted Handover and a running browser |
| Sync your own devices | [Private server](docs/server.md) | One server, trusted HTTPS and your own sync key |
| Open from the Mac menu bar with **Control Shift H** | [Mac build and installation](macos/README.md) | macOS 14+, Swift build tools and your HTTPS server |
| Open from the Windows tray with **Ctrl Shift 8** | [Windows build and installation](windows/README.md) | Windows x64, WebView2 and an installer built from source |
| Record a voice note offline and transcribe it at home | [iPhone and Whisper](ios/README.md) | A Mac to sign the shortcuts, an iPhone and the Docker server |

**One server instance holds one person's notebook.** Each person should run their own local copy or provision their own server and keys. The repository contains source code. Share the source archive with colleagues and keep your own server credentials, configured shortcuts, backups and personalized builds private.

## Keyboard shortcuts

| Action | Mac | Windows |
| --- | --- | --- |
| Open with the browser launcher | ⌘ Shift 8 | Ctrl Shift 8 |
| Save note | ⌘ Return | Ctrl Enter |
| Add next step | ⌘ Shift Return | Ctrl Shift Enter |
| Search history | ⌘ K | Ctrl K |
| Dismiss a panel or widget | Esc | Esc |

The icons on a note let you copy, continue or delete it. Continuing appends its text to your current draft and keeps the original note intact. Search includes the device name. You can change that name under **Settings**.

## Share between Mac and PC

After you [configure a private server](docs/server.md), point both apps at the same HTTPS address. Enter your sync key in **Settings → Sync** on each. Save a test note on one device, wait for **Synced**, and open the other app to check it arrived. Drafts stay on the device where you typed them.

If you saved notes locally first, choose **Settings → Export notes** there. Open the hosted address and use **Import notes**. A browser keeps separate storage for each address, including `localhost` and `127.0.0.1`.

If most of your work happens inside Remote Desktop, you can start with just the Windows launcher. If a shortcut opens the wrong computer’s widget, assign a different shortcut on one machine or use the extension’s toolbar button inside the session.

## Storage and privacy

- IndexedDB holds saved notes. A draft stays in local storage and is shared by the widget and tabs for the same site in that browser profile. Clearing site data removes local copies, including unsynced notes and drafts.
- The app caches its interface after the first successful load over HTTPS or loopback. Notes save locally before any network request. When connected, the app syncs on changes, when it regains focus or connectivity, and every ten seconds while visible. Reopen the app to send pending changes if you closed it offline.
- Notes are ordered by the time recorded on the originating device. Each save has a unique ID, so concurrent saves keep both notes. Deleting a note propagates to connected devices. Imports skip existing and previously deleted IDs.
- The optional backend is for a single person. Anyone with the key can read and change the notebook. The key stays in the connected browser profile, and the server stores notes as plain text in SQLite. Disconnect removes the local key and keeps local notes. Export files are also plain text.

## Development

The server uses only Python’s standard library. The web app is plain JavaScript with bundled DM Sans and Newsreader variable fonts from Fontsource. The font licenses are in `public/fonts`.

Run the server, packaging, shortcut and launcher tests with Python 3.9+ and Node.js 20+ from the project directory.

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

When changing the offline shell, update its file list and cache version in `public/sw.js`. Close all tabs and widgets for an existing installation to pick up a waiting service worker. Run `python3 package.py` to refresh the downloadable launcher and create `dist/Handover.zip` without Git history. When adding a distributable file, update the file lists in `package.py` and, for web assets, `.dockerignore`.

## License

Handover is available under the [MIT License](LICENSE). The bundled [DM Sans](public/fonts/dm-sans-LICENSE.txt) and [Newsreader](public/fonts/newsreader-LICENSE.txt) fonts and third-party dependencies retain their own licenses.
