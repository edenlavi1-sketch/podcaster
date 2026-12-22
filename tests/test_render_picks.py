"""Tests for tools/render_picks.py with a synthetic key (made-up voice names, not the real audition key).
Run: python -m unittest discover tests -v"""
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOL = Path(__file__).parent.parent / "tools" / "render_picks.py"
spec = importlib.util.spec_from_file_location("rpk", TOOL)
rpk = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rpk)

FAKE_KEY = ("narrator_1.mp3\tspeak voiceN1 speed 1.0\t100s\n"
            "narrator_2.mp3\tcli voiceN2 speed 1.1\t100s\n"
            "narrator_3.mp3\tspeak voiceX:50,voiceY:50 speed 0.9\t100s\n"
            "hosts_1.mp3\tspeak A=hostA1 B=hostB1\t100s\n"
            "hosts_2.mp3\tcli A=hostA2 B=hostB2/hostC2\t100s\n")


RELS = ("doel2012/v3", "jy_ch11", "strier_exclusion")


def make_root(d: Path, dialogues=RELS, builds=("doel2012/v3",)) -> Path:
    for rel in RELS:
        (d / rel).mkdir(parents=True)
    for rel in builds:
        for sd, f in (("summary", "summary.txt"), ("talk", "01.txt")):
            (d / rel / sd).mkdir()
            (d / rel / sd / f).write_text("text\n")
    for rel in dialogues:
        (d / rel / "dialogue").mkdir()
        (d / rel / "dialogue" / "dialogue.txt").write_text("[B0]\nA: hi.\nB: hello.\n")
    return d


def works(root: Path, rels=RELS) -> list[Path]:
    return [root / r for r in rels]


class Key(unittest.TestCase):
    def test_parse_narrator_and_hosts_lines(self):
        k = rpk.parse_key(FAKE_KEY)
        self.assertEqual(k["narrator_2"], {"engine": "cli", "speed": 1.1, "voice": "voiceN2"})
        self.assertEqual(k["narrator_3"]["voice"], "voiceX:50,voiceY:50")
        self.assertEqual(k["hosts_2"], {"engine": "cli", "speed": None, "voice_a": "hostA2", "voice_b": "hostB2/hostC2"})

    def test_bad_lines_raise(self):
        with self.assertRaises(ValueError):
            rpk.parse_key("narrator_1.mp3\tpocket voiceN1\t1s\n")   # not a Kokoro engine
        with self.assertRaises(ValueError):
            rpk.parse_key("hosts_1.mp3\tspeak A=onlyA\t1s\n")

    def test_pick_forms_and_wrong_kind(self):
        k = rpk.parse_key(FAKE_KEY)
        for p in ("3", "narrator_3", "narrator_3.mp3"):
            self.assertEqual(rpk.resolve(p, "narrator", k)["pick"], "narrator_3")
        with self.assertRaises(SystemExit):
            rpk.resolve("hosts_1", "narrator", k)
        with self.assertRaises(SystemExit):
            rpk.resolve("9", "hosts", k)


