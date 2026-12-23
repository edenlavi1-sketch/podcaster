"""Tests for tools/render_gemini.py (offline: request shape, chunking, response parsing).
Run: python -m unittest discover tests -v"""
import base64
import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("render_gemini", Path(__file__).parent.parent / "tools" / "render_gemini.py")
G = importlib.util.module_from_spec(spec)
spec.loader.exec_module(G)


class Gemini(unittest.TestCase):
    def test_request_has_one_part_per_turn_with_speaker_and_style(self):
        b = G.request_body("m", [("A", "Hi.", "calm"), ("B", "Hello.", "warm")], {"A": "Sulafat", "B": "Achird"})
        parts = b["input"][0]["content"]
        self.assertEqual([p["text"] for p in parts], ["Hi.", "Hello."])
        self.assertEqual([p["annotations"][0]["speaker"] for p in parts], ["Speaker1", "Speaker2"])
        self.assertEqual(parts[1]["annotations"][0]["style"], "warm")
        self.assertEqual(b["generation_config"]["speech_config"]["speakers"][1], {"speaker": "Speaker2", "voice": "Achird"})

    def test_chunks_keep_turn_order_and_size(self):
        turns = [("A", "x" * 40, "s"), ("B", "y" * 40, "s"), ("A", "z" * 40, "s")]
        self.assertEqual(G.chunk_turns(turns, 90), [turns[:2], turns[2:]])
        self.assertEqual(G.chunk_turns([("A", "x" * 200, "s")], 90), [[("A", "x" * 200, "s")]])

    def test_whole_sections_are_packed_while_they_fit(self):
        sec = lambda n, k: [("A", "x" * n, "s", i, k) for i in range(2)]
        s1, s2, s3 = sec(30, 1), sec(30, 2), sec(30, 3)
        self.assertEqual(G.pack_sections([s1, s2, s3], 130), [s1 + s2, s3])
        big = sec(100, 4)                                           # longer than the limit: split by turns
        self.assertEqual(G.pack_sections([s1, big], 130), [s1, big[:1], big[1:]])

    def test_audio_is_found_and_wav_header_dropped(self):
        pcm = b"\x01\x00\x02\x00"
        wav = b"RIFF" + b"\0" * 32 + b"data" + b"\x04\0\0\0" + pcm
        for data in (pcm, wav):
            r = {"steps": [{"content": [{"type": "audio", "data": base64.b64encode(data).decode()}]}]}
            self.assertEqual(G.pcm_from_response(r), pcm)
        with self.assertRaises(ValueError):
            G.pcm_from_response({"steps": []})


class Check(unittest.TestCase):
    def exp(self, text, turn=1):
        return [(turn, w) for w in G.norm_words(text)]

    def test_spacing_spelling_and_punctuation_are_not_differences(self):
        e = self.exp("Macropractice: a flat tyre, okay?")
        self.assertEqual(G.compare(e, G.norm_words("macro practice. A flat tire. OK.")), [])

    def test_missing_extra_and_changed_words_carry_their_turn(self):
        e = self.exp("you work with people and systems", 3) + self.exp("that's the landlord", 4)
        d = G.compare(e, G.norm_words("you work with people in systems that's the big landlord"))
        self.assertEqual([(x["turn"], x["kind"], x["said"], x["heard"]) for x in d],
                         [(3, "changed", "and", "in"), (4, "extra", "", "big")])
        d = G.compare(e, G.norm_words("you work with people and systems the landlord"))
        self.assertEqual([(x["turn"], x["kind"], x["said"]) for x in d], [(4, "missing", "that's")])

    def test_only_differences_in_both_passes_are_sure(self):
        e = self.exp("one two three four five six seven eight")
        first = G.compare(e, G.norm_words("one two free four five six"))            # three changed, tail cut
        second = G.compare(e, G.norm_words("one two free four five six seven eight"))
        sure = {d["said"]: d["sure"] for d in G.agreed(first, second, len(e))}
        self.assertEqual(sure, {"three": True, "seven eight": False})
        cut = G.compare(e, G.norm_words("one two three four five six"))
        self.assertTrue(G.agreed(first, cut, len(e))[-1]["sure"])                   # both passes stop early: report it

    def test_hebrew_is_compared_by_sound(self):
        self.assertEqual(G.norm_words("עם הבלם, מטופלים מאקרו-פרקטיקה"), G.norm_words("אם הבעלם מתופלים מקרו פרקטיקה"))
        self.assertNotEqual(G.norm_words("אזהרה"), G.norm_words("הזרה"))


