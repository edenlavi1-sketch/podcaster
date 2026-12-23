# /// script
# requires-python = ">=3.10"
# dependencies = ["imageio-ffmpeg"]
# ///
"""Render the extended summary: two narrators talking it through, one voice per speaker. Free, local.

    uv run tools/render_dialogue.py WORK [--voice-a af_heart --voice-b am_michael --speed 1.0 --gap 0.35 --section-gap 0.9]

Reads WORK/dialogue/dialogue.txt:
    [B3]                      section tag, one per batch ([B0] = opening), same as the summary
    A: what host A says       one turn per line (a turn may be several sentences)
    B: what host B says
    [KEYS]                    optional closing section after the last [Bn]: the key points in short
A turn may hold {T:term} markers (the term explained there) and one {S:note} style note (Qwen engine); like all markup they are never spoken.
Each turn is prepared for speech (tools/prepare_tts.py rules), rendered with its speaker's voice, and cached by content
(WORK/audio_dialogue/parts/<hash>.mp3), so after an edit only the changed turns are rendered again. The turns are then joined
with a short pause between turns and a longer one between sections -> WORK/audio_dialogue/dialogue.mp3.
Check the text first: python tools/flow.py check-dialogue WORK

Engines: speak (Kokoro, default), cli (kokoro-tts per turn), qwen (Qwen3-TTS CustomVoice through audio.cpp):
    uv run tools/render_dialogue.py WORK --engine qwen [--voice-a Vivian --voice-b Ryan] [--note "..."] [--notes NOTES.tsv]
qwen renders every turn in one audiocpp_cli session (--request-sequence: the model loads once), each turn with its host's
built-in speaker and a style note (--instruct): the turn's own note from --notes (TSV "turn<TAB>note", turn = 1-based
number in dialogue order), else its {S:note} mark in the dialogue (never spoken), else --note. Turns are cached by text + speaker + note + seed (WORK/audio_dialogue/qwen_parts/).
When joining, each turn is trimmed, its pauses over 0.3 s are shortened (--pause-from, --pause-keep), and it is brought to the
same speech level (--level), so both hosts sound equally loud (round 10: "major differences" in volume, "breaks too long").
About 2x slower than real time on the Vulkan GPU here. Engine paths and settings: intonation-task.md.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
SECTION = re.compile(r"^\[B(\d+)\]\s*$")
KEYS_TAG = re.compile(r"^\[KEYS\]\s*$")
KEYS = "KEYS"            # section id of the closing [KEYS] section (batch sections are ints)
TURN = re.compile(r"^([AB]):\s*(.+)$")
STYLE = re.compile(r"\{S:([^}]+)\}")    # a style note for the turn (Qwen engine), never spoken


def section_label(sec: int | str) -> str:
    """B3, B0, or KEYS."""
    return KEYS if sec == KEYS else f"B{sec}"


def parse_dialogue(text: str) -> list[tuple[int | str, str, str]]:
    """(section, speaker, text) per turn, in order; section is the batch number, or KEYS for the closing [KEYS] section.
    Raises ValueError on a line that is neither a tag nor a turn, and on a [Bn] tag after [KEYS] (it must come last)."""
    out: list[tuple[int | str, str, str]] = []
    sec: int | str = -1
    for no, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        m = SECTION.match(line)
        if m:
            if sec == KEYS:
                raise ValueError(f"line {no}: {line} after [KEYS]; [KEYS] is the closing section, after the last [Bn]")
            sec = int(m.group(1))
            continue
        if KEYS_TAG.match(line):
            if sec == KEYS:
                raise ValueError(f"line {no}: a second [KEYS] tag")
            sec = KEYS
            continue
        t = TURN.match(line)
        if not t:
            raise ValueError(f"line {no}: not a section tag [Bn] / [KEYS] or a turn 'A: ...' / 'B: ...': {line[:60]}")
        if sec == -1:
            raise ValueError(f"line {no}: turn before the first [Bn] tag")
        out.append((sec, t.group(1), t.group(2).strip()))
    return out


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def render_speak(a, work: Path, turns, P, tables, words_ok, out_dir: Path, M) -> None:
    """All turns in one speak.py run: the gap after each turn is the turn gap, or the section gap before a new section."""
    import json
    S = _load("speak")
    kpy = S.kokoro_python()
    if not kpy:
        sys.exit("--engine speak needs the kokoro-tts uv tool (or KOKORO_PYTHON); or use --engine cli")
    voice = {"A": a.voice_a, "B": a.voice_b}
    jobs = []
    for k, (sec, spk, text) in enumerate(turns):
        nxt = turns[k + 1][0] if k + 1 < len(turns) else sec
        jobs.append({"text": P.prepare(text, tables, words_ok).strip(), "voice": voice[spk], "speed": a.speed,
                     "after": 0.0 if k + 1 == len(turns) else (a.section_gap if nxt != sec else a.gap)})
    out_dir.mkdir(parents=True, exist_ok=True)
    jf = out_dir / "jobs.json"
    jf.write_text(json.dumps(jobs, ensure_ascii=False, indent=0), encoding="utf-8")
    final = out_dir / "dialogue.mp3"
    wav = out_dir / "dialogue.wav"
    env = {**__import__("os").environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
    r = subprocess.run([kpy, str(HERE / "speak.py"), "--jobs", str(jf), "--out", str(wav), "--models", a.models,
                        "--cache", str(out_dir / ".speak_cache")], env=env)
    if r.returncode or not wav.exists():
        sys.exit("speak.py failed")
    M.run(["-y", "-i", str(wav), "-ac", "1", "-c:a", "libmp3lame", "-q:a", "4", str(final)])
    wav.unlink()
    print(f"wrote {final}: {M.duration(str(final)) / 60:.1f} min, {len(turns)} turns "
          f"(A = {a.voice_a}, B = {a.voice_b}, speed {a.speed}, engine speak)")


QWEN_CLI = "~/StudyAudio/engines/audiocpp/vulkan/audiocpp_cli.exe"
QWEN_MODEL = "~/StudyAudio/engines/models/qwen3-tts-1.7b-customvoice"
QWEN_NOTE = "relaxed and curious, chatting with a friend on a podcast"
QWEN_VOICES = {"A": "Vivian", "B": "Ryan"}
KOKORO_VOICES = {"A": "af_heart", "B": "am_michael"}


def style_notes(turns: list[tuple[int | str, str, str]]) -> dict[int, str]:
    """{S:note} marks in the turns: 1-based turn number -> note (the first mark of a turn)."""
    out = {}
    for i, (_, _, text) in enumerate(turns, 1):
        m = STYLE.search(text)
        if m and m.group(1).strip():
            out[i] = m.group(1).strip()
    return out


def load_notes(text: str) -> dict[int, str]:
    """Style notes per turn from a TSV: "turn<TAB>note" (turn = 1-based number in dialogue order). Blank lines, '#' comments
    and a header line whose first field is not a number are skipped. Raises ValueError on a malformed line or a repeated turn."""
    out: dict[int, str] = {}
    for no, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.split("\t")]
        if not parts[0].isdigit():
            if no == 1 or not out:
                continue                       # header line
            raise ValueError(f"notes line {no}: the first field must be a turn number: {line[:60]}")
        if len(parts) < 2 or not parts[1]:
            raise ValueError(f"notes line {no}: turn {parts[0]} has no note")
        t = int(parts[0])
        if t in out:
            raise ValueError(f"notes line {no}: turn {t} has a second note")
        out[t] = parts[1]
    return out


def qwen_requests(spoken: list[tuple[int | str, str, str]], voices: dict[str, str], notes: dict[int, str],
                  default_note: str, seed: int, language: str = "English") -> list[dict]:
    """One audiocpp request per turn (spoken = (section, speaker, prepared text)); the id is a content hash, so a request's
    output <id>.wav is its cache file."""
    reqs = []
    for i, (_, spk, text) in enumerate(spoken, 1):
        note = notes.get(i, default_note)
        key = hashlib.sha256(f"qwen|{text}|{voices[spk]}|{note}|{seed}|{language}".encode()).hexdigest()[:16]
        reqs.append({"id": key, "text": text, "language": language, "speaker": voices[spk], "instruct": note, "seed": seed})
    return reqs


SR = 24000
FRAME = 240                 # 10 ms at 24 kHz
SILENCE_DB = 35             # a frame this far below the turn's loudest frame counts as silence


def read_wav(path: Path):
    """16-bit mono 24 kHz samples (the format audiocpp writes), as array('h')."""
    import wave
    from array import array
    with wave.open(str(path)) as w:
        if (w.getframerate(), w.getnchannels(), w.getsampwidth()) != (SR, 1, 2):
            raise ValueError(f"{path}: need 24 kHz mono 16-bit, got {w.getframerate()} Hz, {w.getnchannels()} ch")
        x = array("h")
        x.frombytes(w.readframes(w.getnframes()))
    if sys.byteorder == "big":
        x.byteswap()
    return x


def write_wav(path: Path, x) -> None:
    import wave
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(x.tobytes())


def frame_db(x) -> list[float]:
    """Level of each 10 ms frame in dBFS (-120 for digital silence)."""
    import math
    out = []
    for i in range(0, len(x) - FRAME + 1, FRAME):
        ms = sum(v * v for v in x[i:i + FRAME]) / FRAME / (32768.0 ** 2)
        out.append(10 * math.log10(ms) if ms > 1e-12 else -120.0)
    return out


def speech_level_db(x) -> float:
    """RMS level in dBFS over the speech frames only (within SILENCE_DB of the loudest frame), so pauses don't lower it."""
    import math
    db = frame_db(x)
    if not db:
        return -120.0
    top = max(db)
    speech = [10 ** (d / 10) for d in db if d > top - SILENCE_DB]
    return 10 * math.log10(sum(speech) / len(speech))


