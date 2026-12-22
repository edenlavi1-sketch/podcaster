"""Tests for tools/pdf_import.py (text-layer PDF -> import_text.py lines). Run: python -m unittest discover tests -v"""
import importlib.util
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("pi", Path(__file__).parent.parent / "tools" / "pdf_import.py")
pi = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pi)

WORDS = {"autocratic", "pensioners", "post", "communist", "child", "rearing", "welfare", "state"}

try:
    import pymupdf as fitz
except ImportError:
    try:
        import fitz
    except ImportError:
        fitz = None


class Text(unittest.TestCase):
    def test_tex_accents(self):
        self.assertEqual(pi.fix_accents("Kerem Gabriel ¨ Oktem"), "Kerem Gabriel Öktem")
        self.assertEqual(pi.fix_accents("Orb´an and Erdo˘gan"), "Orbán and Erdoğan")
        self.assertEqual(pi.fix_accents("¨ Onis¸, Gy}ory, Heged}us"), "Öniş, Győry, Hegedűs")    # the cedilla follows its letter
        self.assertEqual(pi.fix_accents("vis-`a-vis"), "vis-à-vis")

    def test_curly_brace_alone_is_left(self):
        self.assertEqual(pi.fix_accents("a set {x} here"), "a set {x} here")

    def test_ligatures_and_control_characters(self):
        self.assertEqual(pi.fix_text("conﬁned ﬂows\x02 here"), "confined flows  here")

    def test_line_break_hyphen_removed_compound_kept(self):
        self.assertEqual(pi.join_hyphen("au-", "tocratic rule", WORDS), "autocratic rule")
        self.assertEqual(pi.join_hyphen("low-income pen-", "sioners", WORDS), "low-income pensioners")
        self.assertEqual(pi.join_hyphen("post-", "communist", WORDS), "post-communist")
        self.assertEqual(pi.join_hyphen("child-", "rearing", WORDS), "child-rearing")

    def test_block_text_joins_lines(self):
        raw = "Welfare states were au-\ntocratic in Esping-\nAndersenian terms,\n  and   more."
        self.assertEqual(pi.block_text(raw, WORDS), "Welfare states were autocratic in Esping-Andersenian terms, and more.")


class Assemble(unittest.TestCase):
    def test_paragraph_cut_by_a_column_is_joined(self):
        items = [("h", "Hungary"), ("p", "The reform was cut in"), ("p", "two by the page."), ("p", "A new paragraph.")]
        self.assertEqual(pi.assemble(items, WORDS), ["## Hungary", "The reform was cut in two by the page.", "A new paragraph."])

    def test_lower_case_start_continues_even_after_a_full_stop(self):
        self.assertEqual(pi.assemble([("p", "It ends with a citation (Vidra, 2018)."), ("p", "and goes on.")], WORDS),
                         ["It ends with a citation (Vidra, 2018). and goes on."])

    def test_bracket_start_continues(self):
        self.assertEqual(pi.assemble([("p", "organized by municipalities)"), ("p", "(Vidra, 2018). Next.")], WORDS),
                         ["organized by municipalities) (Vidra, 2018). Next."])

    def test_new_sentence_after_a_full_stop_is_a_new_paragraph(self):
        self.assertEqual(len(pi.assemble([("p", "One ends."), ("p", "Two starts.")], WORDS)), 2)

    def test_hyphen_across_blocks(self):
        self.assertEqual(pi.assemble([("p", "the welfare of low-income pen-"), ("p", "sioners grew.")], WORDS),
                         ["the welfare of low-income pensioners grew."])

    def test_footnote_markers_removed(self):
        lines = pi.assemble([("p", "Hungarians' welfare.1 Fidesz won. In pensions,2 the government acted (Kapar, 2015).4 They cut.")], WORDS)
        self.assertEqual(lines, ["Hungarians' welfare. Fidesz won. In pensions, the government acted (Kapar, 2015). They cut."])

    def test_numbers_are_not_footnotes(self):
        line = "It fell from 0.55 in 2006 to 0.1 in 2019, and 22% of GDP."
        self.assertEqual(pi.assemble([("p", line)], WORDS), [line])

    def test_front_matter_dropped_but_the_last_heading_kept(self):
        items = [("p", "Article"), ("h", "Dorottya Szikra Center for Social Sciences"), ("h", "Abstract"), ("p", "The abstract text is here.")]
        self.assertEqual(pi.drop_front_matter(items), [("h", "Abstract"), ("p", "The abstract text is here.")])


