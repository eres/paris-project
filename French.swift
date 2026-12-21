import Foundation
import NaturalLanguage

let input = FileHandle.standardInput.readDataToEndOfFile()
guard let text = String(data: input, encoding: .utf8) else { exit(1) }
let detector = NLLanguageRecognizer()
detector.processString(text)
guard detector.languageHypotheses(withMaximum: 1)[.french, default: 0] >= 0.85 else { exit(1) }
for paragraph in text.components(separatedBy: .newlines) where paragraph.count >= 20 {
    if NLLanguageRecognizer.dominantLanguage(for: paragraph) != .french { exit(1) }
}
