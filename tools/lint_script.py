#!/usr/bin/env python3
"""Style lint + analogy ledger for audio-teacher scripts. Free, local, no tokens.

    python tools/lint_script.py "scripts/*.txt" [--ledger work/analogies.md] [--source work/mybook]

Script format (v2). Hidden markup, removed before text-to-speech by tools/prepare_tts.py:
    [P12|S]  starts source paragraph 12; level S = simple, C = complex, V = very complex
    {A+tow-truck}   the analogy "tow-truck" is introduced right here (the spoken analogy follows)
    {A=tow-truck}   the earlier analogy is reused / recalled here (never invent a new one if an old one fits)

Rules checked (the author's teaching rules):
  S  simple idea        -> just state it. No analogy.
  C  complex idea       -> state the idea FIRST, then exactly ONE analogy (reused from the ledger if one fits).
  V  very complex idea  -> analogy FIRST, explain the analogy, then the idea, recalling the analogy's parts
                           (needs an {A+..} near the start and an {A=..} recall later in the same paragraph).
  Reuse: {A=x} must refer to an analogy introduced earlier. Introducing many near-duplicate analogies is flagged.
Also reports repeated sentence openers and repeated 5-word phrases, and total length vs the source.

--ledger writes the list of analogies so far (id, where, first sentence). Give that file to the script
writer with every batch so it can reuse analogies instead of inventing new ones.
Exit code 1 if a rule is broken.
"""
from __future__ import annotations

import argparse
import glob
import json
import re
import sys
from collections import Counter
from pathlib import Path

TAG = re.compile(r"\[P(\d+)(?:\|([SCV]))?\]")
MARK = re.compile(r"\{A([+=])([A-Za-z0-9_-]+)\}")
STRUCTURAL = re.compile(r"^## ")
# an analogy is only understood if the text says what maps to what ("The fire is the headline case, the smoke alarm is the quiet work")
MAPPING = re.compile(r"\b(?:the same|same here|same with|that's the|that's what|that's why|that's like|is like|are like|stands for|in other words|"
                     r"to put it another way)\b|\b(?:is|are) the\b", re.I)
TICS = ["an analogy", "think of", "imagine", "it's like", "picture ", "flag, nuance", "notice ", "remember "]


def strip_marks(t: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"\{T:[^}]+\}", " ", MARK.sub(" ", t))).strip()


def sentences(text: str) -> list[str]:
    text = TAG.sub(" ", MARK.sub(" ", text))
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if len(s.split()) >= 3]


CONTRACTION = re.compile(r"\b\w+n't\b|\b\w+'(?:re|ve|ll|d|m)\b|\b(?:it|that|there|here|what|let|who|he|she)'s\b", re.I)
STIFF = re.compile(r"\b(?:is|are|was|were|do|does|did|would|will|can|could|have|has|had|should)\s+not\b|\bcannot\b", re.I)
ADDRESS = re.compile(r"\b(?:you|your|you're|you'd|we|we'll|we've|let's|us|our)\b|\?", re.I)
PASSIVE = re.compile(r"\b(?:is|are|was|were|been|be|being)\s+(?:\w+ly\s+)?\w+(?:ed|en)\b", re.I)


def voice_check(spoken: str, mode: str) -> tuple[dict[str, float], list[str]]:
    """How much the text sounds like a person talking. Thresholds come from measuring a cold draft (0.3 contractions per
    100 words, 7.3 long words, almost no direct address) against text that sounded natural (about 1.7 contractions, 4.8 long words)."""
    text = "\n".join(l for l in spoken.splitlines() if not l.startswith("##"))
    words = re.findall(r"[A-Za-z']+", text)
    n = max(1, len(words))
    per = lambda c: 100 * c / n
    m = {
        "contractions": per(len(CONTRACTION.findall(text))),
        "stiff": per(len(STIFF.findall(text))),
        "colons_semicolons": per(text.count(":") + text.count(";")),
        "long_words": per(sum(1 for w in words if len(w) >= 9)),
        "passive": per(len(PASSIVE.findall(text))),
        "address": per(len(ADDRESS.findall(text))),
    }
    bad: list[str] = []
    if len(words) < 150:
        return m, bad
    if m["contractions"] < 1.0:
        bad.append(f"too stiff: {m['contractions']:.1f} contractions per 100 words (need at least 1.0): say \"it's\", \"doesn't\", \"can't\"")
    if m["stiff"] > 0.3:
        bad.append(f"{m['stiff']:.1f} stiff forms (\"does not\", \"is not\", \"cannot\") per 100 words (limit 0.3): contract them")
    if m["colons_semicolons"] > 0.4:
        bad.append(f"{m['colons_semicolons']:.1f} colons/semicolons per 100 words (limit 0.4): use full stops, they read badly aloud")
    # long_words and passive are reported but NOT enforced: measured on a cold and a warm script they did not separate them, because the
    # topic's own words (adoption, fostering, guardianship) are long and rare, and phrases like "is often called" are normal speech.
    if mode == "study" and m["address"] < 1.0:
        bad.append(f"{m['address']:.1f} 'you / we / let's / question' per 100 words (need at least 1.0): talk to the listener")
    return m, bad


