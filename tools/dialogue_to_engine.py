#!/usr/bin/env python3
"""Turn a step-7 dialogue (WORK/dialogue/dialogue.txt) into the script format of a dialogue-native speech engine. Text only:
it renders nothing. Settings and commands for the engines: intonation-task.md.

    python tools/dialogue_to_engine.py WORK --engine vibevoice|moss|turns [--sections B1,B2] [--max-turns N]
                                            [--per-section] [--file DIALOGUE] [--out DIR]

Engines:
  vibevoice  one line per turn, "Speaker 1: ..." (host A) / "Speaker 2: ..." (host B)        -> script.txt
  moss       MOSS-TTSD: the whole exchange on one line, "[S1] ... [S2] ..."                   -> script.txt
  turns      one file per turn (engines that speak one turn at a time, e.g. Qwen3-TTS with a style note per turn)
             -> NNN_A.txt / NNN_B.txt plus turns.tsv (file, section, speaker, words)
Each turn is prepared for speech as for Kokoro (tools/prepare_tts.py: markers dropped, numbers and acronyms spelled out,
WORK/pronunciations.tsv applied). Section tags are dropped; with --per-section each section goes to its own file
(B01.txt, ..., KEYS.txt), so audiocpp_cli --batch-text-dir renders one section per request.
--sections and --max-turns cut a test passage (e.g. --sections B1 --max-turns 6 for a 30-second smoke test).
Default output: WORK/engine_scripts/<engine>/ (emptied of earlier .txt/.tsv files first).
"""
from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).parent
WORDS_PER_MIN = 183      # Kokoro's measured pace (flow.py); a dialogue engine will differ, so the minutes are a rough guide
SPEAKER = {"A": 1, "B": 2}


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RD = _load("render_dialogue")


def select(turns: list[tuple], sections: list[str] | None = None, max_turns: int | None = None) -> list[tuple]:
    """The turns of the named sections ("B1", "KEYS"; case ignored), in dialogue order, cut to the first max_turns."""
    if sections:
        want = {s.strip().upper() for s in sections if s.strip()}
        known = {RD.section_label(s) for s, *_ in turns}
        missing = sorted(want - known)
        if missing:
            raise ValueError(f"no such section(s): {', '.join(missing)} (the dialogue has {', '.join(dict.fromkeys(RD.section_label(s) for s, *_ in turns))})")
        turns = [t for t in turns if RD.section_label(t[0]) in want]
    return turns[:max_turns] if max_turns else turns


def vibevoice(turns: list[tuple]) -> str:
    return "".join(f"Speaker {SPEAKER[spk]}: {text}\n" for _, spk, text in turns)


def moss(turns: list[tuple]) -> str:
    return " ".join(f"[S{SPEAKER[spk]}] {text}" for _, spk, text in turns) + "\n"


FORMAT = {"vibevoice": vibevoice, "moss": moss}


def prepared(turns: list[tuple], work: Path) -> list[tuple]:
    """Each turn's text as it will be spoken (prepare_tts rules, the same as render_dialogue.py)."""
    P = _load("prepare_tts")
    tables = P.load_table(HERE / "pronunciations.tsv") + P.load_table(work / "pronunciations.tsv")
    f = work / "acronym_words.txt"
    words_ok = {w.strip().lower() for w in f.read_text(encoding="utf-8").splitlines() if w.strip()} if f.exists() else set()
    return [(s, spk, " ".join(P.prepare(t, tables, words_ok).split())) for s, spk, t in turns]


def write(turns: list[tuple], engine: str, out: Path, per_section: bool = False) -> list[Path]:
    """Write the engine's files into out (earlier .txt/.tsv files there removed first); returns the files written."""
    out.mkdir(parents=True, exist_ok=True)
    for old in list(out.glob("*.txt")) + list(out.glob("*.tsv")):
        old.unlink()
    files: list[Path] = []
    if engine == "turns":
        rows = ["file\tsection\tspeaker\twords"]
        for i, (sec, spk, text) in enumerate(turns, 1):
            p = out / f"{i:03d}_{spk}.txt"
            p.write_text(text + "\n", encoding="utf-8")
            files.append(p)
            rows.append(f"{p.name}\t{RD.section_label(sec)}\t{spk}\t{len(text.split())}")
        (out / "turns.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8")
        return files
    fmt = FORMAT[engine]
    if per_section:
        for sec in dict.fromkeys(s for s, *_ in turns):
            name = RD.KEYS if sec == RD.KEYS else f"B{sec:02d}"
            p = out / f"{name}.txt"
            p.write_text(fmt([t for t in turns if t[0] == sec]), encoding="utf-8")
            files.append(p)
        return files
    p = out / "script.txt"
    p.write_text(fmt(turns), encoding="utf-8")
    return [p]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("work")
    ap.add_argument("--engine", required=True, choices=["vibevoice", "moss", "turns"])
    ap.add_argument("--file", help="dialogue file (default WORK/dialogue/dialogue.txt)")
    ap.add_argument("--sections", help="comma-separated section labels to keep, e.g. B1,B2 or KEYS")
    ap.add_argument("--max-turns", type=int, help="keep only the first N turns (after --sections)")
    ap.add_argument("--per-section", action="store_true", help="one file per section (vibevoice, moss)")
    ap.add_argument("--out", help="output folder (default WORK/engine_scripts/<engine>)")
    a = ap.parse_args()
    work = Path(a.work).expanduser()
    src = Path(a.file) if a.file else work / "dialogue" / "dialogue.txt"
    try:
        turns = select(RD.parse_dialogue(src.read_text(encoding="utf-8-sig")),
                       a.sections.split(",") if a.sections else None, a.max_turns)
    except (ValueError, OSError) as e:
        sys.exit(f"{src}: {e}")
    if not turns:
        sys.exit(f"{src}: no turns selected")
    turns = prepared(turns, work)
    out = Path(a.out).expanduser() if a.out else work / "engine_scripts" / a.engine
    files = write(turns, a.engine, out, a.per_section)
    words = sum(len(t.split()) for *_, t in turns)
    print(f"{a.engine}: {len(turns)} turns, {words} words (about {words / WORDS_PER_MIN:.1f} min at Kokoro's pace) "
          f"-> {len(files)} file(s) in {out}")


if __name__ == "__main__":
    main()
