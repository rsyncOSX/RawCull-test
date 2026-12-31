import contextlib
import io
import json
from pathlib import Path
import re
import sys
import tempfile
import types
import unittest
from unittest import mock

import QualityReport
import ResultsFolder
import RunTests as runner


def options(**changes):
    values = dict(test='models', set='minimal', images='', models='', results='', photos='', extra=None, run='')
    return types.SimpleNamespace(**{**values, **changes})


class Folders(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.images = self.root / 'images'
        self.results = self.root / 'results'

    def photo(self, name, content='raw'):
        path = self.images / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
        return path

    def context(self, **changes):
        run = self.root / 'run'
        run.mkdir(exist_ok=True)
        context = runner.Context(options(images=str(self.images), models=str(self.root / 'models'), **changes), run)
        context.prepared = self.root / 'prepared'
        context.folder = run
        return context

    def run_all(self, tests, **changes):
        with mock.patch.dict(runner.TESTS, tests, clear=True), mock.patch.object(runner, 'identity', return_value=IDENTITY), \
                mock.patch.object(runner.shutil, 'which', return_value=None), contextlib.redirect_stdout(io.StringIO()):
            code = runner.run_tests(options(**{'test': 'all', 'results': str(self.results), **changes}))
        folder = max(self.results.iterdir())
        return code, folder, json.loads((folder / 'summary.json').read_text())


IDENTITY = {'rawcull': '1.0 build 1', 'rawcull_commit': 'abc', 'tests_commit': 'def', 'tests_changed': False, 'macos': '27',
            'xcode': 'Xcode 27', 'machine': 'Apple M4', 'memory_gb': 16, 'catalog_photos': 5}


class PhotoTests(Folders):
    def test_prepared_folder_holds_exactly_the_photos_and_keeps_originals(self):
        first, second = self.photo('a/1.ARW', 'one'), self.photo('b/2.ARW', 'two')
        folder = runner.prepare(self.root / 'p', [first, second], {'1.xmp': 'mark'})
        self.assertEqual(sorted(path.name for path in folder.iterdir()), ['1.ARW', '1.xmp', '2.ARW'])
        runner.prepare(folder, [second])
        self.assertEqual([path.name for path in folder.iterdir()], ['2.ARW'])
        self.assertEqual(sorted(path.name for path in self.images.rglob('*.*')), ['1.ARW', '2.ARW'])

    def test_a_photo_in_two_sets_is_counted_once(self):
        paths = [self.photo('a/1.ARW', 'one'), self.photo('b/1.ARW', 'one'), self.photo('a/2.ARW', 'two'), self.photo('a/3.ARW', 'three')]
        self.assertEqual(runner.different_photos(paths), 3)
        self.assertEqual(QualityReport.catalog({'catalog_photos': 3, 'catalog_files': 4}),
                         '3 different raw photos of wildlife, people and scenery (4 files, 1 of them in a second set)')
        self.assertNotIn('files', QualityReport.catalog({'catalog_photos': 3, 'catalog_files': 3}))

    def test_changed_photo_is_copied_again(self):
        photo = self.photo('a/1.ARW', 'one')
        folder = runner.prepare(self.root / 'p', [photo])
        photo.write_text('changed')
        self.assertEqual((runner.prepare(folder, [photo]) / '1.ARW').read_text(), 'changed')

    def test_same_name_twice_is_refused(self):
        with self.assertRaises(runner.NotRun):
            runner.prepare(self.root / 'p', [self.photo('a/1.ARW'), self.photo('b/1.ARW')])

    def test_whole_folder_is_used_in_place_and_missing_photos_are_reported(self):
        self.photo('4_Sharpness/x.ARW')
        self.assertEqual(self.context(set='full').folder_with('sharpness'), self.images / '4_Sharpness')
        with self.assertRaisesRegex(runner.NotRun, 'photo not found'):
            self.context().folder_with('sharpness')
        with self.assertRaisesRegex(runner.NotRun, 'no photos in'):
            self.context(set='full').folder_with('people')

    def test_your_own_folder_is_used(self):
        self.photo('mine/x.ARW')
        self.assertEqual(self.context(photos=str(self.images / 'mine')).folder_with('people'), self.images / 'mine')
        with self.assertRaisesRegex(runner.NotRun, 'not a folder'):
            self.context(photos=str(self.images / 'nothing')).folder_with('people')

    def test_marks_are_read_back_by_the_measuring_scripts(self):
        from RunBurstAgreement import dxo_choice
        from RunSoftFrames import rejected
        self.assertTrue(rejected(runner.sidecar('soft')))
        self.assertFalse(rejected(runner.sidecar('in focus')))
        self.assertEqual(dxo_choice('', runner.sidecar('suggested'), 'web'), (True, False))
        self.assertEqual(dxo_choice('', runner.sidecar('soft'), 'web'), (False, False))

    def test_minimal_photos_are_part_of_the_full_folders(self):
        sets = json.loads(runner.IMAGE_LIST.read_text())
        self.assertEqual(set(sets['minimal']), set(sets['full']))
        self.assertEqual(len(sets['minimal']['review']), 2)


class VerdictTests(unittest.TestCase):
    def verdict(self, code, results, failures=()):
        bundle = mock.Mock(exists=mock.Mock(return_value=True))
        with mock.patch.object(runner, 'bundle_results', return_value=results), \
                mock.patch.object(runner, 'bundle_failures', return_value=list(failures)):
            return runner.verdict(code, bundle, 'wanted')

    def test_success_needs_the_named_test_to_have_passed(self):
        self.assertEqual(self.verdict(0, {'wanted': 'Passed', 'other': 'Skipped'}), ('passed', []))
        status, reasons = self.verdict(0, {'wanted': 'Skipped'})
        self.assertEqual(status, 'failed')
        self.assertIn('recorded as skipped', reasons[0])
        status, reasons = self.verdict(0, {})
        self.assertEqual(status, 'failed')
        self.assertIn('not run at all', reasons[0])

    def test_exit_code_fails_a_passed_test(self):
        status, reasons = self.verdict(65, {'wanted': 'Passed'}, ['another test failed'])
        self.assertEqual(status, 'failed')
        self.assertEqual(reasons[0], 'another test failed')

    def test_reads_xcode_results(self):
        nodes = {'testNodes': [{'nodeType': 'Test Plan', 'children': [{'nodeType': 'Test Suite', 'children': [
            {'nodeType': 'Test Case', 'name': 'one', 'result': 'Passed'}, {'nodeType': 'Test Case', 'name': 'two', 'result': 'Failed'}]}]}]}
        with mock.patch.object(runner.subprocess, 'run', return_value=mock.Mock(returncode=0, stdout=json.dumps(nodes))):
            self.assertEqual(runner.bundle_results('x'), {'one': 'Passed', 'two': 'Failed'})
        with mock.patch.object(runner.subprocess, 'run', return_value=mock.Mock(returncode=1, stdout='')):
            self.assertEqual(runner.bundle_results('x'), {})


class ExecuteTests(Folders):
    def test_output_is_saved_and_inherited_switches_are_removed(self):
        context = self.context()
        show = 'import os; print(sorted(k for k in os.environ if "RAWCULL" in k))'
        with mock.patch.dict(runner.os.environ, {'RAWCULL_QWEN_RUN': '1', 'TEST_RUNNER_RAWCULL_EYESTATE_RUN': '1'}):
            code, output = runner.execute(context, [sys.executable, '-c', show], {'TEST_RUNNER_RAWCULL_X': '1'})
        self.assertEqual((code, output), (0, "['TEST_RUNNER_RAWCULL_X']\n"))
        self.assertEqual((context.folder / 'output.log').read_text(), output)

    def test_a_test_that_takes_too_long_is_stopped(self):
        code, output = runner.execute(self.context(), [sys.executable, '-c', 'import time; time.sleep(60)'], timeout=0.2)
        self.assertNotEqual(code, 0)
        self.assertIn('took too long', output)


class RunTests(Folders):
    def test_failures_do_not_stop_later_tests_and_fail_the_run(self):
        def broken(context):
            raise ValueError('boom')

        def missing(context):
            raise runner.NotRun('no photos')
        code, folder, summary = self.run_all({'broken': broken, 'missing': missing, 'fine': lambda c: runner.result('passed')})
        self.assertEqual(code, 1)
        self.assertEqual([item['status'] for item in summary['tests']], ['failed', 'not run', 'passed'])
        self.assertTrue(summary['complete'])
        self.assertIn('boom', (folder / 'summary.md').read_text())
        self.assertIn('2 of 3 tests failed or did not run', (folder / 'quality-report.md').read_text())

    def test_a_missing_test_fails_the_run_and_measured_does_not(self):
        def missing(context):
            raise runner.NotRun('no photos')
        self.assertEqual(self.run_all({'missing': missing})[0], 1)
        self.assertEqual(self.run_all({'a': lambda c: runner.result('passed'), 'b': lambda c: runner.result('measured')})[0], 0)

    def test_stopping_marks_the_run_unfinished(self):
        def stopped(context):
            raise KeyboardInterrupt
        code, folder, summary = self.run_all({'stopped': stopped, 'never': lambda c: runner.result('passed')})
        self.assertEqual((code, summary['complete'], len(summary['tests'])), (1, False, 1))
        self.assertIn('not finished', (folder / 'summary.md').read_text())

    def test_each_run_gets_a_private_new_folder(self):
        first, second = ResultsFolder.new_folder('x', self.results), ResultsFolder.new_folder('x', self.results)
        self.assertNotEqual(first, second)
        self.assertEqual(first.stat().st_mode & 0o777, 0o700)

    def test_default_arguments_can_be_replaced(self):
        seen = []

        def remember(context):
            seen.append(context.extra)
            return runner.result('passed')
        self.run_all({'soft-frames': remember}, test='soft-frames')
        self.run_all({'soft-frames': remember}, test='soft-frames', extra='')
        self.assertEqual(seen, [['--outline'], []])

    def test_report_needs_a_complete_full_run(self):
        self.run_all({'a': lambda c: runner.result('passed')})
        with self.assertRaisesRegex(SystemExit, 'No complete full run'):
            runner.write_report(options(results=str(self.results)))


class ReportTests(unittest.TestCase):
    def summary(self, tests, **changes):
        return {'set': 'full', 'request': 'all', 'started': '2026-12-31T10:00:00+01:00', 'complete': True, 'identity': IDENTITY,
                'tests': [{'seconds': 5, 'reasons': [], 'facts': {}, **test} for test in tests], **changes}

    def test_every_test_is_in_exactly_one_function(self):
        names = [name for _, _, tests, _, _ in QualityReport.FUNCTIONS for name in tests]
        self.assertEqual(sorted(names), sorted(runner.TESTS))

    def test_worst_result_decides_a_function(self):
        self.assertEqual(QualityReport.overall(['passed', 'failed', 'not run']), 'failed')
        self.assertEqual(QualityReport.overall(['passed', 'not run']), 'not run')
        self.assertEqual(QualityReport.overall(['passed', 'measured']), 'passed')
        self.assertEqual(QualityReport.overall([]), 'not run')

    def test_misses_and_failures_are_shown_without_folders(self):
        eye = {'closed_caught': 3, 'closed': 6, 'open_called_closed': 0, 'open': 8, 'photos': 6, 'photos_labeled': 41}
        text = QualityReport.quality(self.summary([
            {'name': 'eyestatecheck', 'status': 'passed', 'facts': eye},
            {'name': 'qwentest', 'status': 'failed', 'reasons': ['cannot open /Users/someone/Photos/x.ARW']}]))
        self.assertIn('closed faces caught: 3 of 6 (50%)', text)
        self.assertIn('cannot open x.ARW', text)
        self.assertNotIn('/Users/', text)
        self.assertIn('**Failed**', text)

    def test_missing_numbers_do_not_break_the_summary(self):
        text = QualityReport.summary(self.summary([{'name': 'soft-frames', 'status': 'failed', 'facts': {'photos': 'x'}},
                                                   {'name': 'catalog-performance', 'status': 'failed', 'facts': {'photos': 1}}]))
        self.assertIn('2 failed', text)

    def test_duration(self):
        self.assertEqual([QualityReport.duration(value) for value in (5, 65, 3725)], ['5 s', '1 min 5 s', '1 h 2 min'])


class MakefileTests(unittest.TestCase):
    def test_every_test_has_a_make_command(self):
        text = (runner.ROOT / 'Makefile').read_text().replace('\\\n', ' ')
        targets = set(' '.join(re.findall(r'^(?:PLAIN|SINGLE|FOLDER) = (.*)$', text, re.M)).split()) | {'burst-agreement'}
        self.assertEqual(targets, set(runner.TESTS))


if __name__ == '__main__':
    unittest.main()
