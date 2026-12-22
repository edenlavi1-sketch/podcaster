# /// script
# requires-python = ">=3.10"
# dependencies = ["pymupdf"]
# ///
"""A PDF with a selectable text layer (most journal articles) -> the text format tools/import_text.py reads. Free, local, no OCR.

    uv run tools/pdf_import.py article.pdf --out WORK/source.txt [--pages 2-13] [--keep-back-matter]
    python tools/run_pipeline.py import article.pdf --work NAME      (runs this, then import_text.py and flow.py batches)

What it does, from the fonts the PDF itself records (no guessing from pixels):
- the body text is the font size that carries the most characters; blocks in that size are paragraphs, in reading order
  (PyMuPDF's block order: left column, then right column, then the next page);
- a short block in a larger size is a heading ("## Heading"); the largest text on page 1 is the title and is left out;
- smaller text is left out: footnotes, figure and table captions, table cells, the journal's front matter. Running headers and
  page numbers in the top and bottom margins are left out too. The tool prints how much it dropped, so nothing goes silently;
- it stops at the back matter (References, Notes, Acknowledgements, Funding...) unless --keep-back-matter;
- a paragraph cut by a column or page turn is joined to its continuation; a line-end hyphen is removed when the joined word is
  a known word (tools/common_words.txt) or either half is not one; footnote markers glued to words ("welfare.1 Fidesz") go;
- TeX-style accents ("¨Oktem", "Orb´an", "Erdo˘gan") and ligatures (ﬁ, ﬂ) are repaired.
Not handled: tables (describe them from the page), text in images (use the OCR path), right-to-left text (pdf_text_layer.py).
Read the output once against the PDF; it is plain text, so fixes go straight into the .txt before importing, or (better: they
survive a re-import, and the next source gets the generic ones for free) into a fixes file.

Optional repairs (tools/text_repair.py; logged to OUT.repairs.log; off unless asked; --repair = every generic one):
  --drop-junk       "headings" with no word of 3+ letters (an old scan's icons and margin marks); they also block page-turn joins
  --merge-headings  two all-caps headings in a row are one heading broken over two lines
  --pull-quotes     a quoted passage of 8+ words that repeats a sentence of the text (a margin pull-quote inside a paragraph)
  --confusions      an unknown word that the usual OCR confusions (vv/w, rn/m, 1/l ...) turn into exactly one known word
  --keep-boxes [R]  keep boxed text in a smaller font (a case study, R x the body size and up, default 0.85) when it is a wide
                    block of 15+ words; narrow margin notes and short captions are still left out
  --fixes FILE      the source's own repairs (wrong<TAB>right, DROP, SPLIT, HEAD rows), applied last; repeatable
"""
from __future__ import annotations

import argparse
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import text_repair as TR      # noqa: E402
BACK_MATTER = re.compile(r"^(references|bibliography|works cited|notes|endnotes|acknowledge?ments?|funding|declaration of "
                         r"conflicting interests|conflicts? of interest|orcid|supplemental material|author biograph(y|ies)|"
                         r"appendix)\b", re.I)
LABELS = re.compile(r"^(abstract|summary)\b[.:]?\s*", re.I)          # a bold label at the start of a body block -> heading
SKIP_LABELS = re.compile(r"^(keywords?|key words|corresponding author|article history|received|accepted)\b", re.I)
PREFIX_ACCENTS = {"¨": "̈", "´": "́", "`": "̀", "˘": "̆", "˙": "̇", "ˇ": "̌", "˜": "̃",
                  "}": "̋"}       # TeX fonts put the accent before its letter; "}" is the Hungarian double acute (ő, ű)
SUFFIX_ACCENTS = {"¸": "̧", "˛": "̨"}                       # cedilla and ogonek come after their letter
LIGATURES = {"ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl", "­": ""}
END = re.compile(r"[.?!:;’'\")\]]$")
FOOTNOTE = re.compile(r"(?<=[a-z][.,;])\d{1,2}(?= [A-Za-z(])|(?<=\)[.,;])\d{1,2}(?= [A-Za-z(])")


