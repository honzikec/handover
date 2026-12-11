# Handover quick launch

Press **⌘ Shift 8** on Mac or **Ctrl Shift 8** on Windows to open a small Handover window. Press again to bring it back with your draft intact. Keep Chrome or Edge running. The toolbar button works too.

1. Start Handover locally or deploy your own HTTPS server. Open the app once to check the address.
2. Keep the unpacked `extension` folder somewhere permanent. In `chrome://extensions` or `edge://extensions`, enable **Developer mode**, choose **Load unpacked**, and select the folder containing this manifest.
3. In **Quick launch**, select **Save & open widget**. The address defaults to `http://127.0.0.1:8765/`. For a shared server, use the same HTTPS address on both machines and enter your sync key under **Settings → Sync** in Handover. To change the address later, right-click the toolbar icon and choose **Options**.
4. Choose **Manage shortcuts** in Quick launch. Check that **Open or focus Handover** has a key assigned and its scope is **Global**. If the combination is taken or hard to type on your keyboard, choose another at `chrome://extensions/shortcuts` or `edge://extensions/shortcuts`.

**Remote Desktop** can forward shortcuts to Windows or keep them on the Mac. Try the hotkey with the remote session in focus. If you only need Windows, install there and use the Windows shortcut or toolbar icon inside the session. For both machines, different shortcuts can make it easier to choose which widget opens.

The launcher stores the app address in the browser profile and a temporary popup ID for the session. It requests only storage access. The widget uses the same site data as a regular tab at that exact address in the same profile. Switching addresses leaves your existing local data at the old one.

See the [Chrome keyboard shortcut guide](https://developer.chrome.com/docs/extensions/reference/api/commands#scope) and [Edge installation guide](https://learn.microsoft.com/en-us/microsoft-edge/extensions/getting-started/extension-sideloading).
