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

File roles (design-roles.md, skills/multi-source-roles.md): import-multi --lead 1 [--lead 3] --lead-kind work|presentation|summary|other
--depth none|mention|short|full marks LEADING documents (the rest are SUPPORTING; with none leading, every document is
treated alike). The ideas of a supporting document then carry a `link:` line (USED / CONTRA / CITED-DIFFERENTLY / PARTLY /
UNRELATED, with the leading paragraphs it relates to); `check --stage ideas` checks the links and writes links.json; the
dialogue prompt and check follow the leading documents and the depth for unrelated paragraphs.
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

# file roles (design-roles.md)
ROLES_SKILL = HERE.parent / "skills" / "multi-source-roles.md"
LINKS = ("CITED-DIFFERENTLY", "CONTRA", "USED", "PARTLY", "UNRELATED")     # the order a paragraph's one link is picked in
LINK_LINE = re.compile(r"^\s*link\s*:\s*([A-Za-z-]+)\s*(.*)$", re.I)
LINK_ID = re.compile(r"D(\d+)-P(\d+)")
KINDS = {"work": "A work to study in depth", "presentation": "Class presentation", "summary": "Class summary", "other": "Other"}
DEPTHS = {"none": "not at all", "mention": "a mention", "short": "short", "full": "fully"}
DEPTH_SHARE = {"none": 0.0, "mention": 0.05, "short": 0.25, "full": 1.0}   # an unrelated paragraph's words counted in the length
PARTLY_SHARE = 0.15                # a PARTLY paragraph: a sentence where it fits


def default_depth(kind: str | None) -> str:
    """A work studied in depth: only what it uses or what contradicts it; a presentation or a summary: a mention."""
    return "none" if kind == "work" else "mention"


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


def hosts_for(n_docs: int, lead: set[int] | None = None) -> dict[str, list[int]]:
    """Which documents each host represents: A carries D1, D3, D5, D7; B carries D2, D4, D6. With leading documents
    (file roles), A presents the leading ones and B brings in the supporting ones."""
    if lead:
        return {"A": sorted(lead), "B": [k for k in range(1, n_docs + 1) if k not in lead]}
    return {"A": [k for k in range(1, n_docs + 1) if k % 2 == 1], "B": [k for k in range(1, n_docs + 1) if k % 2 == 0]}


def leading(meta: dict) -> set[int]:
    """The leading documents (file roles); empty when every document is supporting (every document alike)."""
    return {k for k, d in enumerate(meta.get("docs") or [], 1) if d.get("role") == "leading"}


def roles_part(name: str) -> str:
    """The IDEAS or DIALOGUE part of skills/multi-source-roles.md."""
    text = ROLES_SKILL.read_text(encoding="utf-8")
    m = re.search(rf"^## {name}\s*$(.*?)(?=^## |\Z)", text, re.M | re.S)
    return m.group(1).strip() if m else ""


def doc_links(d: dict) -> dict[int, list[dict]]:
    """The `link:` lines of a document's step-2 records (docs/Dk/flow/ideas_NN.txt), by paragraph id:
    [{"verdict", "ids": [(k, p)], "quote", "text"}]. Unknown verdicts are kept as written (the check names them)."""
    out: dict[int, list[dict]] = {}
    cur = None
    for f in sorted((d["work"] / "flow").glob("ideas_*.txt")):
        for raw in f.read_text(encoding="utf-8").splitlines():
            m = F.TAG.match(raw.strip())
            if m:
                cur = int(m.group(1))
                continue
            lm = LINK_LINE.match(raw)
            if lm and cur is not None:
                rest, _, quote = lm.group(2).partition("|")
                out.setdefault(cur, []).append({"verdict": lm.group(1).upper(), "text": raw.strip(),
                                                "ids": [(int(a), int(b)) for a, b in LINK_ID.findall(rest)],
                                                "quote": quote.strip().strip('"“”').strip()})
    return out


def link_of(links: dict[int, list[dict]], p: int) -> str | None:
    """A paragraph's verdict (the first of several, by LINKS order), or None."""
    vs = [x["verdict"] for x in links.get(p, []) if x["verdict"] in LINKS]
    return min(vs, key=LINKS.index) if vs else None


