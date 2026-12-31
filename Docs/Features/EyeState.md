# Feature: eye state per detected face

Status: **moved into RawCull** (`RawCull/Intelligence/EyeState/`, branch `eye-state` off
`version-3.5.4`) and wired into Burst Review. RawCull-test holds an identical copy, kept
in step by `make check-drift`, plus the photo and model tests. Thresholds version 2 come from
150 labeled eyes in 62 ARW files. When Qwen is installed it judges each face and the aperture
is the fallback (see Calibration below).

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
3. **Per-eye classification** (`EyeStateThresholds`, version 2):

   | Condition | State | Reason |
   |---|---|---|
   | No landmarks, or the eye contour has fewer than 4 points | unknown | `noLandmarks`, `eyeNotFound` |
   | Head turned more than 0.6 rad (about 34°) | unknown | `faceTurned` |
   | Eye narrower than 8 px | unknown | `eyeTooSmall` |
   | Aperture below 0.13 | **closed** | |
   | Aperture 0.17 or more | **open** | |
   | In between | unknown | `ambiguousAperture` |

4. **Per-face state:** closed if either eye is closed; otherwise open if either eye is open;
   otherwise unknown. One closed eye is a culling defect, and a turned face with one visible
   open eye still counts as open.
5. **Model check (when Qwen is installed):** each face's eye-line crop (a square as wide as
   the face, centered 40% down the face box) goes to Qwen with a one-word question, open or
   closed (`EyeStateModel`). A clear answer decides the face; anything else leaves the aperture
   result. It runs outside the Vision gate, one face at a time, about 0.8 s per face. If Qwen
   fails, the frame gets the aperture result with `modelError` set, which isn't cached, so the
   next load asks Qwen again; cancellation still ends the analysis.
6. **People Ranking:** frames whose single face has closed eyes move after all other frames.
   Each group keeps RawCull's existing face-detail order. Unknown never moves a frame, and if
   every frame has closed eyes the order is unchanged.

## Where the code is

RawCull owns the code in `RawCull/Intelligence/EyeState/`. RawCull-test copies it unchanged
into `Sources/RawCull/Intelligence/EyeState/`; edit it in RawCull and copy it here again.

| File | Contents |
|---|---|
| `EyeState.swift` | `EyeState`, `EyeStateReason`, `EyeMeasurement`, `FaceEyeState`, `EyeStateResult`, and the per-face policy |
| `EyeStateThresholds.swift` | Versioned thresholds and per-eye classification |
| `EyeGeometry.swift` | Aperture measurement and coordinate conversion |
| `EyeStateAnalyzer.swift` | The Vision landmarks pass, matched to RawCull's face IDs |
| `EyeStateCache.swift` | Disposable on-disk cache, keyed like `FaceEvidenceCache` |
| `EyeStateLoader.swift` | Cache-first loading; RawCull supplies preview decoding, face evidence and file identity |
| `EyeAwarePeopleRanking.swift` | The People Ranking adjustment |
| `EyeStateModel.swift` | The Qwen question, eye-line crop and answer parsing; RawCull supplies the model as a closure |
| `EyeStateBadge.swift` | The face-strip badge (SwiftUI) |
| `EyeStateQwenSource.swift` | Hands RawCull's validated Qwen runtime to eye state; paused while Combined Review holds its lease; off when Settings › AI › "Check eyes with Qwen" is off |

Tests, in `Tests/RawCullTests/`:

- Copied unchanged from `RawCullTests/` (run in both repositories): `EyeStateTests.swift`,
  `EyeStateIntegrationTests.swift`, `EyeStateModelTests.swift`, `EyeStateQwenSourceTests.swift`.
  They cover geometry, thresholds, the per-face policy, coordinate conversion, the Vision pass
  on an image without faces, the cache, the ranking adjustment, the badge, the model check with
  a fake model (including the fallback when it fails), and the Qwen source.
- RawCull-test only: `EyeStateCalibrationTests.swift` (accuracy on the labeled sheet, no photos
  needed) and `EyeStateRealPhotoTests.swift` (the opt-in run behind `make eyestatetest`).

## Testing on real photos

You need a folder of raw files **with people in them**. The run reads ARW, NEF, CR2, CR3,
RAF, DNG, ORF and RW2. Sony and Nikon previews come from RawCull's maker-note parsers; the
other formats use the loader's ImageIO embedded-preview fallback, which is enough for eye
state because it only measures the decoded preview. RawCull itself culls ARW and NEF, so
other brands are a source of test faces, not a supported catalog.

```bash
make eyestatetest CATALOG=/path/to/people-photos
```

Without `CATALOG` it uses the people photos in `TestImages`. It judges faces with Qwen
(`ARGS=--no-qwen` for aperture only) and writes to `eyestatetest` in the run's result folder:

- `eye-state-report.json`: every face, both eyes, aperture, width, yaw, the model's answer,
  and the aperture and final states;
- `eye-state-labels.csv`: one row per eye, with the face's aperture, model and final states,
  and an empty `label` column.

To calibrate:

1. Open the photos and fill the `label` column with `open` or `closed` (leave it empty to skip).
2. Run:
   ```bash
   python3 -B Scripts/EvaluateEyeState.py ~/RawCullTestResults/<run>/eyestatetest/eye-state-labels.csv
   ```
   It prints how the current thresholds do on your labels (a confusion table), a per-face
   table for the aperture, the model and the final state, and the aperture cut that separates
   your labels best. Put better values in
   `EyeStateThresholds.initial` and bump its `version`, which also invalidates cached results.

## Calibration

Version 2 was set on 2026-12-13 from `make eyestatetest` on 62 ARW files in Downloads: 107 faces,
214 eyes, 150 labeled (37 closed). Eyes behind sunglasses, hidden in profile, or too blurry were
left unlabeled. Per face, against the labels:

