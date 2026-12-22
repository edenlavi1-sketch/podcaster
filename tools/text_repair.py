"""Optional repairs for text read from PDFs (tools/pdf_import.py, tools/pdf_text_layer.py). Standard library only. Every repair
is off unless asked for (one flag each, or --repair for all the generic ones) and each one logs what it changed, so nothing
changes silently. Added 2026-12-20 for a class run: an old English textbook scan with a poor text layer, and a Hebrew book
chapter printed from a browser (kotar.co.il) as page screenshots.

Generic repairs (work on any source):
  drop_browser_lines  a browser's print header and footer ("Firefox https://...", "3 of 10  2026-12-20, 12:47")
  junk headings       a "heading" with no word of 3+ letters (scan marks, icons: "## i\\-"t-f'", "## 164 ~T-f'"); trailing dash runs
  merge_headings      two all-caps headings in a row are one heading broken over two lines
  join_unended        a paragraph with no closing punctuation continues in the next one (a page turn, a line break, a dropped
                      header in between); not across headings, list items or bullets
  drop_pull_quotes    a quoted passage of 8+ words that repeats a sentence found elsewhere in the text (a margin pull-quote that
                      landed inside a paragraph)
  hebrew_maqaf        OCR reads the maqaf as a double quote: חוץ"ממסדיות -> חוץ-ממסדיות, ה"70 -> ה-70, תשנ"ו"1996 -> תשנ"ו-1996;
                      acronyms (יו"ר, עו"סים) and real quotes after a prefix letter (ל"שינוי) stay
  rtl_parens          right-to-left OCR flips a closing bracket after a number: (הד, 2002( -> (הד, 2002)
  fix_confusions      an unknown word that the usual OCR confusions turn into exactly one known word: English against
                      tools/common_words.txt (knovvledge -> knowledge, fuh1re -> future); Hebrew ד/ר ב/כ ג/נ ה/ח swaps when
                      the swapped word is far more frequent in the same text (עוברים -> עובדים)
  latin_in_hebrew     review list (no change): Latin "words" inside Hebrew text, which are mostly Hebrew words read as Latin
Per source (a file the author or the chat writes; never whole paragraphs):
  fixes FILE          rows, TAB-separated, # comments:
                        wrong        right            exact text, every occurrence (keep `wrong` long enough to be unique)
                        DROP         start [end]      drop the paragraph or heading starting with `start` (through the one
                                                      starting with `end`, or to the end with `*`): table fragments,
                                                      captions, a reference list
                        SPLIT        text             start a new paragraph at `text` (a heading glued to its paragraph)
                        HEAD         start            make the paragraph starting with `start` a heading
                      A row that matches nothing is reported, so a stale fix is seen.
  HEBREW_COMMON       tools/ocr_fixes_he.tsv: OCR confusions that are never real Hebrew words (חכרתי, צרק חברתי ...), same format
"""
from __future__ import annotations

import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
HEBREW_COMMON = HERE / "ocr_fixes_he.tsv"
HE = "א-ת"
DATE_TIME = re.compile(r"\b\d{4}-\d{2}-\d{2},?\s+\d{1,2}:\d{2}\b")
BROWSER = re.compile(r"^(?:firefox|chrome|google chrome|microsoft edge|edge|safari|opera)?\s*https?://", re.I)   # + at most 8 words
SENT_END = re.compile(r"[.?!:;\"”’')\]]$")
LIST_START = re.compile(r"^(?:[*•+\-–]\s|\(?[א-תa-zA-Z0-9]{1,2}[.)]\s|\d+\.\s)")


