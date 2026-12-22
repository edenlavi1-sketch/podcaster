"""Tests for the cleanup rules in tools/clean_text.py. Run: python -m unittest discover tests -v"""
import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("c", Path(__file__).parent.parent / "tools" / "clean_text.py")
c = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c)


class Cleanup(unittest.TestCase):
    def test_stray_tokens_removed(self):
        self.assertEqual(c.strip_stray_tokens("self-direction. 4 In the UK"), "self-direction. In the UK")
        self.assertEqual(c.strip_stray_tokens("they always i have had"), "they always have had")

    def test_letter_digit_noise_pair_removed(self):
        self.assertEqual(c.strip_stray_tokens("might find themselves with h 7 social work services"),
                         "might find themselves with social work services")

    def test_mixed_case_glitch_with_digit_removed(self):
        self.assertEqual(c.strip_stray_tokens("or overarching iE 4 them. Most professions"), "or overarching them. Most professions")

    def test_legit_single_letters_and_numbers_kept(self):
        self.assertEqual(c.strip_stray_tokens("Take a look at Chapter 4 and vitamin A."), "Take a look at Chapter 4 and vitamin A.")
        self.assertEqual(c.strip_stray_tokens("Since I was 8 years old."), "Since I was 8 years old.")

    def test_hyphen_join_without_dictionary(self):
        self.assertEqual(c.join_hyphens("restric-\ntion", None), "restriction")

    def test_colon_read_as_hyphen_is_not_joined_blindly_without_dictionary(self):
        self.assertEqual(c.join_hyphens("con:\ntroversies", None), "con: troversies")

    def test_lowercase_fragment_joined_to_previous(self):
        items = [{"kind": "par", "text": "abuse can take place online,", "page": 70, "first": True},
                 {"kind": "par", "text": "too.", "page": 70, "first": False}]
        out, joins, dropped = c.merge_fragments(items)
        self.assertEqual((len(out), joins), (1, 1))
        self.assertEqual(out[0]["text"], "abuse can take place online, too.")

    def test_citation_attached_to_quote(self):
        items = [{"kind": "par", "text": "‘My social worker saved me.’", "page": 90, "first": False},
                 {"kind": "par", "text": "(the Guardian, 10/8/10: 23)", "page": 90, "first": False}]
        out, joins, _ = c.merge_fragments(items)
        self.assertEqual(len(out), 1)

    def test_page_break_continuation_starting_with_bracket(self):
        items = [{"kind": "par", "text": "Social work is a largely female profession, in the numbers of social workers", "page": 85, "first": False},
                 {"kind": "par", "text": "(about 90 per cent in the UK), but also in nature.", "page": 86, "first": True}]
        self.assertEqual(len(c.merge_fragments(items)[0]), 1)

    def test_new_paragraph_not_joined(self):
        items = [{"kind": "par", "text": "This ends properly.", "page": 1, "first": False},
                 {"kind": "par", "text": "Another paragraph starts here.", "page": 1, "first": False}]
        self.assertEqual(len(c.merge_fragments(items)[0]), 2)

    def test_closing_quote_after_period_is_a_sentence_end(self):
        self.assertTrue(c.ends_sentence("He said it was safe.”"))
        self.assertFalse(c.ends_sentence("into ‘safe’"))

    def test_headings(self):
        self.assertTrue(c.is_heading("SEX"))
        self.assertTrue(c.is_heading("ELIGIBILITY AND RATIONING"))
        self.assertFalse(c.is_heading("Social work is a service."))


CUT = "does not end like a sentence (text may be cut off)"
MID = "starts mid-sentence (text before it is missing or out of order)"


def par(pid, text, flags=()):
    return {"id": pid, "key": f"p1-k{pid}", "page": 1, "section": "", "text": text, "flags": list(flags),
            "reliability": "review" if flags else "ok", "suspect_ratio": 0.0}


