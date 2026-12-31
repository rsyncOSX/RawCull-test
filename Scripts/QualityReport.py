"""Turns a run's summary.json into Markdown: a short summary and the quality report.

Used by RunTests.py. The quality report is meant to be shared, so it names no folders
and no photos of people, and it says what each result does not show.
"""


def duration(seconds):
    seconds = round(seconds)
    if seconds < 60:
        return f'{seconds} s'
    minutes, rest = divmod(seconds, 60)
    return f'{minutes} min {rest} s' if minutes < 60 else f'{minutes // 60} h {minutes % 60} min'


def cell(value):
    return ' '.join(str(value).split()).replace('|', '\\|')


def count(number, word):
    return f'{number:,} {word}' + ('' if number == 1 else 's')


def share(part, whole):
    return f'{part} of {whole}' + (f' ({part / whole:.0%})' if whole else '')


# ---- One line of facts per test ---------------------------------------------

def key_numbers(test):
    """The numbers worth reading, or '' when the test saved none."""
    facts = test.get('facts') or {}
    try:
        return FACTS[test['name']](facts) if facts and test['name'] in FACTS else ''
    except (KeyError, TypeError, ValueError):
        return ''


def performance(facts):
    phases = facts['median_ms']
    names = (('preload.emptyDiskCache', 'first load of the folder'), ('preload.warmDiskCache', 'load with saved thumbnails'),
             ('browse.disk', 'next photo'), ('zoom.previewReady', 'full-size preview'))
    shown = [f'{label} {phases[name] / 1000:.1f} s' if phases[name] >= 1000 else f'{label} {phases[name]:.3g} ms'
             for name, label in names if name in phases]
    memory = f'; at most {facts["peak_memory_mb"]:,} MB memory' if facts.get('peak_memory_mb') else ''
    return (f'{count(facts["photos"], "photo")} ({facts["bytes"] / 1e9:.1f} GB), {count(facts["runs"], "repetition")}. '
            f'Median times: {", ".join(shown)}{memory}')


FACTS = {
    'models': lambda f: f'{f["installed"]} of 4 models installed',
    'check-drift': lambda f: f'{f["same"]} files and package pins identical, {f["changed"]} changed',
    'test-scripts': lambda f: f'{count(f["tests"], "test")}, {f["skipped"]} skipped',
    'test': lambda f: f'{count(f["tests"], "test")} run; {f["skipped"]} that need photos or models run below instead',
    'combinedinputstest': lambda f: 'Qwen and both CLIP models got correct images' if f['checked'] else '',
    'qwentest': lambda f: f'Qwen\'s answer: "{f["answer"]}"' if f['answer'] else '',
    'eyestatetest': lambda f: (f'{count(f["faces"], "face")} in {f["photos_with_faces"]} of {f["photos"]} photos: {f["open"]} open, '
                               f'{f["closed"]} closed, {f["unknown"]} unknown; Qwen answered for {f["judged_by_qwen"]}'
                               + (f'; {f["errors"]} photos with errors' if f['errors'] else '')),
    'eyestatecheck': lambda f: (f'closed faces caught: {share(f["closed_caught"], f["closed"])}; open faces called closed: '
                                f'{share(f["open_called_closed"], f["open"])}; labeled photos used: {f["photos"]} of {f["photos_labeled"]}'),
    'releasesharpnesstest': lambda f: f'{f["scores"]:,} of {f["expected"]:,} valid scores: {f["photos"]} photos, {f["scenarios"]} settings each',
    'releaseafcomparison': lambda f: f'usable focus-point crops: {share(f["crops"], f["photos"])}',
    'soft-frames': lambda f: (f'soft frames found: {share(f["soft_found"], f["soft"])}, {f["soft_no_subject"]} of them because no animal is '
                              f'in the photo; in-focus frames marked soft: '
                              f'{share(f["in_focus_marked"], f["in_focus"])}; tagged photos used: {f["tagged_photos"]} of {f["tagged_photos_saved"]}'
                              if 'soft' in f else count(f['photos'], 'photo')),
    'burst-agreement': lambda f: f'{count(f["bursts"], "burst")} ranked in {count(f["photos"], "photo")}',
    'catalog-performance': performance,
    'combinedreviewtest': lambda f: f'{count(f["claims"], "statement")} in the report, {count(f["observations"], "observation")}',
    'combinedselectiontest': lambda f: (f'{f["reports"]} reports for {f["photos"]} photos; {f["raw_decoded"]} read from raw data, the others from the '
                                        'camera\'s embedded preview'),
    'combined-review': lambda f: f'{f["reports"]} reports for {f["photos"]} photos; {f["completed"]} of {f["steps"]} analysis steps completed',
}


