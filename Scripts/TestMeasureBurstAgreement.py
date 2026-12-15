"""Burst agreement checks on generated data; never reads RawCull's own files."""

import json
from pathlib import Path
import tempfile
import unittest

from MeasureBurstAgreement import evaluate_burst, interval, measure


def burst(names, confidence='high', state='none', sharpness=None):
    sharpness = sharpness or [1 - index / 10 for index in range(len(names))]
    return {'candidates': [{'fileID': name, 'sharpnessComponent': value} for name, value in zip(names, sharpness)],
            'confidence': confidence, 'reviewState': state, 'recommendedFileID': names[0]}


def evaluate(result, ratings, winners=None):
    names = {item['fileID']: item['fileID'] for item in result['candidates']}
    return evaluate_burst(result, names, ratings, winners or {})


class BurstTests(unittest.TestCase):
    def test_agreement_and_chance(self):
        status, row = evaluate(burst(['a', 'b', 'c', 'd']), {'a': 4, 'b': 2, 'c': -1})
        self.assertEqual(status, 'manual')
        self.assertTrue(row['first'])
        self.assertEqual((row['chance'], row['chanceTopTwo']), (0.25, 0.5))

    def test_second_choice_and_rejected_pick(self):
        _, row = evaluate(burst(['a', 'b', 'c'], sharpness=[0.5, 0.9, 0.1]), {'a': -1, 'b': 0})
        self.assertEqual((row['first'], row['topTwo'], row['sharpest'], row['rejected']), (False, True, True, True))

    def test_bursts_without_a_preference(self):
        frames = burst(['a', 'b'])
        self.assertEqual(evaluate(frames, {})[0], 'unrated')
        self.assertEqual(evaluate(frames, {'a': -1, 'b': -1})[0], 'allRejected')
        self.assertEqual(evaluate(frames, {'a': 3, 'b': 3})[0], 'noPreference')
        self.assertEqual(evaluate(frames, {'a': -1})[0], 'allRejected')

    def test_automatic_decisions_are_separate(self):
        names, ratings = ['a', 'b', 'c'], {'a': 3, 'b': -1, 'c': -1}
        self.assertEqual(evaluate(burst(names, state='decisionApplied'), ratings)[0], 'automatic')
        self.assertEqual(evaluate(burst(names, state='reviewed'), ratings)[0], 'lookalike')
        self.assertEqual(evaluate(burst(names), {'a': 3, 'b': 2, 'c': -1})[0], 'lookalike')
        self.assertEqual(evaluate(burst(names), {'a': 3})[0], 'lookalike')
        self.assertEqual(evaluate(burst(names), {'a': 3, 'b': 2})[0], 'lookalike')
        self.assertEqual(evaluate(burst(names), {'a': 3, 'b': 4})[0], 'manual')
        self.assertEqual(evaluate(burst(names), {'a': -1, 'b': 3, 'c': -1})[0], 'manual')

    def test_manual_winner_beats_ratings(self):
        result = burst(['a', 'b'], state='manualWinnerOverride')
        result['recommendedFileID'] = 'b'
        status, row = evaluate(result, {'a': 5}, {frozenset('ab'): 'b'})
        self.assertEqual((status, row['first'], row['topTwo']), ('manual', False, True))

    def test_interval(self):
        low, high = interval(8, 10)
        self.assertAlmostEqual(low, 0.490, places=3)
        self.assertAlmostEqual(high, 0.943, places=3)


class FolderTests(unittest.TestCase):
    def test_matches_encoded_url_and_prints_no_names(self):
        with tempfile.TemporaryDirectory() as folder:
            data = Path(folder)
            (data / 'BurstAnalysis').mkdir()
            (data / 'savedfiles.json').write_text(json.dumps([{
                'catalog': 'file:///Photos/%C3%98rn%20june/',
                'filerecords': [{'fileName': '1.ARW', 'rating': 4}, {'fileName': '2.ARW'},
                                {'fileName': 'same.ARW', 'rating': 5}]}]))
            files = [{'id': 'A', 'path': '/Photos/Ørn june/1.ARW'}, {'id': 'B', 'path': '/Photos/Ørn june/2.ARW'},
                     {'id': 'C', 'path': '/Photos/Ørn june/x/same.ARW'}, {'id': 'D', 'path': '/Photos/Ørn june/y/same.ARW'}]
            (data / 'BurstAnalysis/one.json').write_text(json.dumps({
                'catalogPath': '/Photos/Ørn june', 'files': files,
                'results': [burst(['A', 'B']), burst(['C', 'D'])]}))
            (data / 'BurstAnalysis/other.json').write_text(json.dumps({
                'catalogPath': '/Elsewhere', 'files': [], 'results': []}))
            (data / 'BurstAnalysis/broken.json').write_text('{')
            report = measure(data)
        self.assertEqual(report['burstCounts'], {'manual': 1, 'ambiguousNames': 1})
        self.assertEqual((report['unreadable'], report['snapshotsWithoutRatings']), (1, 1))
        self.assertEqual(report['manual']['high']['agreement'], 1)
        self.assertNotIn('Photos', json.dumps(report))


if __name__ == '__main__':
    unittest.main()
