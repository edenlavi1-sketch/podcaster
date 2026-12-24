#!/usr/bin/env python3
"""Multi-source mode: 2-7 documents for one class -> one two-host dialogue that covers every idea of every document, plus a
connecting talk. Design: design-multi-source.md. No LLM here; the AI chat writes the files this tool checks.

    python tools/run_pipeline.py import-multi A.pdf B.docx [C D] --work CLASS [--name "Cohen" --name "Strier"] [--topic "..."]
    python tools/run_pipeline.py prompt-multi --work CLASS            (the ideas prompt first, then the dialogue prompt)
    python tools/multi.py check CLASS [--stage ideas|dialogue]       (default: dialogue when it exists, else ideas)
    python tools/run_pipeline.py dialogue --work CLASS                (Gemini audio, as for one source)

Class folder:
  multi.json                 the documents in order (D1..D7: name, file, hash), the optional topic
  docs/D1/ ...               one normal work folder per document (clean/paragraphs.json, flow/batches.json, flow/batch_NN.source.md)
  ideas/*.txt                the ideas answer of the AI chat: step-2 records tagged [D1-P7|C] (any number of files)
  docs/D1/flow/ideas_NN.txt  written from ideas/*.txt by `check --stage ideas` (the step-2 format, checked by flow.py check-ideas)
  dialogue/dialogue_he.txt   the combined dialogue (dialogue.txt in English):
        # names: D1=כהן; D2=שטרייר      how the dialogue says each document's name (for the attribution checks; optional)
        [T0]                          the opening: the documents, the topic, which host carries which
        [T1: D1-P1-P3 D2-P5]          a theme section and the ideas (paragraphs) it covers; numbers, names and quotes only from these
        A: ...  /  B: ...             turns, as in step 7
        [CONNECT]                     the connecting talk (whole sources; not counted in the length)
        [KEYS]                        optional closing key points (whole sources)
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).parent


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


F = _load("flow")
RD = F.RD

MIN_DOCS, MAX_DOCS = 2, 7          # up to 7 (the app warns before the 4th file and past the 5th); test runs with 2
TARGET_SHARE = 0.50                # the author, 2026-12-20: "keep it at 50%" of the documents' combined words
CONNECT_MIN_WORDS, CONNECT_MAX_WORDS = 300, 600    # the connecting talk, about 2-3 min; not counted in the length
IDEAS_ONE_PROMPT_WORDS = 15000     # up to this many source words, all documents share one ideas prompt; above it, one per document
IDEA_OVERLAP = 0.2                 # an idea whose content words barely show in its section (same language only): WARN
CONNECT = "CONNECT"

TAG_T = re.compile(r"^\[T(\d+)(?::\s*([^\]]*))?\]\s*$")
TAG_CONNECT = re.compile(r"^\[CONNECT\]\s*$")
TAG_KEYS = re.compile(r"^\[KEYS\]\s*$")
NAMES_LINE = re.compile(r"^#\s*names\s*:\s*(.*)$", re.I)
ID_TOKEN = re.compile(r"D(\d+)-P(\d+)(?:\s*(?:-|–|\.\.)\s*P?(\d+))?")
IDEA_TAG = re.compile(r"^\[D(\d+)-P(\d+)\|([SCV])\]")
HE_PREFIXES = "ושכלבמה"


# ------------------------------------------------------------------------------------------------ class folder
def doc_id(k: int) -> str:
    return f"D{k}"


def load_class(work: Path) -> dict:
    f = work / "multi.json"
    if not f.exists():
        sys.exit(f"no multi.json in {work}: run `run_pipeline.py import-multi` first")
    return json.loads(f.read_text(encoding="utf-8"))


def save_class(work: Path, meta: dict) -> None:
    (work / "multi.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False), encoding="utf-8")


def doc_work(work: Path, k: int) -> Path:
    return work / "docs" / doc_id(k)


def hosts_for(n_docs: int) -> dict[str, list[int]]:
    """Which documents each host represents: A carries D1, D3, D5, D7; B carries D2, D4, D6."""
    return {"A": [k for k in range(1, n_docs + 1) if k % 2 == 1], "B": [k for k in range(1, n_docs + 1) if k % 2 == 0]}


class DocPid(int):
    """A paragraph id that is unique across the documents (k * 100000 + p) and prints as "7 (D1)", so the shared dialogue
    checks, which write "P{pid}", name it as "P7 (D1)"."""
    def __new__(cls, k: int, p: int):
        obj = super().__new__(cls, k * 100000 + p)
        obj.k, obj.p = k, p
        return obj

    def __str__(self) -> str:
        return f"{self.p} ({doc_id(self.k)})"

    __repr__ = __str__

    def __format__(self, spec: str) -> str:
        return format(str(self), spec)


def load_docs(work: Path, meta: dict) -> list[dict]:
    """Per document: k, name, paragraphs {id: paragraph}, batches, the ids in reading order, words."""
    out = []
    for k, d in enumerate(meta["docs"], 1):
        w = doc_work(work, k)
        pars = {p["id"]: p for p in F.load_paragraphs(w)}
        batches = F.load_batches(w)
        ids = [i for b in batches for i in b["ids"] if i in pars]
        out.append({"k": k, "name": d["name"], "work": w, "pars": pars, "batches": batches, "ids": ids,
                    "words": sum(F.words_of(pars[i]["text"]) for i in ids)})
    return out


def compact(ids: list[int]) -> str:
    """[1, 2, 3, 7] -> "P1-P3, P7"."""
    out, run = [], []
    for i in sorted(ids):
        if run and i == run[-1] + 1:
            run.append(i)
        else:
            if run:
                out.append(f"P{run[0]}" if len(run) == 1 else f"P{run[0]}-P{run[-1]}")
            run = [i]
    if run:
        out.append(f"P{run[0]}" if len(run) == 1 else f"P{run[0]}-P{run[-1]}")
    return ", ".join(out)


# ------------------------------------------------------------------------------------------------ ideas
def doc_ideas(d: dict) -> dict[int, dict]:
    """The step-2 records of a document (docs/Dk/flow/ideas_NN.txt), by paragraph id."""
    recs: dict[int, dict] = {}
    for f in sorted((d["work"] / "flow").glob("ideas_*.txt")):
        recs.update(F.parse_ideas(f))
    return recs


def ideas_missing(d: dict) -> list[int]:
    """Batches of a document that have no ideas file yet."""
    return [b["batch"] for b in d["batches"] if not (d["work"] / "flow" / f"ideas_{b['batch']:02d}.txt").exists()]


def split_ideas(work: Path, docs: list[dict]) -> tuple[dict[int, int], list[str]]:
    """ideas/*.txt (records [Dk-Pn|L] and their indented lines) -> docs/Dk/flow/ideas_NN.txt, one file per batch, in
    source order. -> ({k: records written}, errors). A document with no records in ideas/ keeps the files it has (reused)."""
    by_doc: dict[int, dict[int, list[str]]] = {}
    bad: list[str] = []
    cur = None
    for f in sorted((work / "ideas").glob("*.txt")):
        for raw in f.read_text(encoding="utf-8-sig").splitlines():
            m = IDEA_TAG.match(raw.strip())
            if m:
                k, p = int(m.group(1)), int(m.group(2))
                if not 1 <= k <= len(docs):
                    bad.append(f"{f.name}: [D{k}-P{p}] names a document that does not exist (D1-D{len(docs)})")
                    cur = None
                    continue
                cur = (k, p)
                by_doc.setdefault(k, {})[p] = [f"[P{p}|{m.group(3)}]" + raw.strip()[m.end():]]
            elif cur and raw.strip() and not raw.lstrip().startswith("#"):
                by_doc[cur[0]][cur[1]].append(raw.rstrip())
    written = {}
    for k, recs in by_doc.items():
        d = docs[k - 1]
        where = {i: b["batch"] for b in d["batches"] for i in b["ids"]}
        out = [p for p in recs if p not in where]
        if out:
            bad.append(f"D{k}: records for paragraphs that do not exist: {compact(out)}")
        for b in d["batches"]:
            lines = [ln for p in b["ids"] if p in recs for ln in recs[p]]
            if lines:
                (d["work"] / "flow" / f"ideas_{b['batch']:02d}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
        written[k] = sum(1 for p in recs if p in where)
    return written, bad


def check_ideas(work: Path) -> int:
    meta = load_class(work)
    docs = load_docs(work, meta)
    written, bad = split_ideas(work, docs)
    rc = 1 if bad else 0
    for x in bad:
        print("ERROR", x)
    for d in docs:
        print(f"\n== {doc_id(d['k'])} {d['name']}: " + (f"{written[d['k']]} records from ideas/" if d["k"] in written
                                                         else "no records in ideas/; using its own flow/ideas_NN.txt"))
        miss = ideas_missing(d)
        if miss:
            print(f"ERROR {doc_id(d['k'])}: no ideas for batch(es) {miss}")
            rc = 1
        for b in d["batches"]:
            if b["batch"] in miss:
                continue
            rc |= F.cmd_check_ideas(argparse.Namespace(n=b["batch"]), d["work"]) or 0
    if not rc:
        print("\nOK: every document has checked ideas. Next: `run_pipeline.py prompt-multi --work ...` for the dialogue prompt.")
    return rc


# ------------------------------------------------------------------------------------------------ prompts
def source_md(d: dict) -> list[str]:
    """A document's paragraphs as [Dk-Pn] lines under its section headings."""
    out, last = [], None
    for i in d["ids"]:
        p = d["pars"][i]
        if p.get("section") != last:
            out += ["", f"### {p.get('section')}"]
            last = p.get("section")
        out += ["", f"[{doc_id(d['k'])}-P{i}] {p['text']}"]
    return out


def ideas_prompt(work: Path, docs: list[dict], step2: str) -> list[tuple[Path, str]]:
    """The step-2 prompt for the documents that still lack ideas: one file for all of them while they are short together,
    else one file per document. -> [(prompt file, text)]."""
    todo = [d for d in docs if ideas_missing(d)]
    if not todo:
        return []
    groups = [todo] if sum(d["words"] for d in todo) <= IDEAS_ONE_PROMPT_WORDS else [[d] for d in todo]
    out = []
    for g in groups:
        names = ", ".join(f"{doc_id(d['k'])} ({d['name']})" for d in g)
        answer = "ideas/ideas.txt" if len(groups) == 1 else f"ideas/{doc_id(g[0]['k'])}.txt"
        head = [
            f"# Ideas per paragraph for `{work.name}`: {names}",
            "",
            f"Follow the step-2 prompt below for every paragraph of {'each document' if len(g) > 1 else 'the document'}, with "
            "these changes for the multi-source mode:",
            "- Tag each record with its document: `[D1-P12|C]`, not `[P12|C]`. Keep the documents apart and each in source order.",
            "- Write the ideas in the source's own language (the facts and key phrases are checked against it).",
            f"- Answer with ONE file, `{answer}`, holding every record; a `# D1` comment line before each document is fine.",
            "- The `facts:` numbers refer to the numbered candidates under each paragraph below.",
            "",
            "---",
            "",
            step2.strip(),
            "",
            "---",
            "",
            "# THE SOURCES",
        ]
        body = []
        for d in g:
            body += ["", f"# {doc_id(d['k'])}: {d['name']}"]
            for b in d["batches"]:
                f = d["work"] / "flow" / f"batch_{b['batch']:02d}.source.md"
                text = f.read_text(encoding="utf-8") if f.exists() else ""
                text = re.sub(r"^\[P(\d+)\]", lambda m: f"[{doc_id(d['k'])}-P{m.group(1)}]", text, flags=re.M)
                body += ["", text.strip()]
        fname = work / "dialogue" / ("ideas_prompt.md" if len(groups) == 1 else f"ideas_prompt_{doc_id(g[0]['k'])}.md")
        out.append((fname, "\n".join(head + body) + "\n"))
    return out


def ideas_block(d: dict) -> list[str]:
    """A document's ideas as the writer reads them: [Dk-Pn|L] idea, with its kept facts' key phrases and terms."""
    recs = doc_ideas(d)
    out = [f"## {doc_id(d['k'])}: {d['name']}"]
    for i in d["ids"]:
        r = recs.get(i)
        if not r:
            out.append(f"[{doc_id(d['k'])}-P{i}] (no idea record: read the paragraph)")
            continue
        out.append(f"[{doc_id(d['k'])}-P{i}|{r['level']}] {r['idea']}")
        if r["key"]:
            out.append("  key: " + "; ".join(f'"{x}"' for x in r["key"]))
        if r["terms"]:
            out.append("  terms: " + "; ".join(f"{t}={g}" for t, g in r["terms"].items()))
    return out


def dialogue_prompt(work: Path, meta: dict, docs: list[dict], language: str, multi_text: str, step7: str) -> str:
    """The text to paste into an AI chat for the combined dialogue: the documents and their hosts, the topic, the length,
    the multi-source prompt, the step-7 rules, then every document's ideas and source."""
    total = sum(d["words"] for d in docs)
    lo, hi, _, _ = F.dialogue_bounds(total)
    hosts = hosts_for(len(docs))
    out_name = F.DIALOGUE_FILE[language]
    rows = [f"| {doc_id(d['k'])} | {d['name']} | {'A' if d['k'] in hosts['A'] else 'B'} | {d['words']:,} | "
            f"{compact(d['ids'])} |" for d in docs]
    topic = meta.get("topic")
    top, end = F.language_lines(language, " ".join(t for d in docs for t in source_md(d)))
    multi_text, step7 = F.prompt_view(multi_text, language), F.prompt_view(step7, language)
    head = [
        f"# Write the combined two-host dialogue for `{work.name}` ({len(docs)} documents)",
        "",
        *top,
        f"Write `dialogue/{out_name}` by the MULTI-SOURCE DIALOGUE prompt below. It builds on the step-7 prompt that follows it "
        "(conversation, critical reader, analogies, controversy meter, writing for Gemini"
        f"{f', {F.LANGUAGE_NAME[language]} dialogue' if language != 'en' else ''}); where the two differ, the multi-source "
        "prompt wins. "
        "Write from the ideas and the sources at the end of this file. Answer with the dialogue file only.",
        "",
        "## The documents",
        "| Doc | Name | Host | Source words | Paragraphs |",
        "|---|---|---|---|---|",
        *rows,
        "",
        f"Host A represents {', '.join(doc_id(k) for k in hosts['A'])}; host B represents "
        f"{', '.join(doc_id(k) for k in hosts['B'])}.",
        f"Class topic (from the user; a steer for the connection, not a source of facts): {topic}" if topic else
        "No class topic was given: find the connection in the texts themselves.",
        "",
        "## Length (`multi.py check` counts the same)",
        f"Sources together: {total:,} words. The dialogue without [CONNECT]: about {round(TARGET_SHARE * total, -1):,.0f} words "
        f"(allowed {round(F.DIALOGUE_MIN_SHARE * total):,}-{round(F.DIALOGUE_MAX_SHARE * total):,} words, about {lo:g}-{hi:g} min "
        f"at {F.WORDS_PER_MIN} words a minute). [CONNECT] on top: {CONNECT_MIN_WORDS}-{CONNECT_MAX_WORDS} words.",
        "Each document gets roughly its share of the words (its source words / all source words).",
        "",
        "---",
        "",
        multi_text.strip(),
        "",
        "---",
        "",
        "# STEP-7 RULES (the shared conversation rules; sections and input are as in the multi-source prompt above)",
        "",
        step7.strip(),
        "",
        "---",
        "",
        "# THE IDEAS (step 2, one record per paragraph; every id must be tagged in some [Tn: ...] section)",
    ]
    body = []
    for d in docs:
        body += [""] + ideas_block(d)
    body += ["", "---", "", "# THE SOURCES (numbers, names and quotes come from here; [Dk-Pn] = the ids of the tags)"]
    for d in docs:
        body += ["", f"## {doc_id(d['k'])}: {d['name']}"] + source_md(d)
    return "\n".join(head + body + end) + "\n"


# ------------------------------------------------------------------------------------------------ the dialogue file
def parse_multi(text: str) -> dict:
    """The combined dialogue -> {"turns": [(section, speaker, text)], "tags": {section: [(k, p)]}, "names": {k: [alias]},
    "connect": section id of [CONNECT] or None, "errors": [...]}. Theme sections are ints (T0 = 0), [CONNECT] gets the
    number after the last theme (so the shared checks see an int), [KEYS] is RD.KEYS."""
    turns, tags, names, errors = [], {}, {}, []
    sec = None
    order: list = []
    for no, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        m = NAMES_LINE.match(line)
        if m:
            for part in re.split(r"[;,]", m.group(1)):
                k, _, alias = part.partition("=")
                km = re.fullmatch(r"\s*D(\d+)\s*", k)
                if km and alias.strip():
                    names.setdefault(int(km.group(1)), []).append(alias.strip())
            continue
        if line.startswith("#"):
            continue
        m = TAG_T.match(line)
        if m:
            if sec in (CONNECT, RD.KEYS):
                errors.append(f"line {no}: {line} after [{sec}]; theme sections come first")
            n = int(m.group(1))
            if n in tags:
                errors.append(f"line {no}: a second [T{n}] section")
            elif order and isinstance(order[-1], int) and n <= order[-1]:
                errors.append(f"line {no}: [T{n}] after [T{order[-1]}]; number the themes in order")
            ids = []
            for t in ID_TOKEN.finditer(m.group(2) or ""):
                k, a, b = int(t.group(1)), int(t.group(2)), int(t.group(3)) if t.group(3) else None
                ids += [(k, p) for p in range(a, (b if b and b >= a else a) + 1)]
            rest = ID_TOKEN.sub("", m.group(2) or "").replace(",", " ").strip()
            if rest:
                errors.append(f"line {no}: [T{n}] tag has text that is not an id (D1-P4, D1-P4-P9): {rest[:40]}")
            if n and not ids:
                errors.append(f"line {no}: [T{n}] names no ideas; tag the paragraphs it covers, e.g. [T{n}: D1-P4-P6 D2-P10]")
            tags[n] = ids
            sec = n
            order.append(n)
            continue
        if TAG_CONNECT.match(line) or TAG_KEYS.match(line):
            new = CONNECT if TAG_CONNECT.match(line) else RD.KEYS
            if new in order:
                errors.append(f"line {no}: a second [{new}] section")
            if new == CONNECT and sec == RD.KEYS:
                errors.append(f"line {no}: [CONNECT] after [KEYS]; [KEYS] is the closing section")
            sec = new
            order.append(new)
            continue
        t = RD.TURN.match(line)
        if not t:
            errors.append(f"line {no}: not a tag ([Tn: ids], [CONNECT], [KEYS]), a '# names:' line or a turn 'A: ...': {line[:60]}")
            continue
        if sec is None:
            errors.append(f"line {no}: turn before the first [T0] tag")
            continue
        turns.append((sec, t.group(1), t.group(2).strip()))
    themes = [s for s in order if isinstance(s, int)]
    connect = (max(themes) + 1 if themes else 1) if CONNECT in order else None
    turns = [(connect if s == CONNECT else s, spk, t) for s, spk, t in turns]
    return {"turns": turns, "tags": tags, "names": names, "connect": connect, "errors": errors}


def render_text(parsed: dict) -> str:
    """The dialogue in the step-7 format the renderers read: [Tn] -> [Bn], [CONNECT] -> [B<next>], [KEYS] stays."""
    lines, last = [], object()
    for sec, spk, t in parsed["turns"]:
        if sec != last:
            lines.append("[KEYS]" if sec == RD.KEYS else f"[B{sec}]")
            last = sec
        lines.append(f"{spk}: {t}")
    return "\n".join(lines) + "\n"


def render_sections(labels: str, parsed: dict) -> str:
    """--sections T0,T1,CONNECT -> B0,B1,B<n> (the renderer's labels)."""
    out = []
    for x in (s.strip().upper() for s in labels.split(",") if s.strip()):
        if x == CONNECT and parsed["connect"] is not None:
            out.append(f"B{parsed['connect']}")
        else:
            out.append(re.sub(r"^T(\d+)$", r"B\1", x))
    return ",".join(out)


def write_render_copy(path: Path) -> tuple[Path, dict]:
    """dialogue_he.txt -> dialogue_he.render.txt (step-7 format) next to it; refuses a dialogue that does not parse."""
    parsed = parse_multi(path.read_text(encoding="utf-8-sig"))
    if parsed["errors"]:
        sys.exit(f"{path.name} does not parse:\n  " + "\n  ".join(parsed["errors"]) + f"\nrun `python tools/multi.py check {path.parent.parent}`")
    out = path.with_name(path.stem + ".render.txt")
    out.write_text(render_text(parsed), encoding="utf-8")
    return out, parsed


# ------------------------------------------------------------------------------------------------ dialogue checks
def name_pattern(aliases: list[str]) -> re.Pattern:
    """Any of a document's spoken names as whole words; a Hebrew name may carry one or two prefix letters (של כהן, וכהן)."""
    alts = []
    for a in sorted({x for x in aliases if x.strip()}, key=len, reverse=True):
        a = re.escape(a.strip())
        alts.append(f"(?:[{HE_PREFIXES}]{{0,2}}){a}" if F.HEBREW_LETTER.search(a) else a)
    return re.compile(r"(?<!\w)(?:" + "|".join(alts) + r")(?!\w)", re.I) if alts else re.compile(r"(?!x)x")


def named_docs(text: str, pats: dict[int, re.Pattern]) -> set[int]:
    return {k for k, p in pats.items() if p.search(text)}


def check_coverage(parsed: dict, docs: list[dict]) -> tuple[list[str], list[str]]:
    """Every paragraph (idea) of every document is tagged in some theme section; every tagged id exists."""
    bad, info = [], []
    tagged: dict[int, set[int]] = {}
    for sec, ids in parsed["tags"].items():
        for k, p in ids:
            if not 1 <= k <= len(docs) or p not in docs[k - 1]["pars"]:
                bad.append(f"T{sec}: D{k}-P{p} does not exist")
            else:
                tagged.setdefault(k, set()).add(p)
    for d in docs:
        miss = [i for i in d["ids"] if i not in tagged.get(d["k"], set())]
        if miss:
            bad.append(f"{doc_id(d['k'])} ({d['name']}): {len(miss)} idea(s) not covered by any [Tn] section: {compact(miss)}")
        info.append(f"{doc_id(d['k'])}: {len(d['ids']) - len(miss)} of {len(d['ids'])} ideas tagged")
    twice = sorted({(k, p) for s1, a in parsed["tags"].items() for s2, b in parsed["tags"].items() if s1 < s2 for k, p in set(a) & set(b)})
    if twice:
        info.append(f"{len(twice)} idea(s) tagged in more than one section (fine for a point that comes back): "
                    + ", ".join(f"D{k}-P{p}" for k, p in twice[:10]) + (" ..." if len(twice) > 10 else ""))
    return bad, info


def check_idea_presence(parsed: dict, docs: list[dict], heard: list) -> tuple[list[str], list[str]]:
    """WARN: a tagged idea whose content words barely show in its section (only when the ideas and the dialogue are in the
    same language; a Hebrew dialogue of English ideas can't be compared word by word)."""
    texts: dict = {}
    for sec, _, t in heard:
        texts[sec] = texts.get(sec, "") + " " + t
    recs = {d["k"]: doc_ideas(d) for d in docs}
    sample = " ".join(r["idea"] for rs in recs.values() for r in rs.values())
    if not sample:
        return [], ["idea presence not measured: no ideas files (docs/Dk/flow/ideas_NN.txt)"]
    if F.text_language(sample) != F.text_language(" ".join(texts.values())):
        return [], ["idea presence not measured: the ideas and the dialogue are in different languages"]
    weak = []
    for sec, ids in parsed["tags"].items():
        st = F.claim_stems(texts.get(sec, ""))
        for k, p in ids:
            r = recs.get(k, {}).get(p)
            if not r:
                continue
            idea = F.claim_stems(r["idea"])
            if idea and len(idea & st) / len(idea) < IDEA_OVERLAP:
                weak.append(f"T{sec} D{k}-P{p}: {' '.join(r['idea'].split()[:12])}")
    if not weak:
        return [], []
    return [f"{len(weak)} tagged idea(s) barely show in their section (tagged, but maybe not said):"
            + "".join(f"\n        {x}" for x in weak[:F.TURN_LIST_MAX])
            + (f"\n        ... and {len(weak) - F.TURN_LIST_MAX} more" if len(weak) > F.TURN_LIST_MAX else "")], []


def section_texts(heard: list) -> dict:
    out: dict = {}
    for sec, _, t in heard:
        out[sec] = (out.get(sec, "") + " " + t).strip()
    return out


def check_facts(parsed: dict, docs: list[dict], heard: list, allowed: set[str]) -> tuple[list[str], list[str]]:
    """Numbers and names of each theme section against the paragraphs it tags (the opening and [CONNECT] against all
    sources; [KEYS] is check_keys'); a section much longer than what it tags; sentences too long to follow by ear."""
    bad, warn = [], []
    L = F._load("lint_script")
    whole = " ".join(d["pars"][i]["text"] for d in docs for i in d["ids"])
    per_doc = {d["k"]: " ".join(d["pars"][i]["text"] for i in d["ids"]) for d in docs}
    for sec, body in section_texts(heard).items():
        if sec == RD.KEYS:
            continue
        lab = RD.section_label(sec)
        ids = parsed["tags"].get(sec) or []
        if sec == 0 or sec == parsed["connect"] or not ids:
            src = whole
        else:
            src = " ".join(docs[k - 1]["pars"][p]["text"] for k, p in ids if 1 <= k <= len(docs) and p in docs[k - 1]["pars"])
            limit = round(F.SECTION_SHARE * F.words_of(src))
            if F.words_of(body) > limit:
                warn.append(f"{lab}: {F.words_of(body)} words, over {F.SECTION_SHARE:.0%} of the paragraphs it tags ({limit}); "
                            f"keep to the main ideas or tag what else it covers")
        nn, nm = F.new_facts(src, body)
        nm = [x for x in nm if x.lower() not in allowed]
        for v in nn:
            where = [doc_id(k) for k, t in per_doc.items() if float(v) in F.number_values(t)]
            hint = (f" (it is in {', '.join(where)}: tag that paragraph if it belongs here)" if where else " (not in any source)")
            bad.append(f"{lab}: NEW NUMBER {v} not in the paragraphs this section tags{hint}")
        if nm:
            warn.append(f"{lab}: names not in {'the sources' if src is whole else 'the paragraphs it tags'}: {nm}")
        for s in L.sentences(body):
            if len(s.split()) > 35:
                bad.append(f"{lab}: sentence of {len(s.split())} words is too long to follow by ear: \"{s[:50]}...\"")
    return bad, warn


def check_attribution(parsed: dict, docs: list[dict], heard: list, pats: dict[int, re.Pattern]) -> tuple[list[str], list[str], list[str]]:
    """Which document says what. ERROR: a sentence with a number names one document, and the number is only in another.
    WARN: the opening doesn't name every document; a theme section switches documents and names none of its own; [CONNECT]
    doesn't name every document. Info: how often each document is named (the author: "sometimes, not with each idea")."""
    bad, warn, info = [], [], []
    per_doc = {d["k"]: F.number_values(" ".join(d["pars"][i]["text"] for i in d["ids"])) for d in docs}
    for sec, spk, t in heard:
        for s in F.split_sentences(t):
            vals = F.number_values(s)
            if not vals:
                continue
            said = named_docs(s, pats) or named_docs(t, pats)
            if len(said) != 1:
                continue
            k = next(iter(said))
            for v in vals:
                if v not in per_doc.get(k, set()):
                    other = [doc_id(j) for j, nv in per_doc.items() if j != k and v in nv]
                    if other:
                        n = int(v) if v == int(v) else v
                        bad.append(f"{RD.section_label(sec)} {spk}: {n} is attributed to {doc_id(k)} ({docs[k - 1]['name']}) "
                                   f"but it is in {', '.join(other)}: \"{' '.join(s.split()[:14])} ...\"")
    texts = section_texts(heard)
    if 0 in texts:
        miss = [d for d in docs if d["k"] not in named_docs(texts[0], pats)]
        if miss:
            warn.append("T0: the opening doesn't name " + ", ".join(f"{doc_id(d['k'])} ({d['name']})" for d in miss)
                        + ": say which documents this is about and which host carries which")
    prev: set[int] = set()
    for sec in sorted(s for s in parsed["tags"] if s):
        own = {k for k, _ in parsed["tags"][sec]}
        if own != prev and sec in texts and not (named_docs(texts[sec], pats) & own):
            warn.append(f"T{sec}: switches to {', '.join(doc_id(k) for k in sorted(own))} but never names "
                        f"{'it' if len(own) == 1 else 'them'}; say whose idea it is")
        prev = own
    c = parsed["connect"]
    if c is not None and c in texts:
        miss = [d for d in docs if d["k"] not in named_docs(texts[c], pats)]
        if miss:
            warn.append("CONNECT: doesn't name " + ", ".join(f"{doc_id(d['k'])} ({d['name']})" for d in miss)
                        + ": the connection cites each side")
    total = sum(F.words_of(t) for t in texts.values())
    counts = {d["k"]: sum(len(pats[d["k"]].findall(t)) for t in texts.values()) for d in docs}
    n = sum(counts.values())
    info.append("attribution: " + ", ".join(f"{doc_id(k)} named {x}x" for k, x in counts.items())
                + f" over {total} words" + (f" (about one per {total // n} words)" if n else ""))
    return bad, warn, info


def check_dialogue(work: Path, file: str | None = None) -> int:
    meta = load_class(work)
    docs = load_docs(work, meta)
    if file:
        path = Path(file)
    else:
        path = F.find_dialogue(work)
        if path is None:
            print(f"ERROR no dialogue in {work / 'dialogue'}: write dialogue_he.txt (or dialogue_ar.txt, dialogue.txt) from "
                  "dialogue/prompt.md")
            return 1
    print(f"info  checking {path.name} ({len(docs)} documents)")
    parsed = parse_multi(F.latin_punct(path.read_text(encoding="utf-8-sig")))
    if parsed["errors"]:
        for x in parsed["errors"]:
            print("ERROR", x)
        return 1
    turns, c = parsed["turns"], parsed["connect"]
    heard = [(s, spk, F.spoken_turn(t)) for s, spk, t in turns]
    old_label = RD.section_label
    RD.section_label = lambda sec: (RD.KEYS if sec == RD.KEYS else CONNECT if sec == c else f"T{sec}")
    try:
        bad, warn, info = [], [], []
        if c is None:
            bad.append("no [CONNECT] section: the connecting talk between the documents comes after the last theme")
        b, i = check_coverage(parsed, docs)
        bad, info = bad + b, info + i
        w, i = check_idea_presence(parsed, docs, heard)
        warn, info = warn + w, info + i
        allowed = F.read_list(work / "allowed_names.txt") | {x for d in docs for x in F.read_list(d["work"] / "allowed_names.txt")}
        aliases = {d["k"]: [d["name"]] + meta["docs"][d["k"] - 1].get("aliases", []) + parsed["names"].get(d["k"], [])
                   for d in docs}
        allowed |= {a.lower() for al in aliases.values() for a in al}
        b, w = check_facts(parsed, docs, heard, allowed)
        bad, warn = bad + b, warn + w
        pats = {k: name_pattern(v) for k, v in aliases.items()}
        if F.is_hebrew(" ".join(t for *_, t in heard)) and not parsed["names"]:
            warn.append("no '# names: D1=...; D2=...' line: the attribution checks only know the names in multi.json "
                        f"({', '.join(d['name'] for d in docs)}), which a Hebrew dialogue may spell differently")
        b, w, i = check_attribution(parsed, docs, heard, pats)
        bad, warn, info = bad + b, warn + w, info + i
        # the shared step-7 checks: per_batch = the tagged paragraphs of each theme ([T0], [CONNECT], [KEYS] use all sources)
        per_batch = {sec: [(DocPid(k, p), docs[k - 1]["pars"][p]["text"]) for k, p in ids
                           if 1 <= k <= len(docs) and p in docs[k - 1]["pars"]] for sec, ids in parsed["tags"].items() if sec}
        whole = [(DocPid(d["k"], i), d["pars"][i]["text"]) for d in docs for i in d["ids"]]
        total = sum(d["words"] for d in docs)
        lo, hi, _, why = F.dialogue_bounds(total)
        info.append(f"length bounds: {lo:g}-{hi:g} min without [CONNECT] ({why.replace('source', 'sources together')})")
        counted = [x for x in heard if x[0] != c]
        connect = [x for x in heard if x[0] == c]
        b, w = F.check_dialogue_turns(counted, lo, hi)
        bad, warn = bad + b, warn + w
        b, w = F.check_turn_text(turns)
        bad, warn = bad + b, warn + w
        if connect:
            b, w = F.check_dialogue_turns(connect, 0, 1e9)
            bad, warn = bad + b, warn + w
            cw = sum(F.words_of(t) for *_, t in connect)
            if not CONNECT_MIN_WORDS <= cw <= CONNECT_MAX_WORDS:
                warn.append(f"CONNECT: {cw} words (aim {CONNECT_MIN_WORDS}-{CONNECT_MAX_WORDS}, about 2-3 min)")
            info.append(f"CONNECT: {cw} words, about {cw / F.WORDS_PER_MIN:.1f} min (not counted in the length)")
        sections = [d["name"] for d in docs] + [s for d in docs for b in d["batches"] for s in b.get("sections", [])]
        kb, kw, ki = F.check_keys(turns, " ".join(t for _, t in whole), sections, allowed)
        tb, ti = F.check_dialogue_terms(turns, F.load_previews(work))
        qb, qw = F.check_quotes(turns, per_batch, whole)
        note = F.translation_note(heard, whole)
        if note:            # a translated dialogue: quotes can't be compared word for word
            qb, qw = [], []
            info.append(note)
        qb = [re.sub(r"source of ((?:B\d+(?:, )?)+)", lambda m: "source of " + m.group(1).replace("B", "T"), x) for x in qb]
        qw = [re.sub(r"source of ((?:B\d+(?:, )?)+)", lambda m: "source of " + m.group(1).replace("B", "T"), x) for x in qw]
        cw_ = F.check_claims(turns, per_batch, whole)
        vw, vi = F.check_conversation(heard)
        bad, warn, info = bad + kb + tb + qb, warn + kw + qw + cw_ + vw, info + ki + ti + vi
        words = sum(F.words_of(t) for *_, t in counted)
        print(f"dialogue: {len(turns)} turns, {len(parsed['tags']) - (0 in parsed['tags'])} themes; without [CONNECT] {words} words "
              f"= {words / max(1, total):.0%} of the sources (aim {TARGET_SHARE:.0%}), about {words / F.WORDS_PER_MIN:.1f} min "
              f"at {F.WORDS_PER_MIN} words/min")
    finally:
        RD.section_label = old_label
    for x in bad:
        print("ERROR", x)
    for x in warn:
        print("WARN ", x)
    for x in info:
        print("info ", x)
    if not bad and not warn:
        print("OK: every idea of every document covered, facts from the right document, a real conversation.")
    return 1 if bad else 0


def main() -> None:
    for stream in (sys.stdout, sys.stderr):      # Hebrew names and topics on a Windows console (cp1252)
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="the ideas (stage ideas) or the combined dialogue (stage dialogue)")
    c.add_argument("work")
    c.add_argument("--stage", choices=["ideas", "dialogue"], help="default: dialogue when a dialogue file exists, else ideas")
    c.add_argument("--file", help="stage dialogue: check this file instead of dialogue/dialogue_he.txt")
    a = ap.parse_args()
    env = _load("podcaster_env")
    env.load_env()
    work = env.work_path(a.work)
    stage = a.stage or ("dialogue" if a.file or F.find_dialogue(work) else "ideas")
    sys.exit(check_ideas(work) if stage == "ideas" else check_dialogue(work, a.file))


if __name__ == "__main__":
    main()
