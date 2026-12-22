#!/usr/bin/env python3
"""Check generated audio-teacher scripts against the source text. Free, local, no tokens.

    python tools/validate_script.py work/mybook "scripts/*.txt" [--allow 1980,27]

Script format (v2): each paragraph starts with a hidden tag  [P12|C]  (S simple / C complex / V very complex)
Legacy tags `[P12]` and spoken `Paragraph 12.` are still understood.

ERROR (exit code 1):
  * a source paragraph has no script section / is duplicated / out of order / unknown id
  * a number, year, range, decade, percentage or amount from the source is missing in its section
    (digits or spelled-out words both count; ranges must keep BOTH ends, and "3-4" must not become
    "three point four")
WARN:
  * a capitalised name or acronym from the source is missing
  * length: a section under 25% of its source (detail probably dropped) or the whole script over 1.1x the source
    (an audio teacher should save time, not add to it)
  * spoken navigation cues left in ("Turn to page", "Paragraph 12.")
  * suspicious number formats in the SOURCE (e.g. "2,30": OCR dropped a digit)
Citations like (the Guardian, 27/11/10: 23) and cross-references like "Chapter 4" / "page 78" are ignored.
"""
from __future__ import annotations

import argparse
import glob
import json
import re
import sys
from pathlib import Path

ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()
DECADE = {0: "hundreds", 10: "tens", 20: "twenties", 30: "thirties", 40: "forties", 50: "fifties",
          60: "sixties", 70: "seventies", 80: "eighties", 90: "nineties"}
TAG = re.compile(r"\[P(\d+)(?:\|([SCV]))?\]|\bParagraph\s+(\d+)\.")