def parse(files: list[str]):
    """Return ordered list of (pid, level, text) for every tagged paragraph across the files."""
    out = []
    for f in files:
        txt = Path(f).read_text(encoding="utf-8-sig")
        marks = list(TAG.finditer(txt))
        for i, m in enumerate(marks):
            end = marks[i + 1].start() if i + 1 < len(marks) else len(txt)
            out.append((int(m.group(1)), m.group(2), txt[m.end():end].strip()))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--ledger")
    ap.add_argument("--source", help="work folder (for the length-vs-source check)")
    ap.add_argument("--voice", choices=["study", "story"], help="also check that the text sounds like a person talking (opt-in)")
    ap.add_argument("--talk", action="store_true",
                    help="check the talk-through (step 5): analogy callbacks allowed anywhere, length is judged against the script, not the source")
    ap.add_argument("--min-openers", type=int, default=5)
    ap.add_argument("--min-ngram", type=int, default=4)
    a = ap.parse_args()
    files: list[str] = []
    for f in a.files:
        files += sorted(glob.glob(f)) or [f]
    paras = parse(files)
    problems: list[str] = []
    notes: list[str] = []
    introduced: dict[str, tuple[int, str]] = {}
    reuse: Counter[str] = Counter()
    level_count: Counter[str] = Counter()

    src_words: dict[int, int] = {}
    if a.source:
        src_words = {p["id"]: len(p["text"].split())
                     for p in json.loads((Path(a.source) / "clean" / "paragraphs.json").read_text(encoding="utf-8"))}
    # time budget: the audio must be quicker to listen to than the text is to read.
    # (card targets: S 0.5-0.7, C 0.7-0.9, V up to 1.4; the lint only flags clear overshoots)
    LIMIT = {"S": 0.85, "C": 1.2, "V": 1.9}

    for pid, level, text in paras:
        level_count[level or "?"] += 1
        spoken_words = len(strip_marks(re.sub(r"^##.*$", "", text, flags=re.M)).split())   # a heading belongs to no paragraph
        sw = src_words.get(pid, 0)
        if not a.talk and sw >= 30 and level in LIMIT and spoken_words > LIMIT[level] * sw:
            problems.append(f"P{pid}: too long for a {level} paragraph: {spoken_words} spoken words vs {sw} in the source "
                            f"({spoken_words / sw:.2f}x, limit {LIMIT[level]}x). Compress: rewrite, do not copy")
        for s in re.split(r"(?<=[.!?])\s+", strip_marks(text)):
            if len(s.split()) > 35:
                problems.append(f"P{pid}: sentence of {len(s.split())} words is too long to follow by ear (limit 35): \"{s[:60]}...\"")
        marks = list(MARK.finditer(text))
        plus = [m for m in marks if m.group(1) == "+"]
        eq = [m for m in marks if m.group(1) == "="]
        if level is None:
            problems.append(f"P{pid}: no complexity level in the tag (use [P{pid}|S], |C or |V)")
        if not a.talk and level == "S" and marks:
            problems.append(f"P{pid}: simple idea but it has an analogy ({', '.join(m.group(2) for m in marks)}): just state it")
        if not a.talk and level == "C":
            if not marks:
                problems.append(f"P{pid}: complex idea needs ONE analogy after the idea (reuse one from the ledger if it fits)")
            if len(plus) + len(eq) > 1:
                problems.append(f"P{pid}: complex idea with more than one analogy")
            if marks:
                before = strip_marks(text[:marks[0].start()])
                if len(before.split()) < 8:
                    problems.append(f"P{pid}: complex idea must be stated BEFORE the analogy (only {len(before.split())} words precede it)")
        if not a.talk and level == "V":
            if not marks:
                problems.append(f"P{pid}: very complex idea needs an analogy")
            else:
                first = marks[0]
                if len(strip_marks(text[:first.start()]).split()) > 20:
                    problems.append(f"P{pid}: very complex idea: the analogy must come FIRST")
                if len(marks) < 2:
                    problems.append(f"P{pid}: very complex idea: recall the analogy ({{A=..}}) when explaining the idea")
        for m in plus:
            window = " ".join(re.split(r"(?<=[.!?])\s+", strip_marks(text[m.end():]))[:4])
            generic = {"people", "there", "their", "about", "would", "which", "these", "those", "where", "other", "being", "still", "think", "picture", "imagine"}
            words_of = lambda t: {w for w in re.findall(r"[a-z]{5,}", t.lower()) if w not in generic}
            shared = words_of(window) & words_of(strip_marks(text[:m.start()]))   # the analogy talks about the idea's own terms
            if not MAPPING.search(window) and len(shared) < 2 and not any(e.start() > m.start() for e in eq):
                problems.append(f"P{pid}: analogy '{m.group(2)}' is not tied back to the idea: add a sentence that says what maps to what "
                                f"(for example \"The fire is the headline case, and the smoke alarm is the quiet prevention work\")")
        for m in marks:
            aid = m.group(2)
            if m.group(1) == "+":
                if aid in introduced:
                    problems.append(f"P{pid}: analogy '{aid}' introduced again (already at P{introduced[aid][0]}): use {{A={aid}}}")
                else:
                    after = strip_marks(text[m.end():])
                    first_sent = re.split(r"(?<=[.!?])\s+", after)[0][:140]
                    introduced[aid] = (pid, first_sent)
            else:
                reuse[aid] += 1
                if aid not in introduced:
                    problems.append(f"P{pid}: reuses analogy '{aid}' that was never introduced")

    spoken = " ".join(strip_marks(t) for _, _, t in paras)
    sents = sentences("\n".join(t for _, _, t in paras))
    words = re.findall(r"[a-z']+", spoken.lower())
    openers = Counter(" ".join(re.findall(r"[A-Za-z']+", s)[:2]).lower() for s in sents)
    bad_open = [(o, c) for o, c in openers.most_common(30) if c >= a.min_openers and o]
    grams = Counter(" ".join(words[i:i + 5]) for i in range(len(words) - 4))
    bad_gram = [(g, c) for g, c in grams.most_common(40) if c >= a.min_ngram]
    low = spoken.lower()
    tics = [(t.strip(), low.count(t)) for t in TICS if low.count(t)]

    print(f"{len(files)} files, {len(paras)} paragraphs "
          f"(S {level_count['S']}, C {level_count['C']}, V {level_count['V']}, untagged {level_count['?']}), "
          f"{len(sents)} sentences, {len(words)} spoken words")
    n_plus, n_eq = len(introduced), sum(reuse.values())
    print(f"analogies introduced: {n_plus}; reused: {n_eq}"
          + (f"  ({100 * n_eq / (n_plus + n_eq):.0f}% of analogy uses are reuse)" if n_plus + n_eq else ""))
    if a.source:
        ids = {p for p, _, _ in paras}
        sw = sum(src_words.get(i, 0) for i in ids)
        if sw:
            ratio = len(words) / sw
            print(f"spoken/source words: {len(words)}/{sw} = {ratio:.2f}x")
            if ratio > 0.9 and not a.talk:
                problems.append(f"whole script is {ratio:.2f}x the source (limit 0.9x). Listening at ~170 wpm vs reading at ~240 wpm, "
                                "anything over about 0.7x is slower than reading; compress the simple paragraphs")
    if a.voice:
        vm, vbad = voice_check(" ".join(strip_marks(re.sub(r"^##.*$", "", t, flags=re.M)) for _, _, t in paras), a.voice)
        print("voice per 100 words: " + ", ".join(f"{k} {v:.1f}" for k, v in vm.items()))
        problems += [f"VOICE {x}" for x in vbad]
        # a question the listener cannot see on a page must be answered or framed: ending on a bare question is confusing in audio
        for pid, _lv, text in paras:
            body = strip_marks(re.sub(r"^##.*$", "", text, flags=re.M))
            last = [x for x in re.split(r"(?<=[.!?])\s+", body.strip()) if x.strip()]
            if last and last[-1].rstrip().endswith("?"):
                problems.append(f"P{pid}: VOICE ends on a question with no answer. Answer it, or introduce it as one the book leaves open "
                                f"and say that it is left open")
    for pr in problems:
        print("RULE ", pr)
    if bad_open:
        print("OPENERS used often: " + ", ".join(f"'{o}' x{c}" for o, c in bad_open[:8]))
    if bad_gram:
        print("PHRASES repeated:   " + ", ".join(f"'{g}' x{c}" for g, c in bad_gram[:6]))
    if tics:
        print("TEMPLATE PHRASES:   " + ", ".join(f"'{t}' x{c}" for t, c in tics))
    if a.ledger:
        lines = ["# Analogy ledger (reuse these; do not invent a new analogy when one of these fits)\n"]
        for aid, (pid, sent) in introduced.items():
            lines.append(f"- {aid} (P{pid}, reused {reuse[aid]}x): {sent}")
        Path(a.ledger).write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"ledger written: {a.ledger} ({len(introduced)} analogies)")
    if not problems:
        print("OK: analogy rules respected.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
