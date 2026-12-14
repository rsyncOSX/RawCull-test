import Foundation
import PhotoAnalysisKit
@testable import RawCull
import Testing

// Copied unchanged from RawCull/RawCullTests/BurstCloseUpTests.swift (People preview ranking suite).
// Regression guard for the ranking that new people features (e.g. eye state) extend.
@Suite("People preview ranking")
struct PeopleRankingPreviewTests {
    @Test func `candidate order falls back until all frames have compatible evidence`() async throws {
        let directory = FileManager.default.temporaryDirectory.appending(path: UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: directory) }
        try FileManager.default.createDirectory(at: directory, withIntermediateDirectories: true)
        let cache = FaceEvidenceCache(directory: directory.appending(path: "evidence"))
        let urls = [directory.appending(path: "first.raw"), directory.appending(path: "second.raw")]
        for url in urls {
            try Data().write(to: url)
        }

        func save(_ url: URL, width: CGFloat, detail: Double) throws {
            struct FaceFixture: Encodable {
                let id = 0
                let normalizedBounds: CGRect
                let localDetail: Double
            }

            struct EvidenceFixture: Encodable {
                let algorithmVersion: Int
                let detectorRevision: Int
                let previewWidth = 1600
                let previewHeight = 1200
                let faces: [FaceFixture]
            }

            let signature = FaceEvidenceCache.signature(sourceRevision: BurstCloseUpIdentity.revision(url))
            let fixture = EvidenceFixture(
                algorithmVersion: signature.algorithmVersion,
                detectorRevision: signature.detectorRevision,
                faces: [FaceFixture(normalizedBounds: CGRect(x: 0.3, y: 0.3, width: width, height: 0.25),
                                    localDetail: detail)],
            )
            let evidence = try JSONDecoder().decode(FaceEvidenceResult.self, from: JSONEncoder().encode(fixture))
            try cache.save(evidence, for: url, signature: signature)
        }

        try save(urls[0], width: 0.2, detail: 0.1)
        #expect(await PeopleRankingPreview.candidateOrder(for: urls, cache: cache) == nil)
        try save(urls[1], width: 0.4, detail: 1)
        #expect(await PeopleRankingPreview.candidateOrder(for: urls, cache: cache) == nil)
        try save(urls[1], width: 0.2, detail: 1)
        #expect(await PeopleRankingPreview.candidateOrder(for: urls, cache: cache) == Array(urls.reversed()))
    }

    @Test func `face scale checks the full range in both dimensions`() {
        let first = CGSize(width: 0.2, height: 0.25)
        let similar = CGSize(width: 0.24, height: 0.3)
        #expect(PeopleRankingPreview.comparableFaceSizes([first, similar]))
        #expect(!PeopleRankingPreview.comparableFaceSizes([similar, first, CGSize(width: 0.26, height: 0.3)]))
        #expect(!PeopleRankingPreview.comparableFaceSizes([first, CGSize(width: 0.2, height: 0.35)]))
        #expect(!PeopleRankingPreview.comparableFaceSizes([first, .zero]))
    }

    @Test func `only the second baseline frame can take first place`() {
        #expect(PeopleRankingPreview.rankedIndices(details: [0.1, 1, 0.5]) == [1, 0, 2])
        #expect(PeopleRankingPreview.rankedIndices(details: [0.1, 0.6, 1]) == [0, 1, 2])
        #expect(PeopleRankingPreview.rankedIndices(details: [1, 1, 1]) == [0, 1, 2])
    }

    @Test func `group faces are matched frame to frame by overlap`() {
        let left = CGRect(x: 0.1, y: 0.3, width: 0.2, height: 0.25)
        let right = CGRect(x: 0.6, y: 0.3, width: 0.2, height: 0.25)
        let drifted = right.offsetBy(dx: 0.03, dy: 0.01)
        // The detector lists the faces in a different order in the second frame.
        #expect(PeopleRankingPreview.matchedFaces([[left, right], [drifted, left]]).value == [[0, 1], [1, 0]])
        #expect(PeopleRankingPreview.matchedFaces([[left, right], [left]]) == .init(value: nil, failedFrame: 1))
        let elsewhere = CGRect(x: 0.35, y: 0.6, width: 0.2, height: 0.25)
        #expect(PeopleRankingPreview.matchedFaces([[left, right], [left, right], [left, elsewhere]])
            == .init(value: nil, failedFrame: 2))
        // A single face needs no overlap; the face-size check covers it.
        #expect(PeopleRankingPreview.matchedFaces([[left], [right]]).value == [[0, 0]])
        #expect(PeopleRankingPreview.matchedFaces([[], []]).value == nil)
    }

    @Test func `a group frame scores by its weakest face`() {
        #expect(PeopleRankingPreview.groupScores([[0.1, 1, 0.5]]) == [0.1, 1, 0.5])
        // Face 1 is soft in frame 1, so frame 0 wins although face 0 is sharper in frame 1.
        #expect(PeopleRankingPreview.groupScores([[0.8, 1], [0.5, 0.25]]) == [0.8, 0.5])
        #expect(PeopleRankingPreview.groupScores([]) == [])
    }

    @Test func `candidate order ranks a two-face burst`() async throws {
        let directory = FileManager.default.temporaryDirectory.appending(path: UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: directory) }
        try FileManager.default.createDirectory(at: directory, withIntermediateDirectories: true)
        let cache = FaceEvidenceCache(directory: directory.appending(path: "evidence"))
        let urls = [directory.appending(path: "first.raw"), directory.appending(path: "second.raw")]
        for url in urls {
            try Data().write(to: url)
        }

        struct FaceFixture: Encodable {
            let id: Int
            let normalizedBounds: CGRect
            let localDetail: Double
        }

        struct EvidenceFixture: Encodable {
            let algorithmVersion: Int
            let detectorRevision: Int
            let previewWidth = 1600
            let previewHeight = 1200
            let faces: [FaceFixture]
        }

        let left = CGRect(x: 0.1, y: 0.3, width: 0.2, height: 0.25)
        let right = CGRect(x: 0.6, y: 0.3, width: 0.2, height: 0.25)
        func save(_ url: URL, _ faces: [(CGRect, Double)]) throws {
            let signature = FaceEvidenceCache.signature(sourceRevision: BurstCloseUpIdentity.revision(url))
            let fixture = EvidenceFixture(
                algorithmVersion: signature.algorithmVersion,
                detectorRevision: signature.detectorRevision,
                faces: faces.enumerated().map { FaceFixture(id: $0.offset, normalizedBounds: $0.element.0, localDetail: $0.element.1) },
            )
            let evidence = try JSONDecoder().decode(FaceEvidenceResult.self, from: JSONEncoder().encode(fixture))
            try cache.save(evidence, for: url, signature: signature)
        }

        // The second frame has the sharper left face but a soft right face, listed first.
        try save(urls[0], [(left, 0.8), (right, 0.5)])
        try save(urls[1], [(right, 0.1), (left, 1)])
        #expect(await PeopleRankingPreview.candidateOrder(for: urls, cache: cache) == urls)
        // Both faces much sharper in the second frame: it takes first place.
        try save(urls[0], [(left, 0.2), (right, 0.5)])
        try save(urls[1], [(right, 0.6), (left, 1)])
        #expect(await PeopleRankingPreview.candidateOrder(for: urls, cache: cache) == Array(urls.reversed()))
        // A face missing from one frame stops the ranking.
        try save(urls[1], [(left, 1)])
        #expect(await PeopleRankingPreview.candidateOrder(for: urls, cache: cache) == nil)
    }
}
