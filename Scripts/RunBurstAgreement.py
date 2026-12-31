#!/usr/bin/env python3
"""Compare RawCull's burst picks with the frames you chose in DxO PhotoLab.

Python 3.9+, standard library only. Photos and sidecars are only read.

Your choice comes from DxO's sidecars: a keyword (default "web"), and the frames
DxO has exported. Both are reported separately. RawCull's picks come from its own
scoring, grouping and ranking code with the app's default settings. Only bursts
where you chose some frames but not all can be compared.

The terminal shows totals only. rankings.json and bursts.csv in the output folder
hold file names; bursts.csv lists every compared burst, disagreements first.
"""

import argparse
import csv
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from xml.sax.saxutils import unescape

from MeasureBurstAgreement import by_confidence, evaluate_burst, show_table
from ResultsFolder import new_folder


ROOT = Path(__file__).resolve().parent.parent
RAW = {'.arw', '.nef', '.dng'}


def lua_block(text, start):
    """The balanced {...} that starts at `start`, ignoring braces inside strings."""
    depth, quoted, index = 0, False, start
    while index < len(text):
        char = text[index]
        if quoted:
            if char == '\\':
                index += 1
            elif char == '"':
                quoted = False
        elif char == '"':
            quoted = True
        elif char == '{':
            depth += 1
        elif char == '}':
            depth -= 1
            if not depth:
                return text[start:index + 1]
        index += 1
    return ''


def dxo_choice(dop, xmp, keyword):
    """(has the keyword, was exported) from the text of a .dop and an .xmp sidecar."""
    keywords = set()
    found = re.search(r'\bKeywords = (?=\{)', dop)
    if found:
        keywords.update(re.findall(r'"([^"\n]*)"', lua_block(dop, found.end())))
    subject = re.search(r'<dc:subject>(.*?)</dc:subject>', xmp, re.S)
    if subject:
        keywords.update(unescape(item) for item in re.findall(r'<rdf:li[^>]*>([^<]*)<', subject[1]))
    tagged = keyword.casefold() in {item.strip().casefold() for item in keywords}
    return tagged, bool(re.search(r'\bOutputItems = \{\s*\{', dop))


def read(path):
    return path.read_text(encoding='utf-8', errors='replace') if path.is_file() else ''


def find_choices(photos, keyword):
    """{folder: {file name: (tagged, exported)}} for folders with at least one choice."""
    folders = {}
    for directory, children, names in os.walk(photos):
        children[:] = sorted(name for name in children if not name.startswith('.'))
        base = Path(directory)
        choices = {}
        for name in names:
            if Path(name).suffix.lower() in RAW and not name.startswith('.'):
                xmp = read(base / Path(name).with_suffix('.xmp')) or read(base / f'{name}.xmp')
                choices[name] = dxo_choice(read(base / f'{name}.dop'), xmp, keyword)
        if len(choices) > 1 and any(any(item) for item in choices.values()):
            folders[str(base)] = choices
    return folders


def compare(report, choices, signal):
    """Rows for bursts with a preference; signal 0 is the keyword, 1 is exported."""
    rows, details = [], []
    for folder in report['folders']:
        chosen = {name for name, item in choices[folder['path']].items() if item[signal]}
        for burst in folder['bursts']:
            frames = burst['candidates']
            names = {item['name']: item['name'] for item in frames}
            result = {'confidence': burst['confidence'], 'candidates': [
                {'fileID': item['name'], 'sharpnessComponent': item['sharpness']} for item in frames]}
            # Any one positive value marks a chosen frame; there are no stars here.
            status, row = evaluate_burst(result, names, {name: 1 for name in chosen}, {})
            if status != 'manual':
                continue
            rows.append(row)
            ranked = [item['name'] for item in frames]
            details.append({
                'agree': 'yes' if row['first'] else 'no', 'confidence': burst['confidence'], 'frames': len(ranked),
                'best rank of your choice': 1 + min(ranked.index(name) for name in ranked if name in chosen),
                'RawCull pick': ranked[0], 'your choice': ' '.join(name for name in ranked if name in chosen),
                'cautions': '; '.join(burst['cautions']), 'folder': folder['path']})
    return rows, details


