import AppKit
import ServiceManagement
import WebKit

@MainActor
final class HandoverApp: NSObject, NSApplicationDelegate, NSWindowDelegate {
    var window: NSWindow!
    var webView: WKWebView!
    var shortcut: GlobalShortcut!
    var pendingExports: [ObjectIdentifier: (temporary: URL, destination: URL)] = [:]
    private var item: NSStatusItem!
    private var previousApp: NSRunningApplication?
    private var failure: NSStackView!
    private var failureText: NSTextField!
    private let host = Bundle.main.object(forInfoDictionaryKey: "HandoverHost") as! String
    private var address: URL { URL(string: "https://\(host)/?widget=1&desktop=mac")! }
    let pairing = CommandLine.arguments.contains("--pair-stdin")
    let diagnosing = CommandLine.arguments.contains("--diagnose")
    var reporting: Bool { pairing || diagnosing }

    func applicationDidFinishLaunching(_ notification: Notification) {
        makeMainMenu()
        makeWindow()
        shortcut = GlobalShortcut { [weak self] in self?.summon() }
        item = NSStatusBar.system.statusItem(withLength: NSStatusItem.squareLength)
        if let button = item.button {
            button.image = NSImage(systemSymbolName: "pause.rectangle.fill", accessibilityDescription: "Handover")
            button.target = self
            button.action = #selector(menuBarClicked)
            button.sendAction(on: [.leftMouseUp, .rightMouseUp])
        }
        updateShortcut()
        webView.load(URLRequest(url: address))
        if !pairing && !CommandLine.arguments.contains("--background") { summon() }
        if reporting {
            DispatchQueue.main.asyncAfter(deadline: .now() + 40) { [weak self] in
                guard let self, !self.reported else { return }
                self.report("timeout")
            }
        }
    }

    var reported = false

