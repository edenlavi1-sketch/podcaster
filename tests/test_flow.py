"""Tests for tools/flow.py. Run: python -m unittest discover tests -v"""
import importlib.util
import json
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path

spec = importlib.util.spec_from_file_location("flow", Path(__file__).parent.parent / "tools" / "flow.py")
f = importlib.util.module_from_spec(spec)
spec.loader.exec_module(f)


class Budget(unittest.TestCase):
    def test_scales_less_than_linearly_and_is_capped(self):
        self.assertEqual(f.budget(25), 14)
        self.assertEqual(f.budget(60), 21)
        self.assertEqual(f.budget(200), 52)
        self.assertEqual(f.budget(1000), 60)
        # short paragraphs get proportionally more room: 200 words get far less than 8x the budget of 25 words
        self.assertLess(f.budget(200), f.budget(25) / 25 * 200)


class Facts(unittest.TestCase):
    def test_candidates_found_by_code(self):
        t = "Social workers number 10-15 per 10,000 people; the NSPCC cited ‘service user’ and Cafcass in 2010, said Doel."
        kinds = {x["kind"]: [] for x in f.extract_facts(t)}
        for x in f.extract_facts(t):
            kinds[x["kind"]].append(x["text"])
        self.assertIn("10-15", kinds["number"])
        self.assertIn("10,000", kinds["number"])
        self.assertIn("2010", kinds["number"])
        self.assertIn("NSPCC", kinds["acronym"])
        self.assertIn("service user", kinds["quote"])

    def test_citations_are_not_facts(self):
        self.assertEqual([x for x in f.extract_facts("Said so (the Guardian, 27/11/10: 23).") if x["kind"] == "number"], [])


class NoNewFacts(unittest.TestCase):
    def test_range_turned_into_decimal_is_a_new_number(self):
        nums, _ = f.new_facts("About 3-4 million carers are women", "About 3.4 million carers are women")
        self.assertTrue(nums)

    def test_number_words_equal_digits(self):
        nums, _ = f.new_facts("a poll of 94 per cent, 56 weeks", "ninety four percent, fifty six weeks")
        self.assertEqual(nums, [])

    def test_invented_number_is_caught(self):
        nums, _ = f.new_facts("Many carers are women", "About 40 carers are women")
        self.assertEqual(nums, ["40"])

    def test_small_casual_numbers_are_ignored(self):
        nums, _ = f.new_facts("a town", "Imagine one town with two shops")
        self.assertEqual(nums, [])

    def test_invented_name_is_caught_and_alias_allowed(self):
        _, names = f.new_facts("notably the United Kingdom, said Doel", "notably the UK, said Doel and also Smith argued")
        self.assertIn("Smith", names)
        self.assertNotIn("UK", names)

    def test_two_separate_number_words_are_not_added_together(self):
        # "two ten-year-old children" must not become 12
        nums, _ = f.new_facts("by two 10-year-old children in 1993", "by two ten-year-old children in 1993")
        self.assertEqual(nums, [])
        self.assertEqual(f.number_values("twenty two and ninety four per cent, one hundred and fifty thousand"),
                         {22.0, 94.0, 150000.0})

    def test_million_with_digits(self):
        nums, _ = f.new_facts("an estimated 6 million carers", "about six million carers")
        self.assertEqual(nums, [])


