import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import EvaluateEyeState as evaluator

HEADER = "file,face,eye,aperture,width_px,yaw,predicted,reason,label\n"


def write(rows):
    handle = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False)
    handle.write(HEADER + "".join(rows))
    handle.close()
    return Path(handle.name)


class EvaluateEyeStateTests(unittest.TestCase):
    def test_confusion_counts_labels_against_predictions(self):
        path = write([
            "a.ARW,0,left,0.30,20,0.1,open,,open\n",
            "a.ARW,0,right,0.05,20,0.1,closed,,closed\n",
            "b.ARW,0,left,0.18,20,0.1,unknown,ambiguousAperture,closed\n",
            "b.ARW,0,right,0.25,20,0.1,open,,closed\n",
            "c.ARW,0,left,0.30,20,0.1,open,,\n",
            "c.ARW,0,right,0.30,20,0.1,open,,skip\n",
        ])
        _, labeled = evaluator.read_rows(path)
        self.assertEqual(len(labeled), 4)
        table = evaluator.confusion(labeled)
        self.assertEqual(table["open"], {"open": 1, "closed": 0, "unknown": 0})
        self.assertEqual(table["closed"], {"open": 1, "closed": 1, "unknown": 1})

    def test_best_cut_separates_labels_and_ignores_excluded_eyes(self):
        path = write([
            "a.ARW,0,left,0.05,20,0,closed,,closed\n",
            "a.ARW,0,right,0.10,20,0,closed,,closed\n",
            "b.ARW,0,left,0.24,20,0,open,,open\n",
            "b.ARW,0,right,0.30,20,0,open,,open\n",
            # A turned face with a misleading aperture must not move the cut.
            "c.ARW,0,left,0.40,20,0.9,unknown,faceTurned,closed\n",
        ])
        _, labeled = evaluator.read_rows(path)
        cut = evaluator.best_cut(labeled)
        self.assertAlmostEqual(cut["cut"], 0.17, places=6)
        self.assertEqual(cut["balanced_accuracy"], 1.0)

    def test_needs_both_labels_for_a_suggestion(self):
        _, labeled = evaluator.read_rows(write(["a.ARW,0,left,0.3,20,0,open,,open\n"]))
        self.assertIsNone(evaluator.best_cut(labeled))

    def test_unlabeled_sheet_exits_two(self):
        path = write(["a.ARW,0,left,0.3,20,0,open,,\n"])
        with redirect_stdout(io.StringIO()) as output:
            self.assertEqual(evaluator.main([str(path)]), 2)
        self.assertIn("No labels yet", output.getvalue())

    def test_face_tables_compare_each_method_per_face(self):
        handle = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False)
        handle.write("file,face,eye,aperture,width_px,yaw,predicted,reason,face_aperture,face_model,face_state,label\n"
                     # Closed face the aperture reads open and the model catches.
                     "a.ARW,0,left,0.30,20,0,open,,open,closed,closed,closed\n"
                     "a.ARW,0,right,0.28,20,0,open,,open,closed,closed,\n"
                     # Open face, no model answer.
                     "b.ARW,0,left,0.30,20,0,open,,open,,open,open\n"
                     "b.ARW,0,right,0.30,20,0,open,,open,,open,open\n"
                     # Unlabeled face is skipped.
                     "c.ARW,0,left,0.05,20,0,closed,,closed,closed,closed,\n")
        handle.close()
        rows, _ = evaluator.read_rows(handle.name)
        tables = evaluator.face_tables(rows)
        self.assertEqual(tables["Aperture"]["closed"], {"open": 1, "closed": 0, "unknown": 0})
        self.assertEqual(tables["Model"]["closed"], {"open": 0, "closed": 1, "unknown": 0})
        self.assertEqual(tables["Model"]["open"], {"open": 0, "closed": 0, "unknown": 1})
        self.assertEqual(tables["Final"]["open"], {"open": 1, "closed": 0, "unknown": 0})
        with redirect_stdout(io.StringIO()) as output:
            evaluator.main([handle.name])
        self.assertIn("Per face", output.getvalue())

    def test_old_sheets_have_no_face_tables(self):
        rows, _ = evaluator.read_rows(write(["a.ARW,0,left,0.3,20,0,open,,open\n"]))
        self.assertEqual(evaluator.face_tables(rows), {})

    def test_report_prints_table_and_suggestion(self):
        path = write([
            "a.ARW,0,left,0.05,20,0,closed,,closed\n",
            "b.ARW,0,left,0.30,20,0,open,,Open\n",
        ])
        with redirect_stdout(io.StringIO()) as output:
            self.assertEqual(evaluator.main([str(path)]), 0)
        text = output.getvalue()
        self.assertIn("Decided: 2 of 2 labeled eyes; correct: 2 of 2", text)
        self.assertIn("Best single cut: closed below 0.175", text)


if __name__ == "__main__":
    unittest.main()
