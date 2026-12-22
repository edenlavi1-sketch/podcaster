"""Tests for the render order in tools/run_pipeline.py (plan_merge). Run: python -m unittest discover tests -v"""
import importlib.util
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("rp", Path(__file__).parent.parent / "tools" / "run_pipeline.py")
rp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rp)


def make(root: Path, scripts, audio):
    (root / "scripts").mkdir()
    (root / "audio_talk").mkdir()
    for n in scripts:
        (root / "scripts" / f"{n:02d}.txt").write_text("x")
    for n in audio:
        (root / "audio_talk" / f"{n:02d}.mp3").write_text("x")


class PlanMerge(unittest.TestCase):
    def test_original_order_even_with_two_digit_names(self):
        with tempfile.TemporaryDirectory() as d:
            make(Path(d), range(1, 12), range(1, 12))
            files, missing = rp.plan_merge(Path(d))
            self.assertEqual([f.stem for f in files], [f"{n:02d}" for n in range(1, 12)])
            self.assertEqual(missing, [])

    def test_gap_is_reported(self):
        with tempfile.TemporaryDirectory() as d:
            make(Path(d), range(1, 5), [3, 4])
            files, missing = rp.plan_merge(Path(d))
            self.assertEqual(missing, ["01", "02"])
            self.assertEqual([f.stem for f in files], ["03", "04"])


if __name__ == "__main__":
    unittest.main()
