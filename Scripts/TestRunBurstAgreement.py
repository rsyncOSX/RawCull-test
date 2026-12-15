"""Burst agreement runner checks on generated sidecars; never starts xcodebuild."""

from pathlib import Path
import tempfile
import unittest

from RunBurstAgreement import compare, dxo_choice, find_choices


def dop(keywords=(), exported=False):
    items = ''.join(f'{{\n"{word}",\n}},\n' for word in keywords)
    output = '{\nPath = "/x/web.jpg",\n},\n' if exported else ''
    return f'Name = "web",\nKeywords = {{\n{items}}},\nOutputItems = {{\n{output}}},\nRating = 0,\n'


class ChoiceTests(unittest.TestCase):
    def test_keyword_and_export(self):
        self.assertEqual(dxo_choice(dop(['musvåk', 'Web']), '', 'web'), (True, False))
        self.assertEqual(dxo_choice(dop(['website', 'a } b'], exported=True), '', 'web'), (False, True))
        self.assertEqual(dxo_choice('', '<dc:subject><rdf:Bag><rdf:li>web</rdf:li></rdf:Bag></dc:subject>', 'web'),
                         (True, False))
        self.assertEqual(dxo_choice('', '', 'web'), (False, False))

    def test_only_folders_with_a_choice(self):
        with tempfile.TemporaryDirectory() as folder:
            for name, words in (('a/1.ARW', ['web']), ('a/2.ARW', []), ('b/1.ARW', []), ('b/2.ARW', [])):
                path = Path(folder, name)
                path.parent.mkdir(exist_ok=True)
                path.touch()
                Path(f'{path}.dop').write_text(dop(words), encoding='utf-8')
            choices = find_choices(Path(folder), 'web')
            self.assertEqual(choices, {str(Path(folder, 'a')): {'1.ARW': (True, False), '2.ARW': (False, False)}})


class CompareTests(unittest.TestCase):
    def test_signals_are_separate(self):
        burst = {'confidence': 'high', 'cautions': [], 'candidates': [
            {'name': 'a', 'sharpness': 0.5}, {'name': 'b', 'sharpness': 0.9}, {'name': 'c', 'sharpness': 0.1}]}
        report = {'folders': [{'path': '/p', 'bursts': [burst]}]}
        choices = {'/p': {'a': (True, False), 'b': (False, True), 'c': (False, True)}}
        rows, details = compare(report, choices, 0)
        self.assertEqual((rows[0]['first'], rows[0]['sharpest']), (True, False))
        rows, details = compare(report, choices, 1)
        self.assertEqual((rows[0]['first'], rows[0]['sharpest']), (False, True))
        self.assertEqual((details[0]['best rank of your choice'], details[0]['your choice']), (2, 'b c'))

    def test_bursts_without_a_choice_are_skipped(self):
        burst = {'confidence': 'low', 'cautions': [], 'candidates': [
            {'name': 'a', 'sharpness': 0.5}, {'name': 'b', 'sharpness': 0.9}]}
        report = {'folders': [{'path': '/p', 'bursts': [burst]}]}
        self.assertEqual(compare(report, {'/p': {'a': (True, False), 'b': (True, False)}}, 0)[0], [])
        self.assertEqual(compare(report, {'/p': {'a': (True, False), 'b': (True, False)}}, 1)[0], [])


if __name__ == '__main__':
    unittest.main()
