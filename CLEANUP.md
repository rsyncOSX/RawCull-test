# Cleaning up RawCull now that RawCull-test exists

RawCull-test now runs RawCull's performance and installed-model tests, and the
new-feature work. This guide lists what can leave RawCull, what must stay, and the
order to do it in. It changes nothing by itself. Do the cleanup on a branch in RawCull.

Inventory as of RawCull 3.5.3 (build 480) and RawCull-test `dcfe932`.

## What stays in RawCull

These are release tests, repository checks, and tests that belong to the app.

| Item | Why it stays |
|---|---|
| `RawCullTests` (except `CombinedReviewRealModelTests.swift`) | Unit and Smoke tests for the app itself, hosted in the app |
| `Smoke.xctestplan`, `RawCull.xctestplan`, `TestManifests/SmokeTests.txt` | `make test-smoke`, part of `make release-check` |
| `Performance.xctestplan`, `TestManifests/PerformanceTests.txt` | `make test-performance`: concurrency and Vision indexing stress tests inside `RawCullTests` (not the catalog benchmark) |
| `RawCullReleaseTests` target, its scheme, `ReleaseSharpness.xctestplan` and `ReleaseObjects.xctestplan`, `RawCullReleaseTests/README.md` | The release integration tests: `releasesharpnesstest`, `releaseafcomparison` and `combinedinputstest`. RawCull-test has a copy (see "Duplicates kept on purpose"). |
| `Scripts/release.sh` | Archive, sign and upload |
| `Scripts/VerifyModelProvenance.py` + `TestModelProvenance.py` | `make release-preflight` / `verify-model-provenance` |
| `Scripts/VerifyAIImportBoundary.sh` | `make verify-ai-import-boundary` (release-check) |
| `Scripts/VerifyTestEnumeration.swift` | `verify-smoke-manifest` / `verify-performance-manifest` |
| `Scripts/SyncReadmeVersion.sh` | `make sync-readme-version` |
| `Scripts/TestMCPRelease.sh`, `Tools/RawCullMCP` | `make test-mcp-release` (release-check) |
| `Scripts/AssessBursts.py`, `PrepareBursts.py` + `TestAssessBursts.py`, `TestPrepareBursts.py` | Drive the installed app through its MCP helper, so they need no RawCull source code. They weren't moved. |
| `Scripts/RunPhotoAnalysisCatalog.py`, `PhotoAnalysisCatalog.swift` | Evaluate PhotoAnalysisKit revisions; they don't use RawCull source code. They weren't moved. |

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

### Tests and Xcode configuration

| RawCull item | Notes |
|---|---|
| `RawCullTests/CombinedReviewRealModelTests.swift` | Opt-in, installed models; in RawCull-test `Tests/RawCullTests` |
| `RawCullPerformanceTests/` (whole folder, 4 files) | Catalog benchmark; in RawCull-test `Tests/RawCullPerformanceTests` |
| Xcode target `RawCullPerformanceTests` | Delete the target in Xcode (removes its `project.pbxproj` entries) |
| Scheme `RawCullPerformance.xcscheme` | Only runs `RawCullPerformanceTests` |
| `CatalogPerformance.xctestplan` | Only runs `RawCullPerformanceTests` |

### Makefile targets

| Target | Action |
|---|---|
| `catalog-performance` (+ `CATALOG`, `PERF_ARGS`) | Remove |
| `combinedreviewtest` | Remove (it runs `CombinedReviewRealModelTests`) |
| `combinedselectiontest` | Remove (same) |
| `combinedinputstest`, `releasesharpnesstest`, `releaseafcomparison` | Keep (`RawCullReleaseTests`) |

## Before deleting anything: move the script tests

RawCull's `make test-scripts` covers several of the scripts that are leaving. RawCull-test
doesn't have these tests yet:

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

1. Copy them into RawCull-test `Scripts/`. Add a `test-scripts` target there that runs
   `$(PYTHON) -B -m unittest discover -s Scripts -p 'Test*.py' -v`.
2. Fix what the adaptations changed. `TestRunCatalogPerformance.py` and
   `TestRunCombinedReviewSix.py` check the xcodebuild command; it now uses
   `-scheme RawCull-test-Package` with no `-project` or `-testPlan`. The catalog tests may also
   expect the removed `navigation.*` phases.
3. Run `make test-scripts` green in RawCull-test, then push.

If you delete the scripts in RawCull first, these tests fail on import there and the
coverage is lost.

## Cleanup steps in RawCull

On a new branch:

1. Run `make check-drift` in RawCull-test. Everything should show `same`, apart from
   the documented adaptations. If RawCull changed a moved file since the copy, copy that
   change into RawCull-test first.
2. Move the script tests (previous section).
3. In Xcode, delete the `RawCullPerformanceTests` target and the `RawCullPerformance`
   scheme. Remove `RawCullTests/CombinedReviewRealModelTests.swift` from the
   `RawCullTests` target, using "Move to Trash".
4. Delete these files:
   ```bash
   git rm -r RawCullPerformanceTests CatalogPerformance.xctestplan \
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
5. In the Makefile, remove `catalog-performance`, `combinedreviewtest`,
   `combinedselectiontest` and their variables, plus `catalog-performance` from `.PHONY`.
6. Update the docs:
   - `README.md`
     - Replace "Performance tools and scripts" (around line 246) with a pointer to RawCull-test.
     - Under "Local release integration tests" (around line 413), drop the
       `combinedselectiontest` line.
     - Fix the stale `make releaseaiobjectstest` reference, which was removed in 3.4.9.
   - `Scripts/README.md`: remove the moved "Catalog and preview performance" tools,
     `RunCombinedReviewSix.py`, `FreezeCombinedReviewBaseline.py`, `CompareAFSharpness.py`
     and the moved test files. Point to RawCull-test instead.
   - `RawCull/Intelligence/BurstAnalysis/PeopleRankingPreview.swift:4`: the comment refers to
     `Scripts/EvaluatePeopleRanking.py`. Change it to `RawCull-test/Scripts/EvaluatePeopleRanking.py`.
     This is a comment, so RawCull-test's copy becomes `changed` in `check-drift`; copy it again.
   - `RawCullTests/TEST_ARCHITECTURE.md`: no changes needed for these removals.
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
   Also build in Xcode and confirm the `RawCull` and `RawCullReleaseTests` schemes still
   build and test.
8. Run `make check-drift` in RawCull-test again. Scripts that are gone from RawCull now show
   as `missing`, which is expected: RawCull-test is their home. Production Swift files must
   still be `same`.

## Duplicates kept on purpose

- **`RawCullReleaseTests`** is in both repos. RawCull keeps it as a release test, while
  RawCull-test uses it for testing during development. Keep them identical: `make check-drift`
  reports `Tests/RawCullReleaseTests/*`, and the only expected differences are the
  documented adaptations (`@testable import RawCull`, the `RawCull.SharpnessBreakdown`
  qualification and the root `Package.resolved` paths). If you later decide these are
  development tests rather than release tests, remove the target, its scheme, both
  `Release*.xctestplan` files and the three Makefile targets from RawCull in the same way.
- **The copied production code in `Sources/RawCull`** is a copy, not a move. RawCull stays the
  source of truth; RawCull-test follows it.

## After cleanup: the working loop

1. Develop a feature in RawCull-test `Sources/NewFeatures` (see `Docs/NewFeatures.md`).
2. When it's complete, move it into RawCull, and run RawCull's release tests there.
3. After RawCull changes, run `make check-drift` in RawCull-test and copy the changed files again.
