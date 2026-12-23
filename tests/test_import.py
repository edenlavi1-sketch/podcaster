"""Tests for tools/import_text.py. Run: python -m unittest discover tests -v"""
import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("i", Path(__file__).parent.parent / "tools" / "import_text.py")
i = importlib.util.module_from_spec(spec)
spec.loader.exec_module(i)


class ToParagraphs(unittest.TestCase):
    def test_trailing_comma_joins_next_line(self):
        self.assertEqual(i.to_paragraphs(["First,", "second line.", "Third."]),
                         [("First, second line.", 1), ("Third.", 1)])

    def test_blank_line_starts_new_part(self):
        self.assertEqual(i.to_paragraphs(["A.", "", "B.", "", "", "C."]), [("A.", 1), ("B.", 2), ("C.", 3)])

    def test_leading_and_repeated_blanks_ignored(self):
        self.assertEqual(i.to_paragraphs(["", "", "A."]), [("A.", 1)])

    def test_heading_names_the_section_and_is_not_a_paragraph(self):
        self.assertEqual(i.to_paragraphs(["## One", "A.", "", "B.", "## Two", "C."]), [("A.", "One"), ("B.", "One"), ("C.", "Two")])

    def test_hebrew_lines(self):
        self.assertEqual(len(i.to_paragraphs(["אני אתחיל,", "לפני כמה שנים.", "", "שורה אחרת."])), 2)


A = 'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'
P = 'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"'
R = 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
REL = "http://schemas.openxmlformats.org/package/2006/relationships"


def shape(ph: str | None, *paras: str) -> str:
    nv = f'<p:nvSpPr><p:cNvPr id="1" name="s"/><p:cNvSpPr/><p:nvPr>{f"<p:ph type=\"{ph}\"/>" if ph else ""}</p:nvPr></p:nvSpPr>'
    body = "".join(f"<a:p>{''.join(f'<a:r><a:t>{t}</a:t></a:r>' for t in p.split('|'))}</a:p>" for p in paras)
    return f"<p:sp>{nv}<p:txBody>{body}</p:txBody></p:sp>"


def slide(shapes: str, hidden: bool = False) -> str:
    return f'<p:sld {A} {P} {R}{" show=\"0\"" if hidden else ""}><p:cSld><p:spTree>{shapes}</p:spTree></p:cSld></p:sld>'


def make_pptx(path: Path, slides: list[str], notes: dict[int, str]) -> None:
    """A minimal .pptx: presentation.xml lists the slides (in an order unlike their file names), slide rels point to notes."""
    import zipfile
    order = list(range(len(slides)))[::-1]          # slide files numbered backwards: show order comes from presentation.xml
    with zipfile.ZipFile(path, "w") as z:
        ids = "".join(f'<p:sldId id="{256 + k}" r:id="rId{k + 1}"/>' for k in range(len(slides)))
        z.writestr("ppt/presentation.xml", f"<p:presentation {P} {R}><p:sldIdLst>{ids}</p:sldIdLst></p:presentation>")
        z.writestr("ppt/_rels/presentation.xml.rels", f'<Relationships xmlns="{REL}">' + "".join(
            f'<Relationship Id="rId{k + 1}" Type="x/slide" Target="slides/slide{order[k] + 1}.xml"/>' for k in range(len(slides)))
            + "</Relationships>")
        for k, xml in enumerate(slides):
            z.writestr(f"ppt/slides/slide{order[k] + 1}.xml", xml)
            if k in notes:
                z.writestr(f"ppt/slides/_rels/slide{order[k] + 1}.xml.rels", f'<Relationships xmlns="{REL}"><Relationship '
                           f'Id="rId9" Type="x/notesSlide" Target="../notesSlides/notesSlide{k + 1}.xml"/></Relationships>')
                z.writestr(f"ppt/notesSlides/notesSlide{k + 1}.xml", f"<p:notes {A} {P} {R}><p:cSld><p:spTree>"
                           f"{shape('sldImg')}{shape('body', notes[k])}{shape('sldNum', '7')}</p:spTree></p:cSld></p:notes>")


class Pptx(unittest.TestCase):
    """.pptx slides (added 2026-12-23): show order, titles as sections, bullets and notes as paragraphs, no slide furniture."""

    def test_slides_notes_and_order(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "lesson.pptx"
            make_pptx(f, [
                slide(shape("ctrTitle", "Welfare states") + shape("subTitle", "Lesson 3")),
                slide(shape("title", "Three models") + shape(None, "Liberal: |means-tested aid.", "Conservative.")
                      + shape("sldNum", "2") + shape("ftr", "Course 101")),
                slide(shape("title", "Hidden draft") + shape(None, "Not shown."), hidden=True),
                slide(shape(None, "A slide without a title.")),
            ], {1: "Esping-Andersen wrote this in 1990."})
            lines = i.read_lines(f)
        self.assertEqual(lines, ["## Welfare states", "Lesson 3", "",
                                 "## Three models", "Liberal: means-tested aid.", "Conservative.", "Esping-Andersen wrote this in 1990.", "",
                                 "## Slide 4", "A slide without a title.", ""])
        paras = i.to_paragraphs(lines)
        self.assertEqual(paras[1], ("Liberal: means-tested aid.", "Three models"))
        self.assertEqual(paras[-1], ("A slide without a title.", "Slide 4"))


if __name__ == "__main__":
    unittest.main()
