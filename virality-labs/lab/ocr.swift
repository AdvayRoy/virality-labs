import Foundation
import Vision

// One process per asset. Never submit images to a network service.
var seen = Set<String>()
var text = [String]()
for name in CommandLine.arguments.dropFirst() {
    let input = VNImageRequestHandler(url: URL(fileURLWithPath:name))
    let request = VNRecognizeTextRequest()
    request.recognitionLevel = .accurate
    request.usesLanguageCorrection = false
    try input.perform([request])
    for row in request.results ?? [] {
        guard let item = row.topCandidates(1).first, item.confidence > 0.6 else { continue }
        let line = item.string.trimmingCharacters(in: .whitespacesAndNewlines)
        if line.count > 1 && seen.insert(line.lowercased()).inserted { text.append(line) }
    }
}
print(text.joined(separator:" · "))
