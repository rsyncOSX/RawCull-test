import io
import json
from contextlib import redirect_stdout
from pathlib import Path
import tempfile
import unittest

import CheckSoftFrames as checker


def saved(name, tag, head='', rule=''):
    return {'file': name, 'tag': tag, 'head_score': head, 'head_rule': rule}


SAVED = [saved('soft.ARW', 'soft', '0.0200', 'possibly soft'), saved('empty.ARW', 'soft', '', 'no subject'),
         saved('good.ARW', 'in focus', '0.1000'), saved('elsewhere.ARW', 'soft', '0.0100', 'possibly soft')]


def report(heads=None, no_subject=('empty.ARW',), scores=('soft.ARW', 'empty.ARW', 'good.ARW'), bursts=(), complete=True):
    heads = {'soft.ARW': 0.02, 'good.ARW': 0.1} if heads is None else heads
    return {'complete': complete, 'folders': [{'path': '/x', 'scores': dict.fromkeys(scores, 1.0), 'heads': heads,
                                               'noSubject': list(no_subject), 'bursts': list(bursts)}]}


class CheckSoftFramesTests(unittest.TestCase):
    def test_same_measurements_pass(self):
        code, lines, facts = checker.check(report(), SAVED, 0.02)
        self.assertEqual(code, 0, lines)
        self.assertEqual((facts['photos'], facts['soft'], facts['soft_found'], facts['soft_no_subject'], facts['in_focus_marked']),
                         (3, 2, 2, 1, 0))

    def test_small_change_passes_and_large_change_fails(self):
        self.assertEqual(checker.check(report({'soft.ARW': 0.0203, 'good.ARW': 0.1}), SAVED, 0.02)[0], 0)
        code, lines, _ = checker.check(report({'soft.ARW': 0.03, 'good.ARW': 0.1}), SAVED, 0.02)
        self.assertEqual(code, 1)
        self.assertIn('soft.ARW (0.0200 then, 0.0300 now)', lines[-1])

    def test_lost_head_and_lost_soft_frame_fail(self):
        code, lines, _ = checker.check(report({'good.ARW': 0.1}), SAVED, 0.02)
        self.assertEqual(code, 1)
        self.assertIn('no head now', lines[-1])
        self.assertIn('soft frames found 1 < 2', lines[-1])

    def test_marked_good_frame_fails(self):
        code, lines, _ = checker.check(report({'soft.ARW': 0.02, 'good.ARW': 0.01}), SAVED, 0.02)
        self.assertEqual(code, 1)
        self.assertIn('in-focus frames marked soft 1 > 0', lines[-1])

    def test_known_soft_photo_must_be_labeled(self):
        extra = ('soft.ARW', 'empty.ARW', 'good.ARW', 'blurred.ARW')
        code, lines, facts = checker.check(report(scores=extra), SAVED, 0.02, ['blurred.ARW'])
        self.assertEqual(code, 1)
        self.assertIn('known soft photos without a label: blurred.ARW', lines[-1])
        self.assertEqual((facts['soft'], facts['soft_found']), (3, 2))
        found = report({'soft.ARW': 0.02, 'good.ARW': 0.1, 'blurred.ARW': 0.01}, scores=extra)
        self.assertEqual(checker.check(found, SAVED, 0.02, ['blurred.ARW'])[0], 0)

    def test_known_soft_photo_missing_from_the_run_fails(self):
        self.assertEqual(checker.check(report(), SAVED, 0.02, ['gone.ARW'])[0], 1)

    def test_incomplete_or_unrelated_run_cannot_be_checked(self):
        self.assertEqual(checker.check(report(complete=False), SAVED, 0.02)[0], 2)
        self.assertEqual(checker.check(report({}, (), ('other.ARW',)), SAVED, 0.02)[0], 2)

    def test_main_reads_the_saved_tags_and_writes_counts(self):
        with tempfile.TemporaryDirectory() as temporary:
            rankings, counts = Path(temporary) / 'rankings.json', Path(temporary) / 'counts.json'
            rankings.write_text(json.dumps(report({'_DSC4599.ARW': 0.1533}, (), ('_DSC4599.ARW',))))
            with redirect_stdout(io.StringIO()):
                self.assertEqual(checker.main([str(rankings), '--json', str(counts)]), 0)
            self.assertEqual(json.loads(counts.read_text())['tagged_photos_saved'], 112)


if __name__ == '__main__':
    unittest.main()
