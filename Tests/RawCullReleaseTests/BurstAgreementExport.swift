import CoreAICLIPBackend
import CoreAISAM3Backend
import Foundation
import PhotoAIContracts
import PhotoAIWorkflows
import PhotoAnalysisKit
@testable import RawCull
import RawCullCore
import RawParserKit
import Testing

/// Opt-in export for Scripts/RunBurstAgreement.py and RunSoftFrames.py: RawCull's burst ranking for a list
/// of photo folders, with the app's default settings. Reads photos; writes one JSON file.
/// With `sam3` in the request, sharpness is measured around the animal's head (an experiment; the app
/// doesn't do this), or with `outline` inside its outline, as the app's soft-frame check does in burst review.
@Suite("Burst agreement export")
struct BurstAgreementExport {
    struct Request: Decodable { let clip: String?; let sam3: String?; let outline: Bool?; let pixels: Int?; let folders: [String] }
    struct Candidate: Encodable { let name: String; let sharpness: Float; let overall: Float }
    struct Burst: Encodable { let confidence: String; let candidates: [Candidate]; let cautions: [String] }
    struct Folder: Encodable {
        let path: String; let files: Int; let unscored: Int; let unindexed: Int
        /// Focus ratio of every scored file, including frames outside bursts.
        let scores: [String: Float]
        /// What each file was scored around: outline, head, focus point, subject or frame.
        let areas: [String: String]
        /// With `outline`: SubjectHeadDetail's score of every photo with a clear head, and photos without any subject.
        let heads: [String: Float]
        let noSubject: [String]
        let bursts: [Burst]
    }
    struct Report: Encodable { let similarity: String; let folders: [Folder]; let complete: Bool }

    @Test(.enabled(if: ProcessInfo.processInfo.environment["RAWCULL_BURST_AGREEMENT_RUN"] == "1"))
    func `export burst rankings`() async throws {
        let environment = ProcessInfo.processInfo.environment
        let input = try #require(environment["RAWCULL_BURST_AGREEMENT_REQUEST"])
        let output = try URL(fileURLWithPath: #require(environment["RAWCULL_BURST_AGREEMENT_OUTPUT"]))
        let request = try JSONDecoder().decode(Request.self, from: Data(contentsOf: URL(fileURLWithPath: input)))

        // The app uses CLIP when it is installed and Vision otherwise.
        let service: any RawCullSimilarityServicing
        if let clip = request.clip {
            let url = URL(fileURLWithPath: clip)
            service = try RawCullCLIPSimilarityService(
                backend: CoreAICLIPProvider(modelBundleURL: url),
                replacementProviderFactory: { try CoreAICLIPProvider(modelBundleURL: url) },
            )
        } else {
            service = RawCullVisionSimilarityService()
        }

        let segmentation = try request.sam3.map {
            try ObjectSegmentationService(provider: CoreAISAM3Provider(modelBundleURL: URL(fileURLWithPath: $0)),
                                          stores: [], maxSide: 2048, maximumInstanceCount: 8)
        }

        var folders: [Folder] = []
        for (index, path) in request.folders.enumerated() {
            try await folders.append(rank(folder: path, service: service, segmentation: segmentation, outline: request.outline ?? false,
                                          pixels: request.pixels ?? SharpnessScoringSizeOption.minimumPixelSize))
            let report = Report(similarity: request.clip == nil ? "vision" : "clip", folders: folders,
                                complete: index == request.folders.count - 1)
            try JSONEncoder().encode(report).write(to: output, options: .atomic)
            print("Burst agreement: folder \(index + 1) of \(request.folders.count)")
        }
        #expect(folders.contains { !$0.bursts.isEmpty }, "No bursts were ranked")
    }

    /// The centre of the most likely head, in the focus point's coordinates (y down), or nil.
    /// On real photos a visible head scores 0.5 or more and everything else well below.
    private func headCenter(in file: FileItem, using service: ObjectSegmentationService) async throws -> CGPoint? {
        guard let image = await RawParserKitImageLoader.shared.thumbnailCGImage(for: file.url, maxPixelSize: 2048) else { return nil }
        let source = AIImageSource(id: file.id, url: file.url, displayName: file.name)
        let found = try await service.segment(image: image, source: source, concept: SegmentationConcept("head")).instances
        guard let head = found.max(by: { $0.score < $1.score }), head.score >= 0.5 else { return nil }
        let box = head.normalizedBoundingBox
        return CGPoint(x: box.midX, y: 1 - box.midY)
    }

    /// Sony cameras report the centre of the frame when they have no focus lock.
    static func isPlaceholder(_ point: CGPoint) -> Bool {
        abs(point.x - 0.5) < 0.003 && abs(point.y - 0.5) < 0.003
    }

    private func rank(folder path: String, service: any RawCullSimilarityServicing, segmentation: ObjectSegmentationService?,
                      outline: Bool, pixels: Int) async throws -> Folder {
        // BurstWorkflowController.burstAnalysisTargetFiles: capture time, then name.
        let files = await ScanFiles().scanFiles(url: URL(fileURLWithPath: path, isDirectory: true)).sorted {
            $0.effectiveCaptureDate == $1.effectiveCaptureDate
                ? $0.name.localizedStandardCompare($1.name) == .orderedAscending
                : $0.effectiveCaptureDate < $1.effectiveCaptureDate
        }

        var focus = Dictionary(uniqueKeysWithValues: files.compactMap { file in file.afFocusNormalized.map { (file.id, $0) } })
        var areas = focus.mapValues { _ in "focus point" }
        if let segmentation, !outline {
            for file in files {
                if let head = try await headCenter(in: file, using: segmentation) {
                    focus[file.id] = head
                    areas[file.id] = "head"
                } else if let point = focus[file.id], Self.isPlaceholder(point) {
                    focus[file.id] = nil
                    areas[file.id] = nil
                }
            }
        }

        // SharpnessScoringModel with SettingsViewModel's defaults: Auto, Fast, 1024 px, embedded
        // preview. Calibration is skipped because it only sets the visual mask's threshold.
        var base = FocusDetectorConfig.birdsInFlight
        base.borderInsetFraction = 0.04
        base.enableSubjectClassification = true
        base.salientWeight = 0.75
        base.subjectSizeFactor = 0.1
        base.preBlurRadius = 1.92
        base.threshold = 0.46
        base.energyMultiplier = 7.62
        let quality = SharpnessScoringQuality.fast
        let results = try #require(await RawCullPhotoAnalysisAdapter().analyzeBatch(
            requests: files.map { file in
                RawCullPhotoAnalysisRequest(id: file.id, file: RawCullPhotoAnalysisFile(
                    url: file.url, iso: file.exifData?.isoValue ?? 400,
                    aperture: file.exifData?.apertureValue, normalizedAFPoint: focus[file.id],
                ))
            },
            configuration: quality.packageQuality.applying(to: SharpnessPhotoType.auto.packagePreset.applying(to: base)),
            maximumPixelSize: pixels, source: .embeddedPreview,
            maximumConcurrentTasks: quality.maxConcurrentScoringTasks,
        ))
        var scores = Dictionary(uniqueKeysWithValues: results.compactMap { item in item.score.map { (item.id, $0) } })
        for item in results where areas[item.id] == nil {
            areas[item.id] = item.breakdown?.focusEvidence?.winningSaliencyRect == nil ? "frame" : "subject"
        }
        var heads: [String: Float] = [:], noSubject: [String] = []
        if let segmentation, outline {
            let detail = OutlineDetail(segmentation: segmentation)
            scores = [:]
            for file in files {
                let result = try await detail.score(file)
                scores[file.id] = result?.value
                areas[file.id] = result?.area
                heads[file.name] = result?.head
                if result?.hasSubject == false { noSubject.append(file.name) }
            }
        }
        let saliency = Dictionary(uniqueKeysWithValues: results.compactMap { item in item.saliency.map { (item.id, $0) } })

