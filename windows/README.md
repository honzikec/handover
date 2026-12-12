# Handover for Windows

The Windows app gives your [hosted Handover site](../docs/server.md) a small window, a global shortcut and a system tray icon. If you have the source code, [build the installer](#build) first.

## Install

1. Run **Handover-Setup.exe** on an x64 PC with Windows 10 22H2 or Windows 11. The installer uses your Windows account. Select **Start with Windows** to keep the shortcut available after you sign in.
2. Connect to the network that can reach your server. If asked, enter the final HTTPS address, such as `https://handover.example/`, and click **Open Handover**. Leave out paths and credentials. The app blocks redirects to other sites.
3. To sync your own computers, open **Settings → Sync**, enter your notebook's sync key and click **Connect** on each. Save a test note, wait for **Synced**, then check the other computer. Saved notes and deletions sync. Drafts stay on the device.

For a local-only trial with Python 3.9 or later, start `Handover.cmd` from the project folder on the PC and keep its terminal open. Enter `http://127.0.0.1:8765/` in the desktop app. The app uses a separate WebView2 profile from Chrome and Edge. To move existing browser notes, use **Settings → Export notes** there and **Import notes** in the desktop app.

The client uses .NET Framework 4.8 and the [Microsoft WebView2 Evergreen Runtime](https://developer.microsoft.com/microsoft-edge/webview2/#download). If WebView2 is missing, the app offers a link to Microsoft’s download page. The setup executable is unsigned.

## Use the widget

- **Ctrl Shift 8** or a click on the tray icon brings the same window back, even when minimized. If the shortcut is taken or hard to type, right-click the icon and choose **Keyboard shortcut → Ctrl+Alt+H**. The browser launcher uses the same default shortcut.
- **Ctrl Enter** saves. **Ctrl Shift Enter** adds a next step. **Ctrl K** searches your history.
- **Esc**, **Alt F4** and the window close button return the app to the tray. Enable **Close the widget after saving** in Settings for one-step capture.
- **Quit Handover** in the tray menu stops it completely. Use the Start menu to open it again.
- In Remote Desktop, use the PC’s tray icon or Start menu if the Mac intercepts your key combination.

Use **Server address** in the tray menu to change servers. Each address has its own local storage. Use **Reload widget** after a hosted app update.

## Updates and uninstall

Run the new installer to update the app. It preserves your shortcut choices. To remove Handover, use **Installed apps** in Windows Settings. Program files live in `%LOCALAPPDATA%\Programs\Handover`.

Uninstalling preserves the profile at `%LOCALAPPDATA%\Handover`, including saved notes, drafts and the sync key. To forget the key, choose **Settings → Sync → Disconnect** before uninstalling. Local copies remain readable. Export unsynced notes and save any unfinished draft before removing the profile.

## Build

Use the [.NET 8 SDK](https://dotnet.microsoft.com/download/dotnet/8.0), Python 3.9+ and [NSIS 3](https://nsis.sourceforge.io/) with `dotnet` and `makensis` on your PATH. Run from the repository root. On Windows, use `py -3` in place of `python3` if you use the Python launcher.

```sh
python3 windows/build.py
```

The generic installer prompts for a server. To include a default server, pass its origin when building.

```sh
python3 windows/build.py --server https://handover.example/
```

The build produces `dist/Handover-Setup.exe`. The optional server address is stored as plain text in the installer. Keep personalized builds private. Sync keys are entered inside the app only. To serve the installer from a self-hosted Handover instance, mount its directory read-only at `/app/public/windows` in Docker. The download path is `/windows/Handover-Setup.exe`.
