#!/usr/bin/env python3
"""Find in sources: 1-4 documents and one question -> every paragraph judged YES / PARTLY / NO by meaning (the AI chat does
the reading), then the key points of the YES paragraphs with where each came from. Design: design-find-mode.md.
No LLM here: this tool writes the prompt and checks the chat's answer with code.

    python tools/run_pipeline.py import-multi A.pdf [B C D] --work FOLDER --find     (1-4 files -> docs/D1..D4)
    python tools/find.py prompt FOLDER --question "male loneliness" [--language he|ar|en]   -> find/prompt.md
    (paste find/prompt.md into a new AI chat; save its answer as find/answer.txt)
    python tools/find.py check FOLDER [--file find/answer.txt]

The answer (skills/find-in-sources.md):
    [VERDICTS]
    [D1-P1-P6] NO
    [D1-P7] YES: what it says about the question | "a word-for-word quote"
    [D1-P8] PARTLY: why only partly | "a quote"
    [POINTS]
    - a key point [src: D1-P7, D2-P3]
    [ANSWER]
    2-4 sentences.

The check: every paragraph of every document has exactly one verdict (the completeness promise), every quote is word for
word in its paragraph, every point cites YES / PARTLY paragraphs only, every YES paragraph is in some point, and a number in a
point is in the paragraphs it cites.
"""
from __future__ import annotations

import argparse
import importlib.util
import re
import sys
import unicodedata
from pathlib import Path

HERE = Path(__file__).parent
ROOT = HERE.parent


