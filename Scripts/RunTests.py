#!/usr/bin/env python3
"""Run RawCull-test's tests, one or all, and save every result in one folder.

  python3 -B Scripts/RunTests.py all --set minimal
  python3 -B Scripts/RunTests.py eyestatetest --set full
  python3 -B Scripts/RunTests.py report            (copy the latest full run to Docs/QualityReport.md)

Use the make commands: they call this script. Each run gets a new folder in
~/RawCullTestResults with summary.md, summary.json and one folder per test. The photo
folders are only read.

A test passes only when its command succeeds AND the named test is recorded as passed in
Xcode's result bundle: xcodebuild also prints TEST SUCCEEDED when the test was skipped.

Statuses: passed; failed; measured (ran without errors, but nothing says what a good
result is); not run (photos, models or tools are missing, with the reason).
Exit codes: 0 everything ran and nothing failed, 1 otherwise, 2 wrong usage.
"""

import argparse
import csv
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shlex
import shutil
import signal
import subprocess
import sys
import threading
import time

import QualityReport
from ResultsFolder import new_folder, results_root

ROOT = Path(__file__).resolve().parent.parent
RAW = {'.arw', '.nef', '.cr2', '.cr3', '.raf', '.dng', '.orf', '.rw2'}
IMAGE_LIST = ROOT / 'Tests/Fixtures/TestImages.json'
TAGS = ROOT / 'Tests/Fixtures/soft-frame-tags-2026-12-19.csv'
PREPARED = ROOT / 'build/TestPhotos'
# One whole burst where the bird is unmistakably out of focus or missing in every frame (checked by eye,
# 2026-12-31). Not among the tagged photos. A whole burst, because RawCull compares frames within one.
KNOWN_SOFT = [f'2_Wildlife/_DSC{number}.ARW' for number in range(2729, 2750)]
# Lines worth showing while a test runs; everything goes to the log.
PROGRESS = re.compile(r'^(Eye state|Sharpness|AF comparison|Combined|COMBINED|Input probe|Burst agreement|\*\* TEST|Test run with|'
                      r'(?:✘|􀢄) )')


class NotRun(Exception):
    """The test can't start; the message says what is missing."""


class Context:
    def __init__(self, options, run_folder):
        self.set = options.set
        self.images = Path(options.images).expanduser().resolve()
        self.models = Path(options.models).expanduser().resolve()
        self.photos = Path(options.photos).expanduser().resolve() if options.photos else None
        self.extra = shlex.split(options.extra or '')
        self.run_folder = run_folder
        self.prepared = PREPARED
        self.folder = None  # the running test's result folder
        self.logs = 0

    def model(self, name):
        path = self.models / name
        if not path.is_dir():
            raise NotRun(f'model not installed: {path}')
        return path

    def listed(self, key):
        """The photos of this set, as absolute paths."""
        found = []
        for name in json.loads(IMAGE_LIST.read_text())[self.set][key]:
            path = self.images / name
            if name.endswith('/'):
                photos = raw_files(path)
                if not photos:
                    raise NotRun(f'no photos in {path}')
                found += photos
            elif path.is_file():
                found.append(path)
            else:
                raise NotRun(f'photo not found: {path}')
        return found

    def folder_with(self, key):
        """A folder with exactly this set's photos: yours, the catalog's own, or a prepared one."""
        if self.photos:
            if not self.photos.is_dir():
                raise NotRun(f'not a folder: {self.photos}')
            return self.photos
        names = json.loads(IMAGE_LIST.read_text())[self.set][key]
        photos = self.listed(key)
        if len(names) == 1 and names[0].endswith('/'):
            return self.images / names[0]
        return prepare(self.prepared / f'{self.set}-{key}', photos)

    def image(self):
        """One photo. Yours is copied first: macOS can block tests from external drives."""
        if not self.photos:
            return self.listed('single')[0]
        if not self.photos.is_file():
            raise NotRun(f'not a photo file: {self.photos}')
        return prepare(self.prepared / 'your-photo', [self.photos]) / self.photos.name


def raw_files(folder):
    return sorted(path for path in folder.iterdir()
                  if path.suffix.lower() in RAW and not path.name.startswith('.') and path.is_file()) if folder.is_dir() else []