class ManualFixes(unittest.TestCase):
    def test_tsv_parsing_skips_header_and_notes(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "manual_fixes.tsv"
            f.write_text("paragraph\twrong\tright\nP3\tbrown fax\tbrown fox\nP4\t(flag cleared after a look)\t\n"
                         "P5\tstray ;\t\nnot a row\n", encoding="utf-8")
            self.assertEqual(c.load_manual_fixes(f), [(3, "brown fax", "brown fox"), (5, "stray ;", "")])
            self.assertEqual(c.load_manual_fixes(Path(d) / "missing.tsv"), [])

    def test_pair_applied_only_in_its_own_paragraph(self):
        ps = [par(1, "The quick brown fax jumps."), par(2, "Another brown fax here.")]
        covered, log = c.apply_manual_fixes(ps, [(1, "brown fax", "brown fox")])
        self.assertEqual(covered, {1})
        self.assertEqual(ps[0]["text"], "The quick brown fox jumps.")
        self.assertEqual(ps[1]["text"], "Another brown fax here.")
        self.assertEqual(log, [])

    def test_already_applied_counts_as_covered_and_changes_nothing(self):
        ps = [par(1, "The quick brown fox jumps.")]
        covered, log = c.apply_manual_fixes(ps, [(1, "brown fax", "brown fox")])
        self.assertEqual((covered, log, ps[0]["text"]), ({1}, [], "The quick brown fox jumps."))

    def test_stale_id_ambiguous_and_missing_rows_are_logged_not_applied(self):
        ps = [par(1, "a fax and a fax."), par(2, "Nothing to see.")]
        covered, log = c.apply_manual_fixes(ps, [(1, "fax", "fox"), (2, "brown fax", "brown fox"), (9, "x", "y")])
        self.assertEqual(covered, set())
        self.assertEqual(ps[0]["text"], "a fax and a fax.")
        self.assertEqual(len(log), 3)

    def test_deletion_leaves_single_spaces(self):
        ps = [par(1, "It was welcome ; here.")]
        c.apply_manual_fixes(ps, [(1, " ;", "")])
        self.assertEqual(ps[0]["text"], "It was welcome here.")

    def test_flag_cleared_when_the_fix_resolves_it(self):
        p = par(1, "They might not find these services compatible or very welcoming. ;", [CUT])
        c.apply_manual_fixes([p], [(1, "welcoming. ;", "welcoming.")])
        self.assertEqual(c.recheck_flags(p, None, set()), [CUT])
        self.assertEqual((p["flags"], p["reliability"]), ([], "ok"))

    def test_flag_kept_when_its_reason_remains(self):
        p = par(1, "and so the long sentence carries on without a proper endinq", [CUT, MID])
        c.apply_manual_fixes([p], [(1, "endinq", "ending")])
        self.assertEqual(c.recheck_flags(p, None, set()), [])
        self.assertEqual((p["flags"], p["reliability"]), ([CUT, MID], "review"))

    def test_recheck_never_adds_a_flag_cleared_by_hand(self):
        p = par(1, "A quote that ends on a citation line looks cut off to the code (Journal, 9/9/10")
        self.assertEqual(c.recheck_flags(p, None, set()), [])
        self.assertEqual((p["flags"], p["reliability"]), ([], "ok"))

    def test_unknown_words_flag_kept_without_dictionary(self):
        p = par(1, "Some text with zzqx words in it that ends well.", ["9% unknown words"])
        c.recheck_flags(p, None, set())
        self.assertEqual(p["flags"], ["9% unknown words"])

    def test_manual_mode_never_renumbers_and_rewrites_the_review_list(self):
        import json
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            work = Path(d)
            (work / "clean").mkdir()
            ps = [par(1, "First paragraph ends well."), par(2, "Second paragraph is cut off here ;", [CUT]),
                  par(3, "Third paragraph ends well.")]
            (work / "clean" / "paragraphs.json").write_text(json.dumps(ps, indent=1), encoding="utf-8")
            (work / "clean" / "low_reliability.md").write_text("stale list naming P2", encoding="utf-8")
            (work / "manual_fixes.tsv").write_text("paragraph\twrong\tright\nP2\there ;\there.\n", encoding="utf-8")
            log = c.manual_mode(work, None, set())
            out = json.loads((work / "clean" / "paragraphs.json").read_text(encoding="utf-8"))
            self.assertEqual([p["id"] for p in out], [1, 2, 3])
            self.assertEqual((out[1]["text"], out[1]["flags"]), ("Second paragraph is cut off here.", []))
            self.assertTrue((work / "clean" / "paragraphs.json.bak").exists())
            self.assertNotIn("P2", (work / "clean" / "low_reliability.md").read_text(encoding="utf-8"))
            self.assertTrue(any("flag cleared" in x for x in log))
            c.manual_mode(work, None, set())   # second run: nothing left to do, file unchanged
            self.assertEqual(json.loads((work / "clean" / "paragraphs.json").read_text(encoding="utf-8")), out)


if __name__ == "__main__":
    unittest.main()
