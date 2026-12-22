#!/usr/bin/env python3
"""Stage 3: number paragraphs and cut batches. Replaces the LLM 'paragraph-indexer' skill. No tokens.

    python tools/index_paragraphs.py work/mybook [--min 6] [--max 10]

Reads clean/paragraphs.json. Writes:
    batches/batch_NN.input.txt   '[P#] text' blocks, ready to paste/send to the scripter
    index.md                     batch table + one line per paragraph (page, section, opening words)

Batches are 6-10 paragraphs. A batch ends early (once it has >= min) at a section change, so
batches line up with the book's headings. A tiny last batch is folded into the previous one.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def make_batches(pars: list[dict], lo: int, hi: int) -> list[list[dict]]:
    batches: list[list[dict]] = []
    cur: list[dict] = []
    for i, p in enumerate(pars):
        cur.append(p)
        nxt = pars[i + 1] if i + 1 < len(pars) else None
        if len(cur) >= hi or (len(cur) >= lo and nxt and nxt["section"] != p["section"]):
            batches.append(cur)
            cur = []
    if cur:
        if batches and len(cur) < max(3, lo // 2) and len(batches[-1]) + len(cur) <= hi + 2:
            batches[-1] += cur
        else:
            batches.append(cur)
    return batches


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("work")
    ap.add_argument("--min", type=int, default=6)
    ap.add_argument("--max", type=int, default=10)
    a = ap.parse_args()
    work = Path(a.work)
    pars = json.loads((work / "clean" / "paragraphs.json").read_text(encoding="utf-8"))
    batches = make_batches(pars, a.min, a.max)
    bdir = work / "batches"
    bdir.mkdir(exist_ok=True)
    for stale in bdir.glob("batch_*.input.txt"):   # never leave batches from an earlier numbering behind
        stale.unlink()

    rows = ["| Batch | Paragraphs | Pages | Sections |", "|---|---|---|---|"]
    for n, b in enumerate(batches, 1):
        first, last = b[0], b[-1]
        header = f"Batch {n} (Paragraphs [P{first['id']}] to [P{last['id']}]), pages {first['page']}-{last['page']}"
        def block(p: dict) -> str:
            warn = (f"[SOURCE TEXT UNRELIABLE: {'; '.join(p['flags'])}. Do not guess missing words; say what is clear and mark the rest.]\n"
                    if p.get("flags") else "")
            return f"[P{p['id']}] {warn}{p['text']}"
        body = "\n\n".join(block(p) for p in b)
        (bdir / f"batch_{n:02d}.input.txt").write_text(header + "\n\n" + body + "\n", encoding="utf-8")
        secs = []
        for p in b:
            if p["section"] and p["section"] not in secs:
                secs.append(p["section"])
        rows.append(f"| {n:02d} | P{first['id']}-P{last['id']} | {first['page']}-{last['page']} | {' / '.join(secs)} |")

    detail = ["", "## Paragraph openings", "", "| P | Key | Page | Section | Source | Opens with |", "|---|---|---|---|---|---|"]
    for p in pars:
        opening = " ".join(p["text"].split()[:9])
        detail.append(f"| {p['id']} | {p.get('key', '')} | {p['page']} | {p['section']} | {p.get('reliability', '')} | {opening}... |")
    (work / "index.md").write_text("# Paragraph index\n\n" + "\n".join(rows) + "\n" + "\n".join(detail) + "\n", encoding="utf-8")
    print(f"{len(pars)} paragraphs -> {len(batches)} batches in {bdir}; index at {work / 'index.md'}")


if __name__ == "__main__":
    main()