def prepare(folder, photos, sidecars=None):
    """Make `folder` hold copies of exactly these photos, plus the given {name: text} files.
    On the same APFS disk the copies are clones that take no extra space."""
    wanted = {path.name: path for path in photos}
    if len(wanted) != len(photos):
        raise NotRun(f'two photos have the same name: {folder.name}')
    sidecars = sidecars or {}
    folder.mkdir(parents=True, exist_ok=True)
    for path in folder.iterdir():
        if path.name not in wanted and path.name not in sidecars:
            shutil.rmtree(path) if path.is_dir() else path.unlink()
    for name, source in wanted.items():
        target, stat = folder / name, source.stat()
        if target.is_file() and (target.stat().st_size, target.stat().st_mtime_ns) == (stat.st_size, stat.st_mtime_ns):
            continue
        target.unlink(missing_ok=True)
        subprocess.run(['cp', '-c', '-p', str(source), str(target)], check=True)
    for name, text in sidecars.items():
        (folder / name).write_text(text, encoding='utf-8')
    return folder


def tagged_photos(images):
    """({name: tag}, [paths]) for the photos in TestImages that Docs/Results has tags for."""
    with TAGS.open(newline='') as file:
        tags = {row['file']: row['tag'] for row in csv.DictReader(file)}
    found = {}
    for folder in sorted(path for path in images.iterdir() if path.is_dir()) if images.is_dir() else []:
        for path in raw_files(folder):
            if path.name in tags:
                found.setdefault(path.name, path)
    if not found:
        raise NotRun(f'none of the tagged photos are in {images}')
    return tags, [found[name] for name in sorted(found)]


def sidecar(tag):
    """The mark RawCull exports: a reject for soft, 5 stars and a keyword for your suggestion."""
    rating = {'soft': -1, 'suggested': 5}.get(tag, 0)
    keyword = '<dc:subject><rdf:Bag><rdf:li>web</rdf:li></rdf:Bag></dc:subject>' if tag == 'suggested' else ''
    return ('<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
            '<rdf:Description xmlns:xmp="http://ns.adobe.com/xap/1.0/" xmlns:dc="http://purl.org/dc/elements/1.1/" '
            f'xmp:Rating="{rating}">{keyword}</rdf:Description></rdf:RDF></x:xmpmeta>\n')


def prepare_tagged(context):
    tags, photos = tagged_photos(context.images)
    known = [context.images / name for name in KNOWN_SOFT]
    for path in known:
        if not path.is_file():
            raise NotRun(f'photo not found: {path}')
    tags, photos = {**tags, **{path.name: 'soft' for path in known}}, [*photos, *known]
    return prepare(context.prepared / 'tagged', photos,
                   {f'{path.stem}.xmp': sidecar(tags[path.name]) for path in photos})


# ---- Running commands -------------------------------------------------------

def clean_environment():
    """No opt-in variable from the shell may turn on another test."""
    return {key: value for key, value in os.environ.items()
            if not key.startswith(('RAWCULL_', 'TEST_RUNNER_RAWCULL_'))}


def execute(context, command, environment=None, timeout=None, show_all=False):
    """Run a command, save its output, and return (exit code, output)."""
    context.logs += 1
    log = context.folder / ('output.log' if context.logs == 1 else f'output-{context.logs}.log')
    lines, expired = [], threading.Event()
    process = subprocess.Popen(command, cwd=ROOT, env={**clean_environment(), **(environment or {})}, text=True,
                               errors='replace', stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)

    def stop():
        expired.set()
        os.killpg(process.pid, signal.SIGTERM)

    timer = threading.Timer(timeout or (3 * 3600 if context.set == 'minimal' else 12 * 3600), stop)
    timer.daemon = True
    timer.start()
    try:
        with log.open('w', encoding='utf-8') as file:
            for line in process.stdout:
                file.write(line)
                file.flush()
                lines.append(line)
                if show_all or PROGRESS.match(line):
                    print('  ' + line.rstrip(), flush=True)
        code = process.wait()
    except BaseException:
        if process.poll() is None:
            os.killpg(process.pid, signal.SIGTERM)
            process.wait()
        raise
    finally:
        timer.cancel()
        process.stdout.close()
    if expired.is_set():
        lines.append('Stopped: the test took too long.\n')
        code = code or 1
    return code, ''.join(lines)


