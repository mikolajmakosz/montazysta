// Twarze na klatkach (Apple Vision, lokalnie): dla każdego pliku PNG/JPG największa twarz jako ułamek kadru.
// Kompilacja (raz, robi to obraz.py):  swiftc -O twarze.swift -o twarze
// Użycie:  ./twarze klatka1.png klatka2.png …   →  JSON [{"plik": …, "twarz": 0.031, "x": 0.52}, …]
// (x = środek twarzy w poziomie, 0–1; twarz = pole największej twarzy / pole kadru)
import Foundation
import Vision

var wynik: [[String: Any]] = []
for p in CommandLine.arguments.dropFirst() {
    let url = URL(fileURLWithPath: p)
    let zadanie = VNDetectFaceRectanglesRequest()
    try? VNImageRequestHandler(url: url, options: [:]).perform([zadanie])
    if let f = (zadanie.results ?? []).max(by: { $0.boundingBox.width * $0.boundingBox.height
                                                < $1.boundingBox.width * $1.boundingBox.height }) {
        let b = f.boundingBox
        wynik.append(["plik": p, "twarz": Double(b.width * b.height), "x": Double(b.midX)])
    } else {
        wynik.append(["plik": p, "twarz": 0.0, "x": 0.5])
    }
}
print(String(data: try! JSONSerialization.data(withJSONObject: wynik), encoding: .utf8)!)