def required_ids(d: dict, lead: set[int], links: dict[int, list[dict]], depth: str) -> list[int]:
    """The paragraphs of a document the dialogue must tag: all of a leading one (or of any document with no roles); of a
    supporting one, every linked paragraph, and the unrelated ones unless the depth is "not at all"."""
    if not lead or d["k"] in lead:
        return list(d["ids"])
    return [i for i in d["ids"] if link_of(links, i) != "UNRELATED" or depth != "none"]


def weighted_words(d: dict, lead: set[int], links: dict[int, list[dict]], depth: str) -> int:
    """A document's words as the length counts them: all of them without roles or for a leading document; for a supporting
    one, linked paragraphs in full, PARTLY ones in part, unrelated ones by the depth."""
    if not lead or d["k"] in lead:
        return d["words"]
    total = 0.0
    for i in d["ids"]:
        w, v = F.words_of(d["pars"][i]["text"]), link_of(links, i)
        total += w * (DEPTH_SHARE.get(depth, 0.05) if v == "UNRELATED" else PARTLY_SHARE if v == "PARTLY" else 1.0)
    return round(total)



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
        for p, lines in recs.items():   # an UNRELATED paragraph's short record: its fact candidates are dropped (D)
            unrelated = any((m := LINK_LINE.match(x)) and m.group(1).upper() == "UNRELATED" for x in lines[1:])
            if unrelated and p in d["pars"] and not any(x.strip().lower().startswith("facts:") for x in lines[1:]):
                facts = F.extract_facts(d["pars"][p]["text"])
                if facts:
                    lines.insert(1, "  facts: " + " ".join(f"D{f['id']}" for f in facts))
        for b in d["batches"]:
            lines = [ln for p in b["ids"] if p in recs for ln in recs[p]]
            if lines:
                (d["work"] / "flow" / f"ideas_{b['batch']:02d}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
        written[k] = sum(1 for p in recs if p in where)
    return written, bad


def pending_sources(docs: list[dict], lead: set[int], written: dict[int, int]) -> list[dict]:
    """File roles, first round: the supporting documents not asked yet (no ideas at all, none in this answer) while the
    leading documents are checked first. Their prompts come after (`prompt-multi --stage ideas`)."""
    if not lead:
        return []
    return [d for d in docs if d["k"] not in lead and d["k"] not in written and len(ideas_missing(d)) == len(d["batches"])]


def check_ideas(work: Path) -> int:
    meta = load_class(work)
    docs = load_docs(work, meta)
    written, bad = split_ideas(work, docs)
    lead = leading(meta)
    waiting = pending_sources(docs, lead, written)
    rc = 1 if bad else 0
    for x in bad:
        print("ERROR", x)
    for d in docs:
        if d in waiting:
            print(f"\n== {doc_id(d['k'])} {d['name']}: a source, asked after the leading documents")
            continue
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
    if lead:
        rc |= check_links(work, meta, [d for d in docs if d not in waiting], lead)
    if not rc and waiting:
        print(f"\nOK: the leading documents have checked ideas. Next: `run_pipeline.py prompt-multi --work ... --stage ideas` "
              f"for each source ({', '.join(doc_id(d['k']) for d in waiting)}).")
    elif not rc:
        print("\nOK: every document has checked ideas. Next: `run_pipeline.py prompt-multi --work ...` for the dialogue prompt.")
    return rc


def _plain(s: str) -> str:
    return " ".join(re.sub(r"[‘’“”\"'״׳]", "", s.lower()).split())


def check_links(work: Path, meta: dict, docs: list[dict], lead: set[int]) -> int:
    """File roles: every paragraph of a supporting document has one `link:` line with a known verdict, naming leading
    paragraphs that exist (UNRELATED names none); a CITED-DIFFERENTLY quote is in its paragraph word for word; a leading
    record has a link only to CONTRA another leading document. Writes links.json (what the app shows after the check).
    DOCS: the documents checked now (sources not asked yet are left out)."""
    by_k = {d["k"]: d for d in docs}
    print(f"\n== links (leading: {', '.join(doc_id(k) for k in sorted(lead))}; "
          f"{KINDS.get(meta.get('lead_kind') or 'other', 'Other')}; depth for unrelated: "
          f"{DEPTHS.get(meta.get('depth') or default_depth(meta.get('lead_kind')))})")
    bad, report = [], {"lead": sorted(lead), "kind": meta.get("lead_kind") or "other",
                       "depth": meta.get("depth") or default_depth(meta.get("lead_kind")), "docs": [], "notes": []}

    def exists(k: int, p: int) -> bool:
        return k in lead and k in by_k and p in by_k[k]["pars"]

    for d in docs:
        links, tag = doc_links(d), doc_id(d["k"])
        if d["k"] in lead:
            for p, ls in links.items():
                for x in ls:
                    if x["verdict"] != "CONTRA" or not x["ids"] or any(k == d["k"] or not exists(k, q) for k, q in x["ids"]):
                        bad.append(f"{tag}-P{p}: a leading document's record has a link only to CONTRA another leading "
                                   f"document's paragraph: {x['text']}")
                    else:
                        report["notes"].append({"doc": tag, "p": p, "verdict": "CONTRA",
                                                "to": [f"D{k}-P{q}" for k, q in x["ids"]], "quote": ""})
            continue
        by = {v: [] for v in LINKS}
        missing = []
        for p in d["ids"]:
            ls = links.get(p, [])
            if not ls:
                missing.append(p)
                continue
            if len(ls) > 1:
                bad.append(f"{tag}-P{p}: {len(ls)} link lines; give one (the first that fits: {', '.join(LINKS)})")
            x = ls[0]
            if x["verdict"] not in LINKS:
                bad.append(f"{tag}-P{p}: link '{x['verdict']}' is not one of {', '.join(LINKS)}")
                continue
            if x["verdict"] == "UNRELATED":
                if x["ids"]:
                    bad.append(f"{tag}-P{p}: UNRELATED names no leading paragraph; remove the ids, or pick the link "
                               "that fits them")
            elif not x["ids"]:
                bad.append(f"{tag}-P{p}: {x['verdict']} must name the leading paragraph(s) it relates to, e.g. "
                           f"`link: {x['verdict']} D{min(lead)}-P3`")
            for k, q in x["ids"]:
                if not exists(k, q):
                    bad.append(f"{tag}-P{p}: D{k}-P{q} is not a paragraph of a leading document "
                               f"({', '.join(doc_id(j) for j in sorted(lead))})")
            if x["verdict"] == "CITED-DIFFERENTLY":
                if not x["quote"]:
                    bad.append(f"{tag}-P{p}: CITED-DIFFERENTLY needs the words that show it: "
                               f"`link: CITED-DIFFERENTLY D{min(lead)}-P3 | \"exact words from this paragraph\"`")
                elif _plain(x["quote"]) not in _plain(d["pars"][p]["text"]):
                    bad.append(f"{tag}-P{p}: the CITED-DIFFERENTLY quote is not word for word in the paragraph: \"{x['quote'][:60]}\"")
            by[x["verdict"]].append(p)
            if x["verdict"] in ("CONTRA", "CITED-DIFFERENTLY"):
                report["notes"].append({"doc": tag, "p": p, "verdict": x["verdict"],
                                        "to": [f"D{k}-P{q}" for k, q in x["ids"]], "quote": x["quote"]})
        if missing:
            bad.append(f"{tag} ({d['name']}): {len(missing)} paragraph(s) with no `link:` line: {compact(missing)}")
        report["docs"].append({"id": tag, "name": d["name"], **{v: by[v] for v in LINKS}, "missing": missing})
        print(f"info  {tag} {d['name']}: " + ", ".join(f"{v} {len(by[v])}" for v in LINKS if by[v])
              + (f"; unrelated: {compact(by['UNRELATED'])}" if by["UNRELATED"] else ""))
    for x in bad:
        print("ERROR", x)
    (work / "links.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    return 1 if bad else 0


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


def batch_text(d: dict) -> list[str]:
    """A document's batch sources (with their numbered fact candidates), its ids written [Dk-Pn]."""
    body = []
    for b in d["batches"]:
        f = d["work"] / "flow" / f"batch_{b['batch']:02d}.source.md"
        text = f.read_text(encoding="utf-8") if f.exists() else ""
        text = re.sub(r"^\[P(\d+)\]", lambda m: f"[{doc_id(d['k'])}-P{m.group(1)}]", text, flags=re.M)
        body += ["", text.strip()]
    return body


def chat_step2(step2: str) -> str:
    """The step-2 prompt for a chat in the app, not the command line: the end-to-end run (2026-12-24) found it naming
    batch_NN.source.md, flow/ideas_NN.txt and a `python tools/flow.py` check, which clash with the answer file the app asks
    for, and leaving open questions the chats asked: several terms on a line, which spelling, the gloss's language, a
    paragraph with no fact candidates, "see memory" with no memory across chats."""
    out = []
    for line in step2.splitlines():
        if line.startswith("CHECK:"):
            out.append("CHECK: the app checks your answer when it is saved, and sends a fix request if something is off.")
            continue
        if line.startswith("TASK:"):
            line = "TASK: for each paragraph below write one idea record."
        line = line.replace("; skip if already explained (see memory)", "; explain each term once in this answer")
        out.append(line)
    out += ["",
            "DETAILS (the questions chats asked):",
            "- Several terms on one line: separate them with `;` (`terms: scoping review=a map of the studies; meta-analysis="
            "statistics pooled from many studies`). Write the term as the paragraph spells it (the check looks for it there; "
            "a Hebrew prefix, article or plural ending is fine). The gloss is in the same language as the idea.",
            "- `key:` phrases and `terms:` words must be found in the paragraph; the idea line is your own words.",
            "- A paragraph with no numbered candidates under it: leave out the `facts:` line.",
            "- Answer with the records as text (in a code block is fine) when you can't attach a file."]
    return "\n".join(out)


def ideas_prompt(work: Path, docs: list[dict], step2: str, meta: dict | None = None) -> list[tuple[Path, str]]:
    """The step-2 prompt for the documents that still lack ideas: one file for all of them while they are short together,
    else one file per document. With leading documents (file roles), in two rounds: first the leading documents (as
    usual); once their ideas exist, one prompt per supporting document (source_prompt), which links each paragraph to
    the leading ideas. -> [(prompt file, text)]."""
    meta = meta or {}
    lead = leading(meta)
    todo = [d for d in docs if ideas_missing(d)]
    if not todo:
        return []
    if lead and not any(d["k"] in lead for d in todo):   # the leading documents are done: each source on its own
        return [source_prompt(work, docs, d, step2, meta, lead) for d in todo]
    if lead:
        todo = [d for d in todo if d["k"] in lead]      # first round: the leading documents only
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
        ]
        if lead:
            head.append(f"- {'These are' if len(g) > 1 else 'This is'} the LEADING document{'s' if len(g) > 1 else ''} "
                        "the student wants to understand. The sources come later, each in its own chat.")
            if len(lead) > 1:
                head.append("- Where one leading document contradicts another, add `  link: CONTRA D2-P5` (the other "
                            "document's paragraph) under the record. No other link lines.")
        head += ["", "---", "", chat_step2(step2).strip(), "", "---", "", "# THE SOURCES"]
        body = []
        for d in g:
            body += ["", f"# {doc_id(d['k'])}: {d['name']}"] + batch_text(d)
        fname = work / "dialogue" / ("ideas_prompt.md" if len(groups) == 1 else f"ideas_prompt_{doc_id(g[0]['k'])}.md")
        out.append((fname, "\n".join(head + body) + "\n"))
    return out


def citing_paragraphs(d: dict, lead_docs: list[dict]) -> list[tuple[dict, int]]:
    """The leading paragraphs that name a source (its name in step 1: the author's surname or a short title)."""
    pat = name_pattern([d["name"]])
    return [(ld, i) for ld in lead_docs for i in ld["ids"] if pat.search(ld["pars"][i]["text"])]


def source_prompt(work: Path, docs: list[dict], d: dict, step2: str, meta: dict, lead: set[int]) -> tuple[Path, str]:
    """File roles, second round: one SUPPORTING document's prompt. Its FOCUS: the subjects of the leading documents (their
    checked ideas) and the leading paragraphs that name this source (where a claim rests on it). Then the step-2 prompt
    and the source. The answer, ideas/Dk.txt, has a record and a `link:` line for every paragraph."""
    tag = doc_id(d["k"])
    lead_docs = [x for x in docs if x["k"] in lead]
    cites = citing_paragraphs(d, lead_docs)
    lead_names = ", ".join(f"{doc_id(x['k'])} ({x['name']})" for x in lead_docs)
    head = [
        f"# Ideas and links for one source of `{work.name}`: {tag} ({d['name']})",
        "",
        f"{tag} is a SOURCE (supporting document). The student wants to understand the LEADING document"
        f"{'s' if len(lead_docs) > 1 else ''}: {lead_names}, "
        f"{KINDS.get(meta.get('lead_kind') or 'other', 'Other').lower()}. Read {tag} for what matters to "
        f"{'them' if len(lead_docs) > 1 else 'it'}.",
        "",
        f"Follow the step-2 prompt below for every paragraph of {tag}, with these changes:",
        f"- Tag each record with its document: `[{tag}-P12|C]`, not `[P12|C]`. Keep source order.",
        "- Write the ideas in the source's own language (the facts and key phrases are checked against it).",
        f"- Under every record, one `link:` line (the LINKS part below).",
        f"- Answer with ONE file, `ideas/{tag}.txt`, holding every record of {tag} and nothing else.",
        "- The `facts:` numbers refer to the numbered candidates under each paragraph below.",
        "",
        "---",
        "",
        "# FOCUS: what to look for in this source",
        "",
        "## The leading documents' subjects (their checked ideas, a summary: link to these ids; judge CITED-DIFFERENTLY "
        "against the leading paragraphs' own words, below)",
    ]
    for x in lead_docs:
        head += [""] + ideas_block(x)
    head += ["", f"## Where the leading documents name {d['name']}"]
    if cites:
        head += ["These claims rest on this source: look for them first (USED, or CITED-DIFFERENTLY if the source says "
                 "something else)."]
        head += ["", *[f"[{doc_id(x['k'])}-P{i}] {x['pars'][i]['text']}" for x, i in cites]]
    else:
        head.append(f"The leading documents don't name {d['name']}: judge every paragraph by its subject.")
    head += ["", "---", "", "# LINKS", "", roles_part("IDEAS"), "", "---", "", chat_step2(step2).strip(), "", "---", "",
             f"# THE SOURCE: {tag}: {d['name']}"]
    return work / "dialogue" / f"ideas_prompt_{tag}.md", "\n".join(head + batch_text(d)) + "\n"


def source_focus(docs: list[dict], meta: dict) -> dict[str, list[str]]:
    """File roles: for each supporting document, the leading paragraphs that name it (shown with its prompt in the app)."""
    lead = leading(meta)
    lead_docs = [x for x in docs if x["k"] in lead]
    return {doc_id(d["k"]): [f"{doc_id(x['k'])}-P{i}" for x, i in citing_paragraphs(d, lead_docs)]
            for d in docs if lead and d["k"] not in lead}


def ideas_block(d: dict, links: dict[int, list[dict]] | None = None, skip: set[int] = frozenset(), role: str = "") -> list[str]:
    """A document's ideas as the writer reads them: [Dk-Pn|L] idea, with its kept facts' key phrases and terms; a
    supporting document's link under each (file roles). SKIP: paragraphs left out (unrelated at depth "not at all")."""
    recs = doc_ideas(d)
    out = [f"## {doc_id(d['k'])}: {d['name']}{role}"]
    if skip:
        out.append(f"(left out: unrelated to the leading documents, depth \"not at all\": {compact(sorted(skip))}; don't tag them)")
    for i in d["ids"]:
        if i in skip:
            continue
        r = recs.get(i)
        if not r:
            out.append(f"[{doc_id(d['k'])}-P{i}] (no idea record: read the paragraph)")
        else:
            out.append(f"[{doc_id(d['k'])}-P{i}|{r['level']}] {r['idea']}")
            if r["key"]:
                out.append("  key: " + "; ".join(f'"{x}"' for x in r["key"]))
            if r["terms"]:
                out.append("  terms: " + "; ".join(f"{t}={g}" for t, g in r["terms"].items()))
        for x in (links or {}).get(i, [])[:1]:
            out.append("  " + x["text"])
    return out


def dialogue_prompt(work: Path, meta: dict, docs: list[dict], language: str, multi_text: str, step7: str) -> str:
    """The text to paste into an AI chat for the combined dialogue: the documents and their hosts, the topic, the length,
    the multi-source prompt, the step-7 rules, then every document's ideas and source. With leading documents (file
    roles): the roles, the depth for unrelated paragraphs, the length of what is asked for, the roles part of
    skills/multi-source-roles.md, each supporting idea's link; unrelated paragraphs left out at "not at all", and their
    source text left out unless the depth is "short" or "fully"."""
    lead = leading(meta)
    kind = meta.get("lead_kind") or "other"
    depth = meta.get("depth") or default_depth(kind)
    links = {d["k"]: doc_links(d) for d in docs} if lead else {}
    unrelated = {d["k"]: {i for i in d["ids"] if link_of(links[d["k"]], i) == "UNRELATED"} for d in docs if d["k"] not in lead} \
        if lead else {}
    weights = {d["k"]: weighted_words(d, lead, links.get(d["k"], {}), depth) for d in docs}
    total = sum(weights.values())
    lo, hi, _, _ = F.dialogue_bounds(total, language)
    hosts = hosts_for(len(docs), lead)
    out_name = F.DIALOGUE_FILE[language]
    if lead:
        rows = [f"| {doc_id(d['k'])} | {d['name']} | {'LEADING' if d['k'] in lead else 'supporting'} | "
                f"{'A' if d['k'] in hosts['A'] else 'B'} | {d['words']:,} | {weights[d['k']]:,} | {compact(d['ids'])} |"
                for d in docs]
        table = ["| Doc | Name | Role | Host | Source words | Counted words | Paragraphs |", "|---|---|---|---|---|---|---|"]
    else:
        rows = [f"| {doc_id(d['k'])} | {d['name']} | {'A' if d['k'] in hosts['A'] else 'B'} | {d['words']:,} | "
                f"{compact(d['ids'])} |" for d in docs]
        table = ["| Doc | Name | Host | Source words | Paragraphs |", "|---|---|---|---|---|"]
    topic = meta.get("topic")
    top, end = F.language_lines(language, " ".join(t for d in docs for t in source_md(d)))
    multi_text, step7 = F.prompt_view(multi_text, language), F.prompt_view(step7, language)
    roles = []
    if lead:
        counts = {v: sum(1 for d in docs if d["k"] not in lead for i in d["ids"] if link_of(links[d["k"]], i) == v) for v in LINKS}
        named = ", ".join(doc_id(k) + " (" + docs[k - 1]["name"] + ")" for k in sorted(lead))
        roles = [
            "",
            "## File roles",
            f"Leading: {named}. Kind: {KINDS.get(kind, 'Other')}. Depth for unrelated paragraphs: "
            f"{DEPTHS.get(depth, depth).upper()}.",
            "The supporting paragraphs' links (in THE IDEAS): " + ", ".join(f"{v} {n}" for v, n in counts.items() if n) + ".",
        ]
    share = ("Counted words: a leading document in full; of a supporting one, the linked paragraphs in full, PARTLY ones "
             f"at {PARTLY_SHARE:.0%}, unrelated ones by the depth ({DEPTHS.get(depth, depth)}: {DEPTH_SHARE.get(depth, 0):.0%})."
             if lead else "Each document gets roughly its share of the words (its source words / all source words).")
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
        *table,
        *rows,
        "",
        f"Host A represents {', '.join(doc_id(k) for k in hosts['A'])}; host B represents "
        f"{', '.join(doc_id(k) for k in hosts['B'])}.",
        f"Class topic (from the user; a steer for the connection, not a source of facts): {topic}" if topic else
        "No class topic was given: find the connection in the texts themselves.",
        *roles,
        "",
        "## Length (`multi.py check` counts the same)",
        f"{'Counted words' if lead else 'Sources together'}: {total:,} words. The dialogue without [CONNECT]: about "
        f"{round(TARGET_SHARE * total, -1):,.0f} words (allowed {round(F.DIALOGUE_MIN_SHARE * total):,}-"
        f"{round(F.DIALOGUE_MAX_SHARE * total):,} words, about {lo:g}-{hi:g} min at {F.wpm(language)} words a minute). "
        f"[CONNECT] on top: {CONNECT_MIN_WORDS}-{CONNECT_MAX_WORDS} words.",
        share,
        "",
        "---",
        "",
        multi_text.strip(),
        *(["", "---", "", roles_part("DIALOGUE")] if lead else []),
        "",
        "---",
        "",
        "# STEP-7 RULES (the shared conversation rules; sections and input are as in the multi-source prompt above)",
        "",
        step7.strip(),
        "",
        "---",
        "",
        "# THE IDEAS (step 2, one record per paragraph; every id listed here must be tagged in some [Tn: ...] section)",
    ]
    body = []
    for d in docs:
        role = "" if not lead else " (LEADING)" if d["k"] in lead else " (supporting)"
        skip = unrelated.get(d["k"], set()) if depth == "none" else set()
        body += [""] + ideas_block(d, links.get(d["k"]), skip, role)
    body += ["", "---", "", "# THE SOURCES (numbers, names and quotes come from here; [Dk-Pn] = the ids of the tags)"]
    for d in docs:
        drop = unrelated.get(d["k"], set()) if depth in ("none", "mention") else set()
        src = source_md({**d, "ids": [i for i in d["ids"] if i not in drop]})
        body += ["", f"## {doc_id(d['k'])}: {d['name']}"] + (
            [f"(unrelated paragraphs left out: {compact(sorted(drop))})"] if drop else []) + src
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