class Classify(unittest.TestCase):
    def blk(self, text, size=10.0, y0=300, y1=320):
        return {"text": text, "size": size, "y0": y0, "y1": y1}

    def test_kinds(self):
        blocks = [self.blk("202 Journal of European Social Policy 33(2)", y0=32, y1=44),   # running header
                  self.blk("Introduction", 12.0), self.blk("Body text of the article."),
                  self.blk("Figure 1. The process.", 9.0), self.blk("1. A footnote.", 9.0)]
        out, dropped, back = pi.classify(blocks, 10.0, None, 697)
        self.assertEqual(out, [("h", "Introduction"), ("p", "Body text of the article.")])
        self.assertFalse(back)
        self.assertGreater(dropped, 0)

    def test_title_left_out_and_abstract_label_split(self):
        blocks = [self.blk("An illiberal welfare state emerging?", 17.9),
                  self.blk("Abstract Mainstream research has mostly confined itself."),
                  self.blk("Keywords welfare state, Hungary")]
        out, _, _ = pi.classify(blocks, 10.0, 17.9, 697)
        self.assertEqual(out, [("h", "Abstract"), ("p", "Mainstream research has mostly confined itself.")])

    def test_stops_at_back_matter(self):
        out, _, back = pi.classify([self.blk("Last words."), self.blk("References"), self.blk("Akkan, B (2018).")], 10.0, None, 697)
        self.assertTrue(back)
        self.assertEqual(out, [("p", "Last words.")])

    def test_a_sentence_starting_with_notes_is_not_back_matter(self):
        _, _, back = pi.classify([self.blk("Notes from the field show that workers often stayed late into the evening.")],
                                 10.0, None, 697)
        self.assertFalse(back)

    def test_page_ranges(self):
        self.assertEqual(pi.parse_pages("2-4,7", 10), [2, 3, 4, 7])
        self.assertEqual(pi.parse_pages(None, 3), [1, 2, 3])


@unittest.skipIf(fitz is None, "pymupdf not installed for this Python (the tool itself runs through uv)")
class WholePdf(unittest.TestCase):
    def test_small_article(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "a.pdf"
            doc = fitz.open()
            p = doc.new_page(width=535, height=697)
            p.insert_text((54, 40), "Journal of Tests 1(1)", fontsize=8)
            p.insert_text((54, 110), "A Title For Testing", fontsize=18)
            p.insert_text((54, 200), "Introduction", fontsize=12)
            p.insert_textbox(fitz.Rect(54, 210, 480, 300), "Welfare states were built by au-\ntocratic regimes, the article says.",
                             fontsize=10)
            p.insert_textbox(fitz.Rect(54, 310, 480, 400), "Its second paragraph ends here.", fontsize=10)
            p.insert_textbox(fitz.Rect(54, 600, 480, 640), "1. A footnote in small type.", fontsize=8)
            p2 = doc.new_page(width=535, height=697)
            p2.insert_text((54, 100), "References", fontsize=10)
            p2.insert_textbox(fitz.Rect(54, 110, 480, 200), "Akkan, B (2018) Something.", fontsize=10)
            doc.save(str(path))
            lines, info = pi.read_pdf(path, None, pi.load_words(), False)
            self.assertEqual(lines, ["## Introduction", "Welfare states were built by autocratic regimes, the article says.",
                                     "Its second paragraph ends here."])
            self.assertEqual(info["stopped_at"], 2)


if __name__ == "__main__":
    unittest.main()
