import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from EvaluatePeopleRanking import closed_last, evaluate_burst, match_faces, relative_minimum

# The same fixtures as RawCull's PeopleRankingPreviewTests, so the script and the app agree.
LEFT = [0.1, 0.3, 0.2, 0.25]
RIGHT = [0.6, 0.3, 0.2, 0.25]
DRIFTED = [0.63, 0.31, 0.2, 0.25]
ELSEWHERE = [0.35, 0.6, 0.2, 0.25]


def face(bounds, detail, **extra):
    return dict(bounds=bounds, local_detail=detail, **extra)


def burst(frames, keepers=("b",)):
    return dict(id="burst", acceptable_keepers=list(keepers), frames=[
        dict(id=frame_id, evidence_descriptor="preview-1600", faces=faces)
        for frame_id, faces in zip("abc", frames)])


class MatchingTests(unittest.TestCase):
    def test_faces_are_matched_frame_to_frame_by_overlap(self):
        self.assertEqual(match_faces([[LEFT, RIGHT], [DRIFTED, LEFT]]), ([[0, 1], [1, 0]], None))
        self.assertEqual(match_faces([[LEFT, RIGHT], [LEFT]]), (None, 1))
        self.assertEqual(match_faces([[LEFT, RIGHT], [LEFT, RIGHT], [LEFT, ELSEWHERE]]), (None, 2))
        self.assertEqual(match_faces([[LEFT], [RIGHT]]), ([[0, 0]], None))
        self.assertEqual(match_faces([[], []]), (None, 0))

    def test_a_group_frame_scores_by_its_weakest_face(self):
        self.assertEqual(relative_minimum([[0.1, 1, 0.5]]), [0.1, 1, 0.5])
        self.assertEqual(relative_minimum([[0.8, 1], [0.5, 0.25]]), [0.8, 0.5])

    def test_closed_eye_frames_move_last_unless_all_or_none_are_closed(self):
        self.assertEqual(closed_last([0, 1, 2], ["closed", "open", None]), [1, 2, 0])
        self.assertEqual(closed_last([0, 1], ["closed", "closed"]), [0, 1])
        self.assertEqual(closed_last([0, 1], ["open", "unknown"]), [0, 1])


class AutomaticGroupTests(unittest.TestCase):
    def test_ranks_a_two_face_burst_like_the_app(self):
        soft_right = evaluate_burst(burst([[face(LEFT, 0.8), face(RIGHT, 0.5)],
                                           [face(RIGHT, 0.1), face(LEFT, 1)]]), group=True)
        self.assertEqual((soft_right["reason"], soft_right["candidate_order"]), ("compared", ["a", "b"]))
        self.assertEqual(soft_right["association"], "automatic")
        both_sharper = evaluate_burst(burst([[face(LEFT, 0.2), face(RIGHT, 0.5)],
                                             [face(RIGHT, 0.6), face(LEFT, 1)]]), group=True)
        self.assertEqual(both_sharper["candidate_order"], ["b", "a"])
        self.assertTrue(both_sharper["candidate_hit"])

    def test_stops_where_the_app_stops(self):
        cases = {
            "face_count_differs": [[face(LEFT, 1), face(RIGHT, 1)], [face(LEFT, 1)]],
            "faces_unmatched": [[face(LEFT, 1), face(RIGHT, 1)], [face(LEFT, 1), face(ELSEWHERE, 1)]],
            "face_sizes_differ": [[face(LEFT, 1)], [face([0.1, 0.3, 0.4, 0.25], 1)]],
            "missing_or_invalid_detail": [[face(LEFT, 1)], [face(LEFT, 0)]],
            "no_face": [[face(LEFT, 1)], []],
        }
        for reason, frames in cases.items():
            with self.subTest(reason):
                result = evaluate_burst(burst(frames), group=True)
                self.assertEqual((result["reason"], result["candidate_order"]), (reason, ["a", "b"]))

    def test_any_closed_face_moves_the_frame_last(self):
        result = evaluate_burst(burst([
            [face(LEFT, 1, eye_state="open"), face(RIGHT, 1, eye_state="closed")],
            [face(LEFT, 0.9, eye_state="open"), face(RIGHT, 0.9, eye_state="open")],
        ]), group=True)
        self.assertEqual(result["candidate_order"], ["b", "a"])
        self.assertEqual(result["closed_eye_frames_moved"], 1)

    def test_reports_whether_matching_agrees_with_labelled_tracks(self):
        right = evaluate_burst(burst([[face(LEFT, 1, track="ann"), face(RIGHT, 1, track="bo")],
                                      [face(DRIFTED, 1, track="bo"), face(LEFT, 1, track="ann")]]), group=True)
        self.assertTrue(right["association_matches_labels"])
        wrong = evaluate_burst(burst([[face(LEFT, 1, track="ann"), face(RIGHT, 1, track="bo")],
                                      [face(DRIFTED, 1, track="ann"), face(LEFT, 1, track="bo")]]), group=True)
        self.assertFalse(wrong["association_matches_labels"])


class ManualGroupTests(unittest.TestCase):
    def test_labelled_face_details_still_work(self):
        result = evaluate_burst(dict(
            id="manual", acceptable_keepers=["b"], verified_group_human_cohort=True,
            relevant_human_face_ids=["ann", "bo"], frames=[
                dict(id="a", evidence_descriptor="p", face_details=dict(ann=0.2, bo=0.5)),
                dict(id="b", evidence_descriptor="p", face_details=dict(ann=1, bo=0.6))]), group=True)
        self.assertEqual((result["reason"], result["association"], result["candidate_order"]),
                         ("compared", "manual", ["b", "a"]))


class CommandLineTests(unittest.TestCase):
    def test_summary_counts_association_checks(self):
        with tempfile.TemporaryDirectory() as directory:
            manifest = Path(directory) / "manifest.json"
            manifest.write_text(json.dumps([burst([[face(LEFT, 0.2, track="ann")], [face(LEFT, 1, track="ann")]])]))
            output = subprocess.run([sys.executable, str(Path(__file__).with_name("EvaluatePeopleRanking.py")),
                                     str(manifest), "--group"], check=True, capture_output=True, text=True).stdout
        summary = json.loads(output)
        self.assertEqual((summary["policy_version"], summary["mode"], summary["compared_count"]), (2, "group", 1))
        self.assertEqual((summary["association_checked"], summary["association_mismatches"]), (1, 0))
        self.assertEqual(summary["candidate_hits"], 1)


if __name__ == "__main__":
    unittest.main()
