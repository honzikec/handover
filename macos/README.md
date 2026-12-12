# Handover for Mac

On macOS 14 or later, drag **Handover.app** into **Applications** and open it. Click the pause icon in the menu bar to bring the widget forward. Click again to hide it.

Right-click or Control-click the icon to change the shortcut, reload the widget or quit. To start Handover automatically when you sign in, choose **Open at Login** and approve it in System Settings if prompted.

## Capture a thought

Press **Control Shift H** (⌃⇧H) from any app, type a note and press **Command Return** to save. The latest note appears below the editor when you come back. Enable **Settings → Close the widget after saving** to return to your previous app automatically.

| Action | Shortcut |
| --- | --- |
| Add a next step | ⌘⇧Return |
| Search history | ⌘K |
| Dismiss a panel or hide the widget | Esc |

The global shortcuts use physical letter keys on Czech keyboards. If ⌃⇧H is busy, Handover tries **Control Option H** (⌃⌥H), then **Control Shift J** (⌃⇧J). Check the active choice under **Keyboard Shortcut**, or select **Off** to use the menu bar alone.

## Share notes with Windows

Use the same [HTTPS server](../docs/server.md) on both computers. Inside each widget, open **Settings → Sync**, enter the same sync key and click **Connect**. Confirm that both show **Synced**.

Connecting merges saved notes. Deletions sync too. Drafts stay local. The Mac app keeps its own data for each server address, separate from Safari and Chrome. To move unsynced notes, use **Settings → Export notes** in the old copy and **Import notes** in the new one.

## Build from source

With the Xcode Command Line Tools and Python 3 installed, run this from the repository root, replacing the example with your HTTPS host.

```sh
./macos/build.sh https://handover.example
```

The script creates an ad hoc signed `dist/macos/Handover.app` for the current Mac architecture. Each build targets one HTTPS host on port 443. Supply only the site address and enter the sync key inside the app.