def below_1000(n: int) -> str:
    if n < 20:
        return ONES[n]
    if n < 100:
        return TENS[n // 10] + ("" if n % 10 == 0 else " " + ONES[n % 10])
    r = n % 100
    return ONES[n // 100] + " hundred" + ("" if r == 0 else " " + below_1000(r))


def words(n: int) -> str:
    if n < 1000:
        return below_1000(n)
    if n < 1_000_000:
        r = n % 1000
        return below_1000(n // 1000) + " thousand" + ("" if r == 0 else " " + below_1000(r))
    if n < 1_000_000_000:
        r = n % 1_000_000
        return below_1000(n // 1_000_000) + " million" + ("" if r == 0 else " " + words(r))
    return str(n)


def year_words(n: int) -> str:
    hi, lo = divmod(n, 100)
    if lo == 0:
        return f"{below_1000(hi)} hundred"
    if 2000 <= n < 2010:
        return f"two thousand {ONES[lo]}"
    return f"{below_1000(hi)} {'oh ' + ONES[lo] if lo < 10 else below_1000(lo)}"


def norm(s: str) -> str:
    s = s.lower().replace("%", " percent ").replace("per cent", "percent").replace("£", " pounds ").replace("$", " dollars ")
    s = s.replace("-", " ").replace(",", "")
    s = re.sub(r"[^a-z0-9. ]", " ", s)
    s = re.sub(r"\band\b", " ", s)
    return re.sub(r"\s+", " ", s)


def strip_noise(src: str) -> str:
    """Remove things that are deliberately not spoken: citations, cross-references, dates in references."""
    src = re.sub(r"\((?:the |The )?[A-Z][^()]{2,80}\d[^()]*\)", " ", src)          # (the Guardian, 27/11/10: 23)
    src = re.sub(r"\b\d{1,2}/\d{1,2}/\d{2,4}\b", " ", src)
    src = re.sub(r"\b(?:see\s+)?(?:Chapter|Chapters|page|pages|pp\.?)\s+\d+(?:\s*[-–]\s*\d+)?", " ", src, flags=re.I)
    return src


def strip_markers(script: str) -> str:
    return re.sub(r"\{(?:[AT][+=:]|[SC]:)[^}]*\}", " ", script)


def present(n: int, tn: str, raw: str) -> bool:
    if re.search(rf"(?<![\d.]){n}(?!\d)", raw.replace(",", "")):
        return True
    cands = [words(n)]
    if 1000 <= n <= 2100:
        cands.append(year_words(n))
    return any(re.search(rf"(?<![a-z]){re.escape(norm(c))}(?![a-z])", tn) for c in cands)


def decimal_ok(tok: str, tn: str, raw: str, money: bool) -> bool:
    i, f = tok.split(".")
    if re.search(rf"(?<![\d.]){re.escape(tok)}(?!\d)", raw.replace(",", "")):
        return True
    ii = int(i)
    if re.search(rf"(?<![a-z]){re.escape(norm(words(ii) + ' point ' + ' '.join(ONES[int(d)] for d in f)))}", tn):
        return True
    if f == "5" and present(ii, tn, raw) and "half" in tn:
        return True
    if money and len(f) == 2 and present(ii, tn, raw) and present(int(f), tn, raw):
        return True
    return False


def num(s: str) -> float | int:
    s = s.replace(",", "")
    return float(s) if "." in s else int(s)


def check_numbers(source: str, script: str) -> list[str]:
    """Return numbers from the source that are missing (or garbled) in the script."""
    src = strip_noise(source)
    tn, raw = norm(strip_markers(script)), strip_markers(script)
    misses: list[str] = []
    consumed = [False] * len(src)

    def take(m: re.Match) -> None:
        for k in range(m.start(), m.end()):
            consumed[k] = True

    # 1. decades: 1980s
    for m in re.finditer(r"\b(1[0-9]|20)(\d)0s\b", src):
        take(m)
        century, dec = m.group(1), int(m.group(2)) * 10
        spoken = [f"{below_1000(int(century))} {DECADE[dec]}", f"{src[m.start():m.end()]}", DECADE[dec]]
        if not any(norm(c) in tn or c in raw for c in spoken):
            misses.append(m.group(0))
    # 2. ranges: 3-4 million, 10,000-20,000, 10-15
    for m in re.finditer(r"(?<![\d/.])(\d[\d,]*)\s*[-–—]\s*(\d[\d,]*)(?:\s*(million|billion|thousand|per cent|%))?(?![\d/])", src):
        if consumed[m.start()]:
            continue
        take(m)
        a, b = int(m.group(1).replace(",", "")), int(m.group(2).replace(",", ""))
        unit = m.group(3)
        if not (present(a, tn, raw) and present(b, tn, raw)):
            # "ten to twenty thousand" style: endpoints share the unit word
            shared = unit or ("thousand" if a % 1000 == 0 and b % 1000 == 0 else None)
            div = 1000 if (shared == "thousand" and a % 1000 == 0 and b % 1000 == 0) else 1
            ok = bool(shared) and present(a // div, tn, raw) and present(b // div, tn, raw) and norm(shared) in tn
            if not ok:
                misses.append(m.group(0))
        if re.search(rf"{re.escape(norm(words(a)))} point {re.escape(norm(words(b)))}", tn):
            misses.append(f"{m.group(0)} (spoken as a decimal, not a range)")
    # 3. money and decimals
    for m in re.finditer(r"([£$€])?(\d[\d,]*\.\d+)\s*(bn|m|million|billion)?", src):
        if consumed[m.start(2)]:
            continue
        take(m)
        if not decimal_ok(m.group(2).replace(",", ""), tn, raw, bool(m.group(1))):
            misses.append(m.group(0).strip())
        unit = m.group(3)
        digits_form = re.search(rf"{re.escape(m.group(2))}\s*{unit}\b", raw) if unit else None  # "£1.6bn" kept as written
        if unit and not digits_form and norm({"bn": "billion", "m": "million"}.get(unit, unit)) not in tn:
            misses.append(f"{m.group(0).strip()} (unit '{unit}' not spoken)")
    # 4. whole numbers
    for m in re.finditer(r"(?<![\d.,/])\d[\d,]*(?![\d/])", src):
        if consumed[m.start()]:
            continue
        txt = m.group(0).rstrip(",")
        if not re.fullmatch(r"\d{1,3}(,\d{3})*|\d+", txt):
            continue
        if not present(int(txt.replace(",", "")), tn, raw):
            misses.append(txt)
            continue
        unit = re.match(r"(m|bn)\b", src[m.end():m.end() + 3])
        if unit and not re.search(rf"{re.escape(txt)}\s*{unit.group(1)}\b", raw) \
                and norm({"bn": "billion", "m": "million"}[unit.group(1)]) not in tn:
            misses.append(f"{txt}{unit.group(1)} (unit not spoken)")
    return misses


def source_format_warnings(source: str) -> list[str]:
    return [f"suspicious number '{m}' in source (OCR may have dropped a digit)"
            for m in re.findall(r"(?<![\d,])\d{1,3},\d{1,2}(?![\d,])", strip_noise(source))]


def names_in(source: str) -> set[str]:
    out = set()
    for m in re.finditer(r"(?<=[a-z,;] )([A-Z][a-z]{3,}|[A-Z]{2,}[a-z]?)\b", source):
        out.add(m.group(1))
    return out


ALIASES = {"United": "UK", "Kingdom": "UK", "States": "US"}   # "United Kingdom" may be spoken as "the UK"


def spoken_has_name(name: str, script: str) -> bool:
    if name.lower() in script.lower():
        return True
    alias = ALIASES.get(name)
    if alias and re.search(rf"\b{alias}\b|\b{' '.join(alias)}\b", script):
        return True
    if name.isupper():  # acronym spoken as spaced letters
        return " ".join(name.rstrip("s")).lower() in script.lower()
    return False


def sections(script: str) -> tuple[dict[int, str], dict[int, str], list[int]]:
    secs: dict[int, str] = {}
    levels: dict[int, str] = {}
    order: list[int] = []
    marks = list(TAG.finditer(script))
    for i, m in enumerate(marks):
        n = int(m.group(1) or m.group(3))
        end = marks[i + 1].start() if i + 1 < len(marks) else len(script)
        secs[n] = secs.get(n, "") + script[m.end():end]
        if m.group(2):
            levels[n] = m.group(2)
        order.append(n)
    return secs, levels, order


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("work")
    ap.add_argument("scripts", nargs="+")
    ap.add_argument("--allow", default="", help="comma list of numbers to ignore")
    ap.add_argument("--allow-names", default="", help="comma list of names deliberately left out (a decision, recorded in the ideas file)")
    a = ap.parse_args()
    allow = {x.strip() for x in a.allow.split(",") if x.strip()}
    allow_names = {x.strip() for x in a.allow_names.split(",") if x.strip()}
    files: list[str] = []
    for arg in a.scripts:
        files += sorted(glob.glob(arg)) or [arg]
    pars = {p["id"]: p for p in json.loads((Path(a.work) / "clean" / "paragraphs.json").read_text(encoding="utf-8"))}

    announced: list[int] = []
    sec: dict[int, str] = {}
    for f in files:
        s, _lv, order = sections(Path(f).read_text(encoding="utf-8-sig"))
        announced += order
        for k, v in s.items():
            sec[k] = sec.get(k, "") + v

    errors: list[str] = []
    warns: list[str] = []
    missing = sorted(set(pars) - set(announced))
    if missing:
        errors.append(f"no script section for source paragraphs: {missing}")
    dupes = sorted({n for n in announced if announced.count(n) > 1 and n in pars})
    if dupes:
        errors.append(f"sections appear more than once: {dupes}")
    seq = [n for n in announced if n in pars]
    if seq != sorted(seq):
        errors.append("sections are out of order")
    extra = sorted(set(announced) - set(pars))
    if extra:
        errors.append(f"section ids not in the source: {extra}")

    tot_src = tot_scr = 0
    for pid, p in pars.items():
        text = sec.get(pid)
        if text is None:
            continue
        clean = strip_markers(text)
        for w in source_format_warnings(p["text"]):
            warns.append(f"P{pid}: {w}")
        miss = [m for m in check_numbers(p["text"], text) if m.split()[0].replace(",", "") not in allow]
        if miss:
            errors.append(f"P{pid}: number(s) missing or wrong in script: {miss}")
        miss_names = sorted(n for n in names_in(strip_noise(p["text"]))
                            if n not in allow_names and not spoken_has_name(n, clean))
        if miss_names:
            warns.append(f"P{pid}: names/terms not in script: {miss_names}")
        sw, tw = len(p["text"].split()), len(clean.split())
        tot_src += sw
        tot_scr += tw
        if sw >= 20 and tw < 0.25 * sw:
            warns.append(f"P{pid}: script is very short ({tw} words vs {sw} in source): details probably dropped")
        if re.search(r"turn to page|continue onto|\bParagraph \d+\.|you should be on page", clean, re.I):
            warns.append(f"P{pid}: spoken navigation cue left in the script")
    if tot_src and tot_scr > 1.1 * tot_src:
        warns.append(f"whole script is {tot_scr / tot_src:.2f}x the source length ({tot_scr} vs {tot_src} words): not saving the listener time")

    print(f"{len(files)} script file(s); {len(set(announced) & set(pars))} of {len(pars)} source paragraphs covered; "
          f"script/source words = {tot_scr}/{tot_src}" + (f" ({tot_scr / tot_src:.2f}x)" if tot_src else ""))
    for e in errors:
        print("ERROR", e)
    for w in warns:
        print("WARN ", w)
    if not errors and not warns:
        print("OK: every paragraph covered, in order; numbers and names present.")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