class Plan(unittest.TestCase):
    def setUp(self):
        self.key = rpk.parse_key(FAKE_KEY)

    def test_render_order_build_first_then_dialogues(self):
        with tempfile.TemporaryDirectory() as d:
            root = make_root(Path(d))
            steps, notes, saves = rpk.plan(works(root), root, rpk.resolve("2", "narrator", self.key), rpk.resolve("1", "hosts", self.key), "kokoro")
            labels = [s[0].split(":")[0] + (" build" if "build" in s[1] else " dialogue") for s in steps]
            self.assertEqual(labels, ["doel2012/v3 build", "doel2012/v3 dialogue", "jy_ch11 dialogue", "strier_exclusion dialogue"])
            build = steps[0][1]
            self.assertEqual(build[build.index("--voice") + 1], "voiceN2")
            self.assertEqual((build[build.index("--engine") + 1], build[build.index("--speed") + 1]), ("cli", "1.1"))
            dia = steps[1][1]
            self.assertEqual((dia[dia.index("--voice-a") + 1], dia[dia.index("--voice-b") + 1]), ("hostA1", "hostB1"))
            self.assertNotIn("--speed", dia)   # no speed in the key: render_dialogue.py keeps its default
            self.assertEqual(len(saves), 3)
            self.assertEqual(notes, ["jy_ch11: no summary/*.txt and talk/*.txt, batch build skipped",
                                     "strier_exclusion: no summary/*.txt and talk/*.txt, batch build skipped"])

    def test_only_named_sources_in_the_order_given(self):
        with tempfile.TemporaryDirectory() as d:
            root = make_root(Path(d))
            n, h = rpk.resolve("1", "narrator", self.key), rpk.resolve("1", "hosts", self.key)
            steps, _, saves = rpk.plan(works(root, ("strier_exclusion", "doel2012/v3")), root, n, h, "kokoro")
            self.assertEqual([s[0].split(":")[0] for s in steps], ["strier_exclusion", "doel2012/v3", "doel2012/v3"])
            self.assertEqual(set(saves), {str(root / "strier_exclusion"), str(root / "doel2012/v3")})

    def test_only_restricts_to_one_part(self):
        with tempfile.TemporaryDirectory() as d:
            root = make_root(Path(d))
            h = rpk.resolve("1", "hosts", self.key)
            steps, _, _ = rpk.plan(works(root, ("doel2012/v3",)), root, None, h, "kokoro", only="dialogue")
            self.assertEqual(len(steps), 1)
            self.assertIn("dialogue", steps[0][0])   # no narrator pick needed when the build is not asked for
            n = rpk.resolve("1", "narrator", self.key)
            steps, _, _ = rpk.plan(works(root, ("doel2012/v3",)), root, n, None, "kokoro", only="build")
            self.assertEqual(len(steps), 1)
            self.assertIn("run_pipeline.py", steps[0][1][1])

    def test_build_needs_summary_and_talk_scripts(self):
        with tempfile.TemporaryDirectory() as d:
            root = make_root(Path(d), builds=())
            (root / "jy_ch11" / "talk").mkdir()
            (root / "jy_ch11" / "talk" / "01.txt").write_text("x")   # talk-throughs but no summary
            self.assertFalse(rpk.has_build(root / "jy_ch11"))
            (root / "jy_ch11" / "summary").mkdir()
            (root / "jy_ch11" / "summary" / "summary.txt").write_text("x")
            self.assertTrue(rpk.has_build(root / "jy_ch11"))

    def test_missing_folder_stops_and_paths_resolve(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            with self.assertRaises(SystemExit):
                rpk.plan([root / "nope"], root, None, None, "kokoro")
            self.assertEqual(rpk.work_dir("doel2012/v3", root), root / "doel2012/v3")
            self.assertEqual(rpk.work_dir(str(root / "x"), Path("/elsewhere")), root / "x")

    def test_missing_dialogue_is_skipped_with_a_note(self):
        with tempfile.TemporaryDirectory() as d:
            root = make_root(Path(d), dialogues=("doel2012/v3", "jy_ch11"))
            steps, notes, _ = rpk.plan(works(root), root, rpk.resolve("1", "narrator", self.key), rpk.resolve("1", "hosts", self.key), "kokoro")
            self.assertEqual(len(steps), 3)
            self.assertTrue(any(n.startswith("strier") and "dialogue" in n for n in notes))

    def test_saved_picks_are_reused_and_cli_picks_win(self):
        with tempfile.TemporaryDirectory() as d:
            root = make_root(Path(d))
            n1, h1 = rpk.resolve("1", "narrator", self.key), rpk.resolve("1", "hosts", self.key)
            for rel in ("doel2012/v3", "jy_ch11", "strier_exclusion"):
                rpk.save_picks(root / rel, {"tts": "kokoro", "narrator": n1, "hosts": h1})
            steps, _, _ = rpk.plan(works(root), root, None, None, "kokoro")
            self.assertIn("voiceN1", steps[0][1])
            steps, _, saves = rpk.plan(works(root), root, rpk.resolve("3", "narrator", self.key), None, "kokoro")
            self.assertIn("voiceX:50,voiceY:50", steps[0][1])
            self.assertEqual(saves[str(root / "doel2012/v3")]["hosts"]["pick"], "hosts_1")

    def test_no_picks_anywhere_stops(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(SystemExit):
                rpk.plan(works(make_root(Path(d))), Path(d), None, None, "kokoro")

    def test_other_engines_are_a_clear_hook(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(SystemExit) as cm:
                rpk.plan(works(make_root(Path(d))), Path(d), rpk.resolve("1", "narrator", self.key), rpk.resolve("1", "hosts", self.key), "pocket")
            self.assertIn("not wired", str(cm.exception))


class DryRun(unittest.TestCase):
    def test_dry_run_prints_commands_and_writes_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            root = make_root(Path(d) / "root")
            key = Path(d) / "key.txt"
            key.write_text(FAKE_KEY, encoding="utf-8")
            r = subprocess.run([sys.executable, str(TOOL), *RELS, "--narrator", "narrator_1", "--hosts", "hosts_2",
                                "--key", str(key), "--root", str(root), "--dry-run"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.count("\n$ "), 4)
            self.assertIn("run_pipeline.py build", r.stdout)
            self.assertFalse(list(root.rglob(rpk.PICKS_FILE)))

    def test_no_sources_is_an_error_not_render_everything(self):
        with tempfile.TemporaryDirectory() as d:
            root = make_root(Path(d))
            r = subprocess.run([sys.executable, str(TOOL), "--root", str(root), "--dry-run"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 2)
            self.assertIn("usage", r.stderr)
            self.assertNotIn("$ ", r.stdout)

    def test_real_run_saves_picks_per_source(self):
        with tempfile.TemporaryDirectory() as d:
            root = make_root(Path(d))
            n, h = rpk.resolve("1", "narrator", rpk.parse_key(FAKE_KEY)), rpk.resolve("2", "hosts", rpk.parse_key(FAKE_KEY))
            _, _, saves = rpk.plan(works(root), root, n, h, "kokoro")
            for w, p in saves.items():
                rpk.save_picks(Path(w), p)
            saved = json.loads((root / "jy_ch11" / rpk.PICKS_FILE).read_text(encoding="utf-8"))
            self.assertEqual((saved["narrator"]["pick"], saved["hosts"]["voice_b"]), ("narrator_1", "hostB2/hostC2"))


if __name__ == "__main__":
    unittest.main()
