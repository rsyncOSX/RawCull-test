# Burst measurements

Two questions about RawCull's burst ranking, answered on your own photos:

| Question | Command | Your input |
|---|---|---|
| Can the sharpness score find soft frames? | `make soft-frames` | Soft frames rejected in RawCull and exported to XMP |
| Does RawCull's pick match the photo you chose? | `make burst-agreement` | Photos tagged or exported in DxO PhotoLab |

Both run RawCull's own scoring, grouping and ranking code with the app's default
settings. They only read photos and sidecars. Run every command from the RawCull-test
folder.

## Before you measure

Check that the copied code matches the RawCull version you want to measure:

```bash
make check-drift
```

No line may start with `changed`. If one does, copy that file from RawCull first, or you
measure the old code. `missing` and `excerpt` lines are normal.

The check can't see the scoring settings and the three small steps that
`BurstAgreementExport.swift` repeats from the app. Compare those by hand when RawCull's
scoring defaults, grouping or ranking change.

CLIP groups the bursts, as in the app. `make models` shows whether it is installed, and
SAM 3, which `--head` and `--outline` need. To
group with Vision instead, run the script directly without `--clip`.

## Find soft frames

### Prepare a card

1. Copy a whole card to a new folder. Delete nothing.
2. Open the folder in RawCull and mark the soft frames **before burst analysis**, in
   **Grid View** or **Loupe View**, not in the burst lists. After the analysis RawCull
   orders the frames and shows badges such as *Sharpest*, which can influence you.
   - Select one photo and press **Z** to see it at actual pixels with the focus point.
     Thumbnails are too small to judge sharpness.
   - Too soft to keep: press **X**. RawCull marks it and moves to the next photo, in the
     zoomed view too.
   - Sharp enough: go to the next photo without marking it. Leave frames you dislike for
     another reason, such as pose, unmarked too. Every frame without a reject counts as
     sharp enough.
   - Select one photo at a time: with several selected in the grid, **X** rejects them all.
   - Judge by the photo, not by the Sharpness value in the info panel.
3. When you have been through the whole card, choose **File → Export Ratings to XMP…**. A reject is written as `xmp:Rating` -1 in a
   sidecar beside the photo. Burst analysis in the app after this doesn't affect the
   result.
