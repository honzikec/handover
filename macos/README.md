# Handover for Mac

The menu bar app requires macOS 14 or later. Each build opens one [Handover server](../docs/server.md) over HTTPS. If you have the source code, [build the app](#build-from-source) for your server first. For a local-only trial, use `Handover.command` and the [browser launcher](../extension/README.md).

## Install

1. Connect to the network that can reach your Handover site. Check that the site opens in a browser.
2. Drag **Handover.app** into **Applications** and open it. Click the pause icon in the menu bar to bring the widget forward. Click again to hide it.
3. Keep Handover running for the global shortcut. Right-click or Control-click the icon to change the shortcut, reload the widget or quit. To start automatically when you sign in, choose **Open at Login** and approve it in System Settings if prompted.

## Capture a thought

Press **Control Shift H** (⌃⇧H) from any app, type a note and press **Command Return** to save. The latest note appears below the editor when you come back. Enable **Settings → Close the widget after saving** to return to your previous app automatically.

| Action | Shortcut |
| --- | --- |
| Add a next step | ⌘⇧Return |
| Search history | ⌘K |
| Dismiss a panel or hide the widget | Esc |

The global shortcuts use physical letter keys on Czech keyboards. If ⌃⇧H is busy, Handover tries **Control Option H** (⌃⌥H), then **Control Shift J** (⌃⇧J). Check the active choice under **Keyboard Shortcut**, or select **Off** to use the menu bar alone.

## Share notes with Windows

Use the same HTTPS server on your Mac and [Windows PC](../windows/README.md). Inside each widget, open **Settings → Sync**, enter your notebook's sync key and click **Connect**. Save a test note on the Mac, wait for **Synced**, then open Handover on the PC to check that it appears.

Connecting merges saved notes. Deletions sync too. Drafts stay local. The Mac app keeps its own data for each server address, separate from Safari and Chrome. To move unsynced notes, use **Settings → Export notes** in the old copy and **Import notes** in the new one.

## Build from source

With the Xcode Command Line Tools and Python 3 installed, run this from the repository root, replacing the example with your HTTPS host.

```sh
./macos/build.sh https://handover.example
```

The script creates an ad hoc signed `dist/macos/Handover.app` for the current Mac architecture. Use the final HTTPS hostname on port 443, without a path or credentials. The app blocks redirects to other hosts. To change servers, export any unsynced notes, quit Handover and rebuild with the new address.
