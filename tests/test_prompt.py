"""Tests for `run_pipeline.py prompt` (build_prompt): one file to paste into an AI chat. Run: python -m unittest discover tests -v"""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("rp", Path(__file__).parent.parent / "tools" / "run_pipeline.py")
rp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rp)


def work_folder(root: Path) -> Path:
    (root / "clean").mkdir()
    (root / "flow").mkdir()
    pars = [{"id": 1, "section": "Introduction", "text": "word " * 1000},
            {"id": 2, "section": "Hungary", "text": "Fidesz won in 2010. " + "word " * 496},
            {"id": 3, "section": "Turkey", "text": "AKP won in 2002. " + "word " * 496}]
    (root / "clean" / "paragraphs.json").write_text(json.dumps(pars), encoding="utf-8")
    batches = [{"batch": 1, "ids": [1], "words": 1000, "sections": ["Introduction"]},
               {"batch": 2, "ids": [2, 3], "words": 1000, "sections": ["Hungary", "Turkey"]}]
    (root / "flow" / "batches.json").write_text(json.dumps(batches), encoding="utf-8")
    return root


class Prompt(unittest.TestCase):
    def test_targets_prompt_and_source(self):
        with tempfile.TemporaryDirectory() as d:
            text = rp.build_prompt(work_folder(Path(d)), "en", "STEP 7 PROMPT BODY")
        self.assertIn("Write `dialogue/dialogue.txt`", text)
        self.assertIn("Source: 2,000 words. The whole dialogue: about 800 words", text)     # 40% of the source
        self.assertIn("allowed 500-1,100 words", text)                                      # 25-55%, as check-dialogue counts
        self.assertIn("| [B1] | Introduction | 1,000 | about 400 | 700 |", text)
        self.assertIn("| [B2] | Hungary, Turkey | 1,000 | about 400 | 700 |", text)
        self.assertIn("STEP 7 PROMPT BODY", text)
        self.assertIn("## [B2] = paragraphs P2-P3", text)
        self.assertIn("### Turkey", text)
        self.assertIn("[P2] Fidesz won in 2010.", text)
        self.assertLess(text.index("STEP 7 PROMPT BODY"), text.index("# THE SOURCE"))

    def test_hebrew_names_the_hebrew_file(self):
        with tempfile.TemporaryDirectory() as d:
            text = rp.build_prompt(work_folder(Path(d)), "he", "x")
        self.assertIn("`dialogue/dialogue_he.txt`", text)
        self.assertIn("HEBREW DIALOGUE", text)

    def test_output_language_said_outright_at_the_top_and_the_end(self):
        """Reported 2026-12-23: podcast language English, a Hebrew source, and the chat wrote Hebrew. The prompt now names
        the output language at the top and again after the source."""
        with tempfile.TemporaryDirectory() as d:
            work = work_folder(Path(d))
            text = rp.build_prompt(work, "en", "LANGUAGE: Hebrew by default")
        top = text[: text.index("LANGUAGE: Hebrew by default")]
        self.assertIn("## OUTPUT LANGUAGE: ENGLISH", top)
        self.assertIn("This overrides anything in the prompt below that names another language.", top)
        self.assertIn("REMINDER: write the script in English only", text.rstrip().splitlines()[-1])
        F = rp._load("flow")
        top, end = F.language_lines("en", "The study shows that welfare states are not the same in the north and the south.")
        self.assertIn("The source below is in English too.", top[1])
        self.assertEqual(end[-1], "REMINDER: write the script in English only.")
        top, end = F.language_lines("en", "מאז פרוץ המלחמה אנחנו חווים עלייה גדולה")
        self.assertIn("The source below is in Hebrew: translate as you write", top[1])
        self.assertEqual(end[-1], "REMINDER: write the script in English only, although the source above is in Hebrew.")
        top, _ = F.language_lines("he", "Hello there, a source in English.")
        self.assertIn("Follow its HEBREW DIALOGUE section.", top[1])

    def test_prompt_leaves_out_operator_notes_and_other_languages(self):
        """2026-12-23: the chat gets the writing rules, not the notes for whoever runs the tools, nor the other languages'
        sections. The real step-7 prompt: every rule line the chat needs is still there, word for word."""
        skill = (Path(__file__).resolve().parent.parent / "skills" / "flow-step7-dialogue.md").read_text(encoding="utf-8")
        F = rp._load("flow")
        for lang in ("en", "he", "ar"):
            view = F.prompt_view(skill, lang)
            self.assertNotIn("<!--", view)
            for gone in ("render_gemini.py turns the score", "Request settings (tools/render_gemini.py)", "FIRST USE",
                         "RENDER (local)", "Kokoro only", "INPUT: flow/ideas_NN.txt", "LANGUAGE: Hebrew by default"):
                self.assertNotIn(gone, view)
            for kept in ("THE CRITICAL READER", "CONTROVERSY METER", "81-100 sharply contested", "WRITING FOR GEMINI",
                         "<short pause>", "QUOTES: double quotes mean a citation", "CLOSING [KEYS]", "SUBJECT MATTER",
                         "OUTPUT: dialogue/dialogue_he.txt", "TRANSLATED SOURCES"):
                self.assertIn(kept, view)
            self.assertEqual("HEBREW DIALOGUE (" in view, lang == "he")
            self.assertEqual("ARABIC DIALOGUE (" in view, lang == "ar")
            self.assertLess(len(view), len(skill) - 6000)
        demo = "a\n<!-- prompt:skip -->\nnote\n<!-- /prompt:skip -->\n<!-- prompt:lang he -->\nheb\n<!-- /prompt:lang -->\nb\n"
        self.assertEqual(F.prompt_view(demo, "he"), "a\nheb\nb\n")
        self.assertEqual(F.prompt_view(demo, "en"), "a\nb\n")

    def test_arabic_names_the_arabic_file(self):
        with tempfile.TemporaryDirectory() as d:
            text = rp.build_prompt(work_folder(Path(d)), "ar", "x")
        self.assertIn("`dialogue/dialogue_ar.txt`", text)
        self.assertIn("ARABIC DIALOGUE", text)

    def test_the_skill_has_the_arabic_rules(self):
        skill = (Path(__file__).resolve().parent.parent / "skills" / "flow-step7-dialogue.md").read_text(encoding="utf-8")
        self.assertIn("ARABIC DIALOGUE", skill)
        self.assertIn("dialogue/dialogue_ar.txt", skill)


if __name__ == "__main__":
    unittest.main()
