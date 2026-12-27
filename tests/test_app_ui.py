"""Tests for the app's server and settings (app/server.py, app/store.py; design-ui.md phase 1). The server runs in a thread with
temporary settings and output folders and drives the real tools, as the page does. Run: python -m unittest discover tests -v"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

APP = Path(__file__).parent.parent / "app"
sys.path.insert(0, str(APP))
TMP = tempfile.TemporaryDirectory()
os.environ["PODCASTER_SETTINGS_DIR"] = str(Path(TMP.name) / "settings")
os.environ["PODCASTER_KEY_PREFIX"] = "PodcasterUnitTest/gemini/"   # never the real keys
os.environ["PODCASTER_NO_RECYCLE"] = "1"   # deleted test folders don't go to the user's Recycle Bin
NO_FORM = Path(TMP.name) / "no-form.json"   # never the project's real form (app/counter.json): tests must not add rows
NO_FORM.write_text("{}", encoding="utf-8")
os.environ["PODCASTER_COUNTER_CONFIG"] = str(NO_FORM)

import server  # noqa: E402
import store  # noqa: E402
from http.server import ThreadingHTTPServer  # noqa: E402


class Store(unittest.TestCase):
    def test_settings_defaults_and_save(self):
        s = store.load()
        self.assertEqual((s["ui_lang"], s["podcast_lang"]), ("en", "he"))
        self.assertTrue(s["output_dir"])
        s = store.save({"ui_lang": "he", "podcast_lang": "xx", "unknown": 1})
        self.assertEqual((s["ui_lang"], s["podcast_lang"]), ("he", "he"))
        self.assertNotIn("unknown", store.load())
        self.assertEqual(store.save({"podcast_lang": "ar"})["podcast_lang"], "ar")     # Arabic: added 2026-12-23, untested
        store.save({"ui_lang": "en", "podcast_lang": "he"})

    def test_keys_round_trip_in_order(self):
        try:
            store.set_keys(["AIzaFirstKey0000000000000000000000000", " ", "AIzaSecondKey000000000000000000000000"])
            self.assertEqual(store.keys(), ["AIzaFirstKey0000000000000000000000000", "AIzaSecondKey000000000000000000000000"])
            store.set_keys(store.keys()[1:])
            self.assertEqual(store.keys(), ["AIzaSecondKey000000000000000000000000"])
            self.assertEqual(store.masked("AIzaSecondKey000000000000000000000000"), "AIza...000")
        finally:
            store.set_keys([])
        self.assertEqual(store.keys(), [])


class Helpers(unittest.TestCase):
    def test_slug_keeps_hebrew_and_drops_punctuation(self):
        self.assertEqual(server.slug("שיעור 6 - בדידות.pdf"), "שיעור-6-בדידות")
        self.assertEqual(server.slug("Lesson (draft) #2.docx"), "lesson-draft-2")
        self.assertEqual(server.slug("!!!.txt"), "lesson")


class Net(unittest.TestCase):
    def test_each_failure_gets_its_reason(self):
        import socket
        import ssl
        import appenv
        url = lambda r: urllib.error.URLError(r)  # noqa: E731
        self.assertEqual(appenv.net_reason(url(socket.gaierror(11001, "getaddrinfo failed"))), "offline")
        self.assertEqual(appenv.net_reason(url(TimeoutError())), "timeout")
        self.assertEqual(appenv.net_reason(TimeoutError()), "timeout")
        self.assertEqual(appenv.net_reason(url(ssl.SSLCertVerificationError("self-signed certificate"))), "tls")
        self.assertEqual(appenv.net_reason(url(ConnectionResetError())), "blocked")
        self.assertEqual(appenv.net_reason(url(OSError("other"))), "error")

    def test_unreachable_site_fails_fast_with_a_reason(self):
        import appenv
        real = appenv.NET_SITES
        appenv.NET_SITES = (("gemini", "https://podcaster-test.invalid/", True), ("other", "https://127.0.0.1:9/", False))
        try:
            t0 = time.monotonic()
            r = appenv.internet(timeout=2)
            self.assertLess(time.monotonic() - t0, 4)
        finally:
            appenv.NET_SITES = real
        self.assertFalse(r["ok"])
        self.assertEqual(r["sites"]["gemini"], "offline")   # .invalid never resolves
        self.assertIn(r["sites"]["other"], ("blocked", "error", "timeout"))


class Updates(unittest.TestCase):
    def test_installer_calls_end_at_once_and_a_normal_start_goes_on(self):
        import main as appmain
        self.assertFalse(appmain.installed_by_velopack())   # a repo checkout
        self.assertTrue(appmain.velopack_hooks(["--veloapp-install", "0.20261222.5"]))
        self.assertTrue(appmain.velopack_hooks(["--veloapp-uninstall", "0.20261222.5"]))
        self.assertFalse(appmain.velopack_hooks(["--no-open"]))
        self.assertEqual(appmain.main(["--veloapp-updated", "0.1.2"]), 0)   # returns before any server starts
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "current").mkdir()
            (Path(d) / "current" / "sq.version").write_text("x", encoding="utf-8")
            self.assertFalse(appmain.installed_by_velopack(Path(d) / "current"))   # no Update.exe beside it
            (Path(d) / "Update.exe").write_bytes(b"")
            self.assertTrue(appmain.installed_by_velopack(Path(d) / "current"))

    def test_zip_gets_a_download_link_and_a_checkout_no_check(self):
        u = server.Updates()
        self.assertEqual(u.state["current"], "")   # a repo checkout has no build-info.json
        self.assertEqual(u.check()["status"], "none")
        real = server.latest_release
        try:
            u.state["current"] = "0.20261222.4"
            server.latest_release = lambda channel="release": ("0.20261223.1", server.REPO_URL + "/releases/latest")
            s = u.check()
            self.assertEqual((s["status"], s["version"], s["channel"]), ("manual", "0.20261223.1", "release"))
            self.assertTrue(s["url"].endswith("/releases/latest"))
            server.latest_release = lambda channel="release": ("0.20261222.4", "")
            self.assertEqual(u.check()["status"], "none")
            self.assertEqual(u.apply(None)["status"], "none")   # nothing to apply: nothing starts
            def offline(channel="release"):
                raise urllib.error.URLError("no internet")
            server.latest_release = offline
            self.assertEqual(u.check()["status"], "error")
        finally:
            server.latest_release = real
        self.assertGreater(server.version_key("0.20261222.10"), server.version_key("0.20261222.9"))

    def test_channels_release_and_beta(self):
        """2026-12-23: two update channels. The setting wins, else the channel the build came from, else release; beta
        shows the beta features; the zip on beta is offered the newest pre-release, and back on release the latest release
        even when its number is lower than the beta's."""
        real = (server.build_channel, server.latest_release)
        try:
            server.build_channel = lambda: ""
            store.save({"update_channel": ""})
            self.assertEqual((server.update_channel(), server.beta_features()), ("release", os.environ.get("PODCASTER_BETA") == "1"))
            server.build_channel = lambda: "beta"                  # installed from the beta download
            self.assertEqual(server.update_channel(), "beta")
            self.assertTrue(server.beta_features())
            store.save({"update_channel": "release"})               # the user's choice wins
            self.assertEqual(server.update_channel(), "release")
            self.assertEqual(store.save({"update_channel": "nightly"})["update_channel"], "")   # unknown: the build's own
            u = server.Updates()
            u.state["current"] = "1.2.20-beta"
            store.save({"update_channel": "beta"})
            server.latest_release = lambda channel="release": (("1.2.25-beta", "beta-page") if channel == "beta" else ("1.1.18", "rel"))
            s = u.check()
            self.assertEqual((s["status"], s["version"], s["url"], s["channel"]), ("manual", "1.2.25-beta", "beta-page", "beta"))
            store.save({"update_channel": "release"})
            s = u.check()
            self.assertEqual((s["status"], s["version"]), ("manual", "1.1.18"))   # back to the release, a lower number
        finally:
            server.build_channel, server.latest_release = real
            store.save({"update_channel": ""})


class Script(unittest.TestCase):
    def test_title_comes_off_the_answer(self):
        for answer in ("TITLE: הבדידות של גברים\n[B0]\nA: שלום.\n", "**TITLE:** הבדידות של גברים\n\n[B0]\nA: שלום.\n",
                       "```text\nכותרת: הבדידות של גברים\n[B0]\nA: שלום.\n```"):
            title, script = server.split_title(answer)
            self.assertEqual(title, "הבדידות של גברים", answer)
            self.assertEqual(script.strip(), "[B0]\nA: שלום.")
        self.assertEqual(server.split_title("[B0]\nA: no title here.\n")[0], None)

    def test_safe_filename(self):
        self.assertEqual(server.safe_filename('בדידות: "למה?" / גברים.'), "בדידות למה גברים")
        self.assertEqual(server.safe_filename("CON", "lesson-6"), "lesson-6")
        self.assertEqual(server.safe_filename("  ...  ", "lesson-6"), "lesson-6")
        self.assertLessEqual(len(server.safe_filename("א" * 300)), 80)

    def test_check_findings_and_request(self):
        lines = ["$ python.exe flow.py check-dialogue W", "info  checking dialogue_he.txt", "ERROR B1: ends on a bare question",
                 "WARN  conversation: few short turns; turns:", "        B1 A (turn 3): first words", "OK: a real conversation"]
        c = server.parse_check(lines)
        self.assertEqual((c["errors"], c["warnings"]), (1, 1))
        self.assertIn("B1 A (turn 3)", c["items"][1]["text"])
        r = server.improvement_request(c, "he")
        self.assertIn("Must fix:\n- B1: ends on a bare question", r)
        self.assertIn("Suggestions", r)
        self.assertIn("in Arabic", server.improvement_request(c, "ar"))
        self.assertIn("in Arabic", server.title_request("ar"))
        self.assertIn("all of it in English (whatever language the source is in)", server.title_request("en"))
        self.assertEqual(server.TITLE_LINE.match("العنوان: الوحدة عند الرجال").group(1), "الوحدة عند الرجال")

    def test_requests_counted_per_key_today(self):
        """Settings shows each key's requests used today (2026-12-23). Counted from the audio job's output: a request
        refused for the daily limit is sent again on the next key and counts there."""
        lines = ["$ python run_pipeline.py dialogue", "[B0,B1] 9 turns, 3412 chars -> gemini-3.8-flash-tts",
                 "[B2] 7 turns, 3000 chars -> gemini-3.8-flash-tts", "  2 API keys: each is used until its daily limit, then the next",
                 "  key 1 of 2: daily limit reached, switching to key 2", "[B3] 5 turns, 2000 chars -> gemini-3.8-flash-tts"]
        self.assertEqual(server.requests_by_key(lines, 2), [(1, True), (2, False)])
        self.assertEqual(server.requests_by_key(["[B0] 3 turns, 99 chars -> m",
                                                 "Gemini's daily request limit is used up on the key (resets in 3h)."], 1), [(0, True)])
        (store.settings_dir() / "usage.json").unlink(missing_ok=True)
        server.usage_add("AIzaKEY-one", 3)
        server.usage_add("AIzaKEY-two", 0, True)
        u = server.key_usage(["AIzaKEY-one", "AIzaKEY-two", "AIzaKEY-new"])
        self.assertEqual([(x["used"], x["full"]) for x in u], [(3, False), (0, True), (0, False)])
        self.assertEqual(u[0]["limit"], server.FREE_DAILY)
        self.assertNotIn("AIzaKEY", (store.settings_dir() / "usage.json").read_text(encoding="utf-8"))   # no key in the file
        real = server.quota_day
        server.quota_day = lambda now=None: real() + 1          # the next day (midnight in California): a new count
        try:
            self.assertEqual(server.key_usage(["AIzaKEY-one"])[0]["used"], 0)
        finally:
            server.quota_day = real

    def test_short_script_is_a_warning_with_its_minutes(self):
        """Reported bug (2), 2026-12-23: a script under the minimum came back as a must-fix error in a loop. Now it is a
        warning the app shows once ("short"); a script over the maximum stays an error."""
        lines = ["info  checking dialogue.txt", "ERROR length: 301 words is about 1.6 min, outside 2.4-5.2 min",
                 "ERROR B1 A: quote \"x y z w v\" is not verbatim in that batch's source", "WARN  KEYS: only 37 words"]
        c = server.parse_check(lines)
        self.assertEqual((c["errors"], c["warnings"]), (1, 2))
        self.assertEqual(c["short"], {"minutes": 1.6, "min": 2.4})
        self.assertIn("- length: 301 words", server.improvement_request(c, "he").split("Suggestions")[1])
        self.assertIn("continues the conversation where you wrote the script", server.improvement_request(c, "he"))
        long = server.parse_check(["ERROR length: 2,000 words is about 10.9 min, outside 2.4-5.2 min"])
        self.assertEqual((long["errors"], long["short"]), (1, None))

    def test_ideas_fix_request_per_chat(self):
        """The end-to-end run (2026-12-24): one fix request mixed one source's P28 with another's P6 and P58, unnamed, and each
        chat had to send back its whole file to fix two lines. Now: findings named D4-P6, one request per prompt (chat),
        and an answer with only the corrected records is merged into the saved one."""
        lines = ["$ python multi.py check", "== D1 work: 3 records from ideas/", "== D2 cohen: 2 records from ideas/",
                 "ERROR P28: term 'x' does not occur in the source paragraph", "== D4 levi: 9 records from ideas/",
                 "ERROR P6: key phrase \"y\" does not occur verbatim in the source paragraph", "== links (leading: D1)",
                 "ERROR D4-P58: link 'MAYBE' is not one of USED", "ERROR ideas.txt: something unclaimed"]
        check = server.parse_check(lines)
        server.name_ideas_findings(lines, check)
        self.assertEqual([i.get("doc") for i in check["items"]], ["D2", "D4", "D4", None])
        self.assertTrue(check["items"][0]["text"].startswith("D2-P28: "))
        info = {"docs": [{"id": f"D{k}", "name": n} for k, n in enumerate(["work", "cohen", "x", "levi"], 1)],
                "prompts": [{"answer": "ideas.txt", "doc": None}, {"answer": "D2.txt", "doc": "D2"},
                            {"answer": "D4.txt", "doc": "D4"}], "check": check}
        self.assertEqual([i["text"][:6] for i in server.prompt_findings(info, "D4.txt")], ["D4-P6:", "D4-P58"])
        self.assertEqual(server.prompt_docs(info, "ideas.txt"), {"D1", "D3"})
        self.assertEqual(len(server.prompt_findings(info, "ideas.txt")), 1)            # the unclaimed one: the first prompt
        r = server.improvement_request({"items": server.prompt_findings(info, "D4.txt")}, "he", "ideas", "D4 (levi)")
        self.assertIn("you wrote for D4 (levi)", r)
        self.assertNotIn("D2-P28", r)
        old = "# D4\n[D4-P1|S] one.\n  facts: K1\n[D4-P2|S] two.\n[D4-P3|C] three.\n  key: \"z\"\n"
        merged = server.merge_records(old, "```\n[D4-P2|C] two, fixed.\n  terms: a=b\n```\n".replace("```\n", ""))
        self.assertEqual(merged, "# D4\n[D4-P1|S] one.\n  facts: K1\n[D4-P2|C] two, fixed.\n  terms: a=b\n[D4-P3|C] three.\n  key: \"z\"\n")
        whole = "[D4-P1|S] a.\n[D4-P2|S] b.\n[D4-P3|S] c.\n"
        self.assertEqual(server.merge_records(old, whole), whole)                       # a whole answer replaces it
        self.assertEqual(server.merge_records(old, "[D4-P9|S] new.\n"), "[D4-P9|S] new.\n")   # an unknown record: whole

    def test_long_script_in_parts(self):
        """A ~5,000-word script is more than one chat reply holds (the end-to-end run, 2026-12-24): the prompt asks for a
        CONTINUES line where a reply stops, and the line is dropped from the parts pasted together."""
        self.assertIn("CONTINUES", server.title_request("he"))
        joined = "TITLE: x\n[T0]\nA: one.\nB: two.\n**CONTINUES**\n[T1: D1-P1]\nA: three.\n"
        self.assertEqual(server.CONTINUES.sub("", joined), "TITLE: x\n[T0]\nA: one.\nB: two.\n[T1: D1-P1]\nA: three.\n")

    def test_improvement_request_hidden_turns_and_rules(self):
        """The end-to-end run (2026-12-24): the checker lists 15 turns, then "... and 40 more", which the chat never sees;
        and a rewrite brought a new 42-word sentence. The request says to find the rest, and repeats the rules."""
        c = server.parse_check(["WARN  conversation: 64% of turns pick up the turn before (aim for 75%). These don't:",
                                "        T1 B (turn 6): one two three", "        ... and 40 more",
                                "ERROR T8: sentence of 42 words is too long to follow by ear: \"x...\""])
        r = server.improvement_request(c, "he", "lesson")
        self.assertIn("... and 40 more like these, not listed: go through the whole script", r)
        self.assertIn(f"none over {server.SENTENCE_MAX} words", r)
        self.assertNotIn("none over", server.improvement_request(c, "he", "ideas"))

    def test_quick_mode_stops_once_for_a_short_script(self):
        short = server.parse_check(["ERROR length: 301 words is about 1.6 min, outside 2.4-5.2 min"])
        detail = {"has_text": True, "has_prompt": True, "has_dialogue": True, "check": short, "final": None}
        with tempfile.TemporaryDirectory() as d:
            w = Path(d)
            server.set_meta(w, mode="quick")
            app, keys = server.App.__new__(server.App), server.store.keys
            app.detail = lambda _w: detail
            server.store.keys = lambda: ["k"]
            try:
                self.assertIsNone(app.quick_next(w))                    # the warning: waits for the user's answer
                server.set_meta(w, anyway=True)                         # "Make it as it is"
                self.assertEqual(app.quick_next(w), ("audio", {"fit": True}))   # whole parts that fit today, the rest later
            finally:
                server.store.keys = keys

    def test_report_keeps_module_names_of_self_check_lines(self):
        line = "[FAIL] packages: opencv-python-headless MISSING: ModuleNotFoundError: No module named 'cv2'"
        self.assertIn("'cv2'", server.scrub(line))
        self.assertIn('"utf8_mode"', server.scrub('[ok] startup: {"utf8_mode": 1, "stdout": "utf-8"}'))
        self.assertNotIn("loneliness", server.scrub("ERROR B1: quote 'loneliness' is not verbatim"))   # a tool's line: hidden
        self.assertNotIn("men and loneliness", server.scrub("[FAIL] toolrun: 'men and loneliness'"))   # words, not a name

    def test_report_keeps_out_arabic_text(self):
        self.assertNotIn("الوحدة", server.scrub("ERROR B1: الوحدة عند الرجال ends on a bare question"))