def bundle_results(bundle):
    """{test name: result} from an .xcresult bundle."""
    output = subprocess.run(['xcrun', 'xcresulttool', 'get', 'test-results', 'tests', '--path', str(bundle)],
                            capture_output=True, text=True)
    if output.returncode:
        return {}
    found = {}

    def walk(nodes):
        for node in nodes:
            if node.get('nodeType') == 'Test Case':
                found[node.get('name', '')] = node.get('result', 'unknown')
            walk(node.get('children', []))
    walk(json.loads(output.stdout).get('testNodes', []))
    return found


def bundle_failures(bundle):
    output = subprocess.run(['xcrun', 'xcresulttool', 'get', 'test-results', 'summary', '--path', str(bundle)],
                            capture_output=True, text=True)
    if output.returncode:
        return []
    return [item.get('failureText', '').strip() for item in json.loads(output.stdout).get('testFailures', [])]


def verdict(code, bundle, test):
    """(status, reasons). The named test must be recorded as passed."""
    results = bundle_results(bundle)
    result = results.get(test)
    if code == 0 and result == 'Passed':
        return 'passed', []
    reasons = bundle_failures(bundle) if bundle.exists() else []
    if result != 'Passed':
        reasons.append(f'"{test}" was ' + (f'recorded as {result.lower()}' if result else 'not run at all'))
    if code:
        reasons.append(f'the command ended with exit code {code}; see output.log')
    return 'failed', reasons


def xcode(context, suite, test, variables, release=False, bundle='tests.xcresult'):
    path = context.folder / bundle
    command = ['xcodebuild', 'test', '-scheme', 'RawCull-test', '-destination', f'platform=macOS,arch={platform.machine()}',
               '-onlyUsePackageVersionsFromResolvedFile', '-enableCodeCoverage', 'NO', '-parallel-testing-enabled', 'NO',
               '-configuration', 'Release' if release else 'Debug',
               '-derivedDataPath', str(ROOT / ('build/ReleaseTests' if release else 'build/Debug')),
               '-resultBundlePath', str(path), f'-only-testing:{suite}']
    if release:
        command.append('ENABLE_TESTABILITY=YES')
    code, _ = execute(context, command, {f'TEST_RUNNER_RAWCULL_{key}': str(value) for key, value in variables.items()})
    return verdict(code, path, test)


def script(context, name, *arguments):
    # -B keeps __pycache__ out of the source tree; the scripts print only what is worth showing.
    return execute(context, [sys.executable, '-B', '-u', str(ROOT / 'Scripts' / name), *map(str, arguments)],
                   {'RAWCULL_TEST_RESULTS': str(context.run_folder)}, show_all=True)


def load(path):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None


def result(status, reasons=(), **facts):
    return {'status': status, 'reasons': list(reasons), 'facts': facts}


# ---- The tests --------------------------------------------------------------

def run_models(context):
    missing = [name for name in ('Qwen/qwen3_vl_2b', 'SAM3', 'CLIP-DataComp', 'CLIP-OpenAI')
               if not (context.models / name).is_dir()]
    return result('failed' if missing else 'passed', [f'not installed: {name}' for name in missing], installed=4 - len(missing))


def run_check_drift(context):
    if not (ROOT.parent / 'RawCull/RawCull').is_dir():
        raise NotRun('no RawCull checkout beside this one')
    code, output = execute(context, ['sh', str(ROOT / 'Scripts/CheckRawCullDrift.sh')])
    changed = re.findall(r'^changed\s+(.+)$', output, re.M)
    same = len(re.findall(r'^same ', output, re.M))
    return result('failed' if code else 'passed', [f'differs from RawCull: {name}' for name in changed], same=same, changed=len(changed))


def run_test_scripts(context):
    code, output = execute(context, [sys.executable, '-B', '-m', 'unittest', 'discover', '-s', 'Scripts', '-p', 'Test*.py'])
    ran, skipped = re.search(r'^Ran (\d+) tests?', output, re.M), re.search(r'skipped=(\d+)', output)
    count = int(ran[1]) if ran else 0
    return result('passed' if code == 0 and count else 'failed', [] if code == 0 and count else ['see output.log'],
                  tests=count, skipped=int(skipped[1]) if skipped else 0)


def run_test(context):
    code, output = execute(context, ['swift', 'test'])
    ran = re.findall(r'Test run with (\d+) tests?', output)
    count, skipped = sum(map(int, ran)), len(re.findall(r'^\W*Test .* skipped', output, re.M))
    return result('passed' if code == 0 and count else 'failed', [] if code == 0 and count else ['see output.log'],
                  tests=count - skipped, skipped=skipped)


