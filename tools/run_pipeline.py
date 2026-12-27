#!/usr/bin/env python3
"""One command for the whole chain, with caching so only changed work is redone. No tokens.

    python tools/run_pipeline.py source  book.pdf --work work/mybook [--skip 1] [--lang eng] [--dewarp]
        = OCR -> clean -> index. Skipped if the PDF and options are unchanged (use --force to redo).
    python tools/run_pipeline.py import  lesson.docx --work work/lesson      (a .docx, .pptx, .txt or text-layer .pdf, no OCR)
        = paragraphs (tools/import_text.py) -> batches (tools/flow.py batches). Word tables are not imported: the dialogue
        writer reads them from the original file. A .pdf first goes through tools/pdf_import.py (the PDF's own text layer ->
        <work>/source.txt, which you can read and correct; --pages, --keep-back-matter); a scan has no text layer: use `source`.
    python tools/run_pipeline.py prompt --work work/lesson [--language he|ar|en] [--out FILE]
        = ONE FILE TO PASTE INTO AN AI CHAT: the step-7 prompt, the length target per section (from the source size, as
        check-dialogue counts it) and every batch source -> <work>/dialogue/prompt.md. Hebrew by default (dialogue_he.txt),
        whatever the source's language; --language en for an English dialogue (dialogue.txt), --language ar for an Arabic
        one (dialogue_ar.txt; added 2026-12-23, untested).
    python tools/run_pipeline.py dialogue --work work/mybook [--language he|ar|en] [--engine gemini|speak|qwen] [--check]
        = THE DIALOGUE AUDIO (step 7, two hosts). Default engine: Gemini cloud TTS (tools/render_gemini.py; key in .env, see
        .env.example), both hosts in one request, cached per request. Reads dialogue/dialogue_he.txt (he; picked first),
        dialogue/dialogue_ar.txt (ar) or dialogue/dialogue.txt (en) -> audio_dialogue/dialogue_he_gemini.mp3 (dialogue_ar_gemini.mp3,
        dialogue_gemini.mp3).
        --engine speak|qwen: the local engines (tools/render_dialogue.py, English only) -> audio_dialogue/dialogue.mp3.
    python tools/run_pipeline.py import-multi A.pdf B.docx [C D] --work work/class [--name Cohen --name Strier] [--topic "..."]
    python tools/run_pipeline.py prompt-multi --work work/class [--stage ideas|dialogue] [--language he|ar|en]
        = MULTI-SOURCE MODE (tools/multi.py, design-multi-source.md): 2-7 documents for one class -> ideas per document, then
        one combined dialogue ([Tn: ids] theme sections, [CONNECT], [KEYS]); check with `python tools/multi.py check WORK`.
        A document may be an earlier work folder (its text and ideas are reused). `dialogue --work work/class` renders it.
        With --find, 1-7 documents for FIND IN SOURCES: `python tools/find.py prompt WORK --question "..."`, then
        `python tools/find.py check WORK` (design-find-mode.md).
    python tools/run_pipeline.py check   --work work/mybook            (validate + lint the scripts in work/mybook/scripts)
    python tools/run_pipeline.py render  --work work/mybook [--voice af_sarah --speed 1.05] [--engine speak|cli]
        = prepare text for speech -> Kokoro per script file -> work/mybook/audio/*.mp3. The default engine is tools/speak.py
        (cuts only between whole sentences, pieces of ~100-250 phonemes); --engine cli uses the kokoro-tts command line as before.
        A file is re-rendered only if its prepared text, voice or speed changed (hash in manifest.json).
    python tools/run_pipeline.py build   --work work/mybook [--voice af_sarah --speed 1.05]
        = THE RENDER ORDER FOR A STUDY SOURCE: 1) the summary (audio_summary/summary.mp3), 2) every batch talk-through in its
        original order (audio_talk/NN.mp3), 3) one file joining all batches in that order (<work>/full.mp3).
        Refuses to build the joined file if a batch has no talk-through (a gap would change the order silently).
    python tools/run_pipeline.py m4b     --work work/mybook --title "Book - chapter"
        = chaptered, loudness-normalised .m4b from the audio folder.

--work: an absolute path, or a name/relative path that goes under PODCASTER_OUTPUT when .env sets it (else the current
folder). Example: with PODCASTER_OUTPUT=C:/.../podcaster/output, --work lesson6 is C:/.../podcaster/output/lesson6.

The LLM step (writing scripts into work/mybook/scripts/, or the dialogue into work/mybook/dialogue/ with
skills/flow-step7-dialogue.md) happens between `source`/`import` and `check`/`dialogue`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent


def _load(name: str):
    import importlib.util
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def sh(cmd: list[str], cwd: str | None = None) -> None:
    print("$", " ".join(cmd))
    # kokoro-tts prints a spinner with non-ASCII characters; with output redirected to a file Windows would crash its spinner thread
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
    r = subprocess.run(cmd, cwd=cwd, env=env)
    if r.returncode:
        sys.exit(r.returncode)


def digest(*parts: bytes | str) -> str:
    h = hashlib.sha256()
    for p in parts:
        h.update(p if isinstance(p, bytes) else p.encode("utf-8"))
    return h.hexdigest()[:16]


def load_manifest(work: Path) -> dict:
    f = work / "manifest.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def save_manifest(work: Path, m: dict) -> None:
    (work / "manifest.json").write_text(json.dumps(m, indent=1), encoding="utf-8")


def cmd_source(a, work: Path) -> None:
    pdf = Path(a.pdf)
    m = load_manifest(work)
    if any((work / "scripts").glob("*.txt")) and not a.renumber:
        # re-running OCR/cleanup can split or merge paragraphs, which renumbers everything after them and silently
        # breaks the [P#] ids in scripts that already exist (this happened during development)
        sys.exit(f"scripts already exist in {work / 'scripts'}: re-running `source` could renumber paragraphs and break "
                 "them. Add --renumber if you really want that, then re-check every script.")
    key = digest(pdf.read_bytes(), a.lang, str(a.skip), a.stop_at or "", "dewarp" if a.dewarp else "")
    if m.get("source") == key and not a.force and (work / "clean" / "paragraphs.json").exists():
        print("source unchanged: OCR/clean/index skipped (use --force to redo)")
        return
    sh(["uv", "run", str(HERE / "ocr_pdf.py"), str(pdf), "--out", str(work), "--lang", a.lang] + (["--dewarp"] if a.dewarp else []))
    clean = ["uv", "run", str(HERE / "clean_text.py"), str(work), "--skip", str(a.skip)]
    if a.stop_at:
        clean += ["--stop-at", a.stop_at]
    sh(clean)
    sh([sys.executable, str(HERE / "index_paragraphs.py"), str(work)])
    m["source"] = key
    save_manifest(work, m)
    print(f"\nnext: write scripts into {work / 'scripts'} (see skills/audio-teacher-card.md), then `check`")


def import_file(src: Path, work: Path, pages: str | None = None, keep_back_matter: bool = False,
                translation: str | None = None, pdf_opts: list[str] | None = None) -> None:
    """A .docx, .pptx, .txt or text-layer .pdf -> clean/paragraphs.json and the batches (flow/). pdf_opts: pdf_import.py's repair
    options (--repair, --fixes FILE ...)."""
    if src.suffix.lower() == ".pdf":
        txt = work / "source.txt"
        sh(["uv", "run", str(HERE / "pdf_import.py"), str(src), "--out", str(txt)]
           + (["--pages", pages] if pages else []) + (["--keep-back-matter"] if keep_back_matter else []) + (pdf_opts or []))
        src = txt
    sh(["uv", "run", str(HERE / "import_text.py"), str(src), "--work", str(work)]
       + (["--translation", translation] if translation else []))
    sh([sys.executable, str(HERE / "flow.py"), "batches", str(work)])


def cmd_import(a, work: Path) -> None:
    src = Path(a.file)
    if not src.is_file():
        sys.exit(f"no such file: {src}")
    if (work / "dialogue").is_dir() or any((work / "scripts").glob("*.txt")):
        if not a.force:
            sys.exit(f"{work} already has scripts or a dialogue: re-importing can renumber paragraphs. Add --force to redo it.")
    opts = (["--repair"] if a.repair else []) + [x for f in (a.fixes or []) for x in ("--fixes", str(Path(f).resolve()))]
    import_file(src, work, a.pages, a.keep_back_matter, a.translation, opts)
    print(f"\nnext: `run_pipeline.py prompt --work {a.work}` (one file for the AI chat), save its answer as "
          f"{work / 'dialogue' / 'dialogue_he.txt'} (dialogue.txt with --language en, dialogue_ar.txt with --language ar), "
          f"`flow.py check-dialogue {work}`, then `dialogue`")


# ------------------------------------------------------------------ multi-source mode (tools/multi.py, design-multi-source.md)
REUSE_FILES = ["clean/paragraphs.json", "flow/batches.json", "allowed_names.txt", "flow/known_words.txt", "flow/term_previews.txt"]
REUSE_GLOBS = ["flow/batch_*.source.md", "flow/ideas_*.txt"]


def doc_key(src: Path) -> str:
    """What identifies a document's text: the file's bytes, or for an earlier work folder its paragraphs and batches."""
    if src.is_dir():
        return digest((src / "clean" / "paragraphs.json").read_bytes(), (src / "flow" / "batches.json").read_bytes())
    return digest(src.read_bytes())


def reuse_folder(src: Path, dw: Path) -> int:
    """Copy an earlier work folder's text, batches and step-2 ideas into docs/Dk. -> number of ideas files copied."""
    import shutil
    for rel in REUSE_FILES:
        if (src / rel).exists():
            (dw / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src / rel, dw / rel)
    n = 0
    for g in REUSE_GLOBS:
        for f in sorted(src.glob(g)):
            (dw / "flow").mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, dw / "flow" / f.name)
            n += f.name.startswith("ideas_")
    return n