def load_words(path: Path = HERE / "common_words.txt") -> set[str]:
    try:
        return set(path.read_text(encoding="utf-8").split())
    except OSError:
        return set()


def fix_accents(t: str) -> str:
    """"¨ Oktem" -> "Öktem", "Orb´an" -> "Orbán", "Oni¸s" -> "Öniş". Only a mark right before (or after) a letter changes."""
    for mark, comb in PREFIX_ACCENTS.items():
        letters = "oOuU" if mark == "}" else "A-Za-zıİ"
        t = re.sub(re.escape(mark) + r"\s?([" + letters + "])", lambda m: m.group(1) + comb, t)
    for mark, comb in SUFFIX_ACCENTS.items():
        t = re.sub(r"([A-Za-z])\s?" + re.escape(mark), lambda m: m.group(1) + comb, t)
    t = t.replace("ı̇", "i")
    return unicodedata.normalize("NFC", t)


def fix_text(t: str) -> str:
    for a, b in LIGATURES.items():
        t = t.replace(a, b)
    t = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", " ", t)          # control characters some fonts use for bullets
    return fix_accents(t)


def join_hyphen(left: str, right: str, words: set[str]) -> str:
    """Join two pieces where `left` ends with a hyphen. Keep the hyphen only when both halves are known words of 3+ letters and
    the joined word is not (post-communist, child-rearing); otherwise it is a line-break hyphen (au-tocratic, pen-sioners)."""
    head = re.search(r"([A-Za-z]+)-$", left)
    tail = re.match(r"[a-z]+", right)
    if not head or not tail:
        return left + right
    a, b = head.group(1).lower(), tail.group(0)
    keep = (a + b) not in words and len(a) >= 3 and len(b) >= 3 and a in words and b in words
    return left + right if keep else left[:-1] + right


def block_text(raw: str, words: set[str]) -> str:
    """A text block's lines -> one line: hyphens at line ends resolved, whitespace collapsed, accents and ligatures repaired."""
    out = ""
    for line in (l.strip() for l in fix_text(raw).split("\n")):
        if not line:
            continue
        if out.endswith("-") and line[:1].islower():
            out = join_hyphen(out, line, words)
        elif out.endswith("-") and line[:1].isupper():     # a compound split at the line end: Esping- / Andersenian
            out += line
        else:
            out = f"{out} {line}" if out else line
    return re.sub(r"\s+", " ", out).strip()


def continues(prev: str, nxt: str) -> bool:
    """Does `nxt` continue the paragraph `prev` (cut by a column or page turn)? Yes when it starts in lower case or with an
    opening bracket, or when `prev` has no closing punctuation."""
    return bool(nxt) and (nxt[0].islower() or nxt[0] in "([" or not END.search(prev))


def assemble(items: list[tuple[str, str]], words: set[str]) -> list[str]:
    """[(kind, text)] with kind "h" (heading) or "p" (body block), in reading order -> lines for import_text.py."""
    paras: list[list[str]] = []
    for kind, text in items:
        if kind == "p" and paras and paras[-1][0] == "p" and continues(paras[-1][1], text):
            prev = paras[-1][1]
            joined = join_hyphen(prev, text, words) if prev.endswith("-") and text[:1].islower() else prev + " " + text
            paras[-1][1] = joined
        else:
            paras.append([kind, text])
    return [("## " + t) if k == "h" else FOOTNOTE.sub("", t) for k, t in paras]