class Files(unittest.TestCase):
    def make_work(self, ids_text):
        d = tempfile.mkdtemp()
        w = Path(d)
        (w / "clean").mkdir()
        recs = [{"id": i, "key": f"k{i}", "page": 1, "section": "S", "text": t, "flags": []} for i, t in ids_text]
        (w / "clean" / "paragraphs.json").write_text(json.dumps(recs), encoding="utf-8")
        f.cmd_batches(Namespace(min_words=1, max_words=1000), w)
        return w

    def test_ideas_check_catches_missing_label_and_budget(self):
        w = self.make_work([(1, "Social workers number 10-15 per 10,000 people in the UK, said Doel in 2010.")])
        (w / "flow" / "ideas_01.txt").write_text("[P1|S] " + "word " * 40 + "\n facts: K1\n", encoding="utf-8")
        self.assertEqual(f.cmd_check_ideas(Namespace(n=1), w), 1)

    def test_ideas_check_passes_when_complete(self):
        w = self.make_work([(1, "Social workers are rare, said Doel in 2010.")])
        n = len(f.extract_facts("Social workers are rare, said Doel in 2010."))
        labels = " ".join(f"D{i}" for i in range(1, n + 1))
        (w / "flow" / "ideas_01.txt").write_text(f"[P1|S] Social work is rare.\n facts: {labels}\n", encoding="utf-8")
        self.assertEqual(f.cmd_check_ideas(Namespace(n=1), w), 0)

    def test_key_phrase_must_be_verbatim(self):
        w = self.make_work([(1, "Social workers take a cinemascopic view of people.")])
        n = len(f.extract_facts("Social workers take a cinemascopic view of people."))
        labels = " ".join(f"D{i}" for i in range(1, n + 1))
        (w / "flow" / "ideas_01.txt").write_text(f'[P1|S] Wide view.\n facts: {labels}\n key: "widescreen view"\n', encoding="utf-8")
        self.assertEqual(f.cmd_check_ideas(Namespace(n=1), w), 1)

    def test_term_with_a_curly_apostrophe_in_the_source(self):
        """Men’s sheds in the source, Men's sheds in the term: the same (found in a real run, 2026-12-24)."""
        text = "Older men joined Men’s sheds after they retired."
        w = self.make_work([(1, text)])
        labels = " ".join(f"D{i}" for i in range(1, len(f.extract_facts(text)) + 1))
        (w / "flow" / "ideas_01.txt").write_text(f"[P1|S] Sheds help.\n facts: {labels}\n terms: Men's sheds=workshops for men\n",
                                                 encoding="utf-8")
        self.assertEqual(f.cmd_check_ideas(Namespace(n=1), w), 0)

    def test_hebrew_term_forms(self):
        """The end-to-end run (2026-12-24): Hebrew terms were matched letter for letter, so a prefix, the article, a plural
        or a construct form ("סקירת ההיקף" for "סקירת היקף") failed the ideas check and slipped past "heard before explained"."""
        for term, text in [("סקירת היקף", "זו סקירת ההיקף של נורדין"), ("מטא-אנליזה", "המטא-אנליזות מראות"),
                           ("איכותני-אורכי", "המחקר האיכותני-האורכי"), ("מחקר אורך", "מחקרי אורך רבים"),
                           ("תפקוד חברתי שלילי", "בתפקוד החברתי השלילי")]:
            self.assertTrue(f.term_pattern(term).search(text), (term, text))
        self.assertFalse(f.term_pattern("בדידות רגשית").search("בדידות חברתית"))
        text = "המחקר האיכותני-האורכי עקב אחרי גברים מבוגרים."
        w = self.make_work([(1, text)])
        labels = " ".join(f"D{i}" for i in range(1, len(f.extract_facts(text)) + 1))
        facts = f"\n facts: {labels}" if labels else ""
        (w / "flow" / "ideas_01.txt").write_text(f"[P1|S] מחקר שעקב אחרי גברים.{facts}\n terms: איכותני-אורכי=לאורך זמן\n",
                                                 encoding="utf-8")
        self.assertEqual(f.cmd_check_ideas(Namespace(n=1), w), 0)
        bad, _ = f.term_order([(1, "קראנו את המטא-אנליזות."), (2, "{T:מטא-אנליזה} מטא-אנליזה היא סיכום של מחקרים.")])
        self.assertTrue(bad and "already heard" in bad[0], bad)

    def test_outline_order_and_frames(self):
        w = self.make_work([(1, "alpha paragraph about clients"), (2, "beta paragraph about patients"), (3, "gamma paragraph about users")])
        ok = "overview: Three words for one person.\nP1 | NEW | link: next\nP2 | NEW | link: next\nP3 | NEW\n"
        (w / "flow" / "outline_01.md").write_text(ok, encoding="utf-8")
        self.assertEqual(f.cmd_check_outline(Namespace(n=1), w), 0)
        swapped = "overview: Three words.\nP2 | NEW\nP1 | NEW\nP3 | NEW\n"
        (w / "flow" / "outline_01.md").write_text(swapped, encoding="utf-8")
        self.assertEqual(f.cmd_check_outline(Namespace(n=1), w), 1)
        framed = "overview: Three words.\nframe titles: P2 P1 P3 | note: pros cons conclusion\n"
        (w / "flow" / "outline_01.md").write_text(framed, encoding="utf-8")
        self.assertEqual(f.cmd_check_outline(Namespace(n=1), w), 1)  # frame ids must be ascending
        framed = "overview: Three words.\nframe titles: P1 P2 P3 | note: pros cons conclusion\n"
        (w / "flow" / "outline_01.md").write_text(framed, encoding="utf-8")
        self.assertEqual(f.cmd_check_outline(Namespace(n=1), w), 0)

    def test_builds_on_must_point_backwards(self):
        w = self.make_work([(1, "clients paragraph about service users"), (2, "service users paragraph about clients again")])
        (w / "flow" / "outline_01.md").write_text("overview: Two.\nP1 | BUILDS-ON P2\nP2 | NEW\n", encoding="utf-8")
        self.assertEqual(f.cmd_check_outline(Namespace(n=1), w), 1)

    def test_summary_rejects_new_numbers_and_bare_question(self):
        w = self.make_work([(1, "Social workers are rare, said Doel in 2010. " * 12)])
        (w / "flow" / "batches.json").write_text('[{"batch":1,"ids":[1],"words":120,"sections":["a"]}]', encoding="utf-8")
        (w / "summary").mkdir()
        good = "[B1] It's rare, said Doel in 2010. We'd say that's the main idea.\n"
        (w / "summary" / "summary.txt").write_text(good, encoding="utf-8")
        self.assertEqual(f.cmd_check_summary(Namespace(file=None, max_share=0.5), w), 0)
        bad = "[B1] It's rare, and there were 5000 of them. Isn't it odd?\n"
        (w / "summary" / "summary.txt").write_text(bad, encoding="utf-8")
        self.assertEqual(f.cmd_check_summary(Namespace(file=None, max_share=0.5), w), 1)

    def summary_work(self, text):
        w = self.make_work([(1, "Social workers are rare, said Doel in 2010. " * 12)])
        (w / "flow" / "batches.json").write_text('[{"batch":1,"ids":[1],"words":120,"sections":["a"]}]', encoding="utf-8")
        (w / "summary").mkdir()
        (w / "summary" / "summary.txt").write_text(text, encoding="utf-8")
        return w

    def test_summary_section_for_a_missing_batch_is_an_error_not_a_traceback(self):
        w = self.summary_work("[B1] It's rare, said Doel in 2010. We'd say that's the idea.\n[B2] It's rare again, we'd say.\n")
        code, out = run_quiet(f.cmd_check_summary, Namespace(file=None, max_share=0.5), w)
        self.assertEqual(code, 1)
        self.assertIn("ERROR B2: the source has no batch 2 (it has B1): write one section per batch", out)
        self.assertIn("over 1 batch(es)", out)   # B1 still checked

    def test_summary_to_read_skips_what_only_matters_for_the_ear(self):
        long = " ".join(["word"] * 36)
        w = self.summary_work(f"[B1] Social workers are rare, said Doel in 2010. {long}. Is that odd?\n")
        code, out = run_quiet(f.cmd_check_summary, Namespace(file=None, max_share=0.9), w)
        self.assertEqual(code, 1)
        for x in ("contractions per 100 words", "ends on a bare question", "too long to follow by ear"):
            self.assertIn(x, out)
        code, out = run_quiet(f.cmd_check_summary, Namespace(file=None, max_share=0.9, reading=True), w)
        self.assertEqual(code, 0, out)
        self.assertIn("to read", out)
        for x in ("contractions", "bare question", "by ear"):
            self.assertNotIn(x, out)
        w = self.summary_work("[B1] Social workers are rare, said Doel in 2010. There are 5000 of them.\n")
        code, out = run_quiet(f.cmd_check_summary, Namespace(file=None, max_share=0.9, reading=True), w)
        self.assertEqual(code, 1)   # new facts are still checked
        self.assertIn("NEW NUMBER", out)

    def test_summary_arabic_question_mark_and_translation_line(self):
        w = self.summary_work("[B1] الأخصائيون الاجتماعيون قليلون، لماذا؟\n")
        code, out = run_quiet(f.cmd_check_summary, Namespace(file=None, max_share=0.9), w)
        self.assertEqual(code, 1)
        self.assertIn("ends on a bare question", out)   # "؟" read as "?"
        self.assertIn("info  translated: the summary is in Arabic, the source in English", out)
        code, out = run_quiet(f.cmd_check_summary, Namespace(file=None, max_share=0.9, reading=True), w)
        self.assertEqual(code, 0, out)


