import CoreGraphics
import Foundation
import ImageIO
@testable import RawCull
import Testing

/// Opt-in: runs the installed Qwen bundle on one local image. Moved from RawCull's
/// `QwenFeatureTests` (`Local Qwen model answers a general vision request`); the fast
/// Qwen unit tests stay there. Run with `make qwentest IMAGE=/path/to/photo`.
@Suite("Qwen installed-model probe")
struct QwenRealModelTests {
    @Test(.enabled(if: ProcessInfo.processInfo.environment["RAWCULL_QWEN_RUN"] == "1"))
    func `Local Qwen model answers a general vision request`() async throws {
        let environment = ProcessInfo.processInfo.environment
        let bundlePath = try #require(environment["RAWCULL_QWEN_BUNDLE"])
        let imagePath = try #require(environment["RAWCULL_QWEN_IMAGE"])
        let source = try #require(CGImageSourceCreateWithURL(
            URL(fileURLWithPath: imagePath) as CFURL, nil,
        ))
        let image = try #require(CGImageSourceCreateThumbnailAtIndex(source, 0, [
            kCGImageSourceCreateThumbnailFromImageAlways: true,
            kCGImageSourceCreateThumbnailWithTransform: true,
            kCGImageSourceThumbnailMaxPixelSize: 1024
        ] as CFDictionary))
        let runtime = QwenInferenceRuntime()
        let status = await runtime.validate(url: URL(fileURLWithPath: bundlePath))
        #expect(status.isAvailable)
        let capabilities = try #require(await runtime.inputCapabilities())
        #expect(capabilities.maximumContextTokens > 0)
        #expect(capabilities.maximumResponseTokens == 4096)
        #expect(capabilities.imagesPerRequest == 1)
        // Declared metadata must never be presented as observed geometry.
        #expect(!capabilities.encoderGeometryVerified)
        let response = try await runtime.respond(to: QwenVisionRequest(
            instruction: "Describe the main visible subject in one short sentence.",
            image: image, maximumResponseTokens: 96,
        ))
        if let output = environment["RAWCULL_QWEN_OUTPUT"] {
            let url = URL(fileURLWithPath: output)
            try FileManager.default.createDirectory(at: url.deletingLastPathComponent(), withIntermediateDirectories: true)
            try Data(response.utf8).write(to: url, options: .atomic)
        }
        #expect(!response.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
        await runtime.clear()
    }
}
