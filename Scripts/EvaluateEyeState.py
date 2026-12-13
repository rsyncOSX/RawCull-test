#!/usr/bin/env python3
"""Compare eye-state predictions with your labels and suggest an aperture threshold.

Example:
  python3 -B Scripts/EvaluateEyeState.py /tmp/rawcull-eye-state/eye-state-labels.csv

The CSV comes from `make eyestatetest`. Fill its `label` column with `open` or `closed`;
rows with any other label, or none, are skipped. The suggestion uses only eyes that have
an aperture and weren't excluded for size or head turn.

When the sheet has face columns (face_aperture, face_model, face_state), it also compares
each face with its labels: a face is closed if any labeled eye is closed, otherwise open.
"""

import argparse
import csv
import statistics
import sys
from pathlib import Path

LABELS = ("open", "closed")
PREDICTIONS = ("open", "closed", "unknown")
EXCLUDED_REASONS = {"faceTurned", "eyeTooSmall"}


def read_rows(path):
    with Path(path).open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    labeled = []
    for row in rows:
        label = (row.get("label") or "").strip().lower()
        if label not in LABELS:
            continue
        aperture = (row.get("aperture") or "").strip()
        labeled.append({
            "label": label,
            "predicted": (row.get("predicted") or "unknown").strip(),
            "reason": (row.get("reason") or "").strip(),
            "aperture": float(aperture) if aperture else None,
        })
    return rows, labeled


def confusion(labeled):
    table = {label: {prediction: 0 for prediction in PREDICTIONS} for label in LABELS}
    for row in labeled:
        prediction = row["predicted"] if row["predicted"] in PREDICTIONS else "unknown"
        table[row["label"]][prediction] += 1
    return table


def best_cut(labeled):
    """The aperture cut (closed below it) with the best balanced accuracy, or None."""
    usable = [row for row in labeled if row["aperture"] is not None and row["reason"] not in EXCLUDED_REASONS]
    closed = sorted(row["aperture"] for row in usable if row["label"] == "closed")
    opened = sorted(row["aperture"] for row in usable if row["label"] == "open")
    if not closed or not opened:
        return None
    values = sorted(set(closed + opened))
    candidates = [values[0] - 1e-6] + [(a + b) / 2 for a, b in zip(values, values[1:])] + [values[-1] + 1e-6]
    best = None
    for cut in candidates:
        closed_right = sum(1 for value in closed if value < cut) / len(closed)
        open_right = sum(1 for value in opened if value >= cut) / len(opened)
        score = (closed_right + open_right) / 2
        if best is None or score > best[1] + 1e-12:
            best = (cut, score)
    return {"cut": best[0], "balanced_accuracy": best[1], "closed": closed, "open": opened}


FACE_COLUMNS = (("face_aperture", "Aperture"), ("face_model", "Model"), ("face_state", "Final"))


def face_tables(rows):
    """Per-face confusion for each face column present, or {} for sheets without them."""
    present = [(column, name) for column, name in FACE_COLUMNS if rows and column in rows[0]]
    faces = {}
    for row in rows:
        key = (row.get("file", ""), row.get("face", ""))
        face = faces.setdefault(key, {"labels": [], "row": row})
        label = (row.get("label") or "").strip().lower()
        if label in LABELS:
            face["labels"].append(label)
    tables = {}
    for column, name in present:
        values = [(face["row"].get(column) or "").strip() for face in faces.values() if face["labels"]]
        if not any(values):
            continue
        table = {label: {prediction: 0 for prediction in PREDICTIONS} for label in LABELS}
        for face in faces.values():
            if not face["labels"]:
                continue
            truth = "closed" if "closed" in face["labels"] else "open"
            prediction = (face["row"].get(column) or "").strip()
            table[truth][prediction if prediction in PREDICTIONS else "unknown"] += 1
        tables[name] = table
    return tables


def summarize(values):
    return f"n={len(values)}, min {min(values):.3f}, median {statistics.median(values):.3f}, max {max(values):.3f}"


def report(path):
    rows, labeled = read_rows(path)
    lines = [f"Rows: {len(rows)}; labeled open/closed: {len(labeled)}"]
    if not labeled:
        lines.append("No labels yet: fill the label column with open or closed.")
        return 2, lines
    table = confusion(labeled)
    lines.append("")
    lines.append("label \\ predicted   open  closed  unknown")
    for label in LABELS:
        counts = table[label]
        lines.append(f"{label:<19}{counts['open']:>5}{counts['closed']:>8}{counts['unknown']:>9}")
    decided = [row for row in labeled if row["predicted"] in LABELS]
    correct = sum(1 for row in decided if row["predicted"] == row["label"])
    lines.append("")
    lines.append(f"Decided: {len(decided)} of {len(labeled)} labeled eyes; correct: {correct} of {len(decided)}")
    tables = face_tables(rows)
    if tables:
        lines.append("")
        lines.append("Per face (closed if any labeled eye is closed):")
        lines.append("                  closed->closed  closed->open  closed->unknown  open->closed  open->open  open->unknown")
        for name, table in tables.items():
            closed, opened = table["closed"], table["open"]
            lines.append(f"{name:<18}{closed['closed']:>14}{closed['open']:>14}{closed['unknown']:>17}"
                         f"{opened['closed']:>14}{opened['open']:>12}{opened['unknown']:>15}")
    cut = best_cut(labeled)
    if cut is None:
        lines.append("Threshold suggestion needs both open and closed labels with apertures.")
        return 0, lines
    lines.append(f"Closed apertures: {summarize(cut['closed'])}")
    lines.append(f"Open apertures:   {summarize(cut['open'])}")
    lines.append(f"Best single cut: closed below {cut['cut']:.3f} "
                 f"(balanced accuracy {cut['balanced_accuracy']:.1%} on these labels).")
    lines.append("Set closedBelow and openAtOrAbove around this cut in EyeStateThresholds.initial, "
                 "keeping a gap for the unknown band, and bump its version.")
    return 0, lines


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("labels", type=Path, help="eye-state-labels.csv with the label column filled in")
    args = parser.parse_args(argv)
    try:
        code, lines = report(args.labels)
    except (OSError, ValueError, KeyError, csv.Error) as error:
        print(f"Cannot read the label sheet: {error!r}", file=sys.stderr)
        return 2
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    sys.exit(main())
