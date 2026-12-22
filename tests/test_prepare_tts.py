"""Tests for tools/prepare_tts.py. Run: python -m unittest discover tests -v"""
import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("p", Path(__file__).parent.parent / "tools" / "prepare_tts.py")
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)


def prep(t, table=(), ok=frozenset()):
    return p.prepare(t, list(table), set(ok)).strip()


class Prepare(unittest.TestCase):
    def test_markup_removed(self):
        self.assertEqual(prep("[P3|V] {A+tow-truck} Picture a tow truck. {A=tow-truck} Same idea."), "Picture a tow truck. Same idea.")

    def test_heading_becomes_plain_line(self):
        self.assertEqual(prep("## Adoption\n[P1|S] Text here."), "Adoption.\nText here.")

    def test_acronyms_spelled(self):
        self.assertEqual(prep("The NSPCC and SGOs."), "The N S P C C and S G Os.")

    def test_acronym_exception(self):
        self.assertEqual(prep("The NASA team.", ok={"nasa"}), "The NASA team.")

    def test_money(self):
        self.assertEqual(prep("It was £2.14 per hour."), "It was two pounds fourteen pence per hour.")
        self.assertEqual(prep("about £2.5bn"), "about two point five billion pounds")
        self.assertEqual(prep("£650,000 a year"), "six hundred fifty thousand pounds a year")

    def test_percent_decade_range_year(self):
        self.assertEqual(prep("70 per cent"), "seventy percent")
        self.assertEqual(prep("since the 1980s"), "since the nineteen eighties")
        self.assertEqual(prep("3-4 million carers"), "three to four million carers")
        self.assertEqual(prep("in 1993"), "in nineteen ninety three")

    def test_no_digits_left(self):
        self.assertNotRegex(prep("In 2010, 65,000 children (1.6 per cent) in 12 homes."), r"\d")

    def test_pronunciation_table(self):
        self.assertEqual(prep("Cafcass reports.", table=[("Cafcass", "Caf-cass")]), "Caf-cass reports.")


if __name__ == "__main__":
    unittest.main()
