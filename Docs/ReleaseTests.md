# Release integration tests

Copied from RawCull's `RawCullReleaseTests/README.md` (`version-3.5.4`) and adapted to
RawCull-test, where these tests now live. Run every command from the RawCull-test root.

**What differs from RawCull:**

- **No Xcode project or test plans.** `RawCullReleaseTests` is a test target of the Swift
  package, run with `xcodebuild -scheme RawCull-test-Package`. The `ReleaseSharpness`
  and `ReleaseObjects` test plans are gone; the Makefile selects suites with `-only-testing`.
- **Production code comes from `Sources/RawCull`.** The tests use `@testable import RawCull`
  instead of compiling production files into the target. Release runs add
  `ENABLE_TESTABILITY=YES` for that reason.
- **Package pins are in the root `Package.resolved`,** with the same revisions as RawCull's.
- **The AI Objects test isn't here.** `ReleaseAIObjectsTest` and `make releaseaiobjectstest`
  were removed from RawCull in 3.4.9, together with the Objects analysis. RawCull's
  `make releastest` no longer exists either.

The Makefile passes each opt-in flag and path to the test runner through Xcode's
`TEST_RUNNER_` environment forwarding. Running the scheme without those flags runs only
the contract tests and skips real-photo and model work. Default locations:

| Variable | Default |
|---|---|
| `RELEASE_CATALOG` | `$HOME/Downloads` (ARW files directly in the folder, not subfolders) |
| `RELEASE_MODELS` | `$HOME/ModelAssets/Release/Models` |
| `RELEASE_TEST_DERIVED_DATA` | `build/ReleaseTests` |
| `INPUT_PROBE_OUTPUT` | `/tmp/rawcull-combined-input-probe` |

macOS must allow the terminal or IDE that runs the tests to read the catalog folder. If
access to Downloads is denied, grant it in System Settings → Privacy & Security.

To run only the sharpness contract tests, without photos:

```sh
xcodebuild test -scheme RawCull-test-Package -configuration Release \
  -destination 'platform=macOS,arch=arm64' -onlyUsePackageVersionsFromResolvedFile \
  -derivedDataPath build/ReleaseTests ENABLE_TESTABILITY=YES \
  -only-testing:RawCullReleaseTests/ReleaseSharpnessTest
```

## Sharpness scoring

```sh
make releasesharpnesstest
# Optional: another catalog (default: $HOME/Downloads)
make releasesharpnesstest RELEASE_CATALOG="/path/to/photos"
```

The sharpness command selects `RawCullReleaseTests/ReleaseSharpnessTest` in a Release
build. It requires no Qwen or SAM 3 models.
Every sharpness report opens with a plain-language results summary, ordering
comparisons, the photos most affected by AF information, and a prioritized visual
inspection worksheet. Its conclusion distinguishes valid software execution from
photographic correctness and explains how to build human-ranked regression pairs.
Incomplete runs do not claim a successful full-catalog evaluation.

Its real-photo test is enabled by `RAWCULL_RELEASE_SHARPNESS_RUN=1`, forwarded
by the Makefile. Without that flag the sharpness command runs only its report/numeric contracts.
Running a plan manually without a suite filter runs both suites' contracts;
the independent opt-in flags control the real-photo tests.

Sharpness uses the production `RawCullPhotoAnalysisAdapter`, scoring options,
RAW loader, and breakdown adapters from `Sources/RawCull`, and the pinned
PhotoAnalysisKit algorithm. Metadata supplies ISO (400 when unavailable), aperture,
and actual AF position. Every ARW is analyzed sequentially in 11 scenarios:

- All five presets at Balanced / 1024 px / Embedded Preview / metadata AF.
- Wildlife and Landscape with AF removed, using the same decoding conditions.
- Wildlife with Fast or High Precision quality, keeping 1024 px fixed.
- Wildlife at 2048 px, keeping Balanced quality fixed.
- Wildlife using RAW Demosaic, keeping Balanced / 1024 px fixed.

Each run writes `RawCull-Sharpness-<UUID>.md` in the catalog before analysis,
after each scenario, and at completion. The report includes configuration and
algorithm identity, metadata, final/global/subject/broad AF scores, local patch
scores, final/global ratios, blur sigma, saliency candidate counts, evidence
confidence, selected saliency rectangles, configured silhouette penalty strengths, focus diagnostics,
and timings. Optional evidence is shown as unavailable when the scalar facade
does not supply it; mask-only evidence is not inferred. Failed and unprocessed comparisons are preserved. The command
returns nonzero for failed, invalid, or incomplete scoring. Zero is a valid
score and missing subject/AF evidence remains explicitly unavailable.

These comparisons follow the sharpness scoring review of 2026-09-28 (RawCull's
`Docs/sharpness-scoring-review-2026-09-28.md`, removed from RawCull in `a5757da1`; read it with
`git -C ../RawCull show a5757da1^:Docs/sharpness-scoring-review-2026-09-28.md`). They do
not change production scoring or tune coefficients. Success verifies execution
and numeric validity, not photographic ranking accuracy. Expert-ranked burst
pairs are still needed to evaluate missing-subject fallback, sharp backgrounds,
small subjects, high ISO, low contrast, motion blur, and silhouettes. ISO/aperture
are recorded rather than varied, and no absolute Sharp/Soft labels are assigned.

