#!/usr/bin/env python3
"""The ideas-compressor flow: batches -> ideas per paragraph -> outline per batch -> script, with a free check at every handoff.
No LLM here. The LLM steps write the files this tool reads and checks. See design-ideas-compressor.md.

    python tools/flow.py batches      WORK [--min-words 1200 --max-words 2500]   step 1: batches + numbered fact candidates
    python tools/flow.py check-ideas  WORK N      step 2 check   (flow/ideas_NN.txt)
    python tools/flow.py check-outline WORK N     step 3 check   (flow/outline_NN.md)
    python tools/flow.py memory       WORK N      fixed-size memory for batch N+1  (flow/memory_after_NN.md)
    python tools/flow.py check-script WORK N      step 4 check   (scripts/NN.txt): kept facts, key phrases, terms once, NO NEW FACTS
    python tools/flow.py check-terms  WORK        whole chapter: each {T:term} explained where it is first heard, and once;
                                                  plus (info) rare book words never marked or explained (flow/known_words.txt)
    python tools/flow.py check-callbacks WORK     whole chapter: every callback ({A=name}, "remember the ...?") points back
    python tools/flow.py check-keys   WORK [N]    each step 2 key phrase spoken verbatim in that batch's talk-through

Files, per batch NN (flow/ folder inside WORK):
  batch_NN.source.md   what the idea writer reads: paragraphs, reliability flags, length budget, numbered fact candidates
  ideas_NN.txt         one record per paragraph:
        [P12|C] the idea in a few words (within the budget)
          facts: K1 I2 D3        every numbered candidate labelled: K keep exactly, I illustrative (say the relationship), D drop
          key: "exact phrase"; "another"      author's own wording for a big idea (must occur verbatim in the source paragraph)
          terms: term=short gloss; term=gloss  specialised words to explain ONCE (not already explained in an earlier batch)
          set: titles                           optional: belongs to a set of alternatives (umbrella frame)
  outline_NN.md        overview: spoken intro, 1-2 sentences
                       P12 | NEW | link: short connector to the next idea
                       P13 | BUILDS-ON P12 | link: ...        (say only what is added, with a short reminder)
                       P14 | RESTATES P3 | link: ...          (drop or one-clause echo)
                       frame titles: P4 P5 P6 | note: pros / cons / conclusion per title   (ids listed in the order they will be told)
  scripts/NN.txt       the spoken script (tags [P12|S|C|V], markers {A+id} {A=id} {T:term})
"""
from __future__ import annotations

import argparse
import itertools
import importlib.util
import json
import math
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


V = _load("validate_script")
RD = _load("render_dialogue")

QUOTE = re.compile(r"[‘“\"]([^’”\"]{3,60})[’”\"]")
ACRO = re.compile(r"\b[A-Z]{2,6}s?\b")
NAME = re.compile(r"(?<=[a-z,;:\)] )([A-Z][a-z]{2,}(?: (?:of |and |the |for )?[A-Z][a-z]{2,})*)")
NUM = re.compile("|".join([
    r"\b(?:1[0-9]|20)\d0s\b",                                                              # decade
    r"(?<![\d/.])\d[\d,]*\s*[-–—]\s*\d[\d,]*(?:\s*(?:million|billion|thousand|per cent|%))?(?![\d/])",  # range
    r"[£$€]\d[\d,]*(?:\.\d+)?\s*(?:bn|m|million|billion)?\b",                              # money
    r"\d[\d,]*(?:\.\d+)?\s*(?:per cent|%)",                                                # percent
    r"\b\d[\d,]*\.\d+\b",                                                                  # decimal
    r"(?<![\d.,/])\d[\d,]*(?![\d/])",                                                      # integer
]))
TAG = re.compile(r"\[P(\d+)\|([SCV])\]")
LEVELS = "SCV"


# --------------------------------------------------------------------------------------- helpers
def budget(words: int) -> int:
    """Idea length budget for a source paragraph of `words` words: 8 + 0.22 x words, capped at 60."""
    return min(60, round(8 + 0.22 * words))


HEBREW_LETTER = re.compile(r"[א-ת]")
LATIN_LETTER = re.compile(r"[A-Za-z]")


def is_hebrew(text: str) -> bool:
    """Mostly Hebrew letters (Hebrew is the default dialogue language since 2026-12-14)."""
    return len(HEBREW_LETTER.findall(text)) > len(LATIN_LETTER.findall(text))


# Arabic (added 2026-12-23, untested on a real dialogue): a third dialogue language, dialogue/dialogue_ar.txt.
ARABIC_LETTER = re.compile(r"[\u0621-\u064a]")
ARABIC_PUNCT = str.maketrans({"\u061f": "?", "\u060c": ",", "\u061b": ";"})     # ؟ ، ؛ -> ? , ;


def is_arabic(text: str) -> bool:
    """Mostly Arabic letters."""
    return len(ARABIC_LETTER.findall(text)) > len(LATIN_LETTER.findall(text))


def is_english(text: str) -> bool:
    """Neither mostly Hebrew nor mostly Arabic: the English-only measures (contractions) apply."""
    return not (is_hebrew(text) or is_arabic(text))


def text_language(text: str) -> str:
    """The language most of the letters are in (detect_language): any language, not only a script's he / ar / en."""
    return detect_language(text)


def latin_punct(text: str) -> str:
    """Arabic question mark, comma and semicolon as their Latin forms, so the checks that look for "?" or split on "," read
    an Arabic dialogue the same way."""
    return text.translate(ARABIC_PUNCT)


# The dialogue's file per language (run_pipeline.py, multi.py, check-dialogue and the app use the same names).
DIALOGUE_FILE = {"he": "dialogue_he.txt", "ar": "dialogue_ar.txt", "en": "dialogue.txt"}

# A source may be in any language (2026-12-23); a script is in he, ar or en. The language is told from the letters (the
# alphabet), and for the Latin alphabet from common words; no download. "latin" / "cyrillic" when the alphabet is clear but
# the language isn't.
LANGUAGE_NAME = {"he": "Hebrew", "ar": "Arabic", "en": "English", "fa": "Persian", "ur": "Urdu", "ru": "Russian",
                 "uk": "Ukrainian", "el": "Greek", "zh": "Chinese", "ja": "Japanese", "ko": "Korean", "hi": "Hindi",
                 "th": "Thai", "hy": "Armenian", "ka": "Georgian", "fr": "French", "es": "Spanish", "de": "German",
                 "it": "Italian", "pt": "Portuguese", "nl": "Dutch", "pl": "Polish", "tr": "Turkish", "sv": "Swedish",
                 "latin": "a Latin-alphabet language", "cyrillic": "a Cyrillic-alphabet language"}
ALPHABETS = [("he", r"[\u0590-\u05ff]"), ("ar", r"[\u0600-\u06ff\u0750-\u077f]"), ("cyrillic", r"[\u0400-\u04ff]"),
             ("el", r"[\u0370-\u03ff]"), ("zh", r"[\u3400-\u4dbf\u4e00-\u9fff]"), ("ja", r"[\u3040-\u30ff]"),
             ("ko", r"[\uac00-\ud7af]"), ("hi", r"[\u0900-\u097f]"), ("th", r"[\u0e00-\u0e7f]"),
             ("hy", r"[\u0530-\u058f]"), ("ka", r"[\u10a0-\u10ff]"), ("latin", r"[A-Za-z\u00c0-\u024f]")]
ALPHABETS = [(k, re.compile(p)) for k, p in ALPHABETS]
COMMON_WORDS = {   # frequent short words, for Latin-alphabet text
    "en": "the and of is that with this are was for from have not but which they",
    "fr": "le les des est et une dans pour pas sur qui du au avec ce sont",
    "es": "el los las del es una por con para como más pero sus está entre",
    "de": "der die das und ist nicht ein eine mit den auf sich auch wird",
    "it": "il che è per non sono della gli con del delle anche nel alla",
    "pt": "os não uma com para dos das são mais também pelo pela ao foi",
    "nl": "het een van niet dat op zijn voor met ook wordt maar bij aan",
    "pl": "nie się jest że na do jak dla są oraz przez który tak od",
    "tr": "ve bir bu için ile çok olarak gibi daha olan ama kadar sonra değil",
    "sv": "och att det som är på för med inte av till den har ett",
}
COMMON_WORDS = {k: set(v.split()) for k, v in COMMON_WORDS.items()}


def detect_language(text: str) -> str:
    """A language code (LANGUAGE_NAME) for most of TEXT's letters; "en" when there are none."""
    counts = {k: len(p.findall(text)) for k, p in ALPHABETS}
    kind = max(counts, key=counts.get)
    if not counts[kind]:
        return "en"
    if kind == "ar":
        return "fa" if re.search("[\u067e\u0686\u0698\u06af]", text) and not re.search("[\u0679\u0688\u0691\u06ba\u06d2]", text) \
            else "ur" if re.search("[\u0679\u0688\u0691\u06ba\u06d2]", text) else "ar"
    if kind == "cyrillic":
        return "uk" if re.search("[\u0456\u0457\u0454\u0491]", text) else "ru" if re.search("[\u044b\u044d]", text) else "cyrillic"
    if kind == "zh" and counts["ja"]:
        return "ja"
    if kind != "latin":
        return kind
    words = re.findall(r"[^\W\d_]+", text.lower())
    hits = {k: sum(w in ws for w in words) for k, ws in COMMON_WORDS.items()}
    best = max(hits, key=hits.get)
    second = sorted(hits.values())[-2]
    return best if hits[best] >= 2 and hits[best] > 1.5 * second else "latin"


def alphabet_of(code: str) -> str:
    """The alphabet a language code is written in: languages in one alphabet spell names the same way."""
    return {"fa": "ar", "ur": "ar", "ru": "cyrillic", "uk": "cyrillic"}.get(code) or (
        "latin" if code in COMMON_WORDS or code == "latin" else code)


def translated(script: str, source: str) -> bool:
    """The script is in another language than its source: quotes and key phrases can't be compared word for word."""
    return detect_language(script) != detect_language(source)


PROMPT_SKIP = re.compile(r"^<!-- prompt:skip\b.*?^<!-- /prompt:skip -->[ \t]*\n?", re.M | re.S)
PROMPT_LANG = re.compile(r"^<!-- prompt:lang (\w+) -->[ \t]*\n(.*?)^<!-- /prompt:lang -->[ \t]*\n?", re.M | re.S)


def prompt_view(skill: str, language: str) -> str:
    """A skill file as the chat gets it (2026-12-23: a 49,000-character prompt was cut at 32,000 characters when pasted).
    Left out: <!-- prompt:skip --> blocks (notes for whoever runs the tools: commands, settings, test history), and the
    <!-- prompt:lang xx --> sections of the other output languages. Every rule the chat follows stays word for word."""
    text = PROMPT_SKIP.sub("", skill)
    text = PROMPT_LANG.sub(lambda m: m.group(2) if m.group(1) == language else "", text)
    return re.sub(r"\n{3,}", "\n\n", text)


def language_lines(language: str, source_text: str) -> tuple[list[str], list[str]]:
    """The output language, said outright, for the top and the very end of a dialogue prompt. Reported 2026-12-23: with the
    podcast language set to English and a Hebrew source, the chat wrote Hebrew; the prompt named the language only by the
    file name, and the step-7 rules call Hebrew the default. -> (lines for the top, lines for the end)."""
    code = detect_language(source_text)
    out, other = LANGUAGE_NAME[language], code != language
    src = LANGUAGE_NAME[code] if code not in ("latin", "cyrillic") else f"another language than {out}"
    top = [f"## OUTPUT LANGUAGE: {out.upper()}",
           f"Write the whole script in {out}: every turn, the opening, [KEYS] and the title. "
           + (f"The source below is in {src}: translate as you write (names in {out} spelling, each quote translated once "
              f"and then reused word for word). " if other else f"The source below is in {src} too. ")
           + f"Any part of the source in yet another language is translated into {out} as well. "
           + "This overrides anything in the prompt below that names another language."
           + (f" Follow its {out.upper()} DIALOGUE section." if language != "en" else ""),
           ""]
    end = ["", "---", "",
           f"REMINDER: write the script in {out} only" + (f", although the source above is in {src}." if other else ".")]
    return top, end


def find_dialogue(work: Path) -> Path | None:
    """The dialogue read when none is named: Hebrew first (the default language), then Arabic, then English."""
    return next((p for p in (work / "dialogue" / DIALOGUE_FILE[k] for k in ("he", "ar", "en")) if p.exists()), None)


