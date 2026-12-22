"""Tests for tools/pdf_text_layer.py (right-to-left PDFs -> paragraphs). Run: python -m unittest discover tests -v"""
import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("rtl", Path(__file__).parent.parent / "tools" / "pdf_text_layer.py")
rtl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rtl)


class Paragraphs(unittest.TestCase):
    def test_short_line_without_full_stop_is_heading(self):
        self.assertEqual(rtl.to_paragraphs([["מבוא", "משפט ראשון ארוך מספיק כדי להיות פסקה של ממש בתוך המאמר הזה."]]),
                         ["## מבוא", "משפט ראשון ארוך מספיק כדי להיות פסקה של ממש בתוך המאמר הזה."])

    def test_page_number_dropped(self):
        self.assertEqual(rtl.to_paragraphs([["פסקה שלמה שמסתיימת בנקודה כמו שצריך.", "3"]]),
                         ["פסקה שלמה שמסתיימת בנקודה כמו שצריך."])

    def test_paragraph_cut_by_page_turn_is_joined(self):
        cut = "תחילת פסקה ארוכה שנחתכת בסוף העמוד באמצע המשפט ולכן היא לא מסתיימת"   # a full line or more
        pages = [[cut], ["בעמוד הבא ומסתיימת כאן."]]
        self.assertEqual(rtl.to_paragraphs(pages), [cut + " בעמוד הבא ומסתיימת כאן."])

    def test_short_last_block_on_page_is_a_heading(self):
        # a heading at the foot of a page, its text on the next page; seven words or fewer is read as a heading
        pages = [["פסקה שלמה שמסתיימת בנקודה כמו שצריך.", "התנהגות השירותים החברתיים"], ["הטקסט של הסעיף מתחיל כאן ומסתיים."]]
        self.assertEqual(rtl.to_paragraphs(pages)[1], "## התנהגות השירותים החברתיים")

    def test_direction_marks_removed(self):
        self.assertEqual(rtl.clean_block("(‎Silver, 1995‏)\n  שורה"), "(Silver, 1995) שורה")

    def test_page_ranges(self):
        self.assertEqual(rtl.parse_pages("1-3,5", 10), [1, 2, 3, 5])
        self.assertEqual(rtl.parse_pages(None, 3), [1, 2, 3])


if __name__ == "__main__":
    unittest.main()
