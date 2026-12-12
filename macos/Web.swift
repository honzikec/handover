import AppKit
import WebKit

extension HandoverApp: WKNavigationDelegate, WKScriptMessageHandler {
    func userContentController(_ userContentController: WKUserContentController,
                               didReceive message: WKScriptMessage) {
        guard message.webView === webView, message.frameInfo.isMainFrame,
              trusted(webView.url), message.frameInfo.securityOrigin.protocol == "https",
              message.frameInfo.securityOrigin.host == webView.url?.host,
              message.name == "handover", message.body as? String == "hide" else { return }
        dismiss()
    }

    func webView(_ view: WKWebView, decidePolicyFor action: WKNavigationAction,
                 decisionHandler: @escaping @MainActor (WKNavigationActionPolicy) -> Void) {
        guard let url = action.request.url else { return decisionHandler(.cancel) }
        if action.shouldPerformDownload, url.scheme == "blob", trusted(view.url),
           trusted(URL(string: String(url.absoluteString.dropFirst("blob:".count)))) {
            return decisionHandler(.download)
        }
        decisionHandler(trusted(url) && action.targetFrame?.isMainFrame == true ? .allow : .cancel)
    }

    func webView(_ view: WKWebView, navigationAction: WKNavigationAction,
                 didBecome download: WKDownload) {
        download.delegate = self
    }

    func webView(_ view: WKWebView, decidePolicyFor response: WKNavigationResponse,
                 decisionHandler: @escaping @MainActor (WKNavigationResponsePolicy) -> Void) {
        guard trusted(response.response.url), response.isForMainFrame,
              let http = response.response as? HTTPURLResponse,
              (200..<300).contains(http.statusCode), http.mimeType == "text/html" else {
            decisionHandler(.cancel)
            connectionProblem("Check your connection to the Handover server and try again.")
            return
        }
        decisionHandler(.allow)
    }

    func webView(_ view: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!,
                 withError error: Error) {
        if (error as NSError).code != NSURLErrorCancelled { connectionProblem(error.localizedDescription) }
    }

    func webView(_ view: WKWebView, didFail navigation: WKNavigation!, withError error: Error) {
        if (error as NSError).code != NSURLErrorCancelled { connectionProblem(error.localizedDescription) }
    }

    func webViewWebContentProcessDidTerminate(_ view: WKWebView) {
        reload()
    }

    func webView(_ view: WKWebView, didFinish navigation: WKNavigation!) {
        guard trusted(view.url), view.url?.path == "/" else { return }
        updateHelp()
        if window.isKeyWindow { focusEditor() }
        if reporting && !reported { checkConnection() }
    }

    func focusEditor() {
        guard trusted(webView.url) else { return }
        webView.evaluateJavaScript("""
            if (!document.querySelector("dialog[open]")) {
                document.getElementById("draft")?.focus({preventScroll: true});
            }
            """)
    }

    func updateHelp() {
        guard trusted(webView.url) else { return }
        webView.callAsyncJavaScript("""
            const desktop = document.getElementById('desktop-launcher');
            document.getElementById('browser-launcher').hidden = true;
            document.getElementById('launch-link').firstChild.textContent = 'Keyboard shortcuts ';
            desktop.hidden = false;
            desktop.querySelector('h3').textContent = 'Mac shortcut';
            desktop.querySelector('p').textContent = (binding === 'Off'
              ? 'Click the Handover icon in the menu bar to open the widget.'
              : 'Press ' + binding + ' to open Handover from any app.') +
              ' Right-click the menu bar icon to change the shortcut.';
            """, arguments: ["binding": shortcut.current], in: nil, in: .page, completionHandler: nil)
    }

    // One-time setup uses a pipe and the same pairing flow as the Settings dialog.
    // Never put credentials in the bundle, launch arguments, URL or diagnostics.
    private func checkConnection() {
        var key = ""
        if pairing {
            let input = FileHandle.standardInput.readDataToEndOfFile()
            guard let value = String(data: input, encoding: .utf8)?.trimmingCharacters(in: .whitespacesAndNewlines),
                  value.range(of: "^[0-9a-f]{64}$", options: .regularExpression) != nil else {
                report("invalid input")
                return
            }
            key = value
        }
        webView.callAsyncJavaScript("""
            if (location.origin !== originURL || location.pathname !== '/') return 'wrong origin';
            const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
            const get = id => document.getElementById(id);
            const end = Date.now() + 26000;
            let submitted = false;
            while (Date.now() < end) {
                const state = get('status')?.dataset.state;
                if (state === 'synced') {
                    if ('serviceWorker' in navigator) {
                        await Promise.race([navigator.serviceWorker.ready, wait(2000)]);
                    }
                    return 'synced';
                }
                if (['error','unauthorized','offline'].includes(state)) return state;
                if (state === 'available' && !submitted) {
                    if (!secret) return 'unpaired';
                    if (get('draft').value || get('last').childElementCount) return 'local data present';
                    submitted = true;
                    get('key').value = secret;
                    secret = '';
                    get('pair').requestSubmit();
                }
                if (submitted && !get('pair-error').hidden) {
                    get('key').value = '';
                    return 'pairing failed';
                }
                await wait(160);
            }
            return 'timeout';
            """, arguments: ["secret": key, "originURL": "https://" + webView.url!.host!],
             in: nil, in: .page) { [weak self] result in
            guard let self, !self.reported else { return }
            let state = (try? result.get()) as? String ?? "check failed"
            let allowed = ["synced", "unpaired", "offline", "error", "unauthorized", "pairing failed",
                           "wrong origin", "local data present", "timeout"]
            self.report(allowed.contains(state) ? state : "check failed")
        }
    }

    func report(_ state: String) {
        guard reporting && !reported else { return }
        reported = true
        print("Handover: \(state), shortcut \(shortcut.current)")
        fflush(stdout)
        if pairing {
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.6) { NSApp.terminate(nil) }
        }
    }
}
