import Cocoa
import WebKit

// The WebView can only load the bundled local dashboard. No HTTP listener or remote scripts.
final class Bridge: NSObject, WKScriptMessageHandlerWithReply, WKNavigationDelegate {
    let worker = Process()
    let input = Pipe(), output = Pipe()
    let queue = DispatchQueue(label: "rankspool.bridge")
    var buffer = Data()
    let page: URL

    init(_ config: [String: String]) throws {
        page = URL(fileURLWithPath: config["page"]!).standardizedFileURL
        super.init()
        worker.executableURL = URL(fileURLWithPath: config["python"]!)
        worker.currentDirectoryURL = URL(fileURLWithPath: config["root"]!)
        worker.arguments = ["-u", "-m", "rankspool.desktop", config["home"]!]
        worker.standardInput = input
        worker.standardOutput = output
        var env = ProcessInfo.processInfo.environment
        for name in ["RANKSPOOL_MODEL", "RANKSPOOL_TRIO", "RANKSPOOL_4B_MODEL", "RANKSPOOL_FEED", "RANKSPOOL_KEY"] {
            if let value = config[name] { env[name] = value }
        }
        worker.environment = env
        try worker.run()
    }

    func exchange(_ data: Data) throws -> Any {
        guard worker.isRunning else { throw CocoaError(.executableNotLoadable) }
        try input.fileHandleForWriting.write(contentsOf: data + Data([10]))
        while buffer.firstIndex(of: 10) == nil {
            let part = output.fileHandleForReading.availableData
            if part.isEmpty || buffer.count > 8_388_608 { throw CocoaError(.fileReadCorruptFile) }
            buffer.append(part)
        }
        let end = buffer.firstIndex(of: 10)!
        let line = buffer[..<end]
        buffer.removeSubrange(...end)
        return try JSONSerialization.jsonObject(with: line)
    }

    func userContentController(_ userContentController: WKUserContentController,
        didReceive message: WKScriptMessage, replyHandler: @escaping (Any?, String?) -> Void) {
        guard message.frameInfo.isMainFrame,
              message.frameInfo.request.url?.standardizedFileURL == page,
              let dict = message.body as? [String: Any],
              let data = try? JSONSerialization.data(withJSONObject: dict), data.count < 8192
              else { replyHandler(nil, "Invalid local request."); return }
        if dict["action"] as? String == "pick" {
            let panel = NSOpenPanel()
            panel.canChooseDirectories = true
            panel.canChooseFiles = false
            panel.allowsMultipleSelection = false
            panel.begin { response in
                replyHandler(["result": response == .OK ? panel.url?.path ?? "" : ""], nil)
            }
            return
        }
        queue.async {
            do {
                let result = try self.exchange(data)
                DispatchQueue.main.async { replyHandler(result, nil) }
            } catch {
                DispatchQueue.main.async { replyHandler(nil, "The local engine stopped. Reopen RankSpool.") }
            }
        }
    }

    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction,
                 decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        guard let url = action.request.url else { decisionHandler(.cancel); return }
        if url.isFileURL && url.standardizedFileURL == page {
            decisionHandler(.allow)
            return
        }
        if action.navigationType == .linkActivated && url.scheme == "https" && url.host == "github.com" {
            NSWorkspace.shared.open(url)
        }
        decisionHandler(.cancel)
    }
}

final class App: NSObject, NSApplicationDelegate {
    var window: NSWindow!
    let bridge: Bridge
    init(_ bridge: Bridge) { self.bridge = bridge }
    func applicationDidFinishLaunching(_ notification: Notification) {
        let settings = WKWebViewConfiguration()
        settings.userContentController.addScriptMessageHandler(bridge, contentWorld: .page, name: "studio")
        let view = WKWebView(frame: .zero, configuration: settings)
        view.navigationDelegate = bridge
        let frame = NSRect(x: 0, y: 0, width: 1280, height: 830)
        window = NSWindow(contentRect: frame, styleMask: [.titled, .closable, .resizable, .miniaturizable],
                          backing: .buffered, defer: false)
        window.title = "RankSpool"
        window.minSize = NSSize(width: 800, height: 550)
        window.appearance = NSAppearance(named: .darkAqua)
        window.contentView = view
        window.center()
        window.setFrameAutosaveName("RankSpool")
        window.makeKeyAndOrderFront(nil)
        let menu = NSMenu()
        let appMenu = NSMenu()
        appMenu.addItem(withTitle: "Quit RankSpool", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        menu.addItem(withTitle: "RankSpool", action: nil, keyEquivalent: "").submenu = appMenu
        let edit = NSMenu(title: "Edit")
        for (name, key, action) in [("Undo","z","undo:"),("Cut","x","cut:"),("Copy","c","copy:"),
                                    ("Paste","v","paste:"),("Select All","a","selectAll:")] {
            edit.addItem(withTitle: name, action: Selector(action), keyEquivalent: key)
        }
        menu.addItem(withTitle: "Edit", action: nil, keyEquivalent: "").submenu = edit
        NSApp.mainMenu = menu
        NSApp.activate(ignoringOtherApps: true)
        view.loadFileURL(bridge.page, allowingReadAccessTo: bridge.page.deletingLastPathComponent())
    }
    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }
    func applicationWillTerminate(_ notification: Notification) {
        if bridge.worker.isRunning { bridge.worker.terminate() }
    }
}

do {
    let url = Bundle.main.bundleURL.appendingPathComponent("Contents/Resources/settings.json")
    let config = try JSONDecoder().decode([String: String].self, from: Data(contentsOf: url))
    let bridge = try Bridge(config)
    if CommandLine.arguments.contains("--smoke") {
        while let line = readLine() {
            let result = try bridge.exchange(Data(line.utf8))
            print(String(decoding: try JSONSerialization.data(withJSONObject: result), as: UTF8.self))
        }
        bridge.worker.terminate()
    } else {
        let app = NSApplication.shared
        let delegate = App(bridge)
        app.delegate = delegate
        app.setActivationPolicy(.regular)
        app.run()
    }
} catch {
    FileHandle.standardError.write(Data("RankSpool could not open the engine. Run Studio.command again. \(error)\n".utf8))
    exit(1)
}
