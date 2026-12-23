"""Tests for app/audio_plan.py (tbd.md M11): the planned requests must be the ones render_gemini.py really sends.
The real renderer runs here with the network call replaced by a fake answer, so nothing reaches Google.
Run: python -m unittest discover tests -v"""
import base64
import contextlib
import io
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path

APP = Path(__file__).parent.parent / "app"
sys.path.insert(0, str(APP))
import audio_plan  # noqa: E402

G = audio_plan._load("render_gemini")


def dialogue(n_sections: int, turn_chars: int) -> str:
    """[B0]..[Bn] sections of four turns, each about TURN_CHARS characters (Hebrew: sent as written)."""
    word = "שלום "
    lines = []
    for s in range(n_sections):
        lines.append(f"[B{s}]")
        for t in range(4):
            lines.append(f"{'AB'[t % 2]}: {'{C:30} ' if s == 1 and t == 0 else ''}{word * (turn_chars // len(word))}סעיף {s} תור {t}.")
    return "\n".join(lines) + "\n"


def render(path: Path, cache: Path, sections: str | None = None, out: str = "out.mp3", split=0) -> None:
    """render_gemini.main() as run_pipeline.py dialogue runs it, offline: a fake answer for every request, no ffmpeg.
    split=None: as without the aligner (whole requests joined; give a .wav out, which needs no ffmpeg)."""
    pcm = base64.b64encode(b"\x00\x20\x00\xe0" * 12000).decode()   # 1 s of a loud square wave: not cut as silence
    argv = ["render_gemini.py", str(path), "--language", "he", "--out", str(cache.parent / out),
            "--voice-a", "Sulafat", "--voice-b", "Achird"] + (["--sections", sections] if sections else [])
    real = (sys.argv, G.call, G.split_and_join, sys.modules.get("imageio_ffmpeg"), os.environ.get("GEMINI_API_KEY"))
    sys.argv = argv
    G.call = lambda url, key, body=None, tries=5: {"steps": [{"content": [{"type": "audio", "data": pcm}]}]}
    G.split_and_join = lambda *a, **k: split
    sys.modules["imageio_ffmpeg"] = types.SimpleNamespace(get_ffmpeg_exe=lambda: "ffmpeg")
    os.environ["GEMINI_API_KEY"] = "test-key-not-real"
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            G.main()
    finally:
        sys.argv, G.call, G.split_and_join = real[:3]
        if real[3] is None:
            sys.modules.pop("imageio_ffmpeg", None)
        else:
            sys.modules["imageio_ffmpeg"] = real[3]
        if real[4] is None:
            os.environ.pop("GEMINI_API_KEY", None)
        else:
            os.environ["GEMINI_API_KEY"] = real[4]


class Plan(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        self.cache = self.d / "gemini_parts"

    def tearDown(self):
        self.tmp.cleanup()

    def plan(self, path):
        return audio_plan.requests(path, "he", "Sulafat", "Achird", cache=self.cache)

    def test_planned_requests_are_the_ones_the_renderer_sends(self):
        path = self.d / "dialogue_he.txt"
        path.write_text(dialogue(6, 400), encoding="utf-8")       # ~1,700 chars a section: two sections a request
        reqs = self.plan(path)
        self.assertFalse(any(r["cached"] for r in reqs))
        render(path, self.cache)
        made = {p.stem for p in self.cache.glob("*.wav")}
        self.assertEqual({r["hash"] for r in reqs}, made)
        self.assertTrue(all(r["cached"] for r in self.plan(path)))

    def test_the_renderer_writes_where_each_section_starts(self):
        """tbd.md S1: OUT.sections.json for the chapters. Without the aligner the requests are timed as joined, and a
        section that starts inside a request gets an estimated start."""
        import json
        path = self.d / "dialogue_he.txt"
        path.write_text(dialogue(4, 400), encoding="utf-8")       # two sections a request
        render(path, self.cache, out="out.wav", split=None)
        data = json.loads((self.d / "out.sections.json").read_text(encoding="utf-8"))
        secs = data["sections"]
        self.assertEqual([s["label"] for s in secs], ["B0", "B1", "B2", "B3"])
        self.assertEqual([s["estimated"] for s in secs], [False, True, False, True])
        self.assertEqual(secs[0]["start"], 0)
        starts = [s["start"] for s in secs]
        self.assertEqual(starts, sorted(starts))
        self.assertGreater(secs[2]["start"], 0.5)                 # after the first request's audio
        self.assertLessEqual(starts[-1], data["duration"])
        self.assertEqual(secs[1]["ideas"], [])                    # the test dialogue's {C:30} mark has no name
        render(path, self.cache, out="out.wav", split=0)          # the aligner "worked" but gave no times: no stale file
        self.assertFalse((self.d / "out.sections.json").exists())

    def test_a_part_that_fits_is_reused_by_the_whole_podcast(self):
        """The part made today (whole sections, ending where a request ends) sends exactly the first requests of the full
        podcast, so finishing it later pays only for the rest."""
        path = self.d / "dialogue_he.txt"
        path.write_text(dialogue(7, 900), encoding="utf-8")       # ~3,600 chars a section: longer than one request
        reqs = self.plan(path)
        f = audio_plan.fit(reqs, 3)
        self.assertFalse(f["fits"])
        self.assertTrue(f["sections"])
        self.assertLessEqual(f["part_needed"], 3)
        render(path, self.cache, f["sections"])
        part = {p.stem for p in self.cache.glob("*.wav")}
        self.assertEqual(part, {r["hash"] for r in reqs[: len(part)]})
        after = self.plan(path)
        self.assertEqual(sum(r["cached"] for r in after), len(part))
        self.assertTrue(audio_plan.fit(after, len(reqs) - len(part))["fits"])

    def test_fit_counts_only_new_requests_and_whole_sections(self):
        r = lambda secs, cached=False, ends=True: {"sections": secs, "cached": cached, "ends_section": ends, "words": 100}
        reqs = [r(["B0", "B1"], True), r(["B2"], ends=False), r(["B2"]), r(["B3"]), r(["KEYS"])]
        self.assertTrue(audio_plan.fit(reqs, 4)["fits"])
        f = audio_plan.fit(reqs, 2)
        self.assertEqual((f["fits"], f["needed"], f["sections"], f["part_needed"]), (False, 4, "B0,B1,B2", 2))
        f = audio_plan.fit(reqs, 1)                                # B2 is split over two requests: one isn't enough for it
        self.assertEqual((f["sections"], f["part_needed"]), ("B0,B1", 0))
        self.assertIsNone(audio_plan.fit([r(["B0"], ends=False), r(["B0"])], 1)["sections"])


if __name__ == "__main__":
    unittest.main()
