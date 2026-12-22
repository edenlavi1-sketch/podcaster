"""Regression tests for tools/validate_script.py. Run:  python -m unittest discover tests -v

Every case comes from a real problem found while checking the Doel (2012) scripts.
"""
import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("v", Path(__file__).parent.parent / "tools" / "validate_script.py")
v = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v)
miss = v.check_numbers


class Numbers(unittest.TestCase):
    def test_range_spoken_as_decimal_is_an_error(self):
        # the real error: "3-4 million" became "three point four million"
        self.assertTrue(miss("About 3-4 million carers are women", "About three point four million carers are women"))

    def test_range_ok(self):
        self.assertEqual(miss("About 3-4 million carers", "about three to four million carers"), [])

    def test_range_thousands_shared_unit(self):
        self.assertEqual(miss("between 10,000-20,000 children", "ten to twenty thousand children"), [])

    def test_range_plain(self):
        self.assertEqual(miss("social workers: 10-15", "about ten to fifteen"), [])

    def test_range_missing_end(self):
        self.assertTrue(miss("social workers: 10-15", "about ten"))

    def test_decade(self):
        self.assertEqual(miss("Since the 1980s policy", "since the nineteen eighties policy"), [])
        self.assertEqual(miss("Since the 1980s policy", "since the nineteen-eighties policy"), [])
        self.assertTrue(miss("Since the 1980s policy", "since a while policy"))

    def test_money_decimal(self):
        self.assertEqual(miss("it at £2.14 per hour", "two pounds fourteen an hour"), [])
        self.assertTrue(miss("it at £2.14 per hour", "a few pounds an hour"))

    def test_money_billions(self):
        self.assertEqual(miss("about £2.5bn", "about two and a half billion pounds"), [])
        self.assertEqual(miss("about £2.5bn", "about two point five billion pounds"), [])
        self.assertTrue(miss("about £2.5bn", "about two and a half pounds"))  # unit dropped

    def test_digit_form_with_unit_kept_as_written(self):
        # the speech step turns "£1.6bn" into words, so the script may keep the digits
        self.assertEqual(miss("costs an estimated £1.6bn a year", "costs an estimated £1.6bn a year"), [])
        self.assertTrue(miss("costs an estimated £1.6bn a year", "costs an estimated £1.6 a year"))

    def test_big_amount_and_dollar_unit(self):
        self.assertEqual(miss("£650,000 ($1m) a year", "six hundred and fifty thousand pounds, about one million dollars"), [])

    def test_percent_and_years(self):
        self.assertEqual(miss("fell from 3,700 in 2006 to 3,200 in 2010, 15 per cent",
                              "from three thousand seven hundred in two thousand six to three thousand two hundred in twenty ten, fifteen percent"), [])

    def test_citations_and_cross_references_ignored(self):
        self.assertEqual(miss("a reminder (the Guardian, 27/11/10: 23). See Chapter 4 and page 78.", "a reminder"), [])

    def test_ocr_dropped_digit_flagged_in_source(self):
        self.assertTrue(v.source_format_warnings("from 2,700 in 2009 to 2,30 in 2010"))
        self.assertFalse(v.source_format_warnings("from 2,700 in 2009 to 2,300 in 2010"))


class Structure(unittest.TestCase):
    def test_tags_and_levels(self):
        secs, levels, order = v.sections("[P1|S] one. [P2|V] two {A+tow} x. [P3] three.")
        self.assertEqual(order, [1, 2, 3])
        self.assertEqual(levels, {1: "S", 2: "V"})

    def test_legacy_paragraph_markers(self):
        _, _, order = v.sections("Paragraph 1. a Paragraph 2. b")
        self.assertEqual(order, [1, 2])

    def test_united_kingdom_may_be_uk(self):
        self.assertTrue(v.spoken_has_name("Kingdom", "notably the UK, people"))
        self.assertFalse(v.spoken_has_name("Kingdom", "notably Britain, people"))

    def test_acronym_spoken_spaced(self):
        self.assertTrue(v.spoken_has_name("NSPCC", "the N S P C C said"))


if __name__ == "__main__":
    unittest.main()
