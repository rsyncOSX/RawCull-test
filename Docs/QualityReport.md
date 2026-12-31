# RawCull quality report

RawCull's core functions, tested on real raw photos with the AI models the app uses. This file is written by `make quality-report` from a test run; don't edit it by hand.

- **RawCull:** 3.5.6 build 500 (`b1805cad`)
- **Tests:** RawCull-test `3b9f62b with uncommitted changes`
- **Mac:** Apple M4, 16 GB memory, macOS 27.3.1, Xcode 27.3, Build version 27C47
- **Run:** 2026-12-31 11:21, full set, 39 min 49 s
- **Photo catalog:** 541 raw photos of wildlife, people and scenery

> **1 of 16 tests failed or did not run.** See the details below.

## Overview

| Function | Result | Key numbers |
|---|---|---|
| Sharpness scoring | Passed | 264 of 264 valid scores: 24 photos, 11 settings each<br>usable focus-point crops: 24 of 24 (100%) |
| Soft-frame check | Passed | soft frames found: 25 of 25 (100%), 7 of them because no animal is in the photo; in-focus frames marked soft: 0 of 6 (0%); tagged photos used: 10 of 112 |
| Burst grouping and ranking | Measured | 3 bursts ranked in 31 photos |
| Eye state | Passed | 371 faces in 135 of 136 photos: 273 open, 98 closed, 0 unknown; Qwen answered for 371<br>closed faces caught: 3 of 6 (50%); open faces called closed: 0 of 8 (0%); labeled photos used: 6 of 41 |
| Combined Review | **Failed** | 3 statements in the report, 7 observations<br>6 reports for 6 photos; 1 read from raw data, the others from the camera's embedded preview<br>6 reports for 6 photos; 125 of 126 analysis steps completed |
| AI models | Passed | 4 of 4 models installed<br>Qwen and both CLIP models got correct images<br>Qwen's answer: "A large, shaggy brown and white musk ox stands in a sunlit, rocky, and grassy alpine landscape." |
| Speed and memory | Passed | 375 photos (25.2 GB), 3 repetitions. Median times: first load of the folder 4.8 s, load with saved thumbnails 1.2 s, next photo 0.321 ms, full-size preview 3.1 ms; at most 168 MB memory |
| Code | Passed | 64 tests run; 10 that need photos or models run below instead<br>120 tests, 1 skipped<br>99 files and package pins identical, 0 changed |

*Passed* means the checks described below held. *Measured* means it ran without errors, but there is no right answer to compare with.

## Details

### Sharpness scoring

Scores how sharp each photo is, around the focus point and the subject.

- **What a pass means:** Every photo gets a valid score with each of the 11 combinations of settings, and a usable crop around the camera's focus point.
- **What this doesn't show:** Whether the order of the scores matches a photographer's judgement.

| Test | Result | Time |
|---|---|---|
| `make releasesharpnesstest` | Passed | 2 min 4 s |
| `make releaseafcomparison` | Passed | 10 s |

### Soft-frame check

Finds photos where the animal is out of focus, using its outline and head.

- **What a pass means:** On photos tagged by hand, it finds at least as many soft frames as the saved run, marks no more in-focus frames, and gives the same head scores within 2 %. It also marks every frame of a burst of 21 where the bird is plainly blurred or missing.
- **What this doesn't show:** How it does on slightly soft frames, other species and other shoots. The soft frames here are easy ones, and the limit was chosen on photos from the same set. In December it found 31 of 35 soft frames and marked none of 77 in focus, on 112 tagged photos.

| Test | Result | Time |
|---|---|---|
| `make soft-frames` | Passed | 2 min 59 s |

### Burst grouping and ranking

Groups similar frames and ranks them.

- **What a pass means:** Nothing is judged: grouping and ranking run on real photos without errors.
- **What this doesn't show:** How often the top-ranked frame is the one a photographer would choose. That needs an archive with choices already made.

| Test | Result | Time |
|---|---|---|
| `make burst-agreement` | Measured | 11 s |

### Eye state

Tells open eyes from closed ones, with Apple Vision and Qwen.

- **What a pass means:** Faces are found, every photo is read and Qwen answers without errors. On hand-labeled photos, it catches the expected closed faces and calls no open face closed.
- **What this doesn't show:** General accuracy: the labeled photos are few. In December Qwen caught 10 of 19 closed faces and called none of 56 open faces closed. It mostly misses small or blurry faces.

| Test | Result | Time |
|---|---|---|
| `make eyestatetest` | Passed | 5 min 5 s |
| `make eyestatecheck` | Passed | 0 s |

### Combined Review

Reviews photos with Qwen, SAM 3 and CLIP, and compares them.

- **What a pass means:** Every analysis step completes, each photo gets a report that covers composition, exposure, visibility and detail or says what is missing, and the comparison abstains without enough evidence.
- **What this doesn't show:** Whether the written reviews are right. They have to be read next to the photos. Raw files above the memory limit, such as 50 and 66 megapixels, are reviewed from the camera's embedded preview.

| Test | Result | Time |
|---|---|---|
| `make combinedreviewtest` | Passed | 3 min 55 s |
| `make combinedselectiontest` | Passed | 2 min 58 s |
| `make combined-review` | **Failed** | 18 min 51 s |

`combined-review`: Expectation failed: run.work.allSatisfy { $0.state == .completed }

`combined-review`: "selected ARWs complete full model review with criterion coverage" was recorded as failed

`combined-review`: the command ended with exit code 65; see output.log

### AI models

The installed Qwen, SAM 3 and CLIP models.

- **What a pass means:** The models are installed, receive images in the size and orientation they expect, give repeatable results, and Qwen describes a real photo.
- **What this doesn't show:** How good the models themselves are.

| Test | Result | Time |
|---|---|---|
| `make models` | Passed | 0 s |
| `make combinedinputstest` | Passed | 2 min 15 s |
| `make qwentest` | Passed | 33 s |

### Speed and memory

Opens a folder, browses, zooms and cancels, with real raw files.

- **What a pass means:** All steps finish with correct results, within the limits for simultaneous work, and the photos are unchanged.
- **What this doesn't show:** Whether the times are fast enough: no limit is set. They are for this Mac and don't include drawing on screen.

| Test | Result | Time |
|---|---|---|
| `make catalog-performance` | Passed | 42 s |

### Code

The parts that need no photos or models.

- **What a pass means:** All tests pass, and the tested code is identical to RawCull's.
- **What this doesn't show:** The app's windows and buttons. RawCull's own tests cover the rest of the app.

| Test | Result | Time |
|---|---|---|
| `make test` | Passed | 4 s |
| `make test-scripts` | Passed | 0 s |
| `make check-drift` | Passed | 0 s |

## Repeat it

```bash
make test-full
```

```bash
make quality-report
```
