#!/usr/bin/env python3
"""Speak text with Kokoro directly (the kokoro_onnx library), instead of the kokoro-tts command line. Free, local.

Why (measured and read in the code, 2026-11-21; details in research.md "Voice tone"):
  - kokoro-tts joins the whole file into one line, cuts it into ~1,000-character chunks at full stops, and kokoro_onnx then cuts
    each chunk again at ANY punctuation (a comma too) once it passes 510 phonemes. Every piece is trimmed and glued on with no
    gap, so the intonation can restart in the middle of a sentence, and paragraph breaks are lost.
  - Kokoro chooses its speaking style from the length of the piece (the voice file holds one style per phoneme count).
    The model's author says voices sound best at 100-200 phonemes, weak under about 20 and rushed above about 400.
    The command line sends pieces of 400-510 phonemes.
This renderer cuts only between whole sentences, packs sentences of one paragraph into pieces of about 100-250 phonemes, keeps
paragraph breaks, loads the model once, caches every piece by content, and supports voice blends ("af_heart:60,af_bella:40")
and sound/prosody splits ("am_michael/am_fenrir": the sound of the first voice, the intonation of the second).

Run it with the Python that has kokoro_onnx (the kokoro-tts uv tool). run_pipeline.py and render_dialogue.py find it for you:
    <kokoro python> tools/speak.py --jobs jobs.json --out out.wav [--models ~/StudyAudio] [--cache DIR]
jobs.json: [{"text": "...", "voice": "af_heart", "speed": 1.0, "after": 0.6}, ...]   ("after" = seconds of silence after it)
or, for one plain prepared text file:
    <kokoro python> tools/speak.py --text in.txt --out out.wav --voice af_heart [--speed 1.0]
The output is a 24 kHz mono WAV (or mp3 when --out ends in .mp3 and an ffmpeg is found).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

SR = 24000
MAX_TOKENS = 500          # hard limit of the model is 510
PACK_TARGET = 250         # pack sentences up to this many phonemes into one piece
SENTENCE_GAP = 0.30       # seconds between two pieces inside a paragraph
PARAGRAPH_GAP = 0.65      # seconds between paragraphs
SENT_END = re.compile(r"(?:(?<=[.!?…])|(?<=[.!?…][\"”’)]))\s+(?=[\"“‘(A-Z0-9])")


def kokoro_python() -> str | None:
    """The python.exe of the kokoro-tts uv tool (it has kokoro_onnx, numpy, soundfile, librosa)."""
    env = os.environ.get("KOKORO_PYTHON")
    if env and Path(env).exists():
        return env
    try:
        tool_dir = subprocess.run(["uv", "tool", "dir"], capture_output=True, text=True).stdout.strip()
    except OSError:
        return None
    for rel in ("kokoro-tts/Scripts/python.exe", "kokoro-tts/bin/python"):
        p = Path(tool_dir) / rel
        if p.exists():
            return str(p)
    return None


def find_ffmpeg() -> str | None:
    if os.environ.get("FFMPEG"):
        return os.environ["FFMPEG"]
    try:
        import imageio_ffmpeg  # type: ignore
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        pass
    if shutil.which("ffmpeg"):
        return shutil.which("ffmpeg")
    try:
        cache = subprocess.run(["uv", "cache", "dir"], capture_output=True, text=True).stdout.strip()
        hits = sorted(Path(cache).rglob("imageio_ffmpeg/binaries/ffmpeg*"))
        return str(hits[-1]) if hits else None
    except OSError:
        return None


def sentences(paragraph: str) -> list[str]:
    return [s.strip() for s in SENT_END.split(paragraph.strip()) if s.strip()]


def pack(sents: list[str], count, target: int = PACK_TARGET, limit: int = MAX_TOKENS) -> list[str]:
    """Join whole sentences into pieces of at most `target` phonemes (count = phoneme counter). A sentence that alone is
    over `limit` is cut at the comma, semicolon or dash nearest its middle (rare: the lint keeps sentences under 35 words)."""
    pieces: list[str] = []
    cur, cur_n = [], 0
    for s in sents:
        n = count(s)
        if n > limit:
            if cur:
                pieces.append(" ".join(cur))
                cur, cur_n = [], 0
            pieces.extend(split_long(s, count, limit))
            continue
        if cur and cur_n + n + 1 > target:
            pieces.append(" ".join(cur))
            cur, cur_n = [], 0
        cur.append(s)
        cur_n += n + 1
    if cur:
        pieces.append(" ".join(cur))
    return pieces


def split_long(s: str, count, limit: int) -> list[str]:
    if count(s) <= limit:
        return [s]
    marks = [m.end() for m in re.finditer(r"[,;:—–]\s", s)]
    mid = len(s) / 2
    cut = min(marks, key=lambda i: abs(i - mid)) if marks else s.rfind(" ", 0, int(mid)) + 1
    if cut <= 0 or cut >= len(s):
        cut = int(mid)
    return split_long(s[:cut].strip(), count, limit) + split_long(s[cut:].strip(), count, limit)


def plan_text(text: str, voice: str, speed: float, count) -> list[dict]:
    """Prepared plain text -> pieces with the silence that follows each one."""
    jobs: list[dict] = []
    paras = [p for p in re.split(r"\n\s*\n", text) if p.strip()]
    for pi, para in enumerate(paras):
        lines = [ln.strip() for ln in para.splitlines() if ln.strip()]
        pieces = pack(sentences(" ".join(lines)), count)
        for k, piece in enumerate(pieces):
            last = k == len(pieces) - 1
            jobs.append({"text": piece, "voice": voice, "speed": speed,
                         "after": (PARAGRAPH_GAP if pi < len(paras) - 1 else 0.0) if last else SENTENCE_GAP})
    return jobs


class Speaker:
    def __init__(self, models: Path, cache: Path | None):
        import numpy as np
        from kokoro_onnx import Kokoro
        self.np = np
        self.k = Kokoro(str(models / "kokoro-v1.0.onnx"), str(models / "voices-v1.0.bin"))
        self.cache = cache
        if cache:
            cache.mkdir(parents=True, exist_ok=True)

    def lang(self, voice: str) -> str:
        return "en-gb" if voice.lstrip()[:1] == "b" else "en-us"

    def tokens(self, text: str, voice: str) -> list[int]:
        return self.k.tokenizer.tokenize(self.k.tokenizer.phonemize(text, self.lang(voice)))

    def count_for(self, voice: str):
        return lambda s: len(self.tokens(s, voice))

    def style(self, voice: str):
        """'af_heart', a blend 'af_heart:60,af_bella:40', or 'sound/prosody' -> style table [510, 1, 256].
        'am_michael/am_fenrir' keeps the first half of am_michael's style (the decoder: how the voice sounds) and takes the second
        half from am_fenrir (the prosody predictor: pitch and timing). Measured: pitch range 8.0 -> 13.3 semitones, still a male
        voice; the prosody side sets the pitch level, so a female prosody makes a male voice sound female (research.md)."""
        if "/" in voice:
            sound, prosody = (self.style(v) for v in voice.split("/", 1))
            out = sound.copy()
            out[..., 128:] = prosody[..., 128:]
            return out
        parts = [p.strip() for p in voice.split(",") if p.strip()]
        if len(parts) == 1 and ":" not in parts[0]:
            return self.k.voices[parts[0]]
        total, mix = 0.0, None
        for p in parts:
            name, _, w = p.partition(":")
            w = float(w or 1)
            v = self.k.voices[name] * w
            mix = v if mix is None else mix + v
            total += w
        return mix / total

    def piece(self, text: str, voice: str, speed: float):
        np = self.np
        key = hashlib.sha256(f"v1|{text}|{voice}|{speed}".encode()).hexdigest()[:20]
        f = self.cache / f"{key}.npy" if self.cache else None
        if f and f.exists():
            return np.load(f)
        import librosa
        toks = self.tokens(text, voice)[:MAX_TOKENS]
        style = self.style(voice)[len(toks)]
        audio = self.k.sess.run(None, dict(tokens=[[0, *toks, 0]], style=style,
                                           speed=np.ones(1, dtype=np.float32) * speed))[0]
        audio, _ = librosa.effects.trim(audio, top_db=50)
        audio = audio.astype(np.float32)
        if f:
            np.save(f, audio)
        return audio

    def render(self, jobs: list[dict], progress: bool = True):
        np = self.np
        out = []
        for i, j in enumerate(jobs, 1):
            if progress and i % 10 == 0:
                print(f"  piece {i}/{len(jobs)}", flush=True)
            out.append(self.piece(j["text"], j["voice"], float(j.get("speed", 1.0))))
            gap = float(j.get("after", 0.0))
            if gap > 0:
                out.append(np.zeros(int(SR * gap), dtype=np.float32))
        y = np.concatenate(out) if out else np.zeros(1, dtype=np.float32)
        peak = float(np.abs(y).max()) or 1.0
        return y * min(1.0, 0.95 / peak)


def write_audio(y, out: Path) -> None:
    import soundfile as sf
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.suffix.lower() != ".mp3":
        sf.write(str(out), y, SR)
        return
    ff = find_ffmpeg()
    if not ff:
        sys.exit("no ffmpeg found for mp3 output (set FFMPEG, or write .wav)")
    wav = out.with_suffix(".tmp.wav")
    sf.write(str(wav), y, SR)
    r = subprocess.run([ff, "-hide_banner", "-nostdin", "-y", "-i", str(wav), "-ac", "1", "-c:a", "libmp3lame", "-q:a", "4",
                        str(out)], capture_output=True)
    wav.unlink(missing_ok=True)
    if r.returncode or not out.exists():
        sys.exit(f"ffmpeg failed: {r.stderr.decode('utf-8', 'replace')[-400:]}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--jobs", help="JSON list of pieces: text, voice, speed, after")
    src.add_argument("--text", help="one prepared plain-text file (paragraphs separated by blank lines)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--voice", default="af_heart")
    ap.add_argument("--speed", type=float, default=1.0)
    ap.add_argument("--models", default="~/StudyAudio")
    ap.add_argument("--cache", help="folder for cached pieces (default: next to --out, in .speak_cache)")
    ap.add_argument("--plan", action="store_true", help="only print the pieces and their phoneme counts")
    a = ap.parse_args()
    out = Path(a.out)
    cache = Path(a.cache) if a.cache else out.parent / ".speak_cache"
    sp = Speaker(Path(a.models).expanduser(), cache)
    if a.jobs:
        jobs = json.loads(Path(a.jobs).read_text(encoding="utf-8"))
        # a job may hold several sentences: cut it into packed pieces of one voice, keeping its trailing silence
        flat = []
        for j in jobs:
            ps = pack(sentences(j["text"]), sp.count_for(j["voice"]))
            for k, p in enumerate(ps):
                flat.append({**j, "text": p, "after": j.get("after", 0.0) if k == len(ps) - 1 else SENTENCE_GAP})
        jobs = flat
    else:
        jobs = plan_text(Path(a.text).read_text(encoding="utf-8-sig"), a.voice, a.speed, sp.count_for(a.voice))
    if a.plan:
        for j in jobs:
            print(f"{len(sp.tokens(j['text'], j['voice'])):>4}  {j['voice']:<12} +{j['after']:.2f}s  {j['text'][:70]}")
        return
    y = sp.render(jobs)
    write_audio(y, out)
    print(f"wrote {out}: {len(y) / SR / 60:.1f} min from {len(jobs)} pieces")


if __name__ == "__main__":
    main()
