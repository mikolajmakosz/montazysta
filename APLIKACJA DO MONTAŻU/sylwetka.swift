// Maska sylwetki człowieka (Apple Vision) dla miniaturki: sylwetka wejscie.png maska.png
// Biel = człowiek, czerń = reszta, w rozmiarze wejścia. miniaturka.py porównuje ją z wycięciem tła,
// żeby złapać herb, logo albo napis, które remove-background zostawił za postacią (2.11, Diomande).
import Foundation
import Vision
import ImageIO
import CoreImage
import UniformTypeIdentifiers

let arg = CommandLine.arguments
guard arg.count == 3,
      let zr = CGImageSourceCreateWithURL(URL(fileURLWithPath: arg[1]) as CFURL, nil),
      let obraz = CGImageSourceCreateImageAtIndex(zr, 0, nil) else {
    FileHandle.standardError.write("użycie: sylwetka wejscie.png maska.png\n".data(using: .utf8)!)
    exit(1)
}
let zadanie = VNGeneratePersonSegmentationRequest()
zadanie.qualityLevel = .accurate
zadanie.outputPixelFormat = kCVPixelFormatType_OneComponent8
try VNImageRequestHandler(cgImage: obraz, options: [:]).perform([zadanie])
guard let bufor = zadanie.results?.first?.pixelBuffer else {
    FileHandle.standardError.write("brak maski\n".data(using: .utf8)!)
    exit(2)
}
var maska = CIImage(cvPixelBuffer: bufor)
maska = maska.transformed(by: CGAffineTransform(scaleX: CGFloat(obraz.width) / maska.extent.width,
                                                y: CGFloat(obraz.height) / maska.extent.height))
let ctx = CIContext()
guard let cg = ctx.createCGImage(maska, from: CGRect(x: 0, y: 0, width: obraz.width, height: obraz.height)),
      let cel = CGImageDestinationCreateWithURL(URL(fileURLWithPath: arg[2]) as CFURL,
                                                UTType.png.identifier as CFString, 1, nil) else { exit(3) }
CGImageDestinationAddImage(cel, cg, nil)
exit(CGImageDestinationFinalize(cel) ? 0 : 4)
