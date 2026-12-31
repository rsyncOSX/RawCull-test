# Review of the test code, 22 December 2026

Reviewed: RawCull-test `05270fe`, with RawCull `version-3.5.4` (`6dcd4657`, build 494) and
RawBrowse `version-1.3.3` (`09d1fed`). No code was changed. Several findings are fixed since; the
results of the latest run are in [QualityReport.md](QualityReport.md).

## Summary

The test code is in good shape and the copies match RawCull. The main weaknesses are tests
that pass without testing anything, a photo folder that is used by default, and a few steps
copied by hand that no check covers. RawBrowse still has three tests that need real models.

## Findings

Most important first.

### 1. Eye state passes with no faces

`make eyestatetest` passed on six bird photos with `6 files, 0 faces`. The test only checks
that no file or model call failed
([EyeStateRealPhotoTests.swift:79](../Tests/RawCullTests/EyeStateRealPhotoTests.swift)).
The 19 December results already noted this.

Suggestion: require at least one face.

### 2. Photo tests use `~/Downloads` by default

`RELEASE_CATALOG ?= $(HOME)/Downloads` ([Makefile:12](../Makefile)). A plain
`make releasesharpnesstest` or `make releaseafcomparison` scans Downloads and writes a report
or an export folder into it.
[ReleaseRunConfiguration.swift:15](../Tests/RawCullReleaseTests/ReleaseRunConfiguration.swift)
says there is no silent fallback folder, which the Makefile defeats.

Suggestion: no default; stop when `RELEASE_CATALOG` is not set, as `combined-review` does
with `CATALOG`.

### 3. RawBrowse does not have only synthetic tests

`RawBrowseTests/CLIPFeatureTests.swift` still has tests that need installed models
(`CLIP_COREAI_BUNDLE`, line 259; `SIGLIP2_COREAI_BUNDLE` and `SIGLIP2_REFERENCE`, line 303).
Without those variables they `return` early, so they are reported as **passed**, not skipped.
`make test-smoke` in RawBrowse runs this file.

Suggestion: move them to RawCull-test, or at least use `.enabled(if:)` so they show as skipped.

RawCull has no such test: no test there is gated on a model or a photo folder.

### 4. Copied steps have no drift check

`make check-drift` reports `0 changed`, but it does not cover steps repeated by hand:

- [OutlineDetail.swift](../Tests/RawCullReleaseTests/OutlineDetail.swift) repeats
  `SubjectOutlineMeasurement`, `SubjectOutlineScoring` and `SAM3SubjectOutlineFinder`.
- `head_rule` in [RunSoftFrames.py:150](../Scripts/RunSoftFrames.py) repeats
  `OutlineSharpnessLabel`, including the limits 0.042 and 0.50.
- [BurstAgreementExport.swift](../Tests/RawCullReleaseTests/BurstAgreementExport.swift)
  repeats the default scoring settings, the file order and the grouping steps.

Today the outline steps, the label rule, both limits and the scoring settings match RawCull.
The one difference found: the export asks SAM 3 for up to 8 instances (line 55), the app for 4.
Both take the highest score, so it is unlikely to matter. The file order and the grouping
steps were not compared.

Suggestion: `SubjectOutlineMeasurement.swift` is a small, self-contained file in RawCull.
Copy it here and use it in `OutlineDetail`, so `check-drift` covers that step. Set the
instance count to 4.

A smaller point: the app labels only frames in checked bursts, while `head_rule` also counts
photos outside bursts. In TestImages that is one photo of 112.

### 5. Smaller points

- [ReleaseSharpnessReport.swift:52](../Tests/RawCullReleaseTests/ReleaseSharpnessReport.swift)
  writes a reference to `Docs/sharpness-scoring-review-2026-09-28.md` into every report. That
  file is not in this repo.
- `export AF comparison dataset` passes when a single photo of the catalog gives an AF crop
  ([ReleaseSharpnessTest.swift:282](../Tests/RawCullReleaseTests/ReleaseSharpnessTest.swift)).
- The README says `make test-scripts` has 15 script tests, and CLEANUP.md says 40. It ran 85.
- The docs give the test photos as `~/TestImages`. They are now in
  `/Volumes/MacMini4/TestImages`: 112 ARW files and no XMP sidecars, so `make soft-frames`
  and `make burst-agreement` cannot run on that folder as it is.

## RawBrowse

No test here builds RawBrowse code. What is learned here carries over where the code is the same:

| RawBrowse file | Compared with the copy here |
|---|---|
| `SubjectHeadDetail.swift`, `SubjectOutlineDetail.swift` | Same code; only comments differ |
| `EyeGeometry.swift`, `EyeStateThresholds.swift` | Identical |
| Other `EyeState` files | Differ by a few lines; not reviewed |
| `SubjectMaskForeground.swift` | Differs more (55 lines); results for masks may not carry over |

The model and analysis packages are pinned to the same revisions in both.

## Tests worth adding

In order of value.

1. **Head rule against the saved tags.** A check like `make eyestatecheck`: run the outline
   measurement on the tagged photos and fail if the head rule finds fewer soft frames or marks
   more good ones. The tags are in
   [soft-frame-tags-2026-12-19.csv](../Tests/Fixtures/soft-frame-tags-2026-12-19.csv), so no XMP sidecars are
   needed. This guards against regressions only: the limit was chosen on these photos.
2. **A second tagged shoot.** The head limit of 0.042 comes from one set of photos. Another
   shoot, with other species, animals facing away and portraits, would say how well it holds.
3. **Scores and bursts against a saved run.** Compare a new outline run with
   a saved one: same 13 bursts, same
   order, scores within a small tolerance. It would catch changes from RawCull, the packages,
   the models or macOS.
4. **Real-photo semantic search.** No test here checks that a CLIP text search finds the right
   photos. A few queries on known photos would cover it, and give RawBrowse's two model tests
   a home.
5. **Autofocus point on portrait photos.** Check on real ARW files shot vertically that the
   focus point lands where it should after rotation.
6. **Eye state on photos of people.** The labeled set is not on this Mac. A copy kept with
   TestImages would let `make eyestatecheck` run with the others.
