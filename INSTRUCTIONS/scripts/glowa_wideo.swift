// Maska człowieka dla każdej klatki wideo (Apple Vision, lokalnie) — do układu „karta”, w którym głowa
// mówiącego wystaje nad zaokrągloną kartę z nagraniem (wzór: youtube.com/shorts/UEO8euMleTk, 5.11.2026).
// Vision wycina włosy dużo czyściej niż hyperframes remove-background (5.11: remove-background zostawiał
// przy włosach płat ściany i pasek lampy). VNSequenceRequestHandler wygładza maskę między klatkami.
//
// Kompilacja (raz):  swiftc -O glowa_wideo.swift -o glowa_wideo
// Użycie:            ./glowa_wideo WIDEO.mp4 WYSOKOSC_PASA > maski.raw
// Wynik (stdout):    dla każdej klatki szerokość × WYSOKOSC_PASA bajtów (8 bit, 255 = człowiek),
//                    górny pas klatki, wiersze od góry. Na stderr: „klatki N”.

import AVFoundation
import CoreImage
import Vision

//                    ./glowa_wideo WIDEO czubek   → JSON [y czubka głowy w px źródła, …] z ~8 klatek
//                    (najwyższy wiersz, w którym maska człowieka ma >6 px; do kadru karty)

let a = CommandLine.arguments
let czubek = a.count == 3 && a[2] == "czubek"
guard a.count == 3, czubek || (Int(a[2]) ?? 0) > 0 else {
    FileHandle.standardError.write("użycie: glowa_wideo WIDEO WYSOKOSC_PASA | czubek\n".data(using: .utf8)!)
    exit(2)
}
let pas = czubek ? 0 : Int(a[2])!
let zasob = AVURLAsset(url: URL(fileURLWithPath: a[1]))
guard let sciezka = zasob.tracks(withMediaType: .video).first,
      let czytnik = try? AVAssetReader(asset: zasob) else {
    FileHandle.standardError.write("nie mogę otworzyć wideo\n".data(using: .utf8)!)
    exit(3)
}
let wyjscie = AVAssetReaderTrackOutput(track: sciezka, outputSettings: [
    kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA])
wyjscie.alwaysCopiesSampleData = false
czytnik.add(wyjscie)
czytnik.startReading()

let zadanie = VNGeneratePersonSegmentationRequest()
zadanie.qualityLevel = .accurate
zadanie.outputPixelFormat = kCVPixelFormatType_OneComponent8
let sekwencja = VNSequenceRequestHandler()
let ctx = CIContext(options: [.workingColorSpace: NSNull(), .outputColorSpace: NSNull()])
let stdout = FileHandle.standardOutput
var n = 0
var bufor = [UInt8]()
var poprzednia = [UInt8]()

if czubek {
    let wszystkie = max(Int(CMTimeGetSeconds(zasob.duration) * Double(sciezka.nominalFrameRate)), 1)
    let co = max(wszystkie / 8, 1)
    var wyniki: [Int] = []
    while let probka = wyjscie.copyNextSampleBuffer() {
        defer { n += 1 }
        guard n % co == co / 2, let klatka = CMSampleBufferGetImageBuffer(probka) else { continue }
        let W = CVPixelBufferGetWidth(klatka), H = CVPixelBufferGetHeight(klatka)
        let z = VNGeneratePersonSegmentationRequest()
        z.qualityLevel = .accurate
        z.outputPixelFormat = kCVPixelFormatType_OneComponent8
        guard (try? VNImageRequestHandler(cvPixelBuffer: klatka, options: [:]).perform([z])) != nil,
              let m = z.results?.first?.pixelBuffer else { continue }
        var maska = CIImage(cvPixelBuffer: m)
        maska = maska.transformed(by: CGAffineTransform(scaleX: CGFloat(W) / maska.extent.width,
                                                        y: CGFloat(H) / maska.extent.height))
        var pelna = [UInt8](repeating: 0, count: W * H)
        pelna.withUnsafeMutableBytes { p in
            ctx.render(maska, toBitmap: p.baseAddress!, rowBytes: W,
                       bounds: CGRect(x: 0, y: 0, width: W, height: H), format: .L8, colorSpace: nil)
        }
        for y in 0..<H {
            var ile = 0
            for x in 0..<W where pelna[y * W + x] > 128 { ile += 1 }
            if ile > 6 { wyniki.append(y); break }
        }
    }
    print("[" + wyniki.map(String.init).joined(separator: ", ") + "]")
    exit(0)
}

while let probka = wyjscie.copyNextSampleBuffer() {
    guard let klatka = CMSampleBufferGetImageBuffer(probka) else { continue }
    let W = CVPixelBufferGetWidth(klatka), H = CVPixelBufferGetHeight(klatka)
    let h = min(pas, H)
    if bufor.count != W * pas { bufor = [UInt8](repeating: 0, count: W * pas) }
    do {
        try sekwencja.perform([zadanie], on: klatka)
        if let m = zadanie.results?.first?.pixelBuffer {
            var maska = CIImage(cvPixelBuffer: m)
            maska = maska.transformed(by: CGAffineTransform(scaleX: CGFloat(W) / maska.extent.width,
                                                            y: CGFloat(H) / maska.extent.height))
            // CIImage ma początek układu na dole: górny pas klatki to y od H-h do H
            bufor.withUnsafeMutableBytes { p in
                ctx.render(maska, toBitmap: p.baseAddress!, rowBytes: W,
                           bounds: CGRect(x: 0, y: H - h, width: W, height: h), format: .L8, colorSpace: nil)
            }
        } else {
            for i in 0..<bufor.count { bufor[i] = 0 }
        }
    } catch {
        for i in 0..<bufor.count { bufor[i] = 0 }
    }
    // 4.12 (BUTY-AUTA): sekwencja Vision potrafi oddać PUSTĄ maskę na pierwszej klatce (rozgrzewanie)
    // albo pojedynczej klatce w środku → wycięta postać znikała na 1 klatkę na każdym cięciu („przeskok”).
    // Pusta maska: pierwsza klatka liczona jeszcze raz bez sekwencji, każda następna bierze maskę poprzedniej.
    if !bufor.contains(where: { $0 > 128 }) {
        if n == 0 {
            let z = VNGeneratePersonSegmentationRequest()
            z.qualityLevel = .accurate
            z.outputPixelFormat = kCVPixelFormatType_OneComponent8
            if (try? VNImageRequestHandler(cvPixelBuffer: klatka, options: [:]).perform([z])) != nil,
               let m = z.results?.first?.pixelBuffer {
                var maska = CIImage(cvPixelBuffer: m)
                maska = maska.transformed(by: CGAffineTransform(scaleX: CGFloat(W) / maska.extent.width,
                                                                y: CGFloat(H) / maska.extent.height))
                bufor.withUnsafeMutableBytes { p in
                    ctx.render(maska, toBitmap: p.baseAddress!, rowBytes: W,
                               bounds: CGRect(x: 0, y: H - h, width: W, height: h), format: .L8, colorSpace: nil)
                }
            }
        } else if !poprzednia.isEmpty {
            bufor = poprzednia
        }
    }
    poprzednia = bufor
    stdout.write(Data(bufor))
    n += 1
}
FileHandle.standardError.write("klatki \(n)\n".data(using: .utf8)!)
exit(czytnik.status == .completed ? 0 : 4)
