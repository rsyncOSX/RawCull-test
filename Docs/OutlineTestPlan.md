# TestFlight plan: sharpness inside the outline

For RawCull 3.5.4, build 485 or later. The option is **Scoring Parameters → Measure only
inside the bird or animal**. It is off by default and needs the SAM 3 model.

| Part | What it answers | Your time | Waiting |
|---|---|---|---|
| [1. Set-up](#1-set-up) | Is the right build installed? | 10 min | model download |
| [2. Known photos](#2-known-photos) | Does the app give the results we measured? | 15 min | 10 min |
| [3. Your judgement](#3-your-judgement) | Are the labels useful? **The most important part** | 30–45 min | 2–3 s per photo |
| [4. Switching and cancelling](#4-switching-and-cancelling) | Does it stay consistent? | 15 min | 10 min |
| [5. Without SAM 3](#5-without-sam-3) | Does the fallback work? | 10 min | model download |
| [6. Large catalog](#6-large-catalog) | Is the speed acceptable? | 5 min | 45 min per 1,000 photos |
| [7. The rest of the app](#7-the-rest-of-the-app) | Did anything else break? | 10 min | – |

Short on time? Do parts 1, 2 and 3.

## Before you start

**Use copies of photos** for parts 2 to 5. RawCull doesn't change RAW files, but you will rate
and re-index a lot.

**After you change the option, score the photos again.** Do one of these:

- In **Grid** view, with burst groups hidden and nothing selected, choose **Re-score**. This
  also updates the bursts you have already analysed. (Build 484 didn't do that.)
- In **Burst Groups**, choose **Re-index Catalog**, then **Full Re-index**. This takes longer,
  because it also groups the photos again.

If you select some photos first, only those are scored, and only bursts where every photo was
selected are ranked again.

## 1. Set-up

- [ ] Install the build from TestFlight, not from Xcode.
- [ ] **About RawCull** shows 3.5.4 and the expected build number.
- [ ] If SAM 3 is **not** installed, do [part 5](#5-without-sam-3) first. It saves a download.
- [ ] In **Settings → AI**, SAM 3 is installed and shown as available.
- [ ] Open **Scoring Parameters** (the slider button in the toolbar). *Subject Outline
      (Experimental)* is **off**, and there is no orange warning about SAM 3.
- [ ] The test photos are connected: `Downloads/RawCullTestCards` and
      `Downloads/RawCullTestCards2` on the MacMini4 drive.

## 2. Known photos

Turn the option **on**, choose **Done**, and open each folder as a catalog. Find the burst
groups, or use **Re-index Catalog** if the folder was analysed before. The table shows what we
measured. A frame close to 50 % can fall on either side, so only the frames in bold must match.

| Folder | Should be *Possibly soft* | Should **not** be labelled |
|---|---|---|
| `RawCullTestCards/Puffin_A7RVI_Jul2026` | **4986–4992**; also 4974 and 4975, near 50 % | **4976–4984**; the squirrel, 4595–4613 |
| `RawCullTestCards/Grouse_LomOsv_May2026` | **0916, 0917, 1566, 1567, 1569**; also 0915 and 0923, near 50 % | 0908–0913, 1561–1564 |
| `RawCullTestCards2/Owl_Jun2025` | **5228**; also 5227, near 50 % | 5218–5226, 5229 |
| `RawCullTestCards2/Grouse_LomOsv_May2026` | **1516, 1517** | 1512–1515 |

- [ ] The bold frames have the gray *Possibly soft* label.
- [ ] The frames in the last column don't.
- [ ] Nothing was rejected or rated by RawCull.
- [ ] Every photo has a sharpness value in the info panel.

Some folders also have frames without a bird, such as 4999–5009. Ignore their labels.

**Known weakness, not a bug:** in `RawCullTestCards2`, the soft owls 5060–5066 and the soft
plovers 0420–0422 get **no** label. Nearly the whole burst is soft, or the difference is small.

**The cards tell the truth.** Open the burst 4986–4992 and look at a **Close-ups** card:

- [ ] The sharpness row says *outline*, not *AF area*.
- [ ] The AF point row says *Recorded · not used*.
- [ ] The line below says *Full-size embedded preview · subject outline v1*.

## 3. Your judgement

Use a real shoot you know, preferably with birds in flight. About 200–300 photos is enough,
and takes roughly 10 minutes to score.

**Judge before you look at the labels**, or they will influence you:

1. With the option **off**, go through the photos in **Grid** or **Loupe** view. Press **Z** for
   actual pixels, and **X** if the bird is too soft to keep. Leave sharp birds unmarked, also
   when you dislike the pose.
2. Choose **File → Export Ratings to XMP…**. This keeps your marks for a later measurement.
   The RAW files are not changed.
3. Turn the option **on** and run **Re-index Catalog**.
4. Go through the bursts and fill in the table. A rejected frame doesn't show *Possibly soft*,
   so check those in the loupe: the info panel shows *Possibly soft* there too.

| | Count | File names (a few are enough) |
|---|---|---|
| Labelled, and you agree it is soft | | |
| Labelled, but you would keep it | | |
| Soft to you, but not labelled | | |
| Bursts where the suggested frame is good | | |
| Bursts where the suggested frame is clearly wrong | | |

How to read it:

| Result | Meaning |
|---|---|
| Almost every labelled frame really is soft | The 50 % limit works. It could even be raised |
| More than about 1 in 10 labelled frames is one you would keep | The limit is too strict |
| Most soft frames have no label | It helps with the order, but isn't a soft-frame finder |

Note the kind of photo behind each mistake: wing in front of the head, backlight, high ISO,
several birds, or the bird partly outside the frame.

**Portrait photos.** They have not been tested at all. Copy this burst to its own folder:

```bash
mkdir -p /Volumes/MacMini4/Downloads/RawCullPortrait && cp -c /Volumes/MacMini4/Orrfugl_mai_2026/DCIM/_DSC71{06,07,08,09,10,11,12}.ARW /Volumes/MacMini4/Downloads/RawCullPortrait/
```

- [ ] All seven photos get a score.
- [ ] The order in the burst looks reasonable.
- [ ] No sharp photo is *Possibly soft*.

## 4. Switching and cancelling

Use `RawCullTestCards/Puffin_A7RVI_Jul2026` (74 photos, about 3 minutes).

**Off and on again**

- [ ] Turn the option **off**. Before scoring again, a Close-ups card says *Out of date*.
- [ ] Run **Re-index Catalog**. All *Possibly soft* labels are gone, and the cards say *AF area*.
- [ ] Turn it **on**, but this time use **Re-score** in **Grid** view instead. Go back to
      **Burst Groups** without re-indexing: 4986–4992 are labelled again, and the suggested
      frame is a sharp one. **This is the problem that was fixed in build 485.**
- [ ] Select only 4973–4992 in the grid and choose **Re-score**. That burst is still labelled
      correctly. The other bursts keep their order and have no labels.
- [ ] Select nothing and **Re-score** once more, so every photo has a score again.

**Restart**

- [ ] Quit RawCull, open it, and open the same folder. The labels are back without new scoring.
- [ ] The option is still on.

**Cancel**

- [ ] In **Grid** view with burst groups hidden, choose **Re-score**. The progress text mentions
      the outline, the count rises, and the time left looks reasonable.
- [ ] Press **Cancel** after about 10 photos. It stops within a few seconds, and the app responds.
- [ ] **Re-score** again and let it finish.
- [ ] Start a **Re-index Catalog** and open another catalog while it scores. Nothing from the
      first one shows up in the second.

**Your decisions survive**

- [ ] Rate two photos and mark a burst as reviewed. After a re-index, both are unchanged.
- [ ] In a *Clearly sharpest* burst, press **B**. Only the suggested frame gets three stars.
      Press **U** to undo.

## 5. Without SAM 3

Do this before installing SAM 3, or remove it in **Settings → AI**. You must then download it
again.

- [ ] **Scoring Parameters** shows the orange text *Needs the SAM 3 model…*
- [ ] Turn the option on and choose **Re-score** in the grid. Scoring takes seconds, as before.
- [ ] *Standard scores* appears beside the button. Hover over it: it says why.
- [ ] No photo is *Possibly soft*.
- [ ] Install SAM 3 and **Re-score**. Now the outline is used, without restarting RawCull.

## 6. Large catalog

Pick a catalog of 1,000 photos or more, start it when you don't need the Mac, and open
**Activity Monitor**.

| | Value |
|---|---|
| Mac and memory | |
| Number of photos | |
| Start and end time | |
| Highest memory use of RawCull | |
| Memory pressure: green, yellow or red | |

- [ ] It finishes without stopping or crashing.
- [ ] Expected time: about 45 minutes per 1,000 photos on an M4.
- [ ] Meanwhile you can browse and rate photos without long delays.
- [ ] Memory use levels out instead of rising all the way through.

Stop the test if memory pressure turns red, and write down how far it had come.

## 7. The rest of the app

With the option **off**:

- [ ] Score a catalog. Speed and results are as in the previous build.
- [ ] Run **Focus check** in Review on one photo, and show its outline with **S**.
- [ ] Search with words, if CLIP is installed.
- [ ] **Statistics** shows *Mean focus ratio*. With outline scores it says *Mean outline score*.

With the option **on**, start **Focus check** while a catalog is being scored:

- [ ] Both finish. It may be slow, because they share SAM 3.

## Report a problem

Write down the part and step, the file name, what you expected and what you saw. A screenshot
of the Close-ups card helps, because it shows how the photo was scored.

| Part and step | File | Expected | Saw |
|---|---|---|---|
| | | | |

## Afterwards

| Question | Answer |
|---|---|
| Do the labels match your judgement? | |
| Is the time acceptable? | |
| Would you leave the option on? | |

Your answers decide whether the 50 % limit stays and whether the option is ready for other
users. Send the folder from part 3 with its XMP files along: `make soft-frames` can then measure
your own marks (see [BurstMeasurements.md](BurstMeasurements.md)).
