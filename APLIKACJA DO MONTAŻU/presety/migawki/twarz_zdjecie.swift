// Twarze na zdjęciach (Apple Vision). Wypisuje JSON: [{"plik","w","h","twarze":[{"x","y","w","h"}]}],
// współrzędne w pikselach od lewego górnego rogu, twarze od największej.
import Foundation
import Vision
import ImageIO

var wynik: [[String: Any]] = []
for sciezka in CommandLine.arguments.dropFirst() {
    let url = URL(fileURLWithPath: sciezka)
    guard let zr = CGImageSourceCreateWithURL(url as CFURL, nil),
          let obraz = CGImageSourceCreateImageAtIndex(zr, 0, [kCGImageSourceShouldAllowFloat: false] as CFDictionary) else {
        wynik.append(["plik": sciezka, "blad": "nie da się otworzyć"]); continue
    }
    // orientacja z EXIF (zdjęcia z telefonu): współrzędne mają pasować do obróconego obrazu, jak w PIL exif_transpose
    let wl = CGImageSourceCopyPropertiesAtIndex(zr, 0, nil) as? [CFString: Any]
    let orient = CGImagePropertyOrientation(rawValue: (wl?[kCGImagePropertyOrientation] as? UInt32) ?? 1) ?? .up
    let obrocone = [.left, .right, .leftMirrored, .rightMirrored].contains(orient)
    let W = Double(obrocone ? obraz.height : obraz.width), H = Double(obrocone ? obraz.width : obraz.height)
    let zadanie = VNDetectFaceRectanglesRequest()
    try? VNImageRequestHandler(cgImage: obraz, orientation: orient, options: [:]).perform([zadanie])
    var twarze = (zadanie.results ?? [])
        .map { b -> [String: Double] in
            let r = b.boundingBox
            return ["x": r.minX * W, "y": (1 - r.maxY) * H, "w": r.width * W, "h": r.height * H]
        }
        .sorted { $0["w"]! * $0["h"]! > $1["w"]! * $1["h"]! }
    // czubek głowy (z włosami) nad największą twarzą: maska sylwetki człowieka, pas szerokości 60% twarzy,
    // idziemy w górę od góry twarzy, dopóki w pasie jest jeszcze sylwetka
    if !twarze.isEmpty {
        let seg = VNGeneratePersonSegmentationRequest()
        seg.qualityLevel = .accurate
        seg.outputPixelFormat = kCVPixelFormatType_OneComponent8
        try? VNImageRequestHandler(cgImage: obraz, orientation: orient, options: [:]).perform([seg])
        if let maska = seg.results?.first?.pixelBuffer {
            CVPixelBufferLockBaseAddress(maska, .readOnly)
            let mw = CVPixelBufferGetWidth(maska), mh = CVPixelBufferGetHeight(maska)
            let wiersz = CVPixelBufferGetBytesPerRow(maska)
            let px = CVPixelBufferGetBaseAddress(maska)!.assumingMemoryBound(to: UInt8.self)
            let t = twarze[0]
            let x0 = max(Int((t["x"]! + 0.2 * t["w"]!) / W * Double(mw)), 0)
            let x1 = min(Int((t["x"]! + 0.8 * t["w"]!) / W * Double(mw)), mw - 1)
            var y = min(Int((t["y"]! + 0.3 * t["h"]!) / H * Double(mh)), mh - 1)
            var gora = y
            while y >= 0 && x1 > x0 {
                var ile = 0
                for x in x0...x1 where px[y * wiersz + x] > 127 { ile += 1 }
                if Double(ile) < 0.15 * Double(x1 - x0 + 1) { break }
                gora = y; y -= 1
            }
            CVPixelBufferUnlockBaseAddress(maska, .readOnly)
            twarze[0]["glowa"] = Double(gora) / Double(mh) * H
        }
    }
    wynik.append(["plik": sciezka, "w": W, "h": H, "twarze": twarze])
}
let dane = try! JSONSerialization.data(withJSONObject: wynik, options: [])
print(String(data: dane, encoding: .utf8)!)