        let artifacts = try await service.index(
            sources: files.map { AIImageSource(id: $0.id, url: $0.url, displayName: $0.name) },
            maxPixelSize: 512, progress: nil,
        ).artifacts

        let filesByID = Dictionary(uniqueKeysWithValues: files.map { ($0.id, $0) })
        var bursts: [Burst] = []
        // SimilarityBurstGroupingModel.group: a frame without similarity data splits the run.
        for slice in files.split(whereSeparator: { artifacts[$0.id] == nil }) {
            let run = Array(slice)
            var distances: [String: Float] = [:]
            for (previous, current) in zip(run, run.dropFirst()) {
                guard let left = artifacts[previous.id], let right = artifacts[current.id] else { continue }
                distances[BurstPairKey.cacheKey(previousID: previous.id, currentID: current.id)] =
                    try service.distance(from: left, to: right)
            }
            let grouped = BurstGroupingEngine.group(files: run, adjacentDistances: distances, config: BurstGroupingConfig())
            for group in grouped.groups where group.fileIDs.count > 1 {
                // SharpnessScoringModel.rankBursts: sharpness relative to the burst's own best frame.
                let best = group.fileIDs.compactMap { scores[$0] }.filter(\.isFinite).max() ?? 0
                let ranking = BurstRankingEngine.rankGroup(
                    group, filesByID: filesByID, scores: scores, maxScore: max(best, 1e-6),
                    saliencyInfo: saliency, boundaryEvidence: grouped.boundaryEvidence,
                )
                bursts.append(Burst(
                    confidence: ranking.confidence.rawValue,
                    candidates: ranking.candidates.compactMap { item in
                        filesByID[item.fileID].map {
                            Candidate(name: $0.name, sharpness: scores[item.fileID] ?? 0, overall: item.overallScore)
                        }
                    },
                    cautions: ranking.cautions,
                ))
            }
        }
        return Folder(path: path, files: files.count, unscored: files.count - scores.count,
                      unindexed: files.count - artifacts.count,
                      scores: Dictionary(files.compactMap { file in scores[file.id].map { (file.name, $0) } },
                                         uniquingKeysWith: { first, _ in first }),
                      areas: Dictionary(files.compactMap { file in areas[file.id].map { (file.name, $0) } },
                                        uniquingKeysWith: { first, _ in first }),
                      heads: heads, noSubject: noSubject, bursts: bursts)
    }
}
