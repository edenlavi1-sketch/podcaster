"""Tests for the analogy rules in tools/lint_script.py. Run: python -m unittest discover tests -v"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

LINT = str(Path(__file__).parent.parent / "tools" / "lint_script.py")


def lint(text: str, *extra: str) -> tuple[int, str]:
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "s.txt"
        f.write_text(text, encoding="utf-8")
        p = subprocess.run([sys.executable, LINT, str(f), *extra], capture_output=True, text=True)
        return p.returncode, p.stdout


class AnalogyRules(unittest.TestCase):
    def test_simple_with_analogy_fails(self):
        rc, out = lint("[P1|S] Social work is not a universal service. {A+tow-truck} It is like a tow truck.")
        self.assertEqual(rc, 1)
        self.assertIn("simple idea", out)

    def test_simple_plain_ok(self):
        rc, _ = lint("[P1|S] Social work is not a universal service, unlike medicine or teaching.")
        self.assertEqual(rc, 0)

    def test_complex_idea_first_then_analogy_ok(self):
        rc, _ = lint("[P1|C] Client states are weaker nations in debt to stronger ones, so the word carries an unflattering "
                     "association. {A+tow-truck} Think of a tow truck that nobody wants to call. Being called a client is like that: an unwanted label.")
        self.assertEqual(rc, 0)

    def test_complex_without_any_analogy_fails(self):
        rc, out = lint("[P1|C] Client states are weaker nations in debt to stronger ones, so the word carries an unflattering association.")
        self.assertEqual(rc, 1)
        self.assertIn("needs ONE analogy", out)

    def test_complex_analogy_before_idea_fails(self):
        rc, out = lint("[P1|C] {A+tow-truck} Think of a tow truck. Social work arrives when things go wrong in a family.")
        self.assertEqual(rc, 1)
        self.assertIn("BEFORE", out)

    def test_very_complex_needs_analogy_first_and_recall(self):
        good = ("[P1|V] {A+tow-truck} Picture a tow truck that only comes when you are stuck on the roadside. "
                "Nobody calls it for a pleasant drive. {A=tow-truck} In the same way, social work is a service people "
                "meet only when something has already gone wrong, and many people never meet it at all.")
        self.assertEqual(lint(good)[0], 0)
        self.assertEqual(lint("[P1|V] Social work is a service people meet only when something has gone wrong.")[0], 1)
        no_recall = "[P1|V] {A+tow-truck} Picture a tow truck. It only comes when you are stuck. So social work is rarely met."
        self.assertEqual(lint(no_recall)[0], 1)

    def test_sentence_over_35_words_fails(self):
        long_s = " ".join(["word"] * 40) + "."
        rc, out = lint(f"[P1|S] {long_s}")
        self.assertEqual(rc, 1)
        self.assertIn("too long to follow by ear", out)

    def test_reuse_requires_earlier_introduction(self):
        rc, out = lint("[P1|C] Social work is a service for people in trouble. {A=tow-truck} Like the tow truck.")
        self.assertEqual(rc, 1)
        self.assertIn("never introduced", out)

    def test_reuse_after_introduction_ok(self):
        rc, _ = lint("[P1|C] Social work is a service for people in trouble, not everyone. {A+tow-truck} Like a tow truck, social work is the thing you call when something has broken.\n"
                     "[P2|C] Foster care is a temporary arrangement while longer plans are made for the child. "
                     "{A=tow-truck} Same idea: help arrives for a specific breakdown.")
        self.assertEqual(rc, 0)

    def test_second_introduction_of_same_id_fails(self):
        rc, out = lint("[P1|C] Social work serves people in trouble and it is not a universal service at all. {A+tow-truck} Tow truck.\n"
                       "[P2|C] Foster care is temporary while permanent plans are made for the child in question. {A+tow-truck} Again.")
        self.assertEqual(rc, 1)


class AnalogyTieBack(unittest.TestCase):
    IDEA = "Prevention work is stretched, and dramatic cases drain the money that quiet prevention work needs. "

    def test_analogy_without_a_stated_mapping_fails(self):
        rc, out = lint("[P1|C] " + self.IDEA + "{A+fire} Picture a town that spends its whole budget on fire engines after one big fire.")
        self.assertEqual(rc, 1)
        self.assertIn("not tied back", out)

    def test_analogy_with_a_stated_mapping_passes(self):
        rc, out = lint("[P1|C] " + self.IDEA + "{A+fire} Picture a town that spends its whole budget on fire engines after one big fire. "
                       "The big fire is the headline case, and the smoke alarms are the quiet prevention work.")
        self.assertEqual(rc, 0, out)

    def test_mapping_by_reusing_the_ideas_own_words_passes(self):
        rc, out = lint("[P1|C] Restorative justice focuses on repairing harm rather than punishment for offenders. "
                       "{A+window} If a child breaks a window, punishment is being grounded. "
                       "Restorative justice is facing the neighbour and helping to mend it.")
        self.assertEqual(rc, 0, out)


class Voice(unittest.TestCase):
    COLD = "[P1|S] " + " ".join(["The author does not claim that this administrative organisation remains universally acceptable; "
                                "institutional associations are not considered favourable."] * 12)
    WARM = "[P1|S] " + " ".join(["It's rare, isn't it? We don't often meet one, so let's look at why. People just don't need it much."] * 14)

    def test_cold_text_fails_the_voice_check(self):
        rc, out = lint(self.COLD, "--voice", "study")
        self.assertEqual(rc, 1)
        self.assertIn("VOICE", out)
        self.assertIn("contractions", out)

    def test_warm_text_passes_the_voice_check(self):
        rc, out = lint(self.WARM, "--voice", "study")
        self.assertEqual(rc, 0, out)

    def test_voice_check_is_opt_in(self):
        self.assertEqual(lint(self.COLD)[0], 0)

    def test_short_text_is_not_judged(self):
        self.assertEqual(lint("[P1|S] The author does not say so.", "--voice", "study")[0], 0)


if __name__ == "__main__":
    unittest.main()