def header(summary):
    who = summary['identity']
    commit = who['tests_commit'] + (' with uncommitted changes' if who['tests_changed'] else '')
    rawcull = who['rawcull'] + (f' (`{who["rawcull_commit"]}`)' if who['rawcull_commit'] else '')
    return [f'- **RawCull:** {rawcull}', f'- **Tests:** RawCull-test `{commit}`',
            f'- **Mac:** {who["machine"]}, {who["memory_gb"]} GB memory, macOS {who["macos"]}, {who["xcode"]}',
            f'- **Run:** {summary["started"][:16].replace("T", " ")}, {summary["set"]} set, '
            + duration(sum(item['seconds'] for item in summary['tests']))]


def summary(data):
    counts = {status: sum(item['status'] == status for item in data['tests']) for status in ('passed', 'measured', 'failed', 'not run')}
    lines = ['# Test results', '', *header(data), '',
             '**' + ', '.join(f'{number} {status}' for status, number in counts.items() if number) + '**'
             + ('' if data['complete'] else ' (not finished)'), '',
             '| Test | Result | Time | Key numbers |', '|---|---|---|---|']
    lines += [f'| `{item["name"]}` | {item["status"]} | {duration(item["seconds"])} | {cell(key_numbers(item))} |' for item in data['tests']]
    problems = [item for item in data['tests'] if item['reasons']]
    if problems:
        lines += ['', '## Why']
        for item in problems:
            lines += ['', f'**{item["name"]}** ({item["status"]})', '']
            lines += [f'- {cell(reason)}' for reason in item['reasons']]
    lines += ['', 'Each test\'s log, Xcode result bundle and own files are in the folder with its name.', '']
    return '\n'.join(lines)


# ---- The quality report -----------------------------------------------------

# (function, what it does, tests, what a pass means, what it does not show)
FUNCTIONS = (
    ('Sharpness scoring', 'Scores how sharp each photo is, around the focus point and the subject.',
     ('releasesharpnesstest', 'releaseafcomparison'),
     'Every photo gets a valid score with each of the 11 combinations of settings, and a usable crop around the camera\'s focus point.',
     'Whether the order of the scores matches a photographer\'s judgement.'),
    ('Soft-frame check', 'Finds photos where the animal is out of focus, using its outline and head.',
     ('soft-frames',),
     'On photos tagged by hand, it finds at least as many soft frames as the saved run, marks no more in-focus frames, and gives the same head scores within 2 %. '
     'It also marks every frame of a burst of 21 where the bird is plainly blurred or missing.',
     'How it does on slightly soft frames, other species and other shoots. The soft frames here are easy ones, and the limit was chosen on photos from the same set. '
     'In December it found 31 of 35 soft frames and marked none of 77 in focus, on 112 tagged photos.'),
    ('Burst grouping and ranking', 'Groups similar frames and ranks them.',
     ('burst-agreement',),
     'Nothing is judged: grouping and ranking run on real photos without errors.',
     'How often the top-ranked frame is the one a photographer would choose. That needs an archive with choices already made.'),
    ('Eye state', 'Tells open eyes from closed ones, with Apple Vision and Qwen.',
     ('eyestatetest', 'eyestatecheck'),
     'Faces are found, every photo is read and Qwen answers without errors. On hand-labeled photos, it catches the expected closed faces and calls no open face closed.',
     'General accuracy: the labeled photos are few. In December Qwen caught 10 of 19 closed faces and called none of 56 open faces closed. It mostly misses small or blurry faces.'),
    ('Combined Review', 'Reviews photos with Qwen, SAM 3 and CLIP, and compares them.',
     ('combinedreviewtest', 'combinedselectiontest', 'combined-review'),
     'Every analysis step completes, each photo gets a report that covers composition, exposure, visibility and detail or says what is missing, and the comparison abstains without enough evidence.',
     'Whether the written reviews are right. They have to be read next to the photos. Raw files above the memory limit, such as 50 and 66 megapixels, are '
     'reviewed from the camera\'s embedded preview.'),
    ('AI models', 'The installed Qwen, SAM 3 and CLIP models.',
     ('models', 'combinedinputstest', 'qwentest'),
     'The models are installed, receive images in the size and orientation they expect, give repeatable results, and Qwen describes a real photo.',
     'How good the models themselves are.'),
    ('Speed and memory', 'Opens a folder, browses, zooms and cancels, with real raw files.',
     ('catalog-performance',),
     'All steps finish with correct results, within the limits for simultaneous work, and the photos are unchanged.',
     'Whether the times are fast enough: no limit is set. They are for this Mac and don\'t include drawing on screen.'),
    ('Code', 'The parts that need no photos or models.',
     ('test', 'test-scripts', 'check-drift'),
     'All tests pass, and the tested code is identical to RawCull\'s.',
     'The app\'s windows and buttons. RawCull\'s own tests cover the rest of the app.'),
)
WORDS = {'passed': 'Passed', 'measured': 'Measured', 'failed': '**Failed**', 'not run': '**Not run**'}


