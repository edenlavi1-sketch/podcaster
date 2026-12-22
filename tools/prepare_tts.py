#!/usr/bin/env python3
"""Turn a script into plain text the TTS engine reads well. Free, local, no tokens.

    python tools/prepare_tts.py "scripts/*.txt" --out work/mybook/tts [--work work/mybook]

Does, in order:
  1. removes hidden markup: [P12|C] tags, {A+x}/{A=x} analogy markers and {S:...} style notes (dialogue, Qwen engine)
  2. headings ("## Adoption") become a plain spoken line
  3. applies pronunciation tables: tools/pronunciations.tsv, then <work>/pronunciations.tsv   (word<TAB>spoken form)
  4. spells out acronyms letter by letter (NSPCC -> N S P C C; SGOs -> S G Os); words listed in
     <work>/acronym_words.txt are left alone
  5. converts digits left in the text: money, percentages, decades, ranges, years, decimals, whole numbers
  6. tidies punctuation that engines mis-read (dashes, brackets, stray symbols)
Reports leftover digits/symbols and very long sentences (hard to listen to).
"""
from __future__ import annotations

import argparse
import glob
import importlib.util
import re
from pathlib import Path

HERE = Path(__file__).parent
_spec = importlib.util.spec_from_file_location("validate_script", HERE / "validate_script.py")
V = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(V)

TAG = re.compile(r"\[(?:P\d+(?:\|[SCV])?|B\d+)\]\s*")
MARK = re.compile(r"\{(?:A[+=][A-Za-z0-9_-]+|T:[^}]+|S:[^}]+|C:[^}]+)\}\s*")
KEEP_UPPER = {"OK", "TV", "II", "III", "IV"}


def load_table(path: Path) -> list[tuple[str, str]]:
    rows = []
    if path.exists():
        for ln in path.read_text(encoding="utf-8").splitlines():
            if ln.strip() and not ln.startswith("#") and "\t" in ln:
                a, b = ln.split("\t", 1)
                rows.append((a.strip(), b.strip()))
    return rows


def spell_acronym(m: re.Match, words_ok: set[str]) -> str:
    w, plural = m.group(1), m.group(2)
    if w in KEEP_UPPER or w.lower() in words_ok:
        return m.group(0)
    return " ".join(w[:-1]) + " " + w[-1] + plural  # SGOs -> "S G Os"


def money(m: re.Match) -> str:
    sym, whole, frac, unit = m.group(1), m.group(2), m.group(3), m.group(4)
    cur, cents = ("pounds", "pence") if sym == "£" else ("dollars", "cents")
    n = int(whole.replace(",", ""))
    if unit in ("bn", "billion"):
        return f"{V.words(n)}{' point ' + ' '.join(V.ONES[int(d)] for d in frac) if frac else ''} billion {cur}"
    if unit in ("m", "million"):
        return f"{V.words(n)}{' point ' + ' '.join(V.ONES[int(d)] for d in frac) if frac else ''} million {cur}"
    out = f"{V.words(n)} {cur if n != 1 else cur[:-1]}"
    if frac and len(frac) == 2 and int(frac):
        out += f" {V.words(int(frac))}" + (" " + cents if cents == "pence" else " cents")
    return out


def digits_to_words(t: str) -> str:
    t = re.sub(r"([£$])(\d[\d,]*)(?:\.(\d+))?(?:\s*(bn|billion|m|million)\b)?", money, t)
    t = re.sub(r"(\d[\d,]*(?:\.\d+)?)\s*(?:%|per cent|percent)", lambda m: f"{num(m.group(1))} percent", t)
    t = re.sub(r"\b(1[0-9]|20)(\d)0s\b", lambda m: f"{V.below_1000(int(m.group(1)))} {V.DECADE[int(m.group(2)) * 10]}", t)
    t = re.sub(r"(?<![\d/.])(\d[\d,]*)\s*[-–—]\s*(\d[\d,]*)(?![\d/])", lambda m: f"{num(m.group(1))} to {num(m.group(2))}", t)
    t = re.sub(r"\b\d[\d,]*\.\d+\b", lambda m: num(m.group(0)), t)
    t = re.sub(r"\b\d[\d,]*\b", lambda m: num(m.group(0)), t)
    return t


def num(s: str) -> str:
    s = s.replace(",", "")
    if "." in s:
        a, b = s.split(".")
        return f"{V.words(int(a))} point {' '.join(V.ONES[int(d)] for d in b)}"
    n = int(s)
    return V.year_words(n) if 1100 <= n <= 2100 else V.words(n)


def prepare(text: str, tables: list[tuple[str, str]], words_ok: set[str]) -> str:
    text = TAG.sub("", text)
    text = MARK.sub("", text)
    text = re.sub(r"^##\s*(.+)$", lambda m: m.group(1).strip().rstrip(".") + ".", text, flags=re.M)
    for wrong, right in tables:
        text = re.sub(rf"(?<!\w){re.escape(wrong)}(?!\w)", right, text)
    text = re.sub(r"\b([A-Z]{2,6})(s?)\b", lambda m: spell_acronym(m, words_ok), text)
    text = digits_to_words(text)
    text = text.replace("—", ", ").replace("–", ", ").replace(" - ", ", ")
    text = re.sub(r"[()\[\]*_#~]", ", ", text)
    text = re.sub(r"\s+,", ",", text)
    text = re.sub(r",\s*,+", ",", text)
    text = re.sub(r"[ \t]+", " ", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("scripts", nargs="+")
    ap.add_argument("--out", required=True)
    ap.add_argument("--work")
    a = ap.parse_args()
    files: list[str] = []
    for s in a.scripts:
        files += sorted(glob.glob(s)) or [s]
    tables = load_table(HERE / "pronunciations.tsv")
    words_ok: set[str] = set()
    if a.work:
        tables += load_table(Path(a.work) / "pronunciations.tsv")
        f = Path(a.work) / "acronym_words.txt"
        if f.exists():
            words_ok = {w.strip().lower() for w in f.read_text(encoding="utf-8").splitlines() if w.strip()}
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    warn = 0
    for f in files:
        res = prepare(Path(f).read_text(encoding="utf-8-sig"), tables, words_ok)
        (out / Path(f).name).write_text(res, encoding="utf-8")
        left = sorted(set(re.findall(r"\d+", res)))
        sym = sorted(set(re.findall(r"[£$%&@/<>=]", res)))
        longs = [s for s in re.split(r"(?<=[.!?])\s+", res) if len(s.split()) > 35]
        if left or sym or longs:
            warn += 1
            print(f"{Path(f).name}: leftover digits {left[:6]} symbols {sym}; {len(longs)} sentence(s) over 35 words")
    print(f"prepared {len(files)} file(s) -> {out}" + ("" if warn else " (no warnings)"))


if __name__ == "__main__":
    main()
