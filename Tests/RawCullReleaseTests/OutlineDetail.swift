import Foundation
import PhotoAIContracts
import PhotoAIWorkflows
@testable import RawCull
import RawCullCore

/// Outline scoring for RunSoftFrames.py --outline. The measuring is RawCull's own SubjectOutlineDetail;
/// only the steps around it are repeated here from SAM3SubjectOutlineFinder (in RawCullAIModelRuntime)
/// and SubjectOutlineScoring, which need the full app.
struct OutlineDetail {
    let segmentation: ObjectSegmentationService

    struct Result {
        let value: Float
        let area: String
        /// SubjectHeadDetail's score; nil without a clear head.
        let head: Float?
        /// False when neither an animal nor a head was found.
        let hasSubject: Bool
    }

    func score(_ file: FileItem) async throws -> Result? {
        guard let image = await SubjectOutlineDetail.fullSizePreview(for: file.url),
              let small = await SubjectOutlineDetail.outlineImage(from: image) else { return nil }
        let source = AIImageSource(id: file.id, url: file.url, displayName: file.name)
        let heads = try await segmentation.segment(image: small, source: source, concept: SegmentationConcept("head")).instances
        var head: Float?
        let bestHead = heads.max { $0.score < $1.score }.flatMap { $0.score >= 0.5 ? $0 : nil }
        if let bestHead {
            head = await SubjectHeadDetail.score(image, inside: bestHead.mask)
        }
        var hasSubject = bestHead != nil
        for concept in ["bird", "animal"] {
            let found = try await segmentation.segment(image: small, source: source, concept: SegmentationConcept(concept)).instances
            if let best = found.max(by: { $0.score < $1.score }), best.score >= 0.5 {
                hasSubject = true
                if let value = await SubjectOutlineDetail.score(image, inside: best.mask) {
                    return Result(value: value, area: "outline", head: head, hasSubject: true)
                }
                break
            }
        }
        let point = file.afFocusNormalized
        let usesPoint = point.map { !SubjectOutlineDetail.isFocusPlaceholder($0) } ?? false
        return await SubjectOutlineDetail.score(image, around: point).map {
            Result(value: $0, area: usesPoint ? "focus point" : "frame", head: head, hasSubject: hasSubject)
        }
    }
}
