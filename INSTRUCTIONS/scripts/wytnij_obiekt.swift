// Wycina główny obiekt ze zdjęcia (Apple Vision, foreground instance mask, macOS 14+) → PNG z przezroczystością.
// Kompilacja (raz): swiftc -O wytnij_obiekt.swift -o wytnij_obiekt   Użycie: ./wytnij_obiekt zdjecie.png wynik.png
// 30.11 (ZASADY GETAFE): białe skarpetki na białym tle wycięte w całości (remove-background tego nie umiał).
import Foundation
import Vision
import CoreImage
import AppKit
let a = CommandLine.arguments
guard a.count == 3, let img = CIImage(contentsOf: URL(fileURLWithPath: a[1])) else { print("użycie: wytnij_obiekt WE WY.png"); exit(2) }
let req = VNGenerateForegroundInstanceMaskRequest()
let h = VNImageRequestHandler(ciImage: img)
try h.perform([req])
guard let r = req.results?.first else { print("brak obiektu"); exit(1) }
let buf = try r.generateMaskedImage(ofInstances: r.allInstances, from: h, croppedToInstancesExtent: true)
let out = CIImage(cvPixelBuffer: buf)
let ctx = CIContext()
try ctx.writePNGRepresentation(of: out, to: URL(fileURLWithPath: a[2]), format: .RGBA8, colorSpace: CGColorSpace(name: CGColorSpace.sRGB)!)
print("ok", out.extent.width, out.extent.height, "instancje", r.allInstances.count)
