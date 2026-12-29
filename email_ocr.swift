import Foundation
import Vision
import ImageIO
// Original image bytes stay in memory. Only recognized text goes to the parent
// process, which redacts it before storage or model extraction.
let data = FileHandle.standardInput.readDataToEndOfFile()
guard data.count <= 2 * 1024 * 1024,
      let source = CGImageSourceCreateWithData(data as CFData, nil),
      let properties = CGImageSourceCopyPropertiesAtIndex(source, 0, nil) as? [CFString: Any],
      let width = properties[kCGImagePropertyPixelWidth] as? Int,
      let height = properties[kCGImagePropertyPixelHeight] as? Int,
      width > 0, height > 0, width <= 10000, height <= 10000,
      width * height <= 20000000,
      let image = CGImageSourceCreateImageAtIndex(source, 0, nil) else { exit(1) }
let request = VNRecognizeTextRequest()
request.recognitionLevel = .accurate
request.usesLanguageCorrection = false
do {
    try VNImageRequestHandler(cgImage: image).perform([request])
    let text = (request.results ?? []).compactMap { $0.topCandidates(1).first?.string }.joined(separator: "\n")
    guard text.count <= 60000 else { exit(1) }
    FileHandle.standardOutput.write(Data(text.utf8))
} catch { exit(1) }
