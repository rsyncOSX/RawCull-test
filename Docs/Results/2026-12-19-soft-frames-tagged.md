# Soft-frame check against tagged photos, 19 December 2026

The 112 photos in `~/TestImages`, tagged by hand and exported to XMP: 35 rejected as soft, 77 in
focus, four of them with 5 stars (suggested). Compared with the outline run in
[2026-12-19-sync-build-491.md](2026-12-19-sync-build-491.md). The outline measurement was run again
and gave the same scores, bursts and ranking.

[2026-12-19-soft-frames-tagged.csv](2026-12-19-soft-frames-tagged.csv) has one row per photo, with
the tag, both measurements and the result of the head rule below.

## Result of the check before the head rule

| | Rejected as soft (35) | In focus (77) |
|---|---|---|
| Marked *Possibly soft* | 18 | 1 |
| Not marked | 17 | 76 |

- **False label:** 4845. It also looks sharp in a 100 % crop.
- **Missed, every frame in the burst rejected (12):** 4848, 4856, 4858, 4859 and 7373–7380. The
  check compares frames within a burst, so it can't see that a whole burst is soft.
- **Missed in mixed bursts (5):** 4767, 4883, 4885, 4886 and 4887. In 100 % crops 4886 and 4887
  are clearly soft, 4883 and 4885 only slightly.

## Compared with the normal sharpness score

Bursts with at least one good frame: 21 soft and 76 good frames.

| | Soft-frame check | Normal score |
|---|---|---|
| Ranks a soft frame below a good one | 96 % | 85 % |
| Soft frames below the 50 % limit | 16 of 21 | 6 of 21 |
| Good frames below the 50 % limit | 1 of 76 | 4 of 76 |

The four 5-star photos (4599, 4755, 8351, 8624) are all ranked first by the soft-frame check; the
normal score ranks only 4755 first. If the stars came from RawCull's own suggestions, this says
nothing about the quality of the picks.

## Head rule

Added to RawCull's soft-frame check after this test (not released yet).

`SubjectHeadDetail.swift` measures the finest detail in the animal's head, which SAM 3 finds, on a
fixed scale. A head below 0.042 is *possibly soft*. Without a clear head, an animal is compared
with its burst as before. Without any animal, the photo gets *no subject*.

| | Before | Head rule |
|---|---|---|
| Soft frames found | 18 of 35 | 31 of 35 (26 possibly soft, 5 no subject) |
| In-focus photos wrongly marked | 1 of 77 | 0 of 77 |

- **Still missed:** 4767, 4883 and 4885, which are only slightly soft, and 4848, which shows only
  a wing tip. A limit that catches 4767 also marks in-focus 4763 and 4845.
- **No subject:** 4849 and 4856–4859 have no bird.
- **Margin:** no head scored between 0.0367 (soft) and 0.0472 (in focus), so any limit in
  between gives the same result. Setting the limit without one burst at a time gave 0.041–0.042
  and the same result for the burst left out.
- **Caution:** the measurement and the limit were chosen on these photos, from two cameras. It has
  not been tested on another shoot, on animals facing away, or on portraits of people.
- The order within a burst still uses the outline score.

## Conclusions

- **The head rule matches the tags much better than any limit on the outline score.** Test it on
  another tagged shoot before relying on the limit.

- **With the outline score alone, keep the 50 % limit.** 60 % finds one more soft frame and wrongly marks three more good ones.
- **The head rule is better than a minimum outline score for bursts that are soft throughout.** Also marking scores below 0.40
  would find 24 of 35 instead of 18, with no more false labels here. The value was picked from
  these same photos, and sharp grouse frames score as low as 0.45, so test it on another shoot.
- With 35 soft frames, mostly puffins, this is a first reading.

## Run again

```bash
make soft-frames CATALOG=~/TestImages SOFT_ARGS=--outline
make soft-frames CATALOG=~/TestImages
```
