// Gdzie jest twarz w ujęciu: kilka klatek z wideo → największa twarz w każdej
// (Vision, lokalnie, bez internetu). Generator używa tego do kadru Division,
// żeby twarz siedziała na środku dolnej połówki (LEKCJE §32).
//
// Kompilacja (raz):  swiftc -O twarz.swift -o twarz
// Użycie:            ./twarz WIDEO.mp4 [ILE_KLATEK]
// Wynik (stdout):    JSON [{"t": s, "x": px, "y": px, "w": px, "h": px}, …]  (lewy górny róg, piksele wideo)

import AVFoundation
import Vision

let a = CommandLine.arguments
guard a.count >= 2 else {
    FileHandle.standardError.write("użycie: twarz WIDEO [ILE_KLATEK]\n".data(using: .utf8)!)
    exit(2)
}
let ile = a.count > 2 ? max(Int(a[2]) ?? 8, 1) : 8
let zasob = AVURLAsset(url: URL(fileURLWithPath: a[1]))
let dl = CMTimeGetSeconds(zasob.duration)
let gen = AVAssetImageGenerator(asset: zasob)
gen.appliesPreferredTrackTransform = true
gen.requestedTimeToleranceBefore = CMTime(value: 1, timescale: 10)
gen.requestedTimeToleranceAfter = CMTime(value: 1, timescale: 10)

var wynik: [[String: Double]] = []
for k in 0..<ile {
    let t = dl * (Double(k) + 0.5) / Double(ile)
    guard let obraz = try? gen.copyCGImage(at: CMTime(seconds: t, preferredTimescale: 600), actualTime: nil) else { continue }
    let W = Double(obraz.width), H = Double(obraz.height)
    let zadanie = VNDetectFaceRectanglesRequest()
    try? VNImageRequestHandler(cgImage: obraz, options: [:]).perform([zadanie])
    // największa twarz = mówiący; Vision liczy od lewego DOLNEGO rogu, w ułamkach
    guard let f = (zadanie.results ?? []).max(by: { $0.boundingBox.width < $1.boundingBox.width }) else { continue }
    let b = f.boundingBox
    wynik.append(["t": t, "x": b.minX * W, "y": (1 - b.maxY) * H, "w": b.width * W, "h": b.height * H])
}
let dane = try! JSONSerialization.data(withJSONObject: wynik)
print(String(data: dane, encoding: .utf8)!)