def cmd_import_multi(a, work: Path) -> None:
    """2-7 documents (files, or earlier work folders to reuse) -> docs/D1..D7 + multi.json. A document whose file (or folder)
    is unchanged since the last run is kept as it is, with its ideas; a changed one is imported again."""
    import shutil
    M = _load("multi")
    srcs = [Path(x) for x in a.files]
    least = 1 if getattr(a, "find", False) else M.MIN_DOCS   # Find in sources (tools/find.py) reads one document too
    if not least <= len(srcs) <= M.MAX_DOCS:
        sys.exit(f"{len(srcs)} document(s): the multi-source mode takes {least}-{M.MAX_DOCS} (one source: use `import`)")
    for s in srcs:
        if s.resolve().is_relative_to(work.resolve()):
            sys.exit(f"{s} is inside the class folder {work}: pass the original file or an earlier work folder")
        if s.is_dir():
            if not ((s / "clean" / "paragraphs.json").exists() and (s / "flow" / "batches.json").exists()):
                sys.exit(f"{s} is a folder but not a work folder (no clean/paragraphs.json and flow/batches.json)")
        elif not s.is_file():
            sys.exit(f"no such file or folder: {s}")
    names = a.name or []
    if len(names) > len(srcs):
        sys.exit(f"{len(names)} --name for {len(srcs)} documents")
    lead = getattr(a, "lead", None)
    if lead and not all(0 <= k <= len(srcs) for k in lead):
        sys.exit(f"--lead {lead}: documents are numbered 1-{len(srcs)} (0: no leading document)")
    lead = [k for k in lead if k] if lead is not None else None   # --lead 0: every document supporting (all alike)
    old = json.loads((work / "multi.json").read_text(encoding="utf-8")) if (work / "multi.json").exists() else {"docs": []}
    docs, changed = [], []
    for k, src in enumerate(srcs, 1):
        dw = work / "docs" / f"D{k}"
        key = doc_key(src)
        prev = old["docs"][k - 1] if k - 1 < len(old["docs"]) else {}
        same_file = prev.get("file") == str(src.resolve())
        name = names[k - 1] if k - 1 < len(names) else (prev.get("name") if same_file else None) or src.stem
        m = load_manifest(dw) if dw.is_dir() else {}
        if m.get("multi_source") == key and (dw / "clean" / "paragraphs.json").exists() and not a.force:
            ideas = len(list((dw / "flow").glob("ideas_*.txt")))
            print(f"D{k} {name}: unchanged since the last run, kept" + (f" (with {ideas} ideas file(s))" if ideas else ""))
        else:
            if any((dw / "flow").glob("ideas_*.txt")) and not a.force:
                sys.exit(f"D{k} already holds ideas for another text ({prev.get('file', '?')}): importing {src} would replace "
                         "them. Add --force to do it.")
            if dw.exists():
                shutil.rmtree(dw)
            dw.mkdir(parents=True)
            if src.is_dir():
                n = reuse_folder(src, dw)
                print(f"D{k} {name}: reused the text of {src}" + (f" and {n} ideas file(s)" if n else " (no ideas yet)"))
            else:
                print(f"D{k} {name}: importing {src}")
                import_file(src, dw)
            m = load_manifest(dw)
            m["multi_source"] = key
            save_manifest(dw, m)
            changed.append(f"D{k}")
        role = ("leading" if k in lead else "supporting") if lead is not None else \
            (prev.get("role", "supporting") if same_file else "supporting")
        docs.append({"id": f"D{k}", "name": name, "file": str(src.resolve()), "kind": "folder" if src.is_dir() else "file",
                     "key": key, "aliases": prev.get("aliases", []) if same_file else [], "role": role})
    extra = sorted(d.name for d in (work / "docs").glob("D*") if d.is_dir() and d.name[1:].isdigit() and int(d.name[1:]) > len(srcs))
    if extra:
        print(f"note: {', '.join(extra)} left in docs/ from an earlier run; not part of this class any more")
    if changed and any((work / "ideas").glob("*.txt")):
        print(f"note: {', '.join(changed)} changed, but ideas/*.txt holds records from before; remove that document's records "
              "before `multi.py check --stage ideas`, or they are split into the new text")
    meta = {"topic": a.topic if a.topic is not None else old.get("topic"), "docs": docs,
            "lead_kind": getattr(a, "lead_kind", None) or old.get("lead_kind"), "depth": getattr(a, "depth", None) or old.get("depth")}
    if not M.leading(meta):   # every document supporting: every document alike
        meta["lead_kind"] = meta["depth"] = None
    (work / "multi.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False), encoding="utf-8")
    if getattr(a, "find", False):   # Find in sources: no hosts, a question next
        print(f"\n{len(docs)} document(s). next: `python tools/find.py prompt {a.work} --question \"...\"`")
        return
    hosts = M.hosts_for(len(docs), M.leading(meta))
    if M.leading(meta):
        print(f"\nfile roles: leading {', '.join(f'D{k}' for k in sorted(M.leading(meta)))} "
              f"({M.KINDS.get(meta['lead_kind'] or 'other')}); depth for unrelated paragraphs: "
              f"{M.DEPTHS[meta['depth'] or M.default_depth(meta['lead_kind'])]}")
    print(f"\n{len(docs)} documents; host A carries {', '.join(f'D{k}' for k in hosts['A'])}, host B "
          f"{', '.join(f'D{k}' for k in hosts['B'])}" + (f"; topic: {meta['topic']}" if meta["topic"] else ""))
    print(f"next: `run_pipeline.py prompt-multi --work {a.work}`")


def cmd_prompt_multi(a, work: Path) -> None:
    """The ideas prompt while a document lacks ideas, then the combined-dialogue prompt."""
    M = _load("multi")
    meta = M.load_class(work)
    if a.topic is not None:
        meta["topic"] = a.topic or None
        M.save_class(work, meta)
    lead = getattr(a, "lead", None)
    if lead is not None:   # file roles, set after the files are read (the app's roles step)
        if not all(0 <= k <= len(meta["docs"]) for k in lead):
            sys.exit(f"--lead {lead}: documents are numbered 1-{len(meta['docs'])} (0: no leading document)")
        for k, x in enumerate(meta["docs"], 1):
            x["role"] = "leading" if k in lead else "supporting"
        meta["lead_kind"] = (getattr(a, "lead_kind", None) or "other") if M.leading(meta) else None
        meta["depth"] = None
    if getattr(a, "depth", None):   # file roles: the depth for unrelated paragraphs (also changed after the ideas)
        meta["depth"] = a.depth
    if not M.leading(meta):
        meta["depth"] = None
    if lead is not None or getattr(a, "depth", None):
        M.save_class(work, meta)
    docs = M.load_docs(work, meta)
    lacking = [d for d in docs if M.ideas_missing(d)]
    stage = a.stage or ("ideas" if lacking else "dialogue")
    (work / "dialogue").mkdir(exist_ok=True)
    skills = HERE.parent / "skills"
    if stage == "ideas":
        files = M.ideas_prompt(work, docs, (skills / "flow-step2-ideas.md").read_text(encoding="utf-8"), meta)
        if not files:
            print("every document has its ideas: run without --stage for the dialogue prompt")
            return
        if M.leading(meta):   # file roles: the leading paragraphs that name each source (shown with its prompt in the app)
            (work / "dialogue" / "ideas_focus.json").write_text(json.dumps(M.source_focus(docs, meta)), encoding="utf-8")
        for f, text in files:
            f.write_text(text, encoding="utf-8")
            ans = "ideas/ideas.txt" if f.name == "ideas_prompt.md" else f"ideas/{f.stem.split('_')[-1]}.txt"
            print(f"{f}: {len(text.split()):,} words. Paste it into an AI chat; save the answer as {work / ans}")
        print(f"then: `python tools/multi.py check {work} --stage ideas`, and `prompt-multi` again for the dialogue prompt")
        return
    if lacking:
        print("WARN no ideas yet for " + ", ".join(f"D{d['k']}" for d in lacking) + ": the prompt shows their paragraphs "
              "without ideas (run `prompt-multi --stage ideas` first for the agreed flow)")
    text = M.dialogue_prompt(work, meta, docs, a.language, (skills / "multi-source-dialogue.md").read_text(encoding="utf-8"),
                             (skills / "flow-step7-dialogue.md").read_text(encoding="utf-8"))
    out = Path(a.out) if a.out else work / "dialogue" / "prompt.md"
    out.write_text(text, encoding="utf-8")
    print(f"{out}: {len(text.split()):,} words. Paste it into an AI chat (or attach it), save the answer as "
          f"{work / 'dialogue' / _load('flow').DIALOGUE_FILE[a.language]} and run "
          f"`python tools/multi.py check {work}`")


TARGET_SHARE = 0.40     # aim for the middle of check-dialogue's 25-55% (skills/flow-step7-dialogue.md, LENGTH)


def build_prompt(work: Path, language: str, prompt_text: str) -> str:
    """The text to paste into an AI chat for step 7: what to write and where, the length targets per section (the same
    counts check-dialogue uses), the step-7 prompt, and every batch source with its paragraph numbers and section headings."""
    F = _load("flow")
    pars = F.load_paragraphs(work)
    batches = F.load_batches(work)
    per_batch, _ = F.batch_sources(pars, batches)
    total = sum(F.words_of(t) for ps in per_batch.values() for _, t in ps)
    lo, hi, share, _ = F.dialogue_bounds(total, language)
    wpm = F.wpm(language)
    out_name = F.DIALOGUE_FILE[language]
    rows = []
    for b in batches:
        n = b["batch"]
        words = sum(F.words_of(t) for _, t in per_batch.get(n, []))
        rows.append(f"| [B{n}] | {', '.join(b.get('sections', [])) or '-'} | {words:,} | about {round(TARGET_SHARE * words, -1):,.0f} "
                    f"| {int(share * words):,} |")
    top, end = F.language_lines(language, " ".join(p["text"] for p in pars))
    head = [
        f"# Write the two-host dialogue for `{work.name}`",
        "",
        *top,
        f"Write `dialogue/{out_name}` by following the prompt below"
        f"{f' and its {F.LANGUAGE_NAME[language].upper()} DIALOGUE section' if language != 'en' else ''}.",
        "The source is at the end of this file, already cut into batches: write one section [Bn] per batch, after an opening [B0],",
        "and close with [KEYS]. Each [Bn] may use only the numbers, names and quotes of its own batch (the paragraphs [Pn] listed",
        "under it); [B0] and [KEYS] may use the whole source. Answer with the dialogue file only, in the format the prompt gives.",
        "",
        "## Length (from the source size; `flow.py check-dialogue` checks the same counts)",
        f"Source: {total:,} words. The whole dialogue: about {round(TARGET_SHARE * total, -1):,.0f} words (allowed "
        f"{round(F.DIALOGUE_MIN_SHARE * total):,}-{round(F.DIALOGUE_MAX_SHARE * total):,} words, about {lo:g}-{hi:g} min "
        f"at {wpm} words a minute).",
        "",
        "| Section | Source sections | Source words | Aim (words) | Max (words) |",
        "|---|---|---|---|---|",
        *rows,
        "",
        "The opening [B0] stays under 100 words; [KEYS] is about {}-{} words (60 words up to 12% of the dialogue).".format(
            *F.keys_range(round(TARGET_SHARE * total))),
        "",
        "---",
        "",
        F.prompt_view(prompt_text, language).strip(),
        "",
        "---",
        "",
        "# THE SOURCE",
    ]
    by_id = {p["id"]: p for p in pars}
    body = []
    for b in batches:
        body += ["", f"## [B{b['batch']}] = paragraphs P{b['ids'][0]}-P{b['ids'][-1]}"]
        last = None
        for i in b["ids"]:
            p = by_id.get(i)
            if not p:
                continue
            if p.get("section") != last:
                body += ["", f"### {p.get('section')}"]
                last = p.get("section")
            body += ["", f"[P{i}] {p['text']}"]
    return "\n".join(head + body + end) + "\n"


def cmd_prompt(a, work: Path) -> None:
    if not (work / "flow" / "batches.json").exists():
        sys.exit(f"no batches in {work}: run `import` (or `source` and `flow.py batches`) first")
    prompt_text = (HERE.parent / "skills" / "flow-step7-dialogue.md").read_text(encoding="utf-8")
    out = Path(a.out) if a.out else work / "dialogue" / "prompt.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    text = build_prompt(work, a.language, prompt_text)
    out.write_text(text, encoding="utf-8")
    print(f"{out}: {len(text.split()):,} words. Paste it into an AI chat (or attach it), then save the answer as "
          f"{work / 'dialogue' / _load('flow').DIALOGUE_FILE[a.language]} and run "
          f"`python tools/flow.py check-dialogue {work}`")


def dialogue_file(work: Path, language: str | None) -> tuple[Path, str]:
    """The dialogue to render and its language: dialogue/dialogue.txt is English, dialogue/dialogue_he.txt Hebrew,
    dialogue/dialogue_ar.txt Arabic. With no --language, the one that exists: Hebrew first (the default language since
    2026-12-14), then Arabic, then English."""
    names = _load("flow").DIALOGUE_FILE
    files = {k: work / "dialogue" / n for k, n in names.items()}
    if language:
        if not files[language].exists():
            sys.exit(f"no {files[language]}: write it first (skills/flow-step7-dialogue.md)")
        return files[language], language
    for lang in ("he", "ar", "en"):
        if files[lang].exists():
            return files[lang], lang
    sys.exit(f"no dialogue in {work / 'dialogue'}: write dialogue_he.txt, dialogue_ar.txt or dialogue.txt first "
             "(skills/flow-step7-dialogue.md)")


def cmd_dialogue(a, work: Path) -> None:
    src, lang = dialogue_file(work, a.language)
    multi = (work / "multi.json").exists()      # a class folder (import-multi): [Tn: ids] / [CONNECT] sections
    if multi and a.engine != "gemini":
        sys.exit("a multi-source dialogue renders with --engine gemini only (for now)")
    if a.engine == "gemini":
        out = work / "audio_dialogue" / f"{src.stem}_gemini.mp3"
        text_file, sections = src, a.sections
        if multi:       # the renderer reads [Bn] sections: a copy with [Tn] -> [Bn], [CONNECT] -> the next [Bn]
            M = _load("multi")
            text_file, parsed = M.write_render_copy(src)
            sections = M.render_sections(a.sections, parsed) if a.sections else None
            print(f"multi-source: rendering {text_file.name}" + (f" (sections {a.sections} = {sections})" if sections else ""))
        cmd = ["uv", "run", str(HERE / "render_gemini.py"), str(text_file), "--language", lang, "--out", str(out)]
        if lang == "en" and (work / "pronunciations.tsv").exists():
            cmd += ["--pronunciations", str(work / "pronunciations.tsv")]
        for opt in ("key_file", "voice_a", "voice_b"):
            if getattr(a, opt):
                cmd += ["--" + opt.replace("_", "-"), getattr(a, opt)]
        if sections:
            cmd += ["--sections", sections]
        if a.check:
            cmd.append("--check")
        sh(cmd)
        return
    if lang != "en":
        sys.exit(f"--engine {a.engine} has no Hebrew voice: use --engine gemini")
    cmd = ["uv", "run", str(HERE / "render_dialogue.py"), str(work), "--engine", a.engine]
    for opt in ("voice_a", "voice_b"):
        if getattr(a, opt):
            cmd += ["--" + opt.replace("_", "-"), getattr(a, opt)]
    sh(cmd)


def cmd_check(a, work: Path) -> None:
    scripts = str(work / "scripts" / "*.txt")
    rc1 = subprocess.run([sys.executable, str(HERE / "validate_script.py"), str(work), scripts]).returncode
    voice = ["--voice", a.voice] if getattr(a, "voice", None) else []
    rc2 = subprocess.run([sys.executable, str(HERE / "lint_script.py"), scripts, "--source", str(work),
                          "--ledger", str(work / "analogies.md"), *voice]).returncode
    sys.exit(1 if (rc1 or rc2) else 0)


def cmd_render(a, work: Path) -> None:
    # --script-dir talk renders the talk-through (step 5) next to the script version: tts_talk/, audio_talk/
    suffix = "" if a.script_dir == "scripts" else "_" + a.script_dir
    tts, audio = work / f"tts{suffix}", work / f"audio{suffix}"
    audio.mkdir(exist_ok=True)
    sh([sys.executable, str(HERE / "prepare_tts.py"), str(work / a.script_dir / "*.txt"), "--out", str(tts), "--work", str(work)])
    m = load_manifest(work)
    r = m.setdefault("render" + suffix, {})
    models = Path(a.models).expanduser()
    done = skipped = 0
    engine = getattr(a, "engine", "speak")
    kpy = None
    if engine == "speak":
        S = _load("speak")
        kpy = S.kokoro_python()
        if not kpy:
            sys.exit("--engine speak needs the kokoro-tts uv tool (uv tool install kokoro-tts) or KOKORO_PYTHON; or use --engine cli")
    for f in sorted(tts.glob("*.txt")):
        out = audio / (f.stem + ".mp3")
        key = digest(f.read_bytes(), a.voice, str(a.speed), "" if engine == "cli" else engine)
        if r.get(f.name) == key and out.exists():
            skipped += 1
            continue
        if engine == "speak":
            # sentence-aware pieces of ~100-250 phonemes, paragraph breaks kept, pieces cached (tools/speak.py)
            sh([kpy, str(HERE / "speak.py"), "--text", str(f.resolve()), "--out", str(out.resolve()), "--voice", a.voice,
                "--speed", str(a.speed), "--models", str(models), "--cache", str((work / ".speak_cache").resolve())])
        else:
            sh(["kokoro-tts", str(f.resolve()), str(out.resolve()), "--voice", a.voice, "--speed", str(a.speed), "--format", "mp3"],
               cwd=str(models))
        r[f.name] = key
        save_manifest(work, m)
        done += 1
    print(f"rendered {done}, unchanged (skipped) {skipped}")


def plan_merge(work: Path) -> tuple[list[Path], list[str]]:
    """Batch mp3s of the talk-throughs in original batch order, and the batch numbers that have a script but no audio."""
    nums = sorted({int(f.stem) for f in (work / "scripts").glob("*.txt") if f.stem.isdigit()})
    have = {int(f.stem): f for f in (work / "audio_talk").glob("*.mp3") if f.stem.isdigit()}
    missing = [f"{n:02d}" for n in nums if n not in have]
    return [have[n] for n in sorted(have)], missing


def cmd_build(a, work: Path) -> None:
    import copy
    # 1 summary, 2 each batch in order, 3 all batches joined
    for sd in ("summary", "talk"):
        if not (work / sd).is_dir():
            sys.exit(f"no {sd}/ folder in {work}: write it first (steps 5 and 6)")
        b = copy.copy(a)
        b.script_dir = sd
        cmd_render(b, work)
    files, missing = plan_merge(work)
    if missing and not a.allow_gaps:
        sys.exit(f"no talk-through audio for batch {', '.join(missing)}: the joined file would skip it. Write those talk-throughs "
                 "(step 5) or pass --allow-gaps.")
    sh(["uv", "run", str(HERE / "merge_mp3.py"), *[str(f) for f in files], "--out", str(work / "full.mp3")])


def cmd_m4b(a, work: Path) -> None:
    sh(["uv", "run", str(HERE / "build_m4b.py"), str(work / "audio" / "*.mp3"), "--out", str(work / (a.name + ".m4b")),
        "--title", a.title] + (["--index", str(work / "index.md")] if (work / "index.md").exists() else []))


def main() -> None:
    for stream in (sys.stdout, sys.stderr):      # Hebrew names and topics on a Windows console (cp1252)
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("source")
    s.add_argument("pdf")
    s.add_argument("--skip", type=int, default=0)
    s.add_argument("--lang", default="eng")
    s.add_argument("--stop-at")
    s.add_argument("--dewarp", action="store_true", help="straighten curled/photographed pages before OCR (see ocr_pdf.py)")
    s.add_argument("--force", action="store_true")
    s.add_argument("--renumber", action="store_true", help="allow re-running even though scripts already exist")
    im = sub.add_parser("import", help="a .docx, .pptx, .txt or text-layer .pdf source (no OCR) -> paragraphs and batches")
    im.add_argument("file")
    im.add_argument("--translation", help="one line per paragraph (see tools/import_text.py)")
    im.add_argument("--pages", help=".pdf only: e.g. 2-13 (default: all)")
    im.add_argument("--keep-back-matter", action="store_true", help=".pdf only: don't stop at References / Notes")
    im.add_argument("--repair", action="store_true", help=".pdf only: pdf_import.py's generic repairs (junk headings, split "
                    "headings, pull-quotes, boxed case studies); see tools/text_repair.py")
    im.add_argument("--fixes", action="append", help=".pdf only: the source's own fixes file (wrong<TAB>right, DROP, SPLIT, "
                    "HEAD rows); repeatable")
    pr = sub.add_parser("prompt", help="the step-7 prompt + length targets + batch sources in one file, for an AI chat")
    pr.add_argument("--language", choices=["he", "ar", "en"], default="he",
                    help="the dialogue's language (default he, also for an English source; ar is untested)")
    pr.add_argument("--out", help="default: <work>/dialogue/prompt.md")
    im.add_argument("--force", action="store_true", help="re-import even though a dialogue or scripts exist")
    imm = sub.add_parser("import-multi", help="2-7 documents for one class (files, or earlier work folders) -> docs/D1..D7")
    imm.add_argument("files", nargs="+", help="a .docx, .pptx, .txt or text-layer .pdf, or an earlier work folder (its text and "
                     "ideas are reused; use that for a scan or a PDF that needs --pages)")
    imm.add_argument("--name", action="append", help="how the hosts call a document, in order (default: the file name); "
                     "repeat for each document")
    imm.add_argument("--topic", help="optional: the class topic or a syllabus line, to steer the connection")
    imm.add_argument("--force", action="store_true", help="replace a document that already has ideas for another text")
    imm.add_argument("--find", action="store_true", help="for Find in sources (tools/find.py): 1-7 documents, one allowed")
    imm.add_argument("--lead", type=int, action="append", help="file roles: a LEADING document's number (1 = the first); "
                     "repeatable; the others are supporting; 0 = none (every document alike). Without it the roles of an earlier run are kept")
    imm.add_argument("--lead-kind", choices=["work", "presentation", "summary", "other"],
                     help="file roles: what the leading documents are (a work to study in depth, a class presentation, ...)")
    imm.add_argument("--depth", choices=["none", "mention", "short", "full"],
                     help="file roles: how far the dialogue goes into unrelated paragraphs (default: none for a work, else mention)")
    pm = sub.add_parser("prompt-multi", help="multi-source: the ideas prompt, then the combined-dialogue prompt, for an AI chat")
    pm.add_argument("--stage", choices=["ideas", "dialogue"], help="default: ideas while a document lacks them, else dialogue")
    pm.add_argument("--language", choices=["he", "ar", "en"], default="he", help="the dialogue's language (default he; "
                    "ar is untested)")
    pm.add_argument("--topic", help="set or change the class topic (\"\" removes it)")
    pm.add_argument("--out", help="dialogue stage: default <work>/dialogue/prompt.md")
    pm.add_argument("--depth", choices=["none", "mention", "short", "full"],
                    help="file roles: change the depth for unrelated paragraphs")
    pm.add_argument("--lead", type=int, action="append", help="file roles: set the LEADING documents (1 = the first; "
                    "repeatable; 0 = none, every document alike); the others are supporting")
    pm.add_argument("--lead-kind", choices=["work", "presentation", "summary", "other"],
                    help="file roles, with --lead: what the leading documents are")
    dg = sub.add_parser("dialogue", help="the two-host dialogue audio (default: Gemini cloud TTS)")
    dg.add_argument("--language", choices=["he", "ar", "en"], help="default: the dialogue file that exists, Hebrew first "
                    "(dialogue_he.txt = he, dialogue_ar.txt = ar, dialogue.txt = en)")
    dg.add_argument("--engine", choices=["gemini", "speak", "qwen"], default="gemini",
                    help="gemini = cloud TTS, key in .env (default); speak = Kokoro, qwen = Qwen3-TTS (local, English only)")
    dg.add_argument("--voice-a")
    dg.add_argument("--voice-b")
    dg.add_argument("--key-file", help="gemini: a file holding the key (default: GEMINI_API_KEY from the environment or .env)")
    dg.add_argument("--sections", help="gemini: only these sections, e.g. B0,B1 (a short test before the whole dialogue)")
    dg.add_argument("--check", action="store_true", help="gemini: local speech-to-text check of the audio against the script")
    c = sub.add_parser("check")
    c.add_argument("--voice", choices=["study", "story"], help="also check that the text sounds like a person talking")
    r = sub.add_parser("render")
    r.add_argument("--voice", default="af_sarah")
    r.add_argument("--speed", type=float, default=1.05)
    r.add_argument("--models", default="~/StudyAudio", help="folder holding kokoro-v1.0.onnx and voices-v1.0.bin")
    r.add_argument("--script-dir", default="scripts", help="folder with the scripts to render: scripts (default) or talk")
    r.add_argument("--engine", choices=["speak", "cli"], default="speak",
                   help="speak = tools/speak.py (whole sentences, best chunk length; default); cli = the kokoro-tts command line")
    bd = sub.add_parser("build", help="summary, then each batch in order, then one joined file")
    bd.add_argument("--voice", default="af_sarah")
    bd.add_argument("--speed", type=float, default=1.05)
    bd.add_argument("--models", default="~/StudyAudio")
    bd.add_argument("--allow-gaps", action="store_true")
    bd.add_argument("--engine", choices=["speak", "cli"], default="speak")
    m = sub.add_parser("m4b")
    m.add_argument("--title", default="Study audio")
    m.add_argument("--name", default="chapter")
    for p in (s, im, imm, pr, pm, dg, sub.choices["check"], r, bd, m):
        p.add_argument("--work", required=True)
    a = ap.parse_args()
    env = _load("podcaster_env")
    env.load_env()
    work = env.work_path(a.work)      # a relative --work goes under PODCASTER_OUTPUT (.env) when it is set
    print(f"work folder: {work}")
    work.mkdir(parents=True, exist_ok=True)
    {"source": cmd_source, "import": cmd_import, "import-multi": cmd_import_multi, "prompt": cmd_prompt,
     "prompt-multi": cmd_prompt_multi, "dialogue": cmd_dialogue, "check": cmd_check, "render": cmd_render,
     "build": cmd_build, "m4b": cmd_m4b}[a.cmd](a, work)


if __name__ == "__main__":
    main()
