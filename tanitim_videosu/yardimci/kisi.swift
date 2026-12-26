import Foundation
import Vision
import CoreImage
import ImageIO
import UniformTypeIdentifiers
// kisi <girdi klasörü> <çıktı klasörü>: her karedeki insanın maskesi (8 bit png)
let a = CommandLine.arguments; let g = URL(fileURLWithPath: a[1]), c = URL(fileURLWithPath: a[2]); try? FileManager.default.createDirectory(at: c, withIntermediateDirectories: true)
let L = try! FileManager.default.contentsOfDirectory(at: g, includingPropertiesForKeys: nil).filter { $0.pathExtension == "jpg" }.sorted { $0.path < $1.path }
let ctx = CIContext(); let istek = VNGeneratePersonSegmentationRequest(); istek.qualityLevel = .accurate; istek.outputPixelFormat = kCVPixelFormatType_OneComponent8
for u in L { autoreleasepool {
  let h = VNImageRequestHandler(url: u); try? h.perform([istek]); guard let b = istek.results?.first?.pixelBuffer else { return }
  let im = CIImage(cvPixelBuffer: b); let o = c.appendingPathComponent(u.deletingPathExtension().lastPathComponent + ".png")
  try? ctx.writePNGRepresentation(of: im, to: o, format: .L8, colorSpace: CGColorSpace(name: CGColorSpace.linearGray)!)
} }
print("bitti", L.count)
