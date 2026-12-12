# Fix: Combined Review report selection (prototype)

Branch `fix/combined-review-selection` in RawCull-test. Found by the 6-ARW
`make combined-review` run on RawCull 3.5.3 (build 480) code.

## The failure

`_DSC7903.ARW` ended with a failed `report` stage. As a result, the acceptance test reported
5 issues: one unfinished work item, and 4 missing `:coverage:` limitations.

1. **Qwen copied the allowed list.** The report prompt ends with:
   ```
   Allowed row IDs by category:
   composition: o2,o3
   exposure: o2,o3,o4
   ```
   Qwen answered `{"composition":"o2,o3","exposure":"o2,o3,o4",...}`. That happened in 4 of
   the 8 report and reconciliation answers in that run. When a category has only one allowed ID,
   the copy happens to be valid.
2. **The retry didn't name the mistake.** The selection repair asked for "an eligible
   row ID STRING". Qwen returned the identical answer, which suggests deterministic decoding.
3. **The parser threw.** No category was valid, so `selectedReport` threw. The per-category
   fallbacks it had built weren't used; that is the existing, tested contract.
4. **The fallback report had no coverage notes.** After synthesis failed, the fallback report
   (`CombinedReviewExecution.swift`, "Report synthesis failed validation") had no claims and no
   `:coverage:` limitations. A synthesized report always carries those limitations, and
   `CombinedReviewRealModelTests` requires them.

## The change

Two files, both in `RawCull/Intelligence/CombinedReview/`:

| File | Change |
|---|---|
| `Execution/CombinedReviewExecution.swift` | The report and reconciliation rules move into `CombinedReviewFeature.reportSelectionRules`, with one added line: `Never copy a whole list such as "o2,o3": pick exactly one ID, for example "o2".` The rest of the prompt text is unchanged. |
| `Execution/CombinedReviewExecution.swift` | A new `CombinedReviewFeature.coverageLimitations(imageID:claims:)` helper builds the `:coverage:` limitations. The synthesized report and the failed-synthesis fallback report both use it, so they can't drift apart. |
| `CombinedReviewResponse.swift` | The selection repair now says: `each exactly ONE eligible row ID STRING or null, never a list such as "o2,o3"`. It still fits the 480-byte feedback reserve, and a test checks that. |

**Unchanged on purpose:**
- **The selection contract.** A comma list is still not an eligible ID. When no category is valid, the parser still throws (`ReviewDiagnosticsTests`, line 406 onwards).
- **The "Allowed row IDs by category" block.** `CombinedReviewFeatureTests` parses it (lines 67, 112 and 1001).

## Tests

`Tests/RawCullTests/CombinedReviewSelectionRepairTests.swift`:

- Replays Qwen's recorded answer and confirms it is still rejected as a whole.
- Checks that the repair text names the single-ID rule and fits 480 bytes for every field.
- Checks that the report rules forbid copying the list.
- Checks the coverage helper.
- Includes RawCull's existing selection-fallback test, unchanged, as a guard.

## Results

I re-ran `make combined-review` on the same 6 ARW files with the same installed models
(Qwen `qwen3_vl_2b`, SAM3, CLIP-DataComp).

| | Before (`main`) | After (this branch) |
|---|---|---|
| Acceptance test | ❌ failed, 5 issues | ✅ passed (`Engineering acceptance PASSED`) |
| Work items not completed | 1 (`_DSC7903.ARW` report) | 0 |
| `_DSC7903.ARW` report | stage failed; no claims, no coverage notes | completed on the 2nd attempt with all 4 claims |
| Answers with a copied comma list | 4 of 14 | 4 of 14 |
| Rejected answers recovered by the retry | 1 of 2 | 2 of 2 |
| Run time | 21 min | 21 min |

The added prompt line did **not** reduce how often Qwen copies the list on the first try. The
gain comes from the retry: once the repair names the mistake, Qwen returns single IDs.
The failure-path coverage notes weren't exercised in this run, because no stage failed. The
unit tests cover them.

This is one run on 6 photos, so treat it as evidence, not proof. If the copying on the first try
matters (it costs one extra Qwen call per affected photo), the next step is to change the format
of the "Allowed row IDs" block. That also means updating the `CombinedReviewFeatureTests` that
parse it.

## Moving it into RawCull

1. Apply the branch diff to the two files under `RawCull/Intelligence/CombinedReview/`:
   ```bash
   git -C ../RawCull-test diff main fix/combined-review-selection -- Sources/RawCull
   ```
   The paths map from `Sources/RawCull/...` to `RawCull/...`.
2. Copy the four new tests (everything except the copied fallback test) into
   `RawCullTests/ReviewDiagnosticsTests.swift`, or into a new file in `RawCullTests`.
3. **Decision when moving it:** should the report-stage version be bumped? The prompt text
   changed, but stored artifacts are still labelled `combined-v22`
   (`ReviewRunContract.swift`, line 146 onwards). RawCull's convention so far has been to bump a
   stage's version when its prompt changes. That makes runs made before the change incompatible,
   so they are re-run instead of reused.
4. Run RawCull's full test suite. `CombinedReviewFeatureTests` and `ReviewDiagnosticsTests`
   cover the prompt block and the selection contract.