    func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows flag: Bool) -> Bool {
        summon()
        return true
    }

    func applicationWillTerminate(_ notification: Notification) {
        shortcut?.invalidate()
        webView?.configuration.userContentController.removeScriptMessageHandler(forName: "handover")
    }

    func trusted(_ url: URL?) -> Bool {
        guard let url else { return false }
        return url.scheme == "https" && url.host == host && (url.port ?? 443) == 443 &&
            url.user == nil && url.password == nil
    }

    private func makeWindow() {
        let config = WKWebViewConfiguration()
        config.limitsNavigationsToAppBoundDomains = true
        config.websiteDataStore = .default()
        config.userContentController.add(self, name: "handover")
        // Keep a single live document so Esc and save-and-close preserve the draft and sync.
        config.userContentController.addUserScript(WKUserScript(
            source: "window.close = () => window.webkit.messageHandlers.handover.postMessage('hide');",
            injectionTime: .atDocumentStart, forMainFrameOnly: true))
        let frame = NSRect(x: 0, y: 0, width: 560, height: 630)
        webView = WKWebView(frame: frame, configuration: config)
        webView.navigationDelegate = self
        webView.uiDelegate = self
        webView.autoresizingMask = [.width, .height]
        window = NSWindow(contentRect: frame, styleMask: [.titled, .closable, .resizable, .miniaturizable],
                          backing: .buffered, defer: false)
        window.title = "Handover"
        window.isReleasedWhenClosed = false
        window.delegate = self
        window.collectionBehavior = [.moveToActiveSpace, .fullScreenAuxiliary]
        window.contentMinSize = NSSize(width: 350, height: 400)
        window.backgroundColor = NSColor(srgbRed: 0.98, green: 0.976, blue: 0.96, alpha: 1)
        window.contentView!.addSubview(webView)
        window.center()
        window.setFrameAutosaveName("HandoverWidget")

        let title = NSTextField(labelWithString: "Couldn’t open Handover")
        title.font = .systemFont(ofSize: 20, weight: .semibold)
        failureText = NSTextField(wrappingLabelWithString: "")
        failureText.alignment = .center
        let retry = NSButton(title: "Try again", target: self, action: #selector(reload))
        failure = NSStackView(views: [title, failureText, retry])
        failure.appearance = NSAppearance(named: .aqua)
        failure.alignment = .centerX
        failure.orientation = .vertical
        failure.spacing = 14
        failure.translatesAutoresizingMaskIntoConstraints = false
        let content = window.contentView!
        content.addSubview(failure)
        NSLayoutConstraint.activate([
            failure.centerXAnchor.constraint(equalTo: content.centerXAnchor),
            failure.centerYAnchor.constraint(equalTo: content.centerYAnchor),
            failureText.widthAnchor.constraint(equalToConstant: 300)
        ])
        failure.isHidden = true
    }

    @objc func summon() {
        if let active = NSWorkspace.shared.frontmostApplication, active.processIdentifier != getpid() {
            previousApp = active
        }
        if !NSScreen.screens.contains(where: { $0.visibleFrame.intersection(window.frame).width > 120 }) {
            window.center()
        }
        if window.isMiniaturized { window.deminiaturize(nil) }
        NSApp.activate()
        window.makeKeyAndOrderFront(nil)
        if window.attachedSheet == nil && !webView.isHidden {
            window.makeFirstResponder(webView)
            focusEditor()
        }
    }

    @objc func dismiss() {
        guard window.attachedSheet == nil else { return }
        let restore = NSApp.isActive
        window.orderOut(nil)
        if restore { previousApp?.activate(options: []) }
        previousApp = nil
    }

    func windowShouldClose(_ sender: NSWindow) -> Bool {
        dismiss()
        return false
    }

    func windowDidBecomeKey(_ notification: Notification) {
        if !webView.isHidden { focusEditor() }
    }

    @objc func reload() {
        failure.isHidden = true
        webView.isHidden = false
        webView.load(URLRequest(url: address))
    }

    func connectionProblem(_ reason: String) {
        failureText.stringValue = reason
        failure.isHidden = false
        webView.isHidden = true
        report("connection error")
    }

    func showError(_ message: String) {
        let alert = NSAlert()
        alert.messageText = "Handover"
        alert.informativeText = message
        alert.beginSheetModal(for: window)
    }

    @objc private func menuBarClicked(_ sender: NSStatusBarButton) {
        if NSApp.currentEvent?.type == .rightMouseUp ||
            NSApp.currentEvent?.modifierFlags.intersection([.control, .option]).isEmpty == false {
            showMenu(sender)
        } else if window.isKeyWindow {
            dismiss()
        } else {
            summon()
        }
    }

    private func showMenu(_ sender: NSStatusBarButton) {
        let menu = NSMenu()
        let show = menu.addItem(withTitle: "Show Handover", action: #selector(summon), keyEquivalent: "")
        show.target = self
        let keys = menu.addItem(withTitle: "Keyboard Shortcut", action: nil, keyEquivalent: "")
        let options = NSMenu()
        for choice in GlobalShortcut.choices {
            let item = options.addItem(withTitle: choice, action: #selector(changeShortcut(_:)), keyEquivalent: "")
            item.target = self
            item.state = choice == shortcut.current ? .on : .off
        }
        keys.submenu = options
        let login = menu.addItem(withTitle: "Open at Login", action: #selector(toggleLogin), keyEquivalent: "")
        login.target = self
        login.state = SMAppService.mainApp.status == .enabled ? .on : .off
        menu.addItem(withTitle: "Reload Widget", action: #selector(reload), keyEquivalent: "").target = self
        menu.addItem(.separator())
        menu.addItem(withTitle: "Quit Handover", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        item.menu = menu
        sender.performClick(nil)
        item.menu = nil
    }

    @objc private func toggleLogin() {
        let service = SMAppService.mainApp
        do {
            switch service.status {
            case .enabled: try service.unregister()
            case .requiresApproval: SMAppService.openSystemSettingsLoginItems()
            default:
                try service.register()
                if service.status == .requiresApproval { SMAppService.openSystemSettingsLoginItems() }
            }
        } catch { summon(); showError(error.localizedDescription) }
    }

    @objc private func changeShortcut(_ sender: NSMenuItem) {
        guard shortcut.select(sender.title) else {
            summon()
            showError("That shortcut is in use. Choose another from the menu bar.")
            return
        }
        updateShortcut()
    }

    private func updateShortcut() {
        let note = shortcut.current == "Off" ? "" : "  " + shortcut.current
        item.button?.toolTip = "Handover" + note + "\nRight-click for settings"
        updateHelp()
    }

    private func makeMainMenu() {
        let main = NSMenu()
        let app = NSMenu()
        main.addItem(withTitle: "Handover", action: nil, keyEquivalent: "").submenu = app
        app.addItem(withTitle: "Quit Handover", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        let edit = NSMenu(title: "Edit")
        main.addItem(withTitle: "Edit", action: nil, keyEquivalent: "").submenu = edit
        for (title, key, action) in [("Undo", "z", "undo:"), ("Redo", "Z", "redo:"),
                                     ("Cut", "x", "cut:"), ("Copy", "c", "copy:"),
                                     ("Paste", "v", "paste:"), ("Select All", "a", "selectAll:")] {
            edit.addItem(withTitle: title, action: NSSelectorFromString(action), keyEquivalent: key)
        }
        let windows = NSMenu(title: "Window")
        main.addItem(withTitle: "Window", action: nil, keyEquivalent: "").submenu = windows
        windows.addItem(withTitle: "Close", action: #selector(NSWindow.performClose(_:)), keyEquivalent: "w")
        NSApp.mainMenu = main
    }
}

MainActor.assumeIsolated {
    let app = NSApplication.shared
    let delegate = HandoverApp()
    app.delegate = delegate
    app.setActivationPolicy(.accessory)
    withExtendedLifetime(delegate) { app.run() }
}
