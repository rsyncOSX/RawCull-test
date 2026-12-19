#!/usr/bin/env python3
"""Measure how well RawCull's sharpness score finds frames you rejected as soft.

Python 3.9+, standard library only. Photos and sidecars are only read.

Prepare one full card, with nothing deleted:
  1. Open it in RawCull and press X on every frame that is too soft to keep,
     before running burst analysis. Leave frames you dislike for another reason
     unmarked: every frame without a reject counts as sharp enough.
  2. Choose File > Export Ratings to XMP. Rejects become xmp:Rating -1.

The score only compares frames of the same scene, so a frame is judged by its
share of the sharpest frame in its burst. Soft frames outside bursts, and bursts
where every frame is soft, cannot be found that way; they are counted separately.

With --head, sharpness is measured around the animal's head, found with SAM 3, instead
of the focus point. This is an experiment: RawCull itself doesn't do it. Without a head
it uses the focus point, then the subject Vision finds, then most of the frame.

With --outline, fine detail is measured only inside the animal's outline, in the
full-size preview. Also an experiment. Its shares are lower than the app's, so the
app's 85, 65 and 35 % labels don't apply.

The terminal shows totals only. rankings.json and frames.csv in the output folder
hold file names; frames.csv lists good frames with the lowest share first.
"""

import argparse
from collections import Counter
import csv
import json
import os
from pathlib import Path
import re
import sys

from MeasureBurstAgreement import interval
from RunBurstAgreement import RAW, ROOT, read, run_export


# 85, 65 and 35 % are where the app's Sharp, Good, Check and Soft labels change.
CUTOFFS = (0.95, 0.90, 0.85, 0.80, 0.75, 0.70, 0.65, 0.60, 0.50, 0.40, 0.35)
# RawCull labels a frame Possibly soft below this share of its burst's sharpest (possiblySoftLimit).
APP_LIMIT = 0.50
# SubjectHeadDetail.possiblySoftLimit in the app code.
HEAD_LIMIT = 0.042
# Lowest scores tried on top of APP_LIMIT with --outline, to catch bursts that are soft throughout.
MINIMUMS = (0, 0.30, 0.35, 0.40, 0.45, 0.50)
# A cutoff may set aside at most this share of the good frames to be suggested.
GOOD_LOSS = 0.02
RATING = re.compile(r'\bxmp:Rating\s*(?:=\s*["\']|>)\s*(-?\d+)')


def rejected(xmp):
    found = RATING.search(xmp)
    return bool(found) and int(found[1]) == -1


def find_soft(photos):
    """{folder: {file name: rejected}} for folders with at least one reject."""
    folders = {}
    for directory, children, names in os.walk(photos):
        children[:] = sorted(name for name in children if not name.startswith('.'))
        base = Path(directory)
        marks = {name: rejected(read(base / Path(name).with_suffix('.xmp')) or read(base / f'{name}.xmp'))
                 for name in names if Path(name).suffix.lower() in RAW and not name.startswith('.')}
        if any(marks.values()):
            folders[str(base)] = marks
    return folders


def collect(report, marks):
    """Frames in bursts that can be judged, and the soft frames that cannot."""
    frames, missed = [], {'soft frames outside bursts': 0, 'soft frames in all-soft bursts': 0}
    for folder in report['folders']:
        soft = marks[folder['path']]
        grouped = set()
        for number, burst in enumerate(folder['bursts']):
            names = [item['name'] for item in burst['candidates']]
            grouped.update(names)
            if all(soft.get(name) for name in names):
                missed['soft frames in all-soft bursts'] += len(names)
                continue
            best = max(item['sharpness'] for item in burst['candidates'])
            for item in burst['candidates']:
                frames.append({'folder': folder['path'], 'burst': number, 'file': item['name'],
                               'soft': bool(soft.get(item['name'])),
                               'area': folder.get('areas', {}).get(item['name'], ''),
                               # A burst without measurable detail says nothing about any frame.
                               'share': item['sharpness'] / best if best > 0 else 1.0})
        missed['soft frames outside bursts'] += sum(
            1 for name, value in soft.items() if value and name not in grouped)
    return frames, missed


def ordering(frames):
    """Share of soft/good pairs in the same burst where the soft frame scores lower."""
    bursts = {}
    for item in frames:
        bursts.setdefault((item['folder'], item['burst']), []).append(item)
    wins = pairs = 0
    for members in bursts.values():
        good = [item['share'] for item in members if not item['soft']]
        for item in members:
            if item['soft']:
                pairs += len(good)
                wins += sum(1.0 if item['share'] < other else 0.5 if item['share'] == other else 0 for other in good)
    return (wins / pairs if pairs else None), pairs


def at_cutoff(frames, cutoff):
    soft = [item for item in frames if item['soft']]
    good = [item for item in frames if not item['soft']]
    found = sum(item['share'] < cutoff for item in soft)
    lost = sum(item['share'] < cutoff for item in good)
    return {'cutoff': cutoff, 'setAside': found + lost, 'found': found, 'soft': len(soft), 'lost': lost, 'good': len(good)}


