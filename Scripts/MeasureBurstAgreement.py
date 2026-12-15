#!/usr/bin/env python3
"""Measure how often RawCull's burst pick matches the photographer's saved ratings.

Python 3.9+, standard library only. Read-only: it opens savedfiles.json and the
BurstAnalysis snapshots, and prints totals without file or folder names.

A burst counts when the ratings show a preference: at least one frame is kept
(0 = pick, 2-5 = stars) and not every frame shares the top rating. The choice is
the set of top-rated frames, or the manual winner when one was saved. An unrated
frame counts as not chosen.

Bursts decided with Keep Best or Keep Top Two copy RawCull's own pick, so they
are excluded. Reviewing such a burst later hides that it was automatic; bursts
whose ratings look like one of those actions are therefore reported separately.
"""

import argparse
import json
import math
from pathlib import Path
import sys
import unicodedata
from urllib.parse import unquote, urlparse


DEFAULT_DATA = Path.home() / 'Library/Containers/no.blogspot.RawCull/Data/Library/Application Support/RawCull'
LEVELS = ('high', 'medium', 'low')


def catalog_key(value):
    """One key for a saved file URL and a snapshot's plain path."""
    path = unquote(urlparse(value).path) if value.startswith('file:') else value
    return unicodedata.normalize('NFC', path).rstrip('/')


def load_ratings(saved):
    """{catalog: ({file name: rating}, {frozenset(member names): winner name})}"""
    catalogs = {}
    for entry in saved:
        if not entry.get('catalog'):
            continue
        ratings = {}
        for record in entry.get('filerecords') or []:
            # The app reads the first record for a name.
            if record.get('rating') is not None:
                ratings.setdefault(record.get('fileName'), record['rating'])
        winners = {}
        for item in entry.get('burstWinnerOverrides') or []:
            members = frozenset(item.get('memberFileNames') or [])
            if item['winnerFileName'] in members:
                winners[members] = item['winnerFileName']
        catalogs.setdefault(catalog_key(entry['catalog']), (ratings, winners))
    return catalogs


def looks_automatic(ranked, ratings):
    """True when the ratings could come from Keep Best or Keep Top Two.

    Up to build 482 they rejected the other frames; since build 483 they leave them
    alone, so those may be unrated or rejected by hand.
    """
    values = [ratings.get(name) for name in ranked]
    untouched = lambda rest: all(value in (None, -1) for value in rest)
    return (values[:1] == [3] and untouched(values[1:])) or (values[:2] == [3, 2] and untouched(values[2:]))


def evaluate_burst(result, names, ratings, winners):
    """Return (status, row). Only status 'manual' and 'lookalike' carry a row."""
    candidates = result['candidates']
    # candidates keep RawCull's own order; recommendedFileID may hold a manual winner.
    ranked = [names.get(item['fileID']) for item in candidates]
    if len(ranked) < 2:
        return 'single', None
    if None in ranked or len(set(ranked)) != len(ranked):
        return 'ambiguousNames', None

    winner = winners.get(frozenset(ranked))
    if winner:
        chosen = {winner}
    else:
        rated = {name: ratings[name] for name in ranked if name in ratings}
        if not rated:
            return 'unrated', None
        if max(rated.values()) < 0:
            return 'allRejected', None
        top = max(rated.values())
        chosen = {name for name, value in rated.items() if value == top}
        if len(chosen) == len(ranked):
            return 'noPreference', None
        if result.get('reviewState') == 'decisionApplied':
            return 'automatic', None

    sharpest = max(range(len(ranked)), key=lambda index: candidates[index]['sharpnessComponent'])
    size, hits = len(ranked), len(chosen)
    row = {
        'confidence': result['confidence'],
        'first': ranked[0] in chosen,
        'topTwo': bool(chosen.intersection(ranked[:2])),
        'sharpest': ranked[sharpest] in chosen,
        'rejected': ratings.get(ranked[0]) == -1 and ranked[0] not in chosen,
        'chance': hits / size,
        'chanceTopTwo': 1 - math.comb(size - hits, 2) / math.comb(size, 2),
        'size': size,
    }
    lookalike = not winner and looks_automatic(ranked, ratings)
    return ('lookalike' if lookalike else 'manual'), row


def interval(hits, total, z=1.96):
    """Wilson 95 % interval."""
    share, square = hits / total, z * z
    middle = (share + square / (2 * total)) / (1 + square / total)
    half = z * math.sqrt(share * (1 - share) / total + square / (4 * total * total)) / (1 + square / total)
    return max(0, middle - half), min(1, middle + half)


