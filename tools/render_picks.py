#!/usr/bin/env python3
"""Render the sources the author names with the voices picked in the blind audition. No tokens; calls the existing tools.

    python tools/render_picks.py WORK [WORK ...] --narrator narrator_3 --hosts hosts_5 [--only build|dialogue] [--dry-run]
    python tools/render_picks.py WORK [WORK ...] [--dry-run]     (no picks given: reuse the ones saved in each WORK/voice_picks.json)

WORK is a source's work folder, absolute or relative to --root (~/StudyAudio), e.g. swde_motivations or doel2012/v3.
Only the folders named are rendered, in the order given: earlier sources are test data for the code, not re-rendered unless
the author names them. No WORK = an error, never "render everything".
The picks are sample names from ~/StudyAudio/voice_audition/ (narrator_N.mp3, hosts_N.mp3; "3" or "narrator_3.mp3" also work).
Their settings (engine, voice or blend, speed) are read from the audition's key file (--key), so nobody has to copy them by hand.
What each source gets is decided from what its folder holds, in the author's render order (design-ideas-compressor.md):
    1. batch build (narrator pick) when it has summary/*.txt and talk/*.txt (what run_pipeline.py build renders):
       summary, each batch talk-through in order, full.mp3
    2. the extended-summary dialogue (hosts pick) when it has dialogue/dialogue.txt
A part the folder lacks is skipped with a note; --only build / --only dialogue restricts to one part.
Each source gets WORK/voice_picks.json (the picks and their resolved settings), so later renders reuse them without the key.
--dry-run prints every command and writes nothing.

Engines: the key's settings are Kokoro ones (speak = tools/speak.py, cli = the kokoro-tts command line), so --tts kokoro is the
only one wired. Pocket TTS and Chatterbox were tried outside the repo (audio_compare/); if the author keeps one, give speak.py an
engine option for it and add a command builder to BUILDERS below (its voice names do not come from the key).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import subprocess
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).parent
ROOT = Path("~/StudyAudio").expanduser()
KEY = ROOT / "voice_audition" / "KEY_open_after_listening.txt"
PICKS_FILE = "voice_picks.json"
PARTS = ("build", "dialogue")
KOKORO_ENGINES = ("speak", "cli")


# ----------------------------------------------------------------------------- key and picks
def parse_key(text: str) -> dict[str, dict]:
    """Key lines 'narrator_N.mp3<TAB><engine> <voice> [speed S]<TAB>length' and
    'hosts_N.mp3<TAB><engine> A=<voice> B=<voice> [speed S]<TAB>length' -> {sample name: settings}."""
    out: dict[str, dict] = {}
    for no, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        cols = [c for c in re.split(r"\t+", line) if c.strip()]
        if len(cols) < 2:
            raise ValueError(f"key line {no}: expected 'sample<TAB>settings'")
        name = Path(cols[0].strip()).stem
        words = cols[1].split()
        engine, rest = words[0], words[1:]
        if engine not in KOKORO_ENGINES:
            raise ValueError(f"key line {no}: unknown engine {engine!r} (expected {' or '.join(KOKORO_ENGINES)})")
        speed = None
        if "speed" in rest:
            i = rest.index("speed")
            speed = float(rest[i + 1])
            rest = rest[:i] + rest[i + 2:]
        s: dict = {"engine": engine, "speed": speed}
        if any(w.startswith(("A=", "B=")) for w in rest):
            for w in rest:
                spk, _, v = w.partition("=")
                s["voice_" + spk.lower()] = v
            if not (s.get("voice_a") and s.get("voice_b")):
                raise ValueError(f"key line {no}: a hosts sample needs A=voice and B=voice")
        elif len(rest) == 1:
            s["voice"] = rest[0]
        else:
            raise ValueError(f"key line {no}: cannot read the voice from {cols[1]!r}")
        out[name] = s
    return out


def sample_name(pick: str, kind: str) -> str:
    """'3', 'narrator_3' or 'narrator_3.mp3' -> 'narrator_3'."""
    p = Path(pick.strip()).stem
    return f"{kind}_{p}" if p.isdigit() else p


def resolve(pick: str, kind: str, key: dict[str, dict]) -> dict:
    name = sample_name(pick, kind)
    if not name.startswith(kind + "_"):
        sys.exit(f"--{kind} expects a {kind}_N sample, got {pick!r}")
    if name not in key:
        sys.exit(f"{name} is not in the key file (samples there: {', '.join(k for k in key if k.startswith(kind))})")
    s = key[name]
    if kind == "hosts" and "voice_a" not in s or kind == "narrator" and "voice" not in s:
        sys.exit(f"{name} in the key file is not a {kind} sample")
    return {"pick": name, **s}


def load_picks(work: Path) -> dict:
    f = work / PICKS_FILE
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def save_picks(work: Path, picks: dict) -> None:
    (work / PICKS_FILE).write_text(json.dumps(picks, indent=1) + "\n", encoding="utf-8")


# ----------------------------------------------------------------------------- commands
def P(path) -> str:
    """Forward slashes (C:/Users/...): works for every tool here on Windows and prints readably."""
    return Path(path).as_posix()


def kokoro_build(work: Path, n: dict) -> list[str]:
    cmd = [P(sys.executable), P(HERE / "run_pipeline.py"), "build", "--work", P(work), "--voice", n["voice"], "--engine", n["engine"]]
    return cmd + (["--speed", str(n["speed"])] if n.get("speed") is not None else [])


def kokoro_dialogue(work: Path, h: dict) -> list[str]:
    cmd = ["uv", "run", P(HERE / "render_dialogue.py"), P(work), "--voice-a", h["voice_a"], "--voice-b", h["voice_b"],
           "--engine", h["engine"]]
    return cmd + (["--speed", str(h["speed"])] if h.get("speed") is not None else [])


def not_wired(tts: str):
    def builder(*_):
        sys.exit(f"--tts {tts} is not wired yet: give tools/speak.py an engine option for it, then add its build and dialogue "
                 f"command builders to BUILDERS in tools/render_picks.py (voices for it are named there, not in the key file)")
    return builder


# HOOK for another engine: {tts: (build command builder, dialogue command builder)}
BUILDERS = {"kokoro": (kokoro_build, kokoro_dialogue),
            "pocket": (not_wired("pocket"), not_wired("pocket")),
            "chatterbox": (not_wired("chatterbox"), not_wired("chatterbox"))}


def work_dir(arg: str, root: Path) -> Path:
    """A WORK argument: absolute, or relative to the root (~/StudyAudio)."""
    p = Path(arg).expanduser()
    return p if p.is_absolute() else root / p


def source_name(work: Path, root: Path) -> str:
    try:
        return work.relative_to(root).as_posix()
    except ValueError:
        return work.as_posix()


def has_build(work: Path) -> bool:
    """run_pipeline.py build renders summary/ then talk/ and joins the talk-throughs: it needs both script folders."""
    return all(any((work / sd).glob("*.txt")) for sd in ("summary", "talk"))


def has_dialogue(work: Path) -> bool:
    return (work / "dialogue" / "dialogue.txt").exists()


def plan(works: list[Path], root: Path, narrator: dict | None, hosts: dict | None, tts: str,
         only: str | None = None) -> tuple[list[tuple[str, list[str]]], list[str], dict]:
    """(label, command) steps for the named work folders in the order given (per source: build, then dialogue), notes about
    skipped parts, and the picks to save per work folder. A pick given on the command line wins; otherwise the source's saved
    voice_picks.json is used."""
    build_cmd, dialogue_cmd = BUILDERS[tts]
    steps: list[tuple[str, list[str]]] = []
    notes: list[str] = []
    saves: dict = {}
    for work in works:
        name = source_name(work, root)
        if not work.is_dir():
            sys.exit(f"{name}: no folder {work}")
        saved = load_picks(work)
        picks = {"tts": tts, "narrator": narrator or saved.get("narrator"), "hosts": hosts or saved.get("hosts")}
        if saved.get("tts", tts) != tts and not (narrator and hosts):
            sys.exit(f"{name}: the saved picks are for --tts {saved['tts']}, not {tts}: give both --narrator and --hosts")
        planned = 0
        if only in (None, "build"):
            if has_build(work):
                if not picks["narrator"]:
                    sys.exit(f"{name}: no narrator pick (give --narrator narrator_N; nothing saved in {work / PICKS_FILE})")
                steps.append((f"{name}: summary, batches in order, full.mp3", build_cmd(work, picks["narrator"])))
                planned += 1
            else:
                notes.append(f"{name}: no summary/*.txt and talk/*.txt, batch build skipped")
        if only in (None, "dialogue"):
            if has_dialogue(work):
                if not picks["hosts"]:
                    sys.exit(f"{name}: no hosts pick (give --hosts hosts_N; nothing saved in {work / PICKS_FILE})")
                steps.append((f"{name}: dialogue (extended summary)", dialogue_cmd(work, picks["hosts"])))
                planned += 1
            else:
                notes.append(f"{name}: no dialogue/dialogue.txt, dialogue skipped")
        if planned:
            saves[str(work)] = {k: v for k, v in picks.items() if v}
    return steps, notes, saves


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("works", nargs="*", metavar="WORK", help="work folders to render, in order (absolute or relative to --root)")
    ap.add_argument("--narrator", help="narrator sample picked, e.g. narrator_3 (or 3)")
    ap.add_argument("--hosts", help="hosts sample picked, e.g. hosts_5 (or 5)")
    ap.add_argument("--key", default=str(KEY), help="the audition key file")
    ap.add_argument("--root", default=str(ROOT), help="folder holding the source work folders")
    ap.add_argument("--tts", choices=sorted(BUILDERS), default="kokoro", help="engine family (only kokoro is wired)")
    ap.add_argument("--only", choices=PARTS, help="render only the batch build or only the dialogue")
    ap.add_argument("--dry-run", action="store_true", help="print every command, render and write nothing")
    a = ap.parse_args()
    if not a.works:
        ap.error("name the work folder(s) to render, e.g. swde_motivations (nothing is rendered by default)")

    narrator = hosts = None
    if a.narrator or a.hosts:
        kf = Path(a.key).expanduser()
        if not kf.exists():
            sys.exit(f"no key file at {kf}")
        try:
            key = parse_key(kf.read_text(encoding="utf-8-sig"))
        except ValueError as e:
            sys.exit(f"{kf}: {e}")
        narrator = resolve(a.narrator, "narrator", key) if a.narrator else None
        hosts = resolve(a.hosts, "hosts", key) if a.hosts else None
    root = Path(a.root).expanduser()
    steps, notes, saves = plan([work_dir(w, root) for w in a.works], root, narrator, hosts, a.tts, a.only)
    for n in notes:
        print("note:", n)
    if not steps:
        sys.exit("nothing to render in the folder(s) named")
    if a.dry_run:
        for label, cmd in steps:
            print(f"# {label}\n$ {shlex.join(cmd)}")
        print(f"(dry run: {len(steps)} command(s), nothing rendered, no {PICKS_FILE} written)")
        return
    for work, picks in saves.items():
        save_picks(Path(work), picks)
        print(f"picks saved: {Path(work) / PICKS_FILE}")
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
    for label, cmd in steps:
        print(f"# {label}\n$ {shlex.join(cmd)}", flush=True)
        r = subprocess.run(cmd, env=env)
        if r.returncode:
            sys.exit(f"stopped: {label} failed (exit {r.returncode}); later steps not run, so the render order holds")
    print(f"done: {len(steps)} step(s)")


if __name__ == "__main__":
    main()
