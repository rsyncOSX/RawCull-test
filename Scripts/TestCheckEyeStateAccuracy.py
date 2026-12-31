import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import CheckEyeStateAccuracy as checker

SHEET_HEADER = "file,face,eye,aperture,width_px,yaw,predicted,reason,face_aperture,face_model,face_state,label\n"
LABEL_HEADER = "file,face,eye,aperture,width_px,yaw,predicted,reason,label\n"


def write(text):
    handle = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False)
    handle.write(text)
    handle.close()
    return Path(handle.name)


LABELS = write(LABEL_HEADER
               + "a.ARW,0,left,0.3,20,,open,,closed\n"
               + "a.ARW,0,right,0.3,20,,open,,closed\n"
               + "b.ARW,0,left,0.3,20,,open,,open\n"
               + "b.ARW,0,right,0.3,20,,open,,\n")


def sheet(a_model="closed", a_final="closed", b_model="open", b_final="open", files=("a", "b")):
    rows = {
        "a": f"a.ARW,0,left,0.3,20,,open,,open,{a_model},{a_final},\na.ARW,0,right,0.3,20,,open,,open,{a_model},{a_final},\n",
        "b": f"b.ARW,0,left,0.3,20,,open,,open,{b_model},{b_final},\nb.ARW,0,right,0.3,20,,open,,open,{b_model},{b_final},\n",
    }
    return write(SHEET_HEADER + "".join(rows[name] for name in files))


class CheckEyeStateAccuracyTests(unittest.TestCase):
    def run_check(self, path, **floors):
        return checker.check(path, LABELS, floors.get("min_closed_caught", 1), floors.get("max_open_closed", 0))

    def test_passes_when_floors_are_met(self):
        code, lines = self.run_check(sheet())
        self.assertEqual(code, 0, lines)
        self.assertTrue(lines[-1].startswith("PASS: 1 closed faces caught"))

    def test_fails_when_an_open_face_is_called_closed(self):
        code, lines = self.run_check(sheet(b_model="closed", b_final="closed"))
        self.assertEqual(code, 1)
        self.assertIn("open faces called closed 1 > 0", lines[-1])

    def test_fails_when_too_few_closed_faces_are_caught(self):
        code, lines = self.run_check(sheet(a_model="open", a_final="open"))
        self.assertEqual(code, 1)
        self.assertIn("closed faces caught 0 < 1", lines[-1])

    def test_refuses_a_run_on_another_catalog(self):
        other = write(SHEET_HEADER + "c.ARW,0,left,0.3,20,,open,,open,open,open,\n")
        code, lines = self.run_check(other)
        self.assertEqual(code, 2)
        self.assertIn("None of the labeled photos", lines[-1])

    def test_uses_the_labeled_photos_that_are_there(self):
        facts = {}
        code, lines = checker.check(sheet(files=("b",)), LABELS, None, 0, facts)
        self.assertEqual(code, 0, lines)
        self.assertEqual(facts, {"photos": 1, "photos_labeled": 2, "closed": 0, "closed_caught": 0, "open": 1, "open_called_closed": 0})

    def test_full_catalog_keeps_the_full_floor(self):
        code, lines = checker.check(sheet(), LABELS, None, 0)
        self.assertEqual(code, 1)
        self.assertIn(f"closed faces caught 1 < {checker.ALL_CAUGHT}", lines[-1])

    def test_refuses_a_labeled_photo_with_missing_faces(self):
        labels = write(LABELS.read_text() + "b.ARW,1,left,0.3,20,,open,,open\n")
        code, lines = checker.check(sheet(), labels, 1, 0)
        self.assertEqual(code, 2)
        self.assertIn("not in this run", lines[-1])

    def test_refuses_a_run_without_model_answers(self):
        code, lines = self.run_check(sheet(a_model="", b_model=""))
        self.assertEqual(code, 2)
        self.assertIn("No model answers", lines[-1])

    def test_refuses_an_old_sheet(self):
        code, _ = self.run_check(write(LABEL_HEADER + "a.ARW,0,left,0.3,20,,open,,\n"))
        self.assertEqual(code, 2)

    def test_main_prints_the_table(self):
        with redirect_stdout(io.StringIO()) as output:
            code = checker.main([str(sheet()), "--labels", str(LABELS), "--min-closed-caught", "1"])
        self.assertEqual(code, 0)
        self.assertIn("Final", output.getvalue())


if __name__ == "__main__":
    unittest.main()