class Split(unittest.TestCase):
    def test_turns_are_cut_halfway_through_the_pause(self):
        times = [(0.1, 0.4), (0.5, 0.9), (1.5, 1.8), (2.0, 2.2)]      # turn 1 = 2 words, turn 2 = 2 words
        self.assertEqual(G.turn_cuts([2, 2], times, 3.0), [(0.0, 1.2), (1.2, 3.0)])
        with self.assertRaises(ValueError):
            G.turn_cuts([2, 3], times, 3.0)


if __name__ == "__main__":
    unittest.main()


class EnvFile(unittest.TestCase):
    def test_env_file_fills_unset_variables_only(self):
        import os
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / ".env"
            f.write_text("# comment\n\nexport T_GEM_A='quoted value'\nT_GEM_B=plain # note\nT_GEM_C=from file\nnot a line\n",
                         encoding="utf-8")
            os.environ["T_GEM_C"] = "from shell"
            try:
                self.assertEqual(G.load_env([f, Path(d) / "missing.env"]), [f])
                self.assertEqual(os.environ["T_GEM_A"], "quoted value")
                self.assertEqual(os.environ["T_GEM_B"], "plain")
                self.assertEqual(os.environ["T_GEM_C"], "from shell")
            finally:
                for k in ("T_GEM_A", "T_GEM_B", "T_GEM_C"):
                    os.environ.pop(k, None)


class PipelineDialogue(unittest.TestCase):
    def test_dialogue_file_picks_the_language_that_exists(self):
        import tempfile
        s = importlib.util.spec_from_file_location("run_pipeline", Path(__file__).parent.parent / "tools" / "run_pipeline.py")
        RP = importlib.util.module_from_spec(s)
        s.loader.exec_module(RP)
        with tempfile.TemporaryDirectory() as d:
            work = Path(d)
            (work / "dialogue").mkdir()
            with self.assertRaises(SystemExit):
                RP.dialogue_file(work, None)
            (work / "dialogue" / "dialogue_he.txt").write_text("[B0]\nA: שלום.\n", encoding="utf-8")
            self.assertEqual(RP.dialogue_file(work, None)[1], "he")
            with self.assertRaises(SystemExit):
                RP.dialogue_file(work, "en")
            (work / "dialogue" / "dialogue.txt").write_text("[B0]\nA: Hi.\n", encoding="utf-8")
            self.assertEqual(RP.dialogue_file(work, None)[1], "he")     # Hebrew first when both exist (default since 2026-12-14)
            self.assertEqual(RP.dialogue_file(work, "en")[0].name, "dialogue.txt")
            (work / "dialogue" / "dialogue_he.txt").unlink()
            self.assertEqual(RP.dialogue_file(work, None)[1], "en")
            (work / "dialogue" / "dialogue_ar.txt").write_text("[B0]\nA: مرحبًا.\n", encoding="utf-8")
            self.assertEqual(RP.dialogue_file(work, None)[1], "ar")     # Arabic before English (added 2026-12-23)
            self.assertEqual(RP.dialogue_file(work, "en")[0].name, "dialogue.txt")


class Controversy(unittest.TestCase):
    def test_scores_hold_until_the_next_mark_within_a_section(self):
        turns = [(1, "A", "{C:15|GDP definition} GDP is..."), (1, "B", "So it counts..."), (1, "A", "{C:85} Austerity..."),
                 (1, "B", "Well..."), (2, "A", "New section."), (2, "B", "{C:40} Per capita...")]
        scores, ideas = G.controversy_scores(turns)
        self.assertEqual(scores, {1: 15, 2: 15, 3: 85, 4: 85, 6: 40})
        self.assertEqual(ideas, [(1, 1, 15, "GDP definition"), (3, 1, 85, ""), (6, 2, 40, "")])

    def test_score_out_of_range_is_refused(self):
        with self.assertRaises(ValueError):
            G.controversy_scores([(1, "A", "{C:0} x")])

    def test_style_shifts_by_band_and_keeps_the_base(self):
        low, high = G.controversy_style(10), G.controversy_style(95)
        self.assertIn("matter-of-fact", low)
        self.assertIn("probing", high)
        self.assertEqual(G.controversy_style(61), G.controversy_style(80))
        self.assertNotEqual(G.controversy_style(60), G.controversy_style(61))
        self.assertTrue(all(len(t.split()) <= 7 for _, t in G.CONTROVERSY_STYLES))   # short, as Google's guide asks

    def test_mark_is_never_spoken(self):
        spec2 = importlib.util.spec_from_file_location("prepare_tts", Path(__file__).parent.parent / "tools" / "prepare_tts.py")
        P = importlib.util.module_from_spec(spec2)
        spec2.loader.exec_module(P)
        self.assertEqual(P.MARK.sub("", "{C:72|austerity} Politicians cited it."), "Politicians cited it.")