def run_quiet(fn, *args):
    """Call a cmd_* function, return (exit code, printed text)."""
    import contextlib
    import io
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = fn(*args)
    return rc, buf.getvalue()


class RareWords(unittest.TestCase):
    """check-terms, info part: rare book words that are never marked {T:} or explained."""
    ranks = f.load_ranks()
    source = ("Problems such as dementia bring people to social work. Dementia is common in old age. "
              "People with dementia need care. The child drew with crayons. Doel and Siporin wrote it.")

    def test_never_explained_rare_word_is_listed(self):
        texts = [(1, "[P1|S] Problems such as dementia bring people in."),
                 (2, "[P2|S] People with dementia need care, and dementia is common.")]
        cands, _ = f.rare_words(texts, self.source, self.ranks)
        self.assertEqual([(e["word"], e["batch"], e["talk"]) for e in cands], [("dementia", 1, 3)])

    def test_marked_known_analogy_words_and_names_are_not_listed(self):
        texts = [(1, "[P1|S] Problems such as dementia bring people in. Then Siporin. Picture some crayons."),
                 (2, "[P2|S] Dementia {T:dementia}, a condition that affects memory.")]
        cands, _ = f.rare_words(texts, self.source, self.ranks)
        self.assertEqual(cands, [])            # marked somewhere (the order is check-terms' job); crayons: few uses, no technical shape
        unmarked = [(1, "[P1|S] Dementia here, dementia there, dementia everywhere.")]
        self.assertEqual(f.rare_words(unmarked, self.source, self.ranks, known={"dementia"})[0], [])
        self.assertEqual(f.rare_words(unmarked, "Not in the book at all.", self.ranks)[0], [])   # not book vocabulary

    def test_explained_in_place_is_not_listed(self):
        texts = [(1, "[P1|S] Dementia means a condition that affects memory. Later, dementia again, and dementia.")]
        cands, notes = f.rare_words(texts, self.source, self.ranks)
        self.assertEqual(cands, [])
        self.assertIn("dementia", notes[0])
        gloss = [(1, "[P1|S] Problems such as dementia, a condition that affects memory. Later, dementia and dementia.")]
        self.assertEqual(f.rare_words(gloss, self.source, self.ranks)[0], [])
        clause = [(1, "[P1|S] They fear dementia, and that is hard. Dementia, where it starts, grows. More dementia.")]
        self.assertEqual(len(f.rare_words(clause, self.source, self.ranks)[0]), 1)   # ", and that is" is not a gloss

    def test_inflection_spelling_and_compounds_count_as_common(self):
        r = self.ranks
        self.assertLess(f.word_rank("organisations", r), 5000)
        self.assertLess(f.word_rank("behaviours", r), 5000)
        self.assertLess(f.word_rank("crises", r), 5000)        # crisis
        self.assertLess(f.word_rank("teamwork", r), 5000)      # team + work
        self.assertGreater(f.word_rank("dementia", r), f.RARE_RANK)

    def test_full_symspell_format_is_accepted(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "freq.txt"
            p.write_text("the 100\nof 90\ndementia 5\n", encoding="utf-8")
            self.assertEqual(f.load_ranks(p), {"the": 1, "of": 2, "dementia": 3})

    def test_check_terms_lists_candidates_but_never_fails_on_them(self):
        with tempfile.TemporaryDirectory() as d:
            w = Path(d)
            for sub in ("flow", "talk", "clean"):
                (w / sub).mkdir()
            (w / "clean" / "paragraphs.json").write_text(json.dumps([{"id": 1, "text": self.source}]), encoding="utf-8")
            (w / "talk" / "01.txt").write_text("[P1|S] Dementia brings people in. Dementia is hard, dementia lasts.\n", encoding="utf-8")
            rc, out = run_quiet(f.cmd_check_terms, None, w)
            self.assertEqual(rc, 0)
            self.assertIn("'dementia' batch 1", out)
            (w / "flow" / "known_words.txt").write_text("# plain for this listener\ndementia\tknown\n", encoding="utf-8")
            rc, out = run_quiet(f.cmd_check_terms, None, w)
            self.assertNotIn("'dementia'", out)
            rc, out = run_quiet(f.cmd_check_terms, Namespace(rare=False), w)
            self.assertNotIn("rare word", out)


class Callbacks(unittest.TestCase):
    def test_analogy_marker_before_it_is_told(self):
        bad, _ = f.check_callbacks([(1, "[P1|S] {A=fruit-bowl} Remember the fruit bowl? Same here."),
                                    (2, "[P5|S] {A+fruit-bowl} Think of a fruit bowl.")])
        self.assertEqual(len(bad), 1)
        self.assertIn("only in batch 2", bad[0])
        bad, _ = f.check_callbacks([(1, "[P1|S] {A=fruit-bowl} So, again. {A+fruit-bowl} Think of a fruit bowl.")])
        self.assertIn("later in batch 1", bad[0])

    def test_analogy_marker_after_it_is_told_is_fine(self):
        bad, warn = f.check_callbacks([(1, "[P1|S] {A+fruit-bowl} Think of a fruit bowl."),
                                       (2, "[P5|S] {A=fruit-bowl} Remember the fruit bowl? Same here.")])
        self.assertEqual((bad, warn), ([], []))

    def test_analogy_never_told(self):
        bad, _ = f.check_callbacks([(1, "[P1|S] {A=umbrella-day} Like the umbrella.")], {"umbrella-day": "Think of an umbrella"})
        self.assertIn("never told", bad[0])
        self.assertIn("ledger", bad[0])

    def test_spoken_callback_to_a_later_batch_or_nowhere(self):
        texts = [(1, "[P1|S] Remember the leaking pipe? It's the same here."),
                 (2, "[P5|S] Think of a leaking pipe. You can keep mopping.")]
        bad, warn = f.check_callbacks(texts)
        self.assertEqual(bad, [])
        self.assertIn("first said later (batch 2)", warn[0])
        _, warn = f.check_callbacks([(1, "[P1|S] It echoes the personal budgets we talked about earlier.")])
        self.assertIn("not said anywhere before it", warn[0])

    def test_spoken_callback_to_something_already_heard(self):
        texts = [(1, "[P1|S] Think of a leaking pipe. Milieu therapy uses the setting itself."),
                 (2, "[P5|S] Remember the leaking pipe? And here it uses milieu therapy, the idea we met earlier, again.")]
        self.assertEqual(f.check_callbacks(texts), ([], []))
        _, warn = f.check_callbacks([(1, "[P1|S] Something else."), texts[1]])
        self.assertEqual(len(warn), 2)        # pipe, and milieu therapy (named just before "the idea we met earlier")

    def test_verb_remember_is_not_a_callback(self):
        self.assertEqual(f.check_callbacks([(1, "[P1|S] It's an easy test to remember. Help you remember to do it.")]), ([], []))

    def test_cmd_uses_the_ledger_and_fails_on_marker_errors(self):
        with tempfile.TemporaryDirectory() as d:
            w = Path(d)
            (w / "flow").mkdir()
            (w / "talk").mkdir()
            (w / "flow" / "memory_after_01.md").write_text(
                "## Analogies already used (reuse before inventing)\n- shoelaces: tying laces\n\n## Ideas already stated\n- P3: x\n",
                encoding="utf-8")
            self.assertEqual(set(f.analogy_ledger(w)), {"shoelaces"})
            (w / "talk" / "01.txt").write_text("[P1|S] {A=shoelaces} Think of the shoelaces.\n", encoding="utf-8")
            rc, out = run_quiet(f.cmd_check_callbacks, None, w)
            self.assertEqual(rc, 1)
            self.assertIn("ledger", out)


class KeyPhrases(unittest.TestCase):
    recs = {1: {"key": ["shelf-life"]}, 2: {"key": ["highly contested profession"]}}

    def test_verbatim_ignores_case_and_punctuation(self):
        talk = "[P1|S] Terms have a Shelf life, Doel says.\n\n[P2|S] It's a \"highly contested\" profession.\n"
        self.assertEqual(f.key_misses(self.recs, talk), (2, [], []))

    def test_missing_and_moved(self):
        talk = "[P1|S] Terms age. And it's a highly contested profession.\n\n[P2|S] Many disagree.\n"
        total, miss, moved = f.key_misses(self.recs, talk)
        self.assertEqual(total, 2)
        self.assertEqual(len(miss), 1)
        self.assertIn("shelf-life", miss[0])
        self.assertIn("not in its own paragraph", moved[0])

    def test_whole_words_only(self):
        self.assertEqual(len(f.key_misses({1: {"key": ["ion"]}}, "[P1|S] A nation.\n")[1]), 1)

    def test_cmd_check_keys_over_the_chapter(self):
        with tempfile.TemporaryDirectory() as d:
            w = Path(d)
            (w / "flow").mkdir()
            (w / "talk").mkdir()
            (w / "flow" / "ideas_01.txt").write_text('[P1|S] Terms age.\n  key: "shelf-life"\n', encoding="utf-8")
            (w / "flow" / "ideas_02.txt").write_text('[P2|S] Wide view.\n  key: "cinemascopic view"\n', encoding="utf-8")
            (w / "talk" / "01.txt").write_text("[P1|S] Words have a shelf-life.\n", encoding="utf-8")
            (w / "talk" / "02.txt").write_text("[P2|S] A wide view of people.\n", encoding="utf-8")
            rc, out = run_quiet(f.cmd_check_keys, Namespace(n=None), w)
            self.assertEqual(rc, 1)
            self.assertIn("batch 2 P2", out)
            self.assertEqual(run_quiet(f.cmd_check_keys, Namespace(n=1), w)[0], 0)



# --------------------------------------------------------------------------------------- dialogue checks (step 7)
SRC = [
    (1, "Most people never meet a social worker. In 2010 the service had 58 per cent of its staff in child care, "
        "compared with 20 per cent in adult care. Workers describe a highly contested profession."),
    (2, "Care leavers may stay with foster carers past the age of 18. The most expensive care package cost 650,000 pounds "
        "a year. Milieu therapy uses the setting itself to help."),
    (3, "Response rates were low overall, from 5 percent among students in the final year of the first intake, "
        "to 24 percent among new entrants enrolling in London in 2006."),
]
BATCHES = [{"batch": 1, "ids": [1], "words": 30, "sections": ["Neither Universal Nor Mainstream"]},
           {"batch": 2, "ids": [2], "words": 30, "sections": ["Children Leaving Care", "Personalisation"]},
           {"batch": 3, "ids": [3], "words": 20, "sections": ["Methods"]}]


def sources():
    return f.batch_sources([{"id": i, "text": t} for i, t in SRC], BATCHES)


def dialogue_work(dialogue: str, extra_src: str = "") -> Path:
    """A work folder with three batches and a dialogue; the source is padded so the sections fit the share."""
    w = Path(tempfile.mkdtemp())
    for sub in ("clean", "flow", "dialogue"):
        (w / sub).mkdir()
    pad = " It's a job that isn't easy, and we'd say it matters." * 30
    pars = [{"id": i, "text": t + pad + extra_src, "section": "S", "page": 1} for i, t in SRC]
    (w / "clean" / "paragraphs.json").write_text(json.dumps(pars), encoding="utf-8")
    (w / "flow" / "batches.json").write_text(json.dumps(BATCHES), encoding="utf-8")
    (w / "dialogue" / "dialogue.txt").write_text(dialogue, encoding="utf-8")
    return w


OLD_DIALOGUE = """[B0]
A: Welcome. It's the long version, and we'll take it part by part.

[B1]
A: Most people never meet a social worker. It's a "highly contested profession".
B: And in 2010, 58 per cent of the staff worked in child care. That's a lot.

[B2]
A: Care leavers can stay with foster carers past 18. That's new.
B: And the most expensive care package cost 650,000 pounds a year. It isn't cheap.

[B3]
A: Response rates were low, from 5 percent in the final year, to 24 percent among new entrants enrolling in 2006.
B: So they're low rates, but that's normal for a survey like this one.
"""
KEYS_TEXT = """
[KEYS]
A: So, the key points. It's a highly contested profession that most people never meet, neither universal nor mainstream.
B: Children leaving care can stay with foster carers past 18, and we heard the most expensive package cost 650,000 pounds a year.
A: In 2010, 58 per cent of the staff worked in child care. And the methods: a survey with low response rates, from 5 to 24 percent.
B: That's the whole article in short, and it's worth hearing again whenever the work feels like a contested profession.
"""


def check(w, **kw):
    args = Namespace(file=None, max_share=0.9, min_minutes=0, max_minutes=99, rare=False)
    for k, v in kw.items():
        setattr(args, k, v)
    return run_quiet(f.cmd_check_dialogue, args, w)


class DialogueKeys(unittest.TestCase):
    def test_parse_keys_as_the_last_section(self):
        turns = f.RD.parse_dialogue("[B1]\nA: one.\nB: two.\n[KEYS]\nA: key.\nB: points.\n")
        self.assertEqual([s for s, _, _ in turns], [1, 1, "KEYS", "KEYS"])
        self.assertEqual(f.RD.section_label("KEYS"), "KEYS")
        self.assertEqual(f.RD.section_label(3), "B3")
        with self.assertRaises(ValueError):
            f.RD.parse_dialogue("[B1]\nA: one.\n[KEYS]\nA: key.\n[B2]\nA: late.\n")     # [KEYS] must come last
        with self.assertRaises(ValueError):
            f.RD.parse_dialogue("[B1]\nA: one.\n[KEYS]\nA: key.\n[KEYS]\nB: again.\n")

    def test_old_dialogue_without_keys_still_passes(self):
        rc, out = check(dialogue_work(OLD_DIALOGUE))
        self.assertEqual(rc, 0, out)
        self.assertNotIn("KEYS", out)
        self.assertNotIn("WARN", out)

    def test_keys_passes_and_is_not_counted_against_the_last_batch(self):
        w = dialogue_work(OLD_DIALOGUE + KEYS_TEXT)
        rc, out = check(w, max_share=0.3)
        self.assertEqual(rc, 0, out)
        self.assertIn("with a closing [KEYS] section", out)
        self.assertIn("mentions 3 of 4 section names: Neither Universal Nor Mainstream; Children Leaving Care; Methods", out)
        # the same words as part of B3 do count against batch 3's share
        (w / "dialogue" / "dialogue.txt").write_text(OLD_DIALOGUE + KEYS_TEXT.replace("[KEYS]", ""), encoding="utf-8")
        rc, out = check(w, max_share=0.3)
        self.assertEqual(rc, 1)
        self.assertIn("ERROR B3:", out)

    def test_keys_numbers_from_anywhere_in_the_source_but_nothing_new(self):
        body = [("KEYS", "A", "It's 58 per cent in child care, and 650,000 pounds for one package, " + "word " * 60),
                ("KEYS", "B", "And 99 workers said so, according to Smith.")]
        whole = " ".join(t for _, t in SRC)
        bad, warn, _ = f.check_keys(body, whole, [])
        self.assertEqual(len(bad), 1)
        self.assertIn("'99'", bad[0])                 # 58 is from batch 1, 650,000 from batch 2: both fine here
        self.assertTrue(any("Smith" in x for x in warn))

    def test_keys_length(self):
        short = [(1, "A", "word " * 200), (1, "B", "word " * 200), ("KEYS", "A", "Key points."), ("KEYS", "B", "In short.")]
        _, warn, _ = f.check_keys(short, "", [])
        self.assertTrue(any("only 4 words" in x for x in warn))
        long = [(1, "A", "word " * 100), ("KEYS", "A", "word " * 80), ("KEYS", "B", "word " * 80)]
        _, warn, _ = f.check_keys(long, "", [])
        self.assertTrue(any("of the dialogue" in x for x in warn))
        ok = [(1, "A", "word " * 900), ("KEYS", "A", "word " * 40), ("KEYS", "B", "word " * 40)]
        self.assertEqual(f.check_keys(ok, "", [])[1], [])

    def test_keys_length_can_be_met_in_a_short_dialogue(self):
        """2026-12-23: a 344-word dialogue looped in the app's improvement step: [KEYS] had to be 60 words or more and also
        under 12% (41 words). The minimum now gives way: half of 12% up to 12%."""
        self.assertEqual(f.keys_range(344), (20, 41))
        self.assertEqual(f.keys_range(2000), (60, 240))
        for total in range(50, 3000, 7):
            lo, hi = f.keys_range(total)
            self.assertLessEqual(lo, hi)
        body = [(1, "A", "word " * 150), (1, "B", "word " * 133)]
        self.assertEqual(f.check_keys(body + [("KEYS", "A", "word " * 15), ("KEYS", "B", "word " * 15)], "", [])[1], [])
        _, warn, _ = f.check_keys(body + [("KEYS", "A", "word " * 31), ("KEYS", "B", "word " * 30)], "", [])
        self.assertEqual(len(warn), 1)
        self.assertIn("20-41 words", warn[0])

    def test_keys_needs_both_hosts_and_no_closing_question(self):
        bad, _ = f.check_dialogue_turns([(1, "A", "Hi."), (1, "B", "Yes."), ("KEYS", "A", "One."), ("KEYS", "A", "So what?")], 0, 99)
        self.assertTrue(any(x.startswith("KEYS: only one host") for x in bad))
        self.assertTrue(any(x.startswith("KEYS: the section ends on a question") for x in bad))

    def test_no_keys_section_no_keys_messages(self):
        self.assertEqual(f.check_keys([(1, "A", "Hi."), (1, "B", "Yes.")], "", ["Methods"]), ([], [], []))


class DialogueTerms(unittest.TestCase):
    def test_markers_are_never_spoken_nor_counted(self):
        P = f._load("prepare_tts")
        self.assertEqual(P.prepare("Milieu therapy {T:milieu therapy} uses the setting.", [], set()).strip(),
                         "Milieu therapy uses the setting.")
        self.assertEqual(f.spoken_turn("Milieu therapy {T:milieu therapy} uses the setting."), "Milieu therapy uses the setting.")
        d = OLD_DIALOGUE.replace("Care leavers", "{T:care leavers}Care leavers, young people leaving care,")
        rc, out = check(dialogue_work(d))
        self.assertEqual(rc, 0, out)
        self.assertNotIn("{T:care", out)
        self.assertIn("1 explained term(s)", out)

    def test_term_heard_in_an_earlier_turn_is_an_error(self):
        turns = [(1, "A", "Milieu therapy comes next."), (1, "B", "Right."),
                 (2, "A", "Milieu therapy {T:milieu therapy} means using the setting itself.")]
        bad, _ = f.check_dialogue_terms(turns)
        self.assertEqual(len(bad), 1)
        self.assertIn("explained in B2 but already heard in B1", bad[0])
        same = [(1, "A", "Milieu therapy comes next."), (1, "B", "Milieu therapy {T:milieu therapy} means the setting.")]
        self.assertIn("earlier in the same section", f.check_dialogue_terms(same)[0][0])

    def test_preview_in_the_same_turn_and_explained_once(self):
        ok = [(1, "A", "Two ideas, milieu therapy and more. Milieu therapy {T:milieu therapy} means using the setting.")]
        self.assertEqual(f.check_dialogue_terms(ok)[0], [])
        twice = ok + [(2, "B", "Milieu therapy {T:milieu therapy}, the setting again.")]
        self.assertTrue(any("explained twice: B1 and B2" in x for x in f.check_dialogue_terms(twice)[0]))
        early = [(1, "A", "Milieu therapy first."), (2, "A", "Milieu therapy {T:milieu therapy} means the setting.")]
        self.assertEqual(f.check_dialogue_terms(early, {"milieu therapy": "opening list"})[0], [])

    def test_term_error_fails_the_check(self):
        d = OLD_DIALOGUE.replace("That's new.", "That's new, and milieu therapy {T:milieu therapy} means using the setting.")
        d = d.replace("That's a lot.", "That's a lot, and milieu therapy comes later.")
        rc, out = check(dialogue_work(d))
        self.assertEqual(rc, 1)
        self.assertIn("ERROR 'milieu therapy' is explained in B2 but already heard in B1", out)

    def test_rare_words_listed_for_the_dialogue(self):
        d = OLD_DIALOGUE.replace("That's a lot.", "Dementia, dementia and more dementia.")
        w = dialogue_work(d, extra_src=" People with dementia need care.")
        rc, out = check(w, rare=True)
        self.assertEqual(rc, 0, out)
        self.assertIn("'dementia' B1", out)
        (w / "flow" / "known_words.txt").write_text("dementia\n", encoding="utf-8")
        self.assertNotIn("'dementia'", check(w, rare=True)[1])


class DialogueQuotes(unittest.TestCase):
    per, whole = sources()

    def q(self, sec, text):
        return f.check_quotes([(sec, "A", text)], self.per, self.whole)

    def test_verbatim_quote_ignoring_case_and_punctuation(self):
        self.assertEqual(self.q(1, 'Workers call it a "Highly-contested profession!"'), ([], []))
        self.assertEqual(self.q(1, "It is “a highly contested profession”."), ([], []))

    def test_long_missing_quote_is_an_error_short_one_a_warning(self):
        bad, _ = self.q(1, 'They call it "a deeply contested profession".')
        self.assertEqual(len(bad), 1)
        bad, warn = self.q(1, 'It is "twice the odds".')
        self.assertEqual(bad, [])
        self.assertIn("scare quote", warn[0])

    def test_split_quote_and_whole_words(self):
        self.assertEqual(self.q(1, '"Most people never meet ... a highly contested profession"'), ([], []))
        self.assertEqual(self.q(1, '"Most people never meet … a highly contested profession"'), ([], []))
        self.assertEqual(len(self.q(1, '"Most people never meet ... a deeply contested profession"')[0]), 1)
        self.assertEqual(len(self.q(1, '"ost people never meet"')[0]), 1)       # whole words only

    def test_quote_from_another_batch_and_the_opening(self):
        bad, _ = self.q(1, '"uses the setting itself to help"')
        self.assertIn("(it is in the source of B2)", bad[0])
        self.assertEqual(self.q(0, '"uses the setting itself to help"'), ([], []))       # [B0]: whole source
        self.assertEqual(self.q("KEYS", '"uses the setting itself to help"'), ([], []))  # [KEYS]: whole source
        self.assertIn("not verbatim in the source", self.q("KEYS", '"a thing nobody ever wrote"')[0][0])

    def test_misquote_fails_the_check(self):
        rc, out = check(dialogue_work(OLD_DIALOGUE.replace('"highly contested profession"', '"a hotly contested profession"')))
        self.assertEqual(rc, 1)
        self.assertIn('ERROR B1 A: quote "a hotly contested profession"', out)


class DialogueClaims(unittest.TestCase):
    per, whole = sources()

    def c(self, sec, text):
        return f.check_claims([(sec, "A", text)], self.per, self.whole)

    def test_matching_claims_pass(self):
        self.assertEqual(self.c(1, "In 2010, 58 per cent of the staff worked in child care."), [])
        self.assertEqual(self.c(2, "The most expensive care package cost six hundred and fifty thousand pounds a year."), [])
        self.assertEqual(self.c(3, "Rates were low, from 5 percent in the final year, to 24 percent among new entrants in 2006."), [])

    def test_number_attached_to_another_claim(self):
        warn = self.c(2, "Foster carers looked after 650,000 children.")
        self.assertEqual(len(warn), 1)
        self.assertIn("check this claim against P2: The most expensive care package", warn[0])

    def test_number_attached_to_the_wrong_group_in_the_same_sentence(self):
        # the number's own clause decides: 24 percent belongs to the new entrants, not to the final-year students
        self.assertEqual(len(self.c(3, "Among students in the final year, the response rate was 24 percent.")), 1)
        self.assertEqual(self.c(3, "Among new entrants enrolling in 2006, the response rate was 24 percent."), [])
        # known limit: a wrong group that shares most words with the right one (staff ... care) is not caught
        self.assertEqual(self.c(1, "Fifty-eight per cent of the staff worked in adult care."), [])

    def test_short_number_sentence_borrows_the_one_before(self):
        self.assertEqual(self.c(1, "So how much of the staff worked in child care in 2010? Fifty-eight per cent."), [])

    def test_numbers_under_ten_and_sentences_without_numbers_are_skipped(self):
        self.assertEqual(f.claim_scores([(1, "A", "Two of us, taking it part by part.")], self.per, self.whole), [])

    def test_claim_warning_does_not_fail_the_check(self):
        d = OLD_DIALOGUE.replace("And the most expensive care package cost 650,000 pounds a year.",
                                 "And foster carers looked after 650,000 children.")
        rc, out = check(dialogue_work(d))
        self.assertEqual(rc, 0, out)
        self.assertIn("check this claim against P2", out)


class DialogueLength(unittest.TestCase):
    """check-dialogue length bounds derived from the source size (the words of the batch sources)."""

    def test_bounds_are_a_share_of_the_source_words(self):
        lo, hi, share, why = f.dialogue_bounds(6_360)       # Strier: its dialogue is 12.1 min
        self.assertEqual((lo, hi, share), (8.7, 19.1, 0.7))
        self.assertIn("25%-55%", why)
        self.assertLess(lo, 12.1)
        self.assertGreater(hi, 12.1)

    def test_no_fixed_cap_in_minutes(self):
        lo, hi, _, _ = f.dialogue_bounds(21_383)            # Johanson & Yanca ch. 11: a long chapter gets a long dialogue
        self.assertEqual((lo, hi), (29.2, 64.3))
        self.assertGreater(hi, 20)

    def test_both_bounds_grow_with_the_source(self):
        b = [f.dialogue_bounds(w) for w in (1_000, 4_000, 8_000, 10_000, 40_000)]
        self.assertEqual([x[0] for x in b], sorted(x[0] for x in b))
        self.assertEqual([x[1] for x in b], sorted(x[1] for x in b))
        self.assertTrue(all(x[2] == 0.7 for x in b))

    def test_derived_bounds_printed_and_applied(self):
        # the test source is tiny (about 1,100 words): minimum about 1.7 min, so the short test dialogue is too short
        rc, out = check(dialogue_work(OLD_DIALOGUE), max_share=None, min_minutes=None, max_minutes=None)
        self.assertEqual(rc, 1)
        self.assertIn("info  length bounds: 1.", out)
        self.assertIn("a section up to 70% of its batch", out)
        self.assertNotIn("given:", out)
        self.assertIn("ERROR length:", out)

    def test_explicit_flags_override_one_by_one(self):
        rc, out = check(dialogue_work(OLD_DIALOGUE), max_share=None, min_minutes=0, max_minutes=None)
        self.assertEqual(rc, 0, out)
        self.assertIn("info  length bounds: 0-3.3 min, a section up to 70% of its batch", out)   # 55% of 1,084 words
        self.assertIn("given: --min-minutes)", out)
        rc, out = check(dialogue_work(OLD_DIALOGUE), max_share=0.01, min_minutes=0, max_minutes=None)
        self.assertEqual(rc, 1)                             # the given share is used by the per-section check
        self.assertIn("up to 1% of its batch", out)
        self.assertIn("given: --min-minutes, --max-share)", out)

    def test_work_folder_left_untouched(self):
        w = dialogue_work(OLD_DIALOGUE)
        before = sorted(p.name for p in (w / "dialogue").iterdir())
        check(w)
        self.assertEqual(sorted(p.name for p in (w / "dialogue").iterdir()), before)


if __name__ == "__main__":
    unittest.main()


def flat_dialogue(sections: int = 4, per: int = 10) -> list:
    """A summary read in turns: every turn 30 made-up words (no shared stems between turns), no I/we/you, no questions."""
    def word(n: int) -> str:
        return "".join(chr(97 + n // 26 ** i % 26) for i in range(4)) + "ed"
    turns = [(0, "A", "Welcome. This is the long version of the summary of a chapter about care, read part by part.")]
    k = 0
    for s in range(1, sections + 1):
        for i in range(per):
            k += 1
            turns.append((s, "AB"[i % 2], " ".join(word(k * 40 + j) for j in range(30)) + "."))
    return turns


def lively_dialogue(sections: int = 4) -> list:
    """Picks up the previous turn, varies length, talks to each other, asks why; both hosts ask, no question volleys."""
    turns = [(0, "A", "Two people learn to code. One quits, one doesn't. Today we ask why.")]
    for s in range(1, sections + 1):
        turns += [
            (s, "A", f"Part {s}. You know the coder who loves computers? She keeps going."),
            (s, "B", "Why does she keep going when nobody grades her?"),
            (s, "A", "Because the work itself is the reward. I think that's the whole point of intrinsic motivation, "
                     "and the authors say it carries people through a hard course. Think of the late nights she spends "
                     "fixing one stubborn bug just to see it run, with no exam anywhere in sight and nobody checking."),
            (s, "B", "Huh. So the reward is inside."),
            (s, "A", "Inside, yes. So why do you think the grade-chaser drops out more often when the exams stop?"),
            (s, "B", "Because the grades were the only reason to stay. That surprised me, honestly. I'd ask how they measured the drop-out."),
            (s, "A", "They measured it with a survey at the start and the end of the course, and we only have what students said."),
            (s, "B", "Said, not did. You'd want to see who actually stayed, and I'd keep that in mind."),
        ]
    return turns


class Conversation(unittest.TestCase):
    def test_flat_dialogue_warns_on_every_measure(self):
        warn, info = f.check_conversation(flat_dialogue())
        text = "\n".join(warn)
        for part in ("pick up the turn before", "barely vary", "are short", "I/we/you", "why/how"):
            self.assertIn(part, text)
        self.assertTrue(info and info[0].startswith("conversation: pickup"))

    def test_lively_dialogue_passes(self):
        warn, info = f.check_conversation(lively_dialogue())
        self.assertEqual(warn, [])
        self.assertIn("why/how questions 8", info[0])

    def test_short_dialogue_skips_the_measures_but_not_the_opening(self):
        turns = [(0, "A", "word " * 120), (1, "A", "Hi there."), (1, "B", "Yes.")]
        warn, info = f.check_conversation(turns)
        self.assertEqual(info, [])
        self.assertEqual(len(warn), 1)
        self.assertIn("B0: the opening is 120 words", warn[0])

    def test_long_first_turn_of_a_section(self):
        warn, _ = f.check_conversation([(1, "A", "word " * 50), (1, "B", "Right."), ("KEYS", "A", "word " * 60)])
        self.assertEqual(warn, ["B1: the first turn is 50 words (max 45); open with a short signpost and let the other host come in"])

    def test_stock_agreement_and_same_openers(self):
        turns = lively_dialogue()
        turns = turns[:1] + [(s, spk, ("Exactly. " if i % 3 == 0 else "") + t) for i, (s, spk, t) in enumerate(turns[1:])]
        warn, _ = f.check_conversation(turns)
        self.assertTrue(any("stock agreement" in x for x in warn))
        same = [(1, "A", "So it works."), (1, "B", "So it does.")] * 20
        warn, _ = f.check_conversation(same)
        self.assertTrue(any("open with the same word" in x for x in warn))

    def test_warnings_name_the_turns(self):
        turns = flat_dialogue()
        warn, _ = f.check_conversation(turns)
        pick = next(x for x in warn if "pick up the turn before" in x)
        self.assertIn("(turn 3):", pick)                     # turn 2 opens its section; turn 3 is the first that can pick up
        self.assertIn("... and", pick)                       # more than TURN_LIST_MAX misses are counted, not listed
        self.assertEqual(pick.count("\n        "), f.TURN_LIST_MAX + 1)
        same = [(1, "A", "So it works."), (1, "B", "So it does.")] * 20
        warn, _ = f.check_conversation(same)
        rep = next(x for x in warn if "open with the same word" in x)
        self.assertIn("B1 B (turn 2): So it does.", rep)

    def test_question_volley_names_the_turns(self):
        turns = lively_dialogue()
        turns += [(5, "A", "Ready?"), (5, "B", "Yes, go on."), (5, "A", "Why?"), (5, "B", "Because."), (5, "A", "How?"),
                  (5, "B", "Like this, and that ends it.")]
        warn, _ = f.check_conversation(turns)
        volley = next(x for x in warn if "of their turns in a row on a question" in x)
        self.assertIn("B5 A (turn ", volley)
        self.assertIn("How?", volley)

    def test_pickup(self):
        self.assertTrue(f.picks_up("Did they measure it?", "Not directly."))
        self.assertTrue(f.picks_up("The survey had low response rates.", "Low response rates are normal. Next point."))
        self.assertFalse(f.picks_up("The survey had low response rates.", "Funding rose in 2010."))
        self.assertTrue(f.picks_up("The survey had low response rates.", "Right. And funding rose in 2010."))
        self.assertTrue(f.picks_up("A flat tyre is a private trouble.", "That's it, the pothole is the public issue."))