def check_coverage(parsed: dict, docs: list[dict], required: dict[int, list[int]] | None = None) -> tuple[list[str], list[str]]:
    """Every paragraph (idea) of every document is tagged in some theme section; every tagged id exists. REQUIRED (file
    roles): the paragraphs each document must have tagged; the rest may be tagged or not."""
    bad, info = [], []
    tagged: dict[int, set[int]] = {}
    for sec, ids in parsed["tags"].items():
        for k, p in ids:
            if not 1 <= k <= len(docs) or p not in docs[k - 1]["pars"]:
                bad.append(f"T{sec}: D{k}-P{p} does not exist")
            else:
                tagged.setdefault(k, set()).add(p)
    for d in docs:
        need = d["ids"] if required is None else required.get(d["k"], d["ids"])
        miss = [i for i in need if i not in tagged.get(d["k"], set())]
        if miss:
            bad.append(f"{doc_id(d['k'])} ({d['name']}): {len(miss)} idea(s) not covered by any [Tn] section: {compact(miss)}")
        info.append(f"{doc_id(d['k'])}: {len(need) - len(miss)} of {len(need)} "
                    f"{'ideas' if len(need) == len(d['ids']) else 'required ideas'} tagged")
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
        lead = leading(meta)
        depth = meta.get("depth") or default_depth(meta.get("lead_kind"))
        links = {d["k"]: doc_links(d) for d in docs} if lead else {}
        required = {d["k"]: required_ids(d, lead, links.get(d["k"], {}), depth) for d in docs} if lead else None
        b, i = check_coverage(parsed, docs, required)
        bad, info = bad + b, info + i
        if lead:   # file roles: what was left out on purpose, and what must be said
            tagged = {(k, p) for ids in parsed["tags"].values() for k, p in ids}
            extra = [f"D{d['k']}-P{i}" for d in docs if d["k"] not in lead for i in d["ids"]
                     if i not in required[d["k"]] and (d["k"], i) in tagged]
            if extra:
                warn.append(f"{len(extra)} unrelated paragraph(s) tagged though the depth is \"not at all\": "
                            + ", ".join(extra[:10]) + (" ..." if len(extra) > 10 else ""))
            info.append(f"file roles: leading {', '.join(doc_id(k) for k in sorted(lead))}; depth for unrelated: "
                        f"{DEPTHS.get(depth, depth)}")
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
        total = sum(weighted_words(d, lead, links.get(d["k"], {}), depth) for d in docs)
        lang = F.text_lang(" ".join(t for *_, t in heard))
        lo, hi, _, why = F.dialogue_bounds(total, lang)
        info.append(f"length bounds: {lo:g}-{hi:g} min without [CONNECT] "
                    f"({why.replace('source', 'counted words (file roles)' if lead else 'sources together')})")
        counted = [x for x in heard if x[0] != c]
        connect = [x for x in heard if x[0] == c]
        b, w = F.check_dialogue_turns(counted, lo, hi, lang=lang)
        bad, warn = bad + b, warn + w
        b, w = F.check_turn_text(turns)
        bad, warn = bad + b, warn + w
        if connect:
            b, w = F.check_dialogue_turns(connect, 0, 1e9)
            bad, warn = bad + b, warn + w
            cw = sum(F.words_of(t) for *_, t in connect)
            if not CONNECT_MIN_WORDS <= cw <= CONNECT_MAX_WORDS:
                warn.append(f"CONNECT: {cw} words (aim {CONNECT_MIN_WORDS}-{CONNECT_MAX_WORDS}, about 2-3 min)")
            info.append(f"CONNECT: {cw} words, about {cw / F.wpm(lang):.1f} min (not counted in the length)")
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
              f"= {words / max(1, total):.0%} of the sources (aim {TARGET_SHARE:.0%}), about {words / F.wpm(lang):.1f} min "
              f"at {F.wpm(lang)} words/min")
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
