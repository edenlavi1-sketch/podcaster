# /// script
# requires-python = ">=3.10"
# dependencies = ["symspellpy"]
# ///
"""Stage 2: deterministic cleanup of OCR text. No LLM, no tokens.

    uv run tools/clean_text.py work/mybook [--skip 1] [--stop-at REGEX] [--no-autofix]
    uv run tools/clean_text.py work/mybook --manual     (after a source repair, once scripts exist: see manual_fixes.tsv below)

Reads work/mybook/ocr/, writes work/mybook/clean/:
    paragraphs.json   [{"id", "key", "page", "section", "text", "reliability", "flags", "suspect_ratio"}]
                      key = stable id (page + first words) that survives re-numbering
    clean.txt         readable copy (headings as '## ...')
    report.md         what was removed/joined/fixed, so over-cleaning is visible
    auto_fixes.tsv    every automatic spelling fix (paragraph, wrong, right) - review or revert via fixes.tsv
    suspect_words.md  words still not in the English list, with suggestions
    low_reliability.md paragraphs that deserve a human/vision look (truncated, fragments, many suspect words)
    references.txt    everything after the body (further reading, references)

Per-book files (optional, in work/mybook/):
    fixes.tsv         wrong<TAB>right   explicit corrections, applied first
    headings.txt      the book's headings, one per line, for books whose headings are not ALL CAPS (title-case or italic):
                      a line that matches one (even with OCR damage) becomes its own heading
    domain_words.txt  legitimate terms (one per line) that must never be auto-corrected or flagged
    manual_fixes.tsv  P12<TAB>wrong<TAB>right   repairs for ONE paragraph (short pairs, never whole paragraphs); a `wrong` that
                      starts with '(' is a note. Applied after the automatic fixes and before the reliability flags. With --manual
                      they are applied to the existing clean/paragraphs.json instead (no OCR, ids never change), and a flag
                      the fix resolves is cleared (a flag is never added, so flags cleared by hand stay cleared).

Rules: drop running headers/footers and noise; join hyphenated line breaks (dictionary-checked; the OCR
sometimes reads the hyphen as ':'); join fragments (lowercase continuations, citation lines, stray letters);
restore first letters lost on small-caps headings; auto-fix clear typos only when the fix is unambiguous
(one edit away, one dominant candidate, word seen at most twice, not a name/acronym).
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
from collections import Counter
from pathlib import Path

SENT_END = tuple('.?!"\'’”)]:;')
FIXES = {"tespect": "respect", "tenn": "term", "tum": "turn", "comununity": "community",
         "conununities": "communities", "chent": "client", "aceasionally": "occasionally"}
NOISE_LINE = re.compile(r"^[\W_]{1,4}$")
PAGE_NUM = re.compile(r"^\s*\d{1,4}\s*$")
SMALL_WORDS = set("a i an as at be by do go he if in is it me my no of on or so to up us we am".split())
END_STRONG =re.compile(r"[.?!][\"'’”)\]]*\s*$")


def ends_sentence(text: str) -> bool:
    """True if the text ends with real sentence-final punctuation (closing quotes allowed after it)."""
    return bool(END_STRONG.search(text))


CITATION = re.compile(r"^\((?:the |The )?[A-Z][^()]{2,80}\d[^()]*\)\.?\s*$")


# ----------------------------------------------------------------------------- vocabulary
def load_sym():
    try:
        import importlib.resources as ir
        from symspellpy import SymSpell
    except ImportError:
        return None
    sym = SymSpell(max_dictionary_edit_distance=2, prefix_length=7)
    with ir.as_file(ir.files("symspellpy") / "frequency_dictionary_en_82_765.txt") as f:
        sym.load_dictionary(str(f), 0, 1)
    return sym


def load_list(path: Path) -> set[str]:
    return {w.strip().lower() for w in path.read_text(encoding="utf-8").splitlines() if w.strip()} if path.exists() else set()


def load_fixes(work: Path) -> dict[str, str]:
    fixes = dict(FIXES)
    f = work / "fixes.tsv"
    if f.exists():
        for ln in f.read_text(encoding="utf-8").splitlines():
            if "\t" in ln and not ln.startswith("#"):
                a, b = ln.split("\t", 1)
                fixes[a.strip()] = b.strip()
    return fixes


# ----------------------------------------------------------------------------- headers / headings
def norm_for_header(line: str) -> str:
    return re.sub(r"\d+", "#", re.sub(r"[^A-Za-z0-9 ]", "", line)).strip().upper()


def is_running_header(line: str, keys: set[str]) -> bool:
    n = norm_for_header(line).replace("#", "").strip()
    if not n:
        return False
    return any(k.replace("#", "").strip() in n
               or difflib.SequenceMatcher(None, n, k.replace("#", "").strip()).ratio() > 0.8 for k in keys)


def is_heading(par: str) -> bool:
    t = " ".join(par.split())
    if len(par.strip().splitlines()) > 2:
        return False
    letters = [c for c in t if c.isalpha()]
    if len(letters) < 3 or len(t.split()) > 12 or (len(letters) == 3 and len(par.strip().splitlines()) > 1):
        return False
    return sum(c.isupper() for c in letters) / len(letters) > 0.85 and not t.endswith(".")


KNOWN_H = chr(0) + "H" + chr(0)   # marker for a block that is a known heading
NL = chr(10)


def _letters(t: str) -> str:
    return re.sub(r"[^a-z]", "", t.lower())


def split_at_known_headings(pars: list[str], known: list[str]) -> list[str]:
    """Cut every block at lines that are one of the book's known headings (matched loosely: OCR may damage the first letters or
    glue a stray character on). A heading line becomes a block of its own, marked with KNOWN_H."""
    keys = [(h, _letters(h)) for h in known]
    out: list[str] = []
    for par in pars:
        buf: list[str] = []
        for line in par.splitlines():
            n = _letters(line)
            hit = next((h for h, k in keys if n and len(n) >= 4 and (difflib.SequenceMatcher(None, n, k).ratio() >= 0.85
                                                                   or (len(n) > len(k) * 0.7 and n.endswith(k[-max(8, int(len(k) * 0.7)):])
                                                                       and len(n) <= len(k) + 3))), None)
            if hit:
                if buf:
                    out.append(NL.join(buf))
                    buf = []
                out.append(KNOWN_H + hit)
            else:
                buf.append(line)
        if buf:
            out.append(NL.join(buf))
    return out


def fix_heading(text: str, sym, ignore: set[str]) -> str:
    """Small-caps headings often lose their first letter (LIGIBILITY -> ELIGIBILITY)."""
    if sym is None:
        return text

    def rep(m: re.Match) -> str:
        w = m.group(0)
        lw = w.lower()
        if len(w) < 5 or lw in sym.words or lw in ignore:
            return w
        cands = [c for c in "abcdefghijklmnopqrstuvwxyz" if (c + lw) in sym.words]
        return (cands[0] + lw).upper() if len(cands) == 1 else w

    return re.sub(r"[A-Z]{5,}", rep, text)


# ----------------------------------------------------------------------------- text repair
def join_hyphens(text: str, sym) -> str:
    """Join words broken over lines. The OCR often reads the hyphen as ':' or '-' or a similar glyph."""
    def rep(m: re.Match) -> str:
        left, ch, right = m.group(1), m.group(2), m.group(3)
        joined = left + right
        if sym is not None and joined.lower() in sym.words:
            return joined
        if ch in "-¬":
            return f"{left}-{right}" if sym is not None else joined  # real compound: community-based
        return f"{left}{ch} {right}"
    return re.sub(r"(\w+)([-¬:])\n([a-z]\w*)", rep, text)


def strip_stray_tokens(text: str) -> str:
    """Remove isolated margin noise that the OCR reads as words: a lone digit after punctuation (". 4 In"),
    or a lone lowercase letter between words (" i have", " d Doctors"). Legit 'a' and 'I' are kept."""
    text = re.sub(r" [a-hj-z] [0-9] (?=[a-z])", " ", text)               # a letter + digit noise pair: "with h 7 social"
    text = re.sub(r"(?<=[.,;:’”')]) [0-9] (?=[A-Za-z])", " ", text)
    text = re.sub(r" (?:[b-hj-z]|i|\|) (?=[A-Za-z])", " ", text)
    text = re.sub(r"\b[a-z][A-Z]\b ?[0-9]? ", "", text)  # mixed-case 2-letter glitch, optionally with a digit: "iE 4 them"
    return text


def merge_fragments(items: list[dict]) -> tuple[list[dict], int, int]:
    """Join pieces that are not paragraphs: lowercase continuations, citation lines, stray letters."""
    out: list[dict] = []
    joins = dropped = 0
    for it in items:
        if it["kind"] != "par" or not out or out[-1]["kind"] != "par":
            out.append(it)
            continue
        prev, t = out[-1], it["text"]
        if CITATION.match(t):
            prev["text"] += " " + t
            joins += 1
        elif re.match(r"[a-z]", t) and not ends_sentence(prev["text"]):
            prev["text"] += " " + t
            joins += 1
        elif t.startswith("(") and it.get("first") and not ends_sentence(prev["text"]):
            prev["text"] += " " + t  # continuation on the next page that happens to start with a bracket
            joins += 1
        elif len(t) <= 2:
            dropped += 1
        else:
            out.append(it)
    return out, joins, dropped


def autofix(paragraphs: list[dict], sym, ignore: set[str]) -> list[tuple[int, str, str]]:
    """Fix unambiguous typos. Conservative on purpose; every change is logged."""
    from symspellpy import Verbosity
    counts = Counter(w.lower() for p in paragraphs for w in re.findall(r"[A-Za-z]{4,}", p["text"]))
    log: list[tuple[int, str, str]] = []
    for p in paragraphs:
        def rep(m: re.Match) -> str:
            w, lw = m.group(0), m.group(0).lower()
            if lw in sym.words or lw in ignore or w.isupper() or counts[lw] > 2:
                return w
            prefix = p["text"][:m.start()].rstrip()
            sentence_start = prefix == "" or prefix[-1] in ".?!:\"“‘'’("
            if w[0].isupper() and not sentence_start:
                return w  # a name
            if w[1:] != w[1:].lower():
                return w
            # a garbled neighbour means a broken region: leave it for a human ("orga anisation")
            before = re.findall(r"[A-Za-z]{2,}", p["text"][:m.start()][-14:])
            after = re.findall(r"[A-Za-z]{2,}", p["text"][m.end():m.end() + 14])
            for nb in (before[-1:] + after[:1]):
                if nb.lower() not in sym.words and nb.lower() not in ignore and not nb[0].isupper():
                    return w
            found = sym.lookup(lw, Verbosity.ALL, max_edit_distance=2)
            cands = sorted((s for s in found if s.distance == 1), key=lambda s: -s.count)
            if not cands:
                return w
            best = cands[0]
            if len(cands) > 1 and best.count < 50 * cands[1].count:
                return w  # several plausible words
            if any(s.distance == 2 and s.count >= best.count for s in found):
                return w  # an at-least-as-common word two edits away may be the real one (altemative, socid, nght)
            if len(best.term) < len(w) and len(best.term) < 6:
                return w  # short deletions are usually two words run together (anda, Itis)
            if re.sub(r"(.)\1+", r"\1", best.term) == re.sub(r"(.)\1+", r"\1", lw):
                return w  # doubled-letter difference = spelling variant, not an OCR error
            new = best.term.capitalize() if w[0].isupper() else best.term
            log.append((p["id"], w, new))
            return new
        p["text"] = re.sub(r"[A-Za-z]{4,}", rep, p["text"])
    return log


def reliability(p: dict, sym, ignore: set[str]) -> None:
    words = re.findall(r"[A-Za-z]{4,}", p["text"])
    bad = [w for w in words if sym is not None and w.lower() not in sym.words and w.lower() not in ignore
           and not (w[0].isupper() and p["text"].find(w) > 0)]
    ratio = len(bad) / max(1, len(words))
    flags = []
    if len(p["text"].split()) < 8:
        flags.append("fragment (very short)")
    if not ends_sentence(p["text"]) and len(p["text"].split()) >= 8 and not p["text"].rstrip().endswith(":"):
        flags.append("does not end like a sentence (text may be cut off)")
    if p["text"][:1].islower():
        flags.append("starts mid-sentence (text before it is missing or out of order)")
    if "�" in p["text"] or re.search(r"[|_~]{2,}", p["text"]):
        flags.append("junk characters")
    if ratio >= 0.05:
        flags.append(f"{ratio:.0%} unknown words")
    p["suspect_ratio"] = round(ratio, 3)
    p["flags"] = flags
    p["reliability"] = "review" if flags else "ok"


def load_manual_fixes(path: Path) -> list[tuple[int, str, str]]:
    """manual_fixes.tsv rows `P12<TAB>wrong<TAB>right` -> (12, wrong, right). The header, notes (a `wrong` that starts with '(',
    e.g. '(flag cleared ...)') and malformed rows are skipped. An empty `right` deletes `wrong`."""
    rows = []
    if not path.exists():
        return rows
    for ln in path.read_text(encoding="utf-8-sig").splitlines():
        parts = ln.split("\t")
        m = re.fullmatch(r"P(\d+)", parts[0].strip())
        if not m or len(parts) < 2 or not parts[1] or parts[1].startswith("("):
            continue
        rows.append((int(m.group(1)), parts[1], parts[2] if len(parts) > 2 else ""))
    return rows


def apply_manual_fixes(paragraphs: list[dict], rows: list[tuple[int, str, str]]) -> tuple[set[int], list[str]]:
    """Apply short wrong -> right pairs, each only inside its own paragraph. Never changes ids, order or the number of paragraphs.
    Returns the ids a fix covers (applied now, or already in place: `wrong` gone and `right` present) and a log of every row
    that did not apply (stale id, ambiguous, not found)."""
    by_id = {p["id"]: p for p in paragraphs}
    covered: set[int] = set()
    log: list[str] = []
    for pid, wrong, right in rows:
        p = by_id.get(pid)
        if p is None:
            log.append(f"P{pid}: no such paragraph ({wrong!r})")
            continue
        n = p["text"].count(wrong)
        if n == 1:
            p["text"] = p["text"].replace(wrong, right)
            p["text"] = re.sub(r" {2,}", " ", p["text"]).strip()
            covered.add(pid)
        elif n > 1:
            log.append(f"P{pid}: {wrong!r} occurs {n} times, not applied (make the pair longer)")
        elif right and right in p["text"] or not right:
            covered.add(pid)   # applied earlier (by hand or a previous run)
        else:
            log.append(f"P{pid}: neither {wrong!r} nor {right!r} found (stale paragraph id?)")
    return covered, log


def _flag_kind(flag: str) -> str:
    return "unknown words" if flag.endswith("unknown words") else flag


def recheck_flags(p: dict, sym, ignore: set[str]) -> list[str]:
    """Re-evaluate a paragraph's reliability flags on its current text and drop the ones whose reason is gone.
    Never adds a flag (a flag cleared by hand after a visual check stays cleared). Without the dictionary (sym None) an
    'unknown words' flag cannot be re-evaluated and is kept. Returns the flags that were dropped."""
    fresh = {"text": p["text"]}
    reliability(fresh, sym, ignore)
    fresh_kinds = {_flag_kind(f) for f in fresh["flags"]}
    kept, dropped = [], []
    for f in p.get("flags", []):
        k = _flag_kind(f)
        if (k == "unknown words" and sym is None) or k in fresh_kinds:
            kept.append(f)
        else:
            dropped.append(f)
    if sym is not None and dropped:
        p["suspect_ratio"] = fresh["suspect_ratio"]
    p["flags"] = kept
    p["reliability"] = "review" if kept else "ok"
    return dropped


def low_reliability_md(paragraphs: list[dict]) -> str:
    review = [p for p in paragraphs if p.get("reliability") == "review"]
    rel = ["# Paragraphs that need a human or visual check\n",
           "Everything else is considered reliable. Fix the text in `ocr/page_NNN.txt` or add to `fixes.tsv`, then re-run; "
           "or, once scripts exist, log a short pair in `manual_fixes.tsv` and run `clean_text.py WORK --manual`.\n"]
    rel += [f"- **P{p['id']}** (p.{p['page']}, {p['key']}): {'; '.join(p['flags'])}\n  > {p['text'][:140]}" for p in review]
    return "\n".join(rel) + "\n"


def manual_mode(work: Path, sym, ignore: set[str]) -> list[str]:
    """--manual: apply manual_fixes.tsv to the existing clean/paragraphs.json (no OCR, no renumbering) and clear the reliability
    flags those fixes resolve. Writes paragraphs.json (old copy kept as paragraphs.json.bak when anything changed) and
    low_reliability.md. Returns the log lines."""
    f = work / "clean" / "paragraphs.json"
    before = f.read_text(encoding="utf-8")
    paragraphs = json.loads(before)
    ids = [p["id"] for p in paragraphs]
    covered, log = apply_manual_fixes(paragraphs, load_manual_fixes(work / "manual_fixes.tsv"))
    for pid in sorted(covered):
        p = next(x for x in paragraphs if x["id"] == pid)
        for d in recheck_flags(p, sym, ignore):
            log.append(f"P{pid}: flag cleared, the fix resolves it: {d}")
    assert [p["id"] for p in paragraphs] == ids, "manual fixes must never renumber paragraphs"
    after = json.dumps(paragraphs, indent=1, ensure_ascii=False)
    if after != before:
        (work / "clean" / "paragraphs.json.bak").write_text(before, encoding="utf-8")
        f.write_text(after, encoding="utf-8")
    (work / "clean" / "low_reliability.md").write_text(low_reliability_md(paragraphs), encoding="utf-8")
    log.append(f"{len(covered)} paragraph(s) covered by a manual fix; "
               f"{sum(1 for p in paragraphs if p.get('reliability') == 'review')} still flagged; "
               f"paragraphs.json {'updated' if after != before else 'unchanged'}")
    return log


def suspect_words(paragraphs: list[dict], sym, ignore: set[str]) -> str:
    from symspellpy import Verbosity
    seen: dict[str, list[int]] = {}
    for p in paragraphs:
        for w in re.findall(r"[A-Za-z]{4,}", p["text"]):
            lw = w.lower()
            if lw in sym.words or lw in ignore:
                continue
            seen.setdefault(lw, []).append(p["id"])
    rows = []
    for lw, ids in sorted(seen.items(), key=lambda kv: -len(kv[1])):
        sug = [x.term for x in sym.lookup(lw, Verbosity.CLOSEST, max_edit_distance=2)][:3]
        where = ", ".join("P" + str(i) for i in sorted(set(ids))[:4])
        rows.append(f"- `{lw}` x{len(ids)} ({where}): {', '.join(sug) or 'no suggestion'}")
    head = (f"# Suspect words ({len(rows)})\n\nNot in the English list. Real terms: add to domain_words.txt. "
            "Real OCR errors: add `wrong<TAB>right` to fixes.tsv.\n\n")
    return head + "\n".join(rows) + "\n"


# ----------------------------------------------------------------------------- main
def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("work")
    ap.add_argument("--skip", type=int, default=0, help="ignore the first N page images (cover/title)")
    ap.add_argument("--stop-at", default=r"^(FURTHER READING|REFERENCES|BIBLIOGRAPHY|SOME RELATED WEBLINKS|NOTES)\b")
    ap.add_argument("--no-autofix", action="store_true")
    ap.add_argument("--manual", action="store_true",
                    help="only apply manual_fixes.tsv to the existing clean/paragraphs.json and clear the flags it resolves "
                         "(no OCR needed, never renumbers; safe once scripts exist)")
    args = ap.parse_args()
    work = Path(args.work)
    ignore = load_list(work / "domain_words.txt")
    sym = load_sym()
    if args.manual:
        print("\n".join(manual_mode(work, sym, ignore)))
        return
    ocr_dir, out = work / "ocr", work / "clean"
    out.mkdir(exist_ok=True)
    pages = json.loads((ocr_dir / "pages.json").read_text(encoding="utf-8"))
    fixes = load_fixes(work)
    report: list[str] = []
    if sym is None:
        report.append("symspellpy not installed: dictionary features skipped (run with `uv run`)")

    offs = Counter(p["printed_page"] - p["idx"] for p in pages if p["printed_page"])
    offset = offs.most_common(1)[0][0] if offs else 0
    for p in pages:
        p["book_page"] = p["idx"] + offset   # no printed numbers found: offset 0, so the image index
    pages = [p for p in pages if p["idx"] > args.skip]
    report.append(f"page numbers: book page = image index + {offset}; skipped first {args.skip} image(s)")

    raw = []
    for p in pages:
        text = (ocr_dir / p["file"]).read_text(encoding="utf-8")
        raw.append((p["book_page"], [x.strip("\n") for x in text.split("\n\n") if x.strip()]))

    known = [l.strip() for l in (work / "headings.txt").read_text(encoding="utf-8").splitlines() if l.strip()]         if (work / "headings.txt").exists() else []
    if known:
        raw = [(pg, split_at_known_headings(pars, known)) for pg, pars in raw]

    seen: Counter[str] = Counter()
    for _, pars in raw:
        lines = [l for par in pars for l in par.splitlines() if l.strip()]
        for l in set(norm_for_header(x) for x in lines[:2] + lines[-2:]):
            if l:
                seen[l] += 1
    thresh = max(3, int(0.25 * len(raw)))
    header_keys = {k for k, c in seen.items() if c >= thresh and len(k) > 3}
    report.append(f"running-header patterns removed: {sorted(header_keys)}")

    removed: list[str] = []
    items: list[dict] = []
    for page_no, pars in raw:
        first_in_page = True
        for par in pars:
            if par.startswith(KNOWN_H):
                items.append({"page": page_no, "kind": "heading", "text": par[len(KNOWN_H):], "first": first_in_page})
                first_in_page = False
                continue
            kept = []
            for l in par.splitlines():
                s = l.strip()
                toks = s.split()
                junk_line = (len(toks) <= 3 and all(len(t) <= 2 for t in toks)
                             and any(t.lower().strip(".,;:|") not in SMALL_WORDS for t in toks))  # "b", "iE 4 |"
                if not s or PAGE_NUM.match(s) or NOISE_LINE.match(s) or junk_line:
                    if s:
                        removed.append(s)
                    continue
                if is_running_header(s, header_keys) and len(s.split()) <= 8:
                    removed.append(s)
                    continue
                stripped = re.sub(r"^\d{1,4}[.\s]+|\s+\d{1,4}$", "", s)
                if stripped != s and norm_for_header(stripped) in header_keys:
                    removed.append(s)
                    continue
                s = re.sub(r"^[~_|*¢»>«®@©•]+\s*", "", s)   # margin noise and bullet glyphs the OCR reads as symbols
                s = re.sub(r"^['`\"]+\s+", "", s)            # a stray quote mark followed by a space is noise (' FURTHER READING)
                s = re.sub(r"^e\s+(?=[a-z]{3})", "", s)       # a bullet read as the letter 'e'
                kept.append(s)
            if not kept:
                continue
            text = join_hyphens("\n".join(kept), sym)
            text = re.sub(r"\s*\n\s*", " ", text)
            text = re.sub(r"\s{2,}", " ", text).strip()
            text = re.sub(r"\s+[b-hj-z|]$", "", text)  # stray margin letter at the end of a block
            text = strip_stray_tokens(text)
            for wrong, right in fixes.items():
                text = re.sub(rf"\b{re.escape(wrong)}\b", right, text)
            if not text:
                continue
            kind = "heading" if is_heading(text) else "par"
            if kind == "heading":
                text = fix_heading(text, sym, ignore)
            items.append({"page": page_no, "kind": kind, "text": text, "first": first_in_page})
            first_in_page = False

    items2: list[dict] = []
    for it in items:
        if items2 and it["kind"] == "heading" and items2[-1]["kind"] == "heading":
            items2[-1]["text"] += " " + it["text"]
        else:
            items2.append(it)
    merged, joins, dropped = merge_fragments(items2)
    report.append(f"fragments joined into the paragraph before them: {joins}; stray noise blocks dropped: {dropped}")

    stop_rx = re.compile(args.stop_at, re.I)
    cut = next((i for i, it in enumerate(merged)
                if it["kind"] == "heading" and stop_rx.match(re.sub(r"^\W+", "", it["text"]))), None)
    if cut is not None:
        tail = merged[cut:]
        merged = merged[:cut]
        (out / "references.txt").write_text("\n\n".join(t["text"] for t in tail), encoding="utf-8")
        report.append(f"body ends before heading '{tail[0]['text']}' ({len(tail)} blocks moved to references.txt)")

    paragraphs: list[dict] = []
    section, order = "", []
    for it in merged:
        if it["kind"] == "heading":
            section = it["text"].title()
            order.append(("h", section))
            continue
        slug = "-".join(re.findall(r"[a-z0-9]+", it["text"].lower())[:3])
        paragraphs.append({"id": len(paragraphs) + 1, "key": f"p{it['page']}-{slug}", "page": it["page"],
                           "section": section, "text": it["text"]})
        order.append(("p", len(paragraphs) - 1))

    if sym is not None and not args.no_autofix:
        log = autofix(paragraphs, sym, ignore)
        (out / "auto_fixes.tsv").write_text("paragraph\twrong\tright\n" + "\n".join(f"P{a}\t{b}\t{c}" for a, b, c in log) + "\n", encoding="utf-8")
        report.append(f"automatic spelling fixes: {len(log)} (see auto_fixes.tsv)")
    manual = load_manual_fixes(work / "manual_fixes.tsv")
    if manual:
        # applied before the reliability flags, so a flag whose reason a manual fix resolves is never raised
        covered, mlog = apply_manual_fixes(paragraphs, manual)
        report.append(f"manual fixes (manual_fixes.tsv): {len(manual)} pairs, {len(covered)} paragraphs covered; not applied: {len(mlog)}")
        report += ["  " + x for x in mlog]
    for p in paragraphs:
        reliability(p, sym, ignore)
    review = [p for p in paragraphs if p["reliability"] == "review"]
    (out / "low_reliability.md").write_text(low_reliability_md(paragraphs), encoding="utf-8")
    report.append(f"paragraphs: {len(paragraphs)}; headings: {sum(1 for m in merged if m['kind'] == 'heading')}; "
                  f"flagged for review: {len(review)}")
    report.append(f"lines removed as noise/headers: {len(removed)}")

    (out / "paragraphs.json").write_text(json.dumps(paragraphs, indent=1, ensure_ascii=False), encoding="utf-8")
    lines_txt = [f"## {v}\n" if k == "h" else paragraphs[v]["text"] + "\n" for k, v in order]
    (out / "clean.txt").write_text("\n".join(lines_txt), encoding="utf-8")
    if sym is not None:
        (out / "suspect_words.md").write_text(suspect_words(paragraphs, sym, ignore), encoding="utf-8")
    (out / "report.md").write_text("# Clean report\n\n" + "\n".join(report) + "\n", encoding="utf-8")
    print("\n".join(report))
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
