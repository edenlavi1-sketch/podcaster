"""Tests for tools/dialogue_to_engine.py. Run: python -m unittest discover tests -v"""
import importlib.util
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("dialogue_to_engine", Path(__file__).parent.parent / "tools" / "dialogue_to_engine.py")
D = importlib.util.module_from_spec(spec)
spec.loader.exec_module(D)

TEXT = """[B0]
A: Welcome. Two people learn to code.

[B1]
A: Part one. {T:intrinsic}Intrinsic means the activity itself is the reward.
B: Why does that matter?
A: Because 58 per cent said so.

[KEYS]
B: So, the key points.
A: Intrinsic carries people through.
"""


class Convert(unittest.TestCase):
    def setUp(self):
        self.turns = D.RD.parse_dialogue(TEXT)

    def test_vibevoice_one_line_per_turn(self):
        out = D.vibevoice(self.turns[:2])
        self.assertEqual(out, "Speaker 1: Welcome. Two people learn to code.\n"
                              "Speaker 1: Part one. {T:intrinsic}Intrinsic means the activity itself is the reward.\n")

    def test_moss_one_line_with_tags(self):
        self.assertEqual(D.moss(self.turns[1:3]), "[S1] Part one. {T:intrinsic}Intrinsic means the activity itself is the reward. "
                                                  "[S2] Why does that matter?\n")

    def test_select_sections_and_max_turns(self):
        self.assertEqual([s for s, *_ in D.select(self.turns, ["b1", "KEYS"])], [1, 1, 1, "KEYS", "KEYS"])
        self.assertEqual(len(D.select(self.turns, ["B1"], 2)), 2)
        self.assertEqual(len(D.select(self.turns, None, 3)), 3)
        with self.assertRaises(ValueError):
            D.select(self.turns, ["B9"])

    def test_prepared_drops_markers_and_spells_numbers(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = D.prepared(self.turns, Path(tmp))
        self.assertNotIn("{T:", p[1][2])
        self.assertNotIn("58", p[3][2])
        self.assertIn("fifty", p[3][2].lower())

    def test_write_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            (out / "stale.txt").write_text("old", encoding="utf-8")
            files = D.write(self.turns, "vibevoice", out, per_section=True)
            self.assertEqual([f.name for f in files], ["B00.txt", "B01.txt", "KEYS.txt"])
            self.assertFalse((out / "stale.txt").exists())
            self.assertEqual(len((out / "B01.txt").read_text(encoding="utf-8").splitlines()), 3)
            files = D.write(self.turns, "turns", out)
            self.assertEqual(files[0].name, "001_A.txt")
            rows = (out / "turns.tsv").read_text(encoding="utf-8").splitlines()
            self.assertEqual(rows[0], "file\tsection\tspeaker\twords")
            self.assertEqual(rows[3].split("\t")[:3], ["003_B.txt", "B1", "B"])
            self.assertEqual(len(list(out.glob("B*.txt"))), 0)
            files = D.write(self.turns, "moss", out)
            self.assertEqual([f.name for f in files], ["script.txt"])


if __name__ == "__main__":
    unittest.main()
