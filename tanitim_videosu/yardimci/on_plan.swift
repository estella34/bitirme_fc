import Foundation
import Vision
import CoreImage
// on_plan <girdi klasörü> <çıktı klasörü>: karedeki ön plan nesnesinin (el + etiket) maskesi (8 bit png)
let a = CommandLine.arguments; let g = URL(fileURLWithPath: a[1]), c = URL(fileURLWithPath: a[2]); try? FileManager.default.createDirectory(at: c, withIntermediateDirectories: true)
let L = try! FileManager.default.contentsOfDirectory(at: g, includingPropertiesForKeys: nil).filter { $0.pathExtension == "jpg" }.sorted { $0.path < $1.path }
let ctx = CIContext()
for u in L { autoreleasepool {
  let istek = VNGenerateForegroundInstanceMaskRequest(); let h = VNImageRequestHandler(url: u); try? h.perform([istek]); guard let r = istek.results?.first else { print("yok", u.lastPathComponent); return }
  guard let b = try? r.generateScaledMaskForImage(forInstances: r.allInstances, from: h) else { return }
  let im = CIImage(cvPixelBuffer: b); let o = c.appendingPathComponent(u.deletingPathExtension().lastPathComponent + ".png")
  try? ctx.writePNGRepresentation(of: im, to: o, format: .L8, colorSpace: CGColorSpace(name: CGColorSpace.linearGray)!); print(u.lastPathComponent, r.allInstances.count)
} }