def _load(name: str):
    spec = importlib.util.spec_from_file_location(f"find_{name}", HERE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


M = _load("multi")
F = M.F

SKILL = ROOT / "skills" / "find-in-sources.md"
LANGUAGE_NAME = {"he": "Hebrew", "ar": "Arabic", "en": "English"}
VERDICTS = ("YES", "PARTLY", "NO")
QUOTE_MAX_WORDS = 40          # the skill asks for about 30
DESC_MAX_WORDS = 50           # the skill asks for at most 40
BROAD_SHARE = 0.6             # more than this share of the paragraphs YES or PARTLY: the question is too wide, or YES too loose
BROAD_MIN_PARAGRAPHS = 10
MAX_QUESTION_CHARS = 500

HEAD = re.compile(r"^[\s*#>]*\[(VERDICTS|POINTS|ANSWER)\][\s*]*$", re.I)
VERDICT = re.compile(r"^[\s*\-•]*\[D(\d+)-P(\d+)(?:\s*(?:-|–|\.\.)\s*P?(\d+))?\][\s*]*(YES|PARTLY|NO)\b[\s*]*:?\s*(.*)$", re.I)
POINT = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+(.*)$")
SRC = re.compile(r"\[src:\s*([^\]]*)\]", re.I)
SRC_ID = re.compile(r"(?:D(\d+)\s*-\s*)?P(\d+)(?:\s*(?:-|–|\.\.)\s*P?(\d+))?")
QUOTE_EDGES = "\"'“”„«»‘’`״׳ "
NIQQUD = re.compile(r"[֑-ׇ]")
WORD = re.compile(r"\w+", re.UNICODE)
NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
FENCE = re.compile(r"^[ \t]*```.*$", re.M)


# ------------------------------------------------------------------------------------------------ the prompt
def skill_text() -> str:
    text = SKILL.read_text(encoding="utf-8")
    if text.startswith("---"):   # the frontmatter is for the skill list, not for the chat
        end = text.find("\n---", 3)
        text = text[end + 4:] if end > 0 else text
    return text.strip()


def build_prompt(work: Path, question: str, language: str = "he") -> str:
    """The text to paste into an AI chat: the question, the output language, the skill, then every document's paragraphs
    tagged [Dk-Pn] under their section headings."""
    meta = M.load_class(work)
    docs = M.load_docs(work, meta)
    name = LANGUAGE_NAME.get(language, "Hebrew")
    total = sum(len(d["ids"]) for d in docs)
    listing = "\n".join(f"- D{d['k']}: {d['name']} (paragraphs {M.compact(d['ids'])})" for d in docs)
    out = [
        "# Find in sources: everything these documents say about one question",
        "",
        "## THE QUESTION",
        question.strip(),
        "",
        f"## OUTPUT LANGUAGE: {name.upper()}",
        f"Write the descriptions, the points and the short answer in {name}, whatever language the documents are in. The "
        "quotes stay word for word in the document's own language. The section tags ([VERDICTS], [POINTS], [ANSWER]), the "
        "paragraph tags and the words YES, PARTLY and NO stay in English.",
        "",
        f"## THE DOCUMENTS ({len(docs)} document(s), {total} paragraphs: every one needs a verdict)",
        listing,
        "",
        "---",
        "",
        skill_text(),
        "",
        "---",
        "",
        "HOW TO ANSWER: on the very first line, a short name for these findings in " + name + ": at most 6 words, without "
        "the characters / \\ : * ? \" < > |, in exactly this form:",
        "TITLE: <the name>",
        "Then [VERDICTS], [POINTS] and [ANSWER] as above, and nothing else.",
        "",
        "---",
        "",
        "# THE DOCUMENTS",
    ]
    for d in docs:
        out += ["", f"# D{d['k']}: {d['name']}"] + M.source_md(d)
    out += ["", "---", "",
            f"REMINDER: a verdict for every paragraph above ({total} in all), quotes word for word, everything else in {name}."]
    return "\n".join(out) + "\n"


# ------------------------------------------------------------------------------------------------ the answer
def strip_quote(q: str) -> str:
    return q.strip().strip(QUOTE_EDGES).strip()


def parse_ids(mark: str) -> list[tuple[int, int]]:
    """"D1-P7, P9, D2-P3-P5" -> [(1, 7), (1, 9), (2, 3), (2, 4), (2, 5)]: a bare Pn belongs to the document before it."""
    out, doc = [], None
    for m in SRC_ID.finditer(mark):
        if m.group(1):
            doc = int(m.group(1))
        if doc is None:
            continue
        a = int(m.group(2))
        b = int(m.group(3)) if m.group(3) else a
        out += [(doc, i) for i in range(a, (b if b >= a else a) + 1)][:300]
    return out


def parse_answer(text: str) -> dict:
    """The chat's answer -> {"verdicts": [...], "points": [...], "answer": str, "bad": [lines not understood], "heads": set}.
    A verdict: {"doc", "ids", "verdict", "desc", "quote", "line"}. A point: {"text", "ids", "line", "none"}."""
    text = FENCE.sub("", text)
    out = {"verdicts": [], "points": [], "answer": "", "bad": [], "heads": set()}
    section, answer = None, []
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        h = HEAD.match(line)
        if h:
            section = h.group(1).upper()
            out["heads"].add(section)
            continue
        if section is None:
            if re.match(r"^\s*(?:\*\*)?\s*TITLE\s*[:：]", line, re.I):
                continue
            out["bad"].append((n, line))
        elif section == "VERDICTS":
            v = VERDICT.match(line)
            if not v:
                if not line.startswith("#"):
                    out["bad"].append((n, line))
                continue
            k, a = int(v.group(1)), int(v.group(2))
            b = int(v.group(3)) if v.group(3) else a
            rest = v.group(5).strip()
            desc, quote = rest, ""
            if "|" in rest:
                desc, quote = rest.rsplit("|", 1)
            out["verdicts"].append({"doc": k, "ids": list(range(a, (b if b >= a else a) + 1)), "verdict": v.group(4).upper(),
                                    "desc": desc.strip().rstrip(":").strip(), "quote": strip_quote(quote), "line": n})
        elif section == "POINTS":
            p = POINT.match(raw)
            if p:
                body = p.group(1).strip()
                out["points"].append({"text": body, "line": n, "none": body.strip(" .*").upper() == "NONE"})
            elif out["points"]:   # a point that goes on over a second line
                out["points"][-1]["text"] += " " + line
            elif not line.startswith("#"):
                out["bad"].append((n, line))
        else:
            answer.append(line)
    for p in out["points"]:
        p["ids"] = [i for mk in SRC.findall(p["text"]) for i in parse_ids(mk)]
        p["marked"] = bool(SRC.search(p["text"]))
        p["plain"] = SRC.sub("", p["text"]).strip()
    out["answer"] = " ".join(answer).strip()
    return out


# ------------------------------------------------------------------------------------------------ the check
def words(s: str) -> list[str]:
    """The words of a text for a word-for-word match: Unicode-normalised, no niqqud, lower case, punctuation ignored."""
    s = NIQQUD.sub("", unicodedata.normalize("NFKC", s)).casefold()
    return WORD.findall(s)


# Hebrew and Arabic join one-letter words to the next word (שאין, ובבית, والبيت): a quote that starts inside such a word
# leaves them off, so the first word of a quote (or of a piece after "...") may lack up to 3 of them.
PREFIX = re.compile(r"[ושהבכלמ]{1,3}|(?:[وفبكل]{0,2}ال|[وفبكل]{1,2})")


def contains(hay: list[str], needle: list[str]) -> int:
    """Where NEEDLE starts in HAY as a run of words, or -1. Its first word may lack a joined prefix (PREFIX)."""
    if not needle:
        return 0
    n, first = len(needle), needle[0]
    for i in range(len(hay) - n + 1):
        h = hay[i]
        if hay[i + 1:i + n] == needle[1:] and (h == first or (h.endswith(first) and PREFIX.fullmatch(h[:-len(first)]))):
            return i
    return -1


def quote_found(quote: str, paragraphs: list[str]) -> bool:
    """The quote is word for word in one of the paragraphs; "..." may leave words out (each piece found, in order)."""
    pieces = [words(x) for x in re.split(r"\.{3}|…", quote)]
    pieces = [p for p in pieces if p]
    if not pieces:
        return False
    for text in paragraphs:
        hay, at, ok = words(text), 0, True
        for p in pieces:
            i = contains(hay[at:], p)
            if i < 0:
                ok = False
                break
            at += i + len(p)
        if ok:
            return True
    return False


DOC_REF = re.compile(r"\bD\d+(?:-P\d+(?:\s*(?:-|–|\.\.)\s*P?\d+)?)?\b|\bP\d+\b")


def numbers(s: str) -> set[str]:
    """The numbers in a text, without the document and paragraph tags ("D2", "D1-P7"): those are not facts."""
    return {x.replace(",", "") for x in NUMBER.findall(DOC_REF.sub(" ", s))}


def short(s: str, n: int = 70) -> str:
    s = " ".join(s.split())
    return s if len(s) <= n else s[:n - 1] + "…"


def check(work: Path, file: Path | None = None) -> int:
    """Print the findings (ERROR: must fix, WARN: should fix) in the format the app reads; 1 when something must be fixed."""
    meta = M.load_class(work)
    docs = M.load_docs(work, meta)
    f = file or work / "find" / "answer.txt"
    if not f.is_file():
        print(f"ERROR no answer yet: save the chat's answer as {f}")
        return 1
    a = parse_answer(f.read_text(encoding="utf-8-sig"))
    errors, warns = [], []
    for need in ("VERDICTS", "POINTS", "ANSWER"):
        if need not in a["heads"]:
            errors.append(f"the [{need}] section is missing: write the answer in the agreed format ([VERDICTS], [POINTS], [ANSWER])")
    for n, line in a["bad"][:8]:
        errors.append(f"line {n} is not in the agreed format: \"{short(line, 60)}\"")
    if len(a["bad"]) > 8:
        errors.append(f"{len(a['bad']) - 8} more lines are not in the agreed format")

    # every paragraph exactly once
    given: dict[tuple[int, int], dict] = {}
    twice: dict[int, set[int]] = {}
    for v in a["verdicts"]:
        k = v["doc"]
        if not 1 <= k <= len(docs):
            errors.append(f"[D{k}-P{v['ids'][0]}] names a document that does not exist (D1-D{len(docs)})")
            continue
        d = docs[k - 1]
        ends = v["ids"] if len(v["ids"]) == 1 else [v["ids"][0], v["ids"][-1]]   # a run may span ids the text skips
        out = [i for i in ends if i not in d["pars"]]
        if out:
            errors.append(f"D{k}: verdicts for paragraphs that do not exist: {M.compact(out)}")
        for i in v["ids"]:
            if i not in d["pars"]:
                continue
            if (k, i) in given and given[(k, i)]["verdict"] != v["verdict"]:
                twice.setdefault(k, set()).add(i)
            given[(k, i)] = v
    for k, ids in sorted(twice.items()):
        errors.append(f"D{k}: {M.compact(sorted(ids))} got two different verdicts: give each paragraph one")
    for d in docs:
        miss = [i for i in d["ids"] if (d["k"], i) not in given]
        if miss:
            errors.append(f"D{d['k']} ({d['name']}): no verdict for {M.compact(miss)} ({len(miss)} paragraph(s)): give every "
                          "paragraph a verdict (YES, PARTLY or NO)")

    # the YES and PARTLY lines: a description and a word-for-word quote
    for v in a["verdicts"]:
        if v["verdict"] == "NO" or not 1 <= v["doc"] <= len(docs):
            continue
        d = docs[v["doc"] - 1]
        tag = f"[D{v['doc']}-{M.compact(v['ids']).replace(', ', ',')}]"
        texts = [d["pars"][i]["text"] for i in v["ids"] if i in d["pars"]]
        if not v["quote"]:
            errors.append(f"{tag} {v['verdict']} has no quote: end the line with | \"a word-for-word quote from the paragraph\"")
        elif texts and not quote_found(v["quote"], texts):
            errors.append(f"{tag}: the quote is not word for word in the paragraph: \"{short(v['quote'])}\". Copy it exactly, "
                          "in the paragraph's own language")
        elif len(v["quote"].split()) > QUOTE_MAX_WORDS:
            warns.append(f"{tag}: the quote has {len(v['quote'].split())} words: keep it to the sentence that answers the question")
        if not v["desc"]:
            warns.append(f"{tag} {v['verdict']} has no description: say in a few words what it says about the question")
        elif len(v["desc"].split()) > DESC_MAX_WORDS:
            warns.append(f"{tag}: the description has {len(v['desc'].split())} words (at most 40)")

    # the points: cite YES / PARTLY paragraphs only; every YES is in a point; numbers only from what they cite
    yes = {key for key, v in given.items() if v["verdict"] == "YES"}
    found = {key for key, v in given.items() if v["verdict"] in ("YES", "PARTLY")}
    cited: set[tuple[int, int]] = set()
    real = [p for p in a["points"] if not p["none"]]
    if any(p["none"] for p in a["points"]) and found:
        errors.append("[POINTS] says NONE, but some paragraphs are YES or PARTLY: write the points about them")
    if "POINTS" in a["heads"] and not a["points"]:
        errors.append("[POINTS] is empty: write the key points, or `- NONE` when no paragraph is YES or PARTLY")
    for n, p in enumerate(real, 1):
        where = f"point {n} (\"{short(p['plain'], 40)}\")"
        if not p["marked"]:
            errors.append(f"{where} has no [src: ...] mark: end it with the paragraphs it comes from, e.g. [src: D1-P7, D2-P3]")
            continue
        if not p["ids"]:
            errors.append(f"{where} has a [src: ] mark with no paragraph")
            continue
        bad = [(k, i) for k, i in p["ids"] if (k, i) not in found]
        if bad:
            errors.append(f"{where} cites " + ", ".join(f"D{k}-P{i}" for k, i in bad[:6])
                          + (" ..." if len(bad) > 6 else "") + ", not marked YES or PARTLY: cite only the paragraphs it comes from, "
                          "or change their verdict")
        cited |= set(p["ids"])
        texts = " ".join(docs[k - 1]["pars"][i]["text"] for k, i in p["ids"] if 1 <= k <= len(docs) and i in docs[k - 1]["pars"])
        new = sorted(numbers(p["plain"]) - numbers(texts))
        if new and texts:
            warns.append(f"{where}: the number(s) {', '.join(new)} are not in the paragraphs it cites")
    left = sorted(yes - cited)
    if left:
        by_doc: dict[int, list[int]] = {}
        for k, i in left:
            by_doc.setdefault(k, []).append(i)
        errors.append("YES paragraphs that no point uses: " + "; ".join(f"D{k}-{M.compact(ids)}" for k, ids in sorted(by_doc.items()))
                      + ". Every YES paragraph belongs in at least one point (or is only PARTLY)")
    if "ANSWER" in a["heads"] and not a["answer"]:
        errors.append("[ANSWER] is empty: write 2-4 sentences that answer the question across the documents")
    if a["answer"]:
        all_found = " ".join(docs[k - 1]["pars"][i]["text"] for k, i in found)
        new = sorted(numbers(a["answer"]) - numbers(all_found))
        if new:
            warns.append(f"[ANSWER]: the number(s) {', '.join(new)} are not in any YES or PARTLY paragraph")
    total = sum(len(d["ids"]) for d in docs)
    if total >= BROAD_MIN_PARAGRAPHS and len(found) > BROAD_SHARE * total:
        warns.append(f"{len(found)} of {total} paragraphs are YES or PARTLY: is every one really about the question? Mark "
                     "a paragraph YES only when it says something about the question itself, and PARTLY only when it points to "
                     "the question's own part; one about the wider subject only is NO")

    for x in errors:
        print("ERROR", x)
    for x in warns:
        print("WARN", x)
    print()
    for d in docs:
        n = {v: sum(1 for i in d["ids"] if (d["k"], i) in given and given[(d["k"], i)]["verdict"] == v) for v in VERDICTS}
        print(f"D{d['k']} {d['name']}: {n['YES']} YES, {n['PARTLY']} PARTLY, {n['NO']} NO of {len(d['ids'])} paragraphs")
    print(f"{len(real)} point(s)" + (", no paragraph is about the question" if not found and not errors else ""))
    if not errors:
        print("OK: every paragraph has a verdict and every finding is backed by its paragraphs.")
    return 1 if errors else 0


# ------------------------------------------------------------------------------------------------ CLI
def main() -> None:
    for stream in (sys.stdout, sys.stderr):      # Hebrew quotes and names on a Windows console (cp1252)
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    ap =argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prompt", help="the prompt for the AI chat -> FOLDER/find/prompt.md")
    p.add_argument("work")
    p.add_argument("--question", required=True, help="what to find (any language), e.g. \"male loneliness\"")
    p.add_argument("--language", default="he", choices=sorted(LANGUAGE_NAME), help="the language of the findings (default he)")
    c = sub.add_parser("check", help="check the chat's answer (FOLDER/find/answer.txt)")
    c.add_argument("work")
    c.add_argument("--file", help="check this file instead of find/answer.txt")
    a = ap.parse_args()
    work = Path(a.work)
    if a.cmd == "prompt":
        q = " ".join(a.question.split())
        if not q:
            sys.exit("the question is empty")
        if len(q) > MAX_QUESTION_CHARS:
            sys.exit(f"the question has {len(q)} characters (at most {MAX_QUESTION_CHARS})")
        out = work / "find" / "prompt.md"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(build_prompt(work, q, a.language), encoding="utf-8")
        (work / "find" / "question.txt").write_text(q + "\n", encoding="utf-8")
        print(f"wrote {out} ({out.stat().st_size:,} bytes). Paste it into a new AI chat; save the answer as "
              f"{work / 'find' / 'answer.txt'}, then: python tools/find.py check {work}")
        return
    sys.exit(check(work, Path(a.file) if a.file else None))


if __name__ == "__main__":
    main()