def overall(statuses):
    for status in ('failed', 'not run', 'passed', 'measured'):
        if status in statuses:
            return status
    return 'not run'


def catalog(identity):
    photos, files = identity['catalog_photos'], identity.get('catalog_files')
    copies = f' ({files} files, {files - photos} of them in a second set)' if files and files > photos else ''
    return f'{photos} different raw photos of wildlife, people and scenery{copies}'


def quality(data):
    tests = {item['name']: item for item in data['tests']}
    bad = [item for item in data['tests'] if item['status'] in ('failed', 'not run')]
    lines = ['# RawCull quality report', '',
             'RawCull\'s core functions, tested on real raw photos with the AI models the app uses. '
             'This file is written by `make quality-report` from a test run; don\'t edit it by hand.', '',
             *header(data), f'- **Photo catalog:** {catalog(data["identity"])}', '']
    if data['set'] != 'full':
        lines += ['> This was a **minimal** run, on a small part of the catalog.', '']
    if bad or not data['complete']:
        lines += [f'> **{len(bad)} of {len(data["tests"])} tests failed or did not run.** See the details below.', '']
    lines += ['## Overview', '', '| Function | Result | Key numbers |', '|---|---|---|']
    for title, _, names, _, _ in FUNCTIONS:
        found = [tests[name] for name in names if name in tests]
        numbers = '<br>'.join(cell(text) for item in found if (text := key_numbers(item)))
        lines.append(f'| {title} | {WORDS[overall([item["status"] for item in found])]} | {numbers} |')
    lines += ['', '*Passed* means the checks described below held. *Measured* means it ran without errors, but there is no '
              'right answer to compare with.', '', '## Details']
    for title, what, names, meaning, limits in FUNCTIONS:
        lines += ['', f'### {title}', '', what, '', f'- **What a pass means:** {meaning}', f'- **What this doesn\'t show:** {limits}', '',
                  '| Test | Result | Time |', '|---|---|---|']
        for name in names:
            item = tests.get(name, {'status': 'not run', 'seconds': 0, 'reasons': []})
            lines.append(f'| `make {name}` | {WORDS[item["status"]]} | {duration(item["seconds"])} |')
        for name in names:
            for reason in tests.get(name, {}).get('reasons', [])[:5]:
                lines.append(f'\n`{name}`: {public(reason)}')
    lines += ['', '## Repeat it', '', '```bash', 'make test-full', '```', '', '```bash', 'make quality-report', '```', '']
    return '\n'.join(lines)


def public(reason):
    """A reason's first line, without folders: the report may be shared."""
    return ' '.join(word.rstrip('/').rsplit('/', 1)[-1] if '/' in word and word.count('/') > 1 else word
                    for word in cell(reason.splitlines()[0] if reason else '').split(' '))
