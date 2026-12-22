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


if __name__ == "__main__":
    unittest.main()