| Thresholds (closed below / open from) | closed → closed | closed → open | open → closed | open → open | unknown |
|---|---|---|---|---|---|
| 0.15 / 0.22 (version 1) | 10 | 4 | 3 | 36 | 22 |
| **0.13 / 0.17 (version 2)** | 9 | 5 | 1 | 44 | 16 |

Calling an open face closed is the costly mistake, since People Ranking moves that frame last;
version 2 cuts it from 3 faces to 1 and decides 8 more open faces.

The labeled sheet is kept in `Tests/Fixtures/EyeState/eye-state-labels-2026-12-13.csv`
(measurements and labels only, no images). `EyeStateCalibrationTests` reclassifies it with the
current thresholds on every `make test`, and fails if open faces called closed rise above 1,
closed faces caught fall below 9, or open faces decided fall below 44. To recalibrate, label a
new run, add its sheet next to this one, and update the floors and this table together.

### Qwen

Closed eyes that Vision outlines as open (heads turned, looking down, laughing) can't be caught
by any aperture threshold: their contours measure 0.21–0.35, inside the open range. Pixel
darkness inside the eye, Vision's landmark precision, head pitch and Vision's capture quality
didn't separate them either, and CLIP scored no better than chance. Qwen3-VL 2B did. Per face,
`make eyestatetest` with Qwen on the same 75 labeled faces (19 closed):

| Method | closed → closed | closed → open | closed → unknown | open → closed | open → open | open → unknown |
|---|---|---|---|---|---|---|
| Aperture (version 2) | 9 | 5 | 5 | 1 | 43 | 12 |
| **Qwen on the eye-line crop (final)** | **10** | 9 | 0 | **0** | **56** | 0 |

(The aperture row differs by one open face from the table above, which is computed from the
rounded values in the saved sheet.) Qwen never called an open face closed and always answered.
It still misses 9 closed faces: tiny or blurry ones and eyes squeezed shut in laughter.

Its answers on borderline faces are unstable: an experiment on slightly larger crops of the
same photos caught 13, and three faces flipped between the runs. Asking about the face crop as
well would catch one more for twice the time.

Qwen can't run on saved numbers, and the photos stay out of the repository, so its check is
opt-in: with Qwen installed,

```bash
make eyestatecheck
```

runs `make eyestatetest`, copies the saved labels into the fresh sheet
(`Scripts/CheckEyeStateAccuracy.py`), and fails if fewer than 10 closed faces are caught or any
open face is called closed. `TestImages` has 6 of the 41 labeled photos, with 14 labeled faces. On
those, Qwen caught 3 of 6 closed faces on 2026-12-31 and called no open face closed, so 3 is the
floor there. The check refuses to judge a run without any labeled photo or without Qwen answers. Run it after changing the prompt, the crop or the model, and bump
`EyeStateModel.promptVersion`.

## In RawCull

Eye state runs in Burst Review only, and only when you ask for it:

- **Close-ups panel** ("Close-ups (n)" in the burst toolbar): `BurstDetectedFacesView` shows the
  face crops first, then loads eye state and puts an `EyeStateBadge` under each human face.
  `BurstDetectedFaceLoader.eyeStateLoader` shares the loader's preview decode (behind its work
  limiter), face evidence and catalog access.
- **Apply People Ranking**: `PeopleRankingPreview` checks each frame's eye state right after its
  face, and `EyeAwarePeopleRanking` moves frames whose face has closed eyes last.
  `Result.closedEyeFrames` lists them, and the button's help says how many moved. Unavailable
  eye state leaves a frame where face detail puts it. `candidateOrder` uses the cache only.
- **Settings › AI › "Check eyes with Qwen"** (on by default). `RawCullAISettingsModel` publishes
  the Qwen status to `EyeStateQwenSource`, and `CombinedReviewLease` pauses it while a review
  runs, so Qwen is never asked for eye state during AI Analysis.

After changing the eye-state code in RawCull, copy `RawCull/Intelligence/EyeState/`, the changed
hook-up files (`BurstDetectedFacesView.swift`, `PeopleRankingPreview.swift`,
`CombinedReviewLease.swift`) and the four test files here, then run `make check-drift`,
`make test` and `make eyestatecheck`.

## Open questions

- **App check:** the badges and the ranking help haven't been checked by eye in the running app.
- **Smoke tests:** the eye-state suites aren't in RawCull's `TestManifests/SmokeTests.txt`; they
  run in the full test plan.
- **Thresholds:** 0.13 and 0.17 rest on one labeling pass by Claude from face crops, with
  37 closed eyes. Check the labels and add photos with real blinks before trusting them further.
- **Closed eyes read as open:** without Qwen, eyes closed while looking down or laughing get
  an open-looking contour from Vision. With Qwen, 9 of 19 closed faces still read open.
- **Qwen stability:** borderline answers flip on small changes to the crop. More labeled
  blinks are needed before trusting its 10 of 19.
- **No yaw:** the landmarks pass returns no yaw, so the `faceTurned` rule never fires.
  A `VNDetectFaceRectanglesRequest` does return it, but applying the rule at 0.6 rad would make
  13 correctly open faces unknown; treating only the far eye as unknown is gentler.
- **One eye closed:** treated as closed (a wink or a half blink is usually a reject).
  Change `EyeStatePolicy.combine` if you'd rather call it unknown.
- **Squinting and smiles** narrow the eyes and can land in the ambiguous band. Labeling
  should show how often.
- **Sunglasses and glare:** landmarks are still placed, so these may read as open. Label
  them `closed` or skip them, depending on how you want them to rank.