def run_combinedinputstest(context):
    for name in ('Qwen/qwen3_vl_2b', 'CLIP-OpenAI', 'CLIP-DataComp'):
        context.model(name)
    status, reasons = xcode(context, 'RawCullReleaseTests/CombinedReviewInputProbe', 'verify installed inputs', {
        'INPUT_PROBE_RUN': 1, 'INPUT_PROBE_MODELS': context.models,
        'INPUT_PROBE_OUTPUT': context.folder / 'input-probe', 'INPUT_PROBE_REPOSITORY': ROOT})
    return result(status, reasons, checked=status == 'passed')


def run_qwentest(context):
    answer = context.folder / 'answer.txt'
    status, reasons = xcode(context, 'RawCullTests/QwenRealModelTests', 'Local Qwen model answers a general vision request', {
        'QWEN_RUN': 1, 'QWEN_BUNDLE': context.model('Qwen/qwen3_vl_2b'), 'QWEN_IMAGE': context.image(), 'QWEN_OUTPUT': answer})
    return result(status, reasons, photos=1, answer=answer.read_text(encoding='utf-8').strip() if answer.is_file() else '')


def review_models(context):
    return {'COMBINED_REVIEW_QWEN': context.model('Qwen/qwen3_vl_2b'), 'COMBINED_REVIEW_SAM3': context.model('SAM3'),
            'COMBINED_REVIEW_CLIP': context.model('CLIP-DataComp')}


def run_combinedreviewtest(context):
    output = context.folder / 'review.json'
    status, reasons = xcode(context, 'RawCullTests/CombinedReviewRealModelTests', 'installed Qwen produces a bounded inspectable review', {
        'COMBINED_REVIEW_RUN': 1, 'COMBINED_REVIEW_IMAGE': context.image(), 'COMBINED_REVIEW_OUTPUT': output, **review_models(context)})
    data = load(output) or {}
    return result(status, reasons, photos=1, claims=len((data.get('report') or {}).get('claims', [])),
                  observations=len(data.get('observations', [])))


def run_combinedselectiontest(context):
    folder, output = context.folder_with('selection'), context.folder / 'selection.json'
    status, reasons = xcode(context, 'RawCullTests/CombinedReviewRealModelTests',
                            'six real Sony sources retain terminal reports and a bounded comparison',
                            {'COMBINED_SELECTION_RUN': 1, 'COMBINED_SELECTION_DIRECTORY': folder,
                             'COMBINED_SELECTION_OUTPUT': output, 'COMBINED_REVIEW_QWEN': context.model('Qwen/qwen3_vl_2b')})
    data = load(output) or {}
    return result(status, reasons, photos=len(data.get('sourceChecks', [])), reports=len(data.get('reports', [])),
                  raw_decoded=sum('rawDimensions' in row for row in data.get('sourceChecks', [])))


def run_combined_review(context):
    review_models(context)
    evidence = context.folder / 'evidence'
    code, _ = script(context, 'RunCombinedReviewSix.py', '--directory', context.folder_with('review'),
                     '--models', context.models, '--output', evidence, *context.extra)
    status, reasons = verdict(code, context.folder / 'evidence.xcresult', 'selected ARWs complete full model review with criterion coverage')
    # Up to eight photos give one diagnostic; larger folders give one per batch.
    batches = [load(path) or {} for path in sorted(evidence.glob('batch-*/diagnostic.json'))] or [load(evidence / 'diagnostic.json') or {}]
    work = [item for batch in batches for item in (batch.get('run') or {}).get('work', [])]
    unfinished = [f'the {item.get("stage", "unknown")} step ended as {item.get("state")}' for item in work if item.get('state') != 'completed']
    return result(status, unfinished + reasons, photos=sum(len(((batch.get('run') or {}).get('snapshot') or {}).get('files', [])) for batch in batches),
                  reports=sum(len(batch.get('reports', [])) for batch in batches),
                  steps=len(work), completed=sum(item.get('state') == 'completed' for item in work))


