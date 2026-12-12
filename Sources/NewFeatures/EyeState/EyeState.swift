import Foundation

/// Whether an eye, or the eyes of one face, look open in an upright preview.
nonisolated enum EyeState: String, Codable, Sendable, CaseIterable {
    case open
    case closed
    case unknown
}

/// Why an eye is `unknown`. `nil` for open and closed eyes.
nonisolated enum EyeStateReason: String, Codable, Sendable {
    /// Vision returned no landmarks for this face.
    case noLandmarks
    /// The eye contour is missing or has too few points to measure.
    case eyeNotFound
    /// The eye is narrower than `EyeStateThresholds.minimumEyeWidthPixels`.
    case eyeTooSmall
    /// The head is turned more than `EyeStateThresholds.maximumYawRadians`.
    case faceTurned
    /// The aperture lies between the closed and open thresholds.
    case ambiguousAperture
}

/// One eye of one face.
nonisolated struct EyeMeasurement: Codable, Equatable, Sendable {
    let state: EyeState
    /// Eyelid opening divided by eye width; independent of head roll and face size.
    let aperture: Double?
    /// Eye width along its long axis, in preview pixels.
    let widthPixels: Double?
    let reason: EyeStateReason?

    static func unknown(_ reason: EyeStateReason, aperture: Double? = nil, widthPixels: Double? = nil) -> EyeMeasurement {
        EyeMeasurement(state: .unknown, aperture: aperture, widthPixels: widthPixels, reason: reason)
    }
}

/// Eye state for one `FaceEvidence`, identified by the same face ID.
nonisolated struct FaceEyeState: Codable, Equatable, Sendable, Identifiable {
    /// `FaceEvidence.id` of the face this belongs to.
    let id: Int
    /// The eye on the image's left side, which is the subject's right eye.
    let left: EyeMeasurement
    /// The eye on the image's right side.
    let right: EyeMeasurement
    let yawRadians: Double?

    var state: EyeState {
        EyeStatePolicy.combine(left.state, right.state)
    }
}

nonisolated enum EyeStatePolicy {
    /// Closed if either eye is closed (a wink or half blink is a reject), otherwise
    /// open if either eye is open (a turned face may show one eye), otherwise unknown.
    static func combine(_ first: EyeState, _ second: EyeState) -> EyeState {
        if first == .closed || second == .closed { return .closed }
        if first == .open || second == .open { return .open }
        return .unknown
    }
}

/// Eye states for every face in one `FaceEvidenceResult`, in the same order.
nonisolated struct EyeStateResult: Codable, Equatable, Sendable {
    /// Bump when the measurement or the result format changes.
    static let algorithmVersion = 1

    let algorithmVersion: Int
    let thresholds: EyeStateThresholds
    let landmarksRevision: Int
    /// `FaceEvidenceResult.detectorRevision` of the faces these eyes belong to.
    let faceDetectorRevision: Int
    let previewWidth: Int
    let previewHeight: Int
    let faces: [FaceEyeState]

    func face(_ id: Int) -> FaceEyeState? {
        faces.first { $0.id == id }
    }

    /// The state People Ranking uses: defined only when the frame has exactly one face,
    /// matching People Ranking's own single-face requirement.
    var singleFaceState: EyeState? {
        faces.count == 1 ? faces[0].state : nil
    }
}