def summarize(rows):
    total = len(rows)
    if not total:
        return {'bursts': 0}
    hits = sum(row['first'] for row in rows)
    low, high = interval(hits, total)
    mean = lambda key: sum(row[key] for row in rows) / total
    return {'bursts': total, 'agreement': hits / total, 'low': low, 'high': high,
            'chance': mean('chance'), 'topTwo': mean('topTwo'), 'chanceTopTwo': mean('chanceTopTwo'),
            'sharpestAlone': mean('sharpest'), 'pickRejected': mean('rejected'),
            'framesPerBurst': mean('size')}


def by_confidence(rows):
    table = {level: summarize([row for row in rows if row['confidence'] == level]) for level in LEVELS}
    table['all'] = summarize(rows)
    return table


def measure(data):
    saved = json.loads((data / 'savedfiles.json').read_text(encoding='utf-8'))
    catalogs = load_ratings(saved)
    counts, shoots = {}, []
    manual, lookalike = [], []
    unreadable = unmatched = 0
    snapshots = sorted((data / 'BurstAnalysis').glob('*.json'))
    for path in snapshots:
        try:
            snapshot = json.loads(path.read_text(encoding='utf-8'))
            key = catalog_key(snapshot['catalogPath'])
            names = {item['id']: Path(item['path']).name for item in snapshot['files']}
            results = snapshot['results']
        except (ValueError, KeyError, TypeError):
            unreadable += 1
            continue
        if key not in catalogs:
            unmatched += 1
            continue
        everyone = list(names.values())
        repeated = {name for name in everyone if everyone.count(name) > 1} if len(set(everyone)) < len(everyone) else set()
        names = {key_: name for key_, name in names.items() if name not in repeated}
        mine = []
        for result in results:
            status, row = evaluate_burst(result, names, *catalogs[key])
            counts[status] = counts.get(status, 0) + 1
            if status == 'manual':
                mine.append(row)
            elif status == 'lookalike':
                lookalike.append(row)
        manual += mine
        if mine:
            shoots.append(summarize(mine))
    return {'ratedCatalogs': len(catalogs), 'snapshots': len(snapshots), 'unreadable': unreadable,
            'snapshotsWithoutRatings': unmatched, 'burstCounts': counts,
            'manual': by_confidence(manual), 'includingLookalikes': by_confidence(manual + lookalike),
            'shoots': shoots}


def show_table(table, rejects=True):
    print(f'{"confidence":<11}{"bursts":>7}{"agree":>7}{"95 % range":>12}{"chance":>8}'
          f'{"top two":>9}{"chance":>8}{"sharpest":>10}' + (f'{"pick rejected":>15}' if rejects else ''))
    for level, row in table.items():
        if not row['bursts']:
            print(f'{level:<11}{0:>7}')
            continue
        spread = f'{row["low"]:.0%}-{row["high"]:.0%}'
        print(f'{level:<11}{row["bursts"]:>7}{row["agreement"]:>7.0%}{spread:>12}{row["chance"]:>8.0%}'
              f'{row["topTwo"]:>9.0%}{row["chanceTopTwo"]:>8.0%}{row["sharpestAlone"]:>10.0%}' + (f'{row["pickRejected"]:>15.0%}' if rejects else ''))


def show(report):
    print(f'Catalogs with saved records: {report["ratedCatalogs"]}. Burst analyses: {report["snapshots"]} '
          f'({report["unreadable"]} unreadable, {report["snapshotsWithoutRatings"]} without saved records).')
    print('Bursts: ' + (', '.join(f'{name} {count}' for name, count in sorted(report['burstCounts'].items())) or 'none'))
    print('\nYour own decisions')
    show_table(report['manual'])
    print('\nIncluding bursts that look like Keep Best or Keep Top Two')
    show_table(report['includingLookalikes'])
    if report['shoots']:
        print('\nPer shoot (your own decisions)')
        for number, row in enumerate(report['shoots'], 1):
            print(f'  {number}: {row["bursts"]} bursts, {row["agreement"]:.0%} agree, {row["chance"]:.0%} by chance')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--data', type=Path, default=DEFAULT_DATA,
                        help="folder with savedfiles.json and BurstAnalysis (default: RawCull's own data)")
    parser.add_argument('--json', action='store_true', help='print the totals as JSON')
    options = parser.parse_args()
    try:
        report = measure(options.data.expanduser())
    except PermissionError:
        sys.exit("macOS did not allow reading RawCull's data. Copy savedfiles.json and the BurstAnalysis "
                 'folder to a folder of your own and pass it with --data.')
    except FileNotFoundError as error:
        sys.exit(f'Not found: {error.filename}')
    if options.json:
        print(json.dumps(report, indent=2))
    else:
        show(report)


if __name__ == '__main__':
    main()