def run_eyestatetest(context):
    folder = context.folder_with('people')
    use_model = '--no-qwen' not in context.extra
    status, reasons = xcode(context, 'RawCullTests/EyeStateRealPhotoTests', 'measure eye state for every face in a catalog', {
        'EYESTATE_RUN': 1, 'EYESTATE_DIRECTORY': folder, 'EYESTATE_OUTPUT': context.folder,
        'EYESTATE_QWEN': context.model('Qwen/qwen3_vl_2b') if use_model else ''})
    files = (load(context.folder / 'eye-state-report.json') or {}).get('files', [])
    faces = [face for file in files for face in file['faces']]
    states = [face['state'] for face in faces]
    return result(status, reasons, photos=len(files), photos_with_faces=sum(bool(file['faces']) for file in files), faces=len(faces),
                  open=states.count('open'), closed=states.count('closed'), unknown=states.count('unknown'),
                  judged_by_qwen=sum('model' in face for face in faces),
                  errors=sum(bool(file.get('error') or file.get('modelError')) for file in files))


def run_eyestatecheck(context):
    sheet = context.run_folder / 'eyestatetest/eye-state-labels.csv'
    if not sheet.is_file():
        raise NotRun('eyestatetest gave no label sheet in this run')
    code, output = script(context, 'CheckEyeStateAccuracy.py', sheet, '--json', context.folder / 'accuracy.json', *context.extra)
    return result('passed' if code == 0 else 'failed', [] if code == 0 else output.strip().splitlines()[-1:],
                  **(load(context.folder / 'accuracy.json') or {}))


def run_releasesharpnesstest(context):
    folder = context.folder_with('sharpness')
    status, reasons = xcode(context, 'RawCullReleaseTests/ReleaseSharpnessTest', 'analyze catalog',
                            {'RELEASE_SHARPNESS_RUN': 1, 'RELEASE_DIRECTORY': folder, 'RELEASE_OUTPUT': context.folder}, release=True)
    report = context.folder / 'sharpness-report.md'
    counts = re.search(r'Files: (\d+); scenarios per file: (\d+); completed: (\d+)/(\d+); failed: (\d+)',
                       report.read_text(encoding='utf-8')) if report.is_file() else None
    photos, scenarios, completed, expected, failed = map(int, counts.groups()) if counts else (0, 0, 0, 0, 0)
    return result(status, reasons, photos=photos, scenarios=scenarios, scores=completed - failed, expected=expected)


def run_releaseafcomparison(context):
    folder = context.folder_with('sharpness')
    status, reasons = xcode(context, 'RawCullReleaseTests/ReleaseSharpnessTest', 'export AF comparison dataset',
                            {'AF_COMPARISON_RUN': 1, 'RELEASE_DIRECTORY': folder, 'RELEASE_OUTPUT': context.folder}, release=True)
    images = (load(context.folder / 'AF-Comparison/manifest.json') or {}).get('images', [])
    return result(status, reasons, photos=len(images), crops=sum('rawcull' in item for item in images))


EXPORT_TEST = 'export burst rankings'


def run_soft_frames(context):
    folder = context.photos or prepare_tagged(context)
    if '--head' not in context.extra and '--outline' not in context.extra:
        extra = context.extra
    else:
        extra = [*context.extra, '--sam3', context.model('SAM3')]
    code, _ = script(context, 'RunSoftFrames.py', folder, '--clip', context.model('CLIP-DataComp'), '--output', context.folder, *extra)
    status, reasons = verdict(code, context.folder / 'tests.xcresult', EXPORT_TEST)
    if status != 'passed':
        return result(status, reasons)
    if context.photos or '--outline' not in context.extra:
        return result('measured', photos=sum(item['files'] for item in load(context.folder / 'rankings.json')['folders']))
    code, output = script(context, 'CheckSoftFrames.py', context.folder / 'rankings.json',
                          *(part for name in KNOWN_SOFT for part in ('--known-soft', Path(name).name)), '--json', context.folder / 'accuracy.json')
    return result('passed' if code == 0 else 'failed', [] if code == 0 else output.strip().splitlines()[-1:],
                  **(load(context.folder / 'accuracy.json') or {}))


def run_burst_agreement(context):
    folder = context.photos or prepare_tagged(context)
    code, _ = script(context, 'RunBurstAgreement.py', folder, '--clip', context.model('CLIP-DataComp'), '--output', context.folder, *context.extra)
    status, reasons = verdict(code, context.folder / 'tests.xcresult', EXPORT_TEST)
    folders = (load(context.folder / 'rankings.json') or {}).get('folders', [])
    return result('measured' if status == 'passed' else status, reasons, photos=sum(item['files'] for item in folders),
                  bursts=sum(len(item['bursts']) for item in folders), your_photos=bool(context.photos))