# Chinese, Japanese and Thai don't put spaces between words: their letters are counted as words at an average word length
# (about 1.7 characters a word for Chinese and Japanese, 5 for Thai), so a source's size, and with it the dialogue's length
# bounds, come out right in any language (2026-12-23). Korean puts spaces between words, as the alphabets do.
NO_SPACE = ((re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]"), 1.7), (re.compile(r"[\u0e00-\u0e7f]"), 5.0))


def words_of(t: str) -> int:
    if not any(p.search(t) for p, _ in NO_SPACE):
        return len(t.split())
    rest = t
    n = 0.0
    for p, per_word in NO_SPACE:
        n += len(p.findall(rest)) / per_word
        rest = p.sub(" ", rest)
    return round(n) + sum(1 for w in rest.split() if re.search(r"\w", w))    # punctuation left alone is no word


def extract_facts(text: str) -> list[dict]:
    """Candidate facts of a paragraph, found by code (not by the LLM): numbers, quoted terms, acronyms, names."""
    src = V.strip_noise(text)
    found: list[dict] = []
    seen: set[tuple[str, str]] = set()

    def add(kind: str, t: str) -> None:
        t = t.strip().rstrip(".,;:")
        key = (kind, t.lower())
        if t and key not in seen:
            seen.add(key)
            found.append({"id": len(found) + 1, "kind": kind, "text": t})

    for m in NUM.finditer(src):
        add("number", m.group(0))
    for m in QUOTE.finditer(src):
        add("quote", m.group(1))
    for m in ACRO.finditer(src):
        add("acronym", m.group(0))
    for m in NAME.finditer(src):
        add("name", m.group(1))
    return found


def number_values(text: str) -> set[float]:
    """Numbers >= 10 mentioned in text, as digits or as English number words (one..nine are ignored: too casual)."""
    vals: set[float] = set()
    t = V.strip_noise(text)
    # other languages' number formats (2026-12-23): 1 234 567 with (narrow) no-break or thin spaces, 1.234.567, 1'234,
    # and a decimal comma (20,5 or 3,14: a comma not followed by exactly three digits)
    t = re.sub(r"(?<=\d)[\u00a0\u202f\u2009'](?=\d{3}(?!\d))", "", t)
    t = re.sub(r"\b\d{1,3}(?:\.\d{3}){2,}\b", lambda m: m.group(0).replace(".", ""), t)
    t = re.sub(r"(?<!\d)(\d+),(\d{1,2}|\d{4,})(?!\d)", r"\1.\2", t)
    for m in re.finditer(r"\d[\d,]*(?:\.\d+)?", t):
        s = m.group(0).replace(",", "").rstrip(".")
        try:
            vals.add(float(s))
        except ValueError:
            pass
    for m in re.finditer(r"(\d[\d,]*(?:\.\d+)?)\s*(bn|billion|m|million|thousand)\b", t):
        mult = {"bn": 1e9, "billion": 1e9, "m": 1e6, "million": 1e6, "thousand": 1e3}[m.group(2)]
        try:
            vals.add(float(m.group(1).replace(",", "")) * mult)
        except ValueError:
            pass
    ones = {w: i for i, w in enumerate(V.ONES)}
    tens = {w: i * 10 for i, w in enumerate(V.TENS) if w != "_"}
    cur, total, any_word = 0, 0, False

    def flush() -> None:
        nonlocal cur, total, any_word
        if any_word:
            vals.add(float(total + cur))
        cur, total, any_word = 0, 0, False

    last = None   # kind of the previous number word: unit, teen, tens, big (hundred/thousand/million)
    for tok in re.findall(r"[a-z]+|[^a-z\s]", t.lower().replace("-", " ")):
        kind = ("unit" if tok in ones and 0 <= ones[tok] < 10 else "teen" if tok in ones else "tens" if tok in tens else
                tok if tok in ("hundred", "thousand", "million") else None)
        if kind in ("unit", "teen", "tens"):
            # "twenty two" is one number, but "two ten-year-old" is two numbers: a new word that cannot continue the
            # previous one starts a new number
            continues = (last in (None, "hundred", "thousand", "million")
                         or (last == "tens" and kind == "unit"))
            if not continues:
                flush()
            cur += ones[tok] if tok in ones else tens[tok]
            any_word, last = True, kind
        elif kind == "hundred" and any_word:
            cur = (cur or 1) * 100; last = "hundred"
        elif kind == "thousand" and any_word:
            total += (cur or 1) * 1000; cur = 0; last = "thousand"
        elif kind == "million" and any_word:
            total += (cur or 1) * 1_000_000; cur = 0; last = "million"
        elif tok == "and" and any_word:
            continue
        else:
            flush()
            last = None
    flush()
    return {v for v in vals if v >= 10 or v != int(v)}


def new_facts(source: str, script: str) -> tuple[list[str], list[str]]:
    """Numbers and names in the script that do not occur in the source: the hallucination check."""
    clean = re.sub(r"\{[AT][^}]*\}", " ", script)
    src_vals, scr_vals = number_values(source), number_values(clean)
    new_nums = sorted(v for v in scr_vals if v not in src_vals)
    src_low = source.lower()
    new_names = []
    if source.strip() and alphabet_of(detect_language(source)) != alphabet_of(detect_language(clean)):
        return [str(int(v)) if v == int(v) else str(v) for v in new_nums], []   # names are spelled in another alphabet
    for n in V.names_in(clean):
        from_alias = any(alias == n and key.lower() in src_low for key, alias in V.ALIASES.items())  # "UK" for "United Kingdom"
        if n.lower() in src_low or from_alias or n.lower() in ("english", "british", "britain", "covid"):
            continue
        new_names.append(n)
    fmt = [str(int(v)) if v == int(v) else str(v) for v in new_nums]
    return fmt, sorted(set(new_names))


def load_paragraphs(work: Path) -> list[dict]:
    return json.loads((work / "clean" / "paragraphs.json").read_text(encoding="utf-8"))


def load_batches(work: Path) -> list[dict]:
    return json.loads((work / "flow" / "batches.json").read_text(encoding="utf-8"))


def batch_ids(work: Path, n: int) -> list[int]:
    return next(b["ids"] for b in load_batches(work) if b["batch"] == n)


# --------------------------------------------------------------------------------------- step 1
def cmd_batches(a, work: Path) -> None:
    pars = load_paragraphs(work)
    flow = work / "flow"
    flow.mkdir(exist_ok=True)
    batches: list[list[dict]] = []
    cur: list[dict] = []
    acc = 0
    for i, p in enumerate(pars):
        w = words_of(p["text"])
        nxt = pars[i + 1] if i + 1 < len(pars) else None
        cur.append(p)
        acc += w
        end_section = nxt is not None and nxt["section"] != p["section"]
        too_big = nxt is not None and acc + words_of(nxt["text"]) > a.max_words
        if (end_section and acc >= a.min_words) or (too_big and acc >= a.min_words // 2):
            batches.append(cur)
            cur, acc = [], 0
    if cur:
        if batches and acc < a.min_words // 2:
            batches[-1] += cur
        else:
            batches.append(cur)
    meta = []
    for n, b in enumerate(batches, 1):
        total = sum(words_of(p["text"]) for p in b)
        lines = [f"# Batch {n}: paragraphs P{b[0]['id']}-P{b[-1]['id']}, {total} words, pages {b[0]['page']}-{b[-1]['page']}", ""]
        sec = None
        for p in b:
            if p["section"] != sec:
                sec = p["section"]
                lines += [f"## Section: {sec}", ""]
            w = words_of(p["text"])
            warn = f"  !! SOURCE TEXT UNRELIABLE: {'; '.join(p['flags'])}. Do not guess missing words." if p.get("flags") else ""
            lines.append(f"[P{p['id']}] ({w} words, idea budget {budget(w)}){warn}")
            lines.append(p["text"])
            facts = extract_facts(p["text"])
            if facts:
                lines.append("  facts: " + "  ".join(f"{f['id']}={f['text']} <{f['kind']}>" for f in facts))
            lines.append("")
        (flow / f"batch_{n:02d}.source.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        meta.append({"batch": n, "ids": [p["id"] for p in b], "words": total,
                     "sections": list(dict.fromkeys(p["section"] for p in b))})
    (flow / "batches.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    print(f"{len(pars)} paragraphs -> {len(meta)} batches: " + ", ".join(f"{m['batch']}:{m['words']}w" for m in meta))


# --------------------------------------------------------------------------------------- step 2
def parse_ideas(path: Path) -> dict[int, dict]:
    recs: dict[int, dict] = {}
    cur = None
    for raw in path.read_text(encoding="utf-8").splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        m = TAG.match(raw.strip())
        if m:
            cur = {"id": int(m.group(1)), "level": m.group(2), "idea": raw.strip()[m.end():].strip(),
                   "facts": {}, "key": [], "terms": {}, "set": ""}
            recs[cur["id"]] = cur
        elif cur is not None and ":" in raw:
            k, v = raw.strip().split(":", 1)
            k, v = k.strip().lower(), v.strip()
            if k == "facts":
                for tok in v.split():
                    mm = re.fullmatch(r"([KID])(\d+)", tok)
                    if mm:
                        cur["facts"][int(mm.group(2))] = mm.group(1)
            elif k == "key":
                cur["key"] = [x.strip().strip('"“”') for x in v.split(";") if x.strip()]
            elif k == "terms":
                for part in v.split(";"):
                    if "=" in part:
                        t, g = part.split("=", 1)
                        cur["terms"][t.strip()] = g.strip()
            elif k == "set":
                cur["set"] = v
    return recs


def explained_terms(work: Path, before: int) -> set[str]:
    out: set[str] = set()
    for f in sorted((work / "scripts").glob("*.txt")):
        if int(re.sub(r"\D", "", f.stem) or 0) < before:
            out |= {m.lower() for m in re.findall(r"\{T:([^}]+)\}", f.read_text(encoding="utf-8-sig"))}
    return out


def cmd_check_ideas(a, work: Path) -> int:
    pars = {p["id"]: p for p in load_paragraphs(work)}
    ids = batch_ids(work, a.n)
    recs = parse_ideas(work / "flow" / f"ideas_{a.n:02d}.txt")
    bad: list[str] = []
    missing = [i for i in ids if i not in recs]
    if missing:
        bad.append(f"no idea record for: {['P%d' % i for i in missing]}")
    extra = [i for i in recs if i not in ids]
    if extra:
        bad.append(f"records outside this batch: {['P%d' % i for i in extra]}")
    if [i for i in recs if i in ids] != sorted(i for i in recs if i in ids):
        bad.append("records are out of order")
    done_terms = explained_terms(work, a.n)
    total_idea = total_src = 0
    for i in ids:
        r, p = recs.get(i), pars[i]
        if not r:
            continue
        w, b = words_of(p["text"]), budget(words_of(p["text"]))
        iw = words_of(r["idea"])
        total_idea += iw
        total_src += w
        if r["level"] not in LEVELS:
            bad.append(f"P{i}: level must be S, C or V")
        if iw > math.ceil(1.25 * b):
            bad.append(f"P{i}: idea has {iw} words, budget {b} (limit {math.ceil(1.25 * b)}): shorten")
        facts = extract_facts(p["text"])
        for f in facts:
            if f["id"] not in r["facts"]:
                bad.append(f"P{i}: fact candidate {f['id']} ({f['text']}) is not labelled K, I or D")
        for fid in r["facts"]:
            if fid not in {f["id"] for f in facts}:
                bad.append(f"P{i}: facts label {fid} does not exist")
        src_low = re.sub(r"[‘’“”\"']", "", p["text"].lower())
        for k in r["key"]:
            if re.sub(r"[‘’“”\"']", "", k.lower()) not in src_low:
                bad.append(f"P{i}: key phrase \"{k}\" does not occur verbatim in the source paragraph")
        for t, g in r["terms"].items():   # quotes and apostrophes dropped on both sides, as for a key (Men’s = Men's)
            if re.sub(r"[‘’“”\"']", "", t.lower()) not in src_low and not (HE_WORD.search(t) and term_pattern(t).search(p["text"])):
                bad.append(f"P{i}: term '{t}' does not occur in the source paragraph")
            if t.lower() in done_terms:
                bad.append(f"P{i}: term '{t}' was already explained in an earlier batch")
            if words_of(g) > 12:
                bad.append(f"P{i}: gloss for '{t}' is longer than 12 words")
        if p.get("flags") and not r["idea"].lower().startswith("(unclear"):
            bad.append(f"P{i}: source is flagged unreliable ({'; '.join(p['flags'])}); start the idea with '(unclear' and say what is clear")
    print(f"batch {a.n}: {len(recs)} idea records; idea words {total_idea} vs source {total_src} = {total_idea / max(1, total_src):.2f}x")
    for x in bad:
        print("ERROR", x)
    if not bad:
        print("OK: every paragraph has an idea within budget, every fact candidate labelled, key phrases verbatim.")
    return 1 if bad else 0


# --------------------------------------------------------------------------------------- step 3
def parse_outline(path: Path) -> dict:
    out = {"overview": "", "items": [], "frames": []}
    for raw in path.read_text(encoding="utf-8").splitlines():
        s = raw.strip()
        if not s or s.startswith("#"):
            continue
        if s.lower().startswith("overview:"):
            out["overview"] = s.split(":", 1)[1].strip()
        elif s.lower().startswith("frame "):
            head, _, note = s.partition("|")
            name, _, idl = head[6:].partition(":")
            out["frames"].append({"name": name.strip(), "ids": [int(x) for x in re.findall(r"P(\d+)", idl)],
                                  "note": note.replace("note:", "").strip()})
        else:
            parts = [x.strip() for x in s.split("|")]
            m = re.fullmatch(r"P(\d+)", parts[0])
            if m and len(parts) >= 2:
                rel = re.fullmatch(r"(NEW|BUILDS-ON|RESTATES)(?:\s+P(\d+))?", parts[1])
                out["items"].append({"id": int(m.group(1)), "rel": rel.group(1) if rel else parts[1],
                                     "target": int(rel.group(2)) if rel and rel.group(2) else None,
                                     "link": next((x.split(":", 1)[1].strip() for x in parts[2:] if x.lower().startswith("link:")), "")})
    return out


def cmd_check_outline(a, work: Path) -> int:
    pars = {p["id"]: p for p in load_paragraphs(work)}
    ids = batch_ids(work, a.n)
    ol = parse_outline(work / "flow" / f"outline_{a.n:02d}.md")
    bad: list[str] = []
    listed = [i["id"] for i in ol["items"]]
    framed = [i for f in ol["frames"] for i in f["ids"]]
    allids = listed + framed
    for i in ids:
        if allids.count(i) != 1:
            bad.append(f"P{i} appears {allids.count(i)} times in the outline (must be exactly once)")
    for i in set(allids) - set(ids):
        bad.append(f"P{i} is not in this batch")
    plain = [i for i in listed if i not in framed]
    if plain != sorted(plain):
        bad.append("outside the frames the ideas are not in source order (the author's order is kept except inside a declared frame)")
    for f in ol["frames"]:
        if f["ids"] != sorted(f["ids"]):
            bad.append(f"frame '{f['name']}': ids not ascending")
        if not f["note"]:
            bad.append(f"frame '{f['name']}': needs a note saying what is compared (e.g. pros / cons / conclusion)")
    if not ol["overview"] or words_of(ol["overview"]) > 45:
        bad.append("overview is missing or longer than 45 words (a 1-2 sentence spoken intro)")
    stem = lambda t: {w for w in re.findall(r"[a-z]{5,}", t.lower())}
    for it in ol["items"]:
        if it["rel"] in ("BUILDS-ON", "RESTATES"):
            t = it["target"]
            if t is None or t >= it["id"]:
                bad.append(f"P{it['id']}: {it['rel']} must point to an EARLIER paragraph")
            elif t in pars:
                a_, b_ = stem(pars[it["id"]]["text"]), stem(pars[t]["text"])
                j = len(a_ & b_) / max(1, len(a_ | b_))
                if j < 0.08:
                    bad.append(f"P{it['id']}: {it['rel']} P{t} but the two paragraphs share almost no terms (overlap {j:.2f}): check the claim")
        elif it["rel"] != "NEW":
            bad.append(f"P{it['id']}: relation must be NEW, BUILDS-ON Pn or RESTATES Pn")
    print(f"batch {a.n}: {len(ol['items'])} outline items, {len(ol['frames'])} frame(s), overview {words_of(ol['overview'])} words")
    for x in bad:
        print("ERROR", x)
    if not bad:
        print("OK: every idea once, source order kept outside declared frames, references point backwards and overlap.")
    return 1 if bad else 0


# --------------------------------------------------------------------------------------- memory
def strip_markup(t: str) -> str:
    t = re.sub(r"\[P\d+\|[SCV]\]\s*", "", t)
    t = re.sub(r"\{[AT][^}]*\}\s*", "", t)
    return re.sub(r"^##.*$", "", t, flags=re.M).strip()


def cmd_memory(a, work: Path) -> None:
    flow = work / "flow"
    batches = [b["batch"] for b in load_batches(work) if b["batch"] <= a.n]
    overviews, analogies, terms, ideas = {}, {}, {}, {}
    last_script = ""
    for n in batches:
        o = flow / f"outline_{n:02d}.md"
        s = work / "scripts" / f"{n:02d}.txt"
        i = flow / f"ideas_{n:02d}.txt"
        if o.exists():
            overviews[n] = parse_outline(o)["overview"]
        if s.exists():
            txt = s.read_text(encoding="utf-8-sig")
            for m in re.finditer(r"\{A\+([A-Za-z0-9_-]+)\}\s*([^{]*)", txt):
                analogies[m.group(1)] = " ".join(m.group(2).split()[:22])
            for m in re.finditer(r"\{T:([^}]+)\}", txt):
                terms[m.group(1)] = n
            last_script = strip_markup(txt)
        if i.exists():
            for pid, r in parse_ideas(i).items():
                ideas[pid] = (n, r["idea"])
    sents = re.split(r"(?<=[.!?])\s+", last_script)
    handoff = " ".join(sents[-2:]).strip()
    story = []
    for n in batches[:-2]:
        first = re.split(r"(?<=[.!?])\s+", overviews.get(n, ""))[0]
        if first:
            story.append(first)
    story_text = " ".join(" ".join(story).split()[:150])
    lines = [f"# Memory after batch {a.n} (fixed size; for the writer of batch {a.n + 1})", ""]
    lines += ["## Story so far (older batches, condensed)", story_text or "(nothing yet)", ""]
    lines += ["## Recent batches"] + [f"- Batch {n}: {overviews.get(n, '')}" for n in batches[-2:]] + [""]
    lines += ["## Analogies already used (reuse before inventing)"] + [f"- {k}: {v}" for k, v in analogies.items()] + [""]
    lines += ["## Terms already explained (never explain again)"] + [f"- {t} (batch {n})" for t, n in terms.items()] + [""]
    lines += ["## Ideas already stated (build on these, do not restate)"]
    recent = {batches[-1]}
    previous = batches[-2] if len(batches) > 1 else None
    for pid, (n, idea) in sorted(ideas.items()):
        if n in recent:
            lines.append(f"- P{pid}: " + " ".join(idea.split()[:12]))      # a short reminder is all a "builds on" needs
        elif n == previous:
            lines.append(f"- P{pid}: " + " ".join(idea.split()[:5]))
        # older batches: only the story-so-far summary above; keeps the memory a fixed size
    lines += ["", "## Hand-off: the last two sentences of the previous script", handoff]
    out = flow / f"memory_after_{a.n:02d}.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"memory written: {out} ({words_of(' '.join(lines))} words; {len(analogies)} analogies, {len(terms)} terms, {len(ideas)} ideas)")


# --------------------------------------------------------------------------------------- step 4
def cmd_check_script(a, work: Path) -> int:
    pars = {p["id"]: p for p in load_paragraphs(work)}
    ids = batch_ids(work, a.n)
    recs = parse_ideas(work / "flow" / f"ideas_{a.n:02d}.txt")
    script_path = Path(a.file) if getattr(a, "file", None) else work / "scripts" / f"{a.n:02d}.txt"
    script = script_path.read_text(encoding="utf-8-sig")
    secs, levels, order = V.sections(script)
    bad: list[str] = []
    warn: list[str] = []
    af = work / "allowed_names.txt"
    allowed_names = {l.strip().lower() for l in af.read_text(encoding="utf-8").splitlines() if l.strip()} if af.exists() else set()
    frame_src: dict[int, str] = {}
    outline_path = work / "flow" / f"outline_{a.n:02d}.md"
    if outline_path.exists():
        for fr in parse_outline(outline_path)["frames"]:
            joined = " ".join(pars[x]["text"] for x in fr["ids"] if x in pars)
            for x in fr["ids"]:
                frame_src[x] = joined
    if [i for i in order if i in ids] != ids:
        bad.append(f"script paragraphs {order} do not match the batch {ids} (every paragraph once, in order)")
    seen_terms = [m.lower() for m in re.findall(r"\{T:([^}]+)\}", script)]
    for t in set(seen_terms):
        if seen_terms.count(t) > 1:
            bad.append(f"term '{t}' is explained {seen_terms.count(t)} times (once only)")
        if t in explained_terms(work, a.n):
            bad.append(f"term '{t}' was already explained in an earlier batch")
    tot_src = tot_scr = 0
    for i in ids:
        r, p = recs.get(i), pars[i]
        text = secs.get(i)
        if text is None or r is None:
            continue
        clean = V.strip_markers(re.sub(r"^##.*$", "", text, flags=re.M))   # headings are not part of a paragraph
        if levels.get(i) and levels[i] != r["level"]:
            warn.append(f"P{i}: level in the script ({levels[i]}) differs from the idea record ({r['level']})")
        facts = {f["id"]: f for f in extract_facts(p["text"])}
        for fid, lab in r["facts"].items():
            f = facts.get(fid)
            if not f or lab != "K":
                continue
            if f["kind"] == "number":
                if V.check_numbers(f["text"], text):
                    bad.append(f"P{i}: keep-exactly number '{f['text']}' missing or altered")
            elif f["kind"] in ("name", "acronym"):
                if not all(V.spoken_has_name(w, clean) for w in f["text"].split() if w[0].isupper()):
                    bad.append(f"P{i}: keep-exactly name '{f['text']}' missing")
            elif f["kind"] == "quote" and re.sub(r"\W+", " ", f["text"].lower()).strip() not in re.sub(r"\W+", " ", clean.lower()):
                bad.append(f"P{i}: keep-exactly term \"{f['text']}\" missing")
        for k in r["key"]:
            if re.sub(r"\W+", " ", k.lower()).strip() not in re.sub(r"\W+", " ", clean.lower()):
                bad.append(f"P{i}: key phrase \"{k}\" is not spoken verbatim")
        for t in r["terms"]:
            if t.lower() not in seen_terms or f"{{T:{t}}}" .lower() not in text.lower():
                bad.append(f"P{i}: term '{t}' must be explained here with the marker {{T:{t}}}")
        nn, nm = new_facts(frame_src.get(i, p["text"]), text)   # a frame may draw on all of its paragraphs
        nm = [n for n in nm if n.lower() not in allowed_names]   # e.g. the author's name: from the book, not from this passage
        if nn:
            bad.append(f"P{i}: NEW NUMBER(S) not in the source: {nn}")
        if nm:
            warn.append(f"P{i}: names not in the source: {nm}")
        tot_src += words_of(p["text"])
        tot_scr += words_of(clean)
    print(f"batch {a.n}: script {tot_scr} words vs source {tot_src} = {tot_scr / max(1, tot_src):.2f}x")
    for x in bad:
        print("ERROR", x)
    for x in warn:
        print("WARN ", x)
    if not bad and not warn:
        print("OK: kept facts present, key phrases spoken, terms explained once, nothing new invented.")
    return 1 if bad else 0


def cmd_check_talk(a, work: Path) -> int:
    """Step 5 check: the talk-through keeps every checked fact (same checks as the script) and stays within the agreed length."""
    a.file = str(work / "talk" / f"{a.n:02d}.txt")
    rc = cmd_check_script(a, work)
    clean = lambda p: re.sub(r"\s+", " ", strip_markup(Path(p).read_text(encoding="utf-8-sig")))
    script_words = words_of(clean(work / "scripts" / f"{a.n:02d}.txt"))
    talk_words = words_of(clean(a.file))
    ratio = talk_words / max(1, script_words)
    print(f"talk-through {talk_words} words vs script {script_words} = {ratio:.2f}x (agreed limit 1.5x)")
    if ratio > a.max_ratio:
        print(f"ERROR talk-through is {ratio:.2f}x the script, over the agreed {a.max_ratio}x")
        rc = 1
    if ratio < 1.0:
        print("WARN  talk-through is shorter than the script: it should add room to breathe, not cut content")
    return rc


SUMMARY_TAG = re.compile(r"\[B(\d+)\]")


def cmd_check_summary(a, work: Path) -> int:
    """Step 6 check: summary/summary.txt = the main ideas of every batch, tagged [B1]..[Bn] ([B0] = opening line).
    No new numbers or names beyond that batch's source, short, spoken style, no paragraph ending on a bare question.
    --reading: a summary that is read, not heard (the app's Summary mode): the checks that only matter for the ear
    (contractions, a bare question at the end, a sentence too long to follow by ear) are skipped.
    A section for a batch the source doesn't have is an ERROR (not a traceback); Arabic punctuation is read as Latin; a
    summary in another language than its source gets an info line (key phrases and quotes can't be compared)."""
    reading = getattr(a, "reading", False)
    path = Path(a.file) if getattr(a, "file", None) else work / "summary" / "summary.txt"
    txt = latin_punct(path.read_text(encoding="utf-8-sig"))   # Arabic "؟" and "،": the question and sentence checks read "?" ","
    marks = list(SUMMARY_TAG.finditer(txt))
    batches = {b["batch"]: b["ids"] for b in load_batches(work)}
    pars = {p["id"]: p for p in load_paragraphs(work)}
    af = work / "allowed_names.txt"
    allowed = {l.strip().lower() for l in af.read_text(encoding="utf-8").splitlines() if l.strip()} if af.exists() else set()
    L = _load("lint_script")
    bad: list[str] = []
    warn: list[str] = []
    seen: list[int] = []
    bodies: list[str] = []
    sources: list[str] = []
    total = 0
    for k, m in enumerate(marks):
        n = int(m.group(1))
        body = txt[m.end(): marks[k + 1].start() if k + 1 < len(marks) else len(txt)]
        body = re.sub(r"^##.*$", "", V.strip_markers(body), flags=re.M).strip()
        words = words_of(body)
        total += words
        if n == 0:
            nn, _ = new_facts("", body)
            if nn:
                bad.append(f"B0: numbers in the opening: {nn}")
            continue
        if n not in batches:
            bad.append(f"B{n}: the source has no batch {n} (it has {', '.join(f'B{b}' for b in sorted(batches)) or 'none'}): "
                       "write one section per batch")
            continue
        seen.append(n)
        src = " ".join(pars[i]["text"] for i in batches[n] if i in pars)
        bodies.append(body)
        sources.append(src)
        src_words = words_of(src)
        nn, nm = new_facts(src, body)
        nm = [x for x in nm if x.lower() not in allowed]
        if nn:
            bad.append(f"B{n}: NEW NUMBER(S) not in that batch's source: {nn}")
        if nm:
            warn.append(f"B{n}: names not in that batch's source: {nm}")
        limit = round(a.max_share * src_words)
        if words > limit:
            bad.append(f"B{n}: {words} words, over {a.max_share:.0%} of the batch ({limit}); keep only the main ideas")
        if not reading and body.rstrip().endswith("?"):
            bad.append(f"B{n}: ends on a bare question (listeners cannot see the page)")
        for s in [] if reading else L.sentences(body):
            if len(s.split()) > 35:
                bad.append(f"B{n}: sentence of {len(s.split())} words is too long to follow by ear: \"{s[:50]}...\"")
        recs = work / "flow" / f"ideas_{n:02d}.txt"
        if recs.exists() and not translated(body, src):     # a translation can't hold the key phrases word for word
            keys = [x for r in parse_ideas(recs).values() for x in r["key"]]
            norm = lambda t: re.sub(r"\W+", " ", t.lower()).strip()
            hit = [x for x in keys if norm(x) in norm(body)]
            if keys and not hit:
                warn.append(f"B{n}: none of the author's key phrases {keys} appear; a big idea may be missing")
    done = [int(f.stem.split("_")[1]) for f in sorted((work / "flow").glob("ideas_*.txt"))]
    for n in done:
        if n not in seen:
            warn.append(f"batch {n} is finished but has no summary section")
    c = len(L.CONTRACTION.findall(re.sub(r"\{[^}]*\}|\[B\d+\]", " ", txt)))
    rate = 100 * c / max(1, total)
    english = is_english(txt)   # contractions are an English measure: Hebrew and Arabic have none to count
    if rate < 1.0 and english and not reading:
        bad.append(f"voice: {rate:.1f} contractions per 100 words (need 1.0 or more)")
    if reading:
        print(f"summary: {total} words over {len(seen)} batch(es), to read (about {total / 230:.1f} min)")
    else:
        print(f"summary: {total} words over {len(seen)} batch(es) (about {total / 215:.1f} min spoken); "
              + (f"contractions {rate:.1f}/100" if english else
                 f"{'Hebrew' if is_hebrew(txt) else 'Arabic'}, no contraction count"))
    script, source = " ".join(bodies), " ".join(sources)
    if script.strip() and source.strip() and translated(script, source):
        print(f"info  translated: the summary is in {LANGUAGE_NAME.get(detect_language(script), detect_language(script))}, "
              f"the source in {LANGUAGE_NAME.get(detect_language(source), detect_language(source))} (key phrases not "
              "compared word for word; numbers written as words are not checked)")
    for x in bad:
        print("ERROR", x)
    for x in warn:
        print("WARN ", x)
    if not bad and not warn:
        print("OK: main ideas only, nothing new invented, short." if reading else
              "OK: main ideas only, nothing new invented, short, spoken style.")
    return 1 if bad else 0


WORDS_PER_MIN = 183   # measured: Kokoro at speed 1.0-1.05 (jy_ch11 summary, 1,098 words = 6.0 min)
# Per language (the end-to-end run, 2026-12-24): a Hebrew word carries its prefixes (ו, ה, ב, ל, ש), so Hebrew has fewer
# words a minute. Measured with Gemini: a Hebrew lesson of 5,458 words = 44.6 min of audio, 122 words/min at 1x. LISTEN_WPM is
# what the checks and prompts count (listening at 1.25x, as 183 is for English); AUDIO_WPM is the file's own length at 1x
# (Gemini speaks English at about 150). Arabic also attaches prefixes: Hebrew's rate until it is measured (tbd A2).
LISTEN_WPM = {"en": WORDS_PER_MIN, "he": 152, "ar": 152}
AUDIO_WPM = {"en": 150, "he": 122, "ar": 122}


def text_lang(text: str) -> str:
    """he, ar or en by the letters most used (as server.text_language)."""
    he = len(re.findall(r"[א-ת]", text))
    ar = len(re.findall(r"[ء-ي]", text))
    en = len(re.findall(r"[A-Za-z]", text))
    return "he" if he >= max(ar, en) and he else "ar" if ar >= en and ar else "en"


def wpm(lang: str | None = None, audio: bool = False) -> int:
    """Words a minute for a podcast in LANG (he/ar/en; anything else counts as en): what you hear at 1.25x, or the audio
    file's own length at 1x (AUDIO)."""
    return (AUDIO_WPM if audio else LISTEN_WPM).get(lang or "en", (AUDIO_WPM if audio else LISTEN_WPM)["en"])
# Dialogue length is relative to the source (the author, 2026-12-13: "instead of capping on 20 min, make the summary relative
# to the text length"): the dialogue's words are a share of the source's words, with no fixed minutes. Until then it was
# 15-20 min for a long chapter (decisions.md). The range covers the dialogues the author liked: Doel 26%, Strier 35%, SWDE 53%.
DIALOGUE_MIN_SHARE = 0.25     # under a quarter of the source's words, too much detail is lost
DIALOGUE_MAX_SHARE = 0.55     # over this it stops being a summary
SECTION_SHARE = 0.7           # one section may be up to this share of its batch (SWDE needed 0.63)


def dialogue_bounds(src_words: int, lang: str = "en") -> tuple[float, float, float, str]:
    """(min minutes, max minutes, max share per section, why) from the source size, i.e. the words of the batch sources.
    The dialogue is DIALOGUE_MIN_SHARE-DIALOGUE_MAX_SHARE of the source's words, at WORDS_PER_MIN: a longer text gets a
    longer dialogue, with no cap in minutes (e.g. 6,960 words -> 9.5-20.9 min, 21,383 words -> 29.2-64.3 min)."""
    rate = wpm(lang)   # the bounds in words don't depend on it: check_dialogue_turns counts with the same rate
    lo = round(DIALOGUE_MIN_SHARE * src_words / rate, 1)
    hi = round(DIALOGUE_MAX_SHARE * src_words / rate, 1)
    why = (f"source {src_words:,} words; the dialogue is {DIALOGUE_MIN_SHARE:.0%}-{DIALOGUE_MAX_SHARE:.0%} of that "
           f"at {rate} words/min")
    return lo, hi, SECTION_SHARE, why


def check_dialogue_turns(turns: list[tuple[int | str, str, str]], min_minutes: float, max_minutes: float,
                         max_turn_words: int = 130, lang: str = "en") -> tuple[list[str], list[str]]:
    """Dialogue-only rules: both hosts in every section (the [B0] opening excepted; [KEYS] included), no monologues, no
    section ending on an unanswered question, and a total length in the agreed range. Turns as heard (markers removed)."""
    bad: list[str] = []
    warn: list[str] = []
    secs: dict[int | str, list[tuple[str, str]]] = {}
    for sec, spk, text in turns:
        secs.setdefault(sec, []).append((spk, text))
        n = len(text.split())
        if n > max_turn_words:
            bad.append(f"{RD.section_label(sec)} {spk}: a turn of {n} words is a monologue (max {max_turn_words}); "
                       f"split it with the other host")
    for sec, ts in secs.items():
        lab = RD.section_label(sec)
        if sec and len({s for s, _ in ts}) < 2:
            bad.append(f"{lab}: only one host speaks; it should be a conversation")
        if ts[-1][1].rstrip().endswith("?"):
            bad.append(f"{lab}: the section ends on a question nobody answers")
        same = max((len(list(g)) for _, g in itertools.groupby(s for s, _ in ts)), default=0)
        if same > 2:
            warn.append(f"{lab}: one host has {same} turns in a row")
    total = sum(len(t.split()) for _, _, t in turns)
    minutes = total / wpm(lang)
    if not min_minutes <= minutes <= max_minutes:
        bad.append(f"length: {total} words is about {minutes:.1f} min, outside {min_minutes:g}-{max_minutes:g} min")
    share = {s: sum(len(t.split()) for _, sp, t in turns if sp == s) / max(1, total) for s in "AB"}
    if min(share.values()) < 0.3:
        warn.append(f"one host barely talks (A {share['A']:.0%}, B {share['B']:.0%})")
    return bad, warn


GLUED_TURN = re.compile(r"(?:^|\s)[AB]:\s")


def check_turn_text(turns) -> tuple[list[str], list[str]]:
    """ERROR: a turn marker inside a turn ("... of the profession. A: and after ..."), two turns glued on one line by an edit.
    WARN: Latin letters in a Hebrew or Arabic dialogue (HEBREW / ARABIC DIALOGUE: no Latin letters; audio tags <...> and
    marks {...} aside)."""
    bad, warn = [], []
    joined = " ".join(t for *_, t in turns)
    lang = "Hebrew" if is_hebrew(joined) else "Arabic" if is_arabic(joined) else None
    for j, (sec, spk, text) in enumerate(turns, 1):
        heard = re.sub(r"<[^>]*>", " ", spoken_turn(text))
        if GLUED_TURN.search(heard):
            bad.append(f"{RD.section_label(sec)} {spk} (turn {j}): another turn's 'A:' / 'B:' inside this turn; put it on its own line")
        latin = re.findall(r"[A-Za-z]{2,}", heard) if lang else []
        if latin:
            warn.append(f"{RD.section_label(sec)} {spk} (turn {j}): Latin letters in {'an' if lang == 'Arabic' else 'a'} {lang} "
                        f"dialogue: {' '.join(latin[:5])}")
    return bad, warn


# Conversation checks (research.md "Voice tone, round 3", humanizing the text). WARN only, and only from CONV_MIN_TURNS turns:
# a short test dialogue has too few turns to measure. Measured 2026-11-26 on the four dialogues written before these rules
# (doel, jy_ch11, strier, swde): pickup 39-63% (with reply openers; 31-52% without), length CV 0.22-0.43, short turns 0-18%, I/you/we 0.6-1.4 per 100 words,
# why/how questions 0-4 per dialogue. Every one of them warns: that is the point.
CONV_MIN_TURNS = 30
CONV_PICKUP = 0.75         # (the humanized test passage of 2026-11-27: 88%)
                           # share of turns (within a section) that pick up the previous turn: answer its question or reuse a content word
CONV_CV = 0.5              # turn-length variation (standard deviation / mean of words per turn)
CONV_SHORT_WORDS = 12      # a short turn: a reaction or a quick question
CONV_SHORT_SHARE = 0.15    # ... at least this share of turns
CONV_PERSON = 3.0          # I / we / you per 100 words (conversational style)
CONV_STOCK_MAX = 3         # turns opening with stock agreement ("Exactly", "Absolutely", "Great point")
# Questions (the author, round 10: "a lot of Q&A even though it's supposed to feel like a conversation ... they shouldn't shoot
# so many questions in a row"). The test passage of 2026-11-27: B ended 10 of his 17 turns on a question, A none; B asked 5 turns running.
CONV_Q_SHARE_MAX = 0.25    # at most this share of all turns end on a question
CONV_Q_ASKER_MAX = 0.75    # one host asks at most this share of the questions (from CONV_Q_MIN questions)
CONV_Q_MIN = 4
CONV_Q_RUN_MAX = 2         # a host's turns in a row (their own turns) that end on a question
INTRO_MAX_WORDS = 100      # the [B0] opening: a hook, a one-line promise, at most three signposts
SIGNPOST_MAX_WORDS = 45    # a section's first turn: a short signpost, not the whole first idea
# Each pattern also has the Hebrew forms (Hebrew is the default dialogue language since 2026-12-14). A Hebrew word may carry
# a one-letter prefix (ו and, ש that, כ as, ל to, ב in, מ from, ה the), so HE_PREFIX allows one.
HE_PREFIX = r"(?:וכש|כש|[ושכלבמה])?"
# Arabic (2026-12-23, untested): a word may carry و (and) or ف (so) in front; possessive endings (كتابي) are not counted.
AR_PREFIX = r"(?:[وف])?"
PERSON = re.compile(r"\b(?:i|i'm|i'd|i've|i'll|me|my|we|we're|we've|we'll|we'd|us|our|you|you're|you've|you'd|you'll|your)\b"
                    r"|\b" + HE_PREFIX + r"(?:אני|אנחנו|אתם|אתן|את|אתה|לי|לנו|לכם|לך|שלי|שלנו|שלכם|שלך|אותי|אותנו|אתכם|"
                    r"אותך|איתי|איתנו|איתכם|איתך)(?!\w)"
                    r"|\b" + AR_PREFIX + r"(?:أنا|نحن|أنت|أنتم|أنتن|لي|لنا|لكم|لك|معي|معنا|معكم|معك)(?!\w)", re.I)
STOCK_OPEN = re.compile(r"^(?:exactly|absolutely|great point|good point|precisely|indeed|בדיוק|בהחלט|לגמרי|נקודה טובה|"
                        r"بالضبط|تمامًا|تماما|بالتأكيد|نقطة جيدة)(?!\w)", re.I)
DEEP_Q = re.compile(r"(?:\b(?:why|how)\b|\b" + HE_PREFIX + r"(?:למה|איך|מדוע|כיצד)(?!\w)|\b" + AR_PREFIX
                    + r"(?:لماذا|كيف)(?!\w))[^?.!]*\?", re.I)
PARAPHRASE = re.compile(r"\b(?:so you're saying|you mean|in other words|so what you're saying|if i follow|במילים אחרות|"
                        r"אם הבנתי|זאת אומרת ש|אז את אומרת|אז אתה אומר|את מתכוונת|אתה מתכוון|"
                        r"بعبارة أخرى|إذا فهمت|تقصد|تقصدين|يعني أنك)(?!\w)", re.I)


REPLY_OPEN = re.compile(r"^(?:yes|yeah|yep|no|right|okay|ok|exactly|true|well|oh|huh|hm+|wait|so|sure|pretty much|"
                        r"let me guess|i like that|good question|that's|that is|it's|this is|like|and that|because|"
                        r"which|but why|why|how come)\b"
                        # Hebrew: also with the conjunction ו ("ומה", "וזה", "ואז": a reply that goes on from the turn before;
                        # added 2026-12-20, the first multi-source dialogue), and "מה" (what) opening a reply question
                        r"|^ו?(?:כן|לא|נכון|בדיוק|אז|רגע|אוקיי|טוב|אה|וואו|נו|כלומר|זה|זאת|זו|כי|קרוב|גם|אבל|למה|איך|"
                        r"ממש|יפה|מעניין|הוגן|כמו|מה|אולי|למשל|מסכים|מסכימה|ניחשת|שוב|הבנתי|ברור|חזק|שאלה טובה|"
                        r"הערה טובה)(?!\w)"
                        # Arabic (2026-12-23, untested), also with و / ف in front
                        r"|^[وف]?(?:نعم|لا|صحيح|بالضبط|إذن|طيب|حسنًا|حسنا|آه|انتظر|انتظري|يعني|لأن|لكن|لماذا|كيف|ماذا|ما|"
                        r"ربما|مثلًا|مثلا|فعلًا|فعلا|أوافق|أوافقك|بالطبع|تمامًا|تماما|سؤال جيد|مثير للاهتمام)(?!\w)", re.I)
AUDIO_TAG_START = re.compile(r"^(?:<[^>]{1,30}>\s*)+")      # <sigh>, <chuckle>: Gemini audio tags, never words


def picks_up(prev: str, turn: str) -> bool:
    """A turn picks up the previous one when the previous one asked a question, the turn opens with a reply marker
    ("Right.", "Okay, and ...", "That's it."), or its first sentence reuses one of the previous turn's content words
    (claim_stems: crude stems, stopwords dropped)."""
    turn = AUDIO_TAG_START.sub("", turn.lstrip())         # "<sigh> ובכל זאת ...": the reply starts after the tag
    if prev.rstrip().endswith("?") or REPLY_OPEN.match(turn.lstrip("\"“ ")):
        return True
    first = (split_sentences(turn) or [turn])[0]
    return bool(claim_stems(first) & claim_stems(prev))


def asks(turn: str) -> bool:
    """The turn hands over with a question (it ends on "?"); a rhetorical question inside an explaining turn doesn't count."""
    return turn.rstrip(" \"'”’").endswith("?")


def question_measures(turns: list[tuple[int | str, str, str]]) -> tuple[float, dict[str, int], dict[str, int]]:
    """(share of turns that ask, questions per host, longest run of a host's own consecutive turns that all ask)."""
    per = {"A": 0, "B": 0}
    run = {"A": 0, "B": 0}
    best = {"A": 0, "B": 0}
    for _, spk, t in turns:
        q = asks(t)
        per[spk] += q
        run[spk] = run[spk] + 1 if q else 0
        best[spk] = max(best[spk], run[spk])
    return sum(per.values()) / max(1, len(turns)), per, best


TURN_LIST_MAX = 15     # turns named under one warning; the rest are counted


def turn_list(turns: list[tuple[int | str, str, str]], idx: list[int]) -> str:
    """The turns a warning is about, one per line: section, host, turn number in the file (1 = first turn), opening words.
    So a fix is one pass through the list, not a hunt through the dialogue."""
    lines = []
    for j in idx[:TURN_LIST_MAX]:
        sec, spk, t = turns[j]
        words = t.split()
        lines.append(f"\n        {RD.section_label(sec)} {spk} (turn {j + 1}): {' '.join(words[:12])}{' ...' if len(words) > 12 else ''}")
    if len(idx) > TURN_LIST_MAX:
        lines.append(f"\n        ... and {len(idx) - TURN_LIST_MAX} more")
    return "".join(lines)


def check_conversation(turns: list[tuple[int | str, str, str]]) -> tuple[list[str], list[str]]:
    """Does it sound like two people talking, not two people taking turns reading a summary? Turns as heard. WARN, plus an
    info line with every measure. The intro and signpost lengths are checked at any size."""
    warn: list[str] = []
    intro = sum(len(t.split()) for s, _, t in turns if s == 0)
    if intro > INTRO_MAX_WORDS:
        warn.append(f"B0: the opening is {intro} words (max {INTRO_MAX_WORDS}): a hook, a one-line promise, at most three "
                    f"signposts; the details go in the sections")
    firsts: dict[int | str, str] = {}
    for s, _, t in turns:
        firsts.setdefault(s, t)
    for s, t in firsts.items():
        n = len(t.split())
        if s not in (0, RD.KEYS) and n > SIGNPOST_MAX_WORDS:
            warn.append(f"{RD.section_label(s)}: the first turn is {n} words (max {SIGNPOST_MAX_WORDS}); open with a short "
                        f"signpost and let the other host come in")
    if len(turns) < CONV_MIN_TURNS:
        return warn, []
    n = [len(t.split()) for *_, t in turns]
    mean = sum(n) / len(n)
    cv = math.sqrt(sum((x - mean) ** 2 for x in n) / len(n)) / mean
    short = sum(x <= CONV_SHORT_WORDS for x in n) / len(n)
    follows = [j for j in range(1, len(turns)) if turns[j][0] == turns[j - 1][0]]       # turns with one before them in their section
    missed = [j for j in follows if not picks_up(turns[j - 1][2], turns[j][2])]
    pickup = 1 - len(missed) / max(1, len(follows))
    person = 100 * sum(len(PERSON.findall(t)) for *_, t in turns) / max(1, sum(n))
    stocked = [j for j, (*_, t) in enumerate(turns) if STOCK_OPEN.match(t)]
    stock = len(stocked)
    first_word = lambda t: re.sub(r"\W", "", t.split()[0].lower()) if t.split() else ""
    repeated = [j for j in follows if first_word(turns[j][2]) and first_word(turns[j][2]) == first_word(turns[j - 1][2])]
    same = len(repeated)
    deep = sum(len(DEEP_Q.findall(t)) for *_, t in turns)
    batch_secs = len({s for s, *_ in turns if s not in (0, RD.KEYS)})
    para = sum(len(PARAPHRASE.findall(t)) for *_, t in turns)
    qshare, qper, qrun = question_measures(turns)
    qtotal = sum(qper.values())
    if pickup < CONV_PICKUP:
        warn.append(f"conversation: {pickup:.0%} of turns pick up the turn before (aim for {CONV_PICKUP:.0%}): react to, answer "
                    f"or question something just said before adding new content. A reply opener (\"Right.\", \"Okay,\", \"Wait,\", "
                    f"\"So\", \"That's\"...) or a word from the turn before in the first sentence counts. These don't:"
                    + turn_list(turns, missed))
    if cv < CONV_CV:
        warn.append(f"conversation: turn lengths barely vary (variation {cv:.2f}, aim for {CONV_CV}): mix quick reactions "
                    f"with longer explaining turns")
    if short < CONV_SHORT_SHARE:
        warn.append(f"conversation: {short:.0%} of turns are short (up to {CONV_SHORT_WORDS} words; aim for "
                    f"{CONV_SHORT_SHARE:.0%}): quick reactions and questions")
    if person < CONV_PERSON:
        warn.append(f"conversation: {person:.1f} I/we/you per 100 words (aim for {CONV_PERSON:g}): talk to each other "
                    f"and to the listener")
    if stock > CONV_STOCK_MAX:
        warn.append(f"conversation: {stock} turns open with stock agreement (\"Exactly\", \"Absolutely\"; max {CONV_STOCK_MAX}):"
                    + turn_list(turns, stocked))
    if same:
        warn.append(f"conversation: {same} time(s) two turns in a row open with the same word (the second one listed):"
                    + turn_list(turns, repeated))
    if qshare > CONV_Q_SHARE_MAX:
        warn.append(f"conversation: {qshare:.0%} of turns end on a question (max {CONV_Q_SHARE_MAX:.0%}): it plays as an interview. "
                    f"Let more turns react, add a fact, disagree or finish the other's thought")
    if qtotal >= CONV_Q_MIN and max(qper.values()) / qtotal > CONV_Q_ASKER_MAX:
        who = max(qper, key=qper.get)
        warn.append(f"conversation: host {who} asks {qper[who]} of the {qtotal} questions (max {CONV_Q_ASKER_MAX:.0%}): "
                    f"both hosts ask and both explain")
    for spk in "AB":
        if qrun[spk] > CONV_Q_RUN_MAX:
            own = [j for j, (_, s, _) in enumerate(turns) if s == spk]
            volley, run = [], []
            for j in own:
                run = run + [j] if asks(turns[j][2]) else []
                if len(run) > CONV_Q_RUN_MAX:
                    volley += [x for x in run if x not in volley]
            warn.append(f"conversation: host {spk} ends {qrun[spk]} of their turns in a row on a question (max {CONV_Q_RUN_MAX}): "
                        f"no question volleys; answer, react or add something in between:" + turn_list(turns, volley))
    if deep < batch_secs:
        warn.append(f"conversation: {deep} why/how question(s) over {batch_secs} sections (aim for at least one per "
                    f"section, answered straight away)")
    info = [f"conversation: pickup {pickup:.0%}, length variation {cv:.2f}, short turns {short:.0%}, I/we/you "
            f"{person:.1f}/100 words, stock openers {stock}, same openers {same}, why/how questions {deep}, "
            f"question turns {qshare:.0%} (A {qper['A']}, B {qper['B']}, longest run A {qrun['A']} / B {qrun['B']}), "
            f"paraphrase checks {para}, opening {intro} words"]
    return warn, info


def cmd_check_dialogue(a, work: Path) -> int:
    """Extended summary: two hosts talking it through. Same no-new-facts check per batch as the summary
    (with a larger share per batch), plus the dialogue rules: the optional closing [KEYS] section, {T:term} markers within
    the dialogue, quotes verbatim in the source, number claims that match their source sentence, rare words (info)."""
    if getattr(a, "file", None):
        path = Path(a.file)
    else:   # Hebrew is the default dialogue language (since 2026-12-14): dialogue_he.txt, then dialogue_ar.txt, dialogue.txt
        path = find_dialogue(work) or work / "dialogue" / DIALOGUE_FILE["he"]
    print(f"info  checking {path.name}")
    try:
        turns = RD.parse_dialogue(latin_punct(path.read_text(encoding="utf-8-sig")))
    except ValueError as e:
        print("ERROR", e)
        return 1
    heard = [(s, spk, spoken_turn(t)) for s, spk, t in turns]      # markers are never spoken nor counted
    # the summary check sees the spoken words of the batch sections only: [KEYS] draws on the whole source, so it is checked
    # by check_keys and does not count against the last batch's share
    lines, last = [], None
    for s, _, t in turns:
        if s == RD.KEYS:
            continue
        if s != last:
            lines.append(f"[B{s}]")
            last = s
        lines.append(t)
    batches = load_batches(work)
    per_batch, whole = batch_sources(load_paragraphs(work), batches)
    # length bounds from the source size unless given (--min-minutes / --max-minutes / --max-share override one by one)
    lang = text_lang(" ".join(t for *_, t in heard))
    lo, hi, share, why = dialogue_bounds(sum(words_of(t) for ps in per_batch.values() for _, t in ps), lang)
    given = {k: getattr(a, k, None) for k in ("min_minutes", "max_minutes", "max_share")}
    lo, hi, share = [v if given[k] is None else given[k] for k, v in zip(given, (lo, hi, share))]
    note = ", ".join("--" + k.replace("_", "-") for k, v in given.items() if v is not None)
    print(f"info  length bounds: {lo:g}-{hi:g} min, a section up to {share:.0%} of its batch ({why}"
          + (f"; given: {note})" if note else ")"))
    # the plain copy goes to a temporary folder: the work folder stays untouched
    with tempfile.TemporaryDirectory() as tmp:
        plain = Path(tmp) / "dialogue_plain.txt"
        plain.write_text("\n".join(lines) + "\n", encoding="utf-8")
        rc = cmd_check_summary(argparse.Namespace(file=str(plain), max_share=share), work)
    bad, warn = check_dialogue_turns(heard, lo, hi, lang=lang)
    gb, gw = check_turn_text(turns)
    bad, warn = bad + gb, warn + gw
    allowed = read_list(work / "allowed_names.txt")
    kb, kw, info = check_keys(turns, " ".join(t for _, t in whole), [n for b in batches for n in b.get("sections", [])], allowed)
    tb, tinfo = check_dialogue_terms(turns, load_previews(work))
    qb, qw = check_quotes(turns, per_batch, whole)
    cw = check_claims(turns, per_batch, whole, getattr(a, "claim_overlap", CLAIM_OVERLAP))
    vw, vinfo = check_conversation(heard)
    note = translation_note(heard, whole)
    if note:
        qb, qw = [], []
        info.append(note)
    bad, warn, info = bad + kb + tb + qb, warn + kw + qw + cw + vw, info + tinfo + vinfo
    print(f"dialogue: {len(turns)} turns, about {sum(words_of(t) for *_, t in heard) / wpm(lang):.1f} min at "
          f"{wpm(lang)} words/min (plus pauses)" + (", with a closing [KEYS] section" if any(s == RD.KEYS for s, *_ in turns) else ""))
    for x in bad:
        print("ERROR", x)
    for x in warn:
        print("WARN ", x)
    for x in info:
        print("info ", x)
    if getattr(a, "rare", True):
        texts, labels = dialogue_texts(turns)
        print_rare_words(work, texts, getattr(a, "freq", None), RARE_RANK, VERY_RARE_RANK, label=lambda i: labels[i])
    if not bad and not warn:
        print("OK: a real conversation, both hosts, no monologues, length in range, quotes and claims match the source.")
    return 1 if (bad or rc) else 0


TERM_MARK = re.compile(r"\{T:([^}]+)\}")


def chapter_texts(work: Path) -> list[tuple[int, str]]:
    """(batch, text) in listening order: the talk-through of each batch, or its script while it has none."""
    nums = sorted({int(f.stem) for d in ("scripts", "talk") for f in (work / d).glob("*.txt") if f.stem.isdigit()})
    out = []
    for n in nums:
        f = work / "talk" / f"{n:02d}.txt"
        if not f.exists():
            f = work / "scripts" / f"{n:02d}.txt"
        out.append((n, f.read_text(encoding="utf-8-sig")))
    return out


HE_WORD = re.compile(r"[א-ת]{2,}")
HE_FINAL = str.maketrans("ךםןףץ", "כמנפצ")   # a final letter turns into its usual form when an ending follows


def he_word(w: str, first: bool) -> str:
    """One Hebrew word of a term as a regex: the prefix letters before it (ו ש ב ל כ ה, in that order, on the term's first word;
    the article ה on a later one, "סקירת היקף" = "סקירת ההיקף"), the article dropped too ("האיכותני" = "איכותני"), and the
    endings of number and construct (ה/ת/ות, ים/י): "מטא-אנליזה" = "המטא-אנליזות". As crude as he_stem (2026-12-24)."""
    # in Hebrew order: ו, ש / כש, ב / ל / כ (or מ, only before ה: "מסוכנת" is not מ + "סוכנות"), then ה
    pre = "ו?(?:כש|ש)?(?:ב|ל|כ|מ(?=ה))?ה?" if first else "ה?"
    if w[0] == "ה" and len(w) > 3:   # the term's own article, or a root's ה: either way it may be there or not
        w, pre = w[1:], pre + "ה?"
    if len(w) < 3:
        return pre + re.escape(w)
    if w.endswith(("ות", "ים")):
        base, end = w[:-2], "(?:ות|ים|ת|ה|י)?"
    elif w[-1] in "הת":
        base, end = w[:-1], "(?:ה|ת|ות|תי|תו)?"
    else:
        base, end = w[:-1] + w[-1].translate(HE_FINAL), "(?:ים|ות|י|ה)?"
        return pre + "(?:" + re.escape(w) + "|" + re.escape(base) + end + ")"
    return pre + re.escape(base) + end


def term_pattern(term: str) -> re.Pattern:
    """The term as words, case-insensitive, allowing a plural ending (adviser/advisers, policy/policies); a Hebrew term
    with its prefixes, article and endings (he_word): letter for letter missed most of them (the run, 2026-12-24)."""
    if HE_WORD.search(term):
        words = [w for w in re.split(r"[\s-]+", term.strip()) if w]
        parts = [he_word(w, i == 0) if HE_WORD.fullmatch(w) else re.escape(w) for i, w in enumerate(words)]
        return re.compile(r"(?<![\w-])" + r"[\s-]+".join(parts) + r"(?![\w-])", re.I)
    words = [re.escape(w) for w in re.split(r"[\s-]+", term.strip()) if w]
    last = words[-1]
    last = rf"(?:{last}|{last}s|{last}es|{last[:-1]}ies)" if last.endswith("y") else rf"(?:{last}|{last}s|{last}es)"
    return re.compile(r"(?<![\w-])" + r"[\s-]+".join(words[:-1] + [last]) + r"(?![\w-])", re.I)


def term_order(texts: list[tuple[int, str]], label=lambda n: f"batch {n}", unit: str = "batch") -> tuple[list[str], list[str]]:
    """Errors: a term heard before the place that explains it (marker {T:term}), or explained twice in the chapter.
    The listener hears the batches back to back, so a later explanation does not help where the word first came up.
    `texts` are (position, text) in listening order; `label` names a position in messages (the dialogue: "B3", "KEYS")."""
    pos: list[tuple[int, int, str]] = []          # (batch, offset, spoken text) with markup removed, in order
    marks: list[tuple[str, int, int]] = []        # (term, batch, offset of the explanation)
    for n, raw in texts:
        plain, last = [], 0
        out_len = 0
        # {C:NN|label} and {S:note} are never spoken: a term in a controversy label is not "heard" (found 2026-12-20)
        clean = lambda t: re.sub(r"^##.*$", "", re.sub(r"\{A[^}]*\}|\{[CS]:[^}]*\}|\[P\d+\|[SCV]\]", "", t), flags=re.M)
        for m in TERM_MARK.finditer(raw):
            seg = clean(raw[last:m.start()])
            plain.append(seg)
            out_len += len(seg)
            marks.append((m.group(1).strip(), n, out_len))
            last = m.end()
        plain.append(clean(raw[last:]))
        pos.append((n, 0, "".join(plain)))
    bad, info = [], []
    seen: dict[str, int] = {}
    texts_by_batch = {b: t for b, _, t in pos}
    for term, n, off in marks:
        key = term.lower()
        if key in seen:
            bad.append(f"'{term}' is explained twice: {label(seen[key])} and {label(n)} (keep the first, make the second a short reminder)")
            continue
        seen[key] = n
        pat = term_pattern(term)
        # the marker sits next to the explanation (just after the term, or after its gloss): the explanation starts at the
        # last mention of the term within 150 characters before the marker
        here = texts_by_batch[n]
        near = [m.start() for m in pat.finditer(here, max(0, off - 150), off)]
        if near:
            off = near[-1]
        for b, _, txt in pos:
            if b > n:
                break
            # a mention earlier in the SAME paragraph is a preview ("two goals, X and Y. X means ..."): fine for a listener
            limit = max(0, txt.rfind("\n\n", 0, off)) if b == n else len(txt)
            m = pat.search(txt, 0, limit)
            if m:
                s = txt[max(0, m.start() - 50):m.end() + 30].replace("\n", " ")
                where = f"earlier in the same {unit}" if b == n else f"in {label(b)}"
                bad.append(f"'{term}' is explained in {label(n)} but already heard {where}: ...{s}...")
                break
    info.append(f"{len(marks)} explained terms checked across {len(pos)} {'batches' if unit == 'batch' else unit + 's'}")
    return bad, info


def load_previews(work: Path) -> dict[str, str]:
    """flow/term_previews.txt: term<TAB>reason, for a term deliberately named before its explanation (a table of contents in
    the opening, "that's where we're heading next", or plain everyday use of the words)."""
    f = work / "flow" / "term_previews.txt"
    out = {}
    if f.exists():
        for ln in f.read_text(encoding="utf-8").splitlines():
            if ln.strip() and not ln.startswith("#"):
                t, _, why = ln.partition("\t")
                out[t.strip().lower()] = why.strip() or "deliberate preview"
    return out


def apply_previews(bad: list[str], previews: dict[str, str]) -> tuple[list[str], list[str]]:
    """Drop "heard before its explanation" errors for the terms in flow/term_previews.txt; (kept errors, info lines)."""
    kept, info = [], []
    for x in bad:
        t = re.match(r"'([^']+)' is explained in .+ but already heard", x)
        if t and t.group(1).lower() in previews:
            info.append(f"accepted preview: '{t.group(1)}' ({previews[t.group(1).lower()]})")
        else:
            kept.append(x)
    return kept, info


def cmd_check_terms(a, work: Path) -> int:
    """Chapter-wide: every specialised term is explained where the listener first hears it, and only once.
    Also lists rare words that are never marked or explained (info only, never an error): see rare_words()."""
    texts = chapter_texts(work)
    bad, info = term_order(texts)
    bad, accepted = apply_previews(bad, load_previews(work))
    info += accepted
    for x in bad:
        print("ERROR", x)
    for x in info:
        print("info ", x)
    if getattr(a, "rare", True):
        print_rare_words(work, texts, getattr(a, "freq", None), getattr(a, "rare_rank", RARE_RANK),
                         getattr(a, "very_rare_rank", VERY_RARE_RANK))
    if not bad:
        print("OK: every marked term is explained at its first appearance, once.")
    return 1 if bad else 0


# --------------------------------------------------------------------------------------- never-explained words
WORDLIST = HERE / "common_words.txt"
RARE_RANK = 13000        # rarer than this = candidate. "dementia" is rank 13,947: the word that started this check
VERY_RARE_RANK = 10 ** 9  # rarer than this = candidate even when heard only once (off: single uses were mostly noise)
COMPOUND_PART_RANK = 5000  # teamwork = team + work, both this common: not rare
NUMBER_WORD = re.compile(r"(?:teen|teenth|ieth|hundredth|thousandth|millionth)$")
# technical vocabulary is mostly Latin/Greek-built; rare everyday words (clot, rash, scarce) are not. A word heard once or
# twice is listed only when it has this shape; a word the chapter repeats (heard 3+ times) is listed whatever its shape.
TECH_SHAPE = re.compile(r"(?:[ts]ion|ive|ity|ism|ist|i[sz]e|i[sz]ed|i[sz]ing|ical|ic|al|ary|ory|[ae]nce|[ae]ncy|ia|osis|ology|"
                        r"ate|ator|atic)s?$")
STOP = set("""a an the and or but if of to in on at by for with from as is are was were be been being it its this that these those
there their they them we you your our i he she his her him not no so than then too very just also only about into over under
what which who whom whose when where why how all any each every some more most other such same own here now well even still""".split())
EXPLAIN_CUE = re.compile(r"\b(?:means?|meaning|in other words|that is to say|i\.e\.|refers? to|stands? for|is when|are when|is the idea|"
                         r"is a word for|is someone who|are people who|is a person who|so-called|known as|is called|are called)\b", re.I)
# a gloss in apposition: "dementia, a condition that affects memory", "situational intervention, actions that change ..."
APPOSITIVE = re.compile(r"(?:[ -][A-Za-z]+){0,2},\s+(?!(?:and|but|or|so|which|who|that|where)\b)(?:a |an |the )?"
                        r"[A-Za-z-]+(?: [A-Za-z-]+)?\s+(?:that|who|which)\b")


def load_ranks(path: str | Path | None = None) -> dict[str, int]:
    """word -> frequency rank (1 = most common). Default: tools/common_words.txt, the 20,000 most common words of SymSpell's
    frequency_dictionary_en_82_765.txt (MIT). `path` may be the full SymSpell file ("word count" per line, sorted by count)."""
    ranks: dict[str, int] = {}
    for line in Path(path or WORDLIST).read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            ranks.setdefault(line.split()[0].lower(), len(ranks) + 1)
    return ranks


_SUFFIX = [("ses", "sis"), ("ies", "y"), ("ied", "y"), ("ier", "y"), ("iest", "y"), ("ily", "y"), ("iness", "y"), ("es", ""), ("s", ""),
           ("ed", ""), ("ed", "e"), ("ing", ""), ("ing", "e"), ("ly", ""), ("er", ""), ("er", "e"), ("est", ""), ("est", "e"),
           ("ness", ""), ("ment", ""), ("ful", ""), ("less", ""), ("able", ""), ("able", "e"), ("ably", ""), ("ity", ""),
           ("ally", ""), ("ally", "al"), ("ation", ""), ("ation", "e"), ("ism", ""), ("ist", ""), ("ists", ""), ("hood", "")]
_PREFIX = ("un", "in", "im", "dis", "re", "over", "under", "mis", "non", "pre", "inter", "self")
_SPELLING = [("isation", "ization"), ("ise", "ize"), ("ising", "izing"), ("ised", "ized"), ("yse", "yze"), ("our", "or"),
             ("or", "our"), ("tre", "ter"), ("ll", "l"), ("l", "ll"), ("ae", "e"), ("ogue", "og")]


def base_forms(w: str) -> set[str]:
    """The word plus what it may be built from: inflection and common suffixes removed, a transparent prefix removed
    (un-, re-, over-...), British/US spelling swapped. A word counts as common when ANY of these is common."""
    forms = {w}
    for suf, rep in _SUFFIX:
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            st = w[: -len(suf)] + rep
            forms.add(st)
            if not rep and len(st) > 3 and st[-1] == st[-2]:
                forms.add(st[:-1])                                   # stopped -> stopp -> stop
    for x in list(forms):
        for p in _PREFIX:
            if x.startswith(p) and len(x) - len(p) >= 4:
                forms.add(x[len(p):])
    out = set(forms)
    for x in forms:
        for a_, b_ in _SPELLING:
            if a_ in x:
                out.add(x.replace(a_, b_))
    return out


def word_rank(w: str, ranks: dict[str, int]) -> int:
    """Rank of the most common base form; len(ranks) + 1 when no form is in the list. A compound of two very common
    words (teamwork, beforehand, midpoint) counts as common."""
    beyond = len(ranks) + 1
    r = min(ranks.get(x, beyond) for x in base_forms(w))
    for i in range(3, len(w) - 2):
        if ranks.get(w[:i], beyond) <= COMPOUND_PART_RANK and ranks.get(w[i:], beyond) <= COMPOUND_PART_RANK:
            return min(r, max(ranks[w[:i]], ranks[w[i:]]))
    return r


def spoken(raw: str) -> str:
    """What the listener hears: paragraph tags, markers and headings removed (paragraph breaks kept)."""
    t = re.sub(r"\{[AT][^}]*\}|\[P\d+\|[SCV]\]", "", raw)
    return re.sub(r"^##.*$", "", t, flags=re.M)


def read_list(path: Path) -> set[str]:
    """One word or phrase per line (lower-cased), '#' comments, anything after a TAB is a note."""
    if not path.exists():
        return set()
    return {ln.split("\t")[0].strip().lower() for ln in path.read_text(encoding="utf-8").splitlines()
            if ln.strip() and not ln.startswith("#")}


def rare_words(texts: list[tuple[int, str]], source: str, ranks: dict[str, int], known: set[str] = frozenset(),
               rare_rank: int = RARE_RANK, very_rare_rank: int = VERY_RARE_RANK) -> tuple[list[dict], list[str]]:
    """Words a listener may not know that the chapter never marks ({T:}) or explains. A candidate:
      - is rarer than `rare_rank` in general English (by its most common base form),
      - occurs in the book's own text in lower case (so it is the book's vocabulary, not an analogy word, and not a name),
      - is used 3+ times (heard + in the book) AND is either heard 3+ times or has a technical shape (-tion, -ive, -ism, -ia...),
        or is rarer than `very_rare_rank` (off by default),
      - is not part of any {T:} term of the chapter, not in `known`, and not explained in place ("X means ...").
    Returns (candidates in listening order, notes)."""
    marked = [m.lower() for _, raw in texts for m in TERM_MARK.findall(raw)]
    marked_words = {b for t in marked for w in re.findall(r"[a-z]+", t) for b in base_forms(w)}
    known_forms = {b for k in known for w in re.findall(r"[a-z]+", k) for b in base_forms(w)}
    src_lower = re.findall(r"\b[a-z]+(?:-[a-z]+)*\b", source)                     # lower case only: names are skipped
    src_count: dict[str, int] = {}
    for w in src_lower:
        for part in w.split("-"):
            src_count[part] = src_count.get(part, 0) + 1
    found: dict[str, dict] = {}            # key = most common base form, so "empower" and "empowering" are one entry
    in_place: set[str] = set()
    for n, raw in texts:
        txt = spoken(raw)
        for m in re.finditer(r"(?<![\w'’-])([A-Za-z][a-z]+(?:-[A-Za-z][a-z]+)*)(?![\w'’])", txt):
            tok = m.group(1)
            for part in tok.lower().split("-"):
                if len(part) < 4 or part in STOP or not src_count.get(part) or NUMBER_WORD.search(part):
                    continue
                r = word_rank(part, ranks)
                if r <= rare_rank:
                    continue
                forms = base_forms(part)
                if forms & marked_words or forms & known_forms:
                    continue
                key = min((x for x in forms if x in ranks), key=lambda x: (len(x), x), default=part)   # empower(ing)
                e = found.get(key)
                if e is None:
                    # explained in place: a cue right after the first use ("X means ...", "X. It means ...", "X, meaning ...")
                    after = txt[m.end(): m.end() + 60].split("\n")[0]
                    if EXPLAIN_CUE.search(after[:40]) or APPOSITIVE.match(after):
                        in_place.add(part)
                        found[key] = {"skip": True}
                        continue
                    ctx = " ".join(txt[max(0, m.start() - 60): m.end() + 40].split())
                    e = found[key] = {"word": tok.lower() if "-" in tok else part, "rank": r, "batch": n, "talk": 0,
                                      "source": 0, "context": ctx, "forms": set()}
                if e.get("skip"):
                    continue
                e["talk"] += 1
                e["forms"].add(part)
    out = []
    for e in found.values():
        if e.get("skip"):
            continue
        e["source"] = sum(src_count.get(f, 0) for f in e["forms"])
        leans_on = e["talk"] + e["source"] >= 3                     # heard + read 3+ times: a word the chapter leans on
        if (leans_on and (e["talk"] >= 3 or any(TECH_SHAPE.search(f) for f in e["forms"]))) or e["rank"] > very_rare_rank:
            out.append(e)
    notes = [f"{len(in_place)} rare word(s) look explained in place without a marker: {', '.join(sorted(in_place))}"] if in_place else []
    return out, notes


def print_rare_words(work: Path, texts: list[tuple[int, str]], freq, rare_rank: int, very_rare_rank: int,
                     label=lambda n: f"batch {n}") -> None:
    src_file = work / "clean" / "paragraphs.json"
    if not src_file.exists():
        print("info  rare-word check skipped: no clean/paragraphs.json (it only flags words taken from the book)")
        return
    source = " ".join(p["text"] for p in load_paragraphs(work))
    known = read_list(work / "flow" / "known_words.txt") | read_list(work / "allowed_names.txt") | set(load_previews(work))
    ranks = load_ranks(freq)
    cands, notes = rare_words(texts, source, ranks, known, rare_rank, very_rare_rank)
    for x in notes:
        print("info ", x)
    print(f"info  {len(cands)} rare word(s) never marked {{T:}} or explained (candidates; a plain word goes in flow/known_words.txt):")
    for e in cands:
        rank = f"rank {e['rank']}" if e["rank"] <= len(ranks) else "not in the word list"
        print(f"  ?   '{e['word']}' {label(e['batch'])} ({rank}; heard {e['talk']}x, in the book {e['source']}x): ...{e['context']}...")


# --------------------------------------------------------------------------------------- callbacks
GENERIC = {"idea", "ideas", "picture", "point", "analogy", "example", "tension", "question", "thing", "things", "word", "words",
           "image", "story", "case", "one", "bit", "part", "line", "term", "same", "again", "earlier", "before", "back"}
CALLBACK = re.compile("|".join([
    r"\b(?:remember|recall|think back to|picture again)\s+(?:the|our|those)\s+(?P<a>[\w'’ -]{3,60}?)(?=[?.,;:!]|\s+(?:and|but|from|we|again|earlier)\b)",
    r"(?:^|[.!?]\s+)(?:so,?\s+|and\s+|now,?\s+)?back to (?:the|our)\s+(?P<b>[\w'’ -]{3,50}?)(?=[?.,;:!])",
    r"\b(?:the|that|those)\s+(?P<c>[\w'’ -]{3,60}?)\s+(?:we|I)\s+(?:met|saw|mentioned|discussed|talked about|looked at|described|heard about)"
    r"\s+(?:earlier|before|at the start|in the first)",
    r"\b(?:as|like) we (?:saw|said|heard|discussed|mentioned) (?:with|about|in) (?:the\s+)?(?P<d>[\w'’ -]{3,50}?)(?=[?.,;:!])",
    r"\bthe same (?:\w+ )?we (?:met|saw) (?:with|in) (?P<e>[\w'’ -]{3,50}?)(?=[?.,;:!])",
    r"\b(?:the|that)\s+(?P<f>[\w'’ -]{3,50}?)\s+from (?:before|earlier|the start of the chapter|the beginning)\b",
    r"\b(?:it's|that's|it is|that is) the (?P<g>[\w'’ -]{3,40}?) again\b",
]), re.I | re.M)


def content_words(phrase: str) -> list[str]:
    """The words that name what a callback points to ("That echoes the ex-client boundaries" -> client, boundaries)."""
    phrase = re.split(r"\bthe\s+", phrase, flags=re.I)[-1]
    ws = [re.sub(r"['’]s$", "", w.lower()) for w in re.findall(r"[A-Za-z'’]+", phrase)]
    return [w for w in ws if len(w) >= 3 and w not in STOP and w not in GENERIC]


def word_stem_re(w: str) -> re.Pattern:
    """Prefix match that survives inflection: leaking/leak, instructor's/instructor, tyres/tyre."""
    stem = w if len(w) <= 4 else w[: max(4, len(w) - 3)]
    return re.compile(r"\b" + re.escape(stem), re.I)


def analogy_ledger(work: Path) -> dict[str, str]:
    """name -> one line, from analogies*.md in WORK and the memory files (the analogies already used in this book)."""
    out: dict[str, str] = {}
    files = sorted(work.glob("analogies*.md")) + sorted((work / "flow").glob("memory_after_*.md"))
    for f in files:
        txt = f.read_text(encoding="utf-8")
        if f.name.startswith("memory_after_"):                   # only the analogies section of a memory file
            txt = txt.partition("## Analogies")[2].split("\n## ")[0]
        for m in re.finditer(r"^- ([A-Za-z0-9_-]+)(?: \([^)]*\))?: (.+)$", txt, re.M):
            out.setdefault(m.group(1), m.group(2).strip())
    return out


def check_callbacks(texts: list[tuple[int, str]], ledger: dict[str, str] | None = None) -> tuple[list[str], list[str]]:
    """A callback must point to something the listener has ALREADY heard (all batches are one file, in order).
    Errors: {A=name} before its {A+name} (told in a later batch, or later in the same batch), or never told.
    Warnings: a spoken callback ("remember the ...?", "the ... we met earlier", "... from before") whose words are not in
    any earlier text: said only later, or nowhere."""
    ledger = ledger or {}
    bad: list[str] = []
    warn: list[str] = []
    told: dict[str, tuple[int, int]] = {}
    for n, raw in texts:
        for m in re.finditer(r"\{A\+([A-Za-z0-9_-]+)\}", raw):
            told.setdefault(m.group(1), (n, m.start()))
    for n, raw in texts:
        for m in re.finditer(r"\{A=([A-Za-z0-9_-]+)\}", raw):
            name, at = m.group(1), told.get(m.group(1))
            ctx = " ".join(spoken(raw[m.end(): m.end() + 70]).split())
            if at is None:
                where = " (it is in the analogy ledger, but never told in this chapter)" if name in ledger else ""
                bad.append(f"batch {n}: callback {{A={name}}} to an analogy that is never told{where}: {ctx}...")
            elif at > (n, m.start()):
                when = f"later in batch {n}" if at[0] == n else f"only in batch {at[0]}"
                bad.append(f"batch {n}: callback {{A={name}}} before the analogy is told ({when}): {ctx}...")
    spoken_by_batch = [(n, spoken(raw)) for n, raw in texts]
    for i, (n, txt) in enumerate(spoken_by_batch):
        for m in CALLBACK.finditer(txt):
            phrase = next(g for g in m.groups() if g)
            words, cut = content_words(phrase), m.start()
            if not words:              # "milieu therapy, the idea we met earlier": the thing is named just before the comma
                lo = max(0, m.start() - 45)
                before = re.search(r"([\w'’ -]{3,40}),\s*$", txt[lo: m.start()])
                if before:
                    words, cut = content_words(before.group(1))[-2:], lo + before.start(1)
            if not words:
                continue
            pats = [word_stem_re(w) for w in words]
            heard = " ".join(t for _, t in spoken_by_batch[:i]) + " " + txt[:cut]
            if all(p.search(heard) for p in pats):
                continue
            later = next((b for b, t in spoken_by_batch[i:] if all(p.search(t[m.end():] if b == n else t) for p in pats)), None)
            missing = [w for w, p in zip(words, pats) if not p.search(heard)]
            said = f"first said later (batch {later})" if later is not None else "not said anywhere before it"
            warn.append(f"batch {n}: callback \"{' '.join(m.group(0).split())}\" points to something {said}; "
                        f"not heard yet: {missing}")
    return bad, warn


def cmd_check_callbacks(a, work: Path) -> int:
    """Chapter-wide: every callback points back to something already heard (analogy markers, and spoken callbacks)."""
    texts = chapter_texts(work)
    bad, warn = check_callbacks(texts, analogy_ledger(work))
    n_marks = sum(len(re.findall(r"\{A=", raw)) for _, raw in texts)
    n_spoken = sum(len(list(CALLBACK.finditer(spoken(raw)))) for _, raw in texts)
    print(f"callbacks: {n_marks} analogy callback marker(s), {n_spoken} spoken callback(s) across {len(texts)} batches")
    for x in bad:
        print("ERROR", x)
    for x in warn:
        print("WARN ", x)
    if not bad and not warn:
        print("OK: every callback points to something the listener has already heard.")
    return 1 if bad else 0


# --------------------------------------------------------------------------------------- key phrases, chapter-wide
def norm_spoken(t: str) -> str:
    """Lower case, punctuation and markup gone, padded with spaces, so a phrase matches whole words only."""
    return " " + re.sub(r"[\W_]+", " ", V.strip_markers(t).lower()).strip() + " "


def key_misses(recs: dict[int, dict], talk: str) -> tuple[int, list[str], list[str]]:
    """Key phrases (step 2 'key:') against one batch's talk-through. Returns (number checked, misses, moved): a miss is not
    spoken verbatim anywhere in the batch; 'moved' is spoken, but outside its own paragraph."""
    secs, _, _ = V.sections(talk)
    whole = norm_spoken(re.sub(r"^##.*$", "", talk, flags=re.M))
    total, miss, moved = 0, [], []
    for pid, r in sorted(recs.items()):
        for k in r["key"]:
            total += 1
            nk = norm_spoken(k)
            if nk.strip() and nk not in whole:
                miss.append(f"P{pid}: key phrase \"{k}\" is not spoken verbatim")
            elif nk not in norm_spoken(secs.get(pid, "")):
                moved.append(f"P{pid}: key phrase \"{k}\" is spoken, but not in its own paragraph")
    return total, miss, moved


def cmd_check_keys(a, work: Path) -> int:
    """Every key phrase of step 2 is spoken verbatim in that batch's talk-through (case and punctuation do not matter)."""
    nums = [a.n] if getattr(a, "n", None) else sorted(int(f.stem.split("_")[1]) for f in (work / "flow").glob("ideas_*.txt"))
    total, bad, info = 0, [], []
    for n in nums:
        talk = work / "talk" / f"{n:02d}.txt"
        if not talk.exists():
            info.append(f"batch {n}: no talk-through yet")
            continue
        t, miss, moved = key_misses(parse_ideas(work / "flow" / f"ideas_{n:02d}.txt"), talk.read_text(encoding="utf-8-sig"))
        total += t
        bad += [f"batch {n} {x}" for x in miss]
        info += [f"batch {n} {x}" for x in moved]
    print(f"key phrases: {total} checked across {len(nums)} batch(es), {len(bad)} not spoken verbatim")
    for x in bad:
        print("ERROR", x)
    for x in info:
        print("info ", x)
    if not bad:
        print("OK: every key phrase is spoken verbatim in its batch.")
    return 1 if bad else 0


# --------------------------------------------------------------------------------------- dialogue: keys, terms, quotes, claims
KEYS_MAX_SHARE = 0.12     # [KEYS] longer than this share of the dialogue's words: warn
KEYS_MIN_WORDS = 60       # shorter than this: warn (lowered for a short dialogue: keys_range)
QUOTE_ERROR_WORDS = 4     # a quote of this many words that is not in the source is an error; shorter ones (scare quotes) warn
CLAIM_OVERLAP = 0.30      # a number whose dialogue words share less than this with the words around the same number in every
                          # source sentence of the batch: warn. Tuned 2026-11-25 on four dialogues (doel, jy_ch11, strier,
                          # swde): 8 warnings over 32 number sentences (0-5 per dialogue); of the dialogue's numbers swapped
                          # for another number of the batch it catches 92% (from another source sentence) and 74% (from the
                          # same sentence: the wrong-group case). 0.25: 5 warnings, 86% / 47%
QUOTED = re.compile(r'"([^"\n]+)"|“([^”\n]+)”')
_CLAIM_STOP: set[str] = set()   # built on first use: STOP plus number words and talk filler


def spoken_turn(text: str) -> str:
    """A dialogue turn as heard: {T:term}, {S:note} (and any {A..}) markers removed, spaces tidied."""
    return " ".join(V.strip_markers(text).split())


def norm_words(t: str) -> str:
    """Lower case, punctuation gone, padded with spaces, so a phrase matches whole words only."""
    return " " + re.sub(r"[\W_]+", " ", t.lower()).strip() + " "


def batch_sources(pars: list[dict], batches: list[dict]) -> tuple[dict[int, list[tuple[int, str]]], list[tuple[int, str]]]:
    """({batch: [(paragraph id, text)]}, [(id, text)] of the whole source)."""
    by_id = {p["id"]: p["text"] for p in pars}
    per = {b["batch"]: [(i, by_id[i]) for i in b["ids"] if i in by_id] for b in batches}
    return per, [(p["id"], p["text"]) for p in pars]


def uses_whole_source(sec, per_batch: dict) -> bool:
    """[B0] and [KEYS] may draw on the whole source (so may a batch missing from batches.json); a batch section on its batch."""
    return sec in (0, RD.KEYS) or sec not in per_batch


def dialogue_texts(turns) -> tuple[list[tuple[int, str]], dict[int, str]]:
    """One text per section in listening order (turns separated by a blank line, so each turn is a paragraph), and the
    position -> label map ("B3", "KEYS"): the input of term_order and rare_words."""
    order = list(dict.fromkeys(sec for sec, _, _ in turns))
    texts = [(i, "\n\n".join(t for s, _, t in turns if s == sec)) for i, sec in enumerate(order)]
    return texts, {i: RD.section_label(sec) for i, sec in enumerate(order)}


def keys_range(total: int) -> tuple[int, int]:
    """The [KEYS] length a dialogue of TOTAL words allows: (min, max) words. Max is KEYS_MAX_SHARE of the dialogue; min is
    KEYS_MIN_WORDS, but never more than half the max. Before 2026-12-23 the min stayed 60 while 12% of a dialogue under 500
    words is less than that, so no [KEYS] passed: the app's improvement loop asked the chat four times for the impossible."""
    hi = int(KEYS_MAX_SHARE * total)
    return min(KEYS_MIN_WORDS, hi // 2), hi


def check_keys(turns, whole_source: str, section_names: list[str], allowed: set[str] = frozenset()
               ) -> tuple[list[str], list[str], list[str]]:
    """The optional closing [KEYS] section: the key points in short, keyed on the article title or the section names.
    Its numbers must be somewhere in the source (error), its names should be (warn). Length: warn outside keys_range
    (KEYS_MIN_WORDS up to KEYS_MAX_SHARE of the dialogue, the min lowered for a short dialogue). (Both hosts, no closing question: check_dialogue_turns, as for every section.)
    Info: which batch section names (batches.json "sections") it mentions."""
    body = " ".join(spoken_turn(t) for s, _, t in turns if s == RD.KEYS)
    if not body:
        return [], [], []
    bad, warn, info = [], [], []
    nn, nm = new_facts(whole_source, body)
    nm = [x for x in nm if x.lower() not in allowed]
    if nn:
        bad.append(f"KEYS: NEW NUMBER(S) not anywhere in the source: {nn}")
    if nm:
        warn.append(f"KEYS: names not in the source: {nm}")
    words = words_of(body)
    total = sum(words_of(spoken_turn(t)) for _, _, t in turns)
    lo, hi = keys_range(total)
    if words > hi:
        warn.append(f"KEYS: {words} words is {words / max(1, total):.0%} of the dialogue (keep it under "
                    f"{KEYS_MAX_SHARE:.0%}: {lo}-{hi} words for this dialogue, the key points only)")
    elif words < lo:
        warn.append(f"KEYS: only {words} words (aim for {lo}-{hi} words: each key point in a sentence)")
    names = [n for n in dict.fromkeys(section_names) if norm_words(n).strip()]
    hit = [n for n in names if norm_words(n) in norm_words(body)]
    info.append(f"KEYS: {words} words; mentions {len(hit)} of {len(names)} section names" + (f": {'; '.join(hit)}" if hit else ""))
    return bad, warn, info


def check_dialogue_terms(turns, previews: dict[str, str] | None = None) -> tuple[list[str], list[str]]:
    """{T:term} inside the dialogue, which is heard on its own: each term explained once, and not heard in an earlier turn
    than its marker (term_order on the dialogue alone; a mention earlier in the same turn is a preview, as in a paragraph)."""
    texts, labels = dialogue_texts(turns)
    bad, _ = term_order(texts, label=lambda i: labels[i], unit="section")
    bad, accepted = apply_previews(bad, previews or {})
    n = sum(len(TERM_MARK.findall(t)) for _, t in texts)
    return bad, [f"{n} explained term(s) {{T:}} checked in the dialogue"] + accepted


def translation_note(heard, whole: list) -> str | None:
    """When the script is in another language than its source: the info line that says quotes weren't compared."""
    script, source = " ".join(t for *_, t in heard), " ".join(t for _, t in whole)
    if not translated(script, source):
        return None
    return (f"quotes not compared word for word: the script is in {LANGUAGE_NAME[detect_language(script)]}, the source in "
            f"{LANGUAGE_NAME[detect_language(source)]} (check the quotes by hand)")


def check_quotes(turns, per_batch: dict, whole: list) -> tuple[list[str], list[str]]:
    """Text in double quotes in a turn is a citation: it must be in that section's batch source (whole source for [B0] and
    [KEYS]), verbatim as whole words, case and punctuation ignored; "..." splits a quote into parts that must each occur.
    Missing: ERROR from QUOTE_ERROR_WORDS words, WARN below (a short quoted phrase is often a scare quote)."""
    normed = {n: norm_words(" ".join(t for _, t in ps)) for n, ps in per_batch.items()}
    whole_n = norm_words(" ".join(t for _, t in whole))
    bad, warn = [], []
    for sec, spk, text in turns:
        wide = uses_whole_source(sec, per_batch)
        src = whole_n if wide else normed[sec]
        for m in QUOTED.finditer(spoken_turn(text)):
            q = m.group(1) or m.group(2)
            parts = [x for x in (norm_words(x) for x in re.split(r"\.\.\.|…", q)) if x.strip()]
            if not parts or all(x in src for x in parts):
                continue
            n = sum(len(x.split()) for x in parts)
            hint = ""
            if not wide:
                other = [f"B{b}" for b, t in normed.items() if b != sec and all(x in t for x in parts)]
                hint = f" (it is in the source of {', '.join(other)})" if other else ""
            where = "the source" if wide else "that batch's source"
            msg = f'{RD.section_label(sec)} {spk}: quote "{q}" is not verbatim in {where}{hint}'
            if n >= QUOTE_ERROR_WORDS:
                bad.append(msg)
            else:
                warn.append(msg + " (short: fine if it is a scare quote, not a citation)")
    return bad, warn


def claim_stems(t: str) -> set[str]:
    """Content words of a sentence, crudely stemmed (plural s off, first 5 letters); stopwords, number words and talk
    filler dropped."""
    if not _CLAIM_STOP:
        _CLAIM_STOP.update(STOP | set(V.ONES) | {x for x in V.TENS if x != "_"} | set(
            """hundred thousand million billion percent cent half third quarter twice double times year years
            said says just like really actually thing things think something also around about almost nearly""".split()))
    t = t.lower().replace("per cent", "percent")
    plural = lambda w: w[:-1] if len(w) > 4 and w.endswith("s") and not w.endswith("ss") else w     # rates = rate
    return ({plural(w)[:5] for w in re.findall(r"[a-z]+", t) if len(w) >= 4 and w not in _CLAIM_STOP}
            | {s for s in map(he_stem, re.findall(r"[א-ת]+", t)) if len(s) >= 3 and s not in HE_STOP}
            | {s for s in map(ar_stem, re.findall(r"[\u0621-\u064a]+", AR_MARKS.sub("", t))) if len(s) >= 3})


# Hebrew (the default dialogue language since 2026-12-14): function words dropped, and a crude stem: one prefix letter
# (ו and, ה the, ב in, כ as, ל to, מ from, ש that) off a longer word, then the first 4 letters. Crude, like the English one.
HE_STOP = set("""את של על עם זה זו זאת הוא היא הם הן גם כל לא כן יש אין אבל או אם כי מה מי איך למה כמו רק עוד כבר אז
    היה היתה הייתה היו להיות אחד אחת בין לפי אצל כדי אני אנחנו אתם אתה הרי כלומר בעצם נכון רגע ממש מאוד יותר פחות
    הזה הזאת היום עוד בעוד""".split())


# Arabic (2026-12-23, untested): marks (tashkeel, tatweel) dropped, alef forms joined, function words dropped, the article or
# one prefix letter (و and, ف so, ب in, ل to, ك as) off a longer word, then the first 4 letters. As crude as the others.
AR_MARKS = re.compile("[\u064b-\u0652\u0640]")
AR_LETTERS = str.maketrans({"\u0623": "\u0627", "\u0625": "\u0627", "\u0622": "\u0627", "\u0629": "\u0647",
                            "\u0649": "\u064a"})
AR_STOP = set("""في من على الي عن مع هذا هذه ذلك تلك التي الذي الذين هو هي هم انا نحن انت انتم ان كان كانت لا ما لم لن قد كل
    بعض او ثم لكن بل حتي اذا اذن اي كما عند بين هنا هناك نعم يعني جدا اكثر اقل ايضا فقط هل كيف لماذا ماذا""".split())


def ar_stem(w: str) -> str:
    w = w.translate(AR_LETTERS)
    if w in AR_STOP:
        return ""
    for pre in ("وال", "فال", "بال", "كال", "لل", "ال"):
        if w.startswith(pre) and len(w) - len(pre) >= 3:
            w = w[len(pre):]
            break
    else:
        if len(w) > 4 and w[0] in "وفبلك":
            w = w[1:]
    return w[:4]


def he_stem(w: str) -> str:
    for _ in range(2):                  # up to two prefix letters: והקמפיין (and the campaign) -> קמפיין
        if len(w) > 4 and w[0] in "והבכלמש":
            w = w[1:]
    return w[:4]


def split_sentences(t: str) -> list[str]:
    """Sentences: after . ! ? and a space, unless the next word starts lower case (an abbreviation, "e.g. this"); after
    Chinese and Japanese 。！？ without a space. Any alphabet: a letter without case (Hebrew, Arabic) starts a sentence."""
    out: list[str] = []
    for part in re.split(r"(?<=[.!?])[\"”’]?\s+|(?<=[。！？])", t):
        part = part.strip()
        if not part:
            continue
        first = part.lstrip("\"“‘(")[:1]
        if out and first.islower():
            out[-1] += " " + part
        else:
            out.append(part)
    return out


def claim_window(sentence: str, v: float, need: int) -> set[str]:
    """Content stems of the clause(s) holding the number v (clauses end at , ; : a spaced dash or a bracket), widened one
    clause at a time until there are `need` stems: the words the number is attached to. "5 percent in year three, 24 percent
    in 2005/6": the 24 belongs to 2005/6, not to year three."""
    cs = [c for c in re.split(r"(?<=[,;:])\s+|\s+[—–-]\s+|\s+\(|\)\s*", sentence) if c and c.strip()]
    hold = [i for i, c in enumerate(cs) if v in number_values(c)]
    if not hold:
        return claim_stems(sentence)
    out: set[str] = set()
    for i in hold:
        lo = hi = i
        st = claim_stems(cs[i])
        while len(st) < need and (lo > 0 or hi < len(cs) - 1):
            if lo > 0:
                lo -= 1
                st |= claim_stems(cs[lo])
            if len(st) < need and hi < len(cs) - 1:
                hi += 1
                st |= claim_stems(cs[hi])
        out |= st
    return out


def claim_scores(turns, per_batch: dict, whole: list) -> list[dict]:
    """Every dialogue sentence with a number (number_values: digits, or number words of 10 and up), matched to the source
    sentences of that section's batch (whole source for [B0] and [KEYS]) that hold the same number. Both sides are cut to
    the words around the number (claim_window: 3 stems in the dialogue, 4 in the source); score = the share of the
    dialogue's words found around the number in the best source sentence. Under 3 stems ("Fifty-eight percent."): the
    sentence before it in the same turn is added. One record per sentence (its worst number)."""
    cache: dict = {}

    def sents(sec):
        key = "whole" if uses_whole_source(sec, per_batch) else sec
        if key not in cache:
            src = whole if key == "whole" else per_batch[sec]
            cache[key] = [(pid, x, number_values(x)) for pid, t in src for x in split_sentences(t)]
        return cache[key]

    out = []
    for sec, spk, text in turns:
        ss = split_sentences(spoken_turn(text))
        for k, s in enumerate(ss):
            worst = None
            for v in sorted(number_values(s)):
                d = claim_window(s, v, 3)
                if len(d) < 3 and k:
                    d |= claim_stems(ss[k - 1])
                cands = [(len(d & claim_window(x, v, 4)) / len(d), pid, x) for pid, x, sv in sents(sec) if v in sv] if d else []
                if cands:
                    best = max(cands, key=lambda c: c[0])
                    if worst is None or best[0] < worst["overlap"]:
                        worst = {"section": sec, "speaker": spk, "sentence": s, "value": v, "overlap": best[0],
                                 "pid": best[1], "source": best[2]}
            if worst:
                out.append(worst)
    return out


def check_claims(turns, per_batch: dict, whole: list, min_overlap: float = CLAIM_OVERLAP) -> list[str]:
    """Warnings for number sentences whose best matching source sentence (same number, same batch) shares few content
    words: the number may be attached to the wrong group or claim. See claim_scores."""
    warn = []
    for c in claim_scores(turns, per_batch, whole):
        if c["overlap"] < min_overlap:
            v = int(c["value"]) if c["value"] == int(c["value"]) else c["value"]
            warn.append(f"{RD.section_label(c['section'])} {c['speaker']}: \"{' '.join(c['sentence'].split()[:14])} ...\" "
                        f"({v}; overlap {c['overlap']:.2f}): check this claim against P{c['pid']}: "
                        f"{' '.join(c['source'].split()[:14])} ...")
    return warn


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("batches")
    b.add_argument("work")
    b.add_argument("--min-words", type=int, default=1200)
    b.add_argument("--max-words", type=int, default=2500)
    cs = sub.add_parser("check-summary")
    cs.add_argument("work")
    cs.add_argument("--file")
    cs.add_argument("--max-share", type=float, default=0.12, help="a summary section may be this share of its batch")
    cs.add_argument("--reading", action="store_true", help="a summary to read, not to hear: skip the checks that only "
                    "matter for the ear (contractions, a bare question at the end, long sentences)")
    ct = sub.add_parser("check-terms", help="chapter-wide: each term explained where it is first heard, once; rare words never explained")
    ct.add_argument("work")
    ct.add_argument("--freq", help="word frequency list (default tools/common_words.txt; the full SymSpell "
                                   "frequency_dictionary_en_82_765.txt also works)")
    ct.add_argument("--rare-rank", type=int, default=RARE_RANK, help="words rarer than this rank are candidates")
    ct.add_argument("--very-rare-rank", type=int, default=VERY_RARE_RANK, help="candidates even when heard once")
    ct.add_argument("--no-rare", dest="rare", action="store_false", help="skip the never-explained rare-word list")
    cb = sub.add_parser("check-callbacks", help="chapter-wide: every callback points to something already heard")
    cb.add_argument("work")
    ck = sub.add_parser("check-keys", help="key phrases of step 2 spoken verbatim in each batch's talk-through")
    ck.add_argument("work")
    ck.add_argument("n", type=int, nargs="?", help="one batch (default: every batch with an ideas file)")
    cd = sub.add_parser("check-dialogue", help="extended summary: two hosts (dialogue/dialogue_he.txt, else "
                        "dialogue_ar.txt, else dialogue.txt)")
    cd.add_argument("work")
    cd.add_argument("--file")
    cd.add_argument("--max-share", type=float, help="a section may be this share of its batch (default 0.7)")
    cd.add_argument("--min-minutes", type=float, help="default: 25%% of the source's words, in minutes")
    cd.add_argument("--max-minutes", type=float, help="default: 55%% of the source's words, in minutes (no fixed cap)")
    cd.add_argument("--claim-overlap", type=float, default=CLAIM_OVERLAP,
                    help="warn when a number sentence shares less than this share of its content words with its source sentence")
    cd.add_argument("--freq", help="word frequency list for the rare-word list (default tools/common_words.txt)")
    cd.add_argument("--no-rare", dest="rare", action="store_false", help="skip the rare-word list")
    for name in ("check-ideas", "check-outline", "memory", "check-script", "check-talk"):
        p = sub.add_parser(name)
        p.add_argument("work")
        p.add_argument("n", type=int)
        if name == "check-script":
            p.add_argument("--file", help="check this file instead of scripts/NN.txt")
        if name == "check-talk":
            p.add_argument("--max-ratio", type=float, default=1.5)
    a = ap.parse_args()
    work = Path(a.work)
    rc = {"batches": cmd_batches, "check-ideas": cmd_check_ideas, "check-outline": cmd_check_outline,
          "memory": cmd_memory, "check-script": cmd_check_script, "check-talk": cmd_check_talk,
          "check-summary": cmd_check_summary, "check-dialogue": cmd_check_dialogue,
          "check-terms": cmd_check_terms, "check-callbacks": cmd_check_callbacks, "check-keys": cmd_check_keys}[a.cmd](a, work)
    sys.exit(rc or 0)


if __name__ == "__main__":
    main()
