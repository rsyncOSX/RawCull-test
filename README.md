# RawCull-test

A test bench for [RawCull](../RawCull). Its two uses:

1. **Run RawCull's performance and AI-model tests** on the AI models already
   installed for RawCull, without building the app.
2. **Test RawCull features on real photos and installed models**, with the same code at the
   same relative paths as RawCull. Eye state is the first: see
   [Docs/Features/EyeState.md](Docs/Features/EyeState.md).

It's a Swift package (macOS 27, Swift 6). It contains only the RawCull code those
tests need: 80 of RawCull's 379 source files.

## Layout

| Path | Contents |
|---|---|
| `Sources/RawCull` | Copies of RawCull production files under their original relative paths (`RawCull/X.swift` → `Sources/RawCull/X.swift`). They're byte-identical except `BurstCloseUpIdentity.swift`, an excerpt. |
| `Tests/RawCullTests` | `CombinedReviewRealModelTests` (Qwen, SAM 3, CLIP), `QwenRealModelTests` (one vision request on the installed Qwen), the People Ranking suite, and the eye-state suites: four copied from RawCull, plus the calibration test and the real-photo run. |
| `Tests/RawCullReleaseTests` | Release sharpness and AF comparison, plus the Combined Review input-contract probes. Details in [Docs/ReleaseTests.md](Docs/ReleaseTests.md). |
| `Tests/RawCullPerformanceTests` | Real ARW catalog benchmark. |
| `Tests/Fixtures` | Saved measurements and labels for photo-free tests (eye state), and the list of photos each test uses. |
| `Scripts` | `RunTests.py`, which runs every test, and the performance, AI-model and people runners and analyzers, copied from RawCull's `Scripts`. |

The library target is named `RawCull`, so tests keep using `@testable import RawCull`.
Package revisions are pinned to the same commits as RawCull's `Package.resolved`.

## Running the tests

You need Xcode 27 with the macOS 27 SDK, Python 3, the AI models in
`~/ModelAssets/Release/Models` and the test photos in `~/TestImages`. Run every command from the
root of this repository. The first build downloads the pinned packages from GitHub.

### Run everything

A quick run with a few photos for each test, about 25 minutes:

```bash
make test-minimal
```

The whole catalog, about 40 minutes:

```bash
make test-full
```

Then write [Docs/QualityReport.md](Docs/QualityReport.md) from the latest full run. It documents what
was tested, on how many photos, with which result, and what the result doesn't show:

```bash
make quality-report
```

A run continues when a test fails, and the command fails at the end if any test failed or could not
run. The Mac stays awake meanwhile. Don't change files in this repository during a run: the
performance test then fails, because it can't say which code it measured.

### Run one test

Every test has its own `make` command. It uses the small set unless you add `SET=full`:

```bash
make eyestatetest
```

```bash
make eyestatetest SET=full
```

### Where the results are

Every run gets a new folder in `~/RawCullTestResults`, readable only by you:

```text
2026-12-31_143005-minimal/
  summary.md           result, time and key numbers for each test, and why a test failed
  summary.json         the same for scripts
  quality-report.md    only when all tests ran
  qwentest/            log (output.log), Xcode result bundle (.xcresult) and the test's own files
  eyestatetest/
  ...
```

Set `RESULTS=/path` to use another folder. The photo folders are only read. Results can contain
crops and file names of your photos, which is why they are outside the repository. Delete old runs
when you don't need them; `build` holds only build products and copies of photos.

### What makes a test OK

| Result | Meaning |
|---|---|
| passed | The checks below held, **and** Xcode recorded the test as run and passed. `xcodebuild` also prints `TEST SUCCEEDED` when a test was skipped, so that line alone isn't enough. |
| measured | It ran without errors, but there is no right answer to compare with |
| failed | A check failed. `summary.md` says which. |
| not run | Photos, a model or the RawCull checkout is missing. This also fails the run. |

| Command | Passes when | Small set | Full set |
|---|---|---|---|
| `make models` | Qwen, SAM 3, CLIP-DataComp and CLIP-OpenAI are installed | – | – |
| `make check-drift` | Every copied file and package pin is identical to `../RawCull` | – | – |
| `make test-scripts` | All script tests pass. They need no photos or models. The OpenCV crop test skips unless `cv2` and `numpy` are installed. | – | – |
| `make test` | All fast Swift tests pass. The tests that need photos or models are skipped here. | – | – |
| `make combinedinputstest` | Qwen and CLIP get images in the size, orientation and format they expect, and give repeatable results | drawn images | same |
| `make qwentest` | Qwen loads and answers a question about a photo | 1 | 1 |
| `make eyestatetest` | At least one face is found, every photo is read and Qwen gives no errors | 8 | 136 |
| `make eyestatecheck` | On the labeled photos: as many closed faces caught as in the saved run, and no open face called closed. Runs `eyestatetest` first. | 6 labeled | 6 labeled |
| `make releasesharpnesstest` | Every photo gets a valid score with all 11 settings | 6 | 24 |
| `make releaseafcomparison` | Every photo gives a crop around the camera's focus point, and a score for it | 6 | 24 |
| `make soft-frames` | On photos with known focus: as many soft frames found as in the saved run, no more in-focus frames marked, every frame of a blurred burst labeled, and head scores within 2 % | 31 | same |
| `make burst-agreement` | Never passes, only *measured*: grouping and ranking ran without errors | 31 | same |
| `make catalog-performance` | Loading, browsing, zooming, cancelling and caching all give correct results within the limits for simultaneous work. Times are only measured. | 11, once | 375, three times |
| `make combinedreviewtest` | Combined Review of one photo gives a report with statements and a usable close-up | 1 | 1 |
| `make combinedselectiontest` | All six photos finish, and the comparison picks no winner without SAM 3 and CLIP | 6 | 6 |
| `make combined-review` | Every step completes for every photo, and each report covers composition, exposure, visibility and detail or says what is missing | 2 | 6 |

