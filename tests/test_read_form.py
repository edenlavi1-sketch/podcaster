"""tools/read_form.py against a local stand-in for the Apps Script web app (a redirect, then the JSON, as Google answers)."""
import importlib.util
import json
import threading
import unittest
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

spec = importlib.util.spec_from_file_location("read_form", Path(__file__).parent.parent / "tools" / "read_form.py")
RF = importlib.util.module_from_spec(spec)
spec.loader.exec_module(RF)

ROWS = [{"row": 2, "Timestamp": "2026-12-23T06:40:00.000Z", "event": "test", "rating": "", "comment": "", "report": ""},
        {"row": 3, "Timestamp": "2026-12-23T06:41:00.000Z", "event": "report", "rating": "", "comment": "",
         "report": "Podcaster 1.4 - problem report\nStep: setup check\nERROR packages: cv2 missing"},
        {"row": 4, "Timestamp": "2026-12-23T06:42:00.000Z", "event": "rating", "rating": "4.5", "comment": "טוב מאוד", "report": ""}]


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        q = dict(urllib.parse.parse_qsl(u.query))
        if u.path == "/exec":            # Google's web app: a redirect to the result
            self.send_response(302)
            self.send_header("Location", "/echo?" + u.query)
            self.end_headers()
            return
        body = ({"rows": [r for r in ROWS if r["row"] > int(q.get("since", 0))]} if q.get("key") == "k"
                else {"error": "wrong or missing key"})
        data = json.dumps(body).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(data)


class ReadForm(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.srv.server_address[1]}/exec"

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def test_rows_after_a_redirect_and_since(self):
        self.assertEqual([r["row"] for r in RF.fetch(self.url, "k")], [2, 3, 4])
        self.assertEqual([r["row"] for r in RF.fetch(self.url, "k", since=3)], [4])

    def test_wrong_key_says_so(self):
        with self.assertRaises(SystemExit) as e:
            RF.fetch(self.url, "nope")
        self.assertIn("wrong or missing key", str(e.exception))

    def test_report_printed_in_full(self):
        text = RF.show(RF.fetch(self.url, "k", since=2), full=False)
        self.assertIn("#3  2026-12-23T06:41:00  report", text)
        self.assertIn("    ERROR packages: cv2 missing", text)
        self.assertIn("#4  2026-12-23T06:42:00  rating  4.5 stars", text)
        self.assertIn("    טוב מאוד", text)


if __name__ == "__main__":
    unittest.main()


class SaveParts(unittest.TestCase):
    """--save (2026-12-23): a report's screenshots and article text come in parts (a form cell holds 50,000 characters);
    they are put back together by report id, screenshot and part number."""

    def test_screenshots_and_text_put_together(self):
        import base64
        import tempfile
        jpeg = b"\xff\xd8\xff" + bytes(range(256)) * 10
        b64 = base64.b64encode(jpeg).decode()
        half = len(b64) // 2
        rows = [{"event": "screenshot", "report": f"Report ab12, screenshot 1 of 1, part 2 of 2\n{b64[half:]}"},
                {"event": "screenshot", "report": f"Report ab12, screenshot 1 of 1, part 1 of 2\n{b64[:half]}"},
                {"event": "source", "report": "Report ab12, part 1 of 1\n=== THE ARTICLE ===\n[P1] text"},
                {"event": "screenshot", "report": "Report cd34, screenshot 1 of 1, part 1 of 2\nAAAA"},   # a part missing
                {"event": "report", "report": "Report ab12: ..."}]
        with tempfile.TemporaryDirectory() as d:
            written = sorted(p.name for p in RF.save_parts(rows, Path(d)))
            self.assertEqual(written, ["report-ab12-shot1.jpg", "report-ab12-source.txt"])
            self.assertEqual((Path(d) / "report-ab12-shot1.jpg").read_bytes(), jpeg)
            self.assertIn("[P1] text", (Path(d) / "report-ab12-source.txt").read_text(encoding="utf-8"))
