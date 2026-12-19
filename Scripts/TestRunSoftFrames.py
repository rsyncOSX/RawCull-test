"""Soft-frame runner checks on generated data; never starts xcodebuild."""

from pathlib import Path
import tempfile
import unittest

from RunSoftFrames import at_cutoff, collect, find_soft, head_rule, ordering, rejected, scored_areas, suggested, with_minimum


def burst(**scores):
    return {'candidates': [{'name': name, 'sharpness': value} for name, value in scores.items()]}


class MarkTests(unittest.TestCase):
    def test_reads_attribute_and_element(self):
        self.assertTrue(rejected('<rdf:Description xmp:Rating="-1"/>'))
        self.assertTrue(rejected('<xmp:Rating>-1</xmp:Rating>'))
        for text in ('xmp:Rating="1"', '<xmp:Rating>0</xmp:Rating>', ''):
            self.assertFalse(rejected(text))

    def test_only_folders_with_a_reject(self):
        with tempfile.TemporaryDirectory() as root:
            for name, rating in (('a/1.ARW', -1), ('a/2.ARW', None), ('b/1.ARW', 3)):
                path = Path(root, name)
                path.parent.mkdir(exist_ok=True)
                path.touch()
                if rating is not None:
                    path.with_suffix('.xmp').write_text(f'xmp:Rating="{rating}"')
            self.assertEqual(find_soft(Path(root)), {str(Path(root, 'a')): {'1.ARW': True, '2.ARW': False}})


class MeasureTests(unittest.TestCase):
    def setUp(self):
        self.report = {'folders': [{'path': '/p', 'bursts': [
            burst(a=0.8, b=0.4, c=0.76), burst(d=0.2, e=0.1), burst(f=0, g=0)]}]}
        self.marks = {'/p': {'a': False, 'b': True, 'c': False, 'd': True, 'e': True,
                             'f': True, 'g': False, 'single': True}}

    def test_frames_that_cannot_be_judged_are_counted(self):
        frames, missed = collect(self.report, self.marks)
        self.assertEqual(missed, {'soft frames outside bursts': 1, 'soft frames in all-soft bursts': 2})
        self.assertEqual({item['file']: item['share'] for item in frames}, {'a': 1, 'b': 0.5, 'c': 0.95, 'f': 1, 'g': 1})

    def test_scored_areas(self):
        self.assertEqual(scored_areas(self.report), '')
        self.report['folders'][0]['areas'] = {'a': 'subject', 'b': 'head', 'c': 'head'}
        self.assertEqual(scored_areas(self.report), 'head 2, subject 1')
        frames, _ = collect(self.report, self.marks)
        self.assertEqual({item['file']: item['area'] for item in frames}, {'a': 'subject', 'b': 'head', 'c': 'head', 'f': '', 'g': ''})

    def test_cutoffs_and_ordering(self):
        frames, _ = collect(self.report, self.marks)
        self.assertEqual(ordering(frames), (2.5 / 3, 3))
        row = at_cutoff(frames, 0.9)
        self.assertEqual((row['found'], row['soft'], row['lost'], row['good']), (1, 2, 0, 3))
        self.assertEqual(at_cutoff(frames, 0.96)['lost'], 1)

    def test_minimum_also_catches_all_soft_bursts(self):
        self.report['folders'][0]['scores'] = {'a': 0.8, 'b': 0.4, 'c': 0.76, 'd': 0.2, 'e': 0.1, 'f': 0, 'g': 0, 'single': 0.3}
        self.marks['/p']['b'] = False
        none = with_minimum(self.report, self.marks, 0)
        self.assertEqual((none['found'], none['soft'], none['lost'], none['good']), (0, 4, [], 4))
        row = with_minimum(self.report, self.marks, 0.35)
        self.assertEqual((row['found'], row['lost']), (4, ['g']))
        self.report['folders'][0]['scores']['b'] = self.report['folders'][0]['bursts'][0]['candidates'][1]['sharpness'] = 0.39
        self.assertEqual(with_minimum(self.report, self.marks, 0)['lost'], ['b'])

    def test_head_decides_before_the_burst(self):
        folder = self.report['folders'][0]
        folder['scores'] = {'a': 0.8, 'b': 0.3, 'c': 0.76, 'd': 0.2, 'e': 0.1, 'single': 0.3}
        folder['bursts'][0]['candidates'][1]['sharpness'] = 0.3
        folder['heads'] = {'a': 0.02, 'b': 0.09, 'd': 0.03}
        folder['noSubject'] = ['single']
        labels = {row['file']: row['label'] for row in head_rule(self.report, self.marks)}
        self.assertEqual(labels, {'a': 'possibly soft', 'b': '', 'c': '', 'd': 'possibly soft', 'e': '', 'single': 'no subject'})
        del folder['heads'], folder['noSubject']
        self.assertEqual({row['file'] for row in head_rule(self.report, self.marks) if row['label']}, {'b'})

    def test_suggestion_refuses_to_lose_good_frames(self):
        rows = [{'cutoff': 0.9, 'found': 9, 'lost': 5, 'good': 100}, {'cutoff': 0.8, 'found': 6, 'lost': 2, 'good': 100},
                {'cutoff': 0.7, 'found': 3, 'lost': 0, 'good': 100}]
        self.assertEqual(suggested(rows)['cutoff'], 0.8)
        self.assertIsNone(suggested([{'cutoff': 0.5, 'found': 0, 'lost': 0, 'good': 9}]))


if __name__ == '__main__':
    unittest.main()