def is_browser_line(text: str) -> bool:
    """A browser's print header or footer: a URL line (with or without the browser's name), or a line holding a print date
    and time with at most a page count around it ("1 of 10 2026-12-20, 12:47", OCR'd as "5 10 2026-12-20, 12:47")."""
    t = text.strip().lstrip("#").strip()
    if BROWSER.match(t) and len(t.split()) <= 8:      # OCR may break the URL with a space ("eul .proxy")
        return True
    m = DATE_TIME.search(t)
    return bool(m) and len(DATE_TIME.sub("", t).split()) <= 4 and not re.search(f"[{HE}a-zA-Z]{{4,}}", DATE_TIME.sub("", t))


def drop_browser_lines(lines: list[str]) -> tuple[list[str], list[str]]:
    kept, log = [], []
    for ln in lines:
        if is_browser_line(ln):
            log.append(f"browser header/footer dropped: {ln[:60]}")
        else:
            kept.append(ln)
    return kept, log


def is_junk(text: str) -> bool:
    """No word of 3+ letters (Latin or Hebrew): scan marks, icons, page numbers with debris."""
    return not re.search(f"[{HE}A-Za-z]{{3,}}", text)


def trim_heading(text: str) -> str:
    return re.sub(r"[\s\-–—_]{3,}$", "", text).strip()


def drop_junk_headings(lines: list[str]) -> tuple[list[str], list[str]]:
    """'## ...' lines: junk ones dropped, trailing dash runs trimmed. Short junk lines that are not headings go too."""
    out, log = [], []
    for ln in lines:
        head = ln.startswith("## ")
        body = ln[3:] if head else ln
        if is_junk(body) and (head or len(body.split()) <= 3):
            log.append(f"junk line dropped: {ln[:60]}")
            continue
        if head:
            t = trim_heading(body)
            if t != body:
                log.append(f"heading trimmed: {t[:60]}")
            ln = "## " + t
        out.append(ln)
    return out, log


def merge_headings(lines: list[str]) -> tuple[list[str], list[str]]:
    """Two all-caps (Latin) headings in a row -> one: "THE SOCIAL WORKER'S ROLE" + "IN PROBLEM PREVENTION"."""
    out, log = [], []
    caps = lambda t: bool(re.search(r"[A-Z]{3,}", t)) and t == t.upper()
    for ln in lines:
        if out and ln.startswith("## ") and out[-1].startswith("## ") and caps(ln[3:]) and caps(out[-1][3:]):
            out[-1] = out[-1] + " " + ln[3:]
            log.append(f"headings merged: {out[-1][3:60]}")
        else:
            out.append(ln)
    return out, log


CITATION_END = re.compile(r"\d{4}[א-תa-z]?\s*[,;)(\]]?\s*$")                 # ends on a year: "Rothman, 2001", "2007("
CITATION_TAIL = re.compile(r"[A-Za-z]{2,}\.?\s*[,;)(\]]?\s*$")                  # ends on a Latin word ...


def ends_paragraph(text: str) -> bool:
    """Closing punctuation; or, in a Hebrew paragraph, a Latin citation at the end, which right-to-left OCR prints in visual
    order with its brackets flipped (")1997 (Parsons et al.,", "Rothman, 2001")."""
    t = text.rstrip()
    if SENT_END.search(t):
        return True
    if len(re.findall(f"[{HE}]", t)) <= 20:
        return False
    # ... a citation only with a year just before it (")1997 (Parsons et al.,"); "הם Mind" is a misread Hebrew word
    return bool(CITATION_END.search(t)) or (bool(CITATION_TAIL.search(t)) and bool(re.search(r"\d{4}", t[-60:])))


def join_unended(lines: list[str]) -> tuple[list[str], list[str]]:
    """A paragraph that doesn't end a sentence continues in the next paragraph, unless that one is a heading, a list item or a
    bullet (then the break was real)."""
    out, log = [], []
    for ln in lines:
        prev = out[-1] if out else None
        if (prev is not None and not prev.startswith("## ") and not ln.startswith("## ") and ln.strip()
                and not ends_paragraph(prev) and not LIST_START.match(ln)):
            out[-1] = prev.rstrip() + " " + ln.lstrip()
            log.append(f"joined: ...{prev.rstrip()[-25:]} | {ln.strip()[:25]}...")
        else:
            out.append(ln)
    return out, log