4. Run:

   ```bash
   make soft-frames CATALOG=/path/to/card ARGS=
   ```

   `ARGS=` with nothing after it selects the normal sharpness score. Without it, `make soft-frames`
   measures [inside the outline](#measure-inside-the-outline).

Aim for at least 50 soft frames, from more than one shoot if you can.

### Read the result

**A soft frame scores below a good one in the same burst.** 100 % means the score always
tells them apart, and 50 % is chance.

| Column | Meaning |
|---|---|
| `below` | The cutoff, as a share of the sharpest frame in the burst |
| `set aside` | Frames under the cutoff, soft and good together |
| `soft found` | Share of your soft frames under the cutoff |
| `95 % range` | Uncertainty of `soft found`; the real uncertainty is larger, because frames in a burst resemble each other |
| `good lost` | Share of good frames that would be set aside by mistake |

85, 65 and 35 % are where the app's *Sharp*, *Good*, *Check* and *Soft* labels change.
The script suggests the cutoff that finds the most soft frames while losing at most 2 %
of the good ones (`GOOD_LOSS` in `Scripts/RunSoftFrames.py`).

**Cannot be judged.** RawCull compares frames only within a burst, so soft frames outside
bursts and bursts where every frame is soft are counted separately.

What the result means for a guided cull:

| Result | Meaning |
|---|---|
| Most soft frames found, few good ones lost | RawCull can set soft frames aside |
| Soft frames usually score lower, but every useful cutoff loses good ones | Show likely soft frames for a quick look; don't set them aside |
| Close to 50 % | The sharpness measurement needs work first |

`frames.csv` in the result folder lists every judged frame, starting with the good frames
that would be lost first. Look at those before trusting a cutoff.

### Measure around the head

RawCull scores sharpness around the camera's focus point. When the point misses the bird,
or the camera has no focus lock and reports the middle of the frame, the score describes
the background. To see whether scoring the head works better on your photos, run the same
card again:

```bash
make soft-frames CATALOG=/path/to/card ARGS=--head
```

Each photo is scored around the first of these that is found: the head (with SAM 3), the
focus point, the subject Vision finds, or most of the frame. So a photo without a focus
point also gets a score. `Scored around` shows how many photos used each, and `frames.csv`
shows it per judged frame.

Each run gets its own folder, so you can compare it with the normal one. Expect
about two extra seconds per photo. This is an experiment: RawCull itself doesn't score heads.

### Measure inside the outline

Small birds and sharp backgrounds fool both the normal and the head measurement: the scored
area is mostly background, and slight blur disappears when the photo is shrunk to 1024 px.
This version measures only the animal itself, in the full-size embedded preview:

```bash
make soft-frames CATALOG=/path/to/card ARGS=--outline
```

SAM 3 finds the outline. Without one, the photo is scored around the focus point, or over
most of the frame if there is no usable focus point. `--pixels` has no effect.

The shares are much lower than in the normal measurement: a sharp frame can be at 60 % of the
sharpest one because of pose or distance. The app's 85, 65 and 35 % labels don't apply here.

With `--outline` a second table covers every scored photo, also those outside bursts and in bursts
where every frame is soft. It shows what happens if frames below a minimum score were marked too.
This is an experiment: RawCull has no minimum score. The scores depend on the animal's size in the
frame and on the camera, so try a minimum on several shoots before trusting it.

Last comes the head rule, which RawCull's soft-frame check uses: SAM 3 finds the animal's head, and
`SubjectHeadDetail.swift` measures its finest detail on a fixed scale, so it also works in bursts
where every frame is soft. `heads.csv` lists the head score and label of
every photo. The limit was set on 19 December 2026 with 112 tagged
photos: no head scored between 0.0367 (soft) and 0.0472 (in focus). It found 31 of 35 soft frames and
marked none of the 77 in focus. [The tags and measurements](../Tests/Fixtures/soft-frame-tags-2026-12-19.csv)
are the answer key for `make soft-frames`.

This is RawCull's own measurement: it runs the app's `SubjectOutlineDetail.swift`. In the app it
is the soft-frame check in burst review: press **C** in an open burst, or run **Soft frames** under
**Burst checks**. Frames with a soft head are labelled *Possibly soft*; without a clear head, frames
below 50 % of the burst's sharpest are.
[OutlineTestPlan.md](OutlineTestPlan.md) describes how to test it in the app.

The photos must be on a drive macOS lets the test read. If the run fails with "No bursts were
ranked" for photos on an external drive, copy them to the internal one.

## Compare picks with your choice

```bash
make burst-agreement PHOTOS=/path/to/archive
```

Your choice comes from DxO's sidecars: photos with the keyword `web`, and photos DxO has
exported. The two are reported separately. A burst counts only when you chose some of its
frames but not all.

| Column | Meaning |
|---|---|
| `agree` | How often RawCull's first pick is a photo you chose |
| `95 % range` | Uncertainty of `agree`; a wide range means too few bursts |
| `chance` | What random picking would score |
| `top two`, `chance` | The same for RawCull's first two picks |
| `sharpest` | What picking by sharpness alone would score |

If `agree` isn't clearly above `chance`, the pick doesn't predict your choice. If you have
already deleted the rejects, the result says nothing about soft frames: use the test above.

`bursts.csv` in the result folder lists every compared burst, disagreements first.

### From ratings saved in RawCull

```bash
python3 Scripts/MeasureBurstAgreement.py
```

This makes the same comparison from RawCull's saved ratings and burst analyses, without
scoring again. Rate the best frame in each burst highest, before burst analysis. Bursts
decided with **B** or **2** copy RawCull's own pick, so they are excluded or reported
separately. macOS may block access to RawCull's data; then copy `savedfiles.json` and the
`BurstAnalysis` folder to a folder of your own and pass it with `--data`.

## Options

Pass options through `ARGS`:

| Option | Works with | Use |
|---|---|---|
| `--pixels 2048` | both | Score at another preview size; the app's default is 1024 |
| `--head` | `soft-frames` | Score around the head instead of the focus point |
| `--outline` | `soft-frames` | Score inside the animal's outline at full size |
| `--keyword portfolio` | `burst-agreement` | Use another DxO keyword |
| `--limit 10` | `burst-agreement` | Only the first 10 folders, for a trial |

```bash
make soft-frames CATALOG=/path/to/card ARGS='--pixels 2048'
```

To compare an earlier run again without scoring, for example after changing marks, start the script
itself:

```bash
python3 -B Scripts/RunSoftFrames.py /path/to/card --reuse --output ~/RawCullTestResults/<run>/soft-frames
```

## Good to know

- The terminal shows totals only. The files in `~/RawCullTestResults/<run>` hold file and folder
  names; that folder is outside the repository.
- If a run fails, see `xcodebuild.log` in the output folder. The first run also builds the
  package and takes longer.
- Results can differ by a burst or so between runs.
- Measure again after every change to scoring, grouping or ranking, with the same photos.
