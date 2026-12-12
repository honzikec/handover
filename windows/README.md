# Handover for Windows

The Windows app gives your hosted Handover site a small window, a global shortcut and a system tray icon. It runs under your Windows account and needs no browser extension or Python installation on the PC.

## Install

1. Run **Handover-Setup.exe** on an x64 PC with Windows 10 22H2 or Windows 11. The installer uses your Windows account. Select **Start with Windows** to keep the shortcut available after you sign in.
2. On the first launch, connect to the network that can reach your server. If prompted for a server address, enter its HTTPS origin, such as `https://notes.example.com/`.
3. In **Settings → Sync**, enter the same key as on your other computer. Each Windows account has its own WebView2 profile, separate from Chrome and Edge. If you have local-only browser notes, export them there and import them in the desktop app.

The client uses .NET Framework 4.8 and the [Microsoft WebView2 Evergreen Runtime](https://developer.microsoft.com/microsoft-edge/webview2/#download). If WebView2 is missing, the app offers a link to Microsoft’s download page. The setup executable is unsigned.

## Use the widget

- **Ctrl Shift 8** brings the same window back, even when minimized. Right-click Handover in the system tray to change the shortcut or turn it off. If the browser launcher is also installed, assign it a different shortcut.
- **Ctrl Enter** saves. **Ctrl Shift Enter** adds a next step. **Ctrl K** searches your history.
- **Esc**, **Alt F4** and the window close button return the app to the tray. Enable **Close the widget after saving** in Settings for one-step capture.
- **Quit Handover** in the tray menu stops it completely. Use the Start menu to open it again.
- In Remote Desktop, use the PC’s tray icon or Start menu if the Mac intercepts your key combination.

Use **Server address** in the tray menu to change servers. Each address has its own local storage. Use **Reload widget** after a hosted app update.

## Updates and uninstall

Install an update over the existing installation. Use **Installed apps** in Windows Settings to uninstall. Program files live in `%LOCALAPPDATA%\Programs\Handover`. Uninstalling preserves the profile at `%LOCALAPPDATA%\Handover`, including local notes, drafts and the stored sync key. To remove local access, disconnect under **Settings → Sync** first. Export any unsynced notes before deleting the profile.

## Build

Use the [.NET 8 SDK](https://dotnet.microsoft.com/download/dotnet/8.0), Python 3.9+ and [NSIS 3](https://nsis.sourceforge.io/) with `dotnet` and `makensis` on your PATH. Run from the repository root.

```sh
python3 windows/build.py
```

The generic installer prompts for a server. To include a default server, pass its origin when building.

```sh
python3 windows/build.py --server https://notes.example.com/
```

The build produces `dist/Handover-Setup.exe`. The optional server address is stored as plain text in the installer. Keep personalized builds private. Sync keys are entered inside the app only. To serve the installer from a self-hosted Handover instance, mount its directory read-only at `/app/public/windows` in Docker. The download path is `/windows/Handover-Setup.exe`.
