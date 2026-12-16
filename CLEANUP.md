# Cleaning up RawCull now that RawCull-test exists

RawCull-test now runs RawCull's performance and installed-model tests, and the
new-feature work. This guide lists what can leave RawCull, what must stay, and the
order to do it in. It changes nothing by itself. Do the cleanup on a branch in RawCull.

Inventory as of RawCull 3.5.3 (build 480) and RawCull-test `dcfe932`.

## Where a test belongs

- **Needs real data** (real photos or the installed AI models): RawCull-test.
- **Synthetic** (generated images, fixtures, temporary files, mocks): RawCull.
- **Tests stay with the code they test.** Synthetic tests of code that lives only in
  RawCull-test stay here: the script tests (`make test-scripts`), the catalog report
  tests and the eye-state tests on saved measurements.
- **Placement doesn't depend on speed.** In RawCull, a synthetic test that gets slow goes
  into `make test-performance`, not the smoke tests, so `make release-check` stays fast.
  The two tests there now, the data-race stress test and the Vision indexing benchmark,
  are synthetic and stay in RawCull.

## What stays in RawCull

These are the release pipeline, repository checks, and tests that belong to the app.
None of them depends on anything that moves out.

| Item | Why it stays |
|---|---|
| `RawCullTests` (except `CombinedReviewRealModelTests.swift` and one test in `QwenFeatureTests.swift`) | Unit and Smoke tests for the app itself, hosted in the app |
| `Smoke.xctestplan`, `RawCull.xctestplan`, `TestManifests/SmokeTests.txt` | `make test-smoke`, part of `make release-check` |
| `Performance.xctestplan`, `TestManifests/PerformanceTests.txt` | `make test-performance`: concurrency and Vision indexing stress tests inside `RawCullTests` (not the catalog benchmark) |
| `Scripts/release.sh` | Archive, sign and upload |
| `Scripts/VerifyModelProvenance.py` + `TestModelProvenance.py` | `make release-preflight` / `verify-model-provenance` |
| `Scripts/VerifyAIImportBoundary.sh` | `make verify-ai-import-boundary` (release-check) |
| `Scripts/VerifyTestEnumeration.swift` | `verify-smoke-manifest` / `verify-performance-manifest` |
| `Scripts/SyncReadmeVersion.sh` | `make sync-readme-version` |
| `Scripts/TestMCPRelease.sh`, `Tools/RawCullMCP` | `make test-mcp-release` (release-check) |
| `Scripts/AssessBursts.py`, `PrepareBursts.py` + `TestAssessBursts.py`, `TestPrepareBursts.py` | Drive the installed app through its MCP helper, so they need no RawCull source code. They weren't moved. |

## What leaves RawCull

Everything below now lives in RawCull-test, where it has been verified on a fresh clone.

### Scripts

| RawCull file | In RawCull-test |
|---|---|
| `Scripts/RunCatalogPerformance.py` | adapted (package scheme, no `navigation.*` phase) |
| `Scripts/ExportCatalogTrace.py` | same |
| `Scripts/ValidateCatalogSignposts.py` | same |
| `Scripts/AnalyzeGridPreparation.py` | same |
| `Scripts/AnalyzeSourceLoadDiagnostics.py` | same |
| `Scripts/RunRAW9PreviewBenchmark.py` | adapted (paths) |
| `Scripts/RAW9PreviewBenchmark.swift` | same |
| `Scripts/BenchmarkGridPreparation.swift` | same |
| `Scripts/BenchmarkJPEGEncoding.swift` | same |
| `Scripts/RunCombinedReviewSix.py` | adapted (package scheme) |
| `Scripts/FreezeCombinedReviewBaseline.py` | same |
| `Scripts/CompareAFSharpness.py` | same |
| `Scripts/PeopleAssessmentPilot.swift` | same |
| `Scripts/EvaluatePeopleRanking.py` | same |

### Moved to PhotoAnalysisKit

The catalog evaluation compares PhotoAnalysisKit revisions and uses no RawCull code, so it
went to PhotoAnalysisKit rather than here. Done: RawCull `version-3.5.4` (`4c0be131`) and
PhotoAnalysisKit `v1.4.3`.