QUOTE_SPAN = re.compile(r"[\"“]\s*(?:\.\.\.|…)?\s*([^\"“”]{40,}?)[\"”]\s*")


PULL_QUOTE_SHARE = 0.6     # share of the quote's 5-word runs found elsewhere (tolerates an OCR typo in one of the two copies)


def drop_pull_quotes(lines: list[str]) -> tuple[list[str], list[str]]:
    """A quoted passage of 8+ words that repeats a passage found elsewhere in the text (most of its 5-word runs occur there;
    an opening "..." aside) is a pull-quote printed in the margin and picked up inside a paragraph: removed."""
    norm = lambda t: re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", t.lower())).strip()
    out, log = [], []
    for i, ln in enumerate(lines):
        new = ln
        for m in list(QUOTE_SPAN.finditer(ln)):
            words = norm(m.group(1)).split()
            if len(words) < 8:
                continue
            rest = " " + norm(" ".join(lines[:i] + [ln[:m.start()] + " " + ln[m.end():]] + lines[i + 1:])) + " "
            runs = [" " + " ".join(words[k:k + 5]) + " " for k in range(len(words) - 4)]
            if sum(r in rest for r in runs) >= PULL_QUOTE_SHARE * len(runs):
                new = new.replace(m.group(0), "", 1)
                log.append(f"pull-quote removed: \"{m.group(1)[:50]}...\"")
        out.append(new)
    return out, log


def hebrew_maqaf(text: str) -> str:
    """A double quote between Hebrew letters that is really a maqaf (hyphen): followed by 4+ Hebrew letters or by a digit, and
    not after a one-letter prefix (ל"שינוי = to "change", a real quote)."""
    def fix(m: re.Match) -> str:
        before, after = m.group(1), m.group(2)        # `after` is a lookahead: תשנ"ו"1996 has two quotes to judge
        if len(before) == 1 and not after[:1].isdigit():
            return m.group(0)                          # ל"שינוי, ו"גישות: a quote after a prefix letter
        if after[:1].isdigit() or len(after) >= 4:
            return before + "-"
        return m.group(0)                              # יו"ר, עו"סים, תשנ"ו: an acronym
    return re.sub(f"([{HE}]+)[\"״”](?=([{HE}]+|\\d+))", fix, text)


def rtl_parens(text: str) -> str:
    """(הד, 2002( -> (הד, 2002): a "(" right after a number (or a year with a letter, 2001א), at the end of a bracket that was
    opened before it, becomes ")"."""
    out, depth = [], 0
    for k, ch in enumerate(text):
        if ch == "(":
            prev = text[max(0, k - 5):k]
            nxt = text[k + 1:k + 2]
            if depth > 0 and re.search(f"\\d[{HE}]?$", prev) and (not nxt or nxt in " .,;:"):
                out.append(")")
                depth -= 1
                continue
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        out.append(ch)
    return "".join(out)


def apply_inline(lines: list[str], fn, label: str) -> tuple[list[str], list[str]]:
    out, n = [], 0
    for ln in lines:
        new = fn(ln)
        n += new != ln
        out.append(new)
    return out, ([f"{label}: {n} line(s) changed"] if n else [])


LATIN_TOKEN = re.compile(r"(?<![\w/.@])[A-Za-z][A-Za-z?'“\"]{0,6}(?![\w/.@])")