def tidy_turn(x, edge: float = 0.03, pause_from: float = 0.3, keep: float = 0.5):
    """Trim the silence at both ends of a turn to `edge` seconds, and shorten the pauses inside it: the part of a pause beyond
    `pause_from` seconds is cut to `keep` of its length (0.6 s -> 0.45 s with the defaults). Cuts fall in the middle of a pause."""
    from array import array
    db = frame_db(x)
    if not db:
        return x
    top = max(db)
    loud = [d > top - SILENCE_DB for d in db]
    on = [i for i, v in enumerate(loud) if v]
    first, last = on[0], on[-1]
    e = round(edge * SR / FRAME)
    limit = round(pause_from * SR / FRAME)
    frames, run = [], []
    for i in list(range(max(0, first - e), min(len(db), last + 1 + e))) + [None]:
        if i is not None and first <= i <= last and not loud[i]:
            run.append(i)
            continue
        if len(run) > limit:
            n = limit + round((len(run) - limit) * keep)
            run = run[:n // 2] + run[len(run) - (n - n // 2):]
        frames += run
        run = []
        if i is not None:
            frames.append(i)
    y = array("h")
    for i in frames:
        y.extend(x[i * FRAME:(i + 1) * FRAME])
    return y


def level_to(x, target_db: float, peak: float = 0.95):
    """Scale a turn so its speech level is target_db, with the gain capped so no sample passes `peak`. Returns (samples, capped)."""
    from array import array
    if not len(x):
        return x, False
    g = 10 ** ((target_db - speech_level_db(x)) / 20)
    top = max(abs(v) for v in x) / 32768.0
    capped = top * g > peak
    if capped:
        g = peak / top
    return array("h", (max(-32768, min(32767, round(v * g))) for v in x)), capped


def join_wavs(ff: str, files: list[tuple[int | str, Path]], turn_gap: float, section_gap: float, out: Path,
              target_db: float = -20.0, pause_from: float = 0.3, keep: float = 0.5, starts: list | None = None) -> int:
    """Join the turn wavs: each turn trimmed with its long pauses shortened (tidy_turn) and brought to the same speech level
    (level_to); silence between turns and a longer one between sections. Returns how many turns the peak cap held lower.
    starts, when given, gets (start, length) in seconds of each file in the joined audio (render_gemini.py's chapters)."""
    from array import array
    y, capped = array("h"), 0
    for k, (sec, wav) in enumerate(files):
        if k:
            gap = section_gap if sec != files[k - 1][0] else turn_gap
            y.extend(array("h", bytes(2 * round(gap * SR))))
        x, c = level_to(tidy_turn(read_wav(wav), pause_from=pause_from, keep=keep), target_db)
        capped += c
        if starts is not None:
            starts.append((len(y) / SR, len(x) / SR))
        y.extend(x)
    if out.suffix.lower() == ".mp3":
        tmp = Path(tempfile.mkdtemp(prefix="dialogue_")) / "joined.wav"
        write_wav(tmp, y)
        subprocess.run([ff, "-hide_banner", "-nostdin", "-y", "-i", str(tmp), "-c:a", "libmp3lame", "-q:a", "4", str(out)],
                       capture_output=True)
        tmp.unlink()
    else:
        write_wav(out, y)
    return capped


def render_qwen(a, turns, P, tables, words_ok, out_dir: Path, M, ff: str) -> None:
    import json
    import time
    cli, model = Path(a.qwen_cli).expanduser(), Path(a.qwen_model).expanduser()
    if not cli.exists() or not model.exists():
        sys.exit(f"--engine qwen needs audiocpp_cli ({cli}) and the CustomVoice model ({model}); see intonation-task.md")
    notes: dict[int, str] = style_notes(turns)       # {S:...} marks in the dialogue; a --notes file overrides them
    if a.notes:
        try:
            notes.update(load_notes(Path(a.notes).expanduser().read_text(encoding="utf-8-sig")))
        except (ValueError, OSError) as e:
            sys.exit(f"{a.notes}: {e}")
        extra = sorted(t for t in notes if t > len(turns))
        if extra:
            sys.exit(f"{a.notes}: turn(s) {extra} beyond the dialogue's {len(turns)} turns")
    voices = {"A": a.voice_a, "B": a.voice_b}
    spoken = [(sec, spk, " ".join(P.prepare(text, tables, words_ok).split())) for sec, spk, text in turns]
    reqs = qwen_requests(spoken, voices, notes, a.note, a.seed)
    parts = Path(a.cache).expanduser() if a.cache else out_dir / "qwen_parts"
    parts.mkdir(parents=True, exist_ok=True)
    todo = list({r["id"]: r for r in reqs if not (parts / f"{r['id']}.wav").exists()}.values())
    if todo:
        seqf = parts / "requests.json"
        seqf.write_text(json.dumps({"requests": todo}, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"rendering {len(todo)} turn(s) with Qwen3-TTS ({len(reqs) - len(todo)} cached)...", flush=True)
        t0 = time.time()
        subprocess.run([str(cli), "--task", "tts", "--family", "qwen3_tts", "--model", str(model), "--backend", a.qwen_backend,
                        "--device", "0", "--threads", str(a.threads), "--request-sequence", str(seqf), "--out-dir", str(parts),
                        "--log-file", str(parts / "qwen.log")], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        missing = [r for r in todo if not (parts / f"{r['id']}.wav").exists()]
        if missing:            # audiocpp may exit non-zero after writing every file, so the files decide
            sys.exit(f"audiocpp_cli did not write {len(missing)} turn(s), first: {missing[0]['text'][:60]} (log: {parts / 'qwen.log'})")
        print(f"rendered in {(time.time() - t0) / 60:.1f} min")
    final = Path(a.out).expanduser() if a.out else out_dir / "dialogue.mp3"
    final.parent.mkdir(parents=True, exist_ok=True)
    capped = join_wavs(ff, [(sec, parts / f"{r['id']}.wav") for (sec, _, _), r in zip(spoken, reqs)], a.gap, a.section_gap,
                       final, a.level, a.pause_from, a.pause_keep)
    if not final.exists():
        sys.exit("ffmpeg failed to join the turns")
    print(f"wrote {final}: {M.duration(str(final)) / 60:.1f} min, {len(turns)} turns "
          f"(A = {a.voice_a}, B = {a.voice_b}, {len(notes)} turn note(s), other turns '{a.note}', engine qwen; "
          f"every turn at {a.level} dBFS speech level" + (f", {capped} held lower by the peak cap" if capped else "")
          + f"; gaps {a.gap}/{a.section_gap} s)")


def main() -> None:
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    M = _load("merge_mp3")

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("work")
    ap.add_argument("--file", help="dialogue file (default WORK/dialogue/dialogue.txt)")
    ap.add_argument("--voice-a", help="host A's voice (default af_heart; Vivian with --engine qwen)")
    ap.add_argument("--voice-b", help="host B's voice (default am_michael; Ryan with --engine qwen)")
    ap.add_argument("--speed", type=float, default=1.0)
    ap.add_argument("--gap", type=float, help="seconds of silence between turns (default 0.35; 0.25 with --engine qwen, "
                    "whose turns are trimmed to 0.03 s of edge silence)")
    ap.add_argument("--section-gap", type=float, help="seconds of silence between sections (default 0.9; 0.7 with --engine qwen)")
    ap.add_argument("--models", default="~/StudyAudio", help="folder holding kokoro-v1.0.onnx and voices-v1.0.bin")
    ap.add_argument("--engine", choices=["speak", "cli", "qwen"], default="speak",
                    help="speak = tools/speak.py, all turns in one run (model loaded once, whole sentences); cli = kokoro-tts per turn; "
                         "qwen = Qwen3-TTS CustomVoice (audio.cpp), a style note per turn")
    ap.add_argument("--note", default=QWEN_NOTE, help="qwen: style note for turns without their own note")
    ap.add_argument("--notes", help="qwen: TSV of style notes per turn, 'turn<TAB>note' (1-based turn number)")
    ap.add_argument("--seed", type=int, default=1, help="qwen: sampling seed")
    ap.add_argument("--qwen-cli", default=QWEN_CLI)
    ap.add_argument("--qwen-model", default=QWEN_MODEL)
    ap.add_argument("--qwen-backend", default="vulkan")
    ap.add_argument("--threads", type=int, default=12)
    ap.add_argument("--out", help="qwen: output file (.mp3 or .wav; default WORK/audio_dialogue/dialogue.mp3)")
    ap.add_argument("--cache", help="qwen: folder for the per-turn wavs (default WORK/audio_dialogue/qwen_parts)")
    ap.add_argument("--level", type=float, default=-20.0, help="qwen: speech level of every turn, dBFS (both hosts the same)")
    ap.add_argument("--pause-from", type=float, default=0.3, help="qwen: pauses inside a turn longer than this (s) are shortened")
    ap.add_argument("--pause-keep", type=float, default=0.5, help="qwen: share of a long pause's excess that is kept (1 = no change)")
    a = ap.parse_args()
    defaults = QWEN_VOICES if a.engine == "qwen" else KOKORO_VOICES
    a.voice_a = a.voice_a or defaults["A"]
    a.voice_b = a.voice_b or defaults["B"]
    if a.gap is None:
        a.gap = 0.25 if a.engine == "qwen" else 0.35
    if a.section_gap is None:
        a.section_gap = 0.7 if a.engine == "qwen" else 0.9

    work = Path(a.work).expanduser()
    src = Path(a.file) if a.file else work / "dialogue" / "dialogue.txt"
    try:
        turns = parse_dialogue(src.read_text(encoding="utf-8-sig"))
    except ValueError as e:
        sys.exit(f"{src}: {e}")
    P = _load("prepare_tts")
    tables = P.load_table(HERE / "pronunciations.tsv") + P.load_table(work / "pronunciations.tsv")
    f = work / "acronym_words.txt"
    words_ok = {w.strip().lower() for w in f.read_text(encoding="utf-8").splitlines() if w.strip()} if f.exists() else set()

    out_dir = work / "audio_dialogue"
    if a.engine == "speak":
        render_speak(a, work, turns, P, tables, words_ok, out_dir, M)
        return
    if a.engine == "qwen":
        render_qwen(a, turns, P, tables, words_ok, out_dir, M, ff)
        return
    parts = out_dir / "parts"
    parts.mkdir(parents=True, exist_ok=True)
    models = Path(a.models).expanduser()
    voice = {"A": a.voice_a, "B": a.voice_b}
    files: list[tuple[int, Path]] = []
    done = 0
    for i, (sec, spk, text) in enumerate(turns, 1):
        spoken = P.prepare(text, tables, words_ok).strip()
        key = hashlib.sha256(f"{spoken}|{voice[spk]}|{a.speed}".encode()).hexdigest()[:16]
        mp3 = parts / f"{key}.mp3"
        if not mp3.exists():
            txt = parts / f"{key}.txt"
            txt.write_text(spoken + "\n", encoding="utf-8")
            print(f"turn {i}/{len(turns)} [{section_label(sec)}] {spk} ({voice[spk]})", flush=True)
            r = subprocess.run(["kokoro-tts", str(txt.resolve()), str(mp3.resolve()), "--voice", voice[spk],
                                "--speed", str(a.speed), "--format", "mp3"], cwd=str(models),
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if r.returncode or not mp3.exists():
                sys.exit(f"kokoro-tts failed on turn {i} ({spk}): {text[:60]}")
            done += 1
        files.append((sec, mp3))
    print(f"rendered {done} turn(s), {len(turns) - done} unchanged (cached)")

    tmp = Path(tempfile.mkdtemp(prefix="dialogue_"))
    gaps = {}
    for name, secs in (("turn", a.gap), ("section", a.section_gap)):
        g = tmp / f"{name}.mp3"
        subprocess.run([ff, "-hide_banner", "-nostdin", "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", str(secs),
                        "-c:a", "libmp3lame", "-q:a", "4", str(g)], capture_output=True)
        gaps[name] = g
    seq: list[Path] = []
    for k, (sec, mp3) in enumerate(files):
        if k:
            seq.append(gaps["section"] if sec != files[k - 1][0] else gaps["turn"])
        seq.append(mp3)
    lst = tmp / "list.txt"
    lst.write_text("".join(f"file '{p.resolve().as_posix()}'\n" for p in seq), encoding="utf-8")
    final = out_dir / "dialogue.mp3"
    M.run(["-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-ar", "24000", "-ac", "1", "-c:a", "libmp3lame", "-q:a", "4", str(final)])
    if not final.exists():
        sys.exit("ffmpeg failed to write the dialogue mp3")
    print(f"wrote {final}: {M.duration(str(final)) / 60:.1f} min, {len(turns)} turns "
          f"(A = {a.voice_a}, B = {a.voice_b}, speed {a.speed})")


if __name__ == "__main__":
    main()
