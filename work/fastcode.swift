import Foundation
import Vision
let data = FileHandle.standardInput.readDataToEndOfFile()
let request = VNRecognizeTextRequest()
request.recognitionLevel = .fast
request.usesCPUOnly = true
request.usesLanguageCorrection = false
try VNImageRequestHandler(data: data).perform([request])
let words = (request.results ?? []).compactMap { $0.topCandidates(1).first?.string.trimmingCharacters(in: .whitespacesAndNewlines) }
guard let code = words.first(where: { $0.range(of:"^[a-zA-Z0-9]{6}$", options:.regularExpression) != nil }) else { exit(2) }
FileHandle.standardOutput.write(Data(code.utf8))
