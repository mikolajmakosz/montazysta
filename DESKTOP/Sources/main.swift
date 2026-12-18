// Montażysta — natywna aplikacja na macOS.
// Okno z WKWebView pokazuje ten sam interfejs co przeglądarka, ale aplikacja sama:
//   * trzyma w sobie kod serwera (Resources/ANIMATIONS) i kopiuje go do Application Support,
//   * uruchamia lokalny serwer Pythona (serwer.py) na wolnym porcie i pilnuje jego działania,
//   * daje natywne menu, okna wyboru plików, potwierdzenia i pobieranie plików,
//   * sprawdza i instaluje aktualizacje z GitHub Releases,
//   * potrafi doinstalować brakujące narzędzia (Homebrew, Claude Code, HyperFrames, Parakeet).
import Cocoa
import WebKit

let NAZWA = "Montazysta"
let WERSJA = (Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String) ?? "1.1.0"
let REPO = "mikolajmakosz/montazysta"

// MARK: - pomocnicze

func katalogWsparcia() -> URL {
    let fm = FileManager.default
    let base = fm.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
    return base.appendingPathComponent(NAZWA, isDirectory: true)
}

func katalogLogow() -> URL {
    let fm = FileManager.default
    let base = fm.urls(for: .libraryDirectory, in: .userDomainMask)[0]
    let d = base.appendingPathComponent("Logs/\(NAZWA)", isDirectory: true)
    try? fm.createDirectory(at: d, withIntermediateDirectories: true)
    return d
}

func katalogFilmow() -> URL {
    let fm = FileManager.default
    let d = fm.urls(for: .moviesDirectory, in: .userDomainMask)[0].appendingPathComponent("Montażysta", isDirectory: true)
    try? fm.createDirectory(at: d, withIntermediateDirectories: true)
    return d
}

func zaznacz(_ sciezka: String) -> Bool {
    FileManager.default.fileExists(atPath: sciezka)
}

func uruchom(_ executable: String, _ args: [String], env: [String: String]? = nil) -> (Int32, String) {
    let p = Process()
    p.executableURL = URL(fileURLWithPath: executable)
    p.arguments = args
    if let env = env { p.environment = env }
    let potok = Pipe()
    p.standardOutput = potok
    p.standardError = potok
    do { try p.run() } catch { return (-1, "") }
    let dane = potok.fileHandleForReading.readDataToEndOfFile()
    p.waitUntilExit()
    return (p.terminationStatus, String(data: dane, encoding: .utf8) ?? "")
}

func porownajWersje(_ a: String, _ b: String) -> Int {
    let x = a.trimmingCharacters(in: CharacterSet(charactersIn: "vV")).split(separator: ".").map { Int($0.prefix(while: { $0.isNumber })) ?? 0 }
    let y = b.trimmingCharacters(in: CharacterSet(charactersIn: "vV")).split(separator: ".").map { Int($0.prefix(while: { $0.isNumber })) ?? 0 }
    for i in 0..<max(x.count, y.count) {
        let l = i < x.count ? x[i] : 0, r = i < y.count ? y[i] : 0
        if l != r { return l > r ? 1 : -1 }
    }
    return 0
}

// MARK: - aplikacja

final class AppDelegate: NSObject, NSApplicationDelegate, NSWindowDelegate, WKNavigationDelegate, WKUIDelegate, WKDownloadDelegate {
    var okno: NSWindow!
    var webView: WKWebView!
    var widokLadowania: NSView!
    var etykietaLadowania: NSTextField!
    var spinner: NSProgressIndicator!
    var serwer: Process?
    var port: Int = 8765
    var oknoLogow: NSWindow?
    var tekstLogow: NSTextView?
    var oknoBootstrap: NSWindow?
    var tekstBootstrap: NSTextView?
    var bootstrapProces: Process?
    var python: String = ""

    // MARK: cykl życia

    func applicationDidFinishLaunching(_ notification: Notification) {
        zbudujMenu()
        zbudujOkno()
        NSApp.activate(ignoringOtherApps: true)
        DispatchQueue.global(qos: .userInitiated).async { [weak self] in
            self?.przygotujIUruchom()
        }
        DispatchQueue.main.asyncAfter(deadline: .now() + 4) { [weak self] in
            self?.sprawdzAktualizacje(cicho: true)
        }
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }

    func applicationWillTerminate(_ notification: Notification) {
        bootstrapProces?.terminate()
        zatrzymajSerwer()
    }

    func zatrzymajSerwer() {
        guard let p = serwer, p.isRunning else { return }
        p.terminate()
        let czas = Date().addingTimeInterval(2)
        while p.isRunning && Date() < czas { usleep(50_000) }
        if p.isRunning { kill(p.processIdentifier, SIGKILL) }
    }

    // MARK: menu

