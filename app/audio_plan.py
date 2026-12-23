"""The audio requests a podcast needs, before any is sent (tbd.md M11, 2026-12-23): which requests render_gemini.py will
send for a dialogue, which of them are already made (its cache, audio_dialogue/gemini_parts/<hash>.wav), and how many whole
sections fit in the requests left today. Standard library only.

The tools stay unchanged (design-ui.md section 2): this module loads render_gemini.py, render_dialogue.py and prepare_tts.py
and builds the requests with their own functions, in the order render_gemini.main() does. tests/test_audio_plan.py runs the
real renderer (network call replaced) and checks that both name the same cache files, so a change in main() that moves
the requests shows up there.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
_MODS: dict = {}
_LOCK = threading.Lock()


def tools_dir() -> Path:
    import appenv
    return appenv.ROOT / "tools"


def _load(name: str):
    """A tool module, loaded once. render_gemini.py reads .env files into os.environ when it loads: the app's own
    environment is put back afterwards (the tools get theirs from appenv.tool_env)."""
    with _LOCK:
        if name not in _MODS:
            saved = dict(os.environ)
            try:
                spec = importlib.util.spec_from_file_location(f"plan_{name}", tools_dir() / f"{name}.py")
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
            finally:
                os.environ.clear()
                os.environ.update(saved)
            _MODS[name] = mod
        return _MODS[name]


def requests(dialogue: Path, language: str, voice_a: str, voice_b: str, pronunciations: Path | None = None,
             cache: Path | None = None, model: str | None = None, sections: list[str] | None = None) -> list[dict]:
    """The requests render_gemini.py sends for DIALOGUE with its defaults (as run_pipeline.py dialogue runs it), in order:
    [{"sections": ["B0", "B1"], "chars": n, "words": n, "cached": bool, "ends_section": bool}].
    ends_section: the request's last turn is the last turn of its section, so rendering the sections up to here sends
    exactly these requests (cache-compatible with the full podcast later). Raises ValueError on a dialogue it can't read."""
    G, R, P = _load("render_gemini"), _load("render_dialogue"), _load("prepare_tts")
    turns = R.parse_dialogue(dialogue.read_text(encoding="utf-8-sig"))
    tables = P.load_table(tools_dir() / "pronunciations.tsv")
    if pronunciations and pronunciations.is_file():
        tables += P.load_table(pronunciations)
    scores, _ideas = G.controversy_scores(turns)
    want = [s.upper() for s in sections] if sections else None
    order: list = []
    by_sec: dict = {}
    for no, (sec, spk, text) in enumerate(turns, 1):       # as render_gemini.main(): style, then the spoken text
        if want and R.section_label(sec) not in want:
            continue
        if sec not in by_sec:
            order.append(sec)
            by_sec[sec] = []
        m = R.STYLE.search(text)
        if m and m.group(1).strip():
            style = m.group(1).strip()
        elif no in scores:
            style = G.controversy_style(scores[no])
        else:
            style = G.NOTE
        spoken = P.prepare(text, tables, set()) if language == "en" else P.MARK.sub("", text)
        by_sec[sec].append((spk, " ".join(spoken.split()), style, no, sec))
    if not order:
        return []
    voices = {"A": voice_a, "B": voice_b}
    out = []
    packed = G.pack_sections([by_sec[sec] for sec in order], 3500)    # render_gemini's --chunk-chars default
    for i, chunk in enumerate(packed):
        body = G.request_body(model or G.MODEL, [t[:3] for t in chunk], voices, None, None)
        h = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:16]
        last_sec = chunk[-1][4]
        nxt = packed[i + 1][0][4] if i + 1 < len(packed) else object()
        out.append({"sections": [R.section_label(s) for s in dict.fromkeys(t[4] for t in chunk)],
                    "chars": sum(len(t[1]) for t in chunk), "words": sum(len(t[1].split()) for t in chunk),
                    "cached": bool(cache and (cache / f"{h}.wav").is_file()), "ends_section": nxt != last_sec, "hash": h})
    return out


def fit(reqs: list[dict], left: int) -> dict:
    """How much of the podcast today's LEFT requests make. -> {"total", "needed" (not made yet), "fits" (all of it),
    "sections" (comma list of the whole sections that fit, or None), "part_needed", "part_words", "all_sections"}.
    The part is the longest run of requests from the start that ends with a whole section and needs at most LEFT new ones."""
    needed = sum(not r["cached"] for r in reqs)
    all_secs = list(dict.fromkeys(s for r in reqs for s in r["sections"]))
    res = {"total": len(reqs), "needed": needed, "fits": needed <= left, "sections": None, "part_needed": 0,
           "part_words": 0, "all_sections": len(all_secs), "part_sections": 0, "words": sum(r["words"] for r in reqs)}
    if res["fits"]:
        return res
    new = words = 0
    for i, r in enumerate(reqs):
        new += not r["cached"]
        words += r["words"]
        if new > left:
            break
        if r["ends_section"] and i + 1 < len(reqs):
            secs = list(dict.fromkeys(s for x in reqs[: i + 1] for s in x["sections"]))
            res.update(sections=",".join(secs), part_needed=new, part_words=words, part_sections=len(secs))
    return res
