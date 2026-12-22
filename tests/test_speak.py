"""Tests for tools/speak.py (sentence splitting and packing; no model needed) and the chapter-wide term-order check in tools/flow.py.
Run: python -m unittest discover tests -v"""
import importlib.util
import tempfile
import unittest
from pathlib import Path

T = Path(__file__).parent.parent / "tools"


def load(name):
    spec = importlib.util.spec_from_file_location(name, T / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


S = load("speak")
F = load("flow")
count = len  # a stand-in phoneme counter: characters


class Sentences(unittest.TestCase):
    def test_splits_on_full_stop_question_and_exclamation(self):
        self.assertEqual(S.sentences("Why the brackets? Because it's a warning! It is."),
                         ["Why the brackets?", "Because it's a warning!", "It is."])

    def test_closing_quote_stays_with_its_sentence(self):
        self.assertEqual(S.sentences('Doel says terms have a "shelf-life." Then more.'),
                         ['Doel says terms have a "shelf-life."', "Then more."])

    def test_no_split_inside_a_sentence(self):
        self.assertEqual(S.sentences("It costs two point five billion pounds, roughly."), ["It costs two point five billion pounds, roughly."])


class Pack(unittest.TestCase):
    def test_whole_sentences_only_and_target_respected(self):
        sents = ["a" * 100 + ".", "b" * 100 + ".", "c" * 100 + "."]
        pieces = S.pack(sents, count, target=250, limit=500)
        self.assertEqual(pieces, [sents[0] + " " + sents[1], sents[2]])

    def test_short_sentences_are_joined(self):
        self.assertEqual(S.pack(["Right.", "Exactly.", "So."], count, target=250), ["Right. Exactly. So."])

    def test_overlong_sentence_is_cut_at_a_comma_near_the_middle(self):
        s = "x" * 300 + ", " + "y" * 300 + "."
        pieces = S.pack([s], count, target=250, limit=500)
        self.assertEqual(len(pieces), 2)
        self.assertTrue(pieces[0].endswith(","))
        self.assertTrue(all(len(p) <= 500 for p in pieces))

    def test_plan_keeps_paragraph_breaks_as_longer_silence(self):
        jobs = S.plan_text("One. Two.\n\nThree.", "af_heart", 1.0, count)
        self.assertEqual([j["text"] for j in jobs], ["One. Two.", "Three."])
        self.assertEqual(jobs[0]["after"], S.PARAGRAPH_GAP)
        self.assertEqual(jobs[-1]["after"], 0.0)


class TermOrder(unittest.TestCase):
    def test_term_heard_in_an_earlier_batch_is_flagged(self):
        bad, _ = F.term_order([(1, "[P1|S] Problems such as dementia bring people in."),
                               (2, "[P9|S] People with dementia {T:dementia}, a condition that affects memory, need care.")])
        self.assertEqual(len(bad), 1)
        self.assertIn("batch 1", bad[0])

    def test_explanation_itself_and_same_paragraph_preview_are_fine(self):
        bad, _ = F.term_order([(1, "[P1|S] Two goals, continuity of care and more. Continuity of care {T:continuity of care} means no gaps.")])
        self.assertEqual(bad, [])

    def test_term_explained_twice(self):
        bad, _ = F.term_order([(1, "[P1|S] Milieu therapy {T:milieu therapy}, using the setting."),
                               (2, "[P5|S] Milieu therapy {T:milieu therapy}, using the space.")])
        self.assertTrue(any("explained twice" in b for b in bad))

    def test_plural_is_found(self):
        self.assertTrue(F.term_pattern("health visitor").search("Health visitors see infants."))
        self.assertTrue(F.term_pattern("policy").search("two policies"))

    def test_previews_file_accepts_a_deliberate_mention(self):
        with tempfile.TemporaryDirectory() as d:
            w = Path(d)
            (w / "flow").mkdir()
            (w / "talk").mkdir()
            (w / "talk" / "01.txt").write_text("[P1|S] Topics: crisis intervention and more.\n", encoding="utf-8")
            (w / "talk" / "02.txt").write_text("[P5|S] Crisis intervention {T:crisis intervention} means fast help.\n", encoding="utf-8")
            self.assertEqual(F.cmd_check_terms(None, w), 1)
            (w / "flow" / "term_previews.txt").write_text("crisis intervention\topening list\n", encoding="utf-8")
            self.assertEqual(F.cmd_check_terms(None, w), 0)


if __name__ == "__main__":
    unittest.main()
