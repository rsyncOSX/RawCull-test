# TestFlight plan: the soft-frame check

For RawCull 3.5.4, with the soft-frame check in burst review. The check measures sharpness
inside the bird or animal, marks frames as *Possibly soft*, and ranks the burst again. It needs
the SAM 3 model and runs only when you start it:

- **One burst:** open it and press **C**, or click **Check for Soft Frames**.
- **Many bursts:** in **Burst Groups**, turn on **Soft frames** under **Burst checks** and run it.

Earlier builds had this as *Subject Outline* in **Scoring Parameters**. That option is gone, and
catalog scoring always uses the quick measurement.

| Part | What it answers | Your time | Waiting |
|---|---|---|---|
| [1. Set-up](#1-set-up) | Is the right build installed? | 10 min | model download |
| [2. Known photos](#2-known-photos) | Does the app give the results we measured? | 15 min | 5 min |
| [3. Your judgement](#3-your-judgement) | Are the labels useful? **The most important part** | 30–45 min | 2–3 s per photo |
| [4. Cancelling and saved results](#4-cancelling-and-saved-results) | Does it stay consistent? | 20 min | 10 min |
| [5. Without SAM 3](#5-without-sam-3) | Does it say what is missing? | 10 min | model download |
| [6. Large catalog](#6-large-catalog) | Is the speed acceptable? | 5 min | 45 min per 1,000 photos |
| [7. The rest of the app](#7-the-rest-of-the-app) | Did anything else break? | 10 min | – |

Short on time? Do parts 1, 2 and 3.

## Before you start

**Use copies of photos** for parts 2 to 5. RawCull doesn't change RAW files, but you will rate
and re-index a lot.

**Results are saved per photo.** A photo that has been checked isn't measured again, also after
a restart or a re-index, as long as the file stays in the same place. To start over, use **Delete Cache** in **Settings**. It also deletes
thumbnails, burst groups and the AI comments of every catalog, but keeps ratings, sharpness
scores and models.

## 1. Set-up

- [ ] Install the build from TestFlight, not from Xcode.
- [ ] **About RawCull** shows 3.5.4 and the expected build number.
- [ ] **Scoring Parameters** (the slider button in the toolbar) has **no** *Subject Outline*
      option. If it has one, the build is too old for this plan.
- [ ] If SAM 3 is **not** installed, do [part 5](#5-without-sam-3) first. It saves a download.
- [ ] In **Settings → AI**, SAM 3 is installed and shown as available.

## 2. Known photos

Open a copy of `~/TestImages` (112 photos) as a catalog, choose **Find Burst Groups**, and run
**Soft frames** for **All bursts**. It takes about 5 minutes.

The table shows what we measured on 19 December 2026 with RawCull's own code (subject
outline v1, default burst grouping). A frame close to 50 % can fall on either
side, so only the frames in bold must match.

| Burst | Should be *Possibly soft* | Should **not** be labelled |
|---|---|---|
| Puffin, 4755–4768 | **4759**; also 4758, near 50 % | 4755–4757, 4761–4768 |
| Puffin, 4829–4847 | **4847**; also 4845, near 50 % | 4829–4844, 4846 |
| Puffin, 4861–4905 | **4888, 4889, 4894–4896, 4898–4905** | 4861–4886, 4890–4892; 4887, 4893 and 4897 are at 57–60 % |
| Squirrel, 4599–4604 | none | all |
| Owl, 5252–5256 | none | all |
| Black grouse, 7373–7380, 8267–8271, 8347–8351 and 8620–8624 | none | all |
| Musk ox, 7606–7608 and 7655–7656 | none | all |

This table checks that the app measures as we did, not that every label is right. In 100 % crops
4759, 4896 and 4901 are clearly soft, but 4845 looks sharp, and 4847 shows mostly the bird's body
and is hard to judge. Use [part 3](#3-your-judgement) for what you think of the labels.

4848–4849 and 4856–4859 have frames without a bird. Ignore their labels. 4856–4859 are measured
around the focus point, and the line at the image should say so.

- [ ] The bold frames are marked *Possibly soft*.
- [ ] The frames in the last column aren't.
- [ ] **Burst checks** shows *Done* for **Soft frames**, and says how many frames may be soft.

**With the MacMini4 drive connected**, these folders in `Downloads` add other birds. They were
measured with the same method:

| Folder | Should be *Possibly soft* | Should **not** be labelled |
|---|---|---|
| `RawCullTestCards/Puffin_A7RVI_Jul2026` | **4986–4992**; also 4974 and 4975, near 50 % | **4976–4984**; the squirrel, 4595–4613 |
| `RawCullTestCards/Grouse_LomOsv_May2026` | **0916, 0917, 1566, 1567, 1569**; also 0915 and 0923, near 50 % | 0908–0913, 1561–1564 |
| `RawCullTestCards2/Owl_Jun2025` | **5228**; also 5227, near 50 % | 5218–5226, 5229 |
| `RawCullTestCards2/Grouse_LomOsv_May2026` | **1516, 1517** | 1512–1515 |

**Known weakness, not a bug:** in `RawCullTestCards2`, the soft owls 5060–5066 and the soft
plovers 0420–0422 get **no** label. Nearly the whole burst is soft, or the difference is small.

**Open a burst with marked frames:**

- [ ] The button says *Checked · N possibly soft*. **V** goes to the next marked frame and starts
      over after the last one.
- [ ] The filmstrip shows *Possibly soft* on the marked frames. With AI comments it says *Soft?*.
- [ ] The line at the image shows the label and the share, for example *Possibly soft · 42% of the
      burst's sharpest · measured on the subject*.
- [ ] The frame marked *Sharpest* is never also *Possibly soft*.
- [ ] Nothing was rejected or rated by RawCull.

**Close-ups show how it was measured.** Look at a **Close-ups** card in the same burst:

- [ ] The sharpness row says *outline*, not *AF area*.
- [ ] The AF point row says *Recorded · not used*.
- [ ] The line below says *Full-size embedded preview · subject outline v1*.

## 3. Your judgement

Use a real shoot you know, preferably with birds in flight. About 200–300 photos is enough,
and takes roughly 10 minutes to check.

**Judge before you look at the labels**, or they will influence you:

1. **Before** you run the check, go through the photos in **Grid** or **Loupe** view. Press **Z**
   for actual pixels, and **X** if the bird is too soft to keep. Leave sharp birds unmarked, also
   when you dislike the pose.
2. Choose **File → Export Ratings to XMP…**. This keeps your marks for a later measurement.
   The RAW files are not changed.
3. In **Burst Groups**, find the burst groups. Write down the suggested frame of a few bursts.
4. Under **Burst checks**, turn on **Soft frames**, turn off **AI comments**, choose **All bursts**
   and run it.
5. Go through the bursts and fill in the table. The thumbnail badge in the grid is hidden on
   rejected frames, so look at the filmstrip in the open burst instead.

| | Count | File names (a few are enough) |
|---|---|---|
| Labelled, and you agree it is soft | | |
| Labelled, but you would keep it | | |
| Soft to you, but not labelled | | |
| Bursts where the suggested frame changed for the better | | |
| Bursts where the suggested frame changed for the worse | | |

How to read it:

| Result | Meaning |
|---|---|
| Almost every labelled frame really is soft | The 50 % limit works. It could even be raised |
| More than about 1 in 10 labelled frames is one you would keep | The limit is too strict |
| Most soft frames have no label | It helps with the order, but isn't a soft-frame finder |

Note the kind of photo behind each mistake: wing in front of the head, backlight, high ISO,
several birds, or the bird partly outside the frame.

**Portrait photos.** They have not been tested at all. With the MacMini4 drive connected, copy
this burst to its own folder:

```bash
mkdir -p /Volumes/MacMini4/Downloads/RawCullPortrait && cp -c /Volumes/MacMini4/Orrfugl_mai_2026/DCIM/_DSC71{06,07,08,09,10,11,12}.ARW /Volumes/MacMini4/Downloads/RawCullPortrait/
```

- [ ] All seven photos are checked.
- [ ] The order in the burst looks reasonable.
- [ ] No sharp photo is *Possibly soft*.

## 4. Cancelling and saved results

Use a copy of the folder from part 2 at a new path, so nothing is measured beforehand.

**One burst**

- [ ] Open a burst and press **C**. The button counts *Checking 3 of 20…*.
- [ ] Go to another burst while it runs. The check stops.
- [ ] Go back and press **C** again. It continues with the frames that were left.

**Many bursts**

- [ ] Run **Soft frames** from **Burst checks**. It shows *Checking burst 2 of 9*, the number of
      photos and the time left.
- [ ] Meanwhile, open a burst and leave it again. The run goes on.
- [ ] Press **Cancel**. It stops after the current photo and says how many bursts are finished.
- [ ] **Continue (N left)** finishes the rest.
- [ ] Start a run in a folder that isn't checked, and open another catalog. The run stops, and
      nothing from the first catalog shows up in the second.

**Results come back**

- [ ] Quit RawCull, open it, and open the same folder. Labels and suggested frames are back
      without new measuring.
- [ ] Run **Re-index Catalog**, then **Full Re-index**. Afterwards the labels are still there.
- [ ] In **Grid** view with nothing selected, choose **Re-score**. Checked bursts keep their
      labels and their suggested frames.

**Your decisions survive**

- [ ] In a burst that isn't checked, pick another winner yourself. After the check, your winner
      is still chosen.
- [ ] Rate two photos and mark a burst as reviewed. A check of many bursts skips the reviewed
      burst, and the ratings are unchanged.
- [ ] In a *Clearly sharpest* burst, press **B**. Only the suggested frame gets three stars.
      Press **U** to undo.

## 5. Without SAM 3

Do this before installing SAM 3, or remove it in **Settings → AI**. You must then download it
again.

- [ ] In **Burst checks**, **Soft frames** shows *Needs SAM 3* and has no checkbox.
- [ ] In an open burst that isn't checked, **C** explains that SAM 3 is needed and offers
      **Open Settings**.
- [ ] Scoring and burst groups work as before, and no unchecked burst has *Possibly soft* labels.
- [ ] Install SAM 3. The check can now be run, without restarting RawCull.

## 6. Large catalog

Pick a catalog with 1,000 photos or more in bursts, start **Soft frames** for **All bursts** when
you don't need the Mac, and open **Activity Monitor**.

| | Value |
|---|---|
| Mac and memory | |
| Number of photos | |
| Estimated time in the panel | |
| Start and end time | |
| Highest memory use of RawCull | |
| Memory pressure: green, yellow or red | |

- [ ] It finishes without stopping or crashing.
- [ ] Expected time: about 45 minutes per 1,000 photos on an M4.
- [ ] Meanwhile you can browse and rate photos without long delays.
- [ ] Memory use levels out instead of rising all the way through.

Stop the test if memory pressure turns red, and write down how far it had come.

## 7. The rest of the app

- [ ] Score a catalog without running the check. Scoring takes seconds per burst, and the
      Close-ups cards say *AF area* or *subject area*.
- [ ] Run **Focus check** in Review on one photo, and show its outline with **S**.
- [ ] While a soft-frame check runs, other AI tasks wait or say that another AI task is running.
- [ ] With Qwen installed, run **Soft frames** and **AI comments** together. Soft frames run
      first, and the comments are about the best two frames after the new ranking.
- [ ] Search with words, if CLIP is installed.

## Report a problem

Write down the part and step, the file name, what you expected and what you saw. A screenshot
of the Close-ups card helps, because it shows how the photo was measured.

| Part and step | File | Expected | Saw |
|---|---|---|---|
| | | | |

## Afterwards

| Question | Answer |
|---|---|
| Do the labels match your judgement? | |
| Are the new suggested frames better? | |
| Is the time acceptable? | |
| Would you run the check on every shoot? | |

Your answers decide whether the 50 % limit stays. Send the folder from part 3 with its XMP files
along: `make soft-frames` can then measure your own marks (see
[BurstMeasurements.md](BurstMeasurements.md)).
