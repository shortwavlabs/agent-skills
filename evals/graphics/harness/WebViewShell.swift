// The macOS WebView shell: one or more WKWebViews in visible windows, each loading the fixture's page. It does
// what the page cannot do for itself: snapshots of what the view shows (page elements over the canvas included),
// real mouse events through the window, and MARK lines for process_footprint.py. It is a test host, not a plug-in
// host: no audio, no DAW, no plug-in format.
//   WebViewShell SERVER_URL WIDTH HEIGHT PAGE_URL [PAGE_URL ...]
import Cocoa
import WebKit

enum Config {                                                     // read once from the command line
    static let arguments = CommandLine.arguments
    static let valid = arguments.count >= 5 && URL(string: arguments[1]) != nil && Double(arguments[2]) != nil && Double(arguments[3]) != nil
    static let server = URL(string: arguments[1])!
    static let width = Double(arguments[2])!
    static let height = Double(arguments[3])!
    static let pages = Array(arguments[4...])
}
guard Config.valid else {
    FileHandle.standardError.write("usage: WebViewShell SERVER_URL WIDTH HEIGHT PAGE_URL [PAGE_URL ...]\n".data(using: .utf8)!)
    exit(2)
}
setvbuf(stdout, nil, _IOLBF, 0)

func post(_ path: String, _ body: Data) {
    var request = URLRequest(url: URL(string: path, relativeTo: Config.server)!)
    request.httpMethod = "POST"
    request.httpBody = body
    let done = DispatchSemaphore(value: 0)
    URLSession.shared.dataTask(with: request) { _, _, _ in done.signal() }.resume()
    done.wait()
}

func processIdentifier(_ object: NSObject, _ key: String) -> Int {
    // WebKit reports its helper processes through properties that are not public API; a test shell may read them
    object.responds(to: Selector(key)) ? (object.value(forKey: key) as? Int ?? 0) : 0
}

final class Shell: NSObject, NSApplicationDelegate {
    var windows: [NSWindow] = []
    var views: [WKWebView] = []
    var known = Set<Int>()                                        // every process this shell has named as its own
    var membership: [[String: Any]] = []                          // at each mark: which are its own now, which have exited

    func helpers() -> [String: Any] {
        ["shell": Int(ProcessInfo.processInfo.processIdentifier),
         "web_content": views.map { processIdentifier($0, "_webProcessIdentifier") },
         "gpu": processIdentifier(views[0], "_gpuProcessIdentifier"),
         "networking": processIdentifier(views[0].configuration.websiteDataStore, "_networkProcessIdentifier")]
    }

    func members() -> Set<Int> {
        let h = helpers()
        return Set([h["shell"] as! Int, h["gpu"] as! Int, h["networking"] as! Int] + (h["web_content"] as! [Int])).subtracting([0])
    }
    // without this macOS may nap a background test host: its timers slip and the input it sends arrives in bursts
    let awake = ProcessInfo.processInfo.beginActivity(options: [.userInitiated, .latencyCritical], reason: "sending test input and taking captures")

    func applicationDidFinishLaunching(_ notification: Notification) {
        for (index, page) in Config.pages.enumerated() {
            let configuration = WKWebViewConfiguration()
            configuration.websiteDataStore = .nonPersistent()
            let view = WKWebView(frame: NSRect(x: 0, y: 0, width: Config.width, height: Config.height), configuration: configuration)
            let window = NSWindow(contentRect: NSRect(x: 60 + Double(index) * (Config.width + 20), y: 400, width: Config.width, height: Config.height),
                                  styleMask: [.titled], backing: .buffered, defer: false)
            window.title = "graphics fixture \(index + 1)"
            window.contentView = view
            window.orderFrontRegardless()
            if index == 0 { window.makeKey() }
            view.load(URLRequest(url: URL(string: page)!))
            windows.append(window)
            views.append(view)
        }
        NSApp.activate(ignoringOtherApps: true)
        let system = ProcessInfo.processInfo.operatingSystemVersionString
        let webkit = Bundle(for: WKWebView.self).infoDictionary?["CFBundleVersion"] as? String ?? "unknown"
        DispatchQueue.main.asyncAfter(deadline: .now() + 1.5) {
            let helpers = self.helpers()
            self.known = self.members()
            let record: [String: Any] = ["evidence": "target-webview", "refresh_hz": NSScreen.main?.maximumFramesPerSecond ?? 0, "runtime": ["name": "WKWebView", "version": "macOS \(system), WebKit \(webkit)"],
                                         "input": "NSEvent delivered to the WKWebView", "backing_scale": Double(self.windows[0].backingScaleFactor),
                                         "processes": helpers]
            let body = try! JSONSerialization.data(withJSONObject: record)
            DispatchQueue.global().async {
                post("/evidence?name=shell.json", body)
                self.serve()
            }
        }
    }

