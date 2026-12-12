# RawCull-test

A test bench for [RawCull](../RawCull). Its two uses:

1. **Run RawCull's performance and AI-model tests** on the AI models already
   installed for RawCull, without building the app.
2. **Build new features** in `Sources/NewFeatures` and test them on real photos and
   models until they're complete. Then move them into RawCull. See
   [Docs/NewFeatures.md](Docs/NewFeatures.md).

It's a Swift package (macOS 27, Swift 6). It contains only the RawCull code those
tests need: 66 of RawCull's 345 source files.

## Layout

| Path | Contents |
|---|---|
| `Sources/RawCull` | Copies of RawCull production files under their original relative paths (`RawCull/X.swift` → `Sources/RawCull/X.swift`). They're byte-identical except `BurstCloseUpIdentity.swift`, an excerpt. |
| `Sources/NewFeatures` | Features under development, using the same compiler settings as the app. |
| `Tests/RawCullTests` | `CombinedReviewRealModelTests` (Qwen, SAM 3, CLIP) and the People Ranking suite. |
| `Tests/RawCullReleaseTests` | Release sharpness and AF comparison, plus the Combined Review input-contract probes. Details in [Docs/ReleaseTests.md](Docs/ReleaseTests.md). |
| `Tests/RawCullPerformanceTests` | Real ARW catalog benchmark. |
| `Tests/NewFeaturesTests` | Tests for staged features. |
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
| `make combinedreviewtest IMAGE=/path/photo.ARW` | Single-image Combined Review with Qwen, SAM 3 and CLIP |
| `make combinedselectiontest RELEASE_CATALOG=/path` | Six-ARW source probe and bounded comparison |
| `make combined-review CATALOG=/path REVIEW_ARGS='--output /tmp/x'` | `Scripts/RunCombinedReviewSix.py` |
| `make catalog-performance CATALOG=/path PERF_ARGS='--output /tmp/x'` | `Scripts/RunCatalogPerformance.py` |
| `make test-scripts` | The 9 script tests: mocked xcodebuild and temporary fixtures, no photos or models. The OpenCV crop test skips unless `cv2` and `numpy` are installed: `make test-scripts PYTHON=/path/to/python3` |
| `make eyestatetest RELEASE_CATALOG=/path` | Eye state for every face in a catalog of ARW files with people; writes a report and a labeling sheet. See [Docs/Features/EyeState.md](Docs/Features/EyeState.md) |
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

## What was adapted, and why

| File | Change |
|---|---|
| `Scripts/RunCombinedReviewSix.py`, `RunCatalogPerformance.py` | `xcodebuild -scheme RawCull-test-Package` replaces the RawCull project, scheme and test plan. The catalog runner's harness hash now covers `Package.swift` and `Package.resolved`. |
| `Scripts/RunRAW9PreviewBenchmark.py` | Uses the `Sources/RawCull/...` path and the root `Package.resolved`. |
| `Scripts/TestRunCatalogPerformance.py` | Expects the package scheme and the `RawCullPerformanceTests/CatalogPerformanceTests` target instead of the `RawCullPerformance` scheme. The other 8 script tests are unchanged copies from RawCull `version-3.5.4`. |
| `Scripts/RunCatalogPerformance.py`, `Tests/RawCullPerformanceTests/*` | The `navigation.*` phase (and its unit test) is removed. It drives `RawCullViewModel`, which pulls in most of the app. Run that phase in RawCull. |
| `Tests/RawCullReleaseTests/*` | Added `@testable import RawCull`. These files used to compile into the same module as the production code. `SharpnessBreakdown` is qualified as `RawCull.SharpnessBreakdown` because PhotoAnalysisKit has a type with the same name. |
| `Sources/RawCull/.../BurstCloseUpIdentity.swift` | Only `revision(_:)` was taken from `BurstCloseUpsView.swift`. The full view needs the zoom and preview stack. |
| `Tests/RawCullTests/PeopleRankingPreviewTests.swift` | The People Ranking suite, taken unchanged from `BurstCloseUpTests.swift`. |

Known limitation, inherited from RawCull: `RunCombinedReviewSix.py --frozen` reads
`Docs/CombinedReviewRegression/six-arw-inputs.json`, and that file doesn't exist in
RawCull either.

Known failure, also inherited from RawCull: on macOS 27.2.1, `make combinedinputstest`
fails one expectation in `verify installed inputs` (`CombinedReviewInputProbe.swift:190`).
The test expects the exact Foundation Models error text "Session ended without producing a
response" when Qwen's context is exhausted. RawCull's own `make combinedinputstest` fails at
the same check (line 189). All other probe steps run against the installed models.

## Keeping in sync with RawCull

`make check-drift` compares every copied file and package pin against `../RawCull`.
You can also pass a path: `sh Scripts/CheckRawCullDrift.sh /path/to/RawCull`.

- A production file marked `changed` means RawCull has moved on. Copy it again.
- If the build then reports a missing type, copy the file that declares it, under the same relative path.
- When RawCull's package pins change, update the revisions in `Package.swift`, copy
  RawCull's `Package.resolved` here and run `swift package resolve`.
