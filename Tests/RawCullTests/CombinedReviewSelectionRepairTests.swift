import Foundation
@testable import RawCull
import Testing

/// Regression tests for the Combined Review report-selection failure found on
/// _DSC7903.ARW (RawCull 3.5.3): Qwen echoed the allowed-ID list ("o2,o3") for every
/// category, the repair retry repeated the same answer, and the failed-stage report
/// carried no coverage limitations. See Docs/Fixes/CombinedReviewSelection.md.
@Suite("Combined Review report selection repair")
struct CombinedReviewSelectionRepairTests {
    /// Qwen's two identical answers for _DSC7903.ARW, recorded in the 6-ARW review run.
    static let recordedEchoAnswer = #"{"composition":"o2,o3","exposure":"o2,o3,o4","visibility":"o2,o3,o4","detail":"o2,o3"}"#

    static func claim(_ type: String, _ id: String) -> ReviewClaim {
        ReviewClaim(text: type + " text", type: type, evidence: [.init(kind: .observation, id: "stored-" + id)], uncertainty: "", contradictions: [])
    }

    @Test func `recorded echo answer is still rejected as a whole, so the retry must fix it`() {
        let candidates = ["composition": ["o2": Self.claim("composition", "o2"), "o3": Self.claim("composition", "o3")],
                          "exposure": ["o2": Self.claim("exposure", "o2")], "visibility": ["o2": Self.claim("visibility", "o2")],
                          "detail": ["o2": Self.claim("detail", "o2")]]
        // The selection contract is unchanged: a comma list is never an eligible row ID.
        #expect(throws: ReviewValidationIssue.self) {
            try CombinedReviewResponse.selectedReport(Self.recordedEchoAnswer, imageID: .init(rawValue: "image"), candidates: candidates,
                                                      limitations: [], regions: [], uninspected: [], incomplete: false,
                                                      preferredRows: ["composition": "o2", "exposure": "o2", "visibility": "o2", "detail": "o2"])
        }
    }

    @Test func `selection repair names the single-ID rule and the list mistake`() {
        let issue = ReviewValidationIssue(.unknownID, "selection.eligibleCriterionRow", field: "selection.composition")
        let repair = CombinedReviewResponse.repairInstruction(for: issue)
        #expect(repair.contains("exactly ONE"))
        #expect(repair.contains(#""o2,o3""#))
        #expect(repair.contains("Previous response failed validation: selection.eligibleCriterionRow"))
        // CombinedReviewExecution reserves 480 bytes for validation feedback.
        for field in ["composition", "exposure", "visibility", "detail"] {
            let text = CombinedReviewResponse.repairInstruction(for: .init(.unknownID, "selection.eligibleCriterionRow", field: "selection." + field))
            #expect(("\n" + text).utf8.count <= 480)
        }
    }

    @Test func `report rules tell the model not to copy the allowed list`() {
        #expect(CombinedReviewFeature.reportSelectionRules.contains("Never copy a whole list"))
        #expect(CombinedReviewFeature.reportSelectionRules.contains("Each value is ONE eligible row ID string or null to abstain."))
    }

    @Test func `coverage limitations name every missing criterion`() {
        let image = ReviewImageID(rawValue: "image")
        let none = CombinedReviewFeature.coverageLimitations(imageID: image, claims: [])
        #expect(none.map(\.id.rawValue) == ["composition", "exposure", "visibility", "detail"].map { "image:coverage:" + $0 })
        let some = CombinedReviewFeature.coverageLimitations(imageID: image, claims: [Self.claim("composition", "o2"), Self.claim("detail", "o3")])
        #expect(some.map(\.id.rawValue) == ["image:coverage:exposure", "image:coverage:visibility"])
        #expect(some.allSatisfy { $0.relatedEvidence.isEmpty && $0.reason.hasPrefix("No supported ") })
    }

    // Copied unchanged from RawCull/RawCullTests/ReviewDiagnosticsTests.swift: the existing
    // per-category fallback contract this fix must keep.
    @Test func `invalid selections recover validated priority rows without overriding null abstention`() throws {
        let exposure = ReviewClaim(text: "Soft lighting", type: "exposure", evidence: [.init(kind: .observation, id: "stored-light")], uncertainty: "", contradictions: [])
        let composition = ReviewClaim(text: "Subject beside a fence", type: "composition", evidence: [.init(kind: .observation, id: "stored-crop")], uncertainty: "", contradictions: [])
        let candidates = ["exposure": ["o3": exposure], "composition": ["o2": composition]]
        func parse(_ response: String, preferred: [String: String]) throws -> ReviewImageReport {
            try CombinedReviewResponse.selectedReport(response, imageID: .init(rawValue: "image"), candidates: candidates,
                                                      limitations: [], regions: [], uninspected: [], incomplete: false, preferredRows: preferred)
        }
        let wrong = #"{"composition":"o2","exposure":"o2,o3","visibility":null,"detail":"o3"}"#
        let recovered = try parse(wrong, preferred: ["exposure": "o3", "detail": "o3"])
        #expect(recovered.claims.count == 2)
        #expect(recovered.claims.last?.text == exposure.text)
        #expect(recovered.claims.last?.evidence == exposure.evidence)
        #expect(recovered.incomplete)
        #expect(recovered.limitations.contains { $0.id.rawValue == "image:selection-fallback:exposure" && $0.relatedEvidence == exposure.evidence })
        #expect(!recovered.claims.contains { $0.type == "detail" })
        #expect(try parse(wrong, preferred: ["exposure": "invented"]).claims.count == 1)
        #expect(throws: ReviewValidationIssue.self) { try parse(wrong.replacingOccurrences(of: #""composition":"o2""#, with: #""composition":"invented""#), preferred: ["exposure": "o3"]) }
        let abstention = try parse(#"{"composition":null,"exposure":null,"visibility":null,"detail":null}"#, preferred: ["exposure": "o3"])
        #expect(abstention.claims.isEmpty)
        #expect(abstention.limitations.isEmpty)
    }
}