def with_minimum(report, marks, minimum):
    """Every scored photo, also outside bursts and in all-soft bursts: marked when it is below
    APP_LIMIT in its burst or scores below `minimum`."""
    result = {'minimum': minimum, 'found': 0, 'soft': 0, 'lost': [], 'good': 0}
    for folder in report['folders']:
        low = set()
        for burst in folder['bursts']:
            best = max(item['sharpness'] for item in burst['candidates'])
            low.update(item['name'] for item in burst['candidates'] if item['sharpness'] < APP_LIMIT * best)
        for name, score in folder['scores'].items():
            marked = name in low or score < minimum
            if marks[folder['path']].get(name):
                result['soft'] += 1
                result['found'] += marked
            else:
                result['good'] += 1
                if marked:
                    result['lost'].append(name)
    return result


def show_minimums(report, marks):
    rows = [with_minimum(report, marks, minimum) for minimum in MINIMUMS]
    print(f'\nAll scored photos, marked below {APP_LIMIT:.0%} of the burst\'s sharpest or below a minimum score:')
    print(f'\n{"minimum":<9}{"soft found":>13}{"good marked":>14}')
    for row in rows:
        name = f'{row["minimum"]:.2f}' if row['minimum'] else 'none'
        print(f'{name:<9}{f"{row["found"]} of {row["soft"]}":>13}{f"{len(row["lost"])} of {row["good"]}":>14}')
    print('Scores depend on the animal\'s size and the camera, so a minimum that fits here may not fit another shoot.')


def head_rule(report, marks, limit=HEAD_LIMIT):
    """One row per photo. A clear head is judged on its own score. Without one, an animal is
    compared with its burst (APP_LIMIT), and a photo without any animal has no subject."""
    rows = []
    for folder in report['folders']:
        low, heads = set(), folder.get('heads', {})
        for burst in folder['bursts']:
            best = max(item['sharpness'] for item in burst['candidates'])
            low.update(item['name'] for item in burst['candidates'] if item['sharpness'] < APP_LIMIT * best)
        for name in folder['scores']:
            head = heads.get(name)
            if head is not None:
                label = 'possibly soft' if head < limit else ''
            elif name in folder.get('noSubject', []):
                label = 'no subject'
            else:
                label = 'possibly soft' if name in low else ''
            rows.append({'file': name, 'soft': bool(marks[folder['path']].get(name)), 'head': head, 'label': label})
    return rows


def show_heads(rows):
    soft = [row for row in rows if row['soft']]
    good = [row for row in rows if not row['soft']]
    print(f'\nHead rule, as in RawCull: possibly soft when the head scores below {HEAD_LIMIT}.')
    for label in ('possibly soft', 'no subject'):
        print(f'{label:<14}{sum(row["label"] == label for row in soft):>4} of {len(soft)} soft,'
              f'{sum(row["label"] == label for row in good):>4} of {len(good)} good')
    print('Soft frames without a label: ' + (', '.join(sorted(row['file'] for row in soft if not row['label'])) or 'none'))
    print('Good frames with a label: ' + (', '.join(sorted(row['file'] for row in good if row['label'])) or 'none'))
    below = [row['head'] for row in soft if row['head'] is not None and row['head'] < HEAD_LIMIT]
    above = [row['head'] for row in good if row['head'] is not None]
    if below and above:
        print(f'Closest to the limit: soft {max(below):.4f}, good {min(above):.4f}.')


def suggested(rows):
    """The cutoff that finds most soft frames while losing few good ones."""
    allowed = [row for row in rows if row['found'] and row['lost'] <= GOOD_LOSS * row['good']]
    return max(allowed, key=lambda row: (row['found'], -row['lost']), default=None)


def scored_areas(report):
    """How many photos were scored around a head, the focus point and so on."""
    counts = Counter(area for folder in report['folders'] for area in folder.get('areas', {}).values())
    return ', '.join(f'{name} {counts[name]}' for name in ('outline', 'head', 'focus point', 'subject', 'frame') if counts[name])