def latin_in_hebrew(lines: list[str]) -> list[str]:
    """Review rows (no change): short Latin tokens inside Hebrew paragraphs, outside a citation bracket that holds a year and
    outside URLs. Mostly Hebrew words Tesseract read as Latin ("OY" for עמ', "pa" for בין); fix them in a fixes file."""
    rows = []
    for i, ln in enumerate(lines, 1):
        if len(re.findall(f"[{HE}]", ln)) < 20:
            continue
        cites = [(m.start(), m.end()) for m in re.finditer(r"\([^()]*\d{4}[^()]*\)|[A-Z][a-z]+(?:,| &| and)", ln)]
        for m in LATIN_TOKEN.finditer(ln):
            if any(a <= m.start() < b for a, b in cites) or re.match(r"[A-Z][a-z]{3,}", m.group(0)):
                continue
            ctx = ln[max(0, m.start() - 25):m.end() + 25]
            rows.append(f"line {i}\t{m.group(0)}\t...{ctx}...")
    return rows


# ------------------------------------------------------------------------------------------------ per-source fixes
def load_fixes(path: Path) -> list[tuple[str, ...]]:
    rows = []
    for raw in Path(path).read_text(encoding="utf-8-sig").splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        parts = raw.rstrip("\n").split("\t")
        if parts[0] in ("DROP", "SPLIT", "HEAD") and len(parts) >= 2:
            rows.append(tuple(p for p in parts if p != ""))
        elif len(parts) >= 2 and parts[0]:
            rows.append(("REPLACE", parts[0], parts[1]))
    return rows


def apply_fixes(lines: list[str], rows: list[tuple[str, ...]]) -> tuple[list[str], list[str]]:
    """Apply a fixes file (see the module doc) in its order. -> (lines, log); rows that match nothing are logged as such."""
    log = []
    starts = lambda ln, s: (ln[3:] if ln.startswith("## ") else ln).startswith(s)
    for row in rows:
        kind = row[0]
        if kind == "REPLACE":
            _, a, b = row
            n = sum(ln.count(a) for ln in lines)
            lines = [ln.replace(a, b) for ln in lines]
            log.append(f"fix x{n}: {a} -> {b}" if n else f"fix NOT FOUND: {a}")
        elif kind == "DROP":
            start, end = row[1], (row[2] if len(row) > 2 else None)
            i = next((k for k, ln in enumerate(lines) if starts(ln, start)), None)
            if i is None:
                log.append(f"DROP NOT FOUND: {start}")
                continue
            j = (i if end is None else len(lines) - 1 if end == "*"
                 else next((k for k in range(i, len(lines)) if starts(lines[k], end)), None))
            if j is None:
                log.append(f"DROP end NOT FOUND: {end}")
                continue
            log.append(f"dropped {j - i + 1} line(s) from: {lines[i][:50]}")
            lines = lines[:i] + lines[j + 1:]
        elif kind == "SPLIT":
            text = row[1]
            k = next((k for k, ln in enumerate(lines) if text in ln and not starts(ln, text)), None)
            if k is None:
                log.append(f"SPLIT NOT FOUND: {text}")
                continue
            a, b = lines[k].split(text, 1)
            lines[k:k + 1] = [a.rstrip(), text + b]
            log.append(f"split before: {text[:50]}")
        elif kind == "HEAD":
            k = next((k for k, ln in enumerate(lines) if not ln.startswith("## ") and ln.startswith(row[1])), None)
            if k is None:
                log.append(f"HEAD NOT FOUND: {row[1]}")
                continue
            lines[k] = "## " + lines[k]
            log.append(f"made a heading: {lines[k][3:60]}")
    return lines, log


# ------------------------------------------------------------------------------------------------ OCR letter confusions
# The author's idea (2026-12-20): "knovvledge" is obviously "knowledge": try the usual OCR confusions on a word that is not a
# known word, and take the result when it is one. English: against tools/common_words.txt (20,000 words). Hebrew has no word
# list here, so a swap is taken only when the swapped form is far more frequent in the same text (עוברים 3x, עובדים 40x).
CONF_EN = [("vv", "w"), ("VV", "W"), ("rn", "m"), ("cl", "d"), ("li", "h"), ("ii", "u"), ("1", "l"), ("1", "t"), ("1", "i"),
           ("1", "r"), ("1", "u"), ("0", "o"), ("5", "s"), ("&", "e"), ("h", "t"), ("c", "e"), ("e", "c")]