| RawCull file | In PhotoAnalysisKit |
|---|---|
| `Scripts/RunPhotoAnalysisCatalog.py` | `Tools/CatalogEvaluation/`, adapted (builds from that clone; default revision is RawCull's pin, else `HEAD`) |
| `Scripts/PhotoAnalysisCatalog.swift` | `Tools/CatalogEvaluation/`, same |

### Tests and Xcode configuration

| RawCull item | Notes |
|---|---|
| `RawCullTests/CombinedReviewRealModelTests.swift` | Opt-in, installed models; in RawCull-test `Tests/RawCullTests` |
| `Local Qwen model answers a general vision request` in `RawCullTests/QwenFeatureTests.swift` | Opt-in, installed Qwen; in RawCull-test `Tests/RawCullTests/QwenRealModelTests.swift` (`make qwentest`). Remove only this test: the other 8 Qwen tests are fast Smoke tests and stay |
| `RawCullPerformanceTests/` (whole folder, 4 files) | Catalog benchmark; in RawCull-test `Tests/RawCullPerformanceTests` |
| Xcode target `RawCullPerformanceTests` | Delete the target in Xcode (removes its `project.pbxproj` entries) |
| Scheme `RawCullPerformance.xcscheme` | Only runs `RawCullPerformanceTests` |
| `CatalogPerformance.xctestplan` | Only runs `RawCullPerformanceTests` |
| `RawCullReleaseTests/` (whole folder: 6 Swift files, `README.md`, `.swiftlint.yml`) | Sharpness, AF comparison and Combined Review input probes; in RawCull-test `Tests/RawCullReleaseTests` |
| Xcode target `RawCullReleaseTests` | Delete the target in Xcode. It compiles about 20 production files directly; deleting it removes only that membership, not the files. |
| Scheme `RawCullReleaseTests.xcscheme` | Only runs `RawCullReleaseTests` |
| `ReleaseSharpness.xctestplan`, `ReleaseObjects.xctestplan` | Only run `RawCullReleaseTests` |

### Makefile targets

| Target | Action |
|---|---|
| `catalog-performance` (+ `CATALOG`, `PERF_ARGS`) | Remove |
| `combinedreviewtest` | Remove (it runs `CombinedReviewRealModelTests`) |
| `combinedselectiontest` | Remove (same) |
| `combinedinputstest`, `releasesharpnesstest`, `releaseafcomparison` | Remove (they run `RawCullReleaseTests`) |
| Variables `RELEASE_CATALOG`, `RELEASE_MODELS`, `RELEASE_QWEN`, `RELEASE_SAM3`, `RELEASE_TEST_DERIVED_DATA`, `INPUT_PROBE_MODELS`, `INPUT_PROBE_OUTPUT` | Remove. Only the targets above use them. Keep `XCODE_RELEASE_FLAGS`, which `archive` uses. |
| `.PHONY` entries | Remove the deleted targets, and the stale `releastest` entry (that target no longer exists) |

## Before deleting anything: move the script tests

RawCull's `make test-scripts` covers several of the scripts that are leaving. **Steps 1–3
are done:** these tests were copied from RawCull `version-3.5.4`, and RawCull-test's
`make test-scripts` passes all 40 (1 skipped: the OpenCV crop test).

| Test | Tests |
|---|---|
| `TestRunCatalogPerformance.py` | `RunCatalogPerformance.py` |
| `TestExportCatalogTrace.py` | `ExportCatalogTrace.py` |
| `TestValidateCatalogSignposts.py` | `ValidateCatalogSignposts.py` |
| `TestAnalyzeGridPreparation.py` | `AnalyzeGridPreparation.py` |
| `TestAnalyzeSourceLoadDiagnostics.py` | `AnalyzeSourceLoadDiagnostics.py` |
| `TestRunCombinedReviewSix.py` | `RunCombinedReviewSix.py` |
| `TestFreezeCombinedReviewBaseline.py` | `FreezeCombinedReviewBaseline.py` |
| `TestCompareAFSharpness.py` | `CompareAFSharpness.py` |
| `TestRunnerPrivacy.py` | `RunCombinedReviewSix.py` (output permissions) |

1. ✅ Copied into RawCull-test `Scripts/`, with a `test-scripts` Makefile target.
2. ✅ Only `TestRunCatalogPerformance.py` needed a change: it now expects the package scheme.
   The other 8 pass unchanged; none of them depended on the removed `navigation.*` phases.
3. ✅ `make test-scripts` passes in RawCull-test.
4. ✅ Copied `RawCullReleaseTests/README.md` (`version-3.5.4`) to RawCull-test as
   `Docs/ReleaseTests.md`, with its commands changed to RawCull-test's Makefile targets.
5. Push RawCull-test.

If you delete the scripts in RawCull first, these tests fail on import there and the
coverage is lost.

## Cleanup steps in RawCull

On a new branch:

1. Run `make check-drift` in RawCull-test. Everything should show `same`, apart from
   the documented adaptations. If RawCull changed a moved file since the copy, copy that
   change into RawCull-test first.
2. Move the script tests (previous section).
3. In Xcode, delete the `RawCullPerformanceTests` and `RawCullReleaseTests` targets and
   the `RawCullPerformance` and `RawCullReleaseTests` schemes. Remove `RawCullTests/CombinedReviewRealModelTests.swift` from the
   `RawCullTests` target, using "Move to Trash".
4. Delete these files:
   ```bash
   git rm -r RawCullPerformanceTests CatalogPerformance.xctestplan \
     RawCullReleaseTests ReleaseSharpness.xctestplan ReleaseObjects.xctestplan \
     RawCullTests/CombinedReviewRealModelTests.swift \
     Scripts/RunCatalogPerformance.py Scripts/ExportCatalogTrace.py Scripts/ValidateCatalogSignposts.py \
     Scripts/AnalyzeGridPreparation.py Scripts/AnalyzeSourceLoadDiagnostics.py \
     Scripts/RunRAW9PreviewBenchmark.py Scripts/RAW9PreviewBenchmark.swift \
     Scripts/BenchmarkGridPreparation.swift Scripts/BenchmarkJPEGEncoding.swift \
     Scripts/RunCombinedReviewSix.py Scripts/FreezeCombinedReviewBaseline.py Scripts/CompareAFSharpness.py \
     Scripts/PeopleAssessmentPilot.swift Scripts/EvaluatePeopleRanking.py \
     Scripts/TestRunCatalogPerformance.py Scripts/TestExportCatalogTrace.py \
     Scripts/TestValidateCatalogSignposts.py Scripts/TestAnalyzeGridPreparation.py \
     Scripts/TestAnalyzeSourceLoadDiagnostics.py Scripts/TestRunCombinedReviewSix.py \
     Scripts/TestFreezeCombinedReviewBaseline.py Scripts/TestCompareAFSharpness.py \
     Scripts/TestRunnerPrivacy.py
   ```
   Skip any `git rm` path that Xcode already removed in step 3.
   ✅ Done on RawCull branch `move-qwen-model-test`: in `RawCullTests/QwenFeatureTests.swift`,
   the opt-in test `Local Qwen model answers a general vision request` (it read
   `QWEN_PHASE3_BUNDLE` and `QWEN_PHASE3_IMAGE`) is deleted, with the unused `makeFile(name:)`,
   `QwenDrainProbe` and imports. The file's other 8 tests stay in `TestManifests/SmokeTests.txt`,
   and `SMOKE_EXPECTED_TESTS` in the Makefile went from 386 to 385.
5. In the Makefile, remove the six targets and the variables listed under "Makefile targets",
   along with their `.PHONY` entries. Everything from the comment
   "Opt-in, hostless Release integration" through `releaseafcomparison` goes.
6. Update the docs:
   - `README.md`
     - Replace "Performance tools and scripts" (around line 246) with a pointer to RawCull-test.
     - Replace the whole "Local release integration tests" section (around lines 413–433)
       with a pointer to RawCull-test. That also removes the stale
       `make releaseaiobjectstest` reference, which was removed in 3.4.9.
   - `Scripts/README.md`: remove the moved "Catalog and preview performance" tools,
     `RunCombinedReviewSix.py`, `FreezeCombinedReviewBaseline.py`, `CompareAFSharpness.py`
     and the moved test files. Point to RawCull-test instead.
   - `RawCull/Intelligence/BurstAnalysis/PeopleRankingPreview.swift:4`: the comment refers to
     `Scripts/EvaluatePeopleRanking.py`. Change it to `RawCull-test/Scripts/EvaluatePeopleRanking.py`.
     This is a comment, so RawCull-test's copy becomes `changed` in `check-drift`; copy it again.
   - ✅ `README.md`: the paragraph that called `QwenFeatureTests` opt-in is gone, and the
     RawCull-test table lists `make qwentest` (branch `move-qwen-model-test`).
   - `RawCullTests/TEST_ARCHITECTURE.md`: replace "Opt-in local Release integration"
     (around line 158) with a pointer to RawCull-test. It describes `make releastest`,
     which no longer exists.
7. Verify RawCull:
   ```bash
   make test-scripts
   ```
   ```bash
   make test-smoke
   ```
   ```bash
   make test-performance
   ```
   ```bash
   make release-check
   ```
   Also build in Xcode and confirm the `RawCull` scheme still builds and tests, and that
   `make archive` (Release configuration) still builds.
8. Run `make check-drift` in RawCull-test again. Scripts and tests that are gone from RawCull
   now show as `only here`, which is expected: RawCull-test is their home. Production Swift
   files must still be `same`.

## What remains duplicated

Only the production code in RawCull-test `Sources/RawCull` is duplicated, and it's a copy,
not a move. RawCull stays the source of truth, and `make check-drift` shows when
RawCull-test needs to copy changed files again. After the cleanup, RawCull-test is
the only home for the performance, installed-model and real-photo tests.

## After cleanup: the working loop

1. Build a feature in RawCull. Copy its code here under the same relative path (`RawCull/X.swift` →
   `Sources/RawCull/X.swift`) and test it on real photos and installed models, as eye state does
   (see `Docs/Features/EyeState.md`).
2. When it's complete, run RawCull's release tests there.
3. After RawCull changes, run `make check-drift` in RawCull-test and copy the changed files again.
