import AppKit
import UniformTypeIdentifiers
import WebKit

extension HandoverApp: WKUIDelegate, WKDownloadDelegate {
    func webViewDidClose(_ webView: WKWebView) {
        if webView === self.webView { dismiss() }
    }

    func webView(_ webView: WKWebView, runOpenPanelWith parameters: WKOpenPanelParameters,
                 initiatedByFrame frame: WKFrameInfo,
                 completionHandler: @escaping @MainActor ([URL]?) -> Void) {
        guard webView === self.webView, frame.isMainFrame, trusted(frame.request.url),
              trusted(webView.url), let window else {
            completionHandler(nil)
            return
        }

        let panel = NSOpenPanel()
        panel.title = "Import Handover notes"
        panel.prompt = "Import"
        panel.allowedContentTypes = [.json]
        panel.canChooseDirectories = false
        panel.allowsMultipleSelection = false
        panel.beginSheetModal(for: window) { result in
            guard result == .OK, let file = panel.url, file.pathExtension.lowercased() == "json",
                  webView === self.webView, self.trusted(webView.url) else {
                completionHandler(nil)
                return
            }
            completionHandler([file])
        }
    }

    func download(_ download: WKDownload, decideDestinationUsing response: URLResponse,
                  suggestedFilename: String, completionHandler: @escaping @MainActor (URL?) -> Void) {
        // The export button creates a JSON blob in the hosted page.
        guard download.webView === webView, trusted(webView.url), let window,
              let blob = download.originalRequest?.url ?? response.url, blob.scheme == "blob",
              let source = URL(string: String(blob.absoluteString.dropFirst("blob:".count))),
              trusted(source.deletingLastPathComponent()), response.mimeType == "application/json" else {
            completionHandler(nil)
            return
        }

        let panel = NSSavePanel()
        panel.title = "Export Handover notes"
        panel.allowedContentTypes = [.json]
        panel.canCreateDirectories = true
        panel.nameFieldStringValue = "handover-\(Date().ISO8601Format().prefix(10)).json"
        panel.beginSheetModal(for: window) { result in
            guard result == .OK, let file = panel.url, file.pathExtension.lowercased() == "json",
                  download.webView === self.webView, self.trusted(self.webView.url) else {
                completionHandler(nil)
                return
            }
            do {
                // WKDownload requires a new file. Stage it on the target volume
                // so a failed write won't destroy the user's previous backup.
                let folder = try FileManager.default.url(for: .itemReplacementDirectory,
                    in: .userDomainMask, appropriateFor: file, create: true)
                let temporary = folder.appendingPathComponent("notes.json")
                self.pendingExports[ObjectIdentifier(download)] = (temporary, file)
                completionHandler(temporary)
            } catch {
                completionHandler(nil)
                self.showError("Couldn’t prepare the export. Choose a writable folder and try again.")
            }
        }
    }

    func downloadDidFinish(_ download: WKDownload) {
        guard let file = pendingExports.removeValue(forKey: ObjectIdentifier(download)) else { return }
        let manager = FileManager.default
        defer { try? manager.removeItem(at: file.temporary.deletingLastPathComponent()) }
        do {
            if manager.fileExists(atPath: file.destination.path) {
                _ = try manager.replaceItemAt(file.destination, withItemAt: file.temporary)
            } else {
                try manager.moveItem(at: file.temporary, to: file.destination)
            }
        } catch {
            showError("Couldn’t save the backup. Choose another filename or folder and try again.")
        }
    }

    func download(_ download: WKDownload, didFailWithError error: Error, resumeData: Data?) {
        guard let file = pendingExports.removeValue(forKey: ObjectIdentifier(download)) else { return }
        try? FileManager.default.removeItem(at: file.temporary.deletingLastPathComponent())
        showError("Couldn’t finish the export. Please try again.")
    }
}
