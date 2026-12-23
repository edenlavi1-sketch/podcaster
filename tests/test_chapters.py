"""app/chapters.py: the sections' names and the ID3v2.3 chapters written into the finished MP3 (tbd.md S1)."""
import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "app"))
import chapters  # noqa: E402

FRAME = b"\xff\xfb\x90\x64" + b"\0" * 413   # one MPEG-1 Layer III frame header and an empty body: enough for the byte checks


class Titles(unittest.TestCase):
    def test_fixed_sections_ideas_and_parts(self):
        self.assertEqual(chapters.chapter_title({"label": "B0", "ideas": ["x"]}, "he", 0), "פתיחה")
        self.assertEqual(chapters.chapter_title({"label": "KEYS"}, "ar", 3), "النقاط الرئيسية")
        self.assertEqual(chapters.chapter_title({"label": "B2", "ideas": ["one", " two ", "three"]}, "en", 2), "one · two")
        self.assertEqual(chapters.chapter_title({"label": "B2", "ideas": ["same", "same"]}, "en", 2), "same")
        self.assertEqual(chapters.chapter_title({"label": "B3", "ideas": []}, "he", 3), "חלק 3")
        self.assertEqual(chapters.chapter_title({"label": "B3"}, "fr", 3), "Part 3")   # an unknown language: English
        long = chapters.chapter_title({"label": "B1", "ideas": ["x" * 200]}, "en", 1)
        self.assertEqual(len(long), chapters.TITLE_MAX)
        self.assertTrue(long.endswith("…"))

    def test_load_numbers_the_parts_in_time_order(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "x.sections.json"
            f.write_text(json.dumps({"duration": 300, "sections": [
                {"label": "B1", "start": 20, "estimated": True, "ideas": []}, {"label": "B0", "start": 0, "ideas": []},
                {"label": "B2", "start": 150, "ideas": ["הבדידות"]}, {"label": "KEYS", "start": 280, "ideas": []}]}), encoding="utf-8")
            chs, dur = chapters.load_chapters(f, "he")
            self.assertEqual(dur, 300)
            self.assertEqual([(c["title"], c["start"], c["estimated"]) for c in chs],
                             [("פתיחה", 0, False), ("חלק 1", 20, True), ("הבדידות", 150, False), ("נקודות מפתח", 280, False)])
            f.write_text("not json", encoding="utf-8")
            self.assertEqual(chapters.load_chapters(f, "he"), ([], 0.0))
            self.assertEqual(chapters.load_chapters(Path(d) / "missing.json", "he"), ([], 0.0))


class Id3(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.mp3 = Path(self.tmp.name) / "pod.mp3"

    def test_chapters_replace_ffmpegs_tag_and_keep_the_audio(self):
        old = b"TSSE" + struct.pack(">I", 14) + b"\0\0" + b"\x03Lavf62.3.100\0"   # ffmpeg's ID3v2.4 tag: its encoder name
        self.mp3.write_bytes(b"ID3\x04\x00\x00" + chapters._syncsafe(len(old)) + old + FRAME * 3)
        chs = [{"title": "פתיחה", "start": 0}, {"title": "The main claim · its proof", "start": 61.5}, {"title": "סיום", "start": 300.25}]
        chapters.write_chapters(self.mp3, "בדידות אצל גברים", chs, 360.0)
        data = self.mp3.read_bytes()
        self.assertEqual(data[:4], b"ID3\x03")
        self.assertTrue(data.endswith(FRAME * 3))
        self.assertEqual(chapters.strip_id3v2(data), FRAME * 3)
        self.assertNotIn(b"Lavf", data)
        self.assertEqual(chapters.read_chapters(self.mp3), [("פתיחה", 0, 61500), ("The main claim · its proof", 61500, 300250),
                                                            ("סיום", 300250, 360000)])
        self.assertIn(b"CTOC" , data)
        toc = data[data.index(b"CTOC") + 10:]
        self.assertEqual(toc[:6], b"toc\x00\x03\x03")   # top-level and ordered, 3 entries
        self.assertEqual(toc[6:18], b"ch0\0ch1\0ch2\0")
        self.assertFalse(self.mp3.with_name("pod.mp3.tmp").exists())

    def test_again_on_the_same_file_and_without_a_tag(self):
        self.mp3.write_bytes(FRAME)
        chapters.write_chapters(self.mp3, "t", [{"title": "a", "start": 0}, {"title": "b", "start": 5}], 10)
        chapters.write_chapters(self.mp3, "t", [{"title": "c", "start": 0}, {"title": "d", "start": 7}], 10)
        self.assertEqual(chapters.read_chapters(self.mp3), [("c", 0, 7000), ("d", 7000, 10000)])
        self.assertEqual(chapters.strip_id3v2(self.mp3.read_bytes()), FRAME)

    def test_the_real_ffmpeg_reads_the_chapters(self):
        try:
            import subprocess
            import imageio_ffmpeg
            ff = imageio_ffmpeg.get_ffmpeg_exe()
        except Exception:   # noqa: BLE001 - no ffmpeg here: the byte checks above still ran
            self.skipTest("imageio-ffmpeg not installed")
        r = subprocess.run([ff, "-hide_banner", "-nostdin", "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", "12",
                            "-c:a", "libmp3lame", "-q:a", "4", str(self.mp3)], capture_output=True)
        self.assertEqual(r.returncode, 0, r.stderr[-500:])
        chapters.write_chapters(self.mp3, "כותרת", [{"title": "פתיחה", "start": 0}, {"title": "חלק 1", "start": 4.5}], 12)
        meta = Path(self.tmp.name) / "meta.txt"
        r = subprocess.run([ff, "-hide_banner", "-nostdin", "-y", "-i", str(self.mp3), "-f", "ffmetadata", str(meta)],
                           capture_output=True)
        self.assertEqual(r.returncode, 0, r.stderr[-500:])
        text = meta.read_text(encoding="utf-8")
        self.assertIn("title=כותרת", text)
        self.assertEqual(text.count("[CHAPTER]"), 2)
        import re
        starts = [int(x) for x in re.findall(r"START=(\d+)", text)]
        self.assertAlmostEqual(starts[1], 4500, delta=100)   # ffmpeg takes off the MP3 encoder's delay (~50 ms) as it reads
        self.assertIn("title=חלק 1", text)


if __name__ == "__main__":
    unittest.main()