def run_catalog_performance(context):
    output = context.folder / 'benchmark'
    settings = ['--runs', 1, '--steps', 20] if context.set == 'minimal' else ['--timeout', 6 * 3600]
    code, _ = script(context, 'RunCatalogPerformance.py', context.folder_with('performance'), '--output', output, *settings, *context.extra)
    status, reasons = verdict(code, output / 'tests.xcresult', 'benchmark()')
    data = load(output / 'results.json') or {}
    summary = data.get('summary', {})
    reasons = summary.get('failures', []) + reasons if status == 'failed' else reasons
    phases = {name: round(values['median_ms'], 3) for name, values in summary.get('phases', {}).items()}
    peaks = [item['sampled_peak_footprint_bytes'] for item in summary.get('resources', []) if item.get('sampled_peak_footprint_bytes')]
    return result(status, reasons, photos=data.get('catalog', {}).get('file_count', 0), bytes=data.get('catalog', {}).get('total_bytes', 0),
                  runs=data.get('settings', {}).get('runs', 0), median_ms=phases, peak_memory_mb=round(max(peaks) / 1048576) if peaks else None)


# Quick checks first, then the models, and the longest run last.
TESTS = {
    'models': run_models,
    'check-drift': run_check_drift,
    'test-scripts': run_test_scripts,
    'test': run_test,
    'combinedinputstest': run_combinedinputstest,
    'qwentest': run_qwentest,
    'eyestatetest': run_eyestatetest,
    'eyestatecheck': run_eyestatecheck,
    'releasesharpnesstest': run_releasesharpnesstest,
    'releaseafcomparison': run_releaseafcomparison,
    'soft-frames': run_soft_frames,
    'burst-agreement': run_burst_agreement,
    'catalog-performance': run_catalog_performance,
    'combinedreviewtest': run_combinedreviewtest,
    'combinedselectiontest': run_combinedselectiontest,
    'combined-review': run_combined_review,
}
DEFAULT_EXTRA = {'soft-frames': ['--outline']}


def text(arguments, cwd=ROOT):
    try:
        output = subprocess.run(arguments, cwd=cwd, capture_output=True, text=True)
        return output.stdout.strip() if output.returncode == 0 else ''
    except OSError:
        return ''


def different_photos(paths):
    """How many different photos: some are in two sets. The size and the first megabyte tell raw files apart."""
    seen = set()
    for path in paths:
        with path.open('rb') as file:
            seen.add((path.stat().st_size, hashlib.sha256(file.read(1 << 20)).digest()))
    return len(seen)


def identity(context):
    """What was tested, on what. No user name, folder or host name."""
    rawcull = ROOT.parent / 'RawCull'
    project = rawcull / 'RawCull.xcodeproj/project.pbxproj'
    settings = project.read_text(encoding='utf-8', errors='replace') if project.is_file() else ''
    version, build = (re.search(rf'{key} = ([\d.]+);', settings) for key in ('MARKETING_VERSION', 'CURRENT_PROJECT_VERSION'))
    photos = [path for folder in context.images.iterdir() if folder.is_dir() for path in raw_files(folder)] if context.images.is_dir() else []
    return {'rawcull': f'{version[1]} build {build[1]}' if version and build else 'unknown',
            'rawcull_commit': text(['git', 'rev-parse', '--short', 'HEAD'], rawcull) if rawcull.is_dir() else '',
            'tests_commit': text(['git', 'rev-parse', '--short', 'HEAD']),
            'tests_changed': bool(text(['git', 'status', '--porcelain'])),
            'macos': platform.mac_ver()[0], 'xcode': text(['xcodebuild', '-version']).replace('\n', ', '),
            'machine': text(['sysctl', '-n', 'machdep.cpu.brand_string']),
            'memory_gb': int(text(['sysctl', '-n', 'hw.memsize']) or 0) // 2 ** 30,
            'catalog_photos': different_photos(photos), 'catalog_files': len(photos)}