def show(frames, missed):
    soft = sum(item['soft'] for item in frames)
    good = len(frames) - soft
    print(f'\nFrames that can be judged: {soft} soft and {good} good, in bursts with at least one good frame.')
    for name, count in missed.items():
        print(f'Cannot be judged: {count} {name}.')
    if not soft or not good:
        print('\nNothing to compare: it needs soft and good frames in the same bursts.')
        return
    share, pairs = ordering(frames)
    print(f'\nA soft frame scores below a good one in the same burst: {share:.0%} of {pairs} pairs (50% is chance).')
    print(f'\n{"below":<8}{"set aside":>10}{"soft found":>13}{"95 % range":>13}{"good lost":>12}')
    rows = [at_cutoff(frames, cutoff) for cutoff in CUTOFFS]
    for row in rows:
        low, high = interval(row['found'], row['soft'])
        print(f'{row["cutoff"]:<8.0%}{row["setAside"]:>10}{row["found"] / row["soft"]:>13.0%}'
              f'{f"{low:.0%}-{high:.0%}":>13}{row["lost"] / row["good"]:>12.1%}')
    best = suggested(rows)
    if best:
        print(f'\nBest cutoff that loses at most {GOOD_LOSS:.0%} of the good frames: {best["cutoff"]:.0%} of the '
              f'burst\'s sharpest. It finds {best["found"]} of {best["soft"]} soft frames and loses {best["lost"]} good ones.')
    else:
        print(f'\nNo cutoff finds soft frames without losing more than {GOOD_LOSS:.0%} of the good ones.')
    if soft < 50:
        print(f'Only {soft} soft frames: treat this as a first reading.')
    print('Frames in one burst resemble each other, so the true uncertainty is larger than the range shown.')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('photos', type=Path, help='folder with the rejected frames; subfolders are included')
    parser.add_argument('--clip', type=Path, help='CLIP model folder; without it, Vision groups the bursts')
    area = parser.add_mutually_exclusive_group()
    area.add_argument('--head', action='store_true', help="measure sharpness around the animal's head; needs --sam3")
    area.add_argument('--outline', action='store_true', help="measure inside the animal's outline at full size; needs --sam3")
    parser.add_argument('--sam3', type=Path, help='SAM 3 model folder, used by --head and --outline')
    parser.add_argument('--output', type=Path, help='default: build/SoftFrames, build/SoftFramesHead or build/SoftFramesOutline')
    parser.add_argument('--pixels', type=int, default=1024, choices=(512, 768, 1024, 1536, 2048),
                        help="preview size for sharpness scoring (default: 1024, the app's default)")
    parser.add_argument('--reuse', action='store_true', help='compare again with the saved rankings.json')
    options = parser.parse_args()
    photos = options.photos.expanduser().resolve()
    if not photos.is_dir():
        sys.exit(f'Not a folder: {photos}')
    if options.clip and not options.clip.is_dir():
        sys.exit(f'CLIP model not found: {options.clip}')
    if (options.head or options.outline) and not options.reuse and not (options.sam3 and options.sam3.is_dir()):
        sys.exit(f'SAM 3 model not found: {options.sam3 or "use --sam3"}')
    options.output = options.output or ROOT / ('build/SoftFramesHead' if options.head else
                                        'build/SoftFramesOutline' if options.outline else 'build/SoftFrames')
    marks = find_soft(photos)
    if not marks:
        sys.exit('No rejected frames found. Press X on the soft frames in RawCull, then use File > Export Ratings to XMP.')
    total = sum(len(folder) for folder in marks.values())
    print(f'{sum(sum(folder.values()) for folder in marks.values())} of {total} photos in {len(marks)} folders are rejected.')
    options.output.mkdir(parents=True, exist_ok=True)
    output = options.output.resolve() / 'rankings.json'
    if not options.reuse:
        output.unlink(missing_ok=True)
        request = output.with_name('request.json')
        request.write_text(json.dumps({'clip': str(options.clip.resolve()) if options.clip else None,
                                       'sam3': str(options.sam3.resolve()) if options.head or options.outline else None,
                                       'outline': options.outline,
                                       'pixels': options.pixels, 'folders': list(marks)}), encoding='utf-8')
        run_export(request, output, options.clip)
    elif not output.is_file():
        sys.exit('No saved rankings.json. Run without --reuse first.')
    report = json.loads(output.read_text(encoding='utf-8'))
    if not report['complete']:
        sys.exit('rankings.json is incomplete. Run again without --reuse.')
    if {folder['path'] for folder in report['folders']} != set(marks):
        sys.exit('rankings.json is for other folders. Run again without --reuse.')
    if scored_areas(report):
        print(f'\nScored around: {scored_areas(report)}.')
    frames, missed = collect(report, marks)
    show(frames, missed)
    if options.outline:
        show_minimums(report, marks)
        rows = head_rule(report, marks)
        show_heads(rows)
        with output.with_name('heads.csv').open('w', newline='', encoding='utf-8') as file:
            writer = csv.writer(file)
            writer.writerow(['file', 'your mark', 'head score', 'label'])
            writer.writerows([row['file'], 'soft' if row['soft'] else 'good',
                              '' if row['head'] is None else f'{row["head"]:.4f}', row['label']] for row in rows)
    if frames:
        frames.sort(key=lambda item: (item['soft'], item['share']))
        path = output.with_name('frames.csv')
        with path.open('w', newline='', encoding='utf-8') as file:
            writer = csv.writer(file)
            writer.writerow(['your mark', 'share of burst sharpest', 'file', 'burst', 'scored around', 'folder'])
            writer.writerows(['soft' if item['soft'] else 'good', f'{item["share"]:.3f}', item['file'],
                              item['burst'], item['area'], item['folder']] for item in frames)
        print(f'\nEvery judged frame: {path}')


if __name__ == '__main__':
    main()
