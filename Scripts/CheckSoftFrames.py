#!/usr/bin/env python3
"""Check RawCull's soft-frame rule against photos you tagged by hand.

Example:
  python3 -B Scripts/CheckSoftFrames.py ~/RawCullTestResults/<run>/soft-frames/rankings.json

Compares an outline run (RunSoftFrames.py --outline) with the saved tags and measurements in
Docs/Results/2026-12-19-soft-frames-tagged.csv, for the tagged photos that are in the run. It fails when:

  - a photo's head score moved more than --tolerance from the saved one: another photo with the
    same name, or a change in RawCull, the packages, the models or macOS;
  - fewer soft frames are found than in the saved run of the same photos;
  - more in-focus frames are marked as soft than in that run;
  - a photo given with --known-soft, which has no saved score, gets no label.

"No subject" counts as finding a soft frame, as in the saved run, and is also counted by itself:
those frames have no animal, so they say nothing about blur.

Exit codes: 0 pass, 1 worse than the saved run, 2 the run can't be checked.
"""

import argparse
import csv
import json
from pathlib import Path
import sys

from RunSoftFrames import head_rule

DEFAULT_TAGS = Path(__file__).resolve().parent.parent / 'Docs/Results/2026-12-19-soft-frames-tagged.csv'


def check(report, saved, tolerance, known_soft=()):
    """Returns (exit code, report lines, facts)."""
    scored = {name for folder in report['folders'] for name in folder['scores']}
    saved = {row['file']: row for row in saved}
    names = sorted(scored & set(saved))
    if not report.get('complete') or not names:
        return 2, ['No tagged photos in a complete run.'], {}
    rows = {row['file']: row for row in head_rule(report, {folder['path']: {} for folder in report['folders']})}
    failures, moved = [], []
    for name in names:
        before, now = saved[name]['head_score'], rows[name]['head']
        if bool(before) != (now is not None):
            moved.append(f'{name} ({"a head" if now is not None else "no head"} now)')
        elif before and abs(now - float(before)) > tolerance * float(before):
            moved.append(f'{name} ({float(before):.4f} then, {now:.4f} now)')
    if moved:
        failures.append(f'{len(moved)} head scores differ from the saved run: ' + ', '.join(moved[:5]))
    soft = [name for name in names if saved[name]['tag'] == 'soft']
    good = [name for name in names if saved[name]['tag'] != 'soft']
    found, before_found = (sum(bool(row(name)) for name in soft) for row in (
        lambda name: rows[name]['label'], lambda name: saved[name]['head_rule']))
    wrong, before_wrong = (sum(bool(row(name)) for name in good) for row in (
        lambda name: rows[name]['label'], lambda name: saved[name]['head_rule']))
    if found < before_found:
        failures.append(f'soft frames found {found} < {before_found} in the saved run')
    if wrong > before_wrong:
        failures.append(f'in-focus frames marked soft {wrong} > {before_wrong} in the saved run')
    missed = [name for name in known_soft if not rows.get(name, {}).get('label')]
    if missed:
        failures.append('known soft photos without a label: ' + ', '.join(missed))
    empty = sum(rows[name]['label'] == 'no subject' for name in [*soft, *(set(known_soft) & set(rows))])
    facts = {'photos': len(names) + len(known_soft), 'tagged_photos': len(names), 'soft': len(soft) + len(known_soft),
             'soft_found': found + len(known_soft) - len(missed), 'soft_no_subject': empty, 'in_focus': len(good), 'in_focus_marked': wrong,
             'tagged_photos_saved': len(saved)}
    lines = [f'{len(names)} of the {len(saved)} tagged photos are in this run.',
             f'Soft frames found: {facts["soft_found"]} of {facts["soft"]}, {empty} of them without any animal. In-focus frames marked soft: {wrong} of {len(good)}.',
             'FAIL: ' + '; '.join(failures) + '.' if failures else 'PASS: as good as the saved run, with the same head scores.']
    return (1 if failures else 0), lines, facts


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('rankings', type=Path, help='rankings.json from RunSoftFrames.py --outline')
    parser.add_argument('--tags', type=Path, default=DEFAULT_TAGS)
    parser.add_argument('--tolerance', type=float, default=0.02, help='allowed relative change of a head score (default: 0.02)')
    parser.add_argument('--known-soft', action='append', default=[], help='a photo that must be found soft; may be repeated')
    parser.add_argument('--json', type=Path, help='also save the counts here')
    options = parser.parse_args(argv)
    try:
        report = json.loads(options.rankings.read_text(encoding='utf-8'))
        with options.tags.open(newline='', encoding='utf-8') as file:
            code, lines, facts = check(report, list(csv.DictReader(file)), options.tolerance, options.known_soft)
    except (OSError, ValueError, KeyError) as error:
        print(f'Cannot check the run: {error!r}', file=sys.stderr)
        return 2
    if options.json:
        options.json.write_text(json.dumps(facts, indent=2) + '\n', encoding='utf-8')
    print('\n'.join(lines))
    return code


if __name__ == '__main__':
    sys.exit(main())
