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

    func score(_ file: FileItem) async throws -> (value: Float, area: String)? {
        guard let image = await SubjectOutlineDetail.fullSizePreview(for: file.url),
              let small = await SubjectOutlineDetail.outlineImage(from: image) else { return nil }
        let source = AIImageSource(id: file.id, url: file.url, displayName: file.name)
        for concept in ["bird", "animal"] {
            let found = try await segmentation.segment(image: small, source: source, concept: SegmentationConcept(concept)).instances
            if let best = found.max(by: { $0.score < $1.score }), best.score >= 0.5 {
                if let value = await SubjectOutlineDetail.score(image, inside: best.mask) { return (value, "outline") }
                break
            }
        }
        let point = file.afFocusNormalized
        let usesPoint = point.map { !SubjectOutlineDetail.isFocusPlaceholder($0) } ?? false
        return await SubjectOutlineDetail.score(image, around: point).map { ($0, usesPoint ? "focus point" : "frame") }
    }
}
