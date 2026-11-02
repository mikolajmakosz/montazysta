// Wycinek nagrania z iPhone'a (HDR, HLG) → SDR BT.709 z mapowaniem tonów Apple,
// z zachowaniem 60 kl/s.
//
// Dlaczego nie ffmpeg / Chrome: ten ffmpeg nie ma zscale, a mapowanie w
// Chrome (HyperFrames --sdr) wychodzi o ~60% jaśniejsze i o ~33% mniej
// nasycone niż to, co pokazuje telefon — wyprany, „czarno-biały" obraz
// (LEKCJE §15). Dlaczego nie avconvert: jego presety H.264 robią SDR, ale
// obcinają klatkaż do 30 kl/s.
//
// Kompilacja (raz):  swiftc -O sdr_apple.swift -o sdr_apple
// Użycie:            ./sdr_apple WEJŚCIE.MOV WYJŚCIE.mov START_S DŁUGOŚĆ_S [FPS]

import AVFoundation

let a = CommandLine.arguments
guard a.count >= 5, let start = Double(a[3]), let dl = Double(a[4]) else {
    FileHandle.standardError.write("użycie: sdr_apple WEJŚCIE WYJŚCIE START DŁUGOŚĆ [FPS]\n".data(using: .utf8)!)
    exit(2)
}
let fps = a.count > 5 ? Int32(a[5]) ?? 60 : 60
let zrodlo = AVURLAsset(url: URL(fileURLWithPath: a[1]))
let cel = URL(fileURLWithPath: a[2])
try? FileManager.default.removeItem(at: cel)

// kompozycja z właściwości źródła przenosi też obrót z metadanych telefonu
let kompozycja = AVMutableVideoComposition(propertiesOf: zrodlo)
kompozycja.frameDuration = CMTime(value: 1, timescale: fps)
kompozycja.colorPrimaries = AVVideoColorPrimaries_ITU_R_709_2
kompozycja.colorTransferFunction = AVVideoTransferFunction_ITU_R_709_2
kompozycja.colorYCbCrMatrix = AVVideoYCbCrMatrix_ITU_R_709_2

guard let eksport = AVAssetExportSession(asset: zrodlo, presetName: AVAssetExportPresetHighestQuality) else {
    FileHandle.standardError.write("nie udało się utworzyć eksportu\n".data(using: .utf8)!)
    exit(1)
}
eksport.videoComposition = kompozycja
eksport.outputURL = cel
eksport.outputFileType = .mov
eksport.timeRange = CMTimeRange(start: CMTime(seconds: start, preferredTimescale: 60000),
                                duration: CMTime(seconds: dl, preferredTimescale: 60000))

let koniec = DispatchSemaphore(value: 0)
eksport.exportAsynchronously { koniec.signal() }
koniec.wait()

if eksport.status != .completed {
    FileHandle.standardError.write("eksport nieudany: \(eksport.error?.localizedDescription ?? "?")\n".data(using: .utf8)!)
    exit(1)
}
print("ok \(a[2])")
