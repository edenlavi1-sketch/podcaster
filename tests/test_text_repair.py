"""Tests for tools/text_repair.py: the optional OCR / text-layer repairs. Run: python -m unittest discover tests -v"""
import importlib.util
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("text_repair", Path(__file__).parent.parent / "tools" / "text_repair.py")
T = importlib.util.module_from_spec(spec)
spec.loader.exec_module(T)


class Generic(unittest.TestCase):
    def test_browser_lines(self):
        for s in ["Firefox https://kotar-cet-ac-il.eul .proxy.openathens.net/KotarApp/Viewer/Popu...",
                  "## 1 of 10 2026-12-20, 12:47", "5 10 2026-12-20, 12:47", "https://example.org/a/b"]:
            self.assertTrue(T.is_browser_line(s), s)
        for s in ["בשנת 2012, כל ילד שלישי הוא עני", "See https://example.org for the full report of the committee and more"]:
            self.assertFalse(T.is_browser_line(s), s)

    def test_junk_headings(self):
        lines, log = T.drop_junk_headings(["## i\\-\"t-f'", "## 164 ~T-f'", "## 1. מבוא", "## BALANCING PROBLEMS ----- ----", "text"])
        self.assertEqual(lines, ["## 1. מבוא", "## BALANCING PROBLEMS", "text"])
        self.assertEqual(len(log), 3)

    def test_merge_caps_headings(self):
        lines, _ = T.merge_headings(["## THE SOCIAL WORKER'S ROLE", "## IN PROBLEM PREVENTION", "## Prevention at Home"])
        self.assertEqual(lines, ["## THE SOCIAL WORKER'S ROLE IN PROBLEM PREVENTION", "## Prevention at Home"])

    def test_join_unended(self):
        lines, _ = T.join_unended(["דמות בולטת היה סול אלינסקי, עובד", "קהילתי מיתולוגי.", "* עוצמה", "## כותרת", "סוף."])
        self.assertEqual(lines[0], "דמות בולטת היה סול אלינסקי, עובד קהילתי מיתולוגי.")
        self.assertEqual(lines[1:], ["* עוצמה", "## כותרת", "סוף."])

    def test_hebrew_paragraph_ending_in_a_citation_is_ended(self):
        he = "מילה " * 30
        lines, _ = T.join_unended([he + "המצב הלא-רצוי )1997 (Parsons et al.,", "עובדים סוציאליים רבים."])
        self.assertEqual(len(lines), 2)
        lines, _ = T.join_unended([he + "אתגרים נוספים הם Mind", "תשתית אקטיביסטית."])      # a misread word, no year
        self.assertEqual(len(lines), 1)

    def test_pull_quote(self):
        body = "It is evident that the social worker seeking to help clients solve the problems must possess substantial knowledge."
        lines, log = T.drop_pull_quotes([
            'A perspective determines how the worker will approach understanding and " ... the social worker seeking to help '
            'clients solve the problems must possess substantial knovvledge." assessing a client\'s issues.', body])
        self.assertEqual(lines[0], "A perspective determines how the worker will approach understanding and assessing a client's issues.")
        self.assertEqual(len(log), 1)
        kept, _ = T.drop_pull_quotes(['He said "this is a quotation of eight or more words that is only here once".'])
        self.assertIn("only here once", kept[0])

    def test_maqaf(self):
        cases = {'תשנ"ו"1996': 'תשנ"ו-1996', 'שנות ה"70': "שנות ה-70", 'חוץ"ממסדיות': "חוץ-ממסדיות", 'יו"ר': 'יו"ר',
                 'עו"סים': 'עו"סים', 'ל"שינוי חברתי': 'ל"שינוי חברתי', 'והנס"קרפל': "והנס-קרפל"}
        for a, b in cases.items():
            self.assertEqual(T.hebrew_maqaf(a), b, a)

    def test_rtl_parens(self):
        self.assertEqual(T.rtl_parens("אבנר עמיאל (הד, 2002( בכנס"), "אבנר עמיאל (הד, 2002) בכנס")
        self.assertEqual(T.rtl_parens("(קאופמן, 2001א, 2001ב, 2001ג("), "(קאופמן, 2001א, 2001ב, 2001ג)")
        self.assertEqual(T.rtl_parens("a (b) 2002(c)"), "a (b) 2002(c)")        # no open bracket before: left alone

    def test_confusions_english(self):
        words = {"knowledge", "future", "range", "short", "shout", "the"}
        lines, log = T.fix_confusions(["knovvledge of the fuh1re in a rang& sho1t"], words)
        self.assertEqual(lines, ["knowledge of the future in a range sho1t"])      # sho1t: short AND shout -> left alone
        self.assertEqual(len(log), 3)

    def test_confusions_hebrew(self):
        text = ["העובדים הסוציאליים " * 6 + "העוברים מתארגנים", "השגת שינוי. שנת " * 1 + "שנת שנת שנת שנת", "בחלק כחלק כחלק כחלק כחלק"]
        lines, log = T.fix_confusions(text, set())
        self.assertIn("העובדים מתארגנים", lines[0])
        self.assertIn("השגת", lines[1])               # ה|שגת is not ה + שנת: the "prefix" was part of the root
        self.assertTrue(lines[2].startswith("בחלק"))  # a prefix letter swapped gives another real word: never

    def test_latin_review(self):
        rows = T.latin_in_hebrew(["ההיסטוריה של העבודה הסוציאלית בישראל ARID בניסיונות מוצלחים (Alinsky, 1971) של ארגון והפעלה"])
        self.assertEqual([r.split("\t")[1] for r in rows], ["ARID"])


class Fixes(unittest.TestCase):
    def test_rows(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "fixes.tsv"
            f.write_text("# comment\nSPLIT\tבחודש ינואר\nHEAD\t(ב) עבודה\nDROP\tטבלה מס. 1:\tבסיס שירותי\nDROP\tמקורות\t*\n"
                         "המשאכים\tהמשאבים\nלא קיים\tמשהו\n", encoding="utf-8")
            lines, log = T.repair(["(ב) עבודה סוציאלית בישראל בחודש ינואר פרצה", "טבלה מס. 1: השוואה", "## שורה", "בסיס שירותי",
                                   "חלוקת המשאכים.", "## מקורות", "איגוד (1991)."], set(), [f])
        self.assertEqual(lines, ["## (ב) עבודה סוציאלית בישראל", "בחודש ינואר פרצה", "חלוקת המשאבים."])
        self.assertTrue(any("NOT FOUND: לא קיים" in x for x in log))

    def test_shared_hebrew_list_is_quiet(self):
        lines, log = T.repair(["טקסט בלי שגיאות."], set(), [T.HEBREW_COMMON])
        self.assertFalse(any("NOT FOUND" in x for x in log))


if __name__ == "__main__":
    unittest.main()
