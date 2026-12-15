import Accelerate
import CoreGraphics
import Foundation
import PhotoAIContracts
import PhotoAIWorkflows
@testable import RawCull
import RawCullCore
import RawParserKit

/// Experiment for RunSoftFrames.py --outline; the app doesn't do this. Measures fine detail inside
/// the animal's outline in the full-size embedded preview, so a sharp background doesn't count and
/// slight blur isn't lost by shrinking the photo. Compare scores only within a burst.
struct OutlineDetail {
    let segmentation: ObjectSegmentationService

    /// Blur before measuring, in full-size pixels. It hides noise; larger values also hide real detail.
    private static let blur: Float = 2

    func score(_ file: FileItem) async throws -> (value: Float, area: String)? {
        guard let image = await RawFormatRegistry.format(for: file.url)?.extractEmbeddedPreview(from: file.url, fullSize: true),
              let small = Self.shrink(image, to: 2048) else { return nil }
        let source = AIImageSource(id: file.id, url: file.url, displayName: file.name)
        for concept in ["bird", "animal"] {
            let found = try await segmentation.segment(image: small, source: source, concept: SegmentationConcept(concept)).instances
            // A clear animal scores 0.5 or more.
            if let best = found.max(by: { $0.score < $1.score }), best.score >= 0.5,
               let mask = Self.gray(best.mask), let value = Self.detail(in: image, mask: mask, maskWidth: best.mask.width) {
                return (value, "outline")
            }
        }
        // Without an outline: around the focus point, else most of the frame.
        let unit = CGRect(x: 0.04, y: 0.04, width: 0.92, height: 0.92)
        let point = file.afFocusNormalized.flatMap { BurstAgreementExport.isPlaceholder($0) ? nil : $0 }
        let region = point.map { CGRect(x: $0.x - 0.075, y: $0.y - 0.075, width: 0.15, height: 0.15).intersection(unit) } ?? unit
        let width = small.width, height = small.height
        let box = CGRect(x: region.minX * Double(width), y: region.minY * Double(height),
                         width: region.width * Double(width), height: region.height * Double(height))
        let mask = (0 ..< width * height).map { box.contains(CGPoint(x: $0 % width, y: $0 / width)) ? UInt8(255) : 0 }
        return Self.detail(in: image, mask: mask, maskWidth: width).map { ($0, point == nil ? "frame" : "focus point") }
    }

    /// Strength of the finest detail inside the mask. A larger animal shows less detail per pixel,
    /// so the fourth root of its area evens out bursts where it comes closer.
    private static func detail(in image: CGImage, mask: [UInt8], maskWidth: Int) -> Float? {
        let maskHeight = mask.count / maskWidth
        // Two mask pixels inside the edge, so the outline against the background doesn't count.
        let inside = (0 ..< mask.count).map { index -> Bool in
            let x = index % maskWidth, y = index / maskWidth
            guard mask[index] > 127 else { return false }
            for dy in [-2, 0, 2] {
                for dx in [-2, 0, 2] where (0 ..< maskWidth).contains(x + dx) && (0 ..< maskHeight).contains(y + dy) {
                    if mask[(y + dy) * maskWidth + x + dx] < 128 { return false }
                }
            }
            return true
        }
        let hits = inside.indices.filter { inside[$0] }
        guard let top = hits.first.map({ $0 / maskWidth }), let bottom = hits.last.map({ $0 / maskWidth }) else { return nil }
        let left = hits.reduce(maskWidth) { min($0, $1 % maskWidth) }, right = hits.reduce(0) { max($0, $1 % maskWidth) }

        let scale = Double(image.width) / Double(maskWidth)
        let crop = CGRect(x: Double(left) * scale - 40, y: Double(top) * scale - 40,
                          width: Double(right - left + 1) * scale + 80, height: Double(bottom - top + 1) * scale + 80)
            .integral.intersection(CGRect(x: 0, y: 0, width: image.width, height: image.height))
        guard let cropped = image.cropping(to: crop), let pixels = gray(cropped) else { return nil }
        let width = cropped.width, height = cropped.height
        let smooth = gaussian(pixels.map { Float($0) / 255 }, width: width, height: height)

        var values: [Float] = []
        for y in stride(from: 3, to: height - 3, by: 1) {
            let maskRow = min(Int((Double(y) + crop.minY) / scale), maskHeight - 1) * maskWidth
            for x in stride(from: 3, to: width - 3, by: 1) where inside[maskRow + min(Int((Double(x) + crop.minX) / scale), maskWidth - 1)] {
                let i = y * width + x
                values.append(abs(4 * smooth[i] - smooth[i - 1] - smooth[i + 1] - smooth[i - width] - smooth[i + width]))
            }
        }
        guard values.count >= 200 else { return nil }
        vDSP.sort(&values, sortOrder: .ascending)
        return values[values.count * 995 / 1000] * Float(values.count).squareRoot().squareRoot()
    }

    private static func gaussian(_ pixels: [Float], width: Int, height: Int) -> [Float] {
        let radius = Int((3 * blur).rounded(.up))
        var kernel = (-radius ... radius).map { exp(-Float($0 * $0) / (2 * blur * blur)) }
        kernel = vDSP.divide(kernel, vDSP.sum(kernel))
        var input = pixels, middle = pixels, output = pixels
        func buffer(_ pointer: UnsafeMutableRawBufferPointer) -> vImage_Buffer {
            vImage_Buffer(data: pointer.baseAddress, height: vImagePixelCount(height), width: vImagePixelCount(width), rowBytes: width * 4)
        }
        input.withUnsafeMutableBytes { a in
            middle.withUnsafeMutableBytes { b in
                output.withUnsafeMutableBytes { c in
                    var a = buffer(a), b = buffer(b), c = buffer(c)
                    let edge = vImage_Flags(kvImageEdgeExtend), size = UInt32(kernel.count)
                    vImageConvolve_PlanarF(&a, &b, nil, 0, 0, kernel, 1, size, 0, edge)
                    vImageConvolve_PlanarF(&b, &c, nil, 0, 0, kernel, size, 1, 0, edge)
                }
            }
        }
        return output
    }

    private static func gray(_ image: CGImage) -> [UInt8]? {
        var pixels = [UInt8](repeating: 0, count: image.width * image.height)
        let drawn = pixels.withUnsafeMutableBytes { bytes -> Bool in
            guard let context = CGContext(data: bytes.baseAddress, width: image.width, height: image.height, bitsPerComponent: 8,
                                          bytesPerRow: image.width, space: CGColorSpaceCreateDeviceGray(), bitmapInfo: 0) else { return false }
            context.draw(image, in: CGRect(x: 0, y: 0, width: image.width, height: image.height))
            return true
        }
        return drawn ? pixels : nil
    }

    private static func shrink(_ image: CGImage, to side: Int) -> CGImage? {
        let scale = min(1, Double(side) / Double(max(image.width, image.height)))
        let width = Int((Double(image.width) * scale).rounded()), height = Int((Double(image.height) * scale).rounded())
        guard let context = CGContext(data: nil, width: width, height: height, bitsPerComponent: 8, bytesPerRow: 0,
                                      space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue) else { return nil }
        context.interpolationQuality = .high
        context.draw(image, in: CGRect(x: 0, y: 0, width: width, height: height))
        return context.makeImage()
    }
}
