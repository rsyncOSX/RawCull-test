# RawCull-test

A test bench for [RawCull](../RawCull). Its two uses:

1. **Run RawCull's performance and AI-model tests** on the AI models already
   installed for RawCull, without building the app.
2. **Test RawCull features on real photos and installed models**, with the same code at the
   same relative paths as RawCull. Eye state is the first: see
   [Docs/Features/EyeState.md](Docs/Features/EyeState.md).

It's a Swift package (macOS 27, Swift 6). It contains only the RawCull code those
tests need: 77 of RawCull's 355 source files.

## Layout

| Path | Contents |
|---|---|
| `Sources/RawCull` | Copies of RawCull production files under their original relative paths (`RawCull/X.swift` → `Sources/RawCull/X.swift`). They're byte-identical except `BurstCloseUpIdentity.swift`, an excerpt. |
| `Tests/RawCullTests` | `CombinedReviewRealModelTests` (Qwen, SAM 3, CLIP), `QwenRealModelTests` (one vision request on the installed Qwen), the People Ranking suite, and the eye-state suites: four copied from RawCull, plus the calibration test and the real-photo run. |
| `Tests/RawCullReleaseTests` | Release sharpness and AF comparison, plus the Combined Review input-contract probes. Details in [Docs/ReleaseTests.md](Docs/ReleaseTests.md). |
| `Tests/RawCullPerformanceTests` | Real ARW catalog benchmark. |
| `Tests/Fixtures` | Saved measurements and labels for photo-free tests (eye state). |
| `Scripts` | The performance, AI-model and people runners and analyzers, copied from RawCull's `Scripts`. |

The library target is named `RawCull`, so tests keep using `@testable import RawCull`.
Package revisions are pinned to the same commits as RawCull's `Package.resolved`.

## Commands

```bash
make test
```

That's `swift test`: everything that needs no photos or models. Opt-in tests show up as skipped.

```bash
make models
```

Checks the installed bundles under `~/ModelAssets/Release/Models`.

| Command | What it runs |
|---|---|
| `make combinedinputstest` | Qwen/CLIP input-contract probes on the installed models |
| `make releasesharpnesstest RELEASE_CATALOG=/path` | Sharpness scoring on a catalog of ARW files |
| `make releaseafcomparison RELEASE_CATALOG=/path` | AF comparison dataset export |
| `make qwentest IMAGE=/path/photo.ARW` | The installed Qwen answers one vision request (about 45 s) |
| `make combinedreviewtest IMAGE=/path/photo.ARW` | Single-image Combined Review with Qwen, SAM 3 and CLIP |
| `make combinedselectiontest RELEASE_CATALOG=/path` | Six-ARW source probe and bounded comparison |
| `make combined-review CATALOG=/path REVIEW_ARGS='--output /tmp/x'` | `Scripts/RunCombinedReviewSix.py`: Combined Review of every ARW in the folder |
| `make catalog-performance CATALOG=/path PERF_ARGS='--output /tmp/x'` | `Scripts/RunCatalogPerformance.py` |
| `make test-scripts` | The 15 script tests: mocked xcodebuild and temporary fixtures, no photos or models. The OpenCV crop test skips unless `cv2` and `numpy` are installed: `make test-scripts PYTHON=/path/to/python3` |
| `make eyestatetest RELEASE_CATALOG=/path` | Eye state for every face in a catalog of raw files with people, with Qwen when installed; writes a report and a labeling sheet. See [Docs/Features/EyeState.md](Docs/Features/EyeState.md) |
| `make eyestatecheck` | `eyestatetest` on the labeled catalog, then fails if Qwen's accuracy drops below the saved floors |
| `make burst-agreement PHOTOS=/path` | How often RawCull's burst pick is a frame you tagged (keyword `web`) or exported in DxO PhotoLab, per confidence level. Reads photos and sidecars only; results, with file names, go to the ignored `build/BurstAgreement` |
| `make soft-frames CATALOG=/path` | How well the sharpness score finds frames you rejected as soft (**X** in RawCull, then **File → Export Ratings to XMP…**). Needs a full card where every soft frame, and nothing else, is rejected. Results go to the ignored `build/SoftFrames`. `SOFT_ARGS=--head` measures around the head instead and writes to `build/SoftFramesHead`; `SOFT_ARGS=--outline` measures inside the animal's outline at full size and writes to `build/SoftFramesOutline` |
| `make check-drift` | Lists which copied files differ from `../RawCull` |

