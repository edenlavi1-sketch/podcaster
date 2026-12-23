"""Tests for app/semesters.py (beta, 2026-12-23): semesters on the podcasts page, courses in a semester.
Run: python -m unittest discover tests -v"""
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "app"))
import semesters as S  # noqa: E402


def at(y, m, d=15):
    return time.mktime((y, m, d, 12, 0, 0, 0, 0, -1))


class Terms(unittest.TestCase):
    def test_the_israeli_academic_calendar(self):
        self.assertEqual(S.term_of(at(2026, 12, 23)), ("a", 2026))   # the author's example: סמסטר א' 2026
        self.assertEqual(S.term_of(at(2027, 2, 10)), ("a", 2026))    # still semester a, of the year it started
        self.assertEqual(S.term_of(at(2027, 3, 1)), ("b", 2027))
        self.assertEqual(S.term_of(at(2027, 6, 30)), ("b", 2027))
        self.assertEqual(S.term_of(at(2027, 8, 1)), ("summer", 2027))
        self.assertEqual(S.term_of(at(2027, 10, 1)), ("a", 2027))

    def test_order_and_the_next_semester(self):
        self.assertEqual(S.following("a", 2026), ("b", 2027))
        self.assertEqual(S.following("b", 2027), ("summer", 2027))
        self.assertEqual(S.following("summer", 2027), ("a", 2027))
        sems = [{"term": t, "year": y} for t, y in (("a", 2027), ("b", 2027), ("a", 2026), ("summer", 2027))]
        self.assertEqual([(s["term"], s["year"]) for s in sorted(sems, key=S.order_key)],
                         [("a", 2026), ("b", 2027), ("summer", 2027), ("a", 2027)])


class Store(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_listing_rename_add_select(self):
        cur = S.sem_id(*S.term_of())
        works = [{"semester": "2025-b", "course": "Sociology"}, {"semester": cur, "course": None}]
        g = S.listing(self.out, works)
        ids = [s["id"] for s in g["semesters"]]
        self.assertIn(cur, ids)                                   # the current semester always exists
        self.assertIn("2025-b", ids)                              # and every semester a podcast is in
        self.assertEqual(ids, sorted(ids, key=lambda i: S.order_key({"term": i.split("-")[1], "year": int(i.split("-")[0])}), reverse=True))
        old = next(s for s in g["semesters"] if s["id"] == "2025-b")
        self.assertEqual((old["courses"], old["count"], old["name"]), (["Sociology"], 1, None))   # courses in their semester
        S.rename(self.out, "2025-b", "  My spring  ")
        self.assertEqual(next(s for s in S.listing(self.out, works)["semesters"] if s["id"] == "2025-b")["name"], "My spring")
        S.rename(self.out, "2025-b", "")                          # empty: the default name again (it follows the language)
        self.assertIsNone(next(s for s in S.listing(self.out, works)["semesters"] if s["id"] == "2025-b")["name"])
        nxt = S.add_next(self.out)
        self.assertEqual(nxt, S.sem_id(*S.following(*S.term_of())))
        S.select(self.out, nxt)
        self.assertEqual(S.for_new_podcast(self.out), nxt)        # new podcasts go into the semester shown
        S.select(self.out, "")
        self.assertEqual(S.for_new_podcast(self.out), cur)
        S.add_course(self.out, "2025-b", "Statistics")
        self.assertEqual(next(s for s in S.listing(self.out, works)["semesters"] if s["id"] == "2025-b")["courses"],
                         ["Statistics", "Sociology"])
        with self.assertRaises(LookupError):
            S.rename(self.out, "1999-a", "x")

    def test_a_podcast_before_semesters_gets_the_semester_of_its_folder(self):
        self.assertEqual(S.of_podcast({"semester": "2026-a"}, self.out), "2026-a")
        self.assertEqual(S.of_podcast({}, self.out), S.sem_id(*S.term_of(self.out.stat().st_ctime)))


if __name__ == "__main__":
    unittest.main()