class OutputFolder(unittest.TestCase):
    def test_relative_work_goes_under_podcaster_output(self):
        import os
        E = G.ENV
        old = os.environ.get("PODCASTER_OUTPUT")
        try:
            os.environ["PODCASTER_OUTPUT"] = "output"
            self.assertEqual(E.output_dir(), E.REPO / "output")
            self.assertEqual(E.work_path("lesson6"), E.REPO / "output" / "lesson6")
            absolute = Path(__file__).resolve().parent / "w"
            self.assertEqual(E.work_path(str(absolute)), absolute)
            os.environ["PODCASTER_OUTPUT"] = ""
            self.assertIsNone(E.output_dir())
            self.assertEqual(E.work_path("lesson6"), Path("lesson6"))
        finally:
            if old is None:
                os.environ.pop("PODCASTER_OUTPUT", None)
            else:
                os.environ["PODCASTER_OUTPUT"] = old


class AudioTags(unittest.TestCase):
    def test_tags_are_sent_but_never_counted_as_words(self):
        self.assertEqual(G.heard_text("Well... <short pause> I mean, <chuckle> right."), "Well... I mean, right.")
        self.assertEqual(G.norm_words(G.heard_text("<sigh> כן.")), G.norm_words("כן."))

    def test_unknown_and_loud_tags_are_reported(self):
        w = G.tag_warnings([(1, "A", "Hi <short pause> there."), (1, "B", "<shortpause> no"), (1, "A", "<scream> yes")])
        self.assertEqual(len(w), 2)
        self.assertIn("turn 2", w[0])
        self.assertIn("louder", w[1])

    def test_seed_and_normalization_go_where_the_api_reads_them(self):
        b = G.request_body("m", [("A", "Hi.", "calm")], {"A": "Sulafat", "B": "Achird"}, seed=7, normalization="disabled")
        self.assertEqual(b["generation_config"]["seed"], 7)
        self.assertEqual(b["generation_config"]["speech_config"]["text_normalization"], "disabled")
        plain = G.request_body("m", [("A", "Hi.", "calm")], {"A": "Sulafat", "B": "Achird"})
        self.assertNotIn("seed", plain["generation_config"])
        self.assertNotIn("text_normalization", plain["generation_config"]["speech_config"])


class DailyLimit(unittest.TestCase):
    def test_daily_cap_stops_at_once_with_a_clear_message(self):
        import io
        import urllib.error
        from unittest import mock
        body = b'{"error":{"message":"Rate limit exceeded (limit: 10 requests per day on Free Tier). Please retry in 19h32m2s."}}'
        def err(*_a, **_k):     # a fresh error each time: its body can be read once
            raise urllib.error.HTTPError("u", 429, "Too Many Requests", {}, io.BytesIO(body))
        with mock.patch.object(G.urllib.request, "urlopen", side_effect=err) as op, mock.patch.object(G.time, "sleep") as sl:
            with self.assertRaises(G.DailyLimit) as cm:
                G.call("https://example.invalid/x", "k", {})
            self.assertEqual(cm.exception.args[0], "19h32m2s")
            self.assertEqual(op.call_count, 1)
            with self.assertRaises(SystemExit) as cm2:
                G.KeyPool(["k1"]).call("https://example.invalid/x", {})
        self.assertIn("19h32m2s", str(cm2.exception))
        sl.assert_not_called()

    def test_network_drops_and_timeouts_are_retried(self):
        import io
        import urllib.error
        from unittest import mock
        answers = [urllib.error.URLError(OSError("getaddrinfo failed")), TimeoutError("timed out"),
                   ConnectionResetError("reset"), mock.MagicMock()]
        answers[-1].__enter__.return_value = io.BytesIO(b'{"ok": 1}')
        with mock.patch.object(G.urllib.request, "urlopen", side_effect=answers) as op, \
                mock.patch.object(G.time, "sleep") as sl, mock.patch("sys.stdout", new=io.StringIO()) as out:
            self.assertEqual(G.call("https://example.invalid/x", "k", {}), {"ok": 1})
        self.assertEqual(op.call_count, 4)
        self.assertEqual([c.args[0] for c in sl.call_args_list], [15, 30, 45])
        self.assertIn("network problem", out.getvalue())

    def test_network_gives_up_with_a_clear_message_and_certificates_stop_at_once(self):
        import io
        import ssl
        import urllib.error
        from unittest import mock
        with mock.patch.object(G.urllib.request, "urlopen", side_effect=TimeoutError("timed out")) as op, \
                mock.patch.object(G.time, "sleep"), mock.patch("sys.stdout", new=io.StringIO()):
            with self.assertRaises(SystemExit) as cm:
                G.call("https://example.invalid/x", "k", {}, tries=3)
        self.assertEqual(op.call_count, 3)
        self.assertIn("no connection after 3 tries", str(cm.exception))
        self.assertIn("continues where it stopped", str(cm.exception))
        bad = urllib.error.URLError(ssl.SSLCertVerificationError("certificate verify failed"))
        with mock.patch.object(G.urllib.request, "urlopen", side_effect=bad) as op, mock.patch.object(G.time, "sleep") as sl:
            with self.assertRaises(SystemExit) as cm:
                G.call("https://example.invalid/x", "k", {})
        self.assertEqual(op.call_count, 1)
        sl.assert_not_called()
        self.assertIn("secure connection refused", str(cm.exception))

    def test_pool_moves_to_the_next_key_at_the_daily_cap(self):
        from unittest import mock
        used = []

        def fake(url, key, body=None):
            used.append(key)
            if key in ("k1", "k2"):
                raise G.DailyLimit("5h")
            return {"ok": key}
        pool = G.KeyPool(["k1", "k2", "k3"])
        with mock.patch.object(G, "call", side_effect=fake):
            self.assertEqual(pool.call("u", {}), {"ok": "k3"})
            self.assertEqual(pool.call("u", {}), {"ok": "k3"})      # stays on the working key
        self.assertEqual(used, ["k1", "k2", "k3", "k3"])

    def test_keys_come_in_number_order_without_repeats(self):
        env = {"GEMINI_API_KEY": "a", "GEMINI_API_KEY_10": "d", "GEMINI_API_KEY_2": "b", "GEMINI_API_KEY_3": "a",
               "GEMINI_API_KEY_4": "", "GEMINI_API_KEY_X": "x", "OTHER": "o"}
        self.assertEqual(G.read_keys(None, env), ["a", "b", "d"])
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "keys.txt"
            f.write_text("# mine" + chr(10) + "k1" + chr(10) * 2 + "k2" + chr(10), encoding="utf-8")
            self.assertEqual(G.read_keys(str(f)), ["k1", "k2"])


