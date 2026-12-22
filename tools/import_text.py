# /// script
# requires-python = ">=3.10"
# dependencies = ["python-docx"]
# ///
"""Import text that did NOT come from OCR (a .txt or .docx) into the same format the OCR pipeline produces.

    uv run tools/import_text.py story.docx --work work/story [--translation story_en.txt]

Writes <work>/clean/paragraphs.json (+ clean.txt), so index_paragraphs / validate_script / lint_script / prepare_tts all work unchanged.

Paragraphs: every non-empty line is a paragraph, except that a line ending in a comma continues on the next line (word processors
and copy-paste often break a sentence there). Blank lines separate parts ("Part 1", "Part 2"...) used only for batching.
A line "## Title" starts a section named Title (not a paragraph); blank lines inside it do not split it. Use it to keep a book's headings.

--translation: a text file with ONE LINE PER PARAGRAPH (same count as the source paragraphs) holding the translation. The translation
becomes `text` (what the script is checked against); the original is kept in `text_src`. Use it when the voice does not speak the
source language (Kokoro has no Hebrew).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path


def read_lines(path: Path) -> list[str]:
    if path.suffix.lower() == ".docx":
        import docx
        lines: list[str] = []
        for p in docx.Document(str(path)).paragraphs:
            lines.extend(p.text.split("\n"))   # Word keeps soft line breaks (blank lines between parts) inside one paragraph
        return lines
    return path.read_text(encoding="utf-8-sig").splitlines()


def to_paragraphs(lines: list[str]) -> list[tuple[str, int | str]]:
    """-> [(text, part)]; part is a number, or a heading's title after a "## Title" line. A trailing comma joins a line to the next;
    blank lines start a new numbered part (not inside a titled section)."""
    out: list[tuple[str, int | str]] = []
    part: int | str = 1
    buf = ""
    started = False
    for raw in lines:
        s = raw.strip()
        if s.startswith("## "):
            if buf:
                out.append((buf, part))
                buf = ""
            part, started = s[3:].strip(), False
            continue
        if not s:
            if buf:
                out.append((buf, part))
                buf = ""
            if started and isinstance(part, int):
                part += 1
            started = False
            continue
        started = True
        buf = f"{buf} {s}".strip() if buf else s
        if not s.endswith(","):
            out.append((buf, part))
            buf = ""
    if buf:
        out.append((buf, part))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("source")
    ap.add_argument("--work", required=True)
    ap.add_argument("--translation")
    a = ap.parse_args()
    paras = to_paragraphs(read_lines(Path(a.source)))
    trans = None
    if a.translation:
        trans = [l.strip() for l in Path(a.translation).read_text(encoding="utf-8-sig").splitlines() if l.strip()]
        if len(trans) != len(paras):
            sys.exit(f"translation has {len(trans)} paragraphs but the source has {len(paras)}: one line per paragraph, same order")
    out = Path(a.work) / "clean"
    out.mkdir(parents=True, exist_ok=True)
    recs = []
    for i, (text, part) in enumerate(paras):
        body = trans[i] if trans else text
        slug = "-".join(re.findall(r"[a-z0-9]+", body.lower())[:3]) or f"par{i + 1}"
        rec = {"id": i + 1, "key": f"p0-{slug}", "page": 0, "section": part if isinstance(part, str) else f"Part {part}", "text": body,
               "reliability": "ok", "flags": [], "suspect_ratio": 0.0}
        if trans:
            rec["text_src"] = text
        recs.append(rec)
    (out / "paragraphs.json").write_text(json.dumps(recs, indent=1, ensure_ascii=False), encoding="utf-8")
    (out / "clean.txt").write_text("\n\n".join(r["text"] for r in recs) + "\n", encoding="utf-8")
    print(f"{len(recs)} paragraphs in {len({r['section'] for r in recs})} section(s) -> {out / 'paragraphs.json'}")


if __name__ == "__main__":
    main()
