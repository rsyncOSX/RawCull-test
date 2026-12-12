# Feature: eye state per detected face

Status: **implemented in RawCull-test, ready for testing on real photos.** The thresholds
are an uncalibrated first guess; tomorrow's testing exists to calibrate them.

## Goal

For each face that RawCull detects in a burst frame, decide whether the eyes are
**open**, **closed** or **unknown**, and:

1. show that state on the face strip (`BurstDetectedFacesView`), one badge per face;
2. let People Ranking use it: a frame whose face has closed eyes should not be ranked
   ahead of a frame with open eyes.

## How it works

RawCull's face evidence (PhotoAnalysisKit `FaceEvidenceAnalyzer`) holds face rectangles
and a detail score, but no landmarks. The feature adds one Vision pass per frame:

1. **Landmarks:** `VNDetectFaceLandmarksRequest` runs on the same upright preview RawCull
   already decodes (1600 px), seeded with RawCull's face rectangles, so face IDs match the
   face strip exactly. It runs inside PhotoAnalysisKit's `VisionRequestGate.shared`, like every
   other Vision request in RawCull.
2. **Geometry:** for each eye contour, the two farthest points give the eye's long axis and
   its width in pixels. The contour's extent perpendicular to that axis, divided by the width,
   is the **aperture**. This is the measure from `Scripts/PeopleAssessmentPilot.swift`, and it
   doesn't depend on head roll or face size.
3. **Per-eye classification** (`EyeStateThresholds`, version 1):

   | Condition | State | Reason |
   |---|---|---|
   | No landmarks, or the eye contour has fewer than 4 points | unknown | `noLandmarks`, `eyeNotFound` |
   | Head turned more than 0.6 rad (about 34°) | unknown | `faceTurned` |
   | Eye narrower than 8 px | unknown | `eyeTooSmall` |
   | Aperture below 0.15 | **closed** | |
   | Aperture 0.22 or more | **open** | |
   | In between | unknown | `ambiguousAperture` |

4. **Per-face state:** closed if either eye is closed; otherwise open if either eye is open;
   otherwise unknown. One closed eye is a culling defect, and a turned face with one visible
   open eye still counts as open.
5. **People Ranking:** frames whose single face has closed eyes move after all other frames.
   Each group keeps RawCull's existing face-detail order. Unknown never moves a frame, and if
   every frame has closed eyes the order is unchanged.

## Where the code is

Everything is in `Sources/NewFeatures/EyeState/` and uses only public APIs, so it moves into
RawCull without changes:

| File | Contents |
|---|---|
| `EyeState.swift` | `EyeState`, `EyeStateReason`, `EyeMeasurement`, `FaceEyeState`, `EyeStateResult`, and the per-face policy |
| `EyeStateThresholds.swift` | Versioned thresholds and per-eye classification |
| `EyeGeometry.swift` | Aperture measurement and coordinate conversion |
| `EyeStateAnalyzer.swift` | The Vision landmarks pass, matched to RawCull's face IDs |
| `EyeStateCache.swift` | Disposable on-disk cache, keyed like `FaceEvidenceCache` |
| `EyeStateLoader.swift` | Cache-first loading; RawCull supplies preview decoding, face evidence and file identity |
| `EyeAwarePeopleRanking.swift` | The People Ranking adjustment |
| `EyeStateBadge.swift` | The face-strip badge (SwiftUI) |

Tests: `Tests/NewFeaturesTests/EyeState/`. They cover geometry, thresholds, the per-face
policy, coordinate conversion, the Vision pass on an image without faces, the cache,
the ranking adjustment, the badge presentation, and an opt-in run on real photos.

## Testing on real photos

You need a folder of ARW files **with people in them**. The test catalog in Downloads has
deer, so it will report no faces.

```bash
make eyestatetest RELEASE_CATALOG=/path/to/people-photos
```

It writes to `EYESTATE_OUTPUT` (default `/tmp/rawcull-eye-state`):

- `eye-state-report.json`: every face, both eyes, aperture, width, yaw, state and reason;
- `eye-state-labels.csv`: one row per eye, with an empty `label` column.

To calibrate:

1. Open the photos and fill the `label` column with `open` or `closed` (leave it empty to skip).
2. Run:
   ```bash
   python3 -B Scripts/EvaluateEyeState.py /tmp/rawcull-eye-state/eye-state-labels.csv
   ```
   It prints how the current thresholds do on your labels (a confusion table), and the
   aperture cut that separates your labels best. Put better values in
   `EyeStateThresholds.initial` and bump its `version`, which also invalidates cached results.

## Moving it into RawCull

1. Copy `Sources/NewFeatures/EyeState/` to `RawCull/Intelligence/EyeState/`, and the tests to
   `RawCullTests/`.
2. **Face strip** (`BurstDetectedFacesView.swift`):
   - Add `static let eyeStates = EyeStateLoader(sources: …)` next to `BurstDetectedFaceLoader`.
     Its sources are `BurstCloseUpIdentity.revision`, the loader's `decodePreview`, and
     `BurstDetectedFaceLoader.shared.evidence(for:)`.
   - In `load(_:)`, fetch `eyeStates(for:)` alongside the face crops and keep it in the loaded state.
   - In `cropTile`, show `EyeStateBadge(face: result.face(face.id))` under each human face crop.
3. **People Ranking** (`PeopleRankingPreview.swift`):
   - In `rank`, collect `singleFaceState` for each frame.
   - Return `EyeAwarePeopleRanking.order(urls, baseline: rankedIndices(details:), eyeStates:)`.
   - For `candidateOrder`, use the cache-only `cachedEyeStates(for:)` so it never decodes.
   - Add `eyeStates` to `Result` if the UI should explain the order.
4. Run RawCull's full test plan, and recheck People Ranking on labeled bursts with
   `Scripts/EvaluatePeopleRanking.py`.

## Open questions

- **Thresholds:** 0.15 and 0.22 are guesses until they're checked against labeled photos.
- **One eye closed:** treated as closed (a wink or a half blink is usually a reject).
  Change `EyeStatePolicy.combine` if you'd rather call it unknown.
- **Squinting and smiles** narrow the eyes and can land in the ambiguous band. Labeling
  should show how often.
- **Sunglasses and glare:** landmarks are still placed, so these may read as open. Label
  them `closed` or skip them, depending on how you want them to rank.