## Combined Review input-contract probes

`make combinedinputstest` runs phase 1 diagnostics in the `RawCullReleaseTests` target,
using **Debug** so the probe can call PhotoAIKit's exact internal CLIP
preprocessor through `@testable import`. It uses the pinned package
sources without copying or modifying them. The probe is compiled only in Debug;
the Release sharpness commands are unaffected.

The opt-in run requires installed Qwen, OpenAI CLIP, and DataComp CLIP bundles:

```sh
make combinedinputstest \
  RELEASE_MODELS="$HOME/ModelAssets/Release/Models" \
  INPUT_PROBE_OUTPUT="/tmp/rawcull-combined-input-probe"
```

Both values shown are the defaults. RawCull's `INPUT_PROBE_MODELS` is `RELEASE_MODELS` here.

The model root contains `Qwen/qwen3_vl_2b`, `CLIP-OpenAI`, and `CLIP-DataComp`.
No photographs are required. The probe generates a grid, cyan circle, and four
colored corner markers in landscape, portrait, square, and extreme aspect ratios,
plus all eight EXIF orientations. It checks the actual preprocessors, compiled
input descriptors, Qwen projected image tokens, overview and source-crop paths,
finite/repeatable normalized CLIP embeddings, CLIP text truncation, and Qwen
single-image generation and context/output boundaries.

The output includes `input-contract.json` and denormalized PNG input previews.
The JSON records dependency revisions (read from the package root's `Package.resolved`), source coordinates, effective scale,
normalization, compiled scalar types, Float32 preprocessing hashes, Float16 bound
input hashes where applicable, content fingerprints, model responses, and explicit
unknowns. It is written atomically with incomplete/failed/passed status. The
Float16 conversion matters: CLIP's Float32 preprocessor output is not its bound
encoder tensor. PNGs are viewing aids; use the deterministic probe and recorded
scalar hashes to reproduce numeric inputs.

The only default test in this suite verifies synthetic orientation handling.
Model inference runs only with `RAWCULL_INPUT_PROBE_RUN=1`, forwarded by the
Makefile. The suite is outside the app's ordinary unit and smoke plans. A passed
input contract establishes geometry and runtime behavior for these exact assets;
it does not establish photographic accuracy or qualify alternate encoder shapes.
The phase 1 diagnostic decision was RawCull's `Docs/combined-review-input-contract.md`,
removed from RawCull in `a5757da1`; read it with
`git -C ../RawCull show a5757da1^:Docs/combined-review-input-contract.md`.

**Known failure on macOS 27.2.1:** `verify installed inputs` fails one expectation. It expects
the exact Foundation Models error text "Session ended without producing a response" when
Qwen's context is exhausted. RawCull fails at the same check, so this didn't come from the copy.
All other probe steps run. See the README.

## AF-center operator comparison

Export a fixed Wildlife / Balanced / 1024 px / embedded-preview dataset:

```sh
make releaseafcomparison RELEASE_CATALOG="/path/to/burst-photos"
python3 -m venv /tmp/rawcull-af-env
/tmp/rawcull-af-env/bin/pip install numpy opencv-python
/tmp/rawcull-af-env/bin/python Scripts/CompareAFSharpness.py "/path/to/AF-Comparison-UUID"
```

The exporter runs the production PhotoAnalysisKit analyzer on each full frame and
saves its AF-center score, anonymous PNG crops, source mapping, rectangle, and
failures in `manifest.json`. It mirrors the pinned package's sRGB normalization,
AF radius, Y conversion and integer crop bounds. Update this exporter if that
geometry changes. Production filtering retains full-frame context; the baselines
operate on the identical spatial crop with OpenCV reflect-101 boundaries. Thus
this compares complete scoring recipes, not just derivative kernels. Baselines
use grayscale 0–255, Laplacian variance (ksize 1), and mean Sobel magnitude (ksize 3),
as in the linked OpenCV article. No crop resizing or baseline denoising is applied.
Scores have different units; compare pair order, never absolute magnitudes.

Copy `pairs-template.csv` to `pairs.csv`. Explicitly choose pairs from the same
burst and intended subject; do not pair unrelated frames. IDs map to source files
in `manifest.json`. Example (leave labels blank initially):

```csv
burst,a,b,label
burst-01,image-0001,image-0002,
```

Run the script with `--pairs /path/to/pairs.csv` to create `review.html`. Open that
page and enter A, B, tie, or uncertain in the CSV, judging intended subject detail.
The page hides filenames, labels and scores and displays crops enlarged with
nearest-neighbor sampling. Inspect originals separately when the crop is ambiguous;
use uncertain if the AF point missed the intended subject. Do not inspect
`scores.json` or `agreement.md` until labeling is finished. Keep pairs/labels fixed
before comparing methods; use independent held-out bursts for any later tuning.

Rerun with `--pairs` to produce `agreement.md` and `agreement.json`. Reports count
correct, wrong, model ties, unavailable evidence, photographer ties, uncertain and
pending labels. Agreement excludes missing method scores, photographer ties and
uncertain labels; model ties count as non-agreement. Check coverage alongside
agreement. Multiple pairs from one burst are correlated, so this report does not
claim statistical significance or general superiority. It does not change app scoring.
