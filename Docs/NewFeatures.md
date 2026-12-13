# Staging new features

`Sources/NewFeatures` is where a RawCull feature is built until it's finished
and ready to move into the app. Eye state (open, closed or unknown for each detected face) was
built here and has moved into RawCull.

## Features in progress

| Feature | Status | Plan, runbook and hook-up into RawCull |
|---|---|---|
| Eye state per detected face, on the face strip and in People Ranking | Moved into RawCull (`Intelligence/EyeState`); copied back here with its photo and Qwen tests | [Docs/Features/EyeState.md](Features/EyeState.md) |

## Rules

- **One folder per feature**, e.g. `Sources/NewFeatures/<Feature>/` and
  `Tests/NewFeaturesTests/<Feature>/`.
- **Same compiler settings as RawCull.** The target uses MainActor default
  isolation and RawCull's upcoming features. That lets code move into the app unchanged.
- **Don't edit the copied files in `Sources/RawCull`.** Extend them from
  `NewFeatures`: wrap them, conform to their protocols, or add extensions. If a feature needs
  to change an existing RawCull type, put the proposed version of the file in the feature
  folder and say so in the feature's notes. `make check-drift` keeps the copied code
  identical to RawCull.
- **Two kinds of tests:**
  - Fixture tests always run (`make newfeatures-test`).
  - Tests on real photos or installed models are opt-in, using `RAWCULL_NEWFEATURE_<NAME>_RUN=1`.
    Pass any paths as `TEST_RUNNER_`-prefixed variables when running through `xcodebuild`.
    Reuse the model paths from the Makefile (`RELEASE_MODELS`, ...).
- **Scripts** for evaluating a feature on a labeled catalog go in `Scripts/`, next to
  `EvaluatePeopleRanking.py` and `PeopleAssessmentPilot.swift`.

## People and faces: what is already here

| Piece | File |
|---|---|
| Face strip, face loader and work limiter | `Sources/RawCull/Views/ComparisonGridView/BurstDetectedFacesView.swift` |
| Face evidence cache (PhotoAnalysisKit `FaceEvidenceResult`) | `Sources/RawCull/Intelligence/Persistence/FaceEvidenceCache.swift` |
| People Ranking | `Sources/RawCull/Intelligence/BurstAnalysis/PeopleRankingPreview.swift` |
| People Ranking regression tests | `Tests/RawCullTests/PeopleRankingPreviewTests.swift` |
| Vision eye-landmark geometry pilot | `Scripts/PeopleAssessmentPilot.swift` (`swiftc -O`; usage: `RAW_FOLDER MAX_PIXELS [LABELS.json]`) |
| Ranking evaluation against labeled keepers | `Scripts/EvaluatePeopleRanking.py` |

## Moving a finished feature into RawCull

A feature is ready when:

- Its fixture tests pass.
- Its opt-in tests pass on a real catalog.
- `make test` is green, so People Ranking and the other copied suites are unchanged or deliberately updated.
- `make check-drift` shows no unexpected changes.

To move it:

1. Copy the feature folder into RawCull, e.g. `RawCull/Intelligence/<Feature>/`. Copy its tests into `RawCullTests/`.
2. Make the hook-up changes to RawCull files that the notes list, such as the face strip and the ranking inputs.
3. Remove the folder here, or keep it until RawCull's release that includes it.
