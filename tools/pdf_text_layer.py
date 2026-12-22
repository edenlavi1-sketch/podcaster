# /// script
# requires-python = ">=3.10"
# dependencies = ["pymupdf"]
# ///
"""Right-to-left PDFs (Hebrew, Arabic) -> paragraphs for tools/import_text.py. Free, local.

    uv run tools/pdf_text_layer.py article.pdf --out work/article/source_he.txt [--lang heb+eng --pages 1-5,8-10]

Why not the normal OCR step: tools/ocr_pdf.py builds lines from word positions left to right and finds paragraphs by a LEFT indent,
which reverses every Hebrew line and merges whole pages into one block. And why not the PDF's own text layer: older Hebrew PDFs
store it in a shifted encoding and in visual order, and lines that mix Hebrew with English come out with their pieces swapped
(tried and dropped, 2026-11-21).
This tool renders each page and uses Tesseract's own plain-text output, which already handles right-to-left reading order and
splits paragraphs. Then: invisible direction marks are removed, bare page numbers dropped, a paragraph cut by a page turn is joined
to its continuation, and a short line with no final full stop becomes a heading ("## heading").
Leave out reference lists and tables with --pages (tables come out as fragments; describe them from the page image instead).

Optional repairs (tools/text_repair.py; each logged to OUT.repairs.log, off unless asked; --repair = every generic one):
  --drop-browser   a browser's print header and footer (a page printed from a web viewer: "Firefox https://...", "1 of 10 <date>")
  --drop-junk      "headings" and short lines with no word of 3+ letters (watermark and scan debris)
  --join           a paragraph with no closing punctuation continues in the next (Tesseract often splits a paragraph per line)
  --maqaf          a maqaf read as a double quote (חוץ"ממסדיות -> חוץ-ממסדיות, ה"70 -> ה-70); acronyms stay
  --parens         a closing bracket flipped by right-to-left reading: (הד, 2002( -> (הד, 2002)
  --confusions     ד/ר, ב/כ, ג/נ, ה/ח swaps when the swapped word is far more frequent in the same text (עוברים -> עובדים);
                   Latin words: the usual OCR confusions against tools/common_words.txt
  --he-common      tools/ocr_fixes_he.tsv: confusions that are never real words (צרק חברתי, עבורדה, עלזידי ...)
  --fixes FILE     the source's own repairs (wrong<TAB>right, DROP, SPLIT, HEAD rows; see text_repair.py), after the rest;
                   repeat for several files
  --review         OUT.review.md: Latin "words" inside Hebrew text (mostly misread Hebrew words), to fill a fixes file
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import text_repair as TR      # noqa: E402

FALLBACK_TESSERACT = r"C:\softwares\Tesseract-OCR\tesseract.exe"
MARKS = re.compile(r"[\u200e\u200f\u202a-\u202e\u2066-\u2069]")
END = (".", ":", "?", "!", '"', "”", ")")


def parse_pages(spec: str | None, n: int) -> list[int]:
    if not spec:
        return list(range(1, n + 1))
    pages: list[int] = []
    for part in spec.split(","):
        a, _, b = part.strip().partition("-")
        pages += range(int(a), int(b or a) + 1)
    return [p for p in pages if 1 <= p <= n]


def clean_block(block: str) -> str:
    return re.sub(r"\s+", " ", MARKS.sub("", block)).strip()


def is_heading(text: str) -> bool:
    return len(text.split()) <= 7 and not text.endswith(END + (",",))


def to_paragraphs(pages: list[list[str]]) -> list[str]:
    """pages of OCR blocks -> paragraphs; a block that does not end a sentence at the bottom of a page continues on the next page."""
    out: list[str] = []
    carry = ""
    for blocks in pages:
        blocks = [b for b in blocks if b and not re.fullmatch(r"\d{1,3}", b)]
        for k, b in enumerate(blocks):
            if carry:
                b, carry = carry + " " + b, ""
            if is_heading(b):
                out.append("## " + b)
            elif k == len(blocks) - 1 and not b.endswith(END):
                carry = b
            else:
                out.append(b)
    if carry:
        out.append(carry)
    return out


def main() -> None:
    import pymupdf
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pdf")
    ap.add_argument("--out", required=True)
    ap.add_argument("--lang", default="heb+eng")
    ap.add_argument("--pages", help="1-based pages to read, e.g. 1-5,8-10 (leave out tables and the reference list)")
    ap.add_argument("--dpi", type=int, default=300)
    ap.add_argument("--psm", type=int, default=4)
    ap.add_argument("--tesseract", default=None)
    ap.add_argument("--repair", action="store_true", help="every generic repair below (not --fixes)")
    for flag, what in (("--drop-browser", "a browser's print header and footer"), ("--drop-junk", "lines with no word of 3+ letters"),
                       ("--join", "join a paragraph with no closing punctuation to the next"),
                       ("--maqaf", "a maqaf read as a double quote"), ("--parens", "closing brackets flipped by right-to-left OCR"),
                       ("--confusions", "letter swaps checked against the text's own frequent words"),
                       ("--he-common", "tools/ocr_fixes_he.tsv"), ("--review", "write OUT.review.md (Latin tokens in Hebrew text)")):
        ap.add_argument(flag, action="store_true", help=what)
    ap.add_argument("--fixes", action="append", default=[], help="the source's own fixes file (see tools/text_repair.py)")
    a = ap.parse_args()
    if a.repair:
        for k in ("drop_browser", "drop_junk", "join", "maqaf", "parens", "confusions", "he_common", "review"):
            setattr(a, k, True)
    tess = a.tesseract or next((c for c in ("tesseract", FALLBACK_TESSERACT)
                                if subprocess.run([c, "--version"], capture_output=True).returncode == 0), None)
    if not tess:
        sys.exit("tesseract not found")
    doc = pymupdf.open(a.pdf)
    tmp = Path(tempfile.mkdtemp(prefix="rtl_"))
    pages: list[list[str]] = []
    # the raw OCR of each page is cached next to OUT (OUT.ocr.json, keyed on the PDF and the OCR settings), so adding a repair
    # or a fix and running again takes seconds, not a new OCR pass
    import hashlib
    import json
    cache_f = Path(a.out).with_suffix(".ocr.json")
    key = hashlib.sha256(Path(a.pdf).read_bytes() + f"{a.lang}|{a.dpi}|{a.psm}".encode()).hexdigest()[:16]
    cache = json.loads(cache_f.read_text(encoding="utf-8")) if cache_f.exists() else {}
    if cache.get("key") != key:
        cache = {"key": key, "pages": {}}
    for p in parse_pages(a.pages, len(doc)):
        text = cache["pages"].get(str(p))
        if text is None:
            img = tmp / f"p{p:03d}.png"
            doc[p - 1].get_pixmap(dpi=a.dpi).save(str(img))
            r = subprocess.run([tess, str(img), "stdout", "-l", a.lang, "--psm", str(a.psm)], capture_output=True)
            text = cache["pages"][str(p)] = r.stdout.decode("utf-8", "replace")
            Path(a.out).parent.mkdir(parents=True, exist_ok=True)
            cache_f.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
        blocks = [clean_block(b) for b in re.split(r"\n\s*\n", text) if b.strip()]
        if a.drop_browser:          # before the paragraphs: a footer at the page bottom would stop a page-turn join
            blocks = [b for b in blocks if not TR.is_browser_line(b)]
        pages.append(blocks)
    pars = to_paragraphs(pages)
    steps = {s for s, on in (("junk", a.drop_junk), ("join", a.join), ("maqaf", a.maqaf), ("parens", a.parens),
                                    ("confusions", a.confusions)) if on}
    fixes = ([TR.HEBREW_COMMON] if a.he_common else []) + [Path(f) for f in a.fixes]
    pars, log = TR.repair(pars, steps, fixes)
    if a.drop_browser:
        log.insert(0, "browser headers and footers dropped before the paragraphs were built")
    if log:
        lf = Path(a.out).with_suffix(".repairs.log")
        lf.write_text("\n".join(log) + "\n", encoding="utf-8")
        print(f"{len(log)} repair line(s) -> {lf}" + "".join(f"\n  {x}" for x in log if "NOT FOUND" in x))
    if a.review:
        rows = TR.latin_in_hebrew(pars)
        rv = Path(a.out).with_suffix(".review.md")
        rv.write_text("# Latin tokens inside Hebrew text (probably misread Hebrew words): fix them in a --fixes file\n\n"
                      "line\ttoken\tcontext\n" + "\n".join(rows) + "\n", encoding="utf-8")
        print(f"{len(rows)} Latin token(s) in Hebrew text to review -> {rv}")
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text("\n".join(pars) + "\n", encoding="utf-8")
    heads = sum(p.startswith("## ") for p in pars)
    print(f"{len(pages)} page(s) read; {len(pars) - heads} paragraphs, {heads} headings -> {a.out}")


if __name__ == "__main__":
    main()
