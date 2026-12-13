import Foundation
@testable import NewFeatures
import Testing

/// Guards eye-state accuracy without photos: reclassifies the measured, hand-labeled eyes in
/// Tests/Fixtures/EyeState with the current thresholds and checks the per-face result, which
/// is what the badge and People Ranking use. See Docs/Features/EyeState.md, Calibration.
@Suite("Eye state calibration")
struct EyeStateCalibrationTests {
    /// `make eyestatetest` output on 62 ARW files, labeled from face crops on 2026-12-13.
    /// Apertures are rounded to 4 decimals and widths to 0.1 px, so an eye just under the
    /// minimum width can read as measurable here.
    static let labels = URL(fileURLWithPath: #filePath)
        .deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()
        .appendingPathComponent("Fixtures/EyeState/eye-state-labels-2026-12-13.csv")

    struct Eye { let file: String, face: Int, aperture: Double?, width: Double?, yaw: Double?, label: EyeState? }

    struct FaceCounts: Equatable, CustomStringConvertible {
        var closedAsClosed = 0, closedAsOpen = 0, closedAsUnknown = 0
        var openAsClosed = 0, openAsOpen = 0, openAsUnknown = 0
        var description: String {
            "closed→closed \(closedAsClosed), closed→open \(closedAsOpen), closed→unknown \(closedAsUnknown), "
                + "open→closed \(openAsClosed), open→open \(openAsOpen), open→unknown \(openAsUnknown)"
        }
    }

    static func eyes() throws -> [Eye] {
        let lines = try String(contentsOf: labels, encoding: .utf8).split(whereSeparator: \.isNewline)
        let header = try #require(lines.first).split(separator: ",", omittingEmptySubsequences: false).map(String.init)
        func column(_ name: String) throws -> Int { try #require(header.firstIndex(of: name), "No \(name) column") }
        let (file, face, aperture, width, yaw, label) = try (column("file"), column("face"), column("aperture"),
                                                             column("width_px"), column("yaw"), column("label"))
        return try lines.dropFirst().map { line in
            let fields = line.split(separator: ",", omittingEmptySubsequences: false).map(String.init)
            try #require(fields.count == header.count, "Malformed row: \(line)")
            let state = EyeState(rawValue: fields[label])
            try #require(fields[label].isEmpty || state != nil, "Unknown label \(fields[label]) in: \(line)")
            return try Eye(file: fields[file], face: #require(Int(fields[face])), aperture: Double(fields[aperture]),
                           width: Double(fields[width]), yaw: Double(fields[yaw]), label: state)
        }
    }

    /// A face is labeled closed if any labeled eye is closed, open if all labeled eyes are open;
    /// faces with no labeled eye are skipped. The prediction uses the production per-face policy.
    static func faceCounts(_ eyes: [Eye], thresholds: EyeStateThresholds) -> FaceCounts {
        var counts = FaceCounts()
        let faces = Dictionary(grouping: eyes) { "\($0.file)#\($0.face)" }
        for eyes in faces.values {
            let labels = eyes.compactMap(\.label)
            guard !labels.isEmpty else { continue }
            let predicted = eyes.map { thresholds.classify(aperture: $0.aperture, widthPixels: $0.width, yawRadians: $0.yaw).state }
                .reduce(EyeState.unknown, EyeStatePolicy.combine)
            switch (labels.contains(.closed), predicted) {
            case (true, .closed): counts.closedAsClosed += 1
            case (true, .open): counts.closedAsOpen += 1
            case (true, .unknown): counts.closedAsUnknown += 1
            case (false, .closed): counts.openAsClosed += 1
            case (false, .open): counts.openAsOpen += 1
            case (false, .unknown): counts.openAsUnknown += 1
            }
        }
        return counts
    }

    @Test func `the labeled sheet is intact`() throws {
        let eyes = try Self.eyes()
        #expect(eyes.count == 214)
        #expect(Set(eyes.map(\.file)).count == 44)
        #expect(eyes.filter { $0.label == .open }.count == 113)
        #expect(eyes.filter { $0.label == .closed }.count == 37)
    }

    /// Floors from thresholds version 2 (2026-12-13). A threshold change may improve on these,
    /// but must not call more open faces closed, catch fewer closed faces, or decide fewer
    /// open faces. If a change trades one for another on purpose, update the floors and the
    /// Calibration table in EyeState.md together.
    @Test func `current thresholds don't regress on the labeled faces`() throws {
        let counts = Self.faceCounts(try Self.eyes(), thresholds: .initial)
        print("Eye state calibration (thresholds v\(EyeStateThresholds.initial.version)): \(counts)")
        #expect(counts.openAsClosed <= 1, "\(counts)")
        #expect(counts.closedAsClosed >= 9, "\(counts)")
        #expect(counts.openAsOpen >= 44, "\(counts)")
    }

    /// Pins the version 1 numbers from the Calibration table, so the check itself is verified
    /// against an independent run of the same labels.
    @Test func `version 1 thresholds reproduce the documented table`() throws {
        let version1 = EyeStateThresholds(version: 1, closedBelow: 0.15, openAtOrAbove: 0.22,
                                          minimumEyeWidthPixels: 8, maximumYawRadians: 0.6)
        let counts = Self.faceCounts(try Self.eyes(), thresholds: version1)
        #expect(counts == FaceCounts(closedAsClosed: 10, closedAsOpen: 4, closedAsUnknown: 5,
                                     openAsClosed: 3, openAsOpen: 36, openAsUnknown: 17))
    }
}