class SoundEvents(unittest.TestCase):
    def test_transcriber_sound_labels_are_not_words(self):
        self.assertEqual(G.norm_words(G.SOUND_EVENT.sub(" ", "Right? [yawn] So one number.")), ["right", "so", "one", "number"])


class Chapters(unittest.TestCase):
    """OUT.sections.json: where each section starts in the joined audio (MP3 chapters)."""
    # turns as main() builds them: (speaker, spoken text, style, turn number, section)
    chunks = [[("A", "x" * 100, "", 1, 0), ("B", "x" * 100, "", 2, 0), ("A", "x" * 200, "", 3, 1)],
              [("B", "x" * 50, "", 4, 1), ("A", "x" * 50, "", 5, "KEYS")]]

    def test_per_turn_times_are_exact(self):
        spans = [(0.0, 5.0), (5.0, 5.0), (11.0, 10.0), (21.0, 3.0), (25.0, 3.0)]
        self.assertEqual(G.section_times(self.chunks, spans, True), [
            {"sec": 0, "start": 0.0, "estimated": False}, {"sec": 1, "start": 11.0, "estimated": False},
            {"sec": "KEYS", "start": 25.0, "estimated": False}])

    def test_per_request_times_are_estimated_inside_a_request(self):
        spans = [(0.0, 40.0), (41.0, 10.0)]   # B1 starts halfway through the first request's characters
        self.assertEqual(G.section_times(self.chunks, spans, False), [
            {"sec": 0, "start": 0.0, "estimated": False}, {"sec": 1, "start": 20.0, "estimated": True},
            {"sec": "KEYS", "start": 46.0, "estimated": True}])
        self.assertEqual(G.section_times(self.chunks, spans[:1], False), [])   # spans that don't match: no times

    def test_sections_file_names_each_sections_ideas(self):
        import json
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "pod.mp3"
            ideas = [(1, 0, 20, "פתיחה"), (3, 1, 60, "the main claim"), (4, 1, 30, ""), (9, 7, 50, "not rendered")]
            f = G.write_sections(out, self.chunks, [(0.0, 40.0), (41.0, 10.0)], False, ideas)
            self.assertEqual(f, Path(d) / "pod.sections.json")
            data = json.loads(f.read_text(encoding="utf-8"))
            self.assertEqual(data["duration"], 51.0)
            self.assertEqual([(s["label"], s["start"], s["ideas"]) for s in data["sections"]],
                             [("B0", 0.0, ["פתיחה"]), ("B1", 20.0, ["the main claim"]), ("KEYS", 46.0, [])])
            self.assertIsNone(G.write_sections(out, self.chunks, [], True, ideas))
