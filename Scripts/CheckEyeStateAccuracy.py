#!/usr/bin/env python3
"""Check a fresh eye-state run against the saved labels, per face.

Example:
  python3 -B Scripts/CheckEyeStateAccuracy.py /tmp/rawcull-eye-state/eye-state-labels.csv

`make eyestatecheck` runs `make eyestatetest` with Qwen and then this script. It copies the
labels from the saved sheet (Tests/Fixtures/EyeState) into the fresh sheet by file, face and
eye, and checks the final per-face state (face_state, Qwen when it answered):

  - closed faces caught must not fall below --min-closed-caught;
  - open faces called closed must not rise above --max-open-closed.

When only some of the labeled photos are in the run (6 of 44 are in TestImages), the check uses
those. The floor is then the closed faces that Qwen caught in them on 2026-12-31 (CAUGHT below).

The photos stay local; only the saved measurements and labels are in the repository.
Exit codes: 0 pass, 1 below the floors, 2 the run can't be checked (no labeled photos, no model
answers, or no face columns).
"""

import argparse
import csv
import json
import sys
from pathlib import Path

import EvaluateEyeState as evaluator

DEFAULT_LABELS = Path(__file__).resolve().parent.parent / "Tests/Fixtures/EyeState/eye-state-labels-2026-12-13.csv"

# (file, face) of the closed faces caught in the labeled photos of TestImages: 3 of 6.
CAUGHT = {("DSC00864.ARW", "3"), ("DSC01705.ARW", "2"), ("DSC01710.ARW", "2")}
ALL_CAUGHT = 10


def read(path):
    with Path(path).open(newline="") as handle:
        return list(csv.DictReader(handle))


def key(row):
    return (row.get("file", ""), row.get("face", ""), row.get("eye", ""))


def check(sheet_path, labels_path, min_closed_caught, max_open_closed, facts=None):
    """Returns (exit code, report lines), and fills `facts` with the counts."""
    rows = read(sheet_path)
    labels = {key(row): (row.get("label") or "").strip().lower() for row in read(labels_path)}
    labels = {k: v for k, v in labels.items() if v in evaluator.LABELS}
    lines = [f"Sheet: {sheet_path}", f"Labels: {labels_path} ({len(labels)} labeled eyes)"]
    if not rows or "face_state" not in rows[0] or "face_model" not in rows[0]:
        lines.append("The sheet has no face columns: run make eyestatetest from this version.")
        return 2, lines

    photos, labeled_photos = {row["file"] for row in rows}, {name for name, _, _ in labels}
    present = labeled_photos & photos
    if not present:
        lines.append("None of the labeled photos are in this run: run it on the catalog the labels came from.")
        return 2, lines
    labels = {k: v for k, v in labels.items() if k[0] in present}
    lines.append(f"Labeled photos in this run: {len(present)} of {len(labeled_photos)}")
    if min_closed_caught is None:
        min_closed_caught = ALL_CAUGHT if present == labeled_photos else sum(name in present for name, _ in CAUGHT)
    by_key = {key(row): row for row in rows}
    missing = sorted(k for k in labels if k not in by_key)
    if missing:
        lines.append(f"{len(missing)} labeled eyes are not in this run, for example {missing[0]}: "
                     "run it on the catalog the labels came from.")
        return 2, lines
    for row in rows:
        row["label"] = labels.get(key(row), "")
    labeled = [row for row in rows if row["label"]]
    if not any((row.get("face_model") or "").strip() for row in labeled):
        lines.append("No model answers for the labeled faces: was Qwen set (EYESTATE_QWEN)?")
        return 2, lines

    tables = evaluator.face_tables(rows)
    lines.append("")
    lines.append("Per face          closed->closed  closed->open  closed->unknown  open->closed  open->open  open->unknown")
    for name, table in tables.items():
        closed, opened = table["closed"], table["open"]
        lines.append(f"{name:<18}{closed['closed']:>14}{closed['open']:>14}{closed['unknown']:>17}"
                     f"{opened['closed']:>14}{opened['open']:>12}{opened['unknown']:>15}")
    final = tables["Final"]
    caught, wrong = final["closed"]["closed"], final["open"]["closed"]
    if facts is not None:
        facts.update(photos=len(present), photos_labeled=len(labeled_photos), closed=sum(final["closed"].values()),
                     closed_caught=caught, open=sum(final["open"].values()), open_called_closed=wrong)
    failures = []
    if caught < min_closed_caught:
        failures.append(f"closed faces caught {caught} < {min_closed_caught}")
    if wrong > max_open_closed:
        failures.append(f"open faces called closed {wrong} > {max_open_closed}")
    lines.append("")
    if failures:
        lines.append("FAIL: " + "; ".join(failures) + ".")
        return 1, lines
    lines.append(f"PASS: {caught} closed faces caught (floor {min_closed_caught}), "
                 f"{wrong} open faces called closed (ceiling {max_open_closed}).")
    return 0, lines


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("sheet", type=Path, help="eye-state-labels.csv from make eyestatetest")
    parser.add_argument("--labels", type=Path, default=DEFAULT_LABELS, help="saved labeled sheet")
    parser.add_argument("--min-closed-caught", type=int, help="default: as many as the saved run caught")
    parser.add_argument("--max-open-closed", type=int, default=0)
    parser.add_argument("--json", type=Path, help="also save the counts here")
    args = parser.parse_args(argv)
    facts = {}
    try:
        code, lines = check(args.sheet, args.labels, args.min_closed_caught, args.max_open_closed, facts)
    except (OSError, ValueError, KeyError, csv.Error) as error:
        print(f"Cannot read the label sheet: {error!r}", file=sys.stderr)
        return 2
    if args.json:
        args.json.write_text(json.dumps(facts, indent=2) + "\n")
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    sys.exit(main())