CONF_HE = [("ד", "ר"), ("ר", "ד"), ("ב", "כ"), ("כ", "ב"), ("ג", "נ"), ("נ", "ג"), ("ה", "ח"), ("ח", "ה"), ("ס", "ם")]
EN_TOKEN = re.compile(r"(?<![\w&])[A-Za-z][A-Za-z0-9&]{3,}(?![\w&])")
HE_TOKEN = re.compile(f"[{HE}]{{3,}}")
HE_MIN_COUNT, HE_RATIO = 4, 5      # the swapped form: at least 4 times in the text and 5x as often as the form found
                                   # (3 and 3 took אחדות -> אחרות; frequent OCR errors like ממסרית 3x must not win)


def _subs(word: str, pairs: list[tuple[str, str]], depth: int) -> set[str]:
    """Every word reachable with up to `depth` confusion substitutions."""
    out, frontier = set(), {word}
    for _ in range(depth):
        nxt = set()
        for w in frontier:
            for a, b in pairs:
                k = w.find(a)
                while k != -1:
                    nxt.add(w[:k] + b + w[k + len(a):])
                    k = w.find(a, k + 1)
        out |= nxt
        frontier = nxt
    out.discard(word)
    return out


def load_words(path: Path = HERE / "common_words.txt") -> set[str]:
    try:
        return {w.strip().lower() for w in path.read_text(encoding="utf-8").splitlines() if w.strip() and not w.startswith("#")}
    except OSError:
        return set()


def fix_confusions(lines: list[str], words: set[str] | None = None) -> tuple[list[str], list[str]]:
    """English: a word not in the word list, with digits or confusable letters, becomes the ONE known word that up to two
    confusion substitutions reach (none or several: left alone). Hebrew: a word becomes its one-letter swap (ד/ר, ב/כ, ג/נ,
    ה/ח, ס/ם) when the swap is a far more frequent word of the same text; prefix letters (ו ה ב כ ל מ ש) are kept apart."""
    words = load_words() if words is None else words
    log: list[str] = []
    en_fix: dict[str, str] = {}
    for tok in {m.group(0) for ln in lines for m in EN_TOKEN.finditer(ln)}:
        low = tok.lower()
        if low in words or not words:
            continue
        cands = {c for c in _subs(low, [(a.lower(), b) for a, b in CONF_EN], 2) if c in words}
        if len(cands) == 1:
            c = cands.pop()
            en_fix[tok] = c.capitalize() if tok[0].isupper() else c
    # Hebrew: frequencies of every word and of its forms without one or two prefix letters
    from collections import Counter
    core = Counter()
    toks = [m.group(0) for ln in lines for m in HE_TOKEN.finditer(ln)]
    for t in toks:
        for k in range(3):
            if k and t[k - 1] not in "והבכלמש":
                break
            if len(t) - k >= 3:
                core[t[k:]] += 1
    he_fix: dict[str, str] = {}
    whole = Counter(toks)
    for t in set(toks):
        best = set()
        for k in range(3):
            if k and t[k - 1] not in "והבכלמש":
                break
            stem = t[k:]
            if len(stem) < 3:
                break
            for c in _subs(stem, CONF_HE, 1):
                if k == 0 and c[0] != stem[0] and stem[0] in "והבכלמש":
                    continue        # בחלק/כחלק, במאבק/כמאבק: a prefix letter swapped gives another real word
                if k and not whole[t[:k] + c]:
                    continue        # ה|שגת -> ה|שנת: the "prefix" was part of the root; the result must be a word of the text
                if core[c] >= HE_MIN_COUNT and core[c] >= HE_RATIO * core[stem]:
                    best.add(t[:k] + c)
        if len(best) == 1:
            he_fix[t] = best.pop()
    if not en_fix and not he_fix:
        return lines, []
    pat = re.compile("|".join(sorted((re.escape(x) for x in {**en_fix, **he_fix}), key=len, reverse=True)))
    allfix = {**en_fix, **he_fix}
    out = [re.sub(f"(?<![\\w{HE}])(?:{pat.pattern})(?![\\w{HE}])", lambda m: allfix[m.group(0)], ln) for ln in lines]
    log += [f"confusion: {a} -> {b}" for a, b in sorted(allfix.items())]
    return out, log


