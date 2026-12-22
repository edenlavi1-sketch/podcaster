"""Tests for tools/import_text.py. Run: python -m unittest discover tests -v"""
import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("i", Path(__file__).parent.parent / "tools" / "import_text.py")
i = importlib.util.module_from_spec(spec)
spec.loader.exec_module(i)


class ToParagraphs(unittest.TestCase):
    def test_trailing_comma_joins_next_line(self):
        self.assertEqual(i.to_paragraphs(["First,", "second line.", "Third."]),
                         [("First, second line.", 1), ("Third.", 1)])

    def test_blank_line_starts_new_part(self):
        self.assertEqual(i.to_paragraphs(["A.", "", "B.", "", "", "C."]), [("A.", 1), ("B.", 2), ("C.", 3)])

    def test_leading_and_repeated_blanks_ignored(self):
        self.assertEqual(i.to_paragraphs(["", "", "A."]), [("A.", 1)])

    def test_heading_names_the_section_and_is_not_a_paragraph(self):
        self.assertEqual(i.to_paragraphs(["## One", "A.", "", "B.", "## Two", "C."]), [("A.", "One"), ("B.", "One"), ("C.", "Two")])

    def test_hebrew_lines(self):
        self.assertEqual(len(i.to_paragraphs(["אני אתחיל,", "לפני כמה שנים.", "", "שורה אחרת."])), 2)


if __name__ == "__main__":
    unittest.main()