def run_one(context, name):
    context.folder, context.logs = context.run_folder / name, 0
    context.folder.mkdir(mode=0o700)
    started = time.monotonic()
    print(f'\n== {name}', flush=True)
    try:
        outcome = TESTS[name](context)
    except NotRun as error:
        outcome = result('not run', [str(error)])
    except KeyboardInterrupt:
        outcome = result('failed', ['stopped by you'])
        outcome['interrupted'] = True
    except Exception as error:  # one broken test must not hide the others
        outcome = result('failed', [f'{type(error).__name__}: {error}'])
    outcome.update(name=name, seconds=round(time.monotonic() - started, 1))
    print(f'   {outcome["status"].upper()} in {QualityReport.duration(outcome["seconds"])}'
          + ''.join(f'\n   - {reason.splitlines()[0]}' for reason in outcome['reasons'][:8]), flush=True)
    return outcome


def save(run_folder, summary):
    (run_folder / 'summary.json').write_text(json.dumps(summary, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    (run_folder / 'summary.md').write_text(QualityReport.summary(summary), encoding='utf-8')


def succeeded(summary):
    return summary['complete'] and all(item['status'] in ('passed', 'measured') for item in summary['tests'])


def run_tests(options):
    names = list(TESTS) if options.test == 'all' else (
        ['eyestatetest', 'eyestatecheck'] if options.test == 'eyestatecheck' else [options.test])
    if options.test == 'all' and (options.photos or options.extra):
        sys.exit('Your own photos and extra arguments work with one test at a time.')
    run_folder = new_folder(options.set if options.test == 'all' else f'{options.set}-{options.test}', options.results or None)
    context = Context(options, run_folder)
    extra = context.extra
    print(f'Results: {run_folder}', flush=True)
    summary = {'set': options.set, 'request': options.test, 'started': dt.datetime.now().astimezone().isoformat(timespec='seconds'),
               'own_photos': bool(options.photos), 'complete': False, 'identity': identity(context), 'tests': []}
    # Keeps the Mac awake for as long as this script runs.
    if shutil.which('caffeinate'):
        subprocess.Popen(['caffeinate', '-i', '-w', str(os.getpid())], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for name in names:
        context.extra = extra if options.extra is not None else DEFAULT_EXTRA.get(name, [])
        outcome = run_one(context, name)
        summary['tests'].append(outcome)
        save(run_folder, summary)
        if outcome.get('interrupted'):
            break
    summary['complete'] = len(summary['tests']) == len(names) and not any(item.get('interrupted') for item in summary['tests'])
    summary['finished'] = dt.datetime.now().astimezone().isoformat(timespec='seconds')
    save(run_folder, summary)
    if options.test == 'all':
        (run_folder / 'quality-report.md').write_text(QualityReport.quality(summary), encoding='utf-8')
    counts = {status: sum(item['status'] == status for item in summary['tests']) for status in ('passed', 'measured', 'failed', 'not run')}
    print('\n' + ', '.join(f'{count} {status}' for status, count in counts.items() if count) + f'\nSummary: {run_folder / "summary.md"}', flush=True)
    return 0 if succeeded(summary) else 1


def write_report(options):
    """Copy the latest complete full run's quality report into Docs."""
    root = Path(options.results).expanduser() if options.results else results_root()
    folder = Path(options.run).expanduser() if options.run else None
    if not folder:
        runs = [path.parent for path in sorted(root.glob('*/summary.json'))
                if (data := load(path)) and data['request'] == 'all' and data['set'] == 'full' and data['complete']]
        if not runs:
            sys.exit(f'No complete full run in {root}. Run make test-full first.')
        folder = runs[-1]
    summary = load(folder / 'summary.json')
    if not summary or summary['request'] != 'all' or not summary['complete']:
        sys.exit(f'Not a complete run of all tests: {folder}')
    target = ROOT / 'Docs/QualityReport.md'
    target.write_text(QualityReport.quality(summary), encoding='utf-8')
    print(f'{target.relative_to(ROOT)} written from {folder.name}')
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('test', choices=['all', 'report', *TESTS])
    parser.add_argument('--set', choices=('minimal', 'full'), default='minimal')
    parser.add_argument('--images', default=str(Path.home() / 'TestImages'), help='the TestImages folder')
    parser.add_argument('--models', default=str(Path.home() / 'ModelAssets/Release/Models'))
    parser.add_argument('--results', default='', help='default: ~/RawCullTestResults')
    parser.add_argument('--photos', default='', help='your own photo or folder instead of the set')
    parser.add_argument('--extra', help='extra arguments for the test, in one string')
    parser.add_argument('--run', default='', help='with report: the results folder to use')
    options = parser.parse_args(argv)
    return write_report(options) if options.test == 'report' else run_tests(options)


if __name__ == '__main__':
    sys.exit(main())