def drop_front_matter(items: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """Headings before the first paragraph are front matter (authors, affiliations in a larger size), except the one right
    before it ("Abstract", "Introduction"). Body-size scraps of up to three words before it ("Article") go too."""
    first = next((i for i, (k, t) in enumerate(items) if k == "p" and len(t.split()) > 3), len(items))
    keep = [items[first - 1]] if first and items[first - 1][0] == "h" else []
    return keep + items[first:]


def classify(blocks: list[dict], body: float, title_size: float | None, page_h: float, keep_boxes: float | None = None,
             page_w: float = 0.0) -> tuple[list[tuple[str, str]], int, bool]:
    """One page's blocks -> ([(kind, text)], words dropped, back matter reached). A block: {"text", "size", "y0", "y1"}
    (+ "x0", "x1" for --keep-boxes)."""
    out, dropped = [], 0
    for b in blocks:
        text, size = b["text"], b["size"]
        n = len(text.split())
        if not text:
            continue
        if (b["y1"] < 0.08 * page_h or b["y0"] > 0.94 * page_h) and n <= 15:       # running header, footer, page number
            dropped += n
            continue
        if title_size and size >= title_size - 0.1:                                 # the title on page 1
            continue
        if BACK_MATTER.match(text) and n <= 6 and size >= body - 0.3:
            return out, dropped, True
        if size >= body + 1.0 and n <= 20:
            out.append(("h", text))
        elif abs(size - body) < 0.6:
            if SKIP_LABELS.match(text):
                dropped += n
                continue
            m = LABELS.match(text)
            if m and len(text) > m.end():
                out += [("h", m.group(1).capitalize()), ("p", text[m.end():].strip())]
            else:
                out.append(("p", text))
        elif (keep_boxes and size >= keep_boxes * body and n >= 15 and page_w
              and b.get("x1", 0) - b.get("x0", 0) >= 0.45 * page_w):              # --keep-boxes: a wide box in a smaller font
            out.append(("p", text))
        else:
            dropped += n
    return out, dropped, False


def parse_pages(spec: str | None, n: int) -> list[int]:
    if not spec:
        return list(range(1, n + 1))
    pages: list[int] = []
    for part in spec.split(","):
        a, _, b = part.strip().partition("-")
        pages += range(int(a), int(b or a) + 1)
    return [p for p in pages if 1 <= p <= n]


def open_pdf(path: str):
    try:
        import pymupdf as fitz
    except ImportError:
        import fitz
    return fitz.open(path)


def read_pdf(path: Path, pages: list[int] | None, words: set[str], keep_back: bool, keep_boxes: float | None = None,
             drop_junk: bool = False) -> tuple[list[str], dict]:

    doc = open_pdf(str(path))
    pages = pages or list(range(1, doc.page_count + 1))
    per_page, sizes = [], Counter()
    for pn in pages:
        page = doc[pn - 1]
        plain = {tuple(round(x) for x in b[:4]): b[4] for b in page.get_text("blocks") if b[6] == 0}
        blocks = []
        for b in page.get_text("dict")["blocks"]:
            if b["type"] != 0:
                continue
            spans = [s for l in b["lines"] for s in l["spans"] if s["text"].strip()]
            if not spans:
                continue
            weight = Counter()
            for s in spans:
                weight[round(s["size"], 1)] += len(s["text"].strip())
            size = weight.most_common(1)[0][0]
            sizes.update(weight)
            key = tuple(round(x) for x in b["bbox"])            # the same block in "blocks" mode (which keeps the spaces)
            raw = plain.get(key)
            if raw is None:
                raw = "\n".join(" ".join(s["text"] for s in l["spans"]) for l in b["lines"])
            blocks.append({"text": block_text(raw, words), "size": size,
                           "y0": b["bbox"][1], "y1": b["bbox"][3], "x0": b["bbox"][0], "x1": b["bbox"][2]})
        per_page.append((pn, page.rect.height, page.rect.width, blocks))
    body = sizes.most_common(1)[0][0] if sizes else 10.0
    first = [b["size"] for pn, _, _, bl in per_page if pn == pages[0] for b in bl]
    title = max(first) if first and max(first) >= body * 1.4 else None
    items, dropped, stopped_at, junk = [], 0, None, 0
    for pn, h, w, blocks in per_page:
        got, d, back = classify(blocks, body, title if pn == pages[0] else None, h, keep_boxes, w)
        if drop_junk:       # before assembling: a junk "heading" between two halves of a paragraph would stop the join
            junk += sum(1 for k, x in got if k == "h" and TR.is_junk(x))
            got = [(k, TR.trim_heading(x) if k == "h" else x) for k, x in got if not (k == "h" and TR.is_junk(x))]
        items += got
        dropped += d
        if back and not keep_back:
            stopped_at = pn
            break
    items = drop_front_matter(items)
    lines = assemble(items, words)
    return lines, {"body": body, "dropped": dropped, "stopped_at": stopped_at, "pages": len(pages), "junk": junk}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pdf")
    ap.add_argument("--out", required=True, help="the .txt to write (one paragraph per line, ## headings)")
    ap.add_argument("--pages", help="e.g. 2-13 or 1,3-5 (default: all)")
    ap.add_argument("--keep-back-matter", action="store_true", help="don't stop at References / Notes / Acknowledgements")
    ap.add_argument("--repair", action="store_true", help="every generic repair: --drop-junk --merge-headings --pull-quotes --confusions --keep-boxes")
    ap.add_argument("--drop-junk", action="store_true", help="drop headings with no word of 3+ letters (scan marks, icons)")
    ap.add_argument("--merge-headings", action="store_true", help="two all-caps headings in a row -> one")
    ap.add_argument("--pull-quotes", action="store_true", help="remove margin pull-quotes that repeat a sentence of the text")
    ap.add_argument("--confusions", action="store_true", help="OCR letter confusions against tools/common_words.txt (knovvledge)")
    ap.add_argument("--keep-boxes", nargs="?", type=float, const=0.85, default=None,
                    help="keep wide boxed text in a smaller font (R x body size, default 0.85): case studies")
    ap.add_argument("--fixes", action="append", default=[], help="the source's own fixes file (see tools/text_repair.py)")
    a = ap.parse_args()
    if a.repair:
        a.drop_junk = a.merge_headings = a.pull_quotes = a.confusions = True
        a.keep_boxes = a.keep_boxes or 0.85
    words = load_words()
    try:
        n = open_pdf(a.pdf).page_count
    except Exception as e:      # not a PDF, or no text layer at all
        sys.exit(f"can't open {a.pdf}: {e}")
    lines, info = read_pdf(Path(a.pdf), parse_pages(a.pages, n), words, a.keep_back_matter, a.keep_boxes, a.drop_junk)
    steps = {s for s, on in (("merge_headings", a.merge_headings), ("pull_quotes", a.pull_quotes),
                             ("confusions", a.confusions)) if on}
    lines, log = TR.repair(lines, steps, [Path(f) for f in a.fixes])
    if info["junk"]:
        log.insert(0, f"junk headings dropped: {info['junk']}")
    if a.keep_boxes:
        log.insert(0, f"boxed text in {a.keep_boxes:g} x the body size and up kept (wide blocks of 15+ words)")
    if log:
        lf = Path(a.out).with_suffix(".repairs.log")
        lf.parent.mkdir(parents=True, exist_ok=True)
        lf.write_text("\n".join(log) + "\n", encoding="utf-8")
        print(f"{len(log)} repair line(s) -> {lf}" + "".join(f"\n  {x}" for x in log if "NOT FOUND" in x))
    paras = [l for l in lines if not l.startswith("## ")]
    if not paras:
        sys.exit("no text found: the PDF has no text layer (a scan?). Use `run_pipeline.py source` (OCR) instead.")
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    words_n = sum(len(p.split()) for p in paras)
    stop = f", stopped at the back matter on page {info['stopped_at']}" if info["stopped_at"] else ""
    print(f"{len(paras)} paragraphs, {len(lines) - len(paras)} headings, {words_n:,} words -> {out} "
          f"(body text {info['body']:g} pt; {info['dropped']:,} words of headers, footnotes, captions and tables left out{stop})")


if __name__ == "__main__":
    main()
