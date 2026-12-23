"""Tests for Find in sources (tools/find.py, run_pipeline.py import-multi --find).
Run: python -m unittest discover tests -v"""
import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

T = Path(__file__).parent.parent / "tools"


def load(name):
    spec = importlib.util.spec_from_file_location(f"t_{name}", T / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


FD = load("find")
rp = load("run_pipeline")

DOCS = {
    1: ("Loneliness review", [
        (1, "Intro", "Loneliness is the painful feeling that one's social relations are fewer or weaker than one wants."),
        (2, "Gender", "Older men who lose a wife report more loneliness than widows, since many men relied on their wife for "
                      "most of their social contact; in the survey 41 percent of widowers felt lonely often."),
        (3, "Gender", "Norms of masculinity discourage men from admitting they feel lonely, so surveys that ask directly may "
                      "under-count it."),
        (4, "Health", "Loneliness raises the risk of heart disease in all adults."),
    ]),
    2: ("Youth study", [
        (1, "Method", "We interviewed 120 students in their first year at university."),
        (2, "Findings", "Students who moved away from home felt lonelier in the first semester, women and men alike."),
    ]),
}

GOOD = """TITLE: Men and loneliness
[VERDICTS]
[D1-P1] NO
[D1-P2] YES: Widowers are lonelier than widows; men relied on their wives for social contact. | "Older men who lose a wife report more loneliness than widows"
[D1-P3] YES: Masculine norms stop men from admitting loneliness, so surveys under-count it. | "Norms of masculinity discourage men from admitting they feel lonely"
[D1-P4] NO
[D2-P1] NO
[D2-P2] PARTLY: About first-year students; men are named only as feeling it like women. | "women and men alike"
[POINTS]
- Losing a wife hits men harder: widowers report more loneliness than widows, 41 percent often. [src: D1-P2]
- Masculine norms hide men's loneliness, so direct questions under-count it. [src: D1-P3]
[ANSWER]
The review links male loneliness to widowhood and to norms that hide it. The youth study finds no gender difference.
"""


def doc_folder(root: Path, pars: list) -> None:
    (root / "clean").mkdir(parents=True)
    (root / "flow").mkdir()
    ps = [{"id": i, "section": s, "text": t, "page": 3} for i, s, t in pars]
    (root / "clean" / "paragraphs.json").write_text(json.dumps(ps), encoding="utf-8")
    batches = [{"batch": 1, "ids": [i for i, *_ in pars], "words": 10, "sections": []}]
    (root / "flow" / "batches.json").write_text(json.dumps(batches), encoding="utf-8")


def folder(root: Path, docs=DOCS) -> Path:
    for k, (name, pars) in docs.items():
        doc_folder(root / "docs" / f"D{k}", pars)
    meta = {"topic": None, "docs": [{"id": f"D{k}", "name": n, "file": f"{n}.docx", "kind": "file", "key": "x", "aliases": []}
                                    for k, (n, _) in docs.items()]}
    (root / "multi.json").write_text(json.dumps(meta), encoding="utf-8")
    return root


def run_check(root: Path, answer: str):
    (root / "find").mkdir(exist_ok=True)
    (root / "find" / "answer.txt").write_text(answer, encoding="utf-8")
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = FD.check(root)
    return rc, out.getvalue()


class Prompt(unittest.TestCase):
    def test_prompt_has_question_language_and_every_paragraph(self):
        with tempfile.TemporaryDirectory() as d:
            root = folder(Path(d))
            text = FD.build_prompt(root, "male loneliness", "he")
            self.assertIn("## THE QUESTION\nmale loneliness", text)
            self.assertIn("OUTPUT LANGUAGE: HEBREW", text)
            for k, (_, pars) in DOCS.items():
                for i, *_ in pars:
                    self.assertIn(f"[D{k}-P{i}]", text)
            self.assertIn("6 in all", text)
            self.assertNotIn("name: find-in-sources", text)   # the skill's frontmatter is left out


class Parse(unittest.TestCase):
    def test_sections_runs_quotes_and_marks(self):
        a = FD.parse_answer(GOOD.replace("[D1-P1] NO", "[D1-P1-P1] NO"))
        self.assertEqual(a["heads"], {"VERDICTS", "POINTS", "ANSWER"})
        self.assertEqual(len(a["verdicts"]), 6)
        v = a["verdicts"][1]
        self.assertEqual((v["doc"], v["ids"], v["verdict"]), (1, [2], "YES"))
        self.assertTrue(v["quote"].startswith("Older men"))
        self.assertEqual(a["points"][0]["ids"], [(1, 2)])
        self.assertTrue(a["answer"].startswith("The review"))
        self.assertFalse(a["bad"])

    def test_bare_paragraph_belongs_to_the_document_before(self):
        self.assertEqual(FD.parse_ids("D1-P7, P9, D2-P3-P5"), [(1, 7), (1, 9), (2, 3), (2, 4), (2, 5)])

    def test_quote_match_ignores_punctuation_and_case_and_allows_gaps(self):
        par = ["Norms of masculinity discourage men from admitting they feel lonely, so surveys under-count it."]
        self.assertTrue(FD.quote_found("norms of masculinity discourage men", par))
        self.assertTrue(FD.quote_found("Norms of masculinity ... surveys under-count it", par))
        self.assertFalse(FD.quote_found("masculinity makes men lonely", par))
        self.assertTrue(FD.quote_found("גברים אלמנים", ["מחקר על גְּבָרִים אלמנים."]))   # niqqud ignored

    def test_quote_may_start_inside_a_joined_prefix(self):
        """Hebrew and Arabic join one-letter words to the next: a quote that starts after them is still word for word (a
        real chat's answer, 2026-12-23), but only at the quote's start, and only those letters."""
        par = ["כמחצית מהם אמרו שאין להם אדם אחד שהם יכולים לשתף בקשיים."]
        self.assertTrue(FD.quote_found("אין להם אדם אחד", par))
        self.assertTrue(FD.quote_found("כמחצית ... אין להם אדם", par))
        self.assertFalse(FD.quote_found("אמרו אין להם", par))        # inside the quote: word for word
        self.assertFalse(FD.quote_found("צית מהם", par))              # "כמח" left off: ח is not a joined word
        self.assertTrue(FD.quote_found("الرجال يشعرون", ["وقال إن والرجال يشعرون بالوحدة"]))
        self.assertFalse(FD.quote_found("men feel", ["Women feel lonely."]))   # only Hebrew / Arabic prefixes

    def test_document_tags_are_not_numbers(self):
        self.assertEqual(FD.numbers("All three (D1, D2, D3) and D1-P7, D2-P3-P5 say 41 percent"), {"41"})


class Check(unittest.TestCase):
    def test_good_answer_passes(self):
        with tempfile.TemporaryDirectory() as d:
            rc, out = run_check(folder(Path(d)), GOOD)
            self.assertEqual(rc, 0, out)
            self.assertIn("D1 Loneliness review: 2 YES, 0 PARTLY, 2 NO", out)
            self.assertNotIn("ERROR", out)

    def test_missing_verdict_is_an_error(self):
        with tempfile.TemporaryDirectory() as d:
            rc, out = run_check(folder(Path(d)), GOOD.replace("[D1-P4] NO\n", ""))
            self.assertEqual(rc, 1)
            self.assertIn("ERROR D1 (Loneliness review): no verdict for P4", out)

    def test_run_of_no_covers_its_paragraphs(self):
        with tempfile.TemporaryDirectory() as d:
            text = GOOD.replace("[D2-P1] NO\n[D2-P2] PARTLY", "[D2-P1-P1] NO\n[D2-P2] PARTLY")
            rc, out = run_check(folder(Path(d)), text)
            self.assertEqual(rc, 0, out)

    def test_quote_not_word_for_word(self):
        with tempfile.TemporaryDirectory() as d:
            rc, out = run_check(folder(Path(d)), GOOD.replace('"Norms of masculinity discourage men', '"Masculine norms stop men'))
            self.assertEqual(rc, 1)
            self.assertIn("the quote is not word for word", out)

    def test_yes_without_point_and_point_citing_no(self):
        with tempfile.TemporaryDirectory() as d:
            text = GOOD.replace("[src: D1-P3]", "[src: D1-P4]")
            rc, out = run_check(folder(Path(d)), text)
            self.assertEqual(rc, 1)
            self.assertIn("cites D1-P4, not marked YES or PARTLY", out)
            self.assertIn("YES paragraphs that no point uses: D1-P3", out)

    def test_point_without_mark(self):
        with tempfile.TemporaryDirectory() as d:
            rc, out = run_check(folder(Path(d)), GOOD.replace(" [src: D1-P3]", ""))
            self.assertIn("has no [src: ...] mark", out)

    def test_new_number_is_a_warning(self):
        with tempfile.TemporaryDirectory() as d:
            rc, out = run_check(folder(Path(d)), GOOD.replace("41 percent", "45 percent"))
            self.assertEqual(rc, 0)
            self.assertIn("WARN point 1", out)
            self.assertIn("45", out)

    def test_two_verdicts_and_unknown_paragraph(self):
        with tempfile.TemporaryDirectory() as d:
            text = GOOD.replace("[D1-P4] NO", "[D1-P4] NO\n[D1-P1] YES: x | \"Loneliness is the painful feeling\"\n[D1-P9] NO")
            rc, out = run_check(folder(Path(d)), text)
            self.assertIn("P1 got two different verdicts", out)
            self.assertIn("verdicts for paragraphs that do not exist: P9", out)

    def test_none_when_nothing_found(self):
        with tempfile.TemporaryDirectory() as d:
            text = ("[VERDICTS]\n[D1-P1-P4] NO\n[D2-P1-P2] NO\n[POINTS]\n- NONE\n[ANSWER]\nNeither document discusses "
                    "this question.\n")
            rc, out = run_check(folder(Path(d)), text)
            self.assertEqual(rc, 0, out)
            self.assertIn("no paragraph is about the question", out)

    def test_none_with_yes_is_an_error(self):
        with tempfile.TemporaryDirectory() as d:
            text = GOOD.split("[POINTS]")[0] + "[POINTS]\n- NONE\n[ANSWER]\nx y z.\n"
            rc, out = run_check(folder(Path(d)), text)
            self.assertIn("[POINTS] says NONE", out)

    def test_missing_sections_and_stray_lines(self):
        with tempfile.TemporaryDirectory() as d:
            rc, out = run_check(folder(Path(d)), "Here are the findings!\n[VERDICTS]\n[D1-P1-P4] NO\nsomething odd\n")
            self.assertIn("the [POINTS] section is missing", out)
            self.assertIn("line 1 is not in the agreed format", out)
            self.assertIn("line 4 is not in the agreed format", out)


class ImportFind(unittest.TestCase):
    def test_import_multi_takes_one_file_with_find(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "a.txt"
            src.write_text("Men and loneliness.\n\nWidowers feel lonely more often than widows do.\n", encoding="utf-8")
            work = Path(d) / "w"
            args = rp.argparse.Namespace(files=[str(src)], name=None, topic=None, force=False, find=True, work=str(work))
            with contextlib.redirect_stdout(io.StringIO()):
                rp.cmd_import_multi(args, work)
            self.assertTrue((work / "docs" / "D1" / "clean" / "paragraphs.json").is_file())
            args.find = False
            with self.assertRaises(SystemExit), contextlib.redirect_stdout(io.StringIO()):
                rp.cmd_import_multi(args, work)


if __name__ == "__main__":
    unittest.main()