def run_export(request, output, clip):
    environment = dict(os.environ, TEST_RUNNER_RAWCULL_BURST_AGREEMENT_RUN='1',
                       TEST_RUNNER_RAWCULL_BURST_AGREEMENT_REQUEST=str(request),
                       TEST_RUNNER_RAWCULL_BURST_AGREEMENT_OUTPUT=str(output))
    bundle = output.with_name('tests.xcresult')
    shutil.rmtree(bundle, ignore_errors=True)
    command = ['xcodebuild', 'test', '-scheme', 'RawCull-test', '-destination', f'platform=macOS,arch={os.uname().machine}',
               '-onlyUsePackageVersionsFromResolvedFile', '-enableCodeCoverage', 'NO', '-parallel-testing-enabled', 'NO',
               '-configuration', 'Release', 'ENABLE_TESTABILITY=YES',
               '-derivedDataPath', str(ROOT / 'build/ReleaseTests'), '-resultBundlePath', str(bundle),
               '-only-testing:RawCullReleaseTests/BurstAgreementExport']
    log = output.with_name('xcodebuild.log')
    with log.open('w', encoding='utf-8') as file:
        process = subprocess.Popen(command, cwd=ROOT, env=environment, stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, text=True, errors='replace')
        for line in process.stdout:
            file.write(line)
            if line.startswith('Burst agreement:'):
                print(line.rstrip(), flush=True)
    if process.wait():
        sys.exit(f'The RawCull run failed. See {log}')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('photos', type=Path, help='folder that holds your photo folders')
    parser.add_argument('--keyword', default='web', help='DxO keyword that marks your choice (default: web)')
    parser.add_argument('--clip', type=Path, help='CLIP model folder; without it, Vision groups the bursts')
    parser.add_argument('--output', type=Path, help='default: a new folder in ~/RawCullTestResults')
    parser.add_argument('--pixels', type=int, default=1024, choices=(512, 768, 1024, 1536, 2048),
                        help="preview size for sharpness scoring (default: 1024, the app's default)")
    parser.add_argument('--limit', type=int, help='only the first N folders, for a trial run')
    parser.add_argument('--reuse', action='store_true', help='compare again with the saved rankings.json')
    options = parser.parse_args()
    photos = options.photos.expanduser().resolve()
    if not photos.is_dir():
        sys.exit(f'Not a folder: {photos}')
    if options.clip and not options.clip.is_dir():
        sys.exit(f'CLIP model not found: {options.clip}')
    choices = find_choices(photos, options.keyword)
    if options.limit:
        choices = dict(list(choices.items())[:options.limit])
    if not choices:
        sys.exit('No tagged or exported photos found.')
    if options.reuse and not options.output:
        sys.exit('--reuse needs --output with the folder of the earlier run.')
    options.output = options.output or new_folder('burst-agreement')
    options.output.mkdir(parents=True, exist_ok=True)
    output = options.output.resolve() / 'rankings.json'
    if not options.reuse:
        output.unlink(missing_ok=True)
        request = output.with_name('request.json')
        request.write_text(json.dumps({'clip': str(options.clip.resolve()) if options.clip else None,
                                       'pixels': options.pixels,
                                       'folders': list(choices)}), encoding='utf-8')
        run_export(request, output, options.clip)
    report = json.loads(output.read_text(encoding='utf-8'))
    if not report['complete']:
        sys.exit('rankings.json is incomplete. Run again without --reuse.')
    report['folders'] = [folder for folder in report['folders'] if folder['path'] in choices]
    count = lambda key: sum(folder[key] for folder in report['folders'])
    print(f'\n{len(report["folders"])} folders, {count("files")} photos, '
          f'{sum(len(folder["bursts"]) for folder in report["folders"])} bursts grouped with {report["similarity"]}. '
          f'Not scored: {count("unscored")}. No similarity data: {count("unindexed")}.')
    details = []
    for signal, title in enumerate((f'Tagged "{options.keyword}"', 'Exported from DxO')):
        rows, found = compare(report, choices, signal)
        print(f'\n{title}')
        show_table(by_confidence(rows), rejects=False)
        large = [row for row in rows if row['size'] >= 3]
        if large:
            print('Bursts of 3 or more frames')
            show_table(by_confidence(large), rejects=False)
        details += [{'choice': title, **item} for item in found]
    if details:
        details.sort(key=lambda item: (item['choice'], item['agree'], item['confidence'], item['folder']))
        with output.with_name('bursts.csv').open('w', newline='', encoding='utf-8') as file:
            writer = csv.DictWriter(file, fieldnames=list(details[0]))
            writer.writeheader()
            writer.writerows(details)
        print(f'\nEvery compared burst: {output.with_name("bursts.csv")}')


if __name__ == '__main__':
    main()