GENERIC = ("browser", "junk", "merge_headings", "join", "confusions", "pull_quotes", "maqaf", "parens")


def repair(lines: list[str], steps: set[str], fixes: list[Path] = ()) -> tuple[list[str], list[str]]:
    """Run the chosen generic repairs in a fixed order, then the fixes files (in the order given). -> (lines, log)."""
    log: list[str] = []
    # brackets before the join: a paragraph ending in a flipped "2007(" would otherwise look unended; letter confusions before
    # the pull-quotes: a quote and its source differ by an OCR typo ("knovvledge")
    order = [("browser", drop_browser_lines), ("junk", drop_junk_headings),
             ("maqaf", lambda ls: apply_inline(ls, hebrew_maqaf, "maqaf restored")),
             ("parens", lambda ls: apply_inline(ls, rtl_parens, "right-to-left brackets fixed")),
             ("merge_headings", merge_headings), ("join", join_unended), ("confusions", fix_confusions),
             ("pull_quotes", drop_pull_quotes)]
    for name, fn in order:
        if name in steps:
            lines, got = fn(lines)
            log += got
    for f in fixes:
        lines, got = apply_fixes(lines, load_fixes(f))
        if Path(f) == HEBREW_COMMON:       # a shared list: most rows don't occur in a given text, so "not found" is noise
            got = [x for x in got if "NOT FOUND" not in x]
        log += [f"[{Path(f).name}] {x}" for x in got]
    return lines, log


def main() -> None:
    """The same repairs on a text file (one paragraph per line, ## headings): text joined from several PDFs, or a source.txt
    to clean before `run_pipeline.py import`."""
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+", help="text file(s), joined in this order")
    ap.add_argument("--out", required=True)
    ap.add_argument("--repair", action="store_true", help="every generic repair")
    for name in GENERIC:
        ap.add_argument("--" + name.replace("_", "-"), action="store_true")
    ap.add_argument("--he-common", action="store_true", help="tools/ocr_fixes_he.tsv")
    ap.add_argument("--fixes", action="append", default=[], help="the source's own fixes file; repeatable")
    ap.add_argument("--review", action="store_true", help="OUT.review.md: Latin tokens inside Hebrew text")
    a = ap.parse_args()
    lines = [ln for f in a.files for ln in Path(f).read_text(encoding="utf-8-sig").splitlines() if ln.strip()]
    steps = set(GENERIC) if a.repair else {n for n in GENERIC if getattr(a, n)}
    fixes = ([HEBREW_COMMON] if a.he_common else []) + [Path(f) for f in a.fixes]
    lines, log = repair(lines, steps, fixes)
    out = Path(a.out)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    out.with_suffix(".repairs.log").write_text("\n".join(log) + "\n", encoding="utf-8")
    print(f"{len(lines)} lines -> {out}; {len(log)} repair line(s) -> {out.with_suffix('.repairs.log')}"
          + "".join(f"\n  {x}" for x in log if "NOT FOUND" in x))
    if a.review:
        rows = latin_in_hebrew(lines)
        out.with_suffix(".review.md").write_text("line\ttoken\tcontext\n" + "\n".join(rows) + "\n", encoding="utf-8")
        print(f"{len(rows)} Latin token(s) in Hebrew text to review -> {out.with_suffix('.review.md')}")


if __name__ == "__main__":
    main()
