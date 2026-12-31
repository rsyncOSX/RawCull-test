import CoreGraphics
import Foundation
import PhotoAnalysisKit
@testable import RawCull
import Testing

/// Opt-in run on real photos, wired to RawCull's own preview decode, file identity and
/// face detection, exactly as the face strip would use them. Run with `make eyestatetest`.
/// With RAWCULL_EYESTATE_QWEN set to an installed Qwen bundle, faces are also
/// judged by Qwen, as RawCull would when Qwen is installed.
@Suite("Eye state on real photos")
struct EyeStateRealPhotoTests {
    @Test(.enabled(if: ProcessInfo.processInfo.environment["RAWCULL_EYESTATE_RUN"] == "1"))
    func `measure eye state for every face in a catalog`() async throws {
        let environment = ProcessInfo.processInfo.environment
        let catalog = try URL(fileURLWithPath: #require(environment["RAWCULL_EYESTATE_DIRECTORY"]), isDirectory: true)
        let output = try URL(fileURLWithPath: #require(environment["RAWCULL_EYESTATE_OUTPUT"]), isDirectory: true)
        try FileManager.default.createDirectory(at: output, withIntermediateDirectories: true)
        let files = try Self.rawFiles(in: catalog)
        try #require(!files.isEmpty, "No raw files (\(Self.rawExtensions.sorted().joined(separator: ", "))) directly in \(catalog.path)")

        let faceAnalyzer = FaceEvidenceAnalyzer()
        // RawCull's face loader decodes this exact preview before detecting faces.
        let preview: @Sendable (URL) async throws -> CGImage = { url in
            let request = ReviewSourceRequest(url: url, preference: .highQualityPreview, policy: .appearance,
                                              embeddedPreviewMaximumDimension: FaceEvidenceCache.previewMaximumDimension)
            guard let image = try ReviewEmbeddedPreviewLoader().load(request)?.image else { throw CocoaError(.fileReadCorruptFile) }
            return image
        }
        let model = try await Self.qwenModel(path: environment["RAWCULL_EYESTATE_QWEN"])
        print("Eye state model: \(model?.identity ?? "none, aperture only")")
        let sources = EyeStateSources(
            revision: { BurstCloseUpIdentity.revision($0) },
            preview: preview,
            faceEvidence: { url in try await faceAnalyzer.analyze(preview(url)) },
            model: { model },
        )
        // A private, empty cache for this run only: it never reads or writes RawCull's own caches,
        // and never touches anything already in the output directory.
        let cacheDirectory = FileManager.default.temporaryDirectory
            .appendingPathComponent("rawcull-eye-state-cache-\(UUID().uuidString)", isDirectory: true)
        defer { try? FileManager.default.removeItem(at: cacheDirectory) }
        let loader = EyeStateLoader(sources: sources, cache: EyeStateCache(directory: cacheDirectory))

        var report = Report(catalog: catalog.path, thresholds: .initial, landmarksRevision: EyeStateAnalyzer.landmarksRevision,
                            model: model?.identity)
        var details: [Double?] = []
        var states: [EyeState?] = []
        for (index, url) in files.enumerated() {
            print("Eye state \(index + 1)/\(files.count): \(url.lastPathComponent)")
            do {
                let faces = try await sources.faceEvidence(url)
                let eyes = try await loader.eyeStates(for: url)
                report.files.append(.init(file: url.lastPathComponent, previewWidth: eyes.previewWidth, previewHeight: eyes.previewHeight,
                                          faces: eyes.faces.map { face in
                                              .init(eyes: face, bounds: faces.faces.first { $0.id == face.id }?.normalizedBounds,
                                                    localDetail: faces.faces.first { $0.id == face.id }?.localDetail)
                                          }, error: nil, modelError: eyes.modelError))
                details.append(faces.faces.count == 1 ? faces.faces[0].localDetail : nil)
                // Single-face frames only, matching `details` above.
                states.append(eyes.faces.count == 1 ? eyes.frameState : nil)
            } catch {
                report.files.append(.init(file: url.lastPathComponent, previewWidth: nil, previewHeight: nil, faces: [],
                                          error: String(describing: error), modelError: nil))
                details.append(nil)
                states.append(nil)
            }
        }
        report.ranking = Self.ranking(files: files, details: details, states: states)

        let encoder = JSONEncoder()
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
        try encoder.encode(report).write(to: output.appendingPathComponent("eye-state-report.json"), options: .atomic)
        try Data(report.labelSheet().utf8).write(to: output.appendingPathComponent("eye-state-labels.csv"), options: .atomic)
        let faces = report.files.flatMap(\.faces)
        print("Eye state: \(files.count) files, \(faces.count) faces; open \(faces.count { $0.state == .open }), "
            + "closed \(faces.count { $0.state == .closed }), unknown \(faces.count { $0.state == .unknown })")
        print("Eye state report: \(output.path)")
        #expect(!faces.isEmpty, "No faces found: this says nothing about eye state. Use photos of people.")
        #expect(model == nil || faces.contains { $0.eyes.model != nil }, "Qwen was set but judged no face")
        #expect(report.files.allSatisfy { $0.error == nil }, "Some files failed; see eye-state-report.json")
        #expect(report.files.allSatisfy { $0.modelError == nil }, "Qwen failed on some files; see modelError in eye-state-report.json")
    }

    /// Qwen wired the way RawCull would wire it; nil when no path is given. A path that
    /// doesn't hold a usable Qwen bundle fails the run rather than silently measuring less.
    static func qwenModel(path: String?) async throws -> EyeStateModel? {
        guard let path, !path.isEmpty else { return nil }
        let runtime = QwenInferenceRuntime()
        guard case let .available(_, modelName) = await runtime.validate(url: URL(fileURLWithPath: path)) else {
            Issue.record("No usable Qwen model at \(path)")
            throw CocoaError(.fileReadNoSuchFile)
        }
        return EyeStateModel(name: modelName) { instruction, image in
            try await runtime.respond(to: .init(instruction: instruction, image: image,
                                                maximumResponseTokens: EyeStateModel.maximumResponseTokens,
                                                captureDiagnostics: false))
        }
    }

    /// Sony and Nikon use RawCull's maker-note preview parsers; the other formats use the
    /// loader's ImageIO embedded-preview fallback. Eye state only needs the decoded preview.
    static let rawExtensions: Set<String> = ["arw", "nef", "cr2", "cr3", "raf", "dng", "orf", "rw2"]

    static func rawFiles(in directory: URL) throws -> [URL] {
        try FileManager.default.contentsOfDirectory(at: directory, includingPropertiesForKeys: [.isRegularFileKey], options: .skipsHiddenFiles)
            .filter { rawExtensions.contains($0.pathExtension.lowercased()) && (try? $0.resourceValues(forKeys: [.isRegularFileKey]).isRegularFile) == true }
            .sorted { $0.lastPathComponent < $1.lastPathComponent }
    }

    /// Treats the folder as one burst, like People Ranking does for a selected burst, and
    /// shows how eye state changes the order. Only applies when every frame has exactly one
    /// face with measurable detail, as People Ranking requires.
    static func ranking(files: [URL], details: [Double?], states: [EyeState?]) -> Report.Ranking {
        let measured = details.compactMap { $0 }.filter { $0.isFinite && $0 > 0 }
        guard files.count >= 2, measured.count == files.count else {
            return .init(applies: false, note: "People Ranking needs 2 or more frames, each with exactly one face with measurable detail.",
                         baseline: [], eyeAware: [])
        }
        let baseline = PeopleRankingPreview.rankedIndices(details: measured)
        let adjusted = EyeAwarePeopleRanking.order(baseline: baseline, eyeStates: states)
        let names = { (order: [Int]) in order.map { files[$0].lastPathComponent } }
        return .init(applies: true, note: "The folder is treated as one burst. Face sizes are not compared here.",
                     baseline: names(baseline), eyeAware: names(adjusted))
    }

    struct Report: Encodable {
        struct Face: Encodable {
            let eyes: FaceEyeState
            let bounds: CGRect?
            let localDetail: Double?
            var state: EyeState { eyes.state }

            func encode(to encoder: any Encoder) throws {
                var container = encoder.container(keyedBy: CodingKeys.self)
                try container.encode(eyes.id, forKey: .id)
                try container.encode(eyes.state, forKey: .state)
                try container.encode(eyes.left, forKey: .left)
                try container.encode(eyes.right, forKey: .right)
                try container.encodeIfPresent(eyes.yawRadians, forKey: .yawRadians)
                try container.encode(eyes.apertureState, forKey: .apertureState)
                try container.encodeIfPresent(eyes.model, forKey: .model)
                try container.encodeIfPresent(bounds, forKey: .normalizedBounds)
                try container.encodeIfPresent(localDetail, forKey: .localDetail)
            }

            enum CodingKeys: String, CodingKey { case id, state, left, right, yawRadians, apertureState, model, normalizedBounds, localDetail }
        }

        struct File: Encodable {
            let file: String
            let previewWidth: Int?
            let previewHeight: Int?
            let faces: [Face]
            let error: String?
            /// Why Qwen couldn't judge this file's faces; they fell back to the aperture.
            let modelError: String?
        }

        struct Ranking: Encodable {
            let applies: Bool
            let note: String
            let baseline: [String]
            let eyeAware: [String]
        }

        let catalog: String
        let thresholds: EyeStateThresholds
        let landmarksRevision: Int
        let model: String?
        var files: [File] = []
        var ranking: Ranking?

        /// One row per eye; fill `label` with open or closed, then run Scripts/EvaluateEyeState.py.
        /// `predicted` is the eye's aperture state; the face_ columns repeat the face's aperture,
        /// model and final states on both of its rows.
        func labelSheet() -> String {
            var rows = ["file,face,eye,aperture,width_px,yaw,predicted,reason,face_aperture,face_model,face_state,label"]
            for file in files {
                for face in file.faces {
                    for (side, eye) in [("left", face.eyes.left), ("right", face.eyes.right)] {
                        let values: [String] = [
                            file.file, String(face.eyes.id), side,
                            eye.aperture.map { String(format: "%.4f", $0) } ?? "",
                            eye.widthPixels.map { String(format: "%.1f", $0) } ?? "",
                            face.eyes.yawRadians.map { String(format: "%.3f", $0) } ?? "",
                            eye.state.rawValue, eye.reason?.rawValue ?? "",
                            face.eyes.apertureState.rawValue, face.eyes.model?.state.rawValue ?? "", face.state.rawValue, "",
                        ]
                        rows.append(values.map(Self.csvField).joined(separator: ","))
                    }
                }
            }
            return rows.joined(separator: "\n") + "\n"
        }

        static func csvField(_ value: String) -> String {
            value.contains(where: { $0 == "," || $0 == "\"" || $0 == "\n" })
                ? "\"" + value.replacingOccurrences(of: "\"", with: "\"\"") + "\"" : value
        }
    }
}