    func serve() {                                                // a background thread: ask, do it on the main thread, answer
        while true {
            guard let data = try? Data(contentsOf: URL(string: "/shell/next", relativeTo: Config.server)!),
                  let request = try? JSONSerialization.jsonObject(with: data) as? [String: Any], let op = request["op"] as? String else {
                DispatchQueue.main.async { NSApp.terminate(nil) }
                return
            }
            if op == "wait" { continue }
            if op == "quit" { DispatchQueue.main.async { NSApp.terminate(nil) }; return }
            var body = "{}".data(using: .utf8)!
            var record: Data? = nil
            let done = DispatchSemaphore(value: 0)
            DispatchQueue.main.async {
                switch op {
                case "capture":
                    self.views[0].takeSnapshot(with: nil) { image, _ in
                        if let tiff = image?.tiffRepresentation, let bitmap = NSBitmapImageRep(data: tiff), let png = bitmap.representation(using: .png, properties: [:]) { body = png }
                        done.signal()
                    }
                case "drag":
                    let from = request["from"] as! [Double], to = request["to"] as! [Double]
                    let steps = request["steps"] as! Int, milliseconds = request["ms"] as! Double
                    self.mouse(.leftMouseDown, from)
                    var step = 0                                  // one strict timer: evenly spaced input, as a hand would give
                    let timer = DispatchSource.makeTimerSource(flags: .strict, queue: .main)
                    timer.schedule(deadline: .now(), repeating: milliseconds / 1000 / Double(steps), leeway: .nanoseconds(0))
                    timer.setEventHandler {
                        step += 1
                        let t = Double(step) / Double(steps)
                        self.mouse(.leftMouseDragged, [from[0] + (to[0] - from[0]) * t, from[1] + (to[1] - from[1]) * t])
                        if step == steps { timer.cancel(); self.mouse(.leftMouseUp, to); done.signal() }
                    }
                    timer.resume()
                case "mark":
                    // membership at this moment: a process named before and not now has exited only if the system says so
                    let label = request["label"] as? String ?? "", now = self.members()
                    let gone = self.known.subtracting(now)
                    let exited = gone.filter { kill(pid_t($0), 0) == -1 && errno == ESRCH }
                    self.known.formUnion(now)
                    self.membership.append(["label": label, "members": now.sorted(), "exited": exited.sorted(), "unaccounted": gone.subtracting(exited).sorted()])
                    record = try! JSONSerialization.data(withJSONObject: self.membership)
                    print("MARK \(label)")
                    done.signal()
                default:
                    done.signal()
                }
            }
            done.wait()
            if let record = record { post("/evidence?name=membership.json", record) }
            post("/shell/result?id=\(request["id"] as? Int ?? 0)", body)
        }
    }

    func mouse(_ type: NSEvent.EventType, _ point: [Double]) {    // page coordinates (y down) to window coordinates (y up)
        let window = windows[0]
        if let event = NSEvent.mouseEvent(with: type, location: NSPoint(x: point[0], y: Config.height - point[1]), modifierFlags: [],
                                          timestamp: ProcessInfo.processInfo.systemUptime, windowNumber: window.windowNumber, context: nil,
                                          eventNumber: 0, clickCount: 1, pressure: type == .leftMouseUp ? 0 : 1) {
            // straight to the view: the result does not depend on which window is key while a test runs
            switch type {
            case .leftMouseDown: views[0].mouseDown(with: event)
            case .leftMouseUp: views[0].mouseUp(with: event)
            default: views[0].mouseDragged(with: event)
            }
        }
    }
}

let application = NSApplication.shared
let shell = Shell()
application.delegate = shell
application.setActivationPolicy(.accessory)
application.run()