[Docs/ReleaseTests.md](Docs/ReleaseTests.md) explains the release-test commands in detail:
the 11 sharpness scenarios, the report contents, the input-probe outputs and the AF
comparison workflow.

To use other model locations, set `RELEASE_MODELS`, or `RELEASE_QWEN`, `RELEASE_SAM3`
and `RELEASE_CLIP` individually. The analyzers (`AnalyzeGridPreparation.py`,
`AnalyzeSourceLoadDiagnostics.py`, `ExportCatalogTrace.py`, `ValidateCatalogSignposts.py`,
`FreezeCombinedReviewBaseline.py`, `CompareAFSharpness.py`, `EvaluatePeopleRanking.py`) and
the standalone Swift diagnostics run exactly as described in
[RawCull's Scripts/README.md](../RawCull/Scripts/README.md).
`RunRAW9PreviewBenchmark.py` now compiles `Sources/RawCull/Model/Handlers/RAWPreviewRenderer.swift`.

[Docs/BurstMeasurements.md](Docs/BurstMeasurements.md) is the guide to `burst-agreement`,
`soft-frames` and `Scripts/MeasureBurstAgreement.py`: how to prepare the photos, read the
results and use the options.

`--outline` measures with RawCull's own `SubjectOutlineDetail.swift`. `OutlineDetail.swift`
repeats only the steps around it: finding the outline, and the fallback without one.

`BurstAgreementExport.swift` repeats the app's default scoring settings and three small
steps from `SharpnessScoringModel`, `SimilarityBurstGroupingModel` and
`BurstWorkflowController`, which need the full app. `make check-drift` doesn't cover
those steps: check them when RawCull's scoring, grouping or ranking changes.

## What was adapted, and why

| File | Change |
|---|---|
| `Scripts/RunCombinedReviewSix.py`, `RunCatalogPerformance.py` | `xcodebuild -scheme RawCull-test` replaces the RawCull project, scheme and test plan. The catalog runner's harness hash now covers `Package.swift` and `Package.resolved`. |
| `Scripts/RunRAW9PreviewBenchmark.py` | Uses the `Sources/RawCull/...` path and the root `Package.resolved`. |
| `Scripts/TestRunCatalogPerformance.py` | Expects the package scheme and the `RawCullPerformanceTests/CatalogPerformanceTests` target instead of the `RawCullPerformance` scheme. The other 8 script tests are unchanged copies from RawCull `version-3.5.4`. |
| `Scripts/RunCatalogPerformance.py`, `Tests/RawCullPerformanceTests/*` | The `navigation.*` phase (and its unit test) is removed. It drives `RawCullViewModel`, which pulls in most of the app. Run that phase in RawCull. |
| `Tests/RawCullReleaseTests/*` | Added `@testable import RawCull`. These files used to compile into the same module as the production code. `SharpnessBreakdown` is qualified as `RawCull.SharpnessBreakdown` because PhotoAnalysisKit has a type with the same name. |
| `Sources/RawCull/.../BurstCloseUpIdentity.swift` | Only `revision(_:)` was taken from `BurstCloseUpsView.swift`. The full view needs the zoom and preview stack. |
| `Tests/RawCullTests/PeopleRankingPreviewTests.swift` | The People Ranking suite, taken unchanged from `BurstCloseUpTests.swift`. |

Known limitation, inherited from RawCull: `RunCombinedReviewSix.py --frozen` reads
`Docs/CombinedReviewRegression/six-arw-inputs.json`, and that file doesn't exist in
RawCull either. Without it, `--frozen` stops with a usage error. Without `--frozen`, the
runner reviews every ARW in the folder, not only six.

## Keeping in sync with RawCull

`make check-drift` compares every copied file and package pin against `../RawCull`.
You can also pass a path: `sh Scripts/CheckRawCullDrift.sh /path/to/RawCull`.
The last line sums up: `0 changed: in sync` means there is nothing to do. `only here` marks files
that RawCull doesn't have, and `excerpt` marks partial copies, which are not compared.

- A production file marked `changed` means RawCull has moved on. Copy it again.
- If the build then reports a missing type, copy the file that declares it, under the same relative path.
- When RawCull's package pins change, update the revisions in `Package.swift`, copy
  RawCull's `Package.resolved` here and run `swift package resolve`.
