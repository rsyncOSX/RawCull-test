import CoreAICLIPBackend
import Foundation
import PhotoAIContracts
import PhotoAnalysisKit
@testable import RawCull
import RawCullCore
import Testing

/// Opt-in export for Scripts/RunBurstAgreement.py and RunSoftFrames.py: RawCull's burst ranking for a list
/// of photo folders, with the app's default settings. Reads photos; writes one JSON file.
@Suite("Burst agreement export")
struct BurstAgreementExport {
    struct Request: Decodable { let clip: String?; let pixels: Int?; let folders: [String] }
    struct Candidate: Encodable { let name: String; let sharpness: Float; let overall: Float }
    struct Burst: Encodable { let confidence: String; let candidates: [Candidate]; let cautions: [String] }
    struct Folder: Encodable {
        let path: String; let files: Int; let unscored: Int; let unindexed: Int
        /// Focus ratio of every scored file, including frames outside bursts.
        let scores: [String: Float]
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

        var folders: [Folder] = []
        for (index, path) in request.folders.enumerated() {
            try await folders.append(rank(folder: path, service: service, pixels: request.pixels ?? SharpnessScoringSizeOption.minimumPixelSize))
            let report = Report(similarity: request.clip == nil ? "vision" : "clip", folders: folders,
                                complete: index == request.folders.count - 1)
            try JSONEncoder().encode(report).write(to: output, options: .atomic)
            print("Burst agreement: folder \(index + 1) of \(request.folders.count)")
        }
        #expect(folders.contains { !$0.bursts.isEmpty }, "No bursts were ranked")
    }

    private func rank(folder path: String, service: any RawCullSimilarityServicing, pixels: Int) async throws -> Folder {
        // BurstWorkflowController.burstAnalysisTargetFiles: capture time, then name.
        let files = await ScanFiles().scanFiles(url: URL(fileURLWithPath: path, isDirectory: true)).sorted {
            $0.effectiveCaptureDate == $1.effectiveCaptureDate
                ? $0.name.localizedStandardCompare($1.name) == .orderedAscending
                : $0.effectiveCaptureDate < $1.effectiveCaptureDate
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
                    aperture: file.exifData?.apertureValue, normalizedAFPoint: file.afFocusNormalized,
                ))
            },
            configuration: quality.packageQuality.applying(to: SharpnessPhotoType.auto.packagePreset.applying(to: base)),
            maximumPixelSize: pixels, source: .embeddedPreview,
            maximumConcurrentTasks: quality.maxConcurrentScoringTasks,
        ))
        let scores = Dictionary(uniqueKeysWithValues: results.compactMap { item in item.score.map { (item.id, $0) } })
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
                      bursts: bursts)
    }
}