class Extras(unittest.TestCase):
    """app/extras.py: resumable download with a size and SHA-256 check, against a small local server."""

    def test_resume_and_hash(self):
        import extras
        import hashlib
        from http.server import BaseHTTPRequestHandler
        data = bytes(range(256)) * 400
        cut = {"n": 0}
        ranges = []

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                ranges.append(self.headers.get("Range"))
                start = int(self.headers.get("Range", "bytes=0-")[6:].split("-")[0] or 0)
                body = data[start:]
                self.send_response(206 if start else 200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                if cut["n"] == 0:   # the first answer breaks off half way, like a weak connection
                    cut["n"] += 1
                    self.wfile.write(body[: len(body) // 2])
                    self.wfile.flush()
                    self.connection.close()
                    return
                self.wfile.write(body)

        srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        with tempfile.TemporaryDirectory() as d:
            dest = Path(d) / "model.gguf"
            said = []
            extras.download(f"http://127.0.0.1:{srv.server_address[1]}/m", dest, len(data), "x", said.append, tries=4)
            self.assertEqual(dest.read_bytes(), data)
            self.assertEqual(ranges, [None, f"bytes={len(data) // 2}-"])   # the second request continued where the first stopped
            self.assertEqual(extras.sha256(dest), hashlib.sha256(data).hexdigest())
        srv.shutdown()

    def test_env_vars_only_for_files_that_exist(self):
        import extras
        with tempfile.TemporaryDirectory() as d:
            os.environ["PODCASTER_EXTRAS_DIR"] = d
            try:
                (Path(d) / "a").mkdir()
                cli = extras.EXTRAS["audiocpp"]["target"]   # audiocpp_cli.exe on Windows, audiocpp_cli elsewhere
                (Path(d) / "a" / cli).write_bytes(b"")
                extras.save_record({"audiocpp": str(Path(d) / "a"), "canary": str(Path(d) / "gone")})
                self.assertEqual(extras.env_vars(), {"AUDIOCPP_CLI": str(Path(d) / "a" / cli)})
                self.assertEqual([x["id"] for x in extras.status() if x["installed"]], ["audiocpp"])
            finally:
                del os.environ["PODCASTER_EXTRAS_DIR"]


class Counter(unittest.TestCase):
    """The public counter gets the word "podcast" and nothing else, once per podcast, only with the setting on."""

    def test_once_per_podcast_and_only_the_word(self):
        from http.server import BaseHTTPRequestHandler
        got = []

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                got.append(self.rfile.read(int(self.headers["Content-Length"])).decode())
                self.send_response(200)
                self.end_headers()

        srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        with tempfile.TemporaryDirectory() as d:
            cfg = Path(d) / "counter.json"
            cfg.write_text(json.dumps({"form_url": f"http://127.0.0.1:{srv.server_address[1]}/formResponse",
                                       "field": "entry.123"}), encoding="utf-8")
            os.environ["PODCASTER_COUNTER_CONFIG"] = str(cfg)
            try:
                w = Path(d) / "work"
                w.mkdir()
                store.save({"count_podcasts": False})
                server.count_podcast(w)
                time.sleep(0.5)
                self.assertEqual(got, [])                       # the user said no
                store.save({"count_podcasts": True})
                server.count_podcast(w)
                for _ in range(50):
                    if server.meta(w).get("counted"):
                        break
                    time.sleep(0.1)
                server.count_podcast(w)                         # the same podcast again: not counted twice
                time.sleep(0.5)
                self.assertEqual(got, ["entry.123=podcast"])
            finally:
                os.environ["PODCASTER_COUNTER_CONFIG"] = str(NO_FORM)
                store.save({"count_podcasts": True})
        srv.shutdown()

    def test_request_box_sends_the_words_only(self):
        """The home page's request box (2026-12-23): event "request" and the words in the comment column; no form -> kept
        on this PC. The form needs no new question."""
        import urllib.parse as up
        from http.server import BaseHTTPRequestHandler
        got = []

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                got.append(self.rfile.read(int(self.headers["Content-Length"])).decode())
                self.send_response(200)
                self.end_headers()

        srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        with tempfile.TemporaryDirectory() as d:
            cfg = Path(d) / "counter.json"
            cfg.write_text(json.dumps({"form_url": f"http://127.0.0.1:{srv.server_address[1]}/formResponse",
                                       "field": "entry.1", "comment_field": "entry.3"}), encoding="utf-8")
            os.environ["PODCASTER_COUNTER_CONFIG"] = str(cfg)
            try:
                self.assertTrue(server.send_request("Please read .epub books too"))
                for _ in range(50):
                    if got:
                        break
                    time.sleep(0.1)
                self.assertEqual([dict(up.parse_qsl(x)) for x in got],
                                 [{"entry.1": "request", "entry.3": "Please read .epub books too"}])
            finally:
                os.environ["PODCASTER_COUNTER_CONFIG"] = str(NO_FORM)
        srv.shutdown()
        kept = store.settings_dir() / "requests.jsonl"
        kept.unlink(missing_ok=True)
        self.assertFalse(server.send_request("בקשה בלי טופס"))          # no form: kept on this PC
        self.assertEqual(json.loads(kept.read_text(encoding="utf-8").splitlines()[-1])["text"], "בקשה בלי טופס")


class Api(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = Path(TMP.name) / "out"
        store.save({"output_dir": str(cls.out), "quick_mode": False})
        os.environ["PODCASTER_NO_NOTIFY"] = "1"
        cls.app = server.App()
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(cls.app))
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.httpd.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()

    def api(self, path, body=None, raw=None, headers=None, token=True):
        data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
        h = {**({"X-Token": self.app.token} if token else {}), **(headers or {})}
        req = urllib.request.Request(self.base + path, data=data, headers=h, method="POST" if data is not None else "GET")
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read())

    def wait(self, job):
        nxt, lines = 0, []
        for _ in range(600):
            s = self.api(f"/api/job/{job['id']}?since={nxt}")
            lines += s["lines"]
            nxt = s["next"]
            if not s["running"]:
                return s["code"], lines
            time.sleep(0.2)
        self.fail("job did not end")

    def test_page_and_token(self):
        self.assertIn("<title>Podcaster</title>", urllib.request.urlopen(self.base + "/").read().decode())
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.api("/api/state", token=False)
        self.assertEqual(e.exception.code, 403)
        with self.assertRaises(urllib.error.HTTPError):   # outside the ui folder
            urllib.request.urlopen(self.base + "/../server.py")

    def test_machine_is_read_once_and_kept(self):
        m = self.api("/api/machine?again=1")
        self.assertTrue(m["cpu"])
        self.assertIsInstance(m["gpus"], list)
        self.assertTrue((store.settings_dir() / "machine.json").is_file())
        self.assertEqual(self.api("/api/machine"), m)   # from machine.json, not looked up again
        line = server.machine_line(m)
        self.assertTrue(line.startswith("CPU: ") and "GPU: " in line)

    def test_net_is_kept_and_checked_again_on_request(self):
        import appenv
        calls, real = [], appenv.internet
        answers = [{"ok": False, "why": "offline", "ms": 5, "sites": {"gemini": "offline"}},
                   {"ok": True, "why": "", "ms": 80, "sites": {"gemini": "ok"}}]
        appenv.internet = lambda: (calls.append(1), answers[min(len(calls), 2) - 1])[1]
        server.NET.update(at=0.0, result=None)
        try:
            self.assertEqual(self.api("/api/net")["why"], "offline")
            self.assertEqual(self.api("/api/net")["why"], "offline")   # kept: no second probe
            self.assertEqual(len(calls), 1)
            self.assertTrue(self.api("/api/net?again=1")["ok"])
            self.assertEqual(len(calls), 2)
        finally:
            appenv.internet = real
            server.NET.update(at=0.0, result=None)

    def test_wrong_file_type_is_refused_cleanly(self):
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.api("/api/upload", raw=b"x" * 50000, headers={"X-Filename": "song.mp3"})
        self.assertEqual(e.exception.code, 400)

    def test_upload_import_prompt_save_check(self):
        lesson = "## בדידות\nבדידות היא פער בין הקשרים שאדם רוצה לבין הקשרים שיש לו.\n\nבידוד חברתי הוא עניין אחר.\n"
        d = self.api("/api/upload", raw=lesson.encode("utf-8"), headers={"X-Filename": urllib.parse.quote("שיעור 7.txt")})
        w = urllib.parse.quote(d["name"])
        self.assertEqual((d["upload"], d["has_text"]), ("שיעור 7.txt", False))
        self.api(f"/api/work/{w}/kind", {"kind": "single"})        # the mode, picked after the file (1.2)
        code, lines = self.wait(self.api(f"/api/work/{w}/import", {}))   # the import makes the prompt too
        self.assertEqual(code, 0, "\n".join(lines[-10:]))
        d = self.api(f"/api/work/{w}")
        self.assertTrue(d["has_text"] and d["has_prompt"])
        self.assertIn("בדידות", d["source_preview"])   # a .txt import: shown from the paragraphs
        prompt = self.api(f"/api/work/{w}/prompt")["text"]
        self.assertIn("B1", prompt)
        self.assertIn("TITLE: <the name>", prompt)   # the chat is asked to name the podcast
        self.assertTrue(store.load()["author_voice"])   # on by default: the voice layer is in the copied prompt
        self.assertIn("THE VOICE OF THIS PODCAST", prompt)
        self.assertIn("## 6. How it should sound", prompt)
        self.assertNotIn("## 5. Formal writing", prompt)   # papers and emails: not for a podcast
        self.assertLess(prompt.index("THE VOICE OF THIS PODCAST"), prompt.index("TITLE: <the name>"))
        store.save({"author_voice": False})   # kept as a setting: every later prompt follows it
        try:
            plain = self.api(f"/api/work/{w}/prompt")["text"]
            self.assertNotIn("THE VOICE OF THIS PODCAST", plain)
            self.assertIn("TITLE: <the name>", plain)
            self.assertFalse(store.load()["author_voice"])
        finally:
            store.save({"author_voice": True})
        answer = "```\nTITLE: בדידות ובידוד\n[B0]\nA: היום על בדידות.\nB: ומה זה?\n\n[B1]\nA: פער בין רצוי למצוי.\nB: והבידוד?\nA: עניין אחר.\n```\n"
        s = self.api(f"/api/work/{w}/save", {"text": answer})   # saving checks the script at once
        self.assertEqual(s["title"], "בדידות ובידוד")
        code, _ = self.wait(s)
        self.assertEqual(code, 0)      # findings are the check's result, not a failure (reported 2026-12-23 as a crash)
        d = self.api(f"/api/work/{w}")
        self.assertTrue(d["dialogue"].startswith("[B0]\nA: היום"))   # the title line and the fences are not in the script
        self.assertEqual(d["title"], "בדידות ובידוד")
        self.assertGreater(d["check"]["errors"] + d["check"]["warnings"], 0)   # a 5-turn script can be improved
        request = self.api(f"/api/work/{w}/improve")["text"]
        self.assertIn("send back the WHOLE corrected script", request)
        self.assertIn("in Hebrew", request)
        with self.assertRaises(urllib.error.HTTPError) as e:   # no key yet
            self.api(f"/api/work/{w}/audio", {})
        self.assertEqual(json.loads(e.exception.read())["error"], "nokey")
        names = [x["name"] for x in self.api("/api/state")["works"]]
        self.assertIn(d["name"], names)

    def lesson(self, filename: str, text: str = "## אחת\nפסקה ראשונה על בדידות.\n\nפסקה שנייה.\n") -> str:
        """A single file podcast: the file, then the mode (since 1.2 a new podcast's mode is picked after its files)."""
        d = self.api("/api/upload", raw=text.encode("utf-8"), headers={"X-Filename": urllib.parse.quote(filename)})
        self.api(f"/api/work/{urllib.parse.quote(d['name'])}/kind", {"kind": "single"})
        return d["name"]

    def fake_audio(self, w: Path, seconds: float = 0, sections: dict | None = None):
        """server.tools() replaced for the audio step: no Gemini request. The stand-in prints a request line, waits, and
        writes the file the renderer would (and its OUT.sections.json, given sections). -> the list the commands' arguments
        are collected in."""
        made = w / "audio_dialogue" / "dialogue_he_gemini.mp3"
        code = (f"import pathlib, time; print('[B0] 2 turns, 99 chars -> m', flush=True); time.sleep({seconds}); "
                f"p = pathlib.Path({str(made)!r}); p.parent.mkdir(exist_ok=True); p.write_bytes(b'mp3')")
        if sections:
            code += f"; p.with_suffix('.sections.json').write_text({json.dumps(sections, ensure_ascii=False)!r}, encoding='utf-8')"
        seen, real = [], (server.tools, store.keys)
        server.tools = lambda name, *args: seen.append([name, *map(str, args)]) or [sys.executable, "-c", code]
        store.keys = lambda: ["AIzaFAKE-test-key"]
        self.addCleanup(lambda: (setattr(server, "tools", real[0]), setattr(store, "keys", real[1])))
        return seen

    def script(self, name: str, sections: int, chars: int) -> Path:
        w = self.out / name
        (w / "dialogue").mkdir(parents=True, exist_ok=True)
        turn = "מילה " * (chars // 5)
        text = "".join(f"[B{s}]\nA: {turn}\nB: {turn}\n" for s in range(sections))
        (w / "dialogue" / "dialogue_he.txt").write_text(text, encoding="utf-8")
        return w

    def test_audio_cut_off_by_closing_the_app_goes_on_at_the_next_start(self):
        """tbd.md S5 (2026-12-23): closing the app while the audio is made stopped it for good. Now the job is marked in
        the podcast's notes while it runs; closing the app keeps the mark, and the next start makes the audio again (the
        renderer's cache keeps every finished request). An audio job that ends while the app runs clears the mark."""
        name = self.lesson("closed.txt")
        w = self.script(name, 2, 200)
        seen = self.fake_audio(w, seconds=30)
        job = self.app.run_action(w, "audio", {"sections": "B0,B1"})
        self.assertTrue(self.app.detail(w)["job_running"])      # the page follows it (and its timer) without a full refresh
        self.assertEqual(self.api("/api/current")["job"]["where"], {"step": 4, "work": name})   # every screen looks here
        mark = server.meta(w)["audio_job"]
        self.assertEqual((mark["session"], mark["body"]), (self.app.session, {"sections": "B0,B1"}))
        self.app.close()                                          # Quit, or an update's restart
        try:
            self.assertTrue(job.cancelled and job.ended)
            self.assertEqual(server.meta(w)["audio_job"]["session"], self.app.session)   # kept: it was cut off
        finally:
            self.app.stopping = False
        later = server.App()                                      # the next start: a new session
        later.advance(w)
        self.assertEqual(later.current.title, "Making the audio")
        self.assertIn("B0,B1", seen[-1])                          # the same request: the sample again
        self.assertIsNotNone(server.meta(w).get("audio_resumed"))
        self.assertEqual(later.detail(w)["audio_running"], True)
        later.current.cancel()
        for _ in range(100):
            if later.current.ended:
                break
            time.sleep(0.1)
        self.assertIsNone(server.meta(w).get("audio_job"))       # stopped by the user, not by closing: no resume
        self.assertIsNone(server.meta(w).get("audio_resumed"))

    def test_finished_podcast_has_chapters_in_the_file_and_on_the_page(self):
        """tbd.md S1: render_gemini.py's section times become ID3 chapters in the finished MP3 and a "jump to" list."""
        import chapters
        name = self.lesson("chapters.txt")
        w = self.script(name, 3, 200)
        sections = {"duration": 95.5, "sections": [{"label": "B0", "start": 0, "estimated": False, "ideas": ["x"]},
                                                   {"label": "B1", "start": 30.2, "estimated": True, "ideas": ["הבדידות", "הגבריות"]},
                                                   {"label": "B2", "start": 61, "estimated": False, "ideas": []}]}
        self.fake_audio(w, sections=sections)
        server.set_meta(w, title="בדידות")
        job = self.app.run_action(w, "audio", {})
        for _ in range(100):
            if job.ended:
                break
            time.sleep(0.1)
        self.assertEqual(job.code, 0, "\n".join(job.lines[-5:]))
        d = self.app.detail(w)
        self.assertEqual(d["final"], "בדידות.mp3")
        self.assertEqual([(c["title"], c["start"], c["estimated"]) for c in d["chapters"]],
                         [("פתיחה", 0, False), ("הבדידות · הגבריות", 30.2, True), ("חלק 2", 61, False)])
        self.assertEqual(chapters.read_chapters(w / d["final"]), [("פתיחה", 0, 30200), ("הבדידות · הגבריות", 30200, 61000),
                                                                  ("חלק 2", 61000, 95500)])
        self.assertTrue((w / d["final"]).read_bytes().endswith(b"mp3"))   # the audio itself untouched
        made = w / "audio_dialogue" / "dialogue_he_gemini.mp3"
        side = made.with_suffix(".sections.json")
        old = made.stat().st_mtime - 60
        os.utime(side, (old, old))                                        # an older run's times: not used
        self.assertEqual(server.add_chapters(made, w / d["final"], "t", "he"), [])

    def test_audio_makes_the_parts_that_fit_today_then_the_rest(self):
        """tbd.md M11 (2026-12-23): the audio step shows the requests the podcast needs against the requests left today;
        over the limit, "make what fits" makes whole sections now (a part to listen to) and the rest after the reset."""
        name = self.lesson("long audio.txt")
        w = self.script(name, 4, 1500)                            # ~3,000 characters a section: one request each
        seen = self.fake_audio(w)
        (store.settings_dir() / "usage.json").unlink(missing_ok=True)
        self.addCleanup(lambda: (store.settings_dir() / "usage.json").unlink(missing_ok=True))
        server.usage_add("AIzaFAKE-test-key", server.FREE_DAILY - 2)   # 2 requests left today
        plan = self.app.detail(w)["audio_plan"]
        self.assertEqual((plan["total"], plan["needed"], plan["left"], plan["fits"]), (4, 4, 2, False))
        self.assertEqual((plan["sections"], plan["part_needed"], plan["part_sections"], plan["all_sections"]), ("B0,B1", 2, 2, 4))
        job = self.app.run_action(w, "audio", {"fit": True})
        for _ in range(100):
            if job.ended:
                break
            time.sleep(0.1)
        self.assertEqual(job.code, 0)
        self.assertEqual(seen[-1][seen[-1].index("--sections") + 1], "B0,B1")
        d = self.app.detail(w)
        self.assertEqual((d["part"]["sections"], d["part"]["of"]), (2, 4))
        self.assertTrue((w / "audio_dialogue" / "part.mp3").is_file())
        self.assertNotIn("part.mp3", d["audio"])
        self.assertGreater(d["quota_until"], time.time())        # the rest: by itself after Google's reset
        self.assertIsNone(d["final"])
        self.assertEqual(server.key_usage(["AIzaFAKE-test-key"])[0]["used"], server.FREE_DAILY - 1)   # counted as printed
        server.set_meta(w, quota_until=time.time() - 1)           # the reset has passed: a new day's requests
        (store.settings_dir() / "usage.json").unlink()
        self.app.advance(w)                                       # the scheduler's tick goes on by itself
        for _ in range(100):
            if self.app.current.ended:
                break
            time.sleep(0.1)
        self.assertNotIn("--sections", seen[-1])                  # all of it fits now
        d = self.app.detail(w)
        self.assertTrue(d["final"])
        self.assertIsNone(d["part"])
        self.assertFalse((w / "audio_dialogue" / "part.mp3").exists())

    def test_improvement_loop_rounds_repeats_and_report(self):
        """2026-12-23: the improvement step looped four times on a warning no script could meet. Now each finding says how
        many checks in a row found it, the very same script pasted again is refused with a message, the rounds are
        counted (round_limit: then a report and "make it as it is"), and the report holds the findings without lesson text."""
        name = self.lesson("loop.txt")
        w = urllib.parse.quote(name)
        folder = self.out / name
        self.wait(self.api(f"/api/work/{w}/import", {}))         # the article, read: the check compares the script with it
        first = "[B0]\nA: שלום לכולם, היום נדבר על בדידות.\nB: נושא חשוב מאוד.\n"
        self.wait(self.api(f"/api/work/{w}/save", {"text": first}))
        d = self.api(f"/api/work/{w}")
        self.assertEqual(d["rounds"], 0)
        self.assertEqual(d["round_limit"], server.ROUND_LIMIT)
        self.assertTrue(d["check"]["items"])                     # a one-line script: the check finds things
        self.assertTrue(all(i["rounds"] == 1 for i in d["check"]["items"]))
        with self.assertRaises(urllib.error.HTTPError) as e:     # the chat sent back the same script
            self.api(f"/api/work/{w}/save", {"text": first.replace("\n", "\r\n") + "\n"})
        self.assertEqual(json.loads(e.exception.read())["error"], "same")
        self.assertEqual(self.api(f"/api/work/{w}")["rounds"], 1)   # it counts as a round
        self.wait(self.api(f"/api/work/{w}/save", {"text": first + "A: ועוד משפט אחד קצר.\nB: נכון.\n"}))
        d = self.api(f"/api/work/{w}")
        self.assertEqual(d["rounds"], 2)
        self.assertTrue(any(i["rounds"] == 2 for i in d["check"]["items"]))   # found again after the fix
        r = self.api(f"/api/work/{w}/check_report", {})
        self.assertIn("Findings (level, checks in a row that found it, text):", r["text"])
        self.assertIn("x2:", r["text"])
        self.assertNotIn("בדידות", r["text"])                   # no lesson text in a report
        self.assertIn("issues/new", r["issue_url"])
        self.assertTrue((folder / "dialogue" / "dialogue_he.txt").is_file())

    def test_suggestions_alone_are_not_stuck(self):
        """2026-12-23 report: after round 3 the only finding left was one new suggestion ([KEYS] a word short), and the
        page said "Still not fixed" and asked for a report. Suggestions never hold the audio back: only must-fix items
        left after the round limit are a loop. The report of a Lesson prep podcast counts its files (it said "0 paragraphs")."""
        js = (APP / "ui" / "app.js").read_text(encoding="utf-8")
        self.assertIn("const stuckLoop = (d) => !!(d.check && d.check.errors && d.rounds >= d.round_limit);", js)
        name = self.lesson("lessonreport.txt")
        detail = {"kind": "lesson", "files": ["a.pdf", "b.pdf"], "paragraphs": 0, "batches": 0,
                  "estimate": {"words": 1152, "minutes": 6.3},
                  "check": {"items": [{"level": "WARN", "text": "KEYS: only 59 words", "rounds": 1}]}}
        text = server.check_report(self.out / name, detail)
        self.assertIn("Sources: 2 file(s); script: 1152 words (about 6.3 min)", text)
        self.assertNotIn("0 paragraphs", text)

    def test_try_again_after_a_failed_audio_step(self):
        """2026-12-23: in quick mode, "Try again" after a failed audio step crashed the server (the notes' quota_until was
        null, compared with a time) and the page said "network error". Now it answers; and any server bug comes back
        as a 500 with its reason instead of a dropped connection."""
        name = self.lesson("retry.txt")
        w = urllib.parse.quote(name)
        folder = self.out / name
        server.set_meta(folder, mode="quick", quick_failed=True, quota_until=None)
        detail = {"has_text": True, "has_prompt": True, "has_dialogue": True, "check": {"errors": 0, "items": []}, "final": None}
        real = (self.app.detail, store.keys, self.app.run_action)
        started = []
        self.app.detail = lambda _w: detail
        store.keys = lambda: ["AIzaFAKE-test-key"]
        self.app.run_action = lambda *a: started.append(a[1:])
        try:
            self.assertEqual(self.api(f"/api/work/{w}/retry", {}), {"ok": True})
            self.assertEqual(started, [("audio", {"fit": True})])
            self.app.run_action = lambda *a: 1 / 0                 # a bug: an answer, not a dropped connection
            server.set_meta(folder, quick_failed=None)
            with self.assertRaises(urllib.error.HTTPError) as e:
                self.api(f"/api/work/{w}/retry", {})
            self.assertEqual(e.exception.code, 500)
            self.assertIn("ZeroDivisionError", json.loads(e.exception.read())["error"])
        finally:
            self.app.detail, store.keys, self.app.run_action = real
        lines = ["[B0] 3 turns, 99 chars -> m", 'Gemini API error 400: {"error": "API key not valid"}']
        self.assertEqual(server.requests_by_key(lines, 1), [(0, False)])   # refused: not one of the day's requests

    def test_audio_timer(self):
        """The time left of an audio job (2026-12-23): requests left x this PC's time per request (learned), the request
        in flight counted down, then the steps after the requests."""
        (store.settings_dir() / "timing.json").unlink(missing_ok=True)
        self.addCleanup(lambda: (store.settings_dir() / "timing.json").unlink(missing_ok=True))
        self.assertEqual(server.req_seconds(), server.REQ_SECONDS)
        server.timing_add([40, 40])
        self.assertEqual(server.req_seconds(), 40)
        job = server.Job("Making the audio", ["x"], APP, {})
        self.assertIsNone(server.audio_eta_left(job))                 # no estimate given: none shown
        job.eta_info = {"requests": 3, "after": 30}
        self.assertAlmostEqual(server.audio_eta_left(job), 3 * 40 + 30, delta=2)
        job.lines += ["[B0,B1] 9 turns, 3412 chars -> m", "  250 s of audio in 50 s"]
        job.req_started, job.req_done_at = time.time() - 60, time.time()
        self.assertAlmostEqual(server.audio_eta_left(job), 2 * 50 + 30, delta=2)   # this run's own pace
        job.lines += ["  240 s of audio in 50 s", "  200 s of audio in 50 s"]
        job.req_done_at = time.time() - 20
        self.assertAlmostEqual(server.audio_eta_left(job), 15, delta=1)            # the steps after: never under 15 s
        self.assertGreater(server.after_seconds(10, listen_check=True), server.after_seconds(10))

    def test_report_can_carry_the_article_and_script(self):
        """2026-12-23: a problem report can include the article's text and the script (a box, on by default), so the
        author can reproduce the problem. The form takes text only (no file without a Google sign-in), at most 50,000
        characters a cell: the text goes in "source" rows of 40,000, each naming its report. Never in the GitHub link."""
        name = self.lesson("attach.txt", "## אחת\nפסקה ראשונה על בדידות.\n\nפסקה שנייה.\n")
        w = urllib.parse.quote(name)
        folder = self.out / name
        self.wait(self.api(f"/api/work/{w}/import", {}))
        (folder / "dialogue").mkdir(exist_ok=True)
        (folder / "dialogue" / "dialogue_he.txt").write_text("[B0]\nA: שלום.\nB: שלום לך.\n", encoding="utf-8")
        src = server.report_source(folder)
        self.assertIn("=== THE ARTICLE (as the tools read it) ===\n[P1] ", src)
        self.assertIn("=== THE SCRIPT ===\n[B0]", src)
        self.assertNotIn("attach.txt", src)                         # no file names
        rows = []
        real = (server.post_form, server.form_config)
        server.form_config = lambda: {"form_url": "x", "field": "e", "report_field": "r"}
        server.post_form = lambda fields, done=None: rows.append(fields) or True
        try:
            self.assertTrue(server.send_report("the report"))
            self.assertEqual(rows, [{"e": "report", "r": "the report"}])   # the box off: the report alone
            rows.clear()
            self.assertTrue(server.send_report("the report", "x" * (server.SOURCE_CHUNK + 5)))
            self.assertEqual([r["e"] for r in rows], ["report", "source", "source"])
            rid = rows[0]["r"].split(":")[0]
            self.assertTrue(rows[1]["r"].startswith(rid + ", part 1 of 2\n") and rows[2]["r"].startswith(rid + ", part 2 of 2\n"))
            r = self.api(f"/api/work/{w}/check_report", {})
            self.assertEqual(r["attach_chars"], len(src))
            self.assertNotIn("בדידות", urllib.parse.unquote(r["issue_url"]))   # the public link: never the text
            rows.clear()
            self.api(f"/api/work/{w}/check_report", {"send": True, "attach": True})
            self.assertIn("source", [r["e"] for r in rows])
            import base64                                                # screenshots: checked, cut into parts
            jpeg = base64.b64encode(bytes([0xFF, 0xD8, 0xFF]) + b"x" * 50000).decode()
            self.assertEqual(server.clean_shots([jpeg, "not base64!", base64.b64encode(b"GIF89a").decode(),
                                                 "data:image/jpeg;base64," + jpeg, jpeg, jpeg]), [jpeg, jpeg, jpeg])
            rows.clear()
            self.api(f"/api/work/{w}/check_report", {"send": True, "attach": False, "images": [jpeg]})
            self.assertEqual([r["e"] for r in rows], ["report", "screenshot", "screenshot"])   # 66,668 characters: 2 parts
            self.assertIn("1 screenshot(s) in 'screenshot' rows", rows[0]["r"])
            self.assertTrue(rows[2]["r"].split(chr(10), 1)[0].endswith(", screenshot 1 of 1, part 2 of 2"))
        finally:
            server.post_form, server.form_config = real

    def test_semesters_on_the_server(self):
        """Beta (2026-12-23): the state lists the semesters only with beta on; a new podcast goes into the semester the page
        shows; organise moves a podcast to a semester, and its course joins that semester's courses."""
        import semesters
        real = os.environ.get("PODCASTER_BETA")
        os.environ["PODCASTER_BETA"] = "1"
        try:
            st = self.api("/api/state")
            cur = st["semesters"]["current"]
            self.assertIn(cur, [s["id"] for s in st["semesters"]["semesters"]])
            g = self.api("/api/semesters/add", {})                 # the next semester, now the one shown
            nxt = g["active"]
            self.assertNotEqual(nxt, cur)
            name = self.lesson("semester lesson.txt")
            w = urllib.parse.quote(name)
            self.assertEqual(self.api(f"/api/work/{w}")["semester"], nxt)
            self.api("/api/semesters/rename", {"id": nxt, "name": "סמסטר ב' (שלי)"})
            d = self.api(f"/api/work/{w}/organise", {"course": "Methods", "tags": "", "semester": cur})
            self.assertEqual((d["semester"], d["course"]), (cur, "Methods"))
            g = self.api("/api/semesters/select", {"id": ""})
            sems = {s["id"]: s for s in g["semesters"]}
            self.assertIn("Methods", sems[cur]["courses"])
            self.assertEqual(sems[nxt]["name"], "סמסטר ב' (שלי)")
            self.assertEqual(g["active"], "")
            os.environ["PODCASTER_BETA"] = "0"
            self.assertTrue(self.api("/api/state")["semesters"])       # released in 1.2: shown on every channel
        finally:
            if real is None:
                os.environ.pop("PODCASTER_BETA", None)
            else:
                os.environ["PODCASTER_BETA"] = real
            (self.out / semesters.FILE).unlink(missing_ok=True)

    def test_translated_terms(self):
        """2026-12-23: students said terms translated word by word miss the point. When the podcast's language isn't the
        article's, the chat lists its translated terms after the script (kept in the notes, not in the script); per
        language pair the user chooses once, before its first audio, to translate them or say the article's own term
        (with the translation in brackets the first time). Only the text the voices get changes."""
        answer = ("TITLE: בדידות\n[B0]\nA: {T:العزلة الاجتماعية} العزلة الاجتماعية تؤذي القلب.\nB: نعم، والعزلة الاجتماعية خطيرة.\n"
                  "\nTERMS\nالعزلة الاجتماعية = בידוד חברתי\n- الدعم = תמיכה\n")
        title, text = server.split_title(answer)
        pairs, script = server.split_terms(text)
        self.assertEqual(pairs, [["العزلة الاجتماعية", "בידוד חברתי"], ["الدعم", "תמיכה"]])
        self.assertNotIn("TERMS", script)
        said = server.swap_terms(script, pairs)
        self.assertIn("A: {T:العزلة الاجتماعية} בידוד חברתי (العزلة الاجتماعية) تؤذي", said)   # first time: both, the mark kept
        self.assertIn("B: نعم، وבידוד חברתי خطيرة.", said)                                      # then the article's own
        self.assertIn("[B0]", said)
        self.assertEqual(server.split_terms("[B0]\nA: hi\n"), ([], "[B0]\nA: hi\n"))
        self.assertEqual(server.text_language("בדידות חברתית אצל גברים, Smith 2020"), "he")

        name = self.lesson("terms.txt", "## אחת\nבידוד חברתי פוגע בלב, כך לפי המחקר.\n\nפסקה שנייה על תמיכה.\n")
        w = urllib.parse.quote(name)
        folder = self.out / name
        self.wait(self.api(f"/api/work/{w}/import", {}))
        store.save({"podcast_lang": "ar", "term_pairs": {}})
        try:
            self.assertIn("TERMS", server.full_prompt(folder))           # Hebrew article, Arabic podcast: the list is asked for
            self.wait(self.api(f"/api/work/{w}/save", {"text": answer}))
            d = self.api(f"/api/work/{w}")
            self.assertEqual(d["terms"], {"pair": "he>ar", "choice": None, "count": 2})
            self.assertNotIn("TERMS", d["dialogue"])
            real = store.keys
            store.keys = lambda: ["AIzaFAKE-test-key"]
            try:
                with self.assertRaises(ValueError) as e:                 # no audio before the choice
                    self.app.run_action(folder, "audio", {})
                self.assertEqual(str(e.exception), "terms")
                self.assertIsNone(self.app.quick_next(folder))           # quick mode waits too
                store.save({"term_pairs": {"he>ar": False}})             # off: the article's own terms
                cmd = server.audio_command(self.app, folder, ["dialogue", "--work", folder, "--language", "ar",
                                                              "--voice-a", "Sulafat", "--voice-b", "Achird", "--sections", "B0"])
                self.assertEqual(Path(cmd[1]).name, "render_gemini.py")
                self.assertTrue(cmd[2].endswith("dialogue_ar.terms.txt"))
                self.assertIn("בידוד חברתי (العزلة الاجتماعية)", Path(cmd[2]).read_text(encoding="utf-8"))
                self.assertEqual(cmd[cmd.index("--sections") + 1], "B0")
                self.assertTrue(cmd[cmd.index("--out") + 1].endswith("dialogue_ar_gemini.mp3"))
                store.save({"term_pairs": {"he>ar": True}})              # on: translated, the script as written
                cmd = server.audio_command(self.app, folder, ["dialogue", "--work", folder, "--language", "ar",
                                                              "--voice-a", "Sulafat", "--voice-b", "Achird"])
                self.assertEqual(Path(cmd[1]).name, "run_pipeline.py")
            finally:
                store.keys = real
            self.assertEqual(store.save({"term_pairs": {"he>ar": 0, 5: True, "x" * 20: True}})["term_pairs"], {"he>ar": False})
        finally:
            store.save({"podcast_lang": "he", "term_pairs": {}})

    def test_my_world_in_the_prompt(self):
        """Beta (2026-12-23): "My world", the user's words about their life, go into a podcast's prompt as a light touch
        for everyday examples; only in beta, never in a summary's prompt; cleaned when saved."""
        saved = store.save({"my_world": ["  nursing ", "nursing", "football", "x" * 60, "", *[f"t{i}" for i in range(20)]]})
        self.assertEqual(saved["my_world"][:3], ["nursing", "football", "x" * 40])
        self.assertEqual(len(saved["my_world"]), 15)
        name = self.lesson("world.txt")
        w = urllib.parse.quote(name)
        folder = self.out / name
        self.wait(self.api(f"/api/work/{w}/import", {}))
        real = os.environ.get("PODCASTER_BETA")
        try:
            store.save({"my_world": ["nursing", "football"]})
            os.environ["PODCASTER_BETA"] = "1"
            text = server.full_prompt(folder)
            self.assertIn("THE LISTENER'S WORLD (use lightly): the listener's life includes: nursing; football.", text)
            self.assertIn("never mention this list", text)
            server.set_meta(folder, kind="summary")                                    # a summary keeps to the article
            self.assertNotIn("THE LISTENER'S WORLD", server.full_prompt(folder))
            server.set_meta(folder, kind=None)
            os.environ["PODCASTER_BETA"] = "0"
            self.assertIn("THE LISTENER'S WORLD", server.full_prompt(folder))     # released in 1.2: every channel
            os.environ["PODCASTER_BETA"] = "1"
            store.save({"my_world": []})
            self.assertNotIn("THE LISTENER'S WORLD", server.full_prompt(folder))       # no words: nothing added
        finally:
            if real is None:
                os.environ.pop("PODCASTER_BETA", None)
            else:
                os.environ["PODCASTER_BETA"] = real
            store.save({"my_world": []})

    def test_finding_keys_ignore_the_numbers(self):
        self.assertEqual(server.finding_key("KEYS: 61 words is 18% of the dialogue\n  turn 3"),
                         server.finding_key("KEYS: 55 words is 16% of the dialogue"))
        c = {"items": [{"level": "WARN", "text": "KEYS: 50 words is 15%"}, {"level": "ERROR", "text": "B1: new"}]}
        server.mark_repeats(c, {"items": [{"level": "WARN", "text": "KEYS: 61 words is 18%", "rounds": 2}]})
        self.assertEqual([i["rounds"] for i in c["items"]], [3, 1])

    def test_prompt_saved_as_a_file_whole(self):
        """2026-12-23: a 49,000-character prompt reached three chats cut at 32,000 characters after copy and paste. The
        "Save as a file" link gives the very same text as Copy, whole, to attach in the chat."""
        name = self.lesson("long prompt.txt")
        w = urllib.parse.quote(name)
        folder = self.out / name
        (folder / "dialogue").mkdir(parents=True, exist_ok=True)
        body = "## OUTPUT LANGUAGE: ENGLISH\n" + "שורה ארוכה מהמקור. " * 3000 + "\nREMINDER: write the script in English only.\n"
        (folder / "dialogue" / "prompt.md").write_text(body, encoding="utf-8")
        copied = self.api(f"/api/work/{w}/prompt")["text"]
        self.assertGreater(len(copied), 50000)
        self.assertEqual(self.api(f"/api/work/{w}")["prompt_chars"], len(copied))
        with self.assertRaises(urllib.error.HTTPError) as e:             # the token is needed in the address
            urllib.request.urlopen(f"{self.base}/api/work/{w}/prompt.txt")
        self.assertEqual(e.exception.code, 403)
        with urllib.request.urlopen(f"{self.base}/api/work/{w}/prompt.txt?t={self.app.token}") as r:
            self.assertIn("attachment", r.headers["Content-Disposition"])
            self.assertIn("prompt.txt", r.headers["Content-Disposition"])
            self.assertEqual(r.read().decode("utf-8-sig"), copied)      # the same text as Copy, whole

    def test_same_file_under_another_name_is_not_read_again(self):
        first = self.lesson("article.txt", "## Same\nThe very same article text.\n")
        code, _ = self.wait(self.api(f"/api/work/{urllib.parse.quote(first)}/import", {}))
        self.assertEqual(code, 0)
        second = self.lesson("renamed copy.txt", "## Same\nThe very same article text.\n")
        d = self.api(f"/api/work/{urllib.parse.quote(second)}")
        self.assertEqual(d["same_as"]["name"], first)
        code, lines = self.wait(self.api(f"/api/work/{urllib.parse.quote(second)}/reuse_from", {"source": first}))
        self.assertEqual(code, 0, lines)
        d = self.api(f"/api/work/{urllib.parse.quote(second)}")
        self.assertTrue(d["has_text"] and d["has_prompt"])
        self.assertFalse(any("import_text.py" in ln for ln in lines))   # nothing was read again
        other = self.lesson("different.txt", "## Other\nA different article.\n")
        self.assertIsNone(self.api(f"/api/work/{urllib.parse.quote(other)}")["same_as"])

    def test_rename_and_another_podcast_from_the_same_article(self):
        name = self.lesson("lesson 9.txt")
        w = urllib.parse.quote(name)
        self.wait(self.api(f"/api/work/{w}/import", {}))
        folder = self.out / name
        (folder / "dialogue").mkdir(exist_ok=True)
        (folder / "dialogue" / "dialogue_he.txt").write_text("[B0]\nA: שלום.\n", encoding="utf-8")
        (folder / "audio_dialogue").mkdir(exist_ok=True)
        (folder / "old name.mp3").write_bytes(b"ID3")
        server.set_meta(folder, title="old name", final="old name.mp3")
        d = self.api(f"/api/work/{w}/rename", {"title": 'New: "name"?'})
        self.assertEqual((d["title"], d["final"]), ('New: "name"?', "New name.mp3"))
        self.assertTrue((folder / "New name.mp3").is_file())
        s = self.api(f"/api/work/{w}/another", {})
        code, _ = self.wait(s)
        self.assertEqual(code, 0)
        new = self.out / s["work"]
        self.assertTrue((new / "clean" / "paragraphs.json").is_file())    # the article came along
        self.assertTrue((new / "dialogue" / "prompt.md").is_file())       # and a fresh prompt was made
        self.assertFalse((new / "dialogue" / "dialogue_he.txt").exists())  # but not the script,
        self.assertFalse(list(new.glob("*.mp3")))                          # nor the audio
        self.assertNotIn("title", server.meta(new))

    def test_problem_report_keeps_out_names_keys_and_text(self):
        job = self.app.start("Importing the text", [sys.executable, "-c",
            "import sys, pathlib; print('reading ' + str(pathlib.Path.home() / 'Documents' / 'שיעור 6.pdf'));"
            "print('key ' + 'AIza' + 'SyA1234567890abcdefghijklmnopqrstuv'); print('ERROR B1: \u05e9\u05dc\u05d5\u05dd \u05e2\u05d5\u05dc\u05dd, \"a quoted line from the script\"');"
            "sys.exit(3)"], APP)
        code, _ = self.wait({"id": job.id})
        self.assertEqual(code, 3)
        r = self.api(f"/api/job/{job.id}/report", {"step": "1"})
        text = r["text"]
        self.assertIn("Exit code: 3", text)
        for secret in (str(Path.home()), "שיעור", "AIzaSy", "שלום", "a quoted line"):
            self.assertNotIn(secret, text)
        self.assertTrue(r["issue_url"].startswith("https://github.com/edenlavi1-sketch/podcaster/issues/new?"))
        self.assertFalse(r["can_send"])   # no form set: no send button
        self.assertFalse(self.api(f"/api/job/{job.id}/report/send", {"step": "1"})["sent"])
        sent, real = [], server.post_form
        server.post_form = lambda fields, done=None: sent.append(fields) or True
        cfg = Path(TMP.name) / "form-report.json"
        cfg.write_text(json.dumps({"form_url": "http://x/formResponse", "field": "entry.1", "report_field": "entry.4"}),
                       encoding="utf-8")
        os.environ["PODCASTER_COUNTER_CONFIG"] = str(cfg)
        try:
            self.assertTrue(self.api(f"/api/job/{job.id}/report", {"step": "1"})["can_send"])
            self.assertTrue(self.api(f"/api/job/{job.id}/report/send", {"step": "1"})["sent"])
        finally:
            server.post_form = real
            os.environ["PODCASTER_COUNTER_CONFIG"] = str(NO_FORM)
        self.assertEqual([set(f) for f in sent], [{"entry.1", "entry.4"}])
        self.assertEqual((sent[0]["entry.1"], sent[0]["entry.4"]), ("report", text))   # exactly what the user saw

    def test_rating_halves_and_the_form_row(self):
        name = self.lesson("rated.txt")
        w = urllib.parse.quote(name)
        for bad in (0, 5.5, 3.3, "x"):
            with self.assertRaises(urllib.error.HTTPError):
                self.api(f"/api/work/{w}/rate", {"stars": bad})
        sent = []
        real = server.post_form
        server.post_form = lambda fields, done=None: sent.append(fields) or True
        cfg = Path(TMP.name) / "form.json"
        cfg.write_text(json.dumps({"form_url": "http://x/formResponse", "field": "entry.1", "rating_field": "entry.2",
                                   "comment_field": "entry.3"}), encoding="utf-8")
        os.environ["PODCASTER_COUNTER_CONFIG"] = str(cfg)
        try:
            r = self.api(f"/api/work/{w}/rate", {"stars": 2.5, "comment": "the second part was too fast"})
        finally:
            server.post_form = real
            os.environ["PODCASTER_COUNTER_CONFIG"] = str(NO_FORM)
        self.assertTrue(r["sent"])
        self.assertEqual(sent, [{"entry.1": "rating", "entry.2": "2.5", "entry.3": "the second part was too fast"}])
        d = self.api(f"/api/work/{w}")
        self.assertEqual((d["rating"], d["rating_comment"]), (2.5, "the second part was too fast"))

    def test_unfinished_podcast_deleted_while_its_step_runs(self):
        name = self.lesson("half done.txt")
        w, folder = urllib.parse.quote(name), self.out / name
        # a step of this podcast that would run for a minute (a tool reading the text, say)
        job = self.app.start("Importing the text", [sys.executable, "-c", "import time; time.sleep(60)"], folder)
        time.sleep(0.5)
        with self.assertRaises(urllib.error.HTTPError) as e:     # without "stop": refused, as before
            self.api(f"/api/work/{w}/delete", {"what": "podcast"})
        self.assertEqual(e.exception.code, 409)
        with self.assertRaises(urllib.error.HTTPError):          # the audio only: never stops a step
            self.api(f"/api/work/{w}/delete", {"what": "audio", "stop": True})
        t0 = time.time()
        self.api(f"/api/work/{w}/delete", {"what": "podcast", "stop": True})
        self.assertLess(time.time() - t0, 15)
        self.assertTrue(job.cancelled and job.ended is not None)
        self.assertFalse(folder.exists())
        self.assertIn(name, [x["work"] for x in self.api("/api/bin")["bin"]])   # in the bin, restorable

    def test_delete_audio_then_the_podcast_and_its_text_is_kept(self):
        text = "## Kept\nAn article that will be deleted and uploaded again.\n"
        name = self.lesson("to delete.txt", text)
        w = urllib.parse.quote(name)
        self.wait(self.api(f"/api/work/{w}/import", {}))
        folder = self.out / name
        (folder / "audio_dialogue").mkdir(exist_ok=True)
        (folder / "audio_dialogue" / "dialogue_he_gemini.mp3").write_bytes(b"ID3")
        (folder / "x.mp3").write_bytes(b"ID3")
        server.set_meta(folder, final="x.mp3", title="to delete")
        d = self.api(f"/api/work/{w}/delete", {"what": "audio"})
        self.assertIsNone(d["final"])
        self.assertFalse((folder / "x.mp3").exists() or (folder / "audio_dialogue").exists())
        self.assertTrue((folder / "clean" / "paragraphs.json").is_file())   # the podcast stays
        self.api(f"/api/work/{w}/delete", {"what": "podcast"})
        self.assertFalse(folder.exists())
        self.assertNotIn(name, [x["name"] for x in self.api("/api/state")["works"]])
        again = self.lesson("same article, new name.txt", text)               # the same file, later, another name
        d = self.api(f"/api/work/{urllib.parse.quote(again)}")
        self.assertTrue(d["same_as"]["deleted"])
        self.assertTrue(d["same_as"]["name"].startswith(".library/"))
        code, lines = self.wait(self.api(f"/api/work/{urllib.parse.quote(again)}/reuse_from", {"source": d["same_as"]["name"]}))
        self.assertEqual(code, 0, lines)
        self.assertTrue(self.api(f"/api/work/{urllib.parse.quote(again)}")["has_text"])
        with self.assertRaises(urllib.error.HTTPError):   # nothing outside the library
            self.api(f"/api/work/{urllib.parse.quote(again)}/reuse_from", {"source": ".library/../../x"})

    def test_a_sample_counts_only_for_its_script(self):
        name = self.lesson("sampled.txt")
        w = urllib.parse.quote(name)
        self.wait(self.api(f"/api/work/{w}/import", {}))
        folder = self.out / name
        s = self.api(f"/api/work/{w}/save", {"text": "[B0]\nA: שלום לכולם.\nB: היום על בדידות.\n"})
        self.wait(s)
        (folder / "audio_dialogue").mkdir(exist_ok=True)
        (folder / "audio_dialogue" / "sample.mp3").write_bytes(b"ID3")
        server.set_meta(folder, sample="sample.mp3", sample_script=server.script_sha(folder / "dialogue" / "dialogue_he.txt"))
        self.assertEqual(self.api(f"/api/work/{w}")["sample"], "sample.mp3")
        (folder / "dialogue" / "dialogue_he.txt").write_text("[B0]\nA: נוסח אחר.\n", encoding="utf-8")   # changed outside
        self.assertIsNone(self.api(f"/api/work/{w}")["sample"])
        server.set_meta(folder, sample_script=server.script_sha(folder / "dialogue" / "dialogue_he.txt"))
        s = self.api(f"/api/work/{w}/save", {"text": "[B0]\nA: ועוד נוסח, שנשמר באפליקציה.\n"})   # changed in the app
        self.wait(s)
        self.assertIsNone(self.api(f"/api/work/{w}")["sample"])
        self.assertFalse((folder / "audio_dialogue" / "sample.mp3").exists())

    def test_download_runs_beside_the_tools_and_the_check_waits_for_it(self):
        dl = self.app.start("Downloading the extra tools", [sys.executable, "-c",
                            "import time; print('PROGRESS canary 50 100', flush=True); time.sleep(30)"], APP, background=True)
        try:
            for _ in range(50):
                st = self.api("/api/state")
                if st["download"] and st["download"]["progress"]:
                    break
                time.sleep(0.1)
            self.assertEqual(st["download"]["progress"], {"id": "canary", "done": 50, "total": 100})
            job = self.app.start("a tool job", [sys.executable, "-c", "print('ok')"], APP)   # not blocked by the download
            self.assertEqual(self.wait({"id": job.id})[0], 0)
            with self.assertRaises(urllib.error.HTTPError) as e:    # the check would test tools still arriving
                self.api("/api/doctor", {})
            self.assertEqual(json.loads(e.exception.read())["error"], "downloading")
        finally:
            dl.cancel()
            self.wait({"id": dl.id})

    def test_bin_restore_and_delete_forever(self):
        name = self.lesson("binned.txt")
        w = urllib.parse.quote(name)
        self.wait(self.api(f"/api/work/{w}/import", {}))
        folder = self.out / name
        (folder / "audio_dialogue").mkdir(exist_ok=True)
        (folder / "audio_dialogue" / "dialogue_he_gemini.mp3").write_bytes(b"ID3")
        (folder / "binned.mp3").write_bytes(b"ID3")
        server.set_meta(folder, final="binned.mp3", title="binned")
        self.api(f"/api/work/{w}/delete", {"what": "audio"})
        items = self.api("/api/bin")["bin"]
        audio = next(x for x in items if x["work"] == name and x["kind"] == "audio")
        self.assertEqual(self.api("/api/state")["bin"], len(items))
        self.api("/api/bin/restore", {"id": audio["id"]})          # the audio comes back, and is the finished file again
        self.assertEqual(self.api(f"/api/work/{w}")["final"], "binned.mp3")
        self.api(f"/api/work/{w}/delete", {"what": "podcast"})
        self.assertNotIn(name, [x["name"] for x in self.api("/api/state")["works"]])   # not on the main page
        pod = next(x for x in self.api("/api/bin")["bin"] if x["work"] == name and x["kind"] == "podcast")
        (self.out / name).mkdir()                                   # the name is taken meanwhile
        r = self.api("/api/bin/restore", {"id": pod["id"]})
        self.assertEqual(r["work"], name + "-restored")
        self.assertEqual(self.api(f"/api/work/{urllib.parse.quote(r['work'])}")["final"], "binned.mp3")
        (self.out / name).rmdir()
        self.api(f"/api/work/{urllib.parse.quote(r['work'])}/delete", {"what": "podcast"})
        pod = next(x for x in self.api("/api/bin")["bin"] if x["work"] == r["work"])
        self.api("/api/bin/delete", {"id": pod["id"]})
        self.assertNotIn(pod["id"], [x["id"] for x in self.api("/api/bin")["bin"]])
        with self.assertRaises(urllib.error.HTTPError):
            self.api("/api/bin/restore", {"id": "../../x"})

    def wait_idle(self, seconds=60):
        """Until no tool job runs and none is about to start (quick mode starts the next step a moment after the last)."""
        quiet = 0
        for _ in range(seconds * 5):
            busy = self.app.current and self.app.current.ended is None
            quiet = 0 if busy else quiet + 1
            if quiet >= 5:
                return
            time.sleep(0.2)
        self.fail("jobs kept running")

    def test_quick_mode_runs_every_step_that_needs_no_one(self):
        store.save({"quick_mode": True})
        try:
            name = self.lesson("quick one.txt")          # the upload alone starts the reading, then the prompt
            w = urllib.parse.quote(name)
            self.wait_idle()
            d = self.api(f"/api/work/{w}")
            self.assertEqual(d["mode"], "quick")
            self.assertTrue(d["has_text"] and d["has_prompt"])
            self.assertFalse(d["has_dialogue"])              # the user's turn: nothing more runs by itself
            s = self.api(f"/api/work/{w}/save", {"text": "[B0]\nA: שלום לכולם, היום נדבר על בדידות.\nB: נושא חשוב.\n"})
            self.wait_idle()
            d = self.api(f"/api/work/{w}")
            self.assertIsNotNone(d["check"])                 # checked by itself
            self.assertIsNone(d["final"])                    # no key: the audio waits for the user
            store.save({"quick_mode": False})
            other = self.lesson("detailed one.txt")
            self.assertEqual(self.api(f"/api/work/{urllib.parse.quote(other)}")["mode"], "detailed")
            self.assertFalse(self.api(f"/api/work/{urllib.parse.quote(other)}")["has_text"])   # nothing started
            self.assertEqual(self.api(f"/api/work/{w}/mode", {"mode": "detailed"})["mode"], "detailed")
            self.api(f"/api/work/{w}/mode", {"mode": "quick"})
            s = self.api(f"/api/work/{w}/another", {})
            self.wait_idle()
            self.assertEqual(self.api(f"/api/work/{urllib.parse.quote(s['work'])}")["mode"], "quick")   # its parent's mode
        finally:
            store.save({"quick_mode": False})

    def test_quick_mode_stops_on_a_real_failure(self):
        store.save({"quick_mode": True})
        try:
            name = self.lesson("broken.pdf", "%PDF-1.7\nnot a pdf\n")
            self.wait_idle()
            d = self.api(f"/api/work/{urllib.parse.quote(name)}")
            self.assertTrue(d["quick_failed"])
            self.assertFalse(d["has_text"])
            self.app.advance()                                  # the scheduler's tick: it doesn't try again by itself
            self.assertTrue(self.app.current.ended is not None)
        finally:
            store.save({"quick_mode": False})

    def fake_gemini(self, *answers: str) -> list:
        """server.tools() replaced for tools/ask_gemini.py only (the check and the rest run for real): the stand-in writes
        the next of ANSWERS where the answer goes. -> the list of each call's arguments."""
        seen, real, left = [], (server.tools, store.keys), list(answers)

        def tools(name, *args):
            if name != "ask_gemini.py":
                return real[0](name, *args)
            a = dict(zip(map(str, args[::2]), map(str, args[1::2])))
            seen.append(a)
            code = f"import pathlib; pathlib.Path({a['--out']!r}).write_text({left.pop(0)!r}, encoding='utf-8'); print('Answer saved')"
            return [sys.executable, "-c", code]
        server.tools = tools
        store.keys = lambda: ["AIzaFAKE-test-key"]
        self.addCleanup(lambda: (setattr(server, "tools", real[0]), setattr(store, "keys", real[1])))
        return seen

    def test_auto_prompt_writes_saves_checks_and_improves(self):
        """Auto prompt (design-embedded-ai.md): Gemini gets the prompt with the user's key, and its answer is saved as a pasted
        one (the title, the check); the improvement request continues the script's conversation, seeded from the prompt and
        the script when the script came from a chat by hand. The same text sent back is a failure the page can show."""
        name = self.lesson("auto.txt")
        w, q = self.out / name, urllib.parse.quote(name)
        self.wait(self.api(f"/api/work/{q}/import", {}))
        with self.assertRaises(urllib.error.HTTPError) as e:   # no key: nothing is sent
            self.api(f"/api/work/{q}/auto", {"what": "script"})
        self.assertEqual(json.loads(e.exception.read())["error"], "nokey")
        script = "TITLE: בדידות בקצרה\n[B0]\nA: שלום לכולם, היום נדבר על בדידות.\nB: נושא חשוב.\n"
        better = "TITLE: בדידות בקצרה\n[B0]\nA: שלום לכולם, היום נדבר על בדידות ועל מה שעוזר.\nB: נושא חשוב מאוד.\n"
        seen = self.fake_gemini(script, better, better)
        job = self.api(f"/api/work/{q}/auto", {"what": "script"})
        self.assertEqual(job["where"], {"step": 2, "work": name})
        code, _ = self.wait(job)
        self.assertEqual(code, 0)
        self.wait_idle()
        d = self.api(f"/api/work/{q}")
        self.assertTrue(d["has_dialogue"])
        self.assertEqual(d["title"], "בדידות בקצרה")
        self.assertIsNotNone(d["check"])                                   # checked as a pasted answer is
        self.assertEqual(Path(seen[0]["--prompt-file"]).read_text(encoding="utf-8"), self.api(f"/api/work/{q}/prompt")["text"])
        self.assertFalse(Path(seen[0]["--chat"]).exists())                  # a new conversation (the stand-in writes none)
        self.assertTrue(d["check"]["errors"] + d["check"]["warnings"] > 0)   # a 2-turn script: something to improve
        code, _ = self.wait(self.api(f"/api/work/{q}/auto", {"what": "improve"}))
        self.assertEqual(code, 0)
        self.wait_idle()
        chat = json.loads(Path(seen[1]["--chat"]).read_text(encoding="utf-8"))
        self.assertEqual([m["role"] for m in chat], ["user", "model"])     # seeded: the prompt, then the script as it was
        self.assertTrue(chat[1]["text"].startswith("TITLE: בדידות בקצרה\n\n[B0]"))
        self.assertIn("send back the WHOLE corrected script", Path(seen[1]["--prompt-file"]).read_text(encoding="utf-8"))
        self.assertIn("ועל מה שעוזר", (w / "dialogue" / "dialogue_he.txt").read_text(encoding="utf-8"))
        self.assertEqual(self.api(f"/api/work/{q}")["rounds"], 1)
        code, lines = self.wait(self.api(f"/api/work/{q}/auto", {"what": "improve"}))   # the same script again
        self.assertEqual(code, 1)
        self.assertIn(server.AUTO_SAVE_ERRORS["same"], lines)

    def test_auto_prompt_in_quick_mode_only_for_podcasts_started_with_it(self):
        """Quick mode sends the prompt by itself when the podcast was started with Auto prompt on (Settings) and a key is
        set; a podcast started before (no mark) still waits for the user, so no old podcast spends requests by surprise."""
        name = self.lesson("quick auto.txt")
        w = self.out / name
        self.wait(self.api(f"/api/work/{urllib.parse.quote(name)}/import", {}))
        self.assertIs(server.meta(w).get("auto"), True)                   # Settings' default: on, marked at the upload
        server.set_meta(w, mode="quick", auto=None)                         # as a podcast started before Auto prompt
        real = store.keys
        store.keys = lambda: ["AIzaFAKE-test-key"]
        self.addCleanup(lambda: setattr(store, "keys", real))
        self.assertIsNone(self.app.quick_next(w))                          # started without the mark
        server.set_meta(w, auto=True)
        self.assertEqual(self.app.quick_next(w), ("auto", {"what": "script"}))
        store.keys = lambda: []
        self.assertIsNone(self.app.quick_next(w))                          # no key: the user's turn, as before
        self.assertTrue(store.DEFAULTS["auto_prompt"])
        self.assertIs(store.save({"auto_prompt": 0})["auto_prompt"], False)
        store.save({"auto_prompt": True})

    def test_daily_limit_waits_then_resumes(self):
        msg = ("Gemini's daily request limit is used up on the key (resets in 2h3m4s). Every finished request is cached: "
               "run the same command again after the reset")
        until = server.quota_reset(msg)
        self.assertAlmostEqual(until - time.time(), 2 * 3600 + 3 * 60 + 4 + 300, delta=5)
        self.assertGreater(server.quota_reset("no time given"), time.time())
        name = self.lesson("quota.txt")
        folder = self.out / name
        job = self.app.start("Making the audio", [sys.executable, "-c", f"import sys; print({msg!r}); sys.exit(1)"], APP)
        job.where = {"step": 4, "work": name}
        self.wait({"id": job.id})
        self.assertGreater(server.meta(folder).get("quota_until", 0), time.time())   # waiting for the reset
        self.assertIsNotNone(self.api(f"/api/work/{urllib.parse.quote(name)}")["quota_until"])

    def test_organise_search_voices_and_phone(self):
        name = self.lesson("organised.txt", "## Topic\nAn article about migratory birds and their routes.\n")
        w = urllib.parse.quote(name)
        d = self.api(f"/api/work/{w}/organise", {"course": "Ornithology 101", "tags": "birds, exam , "})
        self.assertEqual((d["course"], d["tags"]), ("Ornithology 101", ["birds", "exam"]))
        self.api(f"/api/work/{w}/listened", {"value": True})
        self.assertTrue(self.api(f"/api/work/{w}")["listened"])
        self.assertIn(name, self.api("/api/search?q=ornithology")["names"])
        self.assertNotIn(name, self.api("/api/search?q=volcano")["names"])
        v = self.api("/api/voices")
        self.assertEqual(v["voices"][0]["name"], "Sulafat")
        self.assertEqual(len(v["voices"]), 30)
        with self.assertRaises(urllib.error.HTTPError):
            self.api("/api/voices/sample", {"voice": "NoSuchVoice"})
        url = self.api("/api/phone", {"on": True})["url"]
        token = url.split("#t=")[1]
        port = int(url.split(":")[2].split("/")[0])
        req = urllib.request.Request(f"http://127.0.0.1:{port}/api/state", headers={"X-Token": token})
        self.assertIn("works", json.loads(urllib.request.urlopen(req, timeout=20).read()))   # the phone's token works
        self.api("/api/phone", {"on": False})
        self.assertFalse(self.app.token_ok(token))                                           # and stops with it

    def test_audio_is_sent_in_parts_for_seeking(self):
        name = self.lesson("seek.txt")
        folder = self.out / name
        (folder / "audio_dialogue").mkdir(exist_ok=True)
        data = bytes(range(256)) * 40
        (folder / "audio_dialogue" / "x.mp3").write_bytes(data)
        url = f"{self.base}/api/audio/{urllib.parse.quote(name)}/x.mp3?t={self.app.token}"
        r = urllib.request.urlopen(urllib.request.Request(url, headers={"Range": "bytes=100-199"}), timeout=20)
        self.assertEqual((r.status, r.headers["Content-Range"], r.read()), (206, f"bytes 100-199/{len(data)}", data[100:200]))
        r = urllib.request.urlopen(url, timeout=20)
        self.assertEqual((r.status, r.headers["Accept-Ranges"], len(r.read())), (200, "bytes", len(data)))

    def test_copy_to_a_folder(self):
        with tempfile.TemporaryDirectory() as d:
            store.save({"copy_to": d})
            try:
                folder = self.out / self.lesson("copied.txt")
                (folder / "x.mp3").write_bytes(b"ID3")
                server.set_meta(folder, course="Course A")
                server.copy_out(folder, "x.mp3")
                self.assertTrue((Path(d) / "Podcaster" / "Course A" / "x.mp3").is_file())
            finally:
                store.save({"copy_to": ""})

    # ---------------------------------------------------------------- the modes (beta, design-ui.md section 11)
    def beta(self):
        old = os.environ.get("PODCASTER_BETA")
        os.environ["PODCASTER_BETA"] = "1"
        self.addCleanup(lambda: os.environ.pop("PODCASTER_BETA") if old is None else os.environ.__setitem__("PODCASTER_BETA", old))

    def upload_to(self, filename: str, text: str, work: str | None = None) -> dict:
        h = {"X-Filename": urllib.parse.quote(filename), **({"X-Work": urllib.parse.quote(work)} if work else {})}
        return self.api("/api/upload", raw=text.encode("utf-8"), headers=h)

    def refused(self, path: str, body: dict) -> str:
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.api(path, body)
        self.assertEqual(e.exception.code, 400)
        return json.loads(e.exception.read())["error"]

    def test_modes_on_without_beta(self):
        """Released in 1.2: the modes show on the release channel too (files first, then the mode)."""
        d = self.upload_to("no-beta.txt", "## א\nפסקה.\n")
        self.assertEqual((d["kind"], d["files"]), ("new", ["no-beta.txt"]))

    def test_modes_files_first_then_the_tiles_rules(self):
        self.beta()
        self.assertTrue(self.api("/api/state")["beta"])
        d = self.upload_to("first.txt", "## א\nפסקה ראשונה.\n")
        w = urllib.parse.quote(d["name"])
        self.assertEqual((d["kind"], d["files"], d["has_text"]), ("new", ["first.txt"], False))   # nothing read yet
        self.assertEqual(self.refused(f"/api/work/{w}/import", {}), "nokind")                  # the mode comes first
        self.assertEqual(self.refused(f"/api/work/{w}/kind", {"kind": "lesson"}), "count")     # lesson prep needs 2-7 files
        d = self.upload_to("second.txt", "## ב\nפסקה שנייה.\n", d["name"])
        d = self.upload_to("first.txt", "## ג\nעוד.\n", d["name"])                             # the same name twice
        self.assertEqual(d["files"], ["first.txt", "second.txt", "first (2).txt"])
        self.assertEqual(self.refused(f"/api/work/{w}/kind", {"kind": "single"}), "count")
        self.assertEqual(self.refused(f"/api/work/{w}/kind", {"kind": "summary"}), "count")
        for k in range(4, 8):
            self.upload_to(f"f{k}.txt", "ד\n", d["name"])
        with self.assertRaises(urllib.error.HTTPError) as e:                                   # an eighth file: no room
            self.upload_to("f8.txt", "ה\n", d["name"])
        self.assertEqual(json.loads(e.exception.read())["error"], "full")
        for k in (5, 6, 7):
            self.api(f"/api/work/{w}/unupload", {"file": f"f{k}.txt"})
        d = self.api(f"/api/work/{w}/unupload", {"file": "first.txt"})
        self.assertEqual(d["files"], ["second.txt", "first (2).txt", "f4.txt"])
        d = self.api(f"/api/work/{w}/kind", {"kind": "lesson"})
        self.assertEqual((d["kind"], d["lesson"]["read"]), ("lesson", False))
        self.assertEqual(self.refused(f"/api/work/{w}/kind", {"kind": "single"}), "kind")      # picked once
        self.assertEqual(self.refused(f"/api/work/{w}/unupload", {"file": "f4.txt"}), "file")
        card = next(x for x in self.api("/api/state")["works"] if x["name"] == d["name"])
        self.assertEqual(card["kind"], "lesson")                                               # the card shows the mode
        one = self.upload_to("alone.txt", "## א\nפסקה.\n")
        self.assertEqual(self.refused(f"/api/work/{urllib.parse.quote(one['name'])}/unupload", {"file": "alone.txt"}), "last")
        d = self.api(f"/api/work/{urllib.parse.quote(one['name'])}/kind", {"kind": "single"})
        self.assertEqual(d["kind"], "single")
        code, _ = self.wait(self.api(f"/api/work/{urllib.parse.quote(one['name'])}/import", {}))   # today's flow from here
        self.assertEqual(code, 0)

    def test_lesson_prep_files_ideas_script_and_audio(self):
        self.beta()
        doc1 = "## בדידות\nבדידות היא פער בין הקשרים הרצויים לקשרים הקיימים.\n\nהיא איננה בידוד חברתי.\n"
        doc2 = "## קהילה\nקהילה נותנת תחושת שייכות.\n\nשייכות מפחיתה בדידות.\n"
        d = self.upload_to("cohen.txt", doc1)
        d = self.upload_to("levi.txt", doc2, d["name"])
        name, w = d["name"], urllib.parse.quote(d["name"])
        folder = self.out / name
        self.api(f"/api/work/{w}/kind", {"kind": "lesson"})
        self.assertEqual(self.refused(f"/api/work/{w}/import", {}), "lesson")
        code, lines = self.wait(self.api(f"/api/work/{w}/lesson_read", {"names": ["כהן", ""], "course": "פסיכולוגיה חברתית",
                                                                       "lesson": "שבוע 3"}))
        self.assertEqual(code, 0, "\n".join(lines[-15:]))
        mj = json.loads((folder / "multi.json").read_text(encoding="utf-8"))
        self.assertEqual([x["name"] for x in mj["docs"]], ["כהן", "levi"])                      # an empty name: the file's
        self.assertEqual(mj["topic"], "Course: פסיכולוגיה חברתית. Lesson: שבוע 3.")
        self.assertEqual(server.meta(folder)["course"], "פסיכולוגיה חברתית")                   # the podcast's course too
        self.assertFalse((self.out / server.STAGING / name).exists())                            # the staging copy is gone
        L = self.api(f"/api/work/{w}")["lesson"]
        self.assertEqual((L["read"], L["roles_set"], L["prompts"]), (True, False, []))           # the roles step comes next
        store.save({"podcast_lang": "ar"})   # a lesson's files are in docs/: its language pair still reaches the page (run, 2026-12-24)
        try:
            self.assertEqual(self.api(f"/api/work/{w}")["terms"]["pair"], "he>ar")
        finally:
            store.save({"podcast_lang": "he"})
        code, lines = self.wait(self.api(f"/api/work/{w}/lesson_roles", {"roles": ["supporting", "supporting"]}))
        self.assertEqual(code, 0, "\n".join(lines[-15:]))
        d = self.api(f"/api/work/{w}")
        L = d["lesson"]
        self.assertTrue(L["roles_set"])
        self.assertEqual([p["answer"] for p in L["prompts"]], ["ideas.txt"])
        self.assertIn("[D2-P1]", self.api(f"/api/work/{w}/ideas_prompt?file=ideas_prompt.md")["text"])
        self.assertEqual(self.api(f"/api/work/{w}/ideas_prompt?file=../_app.json")["text"], "")   # only the prompts
        self.assertEqual(self.refused(f"/api/work/{w}/ideas_save", {"answer": "ideas.txt", "text": "no records"}), "noideas")
        ids = {k: [p["id"] for p in json.loads((folder / "docs" / f"D{k}" / "clean" / "paragraphs.json").read_text(encoding="utf-8"))]
               for k in (1, 2)}
        answer = "```\n" + "\n".join(f"[D{k}-P{i}|S] רעיון קצר." for k in (1, 2) for i in ids[k]) + "\n```\n"
        job = self.api(f"/api/work/{w}/ideas_save", {"answer": "ideas.txt", "text": answer})   # the only answer: checked
        code, lines = self.wait(job)
        self.assertEqual(code, 0, "\n".join(lines[-15:]))
        d = self.api(f"/api/work/{w}")
        self.assertTrue(d["lesson"]["ideas_done"])
        self.assertEqual(d["lesson"]["check"]["errors"], 0, d["lesson"]["check"])
        self.assertTrue(d["has_prompt"])                                                         # the script's prompt, at once
        prompt = self.api(f"/api/work/{w}/prompt")["text"]
        self.assertIn("Course: פסיכולוגיה חברתית. Lesson: שבוע 3.", prompt)                      # through --topic
        self.assertIn("THE COURSE AND THE LESSON", prompt)                                       # and the app's own paragraph
        self.assertIn('the course "פסיכולוגיה חברתית" and the lesson "שבוע 3"', prompt)
        self.assertLess(prompt.index("THE COURSE AND THE LESSON"), prompt.index("TITLE: <the name>"))
        script = ("TITLE: בדידות וקהילה\n# names: D1=כהן; D2=לוי\n[T0]\nA: היום כהן ולוי.\nB: נתחיל.\n"
                  "[T1: D1-P1-P2 D2-P1-P2]\nA: כהן אומרת שבדידות היא פער.\nB: ולוי מדבר על שייכות.\n"
                  "[CONNECT]\nA: שניהם על קשרים.\nB: נכון.\n[KEYS]\nA: פער ושייכות.\nB: זהו.\n")
        s = self.api(f"/api/work/{w}/save", {"text": script})
        code, lines = self.wait(s)
        self.assertEqual(code, 0, "\n".join(lines[-15:]))
        self.assertTrue(any("multi.py" in x for x in lines[:1]))                                 # the class mode's check
        d = self.api(f"/api/work/{w}")
        self.assertTrue(d["check"]["items"])
        self.assertIn("[CONNECT]", self.api(f"/api/work/{w}/improve")["text"])
        self.assertEqual(self.api(f"/api/work/{w}/improve?stage=ideas")["text"], "")             # the ideas had no findings
        seen = self.fake_audio(folder)
        code, _ = self.wait(self.api(f"/api/work/{w}/audio", {"sections": "T0,T1"}))
        self.assertEqual(code, 0)
        self.assertEqual(seen[-1][:2], ["run_pipeline.py", "dialogue"])                          # run_pipeline renders multi.json
        self.assertIn("T0,T1", seen[-1])
        self.assertEqual(self.refused(f"/api/work/{w}/lesson_read", {}), "locked")              # the script cites the paragraphs

    def test_lesson_prep_file_roles(self):
        """File roles (design-roles.md): a leading file and a supporting one, set before the ideas; the links checked and
        reported; the depth changed after the check; other roles ask for the ideas again."""
        self.beta()
        doc1 = "## בדידות\nבדידות היא פער בין הקשרים הרצויים לקשרים הקיימים.\n\nהיא איננה בידוד חברתי.\n"
        doc2 = "## קהילה\nקהילה נותנת תחושת שייכות.\n\nמזג האוויר בעיר היה נעים.\n"
        d = self.upload_to("work.txt", doc1)
        d = self.upload_to("source.txt", doc2, d["name"])
        name, w = d["name"], urllib.parse.quote(d["name"])
        folder = self.out / name
        self.api(f"/api/work/{w}/kind", {"kind": "lesson"})
        code, lines = self.wait(self.api(f"/api/work/{w}/lesson_read", {"names": ["", ""]}))
        self.assertEqual(code, 0, "\n".join(lines[-15:]))
        self.assertEqual(self.api(f"/api/work/{w}")["lesson"]["roles"], ["supporting", "supporting"])   # the default
        code, lines = self.wait(self.api(f"/api/work/{w}/lesson_roles", {"roles": ["leading", "supporting"], "lead_kind": "work"}))
        self.assertEqual(code, 0, "\n".join(lines[-15:]))
        mj = json.loads((folder / "multi.json").read_text(encoding="utf-8"))
        self.assertEqual(([x["role"] for x in mj["docs"]], mj["lead_kind"], mj["depth"]), (["leading", "supporting"], "work", None))
        L = self.api(f"/api/work/{w}")["lesson"]
        self.assertEqual((L["roles"], L["lead_kind"]), (["leading", "supporting"], "work"))
        self.assertEqual([p["file"] for p in L["prompts"]], ["ideas_prompt.md"])                # round 1: the leading file
        prompt = self.api(f"/api/work/{w}/ideas_prompt?file=ideas_prompt.md")["text"]
        self.assertIn("This is the LEADING document", prompt)
        self.assertNotIn("[D2-P1]", prompt)
        ids = {k: [p["id"] for p in json.loads((folder / "docs" / f"D{k}" / "clean" / "paragraphs.json").read_text(encoding="utf-8"))]
               for k in (1, 2)}
        answer = "\n".join(f"[D1-P{i}|S] רעיון קצר." for i in ids[1]) + "\n"
        code, lines = self.wait(self.api(f"/api/work/{w}/ideas_save", {"answer": "ideas.txt", "text": answer}))
        self.assertEqual(code, 0, "\n".join(lines[-15:]))
        L = self.api(f"/api/work/{w}")["lesson"]                                                # round 2: each source
        self.assertEqual([(p["file"], p["source"], p["saved"]) for p in L["prompts"]],
                         [("ideas_prompt.md", False, True), ("ideas_prompt_D2.md", True, False)])
        self.assertEqual((L["ideas_done"], L["prompts"][1]["focus"]), (False, []))
        prompt = self.api(f"/api/work/{w}/ideas_prompt?file=ideas_prompt_D2.md")["text"]
        self.assertIn("D2 is a SOURCE", prompt)
        self.assertIn("link: CITED-DIFFERENTLY", prompt)
        answer = "\n".join([f"[D2-P{ids[2][0]}|S] שייכות.\n  link: USED D1-P{ids[1][0]}",
                            f"[D2-P{ids[2][1]}|S] מזג האוויר.\n  link: UNRELATED"]) + "\n"
        code, lines = self.wait(self.api(f"/api/work/{w}/ideas_save", {"answer": "D2.txt", "text": answer}))
        self.assertEqual(code, 0, "\n".join(lines[-15:]))
        d = self.api(f"/api/work/{w}")
        self.assertTrue(d["lesson"]["ideas_done"])
        self.assertEqual(d["lesson"]["check"]["errors"], 0, d["lesson"]["check"])
        R = d["lesson"]["links"]
        self.assertEqual((R["depth"], R["docs"][0]["UNRELATED"], R["docs"][0]["USED"]), ("none", [ids[2][1]], [ids[2][0]]))
        prompt = self.api(f"/api/work/{w}/prompt")["text"]
        self.assertIn("Depth for unrelated paragraphs: NOT AT ALL", prompt)
        self.assertNotIn("מזג האוויר בעיר", prompt)                                               # left out of the sources
        code, lines = self.wait(self.api(f"/api/work/{w}/lesson_depth", {"depth": "full"}))
        self.assertEqual(code, 0, "\n".join(lines[-15:]))
        self.assertIn("Depth for unrelated paragraphs: FULLY", self.api(f"/api/work/{w}/prompt")["text"])
        self.assertIn("מזג האוויר בעיר", self.api(f"/api/work/{w}/prompt")["text"])
        self.assertEqual(self.refused(f"/api/work/{w}/lesson_depth", {"depth": "deep"}), "depth")
        code, _ = self.wait(self.api(f"/api/work/{w}/lesson_roles", {"roles": ["supporting", "supporting"]}))
        self.assertEqual(code, 0)
        self.assertFalse((folder / "ideas").exists())                                            # other roles: ideas again
        self.assertFalse(list((folder / "docs").glob("D*/flow/ideas_*.txt")))
        L = self.api(f"/api/work/{w}")["lesson"]
        self.assertEqual((L["roles"], L["links"], L["ideas_done"]), (["supporting", "supporting"], None, False))

    def test_summary_is_written_checked_and_read(self):
        self.beta()
        text = "## בדידות\nבדידות היא פער בין הקשרים שאדם רוצה לבין הקשרים שיש לו.\n\nבידוד חברתי הוא עניין אחר לגמרי.\n"
        d = self.upload_to("summary-lesson.txt", text)
        name, w = d["name"], urllib.parse.quote(d["name"])
        folder = self.out / name
        self.api(f"/api/work/{w}/kind", {"kind": "summary"})
        self.assertEqual(server.meta(folder)["mode"], "detailed")
        code, lines = self.wait(self.api(f"/api/work/{w}/import", {}))
        self.assertEqual(code, 0, "\n".join(lines[-10:]))
        prompt = self.api(f"/api/work/{w}/prompt")["text"]
        for part in ("OUTPUT LANGUAGE: HEBREW", "WRITTEN summary", "[src: P12, P13]", "PICK per batch the MAIN ideas",
                     "[explained: TERM = short explanation]",
                     "TITLE: <the name>", "[P1]", "REMINDER: write the summary in Hebrew"):
            self.assertIn(part, prompt)
        self.assertNotIn("RENDER:", prompt)                    # the skill's audio line: not for a written summary
        self.assertNotIn("THE VOICE OF THIS PODCAST", prompt)  # the author's voice is for a dialogue
        self.assertNotIn("write the script in", prompt)        # the dialogue prompt's closing line is left out
        answer = ("TITLE: סיכום בדידות\n[B0]\nזה סיכום של שיעור על בדידות.\n[B1]\nבדידות היא פער בין רצוי למצוי. [src: P1]\n"
                  "ובידוד הוא עניין אחר. [src: P2, P9]\nפסקה בלי מקור.\n")
        code, lines = self.wait(self.api(f"/api/work/{w}/save", {"text": answer}))
        self.assertEqual(code, 0, "\n".join(lines[-10:]))
        self.assertTrue(any("check-summary" in x and "summary_he.checked.txt" in x for x in lines[:1]))
        self.assertNotIn("[src:", (folder / "summary" / "summary_he.checked.txt").read_text(encoding="utf-8"))
        d = self.api(f"/api/work/{w}")
        self.assertEqual(d["title"], "סיכום בדידות")
        texts = [i["text"] for i in d["check"]["items"]]
        self.assertIn("B1: paragraph 2 cites P9, not in the text", texts)
        self.assertIn("B1: paragraph 3 has no [src: Pn] mark (where in the source it came from)", texts)
        self.assertIn("(פסקה 1)", d["summary_text"])
        self.assertNotIn("[src:", d["summary_text"])
        self.assertEqual(self.refused(f"/api/work/{w}/audio", {}), "noaudio")                   # read, never heard
        request = self.api(f"/api/work/{w}/improve")["text"]
        self.assertIn("[src: Pn]", request)
        with tempfile.TemporaryDirectory() as out:
            store.save({"copy_to": out})
            try:
                if d["check"]["errors"]:                       # must-fix left: "use it as it is"
                    self.assertIsNone(d["final"])
                    self.api(f"/api/work/{w}/anyway", {})
                d = self.api(f"/api/work/{w}")
                self.assertEqual(d["final"], "סיכום בדידות.txt")
                made = (folder / d["final"]).read_text(encoding="utf-8-sig")
                self.assertTrue(made.startswith("סיכום בדידות\n\nזה סיכום"))
                self.assertIn("בדידות היא פער בין רצוי למצוי. (פסקה 1)", made)
                self.assertTrue((Path(out) / "Podcaster" / d["final"]).is_file())               # copied out, as a podcast is
            finally:
                store.save({"copy_to": ""})
        got = urllib.request.urlopen(f"{self.base}/api/work/{w}/summary.txt?t={self.app.token}").read().decode("utf-8-sig")
        self.assertEqual(got, made)
        self.api(f"/api/work/{w}/rename", {"title": "שם חדש"})
        self.assertEqual(self.api(f"/api/work/{w}")["final"], "שם חדש.txt")                      # a .txt stays a .txt
        card = next(x for x in self.api("/api/state")["works"] if x["name"] == name)
        self.assertEqual((card["kind"], card["audio"]), ("summary", []))

    def test_find_in_sources_read_checked_and_read(self):
        """Find in sources (design-find-mode.md): 1-4 files and a question; every paragraph gets a verdict; read, no audio."""
        doc1 = ("## אלמנות\nגברים מבוגרים שאיבדו את אשתם בודדים יותר מאלמנות.\n\n"
                "מחלות לב שכיחות אצל מבוגרים בודדים.\n")
        doc2 = "## סטודנטים\nסטודנטים שעברו דירה הרגישו בדידות, נשים וגברים כאחד.\n"
        d = self.upload_to("review.txt", doc1)
        self.assertEqual(self.refused(f"/api/work/{urllib.parse.quote(d['name'])}/find_read", {"question": "x"}), "nokind")
        d = self.upload_to("youth.txt", doc2, d["name"])
        name, w = d["name"], urllib.parse.quote(d["name"])
        folder = self.out / name
        real = server.build_channel
        try:   # still in beta: a release app doesn't offer it
            server.build_channel = lambda: ""
            store.save({"update_channel": "release"})
            if os.environ.get("PODCASTER_BETA") != "1":
                self.assertEqual(self.refused(f"/api/work/{w}/kind", {"kind": "find"}), "beta")
            store.save({"update_channel": "beta"})
            d = self.api(f"/api/work/{w}/kind", {"kind": "find"})
        finally:
            server.build_channel = real
            store.save({"update_channel": ""})
        self.assertEqual((d["kind"], d["find"]["read"], d["has_prompt"]), ("find", False, False))
        self.assertEqual(self.refused(f"/api/work/{w}/import", {}), "find")                      # read with find_read
        self.assertEqual(self.refused(f"/api/work/{w}/find_read", {"question": "  "}), "question")
        code, lines = self.wait(self.api(f"/api/work/{w}/find_read", {"question": "בדידות אצל גברים", "names": ["סקירה", ""]}))
        self.assertEqual(code, 0, "\n".join(lines[-15:]))
        self.assertFalse((self.out / server.STAGING / name).exists())
        d = self.api(f"/api/work/{w}")
        self.assertEqual([x["name"] for x in d["find"]["docs"]], ["סקירה", "youth"])
        self.assertEqual(d["find"]["question"], "בדידות אצל גברים")
        self.assertTrue(d["has_prompt"])
        prompt = self.api(f"/api/work/{w}/prompt")["text"]
        for part in ("## THE QUESTION\nבדידות אצל גברים", "OUTPUT LANGUAGE: HEBREW", "[D1-P1]", "[D2-P1]", "TITLE: <the name>"):
            self.assertIn(part, prompt)
        self.assertNotIn("THE VOICE OF THIS PODCAST", prompt)
        ids = {k: [p["id"] for p in json.loads((folder / "docs" / f"D{k}" / "clean" / "paragraphs.json").read_text(encoding="utf-8"))]
               for k in (1, 2)}
        self.assertEqual(self.refused(f"/api/work/{w}/save", {"text": "TITLE: x\nשום דבר במבנה הנכון כאן."}), "noverdicts")
        p1 = ids[1][0]
        answer = (f"TITLE: גברים ובדידות\n[VERDICTS]\n[D1-P{p1}] YES: אלמנים בודדים יותר. | \"גברים מבוגרים שאיבדו את אשתם\"\n"
                  f"[D2-P{ids[2][0]}] PARTLY: גברים ונשים באותה מידה. | \"נשים וגברים כאחד\"\n"
                  f"[POINTS]\n- אלמנים בודדים יותר מאלמנות. [src: D1-P{p1}]\n[ANSWER]\nהסקירה מוצאת שאלמנים בודדים יותר.\n")
        code, lines = self.wait(self.api(f"/api/work/{w}/save", {"text": answer}))
        self.assertEqual(code, 0, "\n".join(lines[-15:]))
        self.assertTrue(any("find.py" in x and "check" in x for x in lines[:1]))
        d = self.api(f"/api/work/{w}")
        self.assertEqual(d["title"], "גברים ובדידות")
        texts = [i["text"] for i in d["check"]["items"]]
        self.assertTrue(any(x.startswith("D1 (סקירה): no verdict for") for x in texts), texts)   # P2 was skipped
        self.assertIsNone(d["final"])
        self.assertIn("verdict for every paragraph", self.api(f"/api/work/{w}/improve")["text"])
        self.assertEqual(self.refused(f"/api/work/{w}/audio", {}), "find")                       # read, never heard
        fixed = answer.replace("[D2-P", f"[D1-P{ids[1][1]}] NO\n[D2-P")
        code, lines = self.wait(self.api(f"/api/work/{w}/save", {"text": fixed}))
        self.assertEqual(code, 0, "\n".join(lines[-15:]))
        d = self.api(f"/api/work/{w}")
        self.assertEqual(d["check"]["errors"], 0, d["check"])
        self.assertEqual(d["final"], "גברים ובדידות.txt")                                       # ready at once
        made = (folder / d["final"]).read_text(encoding="utf-8-sig")
        self.assertTrue(made.startswith("גברים ובדידות\n\nהשאלה: בדידות אצל גברים\n\nהסקירה מוצאת"))
        self.assertIn("• אלמנים בודדים יותר מאלמנות. (סקירה: פסקה 1)", made)
        self.assertIn("youth\n• פסקה 1 (חלקית): גברים ונשים באותה מידה.", made)
        self.assertEqual("גברים ובדידות\n\n" + d["find_text"], made)                          # the page: no title line
        got = urllib.request.urlopen(f"{self.base}/api/work/{w}/find.txt?t={self.app.token}").read().decode("utf-8-sig")
        self.assertEqual(got, made)
        self.assertEqual(self.refused(f"/api/work/{w}/find_read", {"question": "x"}), "locked")   # the answer cites them
        code, _ = self.wait(self.api(f"/api/work/{w}/find_ask", {"question": "בדידות אצל נשים"}))   # another question
        self.assertEqual(code, 0)
        d = self.api(f"/api/work/{w}")
        self.assertEqual((d["has_dialogue"], d["final"], d["find"]["question"]), (False, None, "בדידות אצל נשים"))
        self.assertIn("בדידות אצל נשים", self.api(f"/api/work/{w}/prompt")["text"])
        self.assertTrue((folder / "find" / "answer.txt.bak").is_file())                          # the old answer, kept aside

    def test_one_job_at_a_time_and_cancel(self):
        job = self.app.start("sleep", [sys.executable, "-c", "import time; print('go', flush=True); time.sleep(30)"], APP)
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.api("/api/doctor", {})
        self.assertEqual(e.exception.code, 409)
        self.api(f"/api/job/{job.id}/cancel", {})
        code, lines = self.wait({"id": job.id})
        self.assertNotEqual(code, 0)
        self.assertEqual(lines[-1], "Cancelled.")


    # ---- 1b. Read the text (design-ui.md section 1, tbd.md M1)
    def ocr_folder(self, name: str) -> Path:
        """An English scan's work folder as `run_pipeline.py source` leaves it (ocr_pdf.py's files, written here so no
        Tesseract is needed), then cleaned, indexed and batched by the real tools, as the app's import does."""
        import pymupdf
        w = self.out / name
        (w / "ocr").mkdir(parents=True)
        (w / "img").mkdir()
        (w / "_upload").mkdir()
        pages = ["LONELINESS AND CONNECTION\n\nLoneliness is the gap between the relationships a person wants and the ones\n"
                 "they have. Dr. Smitb describes it as a signal, much like hunger, that tells us\nto seek company.\n",
                 "Social isolation is something else: it counts contacts, not feelings. A person\ncan live alone and feel "
                 "fine, or sit in a crowded room and feel lonely.\n\nThe two often meet in old age, when friends move away "
                 "and\nhealth limits travel, and this last paragraph runs to the bottom of the page and\n"]
        doc = pymupdf.open()
        for i, text in enumerate(pages, 1):
            (w / "ocr" / f"page_{i:03d}.txt").write_text(text, encoding="utf-8")
            page = doc.new_page()
            page.insert_textbox(pymupdf.Rect(50, 50, 550, 800), text)
            if i == 1:   # page 1 as Tesseract saw it; page 2's picture comes from the PDF
                page.get_pixmap(dpi=40).save(str(w / "img" / "page_001.png"))
        doc.save(str(w / "_upload" / "scan.pdf"))
        (w / "ocr" / "pages.json").write_text(json.dumps([{"idx": i, "file": f"page_{i:03d}.txt", "scan_page": i, "half": "single",
                                                           "printed_page": None, "mean_conf": 88.0} for i in (1, 2)]), encoding="utf-8")
        (w / "ocr" / "review.md").write_text(
            "# OCR review list (words with confidence < 60)\n\nOnly look at these spots.\n\n## page_001 (scan 1, printed None, "
            "mean conf 88.0)\n- `Smitb` (41) in: they have. Dr. Smitb describes it as a signal, much like hunger, that tells us\n",
            encoding="utf-8")
        tools = APP.parent / "tools"
        for cmd in (["clean_text.py", w], ["index_paragraphs.py", w], ["flow.py", "batches", w]):
            subprocess.run([sys.executable, str(tools / cmd[0]), *map(str, cmd[1:])], check=True, capture_output=True)
        return w

    def test_review_of_a_scan_fixes_the_text_without_a_new_ocr(self):
        self.wait_idle()
        w = self.ocr_folder("scan-review")
        W = urllib.parse.quote(w.name)
        ocr_before = {f.name: f.stat().st_mtime for f in (w / "ocr").iterdir()}
        d = self.api(f"/api/work/{W}")
        self.assertEqual(d["review"]["kind"], "scan")
        self.assertEqual((d["review"]["doubts"], d["review"]["flagged"]), (1, 1))   # Smitb; the cut last paragraph
        r = self.api(f"/api/work/{W}/review")
        self.assertEqual((r["kind"], r["dir"], r["locked"]), ("scan", "ltr", False))
        self.assertEqual([p["n"] for p in r["pages"]], [1, 2])
        self.assertEqual(r["pages"][0]["doubts"], [{"word": "Smitb", "conf": 41}])
        self.assertIn("Dr. Smitb describes", r["pages"][0]["text"])
        self.assertEqual(len(r["pages"][1]["flagged"]), 1)
        self.assertTrue(r["pages"][1]["flagged"][0]["flags"][0].startswith("does not end like a sentence"))
        for n in (1, 2):   # page 1: img/page_001.png; page 2: drawn from the uploaded PDF
            with urllib.request.urlopen(f"{self.base}/api/work/{W}/page/{n}.png?t={self.app.token}") as resp:
                self.assertEqual(resp.read(8), b"\x89PNG\r\n\x1a\n")
        for bad in (f"/api/work/{W}/page/9.png?t={self.app.token}", f"/api/work/{W}/page/1.png?t=wrong"):
            with self.assertRaises(urllib.error.HTTPError):
                urllib.request.urlopen(self.base + bad)
        # the table: punctuation at a word's ends goes (clean_text.py matches whole words); a row with no right text is left out
        job = self.api(f"/api/work/{W}/fixes", {"fixes": [{"wrong": "Smitb,", "right": "Smith"}, {"wrong": "lonely", "right": ""},
                                                          {"wrong": "feelings", "right": "feelings"}]})
        code, lines = self.wait(job)
        self.assertEqual(code, 0, "\n".join(lines[-10:]))
        self.assertEqual([x for x in (w / "fixes.tsv").read_text(encoding="utf-8").splitlines() if not x.startswith("#")],
                         ["Smitb\tSmith"])
        ran = " ".join(x for x in lines if x.startswith("$ "))
        for tool in ("clean_text.py", "index_paragraphs.py", "flow.py", "run_pipeline.py"):
            self.assertIn(tool, ran)
        self.assertNotIn("ocr_pdf.py", ran)   # no new OCR: the pages' text files are untouched
        self.assertEqual({f.name: f.stat().st_mtime for f in (w / "ocr").iterdir()}, ocr_before)
        paras = (w / "clean" / "paragraphs.json").read_text(encoding="utf-8")
        self.assertIn("Dr. Smith describes", paras)
        self.assertNotIn("Smitb", paras)
        self.assertIn("Dr. Smith describes", (w / "dialogue" / "prompt.md").read_text(encoding="utf-8"))
        r = self.api(f"/api/work/{W}/review")
        self.assertEqual(r["fixes"], [{"wrong": "Smitb", "right": "Smith", "found": 1}])
        # a fix that matches nothing is shown as not found
        code, _ = self.wait(self.api(f"/api/work/{W}/fixes", {"fixes": [{"wrong": "Smitb", "right": "Smith"},
                                                                         {"wrong": "Jonnes", "right": "Jones"}]}))
        self.assertEqual(code, 0)
        found = {x["wrong"]: x["found"] for x in self.api(f"/api/work/{W}/review")["fixes"]}
        self.assertEqual(found, {"Smitb": 1, "Jonnes": 0})
        # once a script exists the text can't change (it would renumber the paragraphs the script cites)
        (w / "dialogue" / "dialogue_he.txt").write_text("[B0]\nA: שלום.\n", encoding="utf-8")
        self.assertTrue(self.api(f"/api/work/{W}/review")["locked"])
        before = (w / "fixes.tsv").read_text(encoding="utf-8")
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.api(f"/api/work/{W}/fixes", {"fixes": [{"wrong": "Jones", "right": "Jonas"}]})
        self.assertEqual((e.exception.code, json.loads(e.exception.read())["error"]), (400, "locked"))
        self.assertEqual((w / "fixes.tsv").read_text(encoding="utf-8"), before)

    def hebrew_folder(self, name: str) -> Path:
        """A Hebrew PDF's work folder as the app's import leaves it: pdf_text_layer.py's page cache (source_he.ocr.json, with
        its key), source_he.txt, the review list (--repair), then the real import into paragraphs."""
        import hashlib
        import pymupdf
        w = self.out / name
        (w / "_upload").mkdir(parents=True)
        doc = pymupdf.open()
        for _ in range(3):
            doc.new_page().insert_text((72, 72), "page")
        pdf = w / "_upload" / "article.pdf"
        doc.save(str(pdf))
        key = hashlib.sha256(pdf.read_bytes() + b"heb+eng|300|4").hexdigest()[:16]
        pages = {"2": "בדידות היא פער בין הקשרים שאדם רוצה לבין הקשרים שיש לו בפועל, ולא רק מספר החברים pa שלו.\n\n"
                      "‏בידוד חברתי הוא עניין אחר לגמרי.\n",
                 "3": "הפרק נגמר כאן בפסקה קצרה אחת על זקנה ובדידות בעיר הגדולה.\n"}
        (w / "source_he.ocr.json").write_text(json.dumps({"key": key, "pages": pages}, ensure_ascii=False), encoding="utf-8")
        (w / "source_he.txt").write_text("".join(pages.values()).replace("‏", ""), encoding="utf-8")
        (w / "source_he.review.md").write_text("# Latin tokens\n\nline\ttoken\tcontext\nline 1\tpa\t...החברים pa שלו...\n",
                                               encoding="utf-8")
        (w / "fixes.tsv").write_text("# the author's own rows stay\nDROP\tהפרק נגמר\n", encoding="utf-8")
        subprocess.run([sys.executable, str(APP.parent / "tools" / "run_pipeline.py"), "import", str(w / "source_he.txt"),
                        "--work", str(w), "--force"], check=True, capture_output=True)
        return w

    def test_review_of_a_hebrew_pdf_reads_again_from_the_kept_ocr(self):
        self.wait_idle()
        w = self.hebrew_folder("hebrew-review")
        W = urllib.parse.quote(w.name)
        self.assertEqual(self.api(f"/api/work/{W}")["review"], {"kind": "hebrew", "doubts": 1, "flagged": 0, "fixes": 0})
        r = self.api(f"/api/work/{W}/review")
        self.assertEqual((r["kind"], r["dir"]), ("hebrew", "rtl"))
        self.assertEqual([p["n"] for p in r["pages"]], [2, 3])   # the pages that were read
        self.assertEqual(r["pages"][0]["doubts"], [{"word": "pa", "conf": None}])
        self.assertEqual(r["pages"][1]["doubts"], [])
        self.assertNotIn("‏", r["pages"][0]["text"])
        with urllib.request.urlopen(f"{self.base}/api/work/{W}/page/2.png?t={self.app.token}") as resp:
            self.assertEqual(resp.read(8), b"\x89PNG\r\n\x1a\n")
        with self.assertRaises(urllib.error.HTTPError):   # a page that was not read
            urllib.request.urlopen(f"{self.base}/api/work/{W}/page/1.png?t={self.app.token}")
        started = []

        class Done:   # the job as the page sees it, without running Tesseract's program
            id, ended = "x", 0

            @staticmethod
            def state():
                return {"id": "x", "running": False}

        def fake_start(title, cmd, cwd, then=None, extra=None, background=False):
            started.append((title, cmd, extra))
            return Done
        self.app.start = fake_start
        try:
            self.api(f"/api/work/{W}/fixes", {"fixes": [{"wrong": "pa שלו", "right": "בין שלו"}]})
        finally:
            del self.app.start
        title, cmd, extra = started[0]
        self.assertEqual(title, "Fixing the text")
        self.assertEqual(Path(cmd[1]).name, "pdf_text_layer.py")
        self.assertEqual(cmd[cmd.index("--pages") + 1], "2-3")   # only the pages in the cache: none is read by OCR again
        self.assertEqual(cmd[cmd.index("--lang") + 1], "heb+eng")
        self.assertIn("--repair", cmd)   # as the first reading (its review list is there)
        # resolved on both sides: GitHub's temp folder is a short 8.3 name (RUNNER~1), the server's paths are resolved
        self.assertEqual(Path(cmd[cmd.index("--fixes") + 1]).resolve(), (w / "fixes.tsv").resolve())
        self.assertEqual([Path(c[1]).name for c in extra], ["run_pipeline.py", "run_pipeline.py"])   # import, prompt
        self.assertEqual((w / "fixes.tsv").read_text(encoding="utf-8").splitlines()[1:],
                         ["# the author's own rows stay", "DROP\tהפרק נגמר", "pa שלו\tבין שלו"])
        # a PDF whose OCR is not kept (another file, or other OCR settings) would be read again: refused, nothing written
        (w / "source_he.ocr.json").write_text(json.dumps({"key": "other", "pages": {"2": "x"}}), encoding="utf-8")
        before = (w / "fixes.tsv").read_text(encoding="utf-8")
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.api(f"/api/work/{W}/fixes", {"fixes": [{"wrong": "a", "right": "b"}]})
        self.assertEqual(json.loads(e.exception.read())["error"], "noocr")
        self.assertEqual((w / "fixes.tsv").read_text(encoding="utf-8"), before)

    @unittest.skipUnless(shutil.which("tesseract"), "pdf_text_layer.py asks for Tesseract's version first, even from its cache")
    def test_hebrew_fixes_run_through_the_real_tools(self):
        self.wait_idle()
        w = self.hebrew_folder("hebrew-review-real")
        code, lines = self.wait(self.api(f"/api/work/{urllib.parse.quote(w.name)}/fixes",
                                         {"fixes": [{"wrong": "pa שלו", "right": "שלו"}]}))
        self.assertEqual(code, 0, "\n".join(lines[-10:]))
        text = (w / "source_he.txt").read_text(encoding="utf-8")
        self.assertIn("החברים שלו", text)
        self.assertNotIn("הפרק נגמר", text)   # the DROP row kept in fixes.tsv still works
        r = self.api(f"/api/work/{urllib.parse.quote(w.name)}/review")
        self.assertEqual(r["fixes"], [{"wrong": "pa שלו", "right": "שלו", "found": 1}])

    def test_no_review_for_a_text_without_ocr(self):
        self.wait_idle()
        name = self.lesson("plain lesson.txt")
        W = urllib.parse.quote(name)
        code, _ = self.wait(self.api(f"/api/work/{W}/import", {}))
        self.assertEqual(code, 0)
        self.assertIsNone(self.api(f"/api/work/{W}")["review"])
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.api(f"/api/work/{W}/review")
        self.assertEqual(e.exception.code, 404)
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.api(f"/api/work/{W}/fixes", {"fixes": []})
        self.assertEqual(json.loads(e.exception.read())["error"], "noreview")


class ReviewHelpers(unittest.TestCase):
    def test_page_spec(self):
        self.assertEqual(server.page_spec([1, 2, 3, 5, 7, 8]), "1-3,5,7-8")
        self.assertEqual(server.page_spec([4]), "4")

    def test_table_rows_become_one_line_pairs(self):
        rows = [{"wrong": " teh\tcat ", "right": "the  cat"}, {"wrong": "x", "right": ""}, {"wrong": "DROP", "right": "y"},
                {"wrong": "#a", "right": "b"}, "junk", {"wrong": "same", "right": "same"}, {"wrong": "teh cat", "right": "the cats"}]
        self.assertEqual(server.clean_fixes(rows, "hebrew"), [("teh cat", "the cats")])   # the last row for a text wins
        self.assertEqual(server.clean_fixes([{"wrong": "(Smitb),", "right": "Smith,"}], "scan"), [("Smitb", "Smith")])
        self.assertEqual(server.clean_fixes(None, "scan"), [])

    def test_every_screen_word_in_three_languages(self):
        """The review screen's words (rv_*) exist in English, Hebrew and Arabic."""
        import re
        js = (APP / "ui" / "app.js").read_text(encoding="utf-8")
        start = {k: js.index(f"\n  {k}: {{") for k in ("en", "he", "ar")}
        blocks = {"en": js[start["en"]:start["he"]], "he": js[start["he"]:start["ar"]], "ar": js[start["ar"]:js.index("\nlet LANG")]}
        keys = {k: set(re.findall(r"\b(rv_\w+):", b)) for k, b in blocks.items()}
        self.assertGreater(len(keys["en"]), 30)
        self.assertEqual(keys["he"], keys["en"])
        self.assertEqual(keys["ar"], keys["en"])
        used = set(re.findall(r"""t\("(rv_\w+)\"""", js))
        self.assertLessEqual(used, keys["en"])
        for lang in ("he", "ar"):
            self.assertIn('"Fixing the text":', blocks[lang])

    def test_every_mode_word_in_three_languages(self):
        """The modes' words (md_*) exist in English, Hebrew and Arabic, and so do the names of their jobs."""
        import re
        js = (APP / "ui" / "app.js").read_text(encoding="utf-8")
        start = {k: js.index(f"\n  {k}: {{") for k in ("en", "he", "ar")}
        blocks = {"en": js[start["en"]:start["he"]], "he": js[start["he"]:start["ar"]], "ar": js[start["ar"]:js.index("\nlet LANG")]}
        keys = {k: set(re.findall(r"\b(md_\w+):", b)) for k, b in blocks.items()}
        self.assertGreater(len(keys["en"]), 60)
        self.assertEqual(keys["he"], keys["en"])
        self.assertEqual(keys["ar"], keys["en"])
        used = {k for k in re.findall(r"""t\("(md_\w+)\"""", js) if not k.endswith("_")} | {f"md_s_{k}" for k in re.findall(r"""T\("(\w+)\"""", js)
                                                             if f"md_s_{k}" in keys["en"]}
        self.assertLessEqual(used, keys["en"])
        for k in ("single", "lesson", "summary"):   # the tiles: t("md_" + k), t("md_" + k + "_sub")
            self.assertTrue({f"md_{k}", f"md_{k}_sub"} <= keys["en"])
        for lang in ("he", "ar"):
            for title in ("Reading the lesson files", "Checking the ideas", "Checking the summary"):
                self.assertIn(f'"{title}":', blocks[lang])


class ModeHelpers(unittest.TestCase):
    """The modes' app-side helpers (design-ui.md section 11): a summary's places in the source, its reading text, its check."""
    def work(self, pars: list[dict], upload: str = "lesson.txt") -> Path:
        w = Path(tempfile.mkdtemp(dir=TMP.name))
        (w / "clean").mkdir()
        (w / "clean" / "paragraphs.json").write_text(json.dumps(pars, ensure_ascii=False), encoding="utf-8")
        (w / "_upload").mkdir()
        (w / "_upload" / upload).write_text("x", encoding="utf-8")
        (w / "flow").mkdir()
        (w / "flow" / "batches.json").write_text(json.dumps([{"batch": 1, "ids": [1, 2]}, {"batch": 2, "ids": [3]}]), encoding="utf-8")
        return w

    def test_places_of_a_scan_by_page_and_paragraph(self):
        # a scan (clean_text.py keeps the PDF page): page 8 holds P1-P8 (its paragraphs 1-8), page 9 P9-P10, page 11 P11
        pars = [{"id": i, "page": 8, "text": "x"} for i in range(1, 9)] + [{"id": 9, "page": 9, "text": "x"},
                {"id": 10, "page": 9, "text": "x"}, {"id": 11, "page": 11, "text": "x"}]
        pl = server.paragraph_places(self.work(pars))
        self.assertEqual(pl[10], {"page": 9, "k": 2})
        place = lambda ids, lang="en": server.place_text(ids, pl, lang)   # noqa: E731
        self.assertEqual(place([5]), "page 8, paragraph 5")
        self.assertEqual(place([5, 6, 7, 8]), "page 8, paragraphs 5-8")
        self.assertEqual(place([5, 6, 7, 8, 9, 10]), "page 8, paragraph 5 - page 9, paragraph 2")
        self.assertEqual(place([6, 5, 11]), "page 8, paragraphs 5-6; page 11, paragraph 1")
        self.assertEqual(place([5, 99]), "page 8, paragraph 5")                       # an unknown id is left out
        lrm = "‎"
        self.assertEqual(place([5, 6, 7, 8], "he"), f"עמוד 8, פסקאות {lrm}5-8{lrm}")
        self.assertEqual(place([5, 6, 7, 8], "ar"), f"الصفحة 8، الفقرات {lrm}5-8{lrm}")
        self.assertEqual(place([6, 5, 11], "ar"), f"الصفحة 8، الفقرات {lrm}5-6{lrm}؛ الصفحة 11، الفقرة 1")
        self.assertEqual(place([9], "he"), "עמוד 9, פסקה 1")

    def test_places_without_pages_and_of_slides(self):
        pars = [{"id": i, "page": 0, "section": "A", "text": "x"} for i in range(1, 16)]   # text PDF, .docx, .txt: page 0
        pl = server.paragraph_places(self.work(pars))
        self.assertEqual(server.place_text([12, 13, 14, 15], pl, "en"), "paragraphs 12-15")
        self.assertEqual(server.place_text([3], pl, "he"), "פסקה 3")
        slides = [{"id": 1, "page": 0, "section": "Intro", "text": "x"}, {"id": 2, "page": 0, "section": "Intro", "text": "x"},
                  {"id": 3, "page": 0, "section": "Slide 2", "text": "x"}, {"id": 4, "page": 0, "section": "Method", "text": "x"}]
        pl = server.paragraph_places(self.work(slides, "deck.pptx"))
        self.assertEqual(server.place_text([1, 2], pl, "en"), "slide 1")
        self.assertEqual(server.place_text([3, 4], pl, "en"), "slides 2-3")

    def test_reading_text_puts_the_place_at_the_end_of_each_paragraph(self):
        w = self.work([{"id": i, "page": 8, "text": "x"} for i in range(1, 9)])
        text = "[B0]\nA summary of the article.\n[B1]\nThe first idea. {T:term} More. [src: P5]\nThe second. [src: P5-P8]\n"
        out = server.reading_text(w, text, "en", "My title")
        self.assertEqual(out, "My title\n\nA summary of the article.\n\nThe first idea. More. (page 8, paragraph 5)\n"
                              "The second. (page 8, paragraphs 5-8)\n")

    def test_source_marks_are_checked_and_stripped_for_the_check(self):
        w = self.work([{"id": i, "page": 0, "text": "x"} for i in range(1, 4)])
        text = "[B0]\nOpening.\n[B1]\nOne. [src: P1]\nTwo.\nThree. [src: P3, P7]\n[B2] Four. [src: ]\n[B3]\nFive. [src: P3]\n"
        found = server.source_findings(w, text)
        self.assertEqual([f["text"] for f in found], ["B1: paragraph 2 has no [src: Pn] mark (where in the source it came from)",
                                                      "B1: paragraph 3 cites P7, not in the text",
                                                      "B2: paragraph 1 has a [src: ] mark with no paragraph number"])
        self.assertEqual([f["level"] for f in found], ["WARN", "WARN", "WARN"])   # a section with no batch: check-summary's ERROR
        (w / "summary").mkdir()
        f = w / "summary" / "summary.txt"
        f.write_text(text, encoding="utf-8")
        copy = server.summary_check_copy(f).read_text(encoding="utf-8")
        self.assertNotIn("[src", copy)
        self.assertIn("[B3]", copy)   # check-summary reports a batch that doesn't exist itself (F)
        self.assertEqual(server.src_ids("P12, P13-P15"), [12, 13, 14, 15])

    def test_added_explanations_are_marked_as_podcasters(self):
        w = self.work([{"id": i, "page": 8, "text": "x"} for i in range(1, 9)])
        text = ("[B0]\nOpening.\n[B1]\nThe author uses attachment theory [explained: attachment theory = the idea that early bonds "
                "with carers shape later relationships.] to read the case. [src: P5]\n")
        self.assertEqual(server.reading_text(w, text, "en").splitlines()[-1],
                         "The author uses attachment theory (attachment theory: the idea that early bonds with carers shape later "
                         "relationships. Explained by Podcaster; not in the text.) to read the case. (page 8, paragraph 5)")
        he = "[B1]\nתאוריית ההתקשרות [explained: תאוריית ההתקשרות = הרעיון שקשרים מוקדמים מעצבים קשרים מאוחרים] היא הבסיס. [src: P1]\n"
        self.assertIn("(תאוריית ההתקשרות: הרעיון שקשרים מוקדמים מעצבים קשרים מאוחרים. הוסבר על ידי Podcaster; לא מופיע בטקסט.)",
                      server.reading_text(w, he, "he"))
        ar = "[B1]\nنظرية التعلّق [explained: نظرية التعلّق = فكرة أن الروابط المبكرة تشكّل العلاقات اللاحقة] أساس. [src: P1]\n"
        self.assertIn("(نظرية التعلّق: فكرة أن الروابط المبكرة تشكّل العلاقات اللاحقة. شرحه Podcaster؛ غير موجود في النص.)",
                      server.reading_text(w, ar, "ar"))
        self.assertEqual(server.summary_notes(he, "he"),
                         ["(תאוריית ההתקשרות: הרעיון שקשרים מוקדמים מעצבים קשרים מאוחרים. הוסבר על ידי Podcaster; לא מופיע בטקסט.)"])
        long_one = " ".join(["word"] * 41)
        bad = (f"[B1]\nA [explained: alpha = {long_one}] B [explained: beta = a scale from 1 to 5] "
               "C [explained: gamma = a short meaning] D [explained: = nothing]. [src: P1]\n")
        found = [f["text"] for f in server.source_findings(w, bad)]
        self.assertEqual(found, ['B1: the explanation of "alpha" has 41 words (at most 40)',
                                 'B1: the explanation of "beta" has a number: an added explanation gives no figures',
                                 'B1: the explanation of "?" is empty: write [explained: TERM = short explanation]'])
        (w / "summary").mkdir()
        f = w / "summary" / "summary.txt"
        f.write_text(text + bad, encoding="utf-8")
        copy = server.summary_check_copy(f).read_text(encoding="utf-8")
        self.assertNotIn("explained", copy)   # never checked as the source's facts
        self.assertIn("The author uses attachment theory to read the case.", copy)

    def test_a_check_saved_before_reading_mode_keeps_ear_findings_out_of_the_request(self):
        check = server.parse_check(["WARN voice: 0.2 contractions per 100 words (need 1.0 or more)",
                                    "ERROR B2: NEW NUMBER(S) not in that batch's source: ['40']"])
        check["items"][0]["speech"] = True   # how the app marked them until check-summary --reading
        request = server.improvement_request(check, "he", "summary")
        self.assertIn("NEW NUMBER", request)
        self.assertNotIn("contractions", request)   # not asked of a summary that is read

    def test_lesson_topic_and_course_paragraph(self):
        self.assertEqual(server.lesson_topic("Sociology", "Week 3"), "Course: Sociology. Lesson: Week 3.")
        self.assertEqual(server.lesson_topic("", "Week 3"), "Lesson: Week 3.")
        self.assertEqual(server.lesson_topic("", ""), "")
        self.assertEqual(server.course_request("", ""), "")
        self.assertIn("say nothing about the course", server.course_request("Sociology", ""))

if __name__ == "__main__":
    unittest.main()