Passing says that the functions work and are as good as in the saved runs. It doesn't say that a
review reads well: open the reports in `combined-review/evidence` and compare them with the photos.

### Your own photos

| Command | Option |
|---|---|
| `qwentest`, `combinedreviewtest` | `IMAGE="$HOME/Pictures/photo.ARW"` |
| `eyestatetest`, `releasesharpnesstest`, `releaseafcomparison`, `combined-review`, `catalog-performance` | `CATALOG=/path/to/folder` |
| `combinedselectiontest` | `CATALOG=/path/to/folder` with exactly six ARW files |
| `soft-frames` | `CATALOG=/path/to/card`, with the soft frames rejected in RawCull and exported to XMP |
| `burst-agreement` | `PHOTOS=/path/to/archive`, with your DxO PhotoLab keywords or exports |

- Only photos directly in the folder count, except for `soft-frames` and `burst-agreement`, which
  also search subfolders.
- macOS may block the tests from reading a folder on an external drive. Copy the photos to your Mac
  first. `IMAGE` is copied for you.
- `ARGS` passes extra options to a test, for example `ARGS='--runs 1'` for `catalog-performance`,
  `ARGS=--no-qwen` for `eyestatetest`, or `ARGS=` for `soft-frames` with the normal sharpness
  score. The options are listed at the top of each script in `Scripts`.
- `TEST_IMAGES`, `RELEASE_MODELS` and `RESULTS` move the photo catalog, the models and the results.

[Docs/BurstMeasurements.md](Docs/BurstMeasurements.md) is the guide to `soft-frames`,
`burst-agreement` and `Scripts/MeasureBurstAgreement.py`: how to prepare the photos and read the
numbers. With your own photos these two are *measured*, not passed.

### The photo catalog

`TestImages` has 514 different raw photos picked for these tests, in 541 files: 27 are in two sets. It isn't in this repository.

| Folder | Photos | Contents |
|---|---|---|
| `1_MixedSix` | 6 | One each: large animal, small distant bird, herd, cluttered background, portrait orientation, out of focus |
| `2_Wildlife` | 375 | Complete bursts, sharp and soft frames mixed |
| `3_People` | 136 | Open and closed eyes, sunglasses, profiles; ARW, CR2 and RAF |
| `4_Sharpness` | 24 | Three frames from each of eight bursts, also in `2_Wildlife` |

[Tests/Fixtures/TestImages.json](Tests/Fixtures/TestImages.json) lists the photos each test uses.
Keep exactly six ARW files in `1_MixedSix`.

Three things would make the tests stronger:

- **Tagged frames:** 10 of the 112 photos tagged in December are in the catalog. The others are
  found automatically when you add them, in a new folder such as `5_SoftFrames`.
- **Labeled eyes:** 6 of the 41 photos with labeled eyes are in `3_People`. Add the others there.
- **Your picks:** no catalog photo has a DxO keyword, so `burst-agreement` can't say how often
  RawCull picks the frame you would. Run it on your own archive.

### If something goes wrong

| Problem | Cause and fix |
|---|---|
| `photo not found` or `no photos in` | `TestImages` isn't complete, or is somewhere else: set `TEST_IMAGES`. |
| `Operation not permitted` for a photo | macOS stopped the test from opening it. Copy the photos to a folder on your Mac. |
| `model not installed` | Install it for RawCull, or set `RELEASE_MODELS`. |
| `differs from RawCull` | RawCull has moved on. See [Keeping in sync with RawCull](#keeping-in-sync-with-rawcull). |
| `head scores differ from the saved run` | RawCull's measurement, a package, a model or macOS changed the result. Look at the photos before you accept it. |

To run only some of the fast Swift tests, give part of a suite or test name:

```bash
swift test --filter EyeStateTests
```

### More about the tests

[Docs/ReleaseTests.md](Docs/ReleaseTests.md) explains the release-test commands in detail:
the 11 sharpness scenarios, the report contents, the input-probe outputs and the AF
comparison workflow.

The analyzers (`AnalyzeGridPreparation.py`,
`AnalyzeSourceLoadDiagnostics.py`, `ExportCatalogTrace.py`, `ValidateCatalogSignposts.py`,
`FreezeCombinedReviewBaseline.py`, `CompareAFSharpness.py`, `EvaluatePeopleRanking.py`) and
the standalone Swift diagnostics run exactly as described in
[RawCull's Scripts/README.md](../RawCull/Scripts/README.md).
`RunRAW9PreviewBenchmark.py` now compiles `Sources/RawCull/Model/Handlers/RAWPreviewRenderer.swift`.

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
| `Scripts/RunTests.py`, `QualityReport.py`, `ResultsFolder.py`, `CheckSoftFrames.py` | Only here: they run the tests, collect the results and write the reports. |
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