    func zbudujMenu() {
        let glowne = NSMenu()
        let appItem = NSMenuItem()
        glowne.addItem(appItem)
        let appMenu = NSMenu()
        appMenu.addItem(NSMenuItem(title: "O \(NAZWA)", action: #selector(NSApplication.orderFrontStandardAboutPanel(_:)), keyEquivalent: ""))
        appMenu.addItem(.separator())
        appMenu.addItem(NSMenuItem(title: "Sprawdź aktualizacje…", action: #selector(menuSprawdzAktualizacje), keyEquivalent: ""))
        appMenu.addItem(NSMenuItem(title: "Zainstaluj / napraw narzędzia…", action: #selector(menuBootstrap), keyEquivalent: ""))
        appMenu.addItem(.separator())
        let ukryj = NSMenuItem(title: "Ukryj \(NAZWA)", action: #selector(NSApplication.hide(_:)), keyEquivalent: "h")
        appMenu.addItem(ukryj)
        appMenu.addItem(NSMenuItem(title: "Zakończ \(NAZWA)", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q"))
        appItem.submenu = appMenu

        let edycjaItem = NSMenuItem()
        glowne.addItem(edycjaItem)
        let edycja = NSMenu(title: "Edycja")
        edycja.addItem(NSMenuItem(title: "Cofnij", action: Selector(("undo:")), keyEquivalent: "z"))
        let ponow = NSMenuItem(title: "Ponów", action: Selector(("redo:")), keyEquivalent: "Z")
        edycja.addItem(ponow)
        edycja.addItem(.separator())
        edycja.addItem(NSMenuItem(title: "Wytnij", action: #selector(NSText.cut(_:)), keyEquivalent: "x"))
        edycja.addItem(NSMenuItem(title: "Kopiuj", action: #selector(NSText.copy(_:)), keyEquivalent: "c"))
        edycja.addItem(NSMenuItem(title: "Wklej", action: #selector(NSText.paste(_:)), keyEquivalent: "v"))
        edycja.addItem(NSMenuItem(title: "Zaznacz wszystko", action: #selector(NSText.selectAll(_:)), keyEquivalent: "a"))
        edycjaItem.submenu = edycja

        let widokItem = NSMenuItem()
        glowne.addItem(widokItem)
        let widok = NSMenu(title: "Widok")
        widok.addItem(NSMenuItem(title: "Odśwież", action: #selector(menuOdswiez), keyEquivalent: "r"))
        widok.addItem(.separator())
        widok.addItem(NSMenuItem(title: "Pokaż log serwera", action: #selector(menuLogi), keyEquivalent: "l"))
        widok.addItem(NSMenuItem(title: "Uruchom serwer ponownie", action: #selector(menuRestart), keyEquivalent: ""))
        widok.addItem(NSMenuItem(title: "Pokaż folder projektów w Finderze", action: #selector(menuFolder), keyEquivalent: ""))
        widok.addItem(.separator())
        widok.addItem(NSMenuItem(title: "Pełny ekran", action: #selector(NSWindow.toggleFullScreen(_:)), keyEquivalent: "f"))
        widokItem.submenu = widok

        let oknoItem = NSMenuItem()
        glowne.addItem(oknoItem)
        let oknoMenu = NSMenu(title: "Okno")
        oknoMenu.addItem(NSMenuItem(title: "Minimalizuj", action: #selector(NSWindow.performMiniaturize(_:)), keyEquivalent: "m"))
        oknoMenu.addItem(NSMenuItem(title: "Powiększ", action: #selector(NSWindow.zoom(_:)), keyEquivalent: ""))
        oknoItem.submenu = oknoMenu
        NSApp.windowsMenu = oknoMenu

        let pomocItem = NSMenuItem()
        glowne.addItem(pomocItem)
        let pomoc = NSMenu(title: "Pomoc")
        pomoc.addItem(NSMenuItem(title: "Repozytorium na GitHubie", action: #selector(menuGithub), keyEquivalent: ""))
        pomocItem.submenu = pomoc
        NSApp.mainMenu = glowne
    }

    @objc func menuOdswiez() { if !widokLadowania.isHidden { webView.reload() } }
    @objc func menuLogi() { pokazLogi() }
    @objc func menuFolder() { NSWorkspace.shared.open(katalogFilmow()) }
    @objc func menuGithub() { NSWorkspace.shared.open(URL(string: "https://github.com/\(REPO)")!) }
    @objc func menuSprawdzAktualizacje() { sprawdzAktualizacje(cicho: false) }
    @objc func menuBootstrap() { uruchomBootstrap() }
    @objc func menuRestart() {
        zatrzymajSerwer()
        widokLadowania.isHidden = false
        spinner.startAnimation(nil)
        etykietaLadowania.stringValue = "Uruchamiam serwer ponownie…"
        DispatchQueue.global(qos: .userInitiated).async { [weak self] in self?.uruchomSerwer() }
    }

    // MARK: okno + webview

    func zbudujOkno() {
        okno = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1420, height: 900),
                        styleMask: [.titled, .closable, .miniaturizable, .resizable],
                        backing: .buffered, defer: false)
        okno.title = "Montażysta"
        okno.minSize = NSSize(width: 1060, height: 680)
        okno.center()
        okno.delegate = self
        okno.setFrameAutosaveName("MontazystaOkno")
        okno.tabbingMode = .disallowed

        let konfiguracja = WKWebViewConfiguration()
        konfiguracja.preferences.setValue(true, forKey: "developerExtrasEnabled")
        konfiguracja.websiteDataStore = .default()
        konfiguracja.defaultWebpagePreferences.allowsContentJavaScript = true
        webView = WKWebView(frame: okno.contentView!.bounds, configuration: konfiguracja)
        webView.autoresizingMask = [.width, .height]
        webView.navigationDelegate = self
        webView.uiDelegate = self
        webView.allowsBackForwardNavigationGestures = true
        webView.isHidden = true
        webView.setValue(false, forKey: "drawsBackground")
        okno.contentView!.addSubview(webView)

        widokLadowania = NSView(frame: okno.contentView!.bounds)
        widokLadowania.autoresizingMask = [.width, .height]
        widokLadowania.wantsLayer = true
        widokLadowania.layer?.backgroundColor = NSColor(calibratedRed: 0.902, green: 0.902, blue: 0.914, alpha: 1).cgColor
        let stos = NSStackView()
        stos.orientation = .vertical
        stos.spacing = 14
        stos.alignment = .centerX
        stos.translatesAutoresizingMaskIntoConstraints = false
        let ikona = NSImageView()
        if let img = NSImage(named: "AppIcon") ?? NSImage(contentsOf: Bundle.main.url(forResource: "AppIcon", withExtension: "icns") ?? URL(fileURLWithPath: "/nonexistent")) {
            ikona.image = img
        }
        ikona.imageScaling = .scaleProportionallyUpOrDown
        ikona.translatesAutoresizingMaskIntoConstraints = false
        ikona.widthAnchor.constraint(equalToConstant: 96).isActive = true
        ikona.heightAnchor.constraint(equalToConstant: 96).isActive = true
        let tytul = NSTextField(labelWithString: "Montażysta")
        tytul.font = NSFont.systemFont(ofSize: 26, weight: .heavy)
        tytul.textColor = NSColor(calibratedRed: 0.07, green: 0.07, blue: 0.08, alpha: 1)
        etykietaLadowania = NSTextField(labelWithString: "Przygotowuję aplikację…")
        etykietaLadowania.font = NSFont.systemFont(ofSize: 13, weight: .medium)
        etykietaLadowania.textColor = NSColor(calibratedRed: 0.33, green: 0.33, blue: 0.37, alpha: 1)
        spinner = NSProgressIndicator()
        spinner.style = .spinning
        spinner.controlSize = .regular
        spinner.startAnimation(nil)
        stos.addArrangedSubview(ikona)
        stos.addArrangedSubview(tytul)
        stos.addArrangedSubview(spinner)
        stos.addArrangedSubview(etykietaLadowania)
        widokLadowania.addSubview(stos)
        NSLayoutConstraint.activate([
            stos.centerXAnchor.constraint(equalTo: widokLadowania.centerXAnchor),
            stos.centerYAnchor.constraint(equalTo: widokLadowania.centerYAnchor),
        ])
        okno.contentView!.addSubview(widokLadowania)
        okno.makeKeyAndOrderFront(nil)
    }

    func ustawStatusLadowania(_ tekst: String) {
        DispatchQueue.main.async { [weak self] in self?.etykietaLadowania.stringValue = tekst }
    }

    // MARK: przygotowanie plików i serwera

    func przygotujIUruchom() {
        let support = katalogWsparcia()
        let anim = support.appendingPathComponent("ANIMATIONS", isDirectory: true)
        let appDir = anim.appendingPathComponent("APLIKACJA DO MONTAŻU", isDirectory: true)
        let fm = FileManager.default
        try? fm.createDirectory(at: support, withIntermediateDirectories: true)

        ustawStatusLadowania("Przygotowuję pliki aplikacji…")
        synchronizujPliki(anim: anim, appDir: appDir)

        ustawStatusLadowania("Szukam Pythona i narzędzi…")
        python = znajdzPythona() ?? ""
        if python.isEmpty {
            DispatchQueue.main.async { [weak self] in self?.brakNarzedzi() }
            return
        }

        uruchomSerwer()
    }

    func synchronizujPliki(anim: URL, appDir: URL) {
        let fm = FileManager.default
        guard let zasoby = Bundle.main.resourceURL?.appendingPathComponent("ANIMATIONS", isDirectory: true),
              fm.fileExists(atPath: zasoby.path) else { return }
        let znacznik = anim.appendingPathComponent(".wersja_aplikacji")
        let obecna = (try? String(contentsOf: znacznik, encoding: .utf8))?.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
        var trzeba = obecna != WERSJA || !fm.fileExists(atPath: appDir.appendingPathComponent("serwer.py").path)
        // nawet przy tym samym numerze wersji: gdy któryś z plików aplikacji różni się rozmiarem od
        // wersji w paczce (np. lokalna przebudowa), zsynchronizuj całość
        if !trzeba {
            let kontrolne = ["serwer.py", "telefon.py", "web/app.js", "web/m.js", "web/m.css", "web/index.html",
                             "web/m.html", "INSTRUKCJA_DLA_CLAUDE.md"]
            for wzgledna in kontrolne {
                let a = zasoby.appendingPathComponent("APLIKACJA DO MONTAŻU/" + wzgledna)
                let b = appDir.appendingPathComponent(wzgledna)
                let sa = (try? fm.attributesOfItem(atPath: a.path)[.size] as? Int) ?? nil
                let sb = (try? fm.attributesOfItem(atPath: b.path)[.size] as? Int) ?? nil
                if sa != sb { trzeba = true; break }
            }
        }
        if trzeba {
            kopiujKatalog(zrodlo: zasoby, cel: anim, tylkoBrakujace: false)
            try? WERSJA.write(to: znacznik, atomically: true, encoding: .utf8)
        } else {
            // przy każdym starcie dociągnij nowe pliki presetów (nie nadpisując istniejących)
            let presety = zasoby.appendingPathComponent("APLIKACJA DO MONTAŻU/presety", isDirectory: true)
            let celPresety = appDir.appendingPathComponent("presety", isDirectory: true)
            if fm.fileExists(atPath: presety.path) {
                kopiujKatalog(zrodlo: presety, cel: celPresety, tylkoBrakujace: true)
            }
        }
    }

    func kopiujKatalog(zrodlo: URL, cel: URL, tylkoBrakujace: Bool) {
        let fm = FileManager.default
        try? fm.createDirectory(at: cel, withIntermediateDirectories: true)
        let pominiete: Set<String> = ["dane", "__pycache__", ".DS_Store", "korpus", "korpus.json", "szkice", "_proba_zapisu"]
        guard let enumerator = fm.enumerator(at: zrodlo, includingPropertiesForKeys: [.isDirectoryKey], options: []) else { return }
        for case let plik as URL in enumerator {
            let nazwa = plik.lastPathComponent
            if pominiete.contains(nazwa) && plik.hasDirectoryPath || ["dane", "__pycache__", "korpus", "szkice"].contains(nazwa) && plik.hasDirectoryPath {
                enumerator.skipDescendants()
                continue
            }
            if nazwa == "korpus.json" || nazwa == ".DS_Store" { continue }
            let wzgledna = String(plik.path.dropFirst(zrodlo.path.count)).trimmingCharacters(in: CharacterSet(charactersIn: "/"))
            let celPliku = cel.appendingPathComponent(wzgledna)
            let czyKatalog = (try? plik.resourceValues(forKeys: [.isDirectoryKey]).isDirectory) ?? false
            if czyKatalog {
                try? fm.createDirectory(at: celPliku, withIntermediateDirectories: true)
                continue
            }
            let presetyWzgledne = wzgledna.hasPrefix("APLIKACJA DO MONTAŻU/presety/") || wzgledna.hasPrefix("presety/")
            let pominacPlik = (tylkoBrakujace || presetyWzgledne) && fm.fileExists(atPath: celPliku.path)
            if pominacPlik { continue }
            // nie nadpisuj plików, które są identyczne (szybszy start)
            if fm.fileExists(atPath: celPliku.path),
               let a = try? Data(contentsOf: plik), let b = try? Data(contentsOf: celPliku), a == b { continue }
            try? fm.createDirectory(at: celPliku.deletingLastPathComponent(), withIntermediateDirectories: true)
            try? fm.removeItem(at: celPliku)
            try? fm.copyItem(at: plik, to: celPliku)
        }
    }

    /// Pierwsze uruchomienie: przenieś ustawienia (ostatnie projekty, model, iMessage) i korpus scenariuszy
    /// z wersji terminalowej (~/.montazysta/app). Robi się to w tle PO wczytaniu okna, bo ten folder
    /// bywa na Desktopie (macOS poprosi wtedy o dostęp do folderu, a to nie może blokować startu).
    func zasiejDaneWtle(appDir: URL) {
        let fm = FileManager.default
        let dane = appDir.appendingPathComponent("dane", isDirectory: true)
        let celUstawien = dane.appendingPathComponent("ustawienia.json")
        let korpus = appDir.appendingPathComponent("scenariusze/korpus.json")
        if fm.fileExists(atPath: celUstawien.path) && fm.fileExists(atPath: korpus.path) { return }
        DispatchQueue.global(qos: .utility).async { [weak self] in
            let stara = fm.homeDirectoryForCurrentUser.appendingPathComponent(".montazysta/app", isDirectory: true)
            var zmiana = false
            if !fm.fileExists(atPath: celUstawien.path),
               fm.fileExists(atPath: stara.appendingPathComponent("dane/ustawienia.json").path) {
                try? fm.createDirectory(at: dane, withIntermediateDirectories: true)
                try? fm.copyItem(at: stara.appendingPathComponent("dane/ustawienia.json"), to: celUstawien)
                zmiana = true
            }
            if !fm.fileExists(atPath: korpus.path),
               fm.fileExists(atPath: stara.appendingPathComponent("scenariusze/korpus.json").path) {
                try? fm.createDirectory(at: korpus.deletingLastPathComponent(), withIntermediateDirectories: true)
                try? fm.copyItem(at: stara.appendingPathComponent("scenariusze/korpus.json"), to: korpus)
                zmiana = true
            }
            if zmiana { DispatchQueue.main.async { self?.webView.reload() } }
        }
    }

    func znajdzPythona() -> String? {
        let kandydaci = [
            "/opt/homebrew/opt/python@3.14/bin/python3.14",
            "/Library/Frameworks/Python.framework/Versions/3.14/bin/python3",
            "/Library/Frameworks/Python.framework/Versions/3.13/bin/python3",
            "/Library/Frameworks/Python.framework/Versions/3.12/bin/python3",
            "/opt/homebrew/bin/python3",
            "/usr/local/bin/python3",
            "/usr/bin/python3",
        ]
        let env = srodowisko()
        var najlepszy: (String, Int)? = nil
        for py in kandydaci where zaznacz(py) {
            let (kod, _) = uruchom(py, ["-c", "import cv2, numpy, PIL, fontTools, matplotlib"], env: env)
            if kod == 0 { return py }   // pełny zestaw bibliotek
            let (kod2, _) = uruchom(py, ["-c", "import cv2, numpy, PIL"], env: env)
            if kod2 == 0 && najlepszy == nil { najlepszy = (py, 1) }
            let (kod3, _) = uruchom(py, ["-c", "import json"], env: env)
            if kod3 == 0 && najlepszy == nil { najlepszy = (py, 0) }
        }
        return najlepszy?.0
    }

    func srodowisko() -> [String: String] {
        var env = ProcessInfo.processInfo.environment
        let sciezki = ["/opt/homebrew/bin", "/usr/local/bin", "/opt/homebrew/sbin", "/usr/bin", "/bin", "/usr/sbin", "/sbin"]
        env["PATH"] = (sciezki + [env["PATH"] ?? ""]).joined(separator: ":")
        env["MONTAZYSTA_PROJEKTY"] = katalogFilmow().path
        env["PYTHONUNBUFFERED"] = "1"
        return env
    }

    func zajetyPort(_ p: Int) -> Bool {
        let fd = socket(AF_INET, SOCK_STREAM, 0)
        if fd < 0 { return true }
        defer { close(fd) }
        var opcja: Int32 = 1
        setsockopt(fd, SOL_SOCKET, SO_REUSEADDR, &opcja, socklen_t(MemoryLayout<Int32>.size))
        var adres = sockaddr_in()
        adres.sin_family = sa_family_t(AF_INET)
        adres.sin_port = in_port_t(UInt16(p).bigEndian)
        adres.sin_addr.s_addr = inet_addr("127.0.0.1")
        let wynik = withUnsafePointer(to: &adres) {
            $0.withMemoryRebound(to: sockaddr.self, capacity: 1) {
                Darwin.bind(fd, $0, socklen_t(MemoryLayout<sockaddr_in>.size))
            }
        }
        return wynik != 0
    }

    func wolnyPort() -> Int {
        for p in 8765...8890 where !zajetyPort(p) { return p }
        return 8765
    }

    func uruchomSerwer() {
        let anim = katalogWsparcia().appendingPathComponent("ANIMATIONS", isDirectory: true)
        let appDir = anim.appendingPathComponent("APLIKACJA DO MONTAŻU", isDirectory: true)
        port = wolnyPort()
        ustawStatusLadowania("Uruchamiam serwer (port \(port))…")
        let p = Process()
        p.executableURL = URL(fileURLWithPath: python)
        p.arguments = ["serwer.py", "--port", "\(port)", "--bez-przegladarki", "--host", "0.0.0.0"]
        p.currentDirectoryURL = appDir
        p.environment = srodowisko()

        let potok = Pipe()
        p.standardOutput = potok
        p.standardError = potok
        let logURL = katalogLogow().appendingPathComponent("serwer.log")
        try? FileManager.default.createDirectory(at: logURL.deletingLastPathComponent(), withIntermediateDirectories: true)
        if !FileManager.default.fileExists(atPath: logURL.path) { FileManager.default.createFile(atPath: logURL.path, contents: nil) }
        let uchwytLogu = try? FileHandle(forWritingTo: logURL)
        uchwytLogu?.seekToEndOfFile()

        potok.fileHandleForReading.readabilityHandler = { [weak self] h in
            let dane = h.availableData
            if dane.isEmpty { return }
            uchwytLogu?.write(dane)
            if let tekst = String(data: dane, encoding: .utf8) {
                DispatchQueue.main.async { self?.dopiszLog(tekst) }
            }
        }
        do { try p.run() } catch {
            ustawStatusLadowania("Nie udało się uruchomić serwera: \(error.localizedDescription)")
            return
        }
        serwer = p

        // czekaj, aż serwer odpowie na /api/stan
        let adres = URL(string: "http://127.0.0.1:\(port)/api/stan")!
        let start = Date()
        var gotowy = false
        while Date().timeIntervalSince(start) < 30 {
            if !p.isRunning { break }
            let sem = DispatchSemaphore(value: 0)
            var ok = false
            var zadanie = URLRequest(url: adres, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 2)
            zadanie.httpMethod = "GET"
            URLSession.shared.dataTask(with: zadanie) { _, odp, _ in
                if let h = odp as? HTTPURLResponse, h.statusCode == 200 { ok = true }
                sem.signal()
            }.resume()
            _ = sem.wait(timeout: .now() + 3)
            if ok { gotowy = true; break }
            usleep(250_000)
        }
        DispatchQueue.main.async { [weak self] in
            guard let self = self else { return }
            if gotowy {
                self.webView.isHidden = false
                self.widokLadowania.isHidden = true
                self.webView.load(URLRequest(url: URL(string: "http://127.0.0.1:\(self.port)/")!))
                self.okno.title = "Montażysta"
                self.pilnujNarzedzi()
                self.zasiejDaneWtle(appDir: katalogWsparcia().appendingPathComponent("ANIMATIONS/APLIKACJA DO MONTAŻU", isDirectory: true))
            } else {
                self.etykietaLadowania.stringValue = "Serwer nie wystartował. Sprawdź log (Widok → Pokaż log serwera) albo uruchom „Zainstaluj narzędzia…”."
                self.spinner.stopAnimation(nil)
                self.pokazLogi()
            }
        }
    }

    // MARK: narzędzia zewnętrzne

    func pilnujNarzedzi() {
        let env = srodowisko()
        let brak: [String] = ["ffmpeg", "claude"].filter { uruchom("/usr/bin/which", [$0], env: env).0 != 0 }
        if !brak.isEmpty {
            let a = NSAlert()
            a.messageText = "Brakuje narzędzi: \(brak.joined(separator: ", "))"
            a.informativeText = "Montażysta potrzebuje ffmpeg i Claude Code do montażu. Mogę je teraz zainstalować (Homebrew + npm). Na Twoim Macu zwykle wystarczy jedno kliknięcie."
            a.alertStyle = .warning
            a.addButton(withTitle: "Zainstaluj narzędzia")
            a.addButton(withTitle: "Później")
            if a.runModal() == .alertFirstButtonReturn { uruchomBootstrap() }
        }
    }

    func brakNarzedzi() {
        spinner.stopAnimation(nil)
        etykietaLadowania.stringValue = "Brakuje Pythona z bibliotekami (opencv, numpy, pillow)."
        let a = NSAlert()
        a.messageText = "Montażysta potrzebuje narzędzi"
        a.informativeText = "Nie znalazłem Pythona z bibliotekami potrzebnymi do montażu (opencv, numpy, pillow, fonttools, matplotlib) albo Homebrew nie ma czego naprawić. Uruchom instalator: doinstaluje Homebrew (jeśli brak), Pythona, ffmpeg, Claude Code, HyperFrames i lokalny model transkrypcji."
        a.addButton(withTitle: "Zainstaluj narzędzia")
        a.addButton(withTitle: "Zakończ")
        if a.runModal() == .alertFirstButtonReturn {
            uruchomBootstrap(poZakonczeniu: { [weak self] in
                self?.spinner.startAnimation(nil)
                DispatchQueue.global(qos: .userInitiated).async { self?.przygotujIUruchom() }
            })
        } else {
            NSApp.terminate(nil)
        }
    }

    func uruchomBootstrap(poZakonczeniu: (() -> Void)? = nil) {
        guard let skrypt = Bundle.main.url(forResource: "bootstrap", withExtension: "sh") else {
            let a = NSAlert(); a.messageText = "Brak skryptu instalacyjnego"; a.runModal(); return
        }
        if let istniejacy = oknoBootstrap { istniejacy.makeKeyAndOrderFront(nil); return }
        let w = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 760, height: 480),
                         styleMask: [.titled, .closable, .resizable], backing: .buffered, defer: false)
        w.title = "Instalacja narzędzi"
        w.center()
        let scroll = NSScrollView(frame: w.contentView!.bounds)
        scroll.autoresizingMask = [.width, .height]
        scroll.hasVerticalScroller = true
        let tv = NSTextView(frame: scroll.bounds)
        tv.isEditable = false
        tv.font = NSFont.monospacedSystemFont(ofSize: 11.5, weight: .regular)
        tv.autoresizingMask = [.width]
        tv.string = "Instaluję narzędzia Montażysty (to może potrwać kilka minut)…\n\n"
        scroll.documentView = tv
        w.contentView!.addSubview(scroll)
        tekstBootstrap = tv
        oknoBootstrap = w
        w.makeKeyAndOrderFront(nil)

        let p = Process()
        p.executableURL = URL(fileURLWithPath: "/bin/zsh")
        p.arguments = [skrypt.path]
        p.environment = srodowisko()
        let potok = Pipe()
        p.standardOutput = potok
        p.standardError = potok
        potok.fileHandleForReading.readabilityHandler = { [weak self] h in
            let d = h.availableData
            if d.isEmpty { return }
            if let t = String(data: d, encoding: .utf8) {
                DispatchQueue.main.async { self?.dopiszBootstrap(t) }
            }
        }
        p.terminationHandler = { [weak self] proc in
            DispatchQueue.main.async {
                self?.bootstrapProces = nil
                self?.dopiszBootstrap("\n— instalator zakończony (kod \(proc.terminationStatus)) —\n")
                guard let self = self else { return }
                if proc.terminationStatus == 0 {
                    let a = NSAlert()
                    a.messageText = "Narzędzia zainstalowane"
                    a.informativeText = "Jeśli Claude Code nie jest jeszcze zalogowany: otwórz Terminal, wpisz `claude` i zaloguj się na swoje konto claude.ai. Potem Montażysta uruchomi się od nowa."
                    a.addButton(withTitle: "Uruchom ponownie")
                    a.addButton(withTitle: "Otwórz Terminal z claude")
                    a.addButton(withTitle: "Zamknij")
                    let r = a.runModal()
                    if r == .alertFirstButtonReturn {
                        self.oknoBootstrap?.close(); self.oknoBootstrap = nil
                        self.zatrzymajSerwer()
                        DispatchQueue.global(qos: .userInitiated).async { self.przygotujIUruchom() }
                    } else if r == .alertSecondButtonReturn {
                        self.otworzTerminalClaude()
                    }
                    poZakonczeniu?()
                } else {
                    self.dopiszBootstrap("\nInstalator się nie powiódł — szczegóły wyżej.\n")
                }
            }
        }
        do { try p.run(); bootstrapProces = p } catch {
            dopiszBootstrap("Nie udało się uruchomić instalatora: \(error.localizedDescription)\n")
        }
    }

    func otworzTerminalClaude() {
        let skrypt = "tell application \"Terminal\"\nactivate\ndo script \"clear; echo 'Wpisz: claude  — a potem zaloguj się na swoje konto claude.ai'; echo''\"\nend tell"
        if let s = NSAppleScript(source: skrypt) { var err: NSDictionary?; s.executeAndReturnError(&err) }
    }

    func dopiszBootstrap(_ tekst: String) {
        guard let tv = tekstBootstrap else { return }
        tv.string += tekst
        tv.scrollToEndOfDocument(nil)
    }

    // MARK: log serwera

    func dopiszLog(_ tekst: String) {
        guard let tv = tekstLogow else { return }
        tv.string += tekst
        tv.scrollToEndOfDocument(nil)
    }

    func pokazLogi() {
        if oknoLogow == nil {
            let w = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 820, height: 520),
                             styleMask: [.titled, .closable, .resizable], backing: .buffered, defer: false)
            w.title = "Log serwera"
            w.center()
            let scroll = NSScrollView(frame: w.contentView!.bounds)
            scroll.autoresizingMask = [.width, .height]
            scroll.hasVerticalScroller = true
            let tv = NSTextView(frame: scroll.bounds)
            tv.isEditable = false
            tv.font = NSFont.monospacedSystemFont(ofSize: 11, weight: .regular)
            tv.autoresizingMask = [.width]
            if let dane = try? String(contentsOf: katalogLogow().appendingPathComponent("serwer.log"), encoding: .utf8) {
                tv.string = String(dane.suffix(40_000))
            }
            scroll.documentView = tv
            w.contentView!.addSubview(scroll)
            tekstLogow = tv
            oknoLogow = w
        }
        oknoLogow?.makeKeyAndOrderFront(nil)
    }

    // MARK: aktualizacje (GitHub Releases)

    func sprawdzAktualizacje(cicho: Bool) {
        guard let url = URL(string: "https://api.github.com/repos/\(REPO)/releases/latest") else { return }
        var req = URLRequest(url: url, timeoutInterval: 12)
        req.setValue("Montazysta/\(WERSJA)", forHTTPHeaderField: "User-Agent")
        req.setValue("application/vnd.github+json", forHTTPHeaderField: "Accept")
        URLSession.shared.dataTask(with: req) { [weak self] dane, _, _ in
            guard let self = self, let dane = dane,
                  let json = try? JSONSerialization.jsonObject(with: dane) as? [String: Any],
                  let tag = json["tag_name"] as? String else {
                if !cicho { DispatchQueue.main.async {
                    let a = NSAlert(); a.messageText = "Nie udało się sprawdzić aktualizacji"; a.informativeText = "Spróbuj ponownie za chwilę (potrzebny internet)."; a.runModal()
                } }
                return
            }
            guard porownajWersje(tag, WERSJA) > 0 else {
                if !cicho { DispatchQueue.main.async {
                    let a = NSAlert(); a.messageText = "Masz najnowszą wersję (\(WERSJA))"; a.runModal()
                } }
                return
            }
            let asset = (json["assets"] as? [[String: Any]] ?? []).first {
                (($0["name"] as? String) ?? "").lowercased().hasSuffix(".dmg")
            }
            guard let adres = asset?["browser_download_url"] as? String, let urlDmg = URL(string: adres) else { return }
            DispatchQueue.main.async {
                let a = NSAlert()
                a.messageText = "Dostępna nowa wersja \(tag)"
                a.informativeText = "Pobrać i zainstalować teraz? Aplikacja zamknie się na chwilę i otworzy ponownie w nowej wersji. Twoje projekty i ustawienia zostaną."
                a.addButton(withTitle: "Pobierz i zainstaluj")
                a.addButton(withTitle: "Później")
                if a.runModal() == .alertFirstButtonReturn { self.pobierzIAktualizuj(urlDmg, wersja: tag) }
            }
        }.resume()
    }

    func pobierzIAktualizuj(_ url: URL, wersja: String) {
        let a = NSAlert(); a.messageText = "Pobieram aktualizację \(wersja)…"
        a.informativeText = "To chwilę potrwa. Nie zamykaj aplikacji."
        a.addButton(withTitle: "OK")
        // okno postępu
        let w = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 380, height: 130), styleMask: [.titled], backing: .buffered, defer: false)
        w.title = "Aktualizacja Montażysty"
        w.center()
        let pasek = NSProgressIndicator(frame: NSRect(x: 24, y: 50, width: 332, height: 20))
        pasek.isIndeterminate = true
        pasek.startAnimation(nil)
        let label = NSTextField(labelWithString: "Pobieram wersję \(wersja)…")
        label.frame = NSRect(x: 24, y: 78, width: 332, height: 20)
        w.contentView!.addSubview(label)
        w.contentView!.addSubview(pasek)
        w.makeKeyAndOrderFront(nil)
        var req = URLRequest(url: url)
        req.setValue("Montazysta/\(WERSJA)", forHTTPHeaderField: "User-Agent")
        URLSession.shared.downloadTask(with: req) { [weak self] tmp, _, blad in
            DispatchQueue.main.async {
                w.close()
                guard let self = self, let tmp = tmp else {
                    let e = NSAlert(); e.messageText = "Nie udało się pobrać aktualizacji"; e.informativeText = blad?.localizedDescription ?? ""; e.runModal(); return
                }
                let dmg = FileManager.default.temporaryDirectory.appendingPathComponent("Montazysta-\(wersja).dmg")
                try? FileManager.default.removeItem(at: dmg)
                do { try FileManager.default.moveItem(at: tmp, to: dmg) } catch {
                    let e = NSAlert(); e.messageText = "Nie udało się zapisać aktualizacji"; e.informativeText = error.localizedDescription; e.runModal(); return
                }
                self.zainstalujDmg(dmg)
            }
        }.resume()
    }

    func zainstalujDmg(_ dmg: URL) {
        let fm = FileManager.default
        let obecna = Bundle.main.bundleURL
        let rodzic = obecna.deletingLastPathComponent()
        if !fm.isWritableFile(atPath: rodzic.path) {
            NSWorkspace.shared.open(dmg)
            let a = NSAlert(); a.messageText = "Przeciągnij Montażystę do Aplikacji"
            a.informativeText = "Nowa wersja otworzyła się w Finderze. Zamknij tę aplikację, przeciągnij nową do folderu Aplikacje i uruchom ją."
            a.runModal(); NSApp.terminate(nil); return
        }
        let mnt = fm.temporaryDirectory.appendingPathComponent("montazysta-mnt-\(UUID().uuidString)")
        let staging = fm.temporaryDirectory.appendingPathComponent("montazysta-new-\(UUID().uuidString)")
        let skrypt = """
        set -e
        mkdir -p "\(mnt.path)"
        hdiutil attach -nobrowse -readonly -mountpoint "\(mnt.path)" "\(dmg.path)" >/dev/null
        rm -rf "\(staging.path)"
        ditto "\(mnt.path)/Montazysta.app" "\(staging.path)"
        hdiutil detach "\(mnt.path)" -quiet || true
        rm -rf "\(obecna.path)"
        ditto "\(staging.path)" "\(obecna.path)"
        xattr -dr com.apple.quarantine "\(obecna.path)" 2>/dev/null || true
        open "\(obecna.path)"
        rm -rf "\(staging.path)" "\(dmg.path)"
        """
        let plik = fm.temporaryDirectory.appendingPathComponent("montazysta-update.sh")
        // instalacja po zamknięciu bieżącej aplikacji
        let opakowanie = "sleep 2\n\(skrypt)\n"
        try? opakowanie.write(to: plik, atomically: true, encoding: .utf8)
        let p = Process()
        p.executableURL = URL(fileURLWithPath: "/bin/sh")
        p.arguments = ["-c", "(/bin/sh \"\(plik.path)\" >/tmp/montazysta-update.log 2>&1 &)"]
        try? p.run()
        okno.orderOut(nil)
        NSApp.terminate(nil)
    }

    // MARK: WKNavigationDelegate

    func webView(_ webView: WKWebView, decidePolicyFor navigationAction: WKNavigationAction, decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        if let url = navigationAction.request.url {
            let schemat = url.scheme?.lowercased() ?? ""
            if schemat == "http" || schemat == "https" {
                let host = url.host?.lowercased() ?? ""
                if host != "127.0.0.1" && host != "localhost" {
                    NSWorkspace.shared.open(url)
                    decisionHandler(.cancel)
                    return
                }
            } else if schemat != "about" && schemat != "blob" && schemat != "data" {
                NSWorkspace.shared.open(url)
                decisionHandler(.cancel)
                return
            }
        }
        if navigationAction.shouldPerformDownload {
            decisionHandler(.download)
        } else {
            decisionHandler(.allow)
        }
    }

    func webView(_ webView: WKWebView, decidePolicyFor navigationResponse: WKNavigationResponse, decisionHandler: @escaping (WKNavigationResponsePolicy) -> Void) {
        if !navigationResponse.canShowMIMEType { decisionHandler(.download) }
        else { decisionHandler(.allow) }
    }

    func webView(_ webView: WKWebView, navigationResponse: WKNavigationResponse, didBecome download: WKDownload) { download.delegate = self }
    func webView(_ webView: WKWebView, navigationAction: WKNavigationAction, didBecome download: WKDownload) { download.delegate = self }

    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
        if (error as NSError).code == NSURLErrorCancelled { return }
    }

    // MARK: WKUIDelegate (okna wyboru plików, alerty, confirm, prompt)

    func webView(_ webView: WKWebView, runOpenPanelWith parameters: WKOpenPanelParameters, initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping ([URL]?) -> Void) {
        let panel = NSOpenPanel()
        panel.canChooseFiles = true
        panel.canChooseDirectories = parameters.allowsDirectories
        panel.allowsMultipleSelection = parameters.allowsMultipleSelection
        panel.beginSheetModal(for: okno) { odp in
            completionHandler(odp == .OK ? panel.urls : nil)
        }
    }

    func webView(_ webView: WKWebView, runJavaScriptAlertPanelWithMessage message: String, initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping () -> Void) {
        let a = NSAlert(); a.messageText = "Montażysta"; a.informativeText = message; a.addButton(withTitle: "OK")
        a.beginSheetModal(for: okno) { _ in completionHandler() }
    }

    func webView(_ webView: WKWebView, runJavaScriptConfirmPanelWithMessage message: String, initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping (Bool) -> Void) {
        let a = NSAlert(); a.messageText = "Montażysta"; a.informativeText = message
        a.addButton(withTitle: "OK"); a.addButton(withTitle: "Anuluj")
        a.beginSheetModal(for: okno) { odp in completionHandler(odp == .alertFirstButtonReturn) }
    }

    func webView(_ webView: WKWebView, runJavaScriptTextInputPanelWithPrompt prompt: String, defaultText: String?, initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping (String?) -> Void) {
        let a = NSAlert(); a.messageText = "Montażysta"; a.informativeText = prompt
        let pole = NSTextField(frame: NSRect(x: 0, y: 0, width: 280, height: 24))
        pole.stringValue = defaultText ?? ""
        a.accessoryView = pole
        a.addButton(withTitle: "OK"); a.addButton(withTitle: "Anuluj")
        a.beginSheetModal(for: okno) { odp in
            completionHandler(odp == .alertFirstButtonReturn ? pole.stringValue : nil)
        }
    }

    // MARK: WKDownloadDelegate

    func download(_ download: WKDownload, decideDestinationUsing response: URLResponse, suggestedFilename: String, completionHandler: @escaping (URL?) -> Void) {
        let fm = FileManager.default
        let pobrane = fm.urls(for: .downloadsDirectory, in: .userDomainMask)[0]
        var cel = pobrane.appendingPathComponent(suggestedFilename.isEmpty ? "film.mp4" : suggestedFilename)
        let rdzen = cel.deletingPathExtension().lastPathComponent, ext = cel.pathExtension
        var n = 2
        while fm.fileExists(atPath: cel.path) {
            cel = pobrane.appendingPathComponent("\(rdzen) \(n).\(ext)"); n += 1
        }
        completionHandler(cel)
    }

    func downloadDidFinish(_ download: WKDownload) {
        if let url = download.originalRequest?.url?.absoluteString { _ = url }
        NSSound(named: "Glass")?.play()
    }
}

// MARK: - start

let aplikacja = NSApplication.shared
let delegat = AppDelegate()
aplikacja.delegate = delegat
aplikacja.setActivationPolicy(.regular)
aplikacja.run()
