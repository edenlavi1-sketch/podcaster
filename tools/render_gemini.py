# /// script
# requires-python = ">=3.10"
# dependencies = ["imageio-ffmpeg"]
# ///
"""Render a step-7 dialogue (or some of its sections) with Gemini's cloud TTS: both hosts in one request, so the turns flow like
a conversation. Needs only imageio-ffmpeg (for mp3 output) and a Gemini API key (free from Google AI Studio). Sends the dialogue text to Google:
on the free tier Google may use it and its reviewers may read it.

    uv run tools/render_gemini.py DIALOGUE.txt --key-file KEY.txt [--sections B0,B1] [--voice-a Sulafat --voice-b Achird]
                                  [--note "..."] [--model gemini-3.8-flash-tts] [--out OUT.wav|.mp3]
    uv run tools/render_gemini.py --list-models --key-file KEY.txt     (the TTS models this key can use)

Backup keys (optional): GEMINI_API_KEY_2, GEMINI_API_KEY_3, ... in .env, or one key per line in --key-file; they are used in
order, so when one key is refused (its limit reached, or it stops working) a long render goes on with the next. The key comes from --key-file, else GEMINI_API_KEY: from the environment or from a .env file (the current folder's, then the
repo's; copy .env.example to .env). It is never printed. PODCASTER_OUTPUT in .env sets where the audio goes by default. .env can also set the defaults below (GEMINI_MODEL, GEMINI_VOICE_A/B,
AUDIOCPP_CLI, CANARY_MODEL, CRISPERWHISPER_MODEL); a real environment variable wins over .env, a command-line option over both.
DIALOGUE.txt is the render_dialogue.py format ([Bn] sections, "A: ..." / "B: ..." turns, optional [KEYS]); each turn is prepared
for speech with tools/prepare_tts.py (--language he, the default when the text has Hebrew letters, and --language ar, the
default when it has Arabic letters: sent as written; markup such as {T:..} and {S:..} is never sent).
Whole sections are packed into requests of up to --chunk-chars characters (the free tier counts requests per day; a longer
section is split by turns; --per-section for one request per section). Each turn's text is sent word for word with a style: the turn's {S:note} mark, else --note.
Each request's audio is cached by content (--cache, default OUT's folder/gemini_parts/<hash>.wav), so a re-run only pays for
changed requests; the key is needed only when a request isn't cached. Sections are joined with --section-gap of extra silence.

Controversy meter: a {C:NN} mark (1-100, optionally {C:NN|idea}) at the start of the turn where an idea begins rates how
controversial that idea is (skills/flow-step7-dialogue.md, CONTROVERSY). The score holds for the following turns of the same
section until the next mark, and sets the turn's style to one short phrase (CONTROVERSY_STYLES: settled facts matter-of-fact,
disputed ideas engaged and probing, always calm). A turn's own {S:note} wins over it; --no-controversy ignores the marks. OUT.controversy.txt
lists every rated idea with its score.

--check transcribes each chunk twice (local, through audio.cpp: Canary 180M Flash for English, CrisperWhisper for Hebrew),
the second time on a slightly changed copy, lines both transcripts up with the script, and writes OUT.check.txt: every differing word with its turn, host and
rough time. BOTH = heard in both passes (likely real: listen there); one = a single pass (likely a transcriber slip).
Takes about 10-20 s per minute of English audio, about 1.5 min per minute of Hebrew; transcripts are cached next to the chunk wavs.

Per-turn loudness (default; --no-split levels whole requests): CrisperWhisper aligns the script to each request's audio
(about 0.5x real time on the Vulkan GPU), the audio is cut halfway through each pause between turns (Gemini's own pauses
are kept), and every turn is brought to --level, so both hosts are equally loud. Skipped, with a note, if the model is missing.
"""
from __future__ import annotations

import argparse
import base64
import difflib
import hashlib
import http.client
import importlib.util
import json
import os
import re
import ssl
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).parent


def _env_module():
    spec = importlib.util.spec_from_file_location("podcaster_env", HERE / "podcaster_env.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ENV = _env_module()
load_env = ENV.load_env          # .env settings (tools/podcaster_env.py); a real environment variable wins
load_env()
API = "https://generativelanguage.googleapis.com/v1beta"
HEBREW = re.compile(r"[א-ת]")
ARABIC = re.compile(r"[\u0621-\u064a]")      # Arabic: added 2026-12-23, untested (no full render or --check yet)
MODEL = os.environ.get("GEMINI_MODEL") or "gemini-3.8-flash-tts"
VOICES = {"A": os.environ.get("GEMINI_VOICE_A") or "Sulafat",   # Google's labels: Sulafat "warm" (female),
          "B": os.environ.get("GEMINI_VOICE_B") or "Achird"}    # Achird "friendly" (male)
LABELS = {"A": "Speaker1", "B": "Speaker2"}      # names used in the transcript; never spoken
ASR_CLI = os.environ.get("AUDIOCPP_CLI") or "~/StudyAudio/engines/audiocpp/vulkan/audiocpp_cli.exe"
ASR_MODEL = os.environ.get("CANARY_MODEL") or "~/StudyAudio/engines/models/canary-180m-flash"
ALIGN_MODEL = os.environ.get("CRISPERWHISPER_MODEL") or "~/StudyAudio/engines/models/crisperwhisper-2"
# Google's guide (2026-12): style = a short delivery phrase, reused across turns; no scene, persona, names, gender or
# meta-instructions ("keep the same timbre"): longer style text makes the voice drift. Momentary sounds go inline as tags.
NOTE = "calm, warm and relaxed"
CONTROVERSY = re.compile(r"\{C:\s*(\d{1,3})\s*(?:\|([^}]*))?\}")
# (top of band, what is added to the base style). Mild shifts on purpose: hours of listening, calm but not flat.
CONTROVERSY_STYLES = [          # (top of band, the whole style for the turn): short, mild, calm at every level
    (20, "calm and matter-of-fact"),
    (40, "calm and relaxed, lightly curious"),
    (60, "thoughtful, a little slower"),
    (80, "engaged and a little skeptical"),
    (100, "engaged and probing, a hint of tension"),
]


def controversy_style(score: int) -> str:
    """The style for a 1-100 controversy score: one short phrase (a band of CONTROVERSY_STYLES), used as the whole style."""
    score = max(1, min(100, score))
    return next(text for top, text in CONTROVERSY_STYLES if score <= top)


def controversy_scores(turns: list[tuple]) -> tuple[dict[int, int], list[tuple[int, object, int, str]]]:
    """turns = [(section, speaker, text)] -> ({1-based turn: score}, [(turn, section, score, idea label)] for each mark).
    A mark's score holds for the following turns of its section until the next mark; a new section starts unrated."""
    scores: dict[int, int] = {}
    ideas: list[tuple[int, object, int, str]] = []
    current, sec_now = None, object()
    for no, (sec, _spk, text) in enumerate(turns, 1):
        if sec != sec_now:
            current, sec_now = None, sec
        m = CONTROVERSY.search(text)
        if m:
            value = int(m.group(1))
            if not 1 <= value <= 100:
                raise ValueError(f"turn {no}: controversy score {value} is outside 1-100")
            current = value
            ideas.append((no, sec, value, (m.group(2) or "").strip()))
        if current is not None:
            scores[no] = current
    return scores, ideas


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def chunk_turns(turns: list, max_chars: int) -> list[list]:
    """Split a section's turns (speaker, text, style) into runs of at most max_chars characters of text; a longer single
    turn stays whole."""
    out: list[list] = []
    cur: list = []
    size = 0
    for t in turns:
        n = len(t[1])
        if cur and size + n > max_chars:
            out.append(cur)
            cur, size = [], 0
        cur.append(t)
        size += n
    if cur:
        out.append(cur)
    return out


def pack_sections(sections: list[list], max_chars: int) -> list[list]:
    """Requests from sections of turns: whole sections are packed together while they fit in max_chars characters of text
    (fewer requests: the free tier counts requests per day); a section longer than that is split by turns (chunk_turns)."""
    out: list[list] = []
    cur: list = []
    size = 0
    for sec in sections:
        n = sum(len(t[1]) for t in sec)
        if cur and size + n > max_chars:
            out.append(cur)
            cur, size = [], 0
        if n <= max_chars:
            cur += sec
            size += n
            continue
        pieces = chunk_turns(sec, max_chars)
        out += pieces[:-1]
        cur, size = list(pieces[-1]), sum(len(t[1]) for t in pieces[-1])
    if cur:
        out.append(cur)
    return out


# Gemini's inline audio tags (speech guide, 2026-12): English, in angle brackets, at the word where the sound happens, also in a
# Hebrew transcript. A calm podcast uses only the first few; the rest are listed so a typo can be told from a real tag.
CALM_TAGS = ("short pause", "long pause", "breath", "chuckle", "chuckles", "sigh", "sighs", "laugh", "exhales")
OTHER_TAGS = ("argh", "heavy breath", "cackle", "cheer", "cough", "cry", "gasp", "giggle", "groan", "growl", "grunt", "grr", "hiss",
              "laughter", "moan", "pant", "pff", "phew", "scream", "shout", "shriek", "sneeze", "snicker", "snort", "sob",
              "throat-clearing", "tsk", "whimper", "whispers", "whispering", "yawn")
AUDIO_TAG = re.compile(r"<([^<>]{1,40})>")
SOUND_EVENT = re.compile(r"\[[^\[\]]{1,40}\]")      # a transcriber's label for a non-speech sound


def heard_text(text: str) -> str:
    """A turn as the listener hears its words: inline audio tags removed (they are sounds, not words)."""
    return " ".join(AUDIO_TAG.sub(" ", text).split())


def tag_warnings(turns: list[tuple]) -> list[str]:
    """Tags Gemini doesn't list (likely typos, which it may read aloud), and loud tags in a calm podcast."""
    out = []
    for no, (_sec, _spk, text) in enumerate(turns, 1):
        for tag in AUDIO_TAG.findall(text):
            t = tag.strip().lower()
            if t not in CALM_TAGS and t not in OTHER_TAGS:
                out.append(f"turn {no}: <{tag}> is not a Gemini audio tag (it may be read aloud)")
            elif t in OTHER_TAGS:
                out.append(f"turn {no}: <{tag}> is louder than the calm podcast style (calm tags: {', '.join(CALM_TAGS)})")
    return out


def request_body(model: str, chunk: list, voices: dict[str, str], seed: int | None = None,
                 normalization: str | None = None) -> dict:
    """Interactions API request: one text part per turn, its speaker and style in a speech_metadata annotation (the text
    itself is read verbatim, so no stage directions go in it)."""
    return {
        "model": model,
        "input": [{"type": "user_input", "content": [
            {"type": "text", "text": text,
             "annotations": [{"type": "speech_metadata", "speaker": LABELS[spk], "style": style}]}
            for spk, text, style in chunk]}],
        "response_format": {"type": "audio", "mime_type": "audio/l16", "sample_rate": 24000},
        "generation_config": {"speech_config": {"speakers": [{"speaker": LABELS[s], "voice": voices[s]} for s in ("A", "B")],
                                                **({"text_normalization": normalization} if normalization else {})},
                              **({"seed": seed} if seed is not None else {})},
    }


def pcm_from_response(resp: dict) -> bytes:
    """The audio bytes (16-bit PCM, 24 kHz mono) from an interaction: every base64 'data' field in its steps, in order."""
    found: list[bytes] = []

    def walk(o):
        if isinstance(o, dict):
            if isinstance(o.get("data"), str) and "audio" in str(o.get("mime_type", o.get("mimeType", o.get("type", "audio")))):
                found.append(base64.b64decode(o["data"]))
                return
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(resp.get("steps", resp.get("outputs", resp)))
    if not found:
        raise ValueError(f"no audio in the response (keys: {sorted(resp)}; status: {resp.get('status')})")
    pcm = b"".join(found)
    if pcm[:4] == b"RIFF":                       # a full wav came back: drop its header
        i = pcm.find(b"data")
        pcm = pcm[i + 8:]
    return pcm


class DailyLimit(Exception):
    """The key's free-tier daily request cap is used up; args[0] = Google's 'retry in' text, or ''."""


def call(url: str, key: str, body: dict | None = None, tries: int = 5) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    for i in range(tries):
        req = urllib.request.Request(url, data=data, headers={"x-goog-api-key": key, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=600) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            msg = e.read().decode(errors="replace")[:500]
            if e.code == 429 and "per day" in msg:
                # the free tier's daily cap (10 requests a day for gemini-3.8-flash-tts, 2026-12): retrying can't help
                left = re.search(r"retry in ((?:\d+h)?(?:\d+m)?(?:\d+(?:\.\d+)?s)?)", msg)
                raise DailyLimit(left.group(1) if left else "")
            if e.code in (429, 500, 502, 503, 504) and i + 1 < tries:
                hint = re.search(r"retry in (\d+(?:\.\d+)?)s", msg)
                wait = min(120, float(hint.group(1)) + 1) if hint else 20 * (i + 1)
                print(f"  HTTP {e.code}, retrying in {wait:.0f} s", flush=True)
                time.sleep(wait)
                continue
            sys.exit(f"Gemini API error {e.code}: {msg}")
        except (urllib.error.URLError, http.client.HTTPException, OSError) as e:
            # a dropped connection or a timeout (Wi-Fi gone for a moment, a slow answer): retried like a 5xx (tbd.md S6).
            # A certificate error is not a passing problem (an HTTPS-inspecting antivirus, a wrong clock): it stops at once.
            why = getattr(e, "reason", None) or e
            if isinstance(why, ssl.SSLCertVerificationError):
                sys.exit(f"Gemini API: secure connection refused ({why})")
            if i + 1 < tries:
                wait = 15 * (i + 1)
                print(f"  network problem ({type(why).__name__}: {why}), retrying in {wait} s", flush=True)
                time.sleep(wait)
                continue
            sys.exit(f"Gemini API: no connection after {tries} tries ({type(why).__name__}: {why}). Every finished request is "
                     "cached: run the same command again (in the app: Try again) and it continues where it stopped.")
    sys.exit("Gemini API: out of retries")


SPELLING = {"tyre": "tire", "tyres": "tires", "colour": "color", "behaviour": "behavior", "centre": "center",
            "favour": "favor", "organise": "organize", "recognise": "recognize", "realise": "realize", "okay": "ok"}


HEBREW_SOUND = str.maketrans({"\u05d0": None, "\u05e2": None, "\u05d8": "\u05ea", "\u05e7": "\u05db", "\u05d7": "\u05db",
                              "\u05dd": "\u05de", "\u05df": "\u05e0", "\u05e5": "\u05e6", "\u05e3": "\u05e4", "\u05da": "\u05db",
                              "\u05f3": None, "\u05f4": None})
NIQQUD = re.compile("[\u0591-\u05c7]")


def norm_words(text: str) -> list[str]:
    """Words for comparison: lower case, no punctuation (inner apostrophes kept, hyphens split), British spellings to American.
    Hebrew words are compared by sound: no niqqud, alef and ayin dropped, tet = tav, qof and het = kaf, final letters = plain
    (a transcriber can't tell these apart: עם/אם, בלם/בעלם, מטופלים/מתופלים)."""
    text = NIQQUD.sub("", text.lower().replace("\u2019", "'")).replace("-", " ").replace("\u05be", " ")
    out = []
    for w in re.findall(r"[\w']+", text):
        w = w.strip("'").replace("_", "")
        if re.search("[\u05d0-\u05ea]", w):
            w = w.replace("'", "").translate(HEBREW_SOUND)
        if w:
            out.append(SPELLING.get(w, w))
    return out


def compare(expected: list[tuple[int, str]], heard: list[str]) -> list[dict]:
    """Line up the script's words (turn number, word) with the transcript's words. Returns the differences, each
    {turn, kind (missing / extra / changed), said (script words), heard, at (share of the chunk's transcript, 0-1)}.
    A difference that is only spacing or spelling ("macropractice" / "macro practice", one letter off) is not reported."""
    ew = [w for _, w in expected]
    out = []
    sm = difflib.SequenceMatcher(None, ew, heard, autojunk=False)
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            continue
        e, h = ew[i1:i2], heard[j1:j2]
        if e and h and ("".join(e) == "".join(h) or difflib.SequenceMatcher(None, " ".join(e), " ".join(h)).ratio() >= 0.85):
            continue
        turn = expected[min(i1, len(expected) - 1)][0] if expected else 0
        kind = "changed" if e and h else ("missing" if e else "extra")
        out.append({"turn": turn, "kind": kind, "said": " ".join(e), "heard": " ".join(h), "at": j1 / max(1, len(heard)),
                    "span": set(range(i1, i2)) if e else {i1 - 0.5}})
    return out


def agreed(first: list[dict], second: list[dict], n_words: int) -> list[dict]:
    """Each difference of the first pass, with "sure" = True when the second pass flags at least half of the same script words
    (or the same gap, for an extra word). A transcriber's slip rarely repeats on a second, slightly changed pass.
    A transcript that stops early (missing words up to the chunk's end) counts as a slip unless both passes stop early."""
    def tail(d):
        return d["kind"] == "missing" and max(d["span"]) == n_words - 1
    both_short = any(map(tail, first)) and any(map(tail, second))
    flagged = set().union(*(d["span"] for d in second if both_short or not tail(d))) if second else set()
    out = []
    for d in first:
        sure = len(d["span"] & flagged) * 2 >= len(d["span"]) and (both_short or not tail(d))
        out.append({**d, "sure": sure})
    return out


def transcribe(wav: Path, cli: Path, model: Path, ff: str, variant: int = 0, language: str = "en") -> str:
    """Transcript of a 24 kHz wav (audio.cpp, offline), cached next to the wav: English with Canary 180M Flash (model = its
    folder), any other language with CrisperWhisper (model = its folder, Vulkan; slower, about 0.8x real time here).
    variant 1 transcribes a slightly changed copy (0.4 s of leading silence, 3 dB quieter) as an independent second pass."""
    txt = wav.with_suffix(f".asr{variant or ''}{'' if language == 'en' else '.' + language}.txt")
    if txt.exists():
        return txt.read_text(encoding="utf-8")
    tmp = Path(tempfile.mkdtemp(prefix="asr_"))
    w16 = tmp / "a16.wav"
    change = ["-af", "adelay=400,volume=-3dB"] if variant else []
    subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-i", str(wav), *change, "-ac", "1", "-ar", "16000",
                    "-c:a", "pcm_s16le", str(w16)], check=True)
    out = tmp / "a.txt"
    family, backend = ("canary_asr", ["--backend", "cpu"]) if language == "en" else ("crisperwhisper", ["--backend", "vulkan", "--device", "0"])
    subprocess.run([str(cli), "--task", "asr", "--family", family, "--model", str(model), *backend, "--threads", "12",
                    "--language", language, "--audio", str(w16), "--text-out", str(out)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if not out.exists():
        sys.exit(f"{family} transcription failed on {wav}")
    text = out.read_text(encoding="utf-8").strip()
    txt.write_text(text, encoding="utf-8")
    w16.unlink()
    out.unlink()
    return text


def align(wav: Path, text: str, cli: Path, model: Path, ff: str, language: str) -> list[tuple[float, float]]:
    """(start, end) in seconds of every whitespace-separated word of `text` in the wav: forced alignment with CrisperWhisper
    (audio.cpp, Vulkan; about half real time here). Cached next to the wav as <name>.align.json."""
    cache = wav.with_suffix(".align.json")
    if not cache.exists():
        tmp = Path(tempfile.mkdtemp(prefix="align_"))
        w16 = tmp / "a16.wav"
        subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-i", str(wav), "-ac", "1", "-ar", "16000",
                        "-c:a", "pcm_s16le", str(w16)], check=True)
        out = tmp / "words.json"
        subprocess.run([str(cli), "--task", "align", "--family", "crisperwhisper", "--model", str(model), "--backend", "vulkan",
                        "--device", "0", "--threads", "12", "--language", language, "--audio", str(w16), "--text", text,
                        "--words-out", str(out)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if not out.exists():
            raise ValueError("CrisperWhisper alignment wrote nothing")
        cache.write_text(out.read_text(encoding="utf-8"), encoding="utf-8")
        w16.unlink()
        out.unlink()
    words = json.loads(cache.read_text(encoding="utf-8"))
    return [(w["start_sample"] / 16000, w["end_sample"] / 16000) for w in words]


def turn_cuts(word_counts: list[int], times: list[tuple[float, float]], total: float) -> list[tuple[float, float]]:
    """(start, end) of each turn in a chunk: cut halfway through the pause between one turn's last word and the next turn's
    first word, so each turn keeps its share of Gemini's own pause. ValueError when the word counts don't match the alignment."""
    if sum(word_counts) != len(times):
        raise ValueError(f"{sum(word_counts)} script words but {len(times)} aligned")
    bounds, k = [], 0
    for n in word_counts:
        bounds.append((times[k][0], times[k + n - 1][1]))
        k += n
    cuts = [0.0] + [(bounds[i][1] + bounds[i + 1][0]) / 2 for i in range(len(bounds) - 1)] + [total]
    return [(cuts[i], cuts[i + 1]) for i in range(len(bounds))]


def join_turns(R, ff: str, pieces: list[tuple[object, object]], section_gap: float, out: Path, target_db: float,
               starts: list | None = None) -> int:
    """Join turn audio (section, samples) as cut, each brought to the same speech level (both hosts equally loud), with
    section_gap of extra silence where the section changes. Returns how many turns the peak cap held lower. starts, when
    given, gets (start, length) in seconds of each piece in the joined audio (the chapters, section_times)."""
    from array import array
    y, capped = array("h"), 0
    for k, (sec, x) in enumerate(pieces):
        if k and sec != pieces[k - 1][0]:
            y.extend(array("h", bytes(2 * round(section_gap * R.SR))))
        x, c = R.level_to(x, target_db)
        capped += c
        if starts is not None:
            starts.append((len(y) / R.SR, len(x) / R.SR))
        y.extend(x)
    tmp = Path(tempfile.mkdtemp(prefix="gemini_")) / "joined.wav"
    R.write_wav(tmp, y)
    if out.suffix.lower() == ".mp3":
        subprocess.run([ff, "-hide_banner", "-nostdin", "-y", "-i", str(tmp), "-c:a", "libmp3lame", "-q:a", "4", str(out)],
                       capture_output=True)
    else:
        out.write_bytes(tmp.read_bytes())
    tmp.unlink()
    return capped


def split_and_join(a, R, ff: str, files: list, chunks: list[list], out: Path, starts: list | None = None) -> int | None:
    """Cut every chunk into its turns (forced alignment) and join them at one speech level per turn. None if the aligner
    is missing or a chunk can't be aligned (the caller then levels whole chunks)."""
    cli, model = Path(a.asr_cli).expanduser(), Path(a.align_model).expanduser()
    if not cli.exists() or not model.exists():
        print(f"per-turn loudness skipped: needs audiocpp_cli and CrisperWhisper ({model})")
        return None
    pieces = []
    for (_, wav), chunk in zip(files, chunks):
        x = R.read_wav(wav)
        print(f"aligning {wav.name} ({len(x) / R.SR:.0f} s)...", flush=True)
        try:
            times = align(wav, " ".join(heard_text(t[1]) for t in chunk), cli, model, ff, a.language)
            spans = turn_cuts([len(heard_text(t[1]).split()) for t in chunk], times, len(x) / R.SR)
        except ValueError as e:
            print(f"per-turn loudness skipped: {wav.name}: {e}")
            return None
        for t, (s0, s1) in zip(chunk, spans):
            pieces.append((t[4], x[round(s0 * R.SR):round(s1 * R.SR)]))
    return join_turns(R, ff, pieces, a.section_gap, out, a.level, starts)


def section_times(chunks: list[list], spans: list[tuple[float, float]], per_turn: bool) -> list[dict]:
    """Where each section starts in the joined audio (MP3 chapters, changes-needed-in-code.md C): [{"sec", "start",
    "estimated"}] in order. spans: (start, length) in seconds of each turn (per_turn: exact) or of each request; inside
    a request, a later section's start is estimated from the share of the request's characters before it. Empty when
    the spans don't match the turns or requests."""
    if len(spans) != (sum(len(c) for c in chunks) if per_turn else len(chunks)):
        return []
    timed: list[tuple[tuple, float, bool]] = []   # (turn, start, estimated)
    if per_turn:
        timed = list(zip((t for c in chunks for t in c), (s for s, _ in spans), [False] * len(spans)))
    else:
        for chunk, (s, dur) in zip(chunks, spans):
            total, before = sum(len(t[1]) for t in chunk) or 1, 0
            for k, t in enumerate(chunk):
                timed.append((t, s + dur * before / total, k > 0))
                before += len(t[1])
    out, seen = [], set()
    for t, at, est in timed:
        if t[4] not in seen:
            seen.add(t[4])
            out.append({"sec": t[4], "start": round(at, 2), "estimated": est})
    return out


def write_sections(out: Path, chunks: list[list], spans: list, per_turn: bool, ideas: list) -> Path | None:
    """OUT.sections.json beside the audio: each section's label (B0, B1... KEYS), start in seconds, whether the start is
    estimated, and the names of its ideas ({C:n|name} marks), for the app's chapters and "jump to" list."""
    f = out.with_suffix(".sections.json")
    times = section_times(chunks, spans, per_turn)
    if not times:
        f.unlink(missing_ok=True)   # an older run's times would not fit this audio
        return None
    R = _load("render_dialogue")
    names: dict = {}
    for _no, sec, _score, label in ideas:
        if label:
            names.setdefault(sec, []).append(label)
    total = spans[-1][0] + spans[-1][1]
    data = {"duration": round(total, 2), "sections": [
        {"label": R.section_label(x["sec"]), "start": x["start"], "estimated": x["estimated"], "ideas": names.get(x["sec"], [])}
        for x in times]}
    f.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return f


def mmss(sec: float) -> str:
    return f"{int(sec // 60)}:{int(sec % 60):02d}"


def read_keys(path: str | None = None, env: dict | None = None) -> list[str]:
    """API keys in the order they are used: --key-file (one key per line, # comments), else GEMINI_API_KEY, then
    GEMINI_API_KEY_2, GEMINI_API_KEY_3, ... (any number suffix, in number order) from the environment or .env.
    Empty values and repeats are skipped. Never printed."""
    if path:
        lines = Path(path).expanduser().read_text(encoding="utf-8").splitlines()
        found = [ln.strip() for ln in lines if ln.strip() and not ln.strip().startswith("#")]
    else:
        env = os.environ if env is None else env
        numbered = sorted((int(m.group(1)), v) for k, v in env.items() if (m := re.fullmatch(r"GEMINI_API_KEY_(\d+)", k)))
        found = [env.get("GEMINI_API_KEY", "")] + [v for _, v in numbered]
    keys: list[str] = []
    for k in (k.strip() for k in found):
        if k and k not in keys:
            keys.append(k)
    if not keys:
        sys.exit("no API key: copy .env.example to .env and put your key in it (free at aistudio.google.com/apikey), "
                 "or pass --key-file, or set GEMINI_API_KEY")
    return keys


def read_key(path: str | None) -> str:
    return read_keys(path)[0]


class KeyPool:
    """Backup API keys: requests use one key until it is refused (its limit reached, or it stops working), then the next."""

    def __init__(self, keys: list[str]):
        self.keys, self.i = keys, 0

    def call(self, url: str, body: dict | None = None) -> dict:
        reset = ""
        while self.i < len(self.keys):
            try:
                return call(url, self.keys[self.i], body)
            except DailyLimit as e:
                reset = e.args[0] if e.args else ""
                self.i += 1
                if self.i < len(self.keys):
                    print(f"  key {self.i} of {len(self.keys)}: daily limit reached, switching to key {self.i + 1}", flush=True)
        n = len(self.keys)
        sys.exit(f"Gemini's daily request limit is used up on {'the key' if n == 1 else f'all {n} keys'}"
                 + (f" (resets in {reset})" if reset else "") + ". Every finished request is cached: run the same command "
                 "again after the reset, or add a key (GEMINI_API_KEY_2... in .env), and it continues where it stopped.")


def main() -> None:
    for stream in (sys.stdout, sys.stderr):           # Hebrew in the report lines; the Windows console default can't print it
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dialogue", nargs="?")
    ap.add_argument("--key-file")
    ap.add_argument("--list-models", action="store_true")
    ap.add_argument("--sections", help="comma list of sections to render, e.g. B0,B1 or KEYS (default: all)")
    ap.add_argument("--voice-a", default=VOICES["A"])
    ap.add_argument("--voice-b", default=VOICES["B"])
    ap.add_argument("--note", default=NOTE, help="style for turns without their own {S:note} mark")
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--out", help="output .wav or .mp3 (default: PODCASTER_OUTPUT/<work>_<dialogue>_gemini.mp3 when .env sets "
                    "it, else gemini.mp3 next to the dialogue)")
    ap.add_argument("--cache", help="folder for the per-request wavs (default: OUT's folder/gemini_parts)")
    ap.add_argument("--chunk-chars", type=int, default=3500, help="max text characters per request")
    ap.add_argument("--section-gap", type=float, default=0.7)
    ap.add_argument("--level", type=float, default=-20.0, help="speech level of every chunk, dBFS")
    ap.add_argument("--pronunciations", help="extra pronunciations.tsv (the source's own)")
    ap.add_argument("--language", choices=["he", "ar", "en"], help="he (Hebrew) or ar (Arabic, untested): the text is sent "
                    "as written, markup removed; en: English speech prep with tools/prepare_tts.py. Default: he if the dialogue "
                    "has Hebrew letters, ar if it has Arabic letters, else en")
    ap.add_argument("--per-section", action="store_true", help="one request per section (default: whole sections packed "
                    "into requests of up to --chunk-chars)")
    ap.add_argument("--check", action="store_true", help="transcribe the audio (Canary, local) and list the words that differ "
                    "from the script, per turn -> OUT.check.txt")
    ap.add_argument("--asr-cli", default=ASR_CLI)
    ap.add_argument("--asr-model", default=ASR_MODEL)
    ap.add_argument("--align-model", default=ALIGN_MODEL, help="CrisperWhisper 2.0 GGUF folder (per-turn loudness)")
    ap.add_argument("--no-split", action="store_true", help="level whole requests instead of cutting them into turns")
    ap.add_argument("--seed", type=int, help="generation_config.seed (Google: 'for reproducibility'; its effect on speech is not "
                    "documented). Changes the cache key, so set it before a full render, not after")
    ap.add_argument("--text-normalization", choices=["auto", "enabled", "disabled"],
                    help="speech_config.text_normalization (default: Google's, auto); disabled = read the text exactly as written")
    ap.add_argument("--no-controversy", action="store_true", help="ignore the {C:NN} controversy marks (one style for all)")
    a = ap.parse_args()

    if a.list_models:
        r = call(f"{API}/models?pageSize=1000", read_key(a.key_file))
        names = [m["name"].removeprefix("models/") for m in r.get("models", []) if "tts" in m["name"].lower()]
        print("\n".join(names) or "no TTS models listed for this key")
        return
    if not a.dialogue:
        ap.error("give a dialogue file (or --list-models)")

    R = _load("render_dialogue")
    P = _load("prepare_tts")
    src = Path(a.dialogue).expanduser()
    try:
        turns = R.parse_dialogue(src.read_text(encoding="utf-8-sig"))
    except ValueError as e:
        sys.exit(f"{src}: {e}")
    if not a.language:
        raw = src.read_text(encoding="utf-8-sig")
        a.language = "he" if HEBREW.search(raw) else "ar" if ARABIC.search(raw) else "en"
        print(f"language: {a.language} (from the text; --language to override)")
    tables = P.load_table(HERE / "pronunciations.tsv")
    if a.pronunciations:
        tables += P.load_table(Path(a.pronunciations).expanduser())
    want = [s.strip().upper() for s in a.sections.split(",")] if a.sections else None
    for w in tag_warnings(turns):
        print("note:", w)
    try:
        scores, ideas = ({}, []) if a.no_controversy else controversy_scores(turns)
    except ValueError as e:
        sys.exit(f"{src}: {e}")
    order: list = []
    by_sec: dict = {}
    for no, (sec, spk, text) in enumerate(turns, 1):
        label = R.section_label(sec)
        if want and label not in want:
            continue
        if sec not in by_sec:
            order.append(sec)
            by_sec[sec] = []
        m = R.STYLE.search(text)
        if m and m.group(1).strip():
            style = m.group(1).strip()
        elif no in scores:
            style = controversy_style(scores[no])
        else:
            style = a.note
        spoken = P.prepare(text, tables, set()) if a.language == "en" else P.MARK.sub("", text)
        by_sec[sec].append((spk, " ".join(spoken.split()), style, no, sec))
    if not order:
        sys.exit(f"no turns in sections {a.sections}")

    if a.out:
        out = Path(a.out).expanduser()
    else:   # PODCASTER_OUTPUT from .env, else next to the dialogue
        base = ENV.output_dir()
        out = (base / f"{src.parent.parent.name}_{src.stem}_gemini.mp3") if base else src.parent / "gemini.mp3"
    out.parent.mkdir(parents=True, exist_ok=True)
    rated = [i for i in ideas if not want or R.section_label(i[1]) in want]
    if rated:
        lines = [f"Controversy meter for {src.name} (1 = settled, 100 = sharply contested); the score shapes the style of its turns.",
                 "turn\tsection\tscore\tidea"]
        lines += [f"{no}\t{R.section_label(sec)}\t{score}\t{label or P.MARK.sub("", turns[no - 1][2])[:60]}" for no, sec, score, label in rated]
        out.with_suffix(".controversy.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"controversy: {len(rated)} rated ideas, scores {min(i[2] for i in rated)}-{max(i[2] for i in rated)}")
    parts = Path(a.cache).expanduser() if a.cache else out.parent / "gemini_parts"
    parts.mkdir(parents=True, exist_ok=True)
    voices = {"A": a.voice_a, "B": a.voice_b}
    url = f"{API}/interactions"

    files: list[tuple[object, Path]] = []
    chunks: list[list] = []
    words = 0
    key = None
    if a.per_section:
        requests = [c for sec in order for c in chunk_turns(by_sec[sec], a.chunk_chars)]
    else:
        requests = pack_sections([by_sec[sec] for sec in order], a.chunk_chars)
    for n_req, chunk in enumerate(requests):
        body = request_body(a.model, [t[:3] for t in chunk], voices, a.seed, a.text_normalization)
        chunks.append(chunk)
        words += sum(len(t[1].split()) for t in chunk)
        h = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:16]
        wav = parts / f"{h}.wav"
        if not wav.exists():
            secs = sorted({t[4] for t in chunk}, key=str)
            print(f"[{','.join(R.section_label(x) for x in secs)}] {len(chunk)} turns, {sum(len(t[1]) for t in chunk)} chars -> {a.model}", flush=True)
            if key is None:
                key = KeyPool(read_keys(a.key_file))
                if len(key.keys) > 1:
                    print(f"  {len(key.keys)} API keys: each is used until its daily limit, then the next", flush=True)
            t0 = time.time()
            resp = key.call(url, body)
            try:
                pcm = pcm_from_response(resp)
            except ValueError as e:
                (parts / f"{h}.error.json").write_text(json.dumps(resp, indent=1)[:20000], encoding="utf-8")
                sys.exit(f"{e} (response saved to {parts / f'{h}.error.json'})")
            from array import array
            x = array("h")
            x.frombytes(pcm[: len(pcm) // 2 * 2])
            if sys.byteorder == "big":
                x.byteswap()
            R.write_wav(wav, x)
            (parts / f"{h}.json").write_text(json.dumps(body, ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"  {len(x) / R.SR:.0f} s of audio in {time.time() - t0:.0f} s", flush=True)
        files.append((n_req, wav))

    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    spans: list = []   # (start, length) of each turn or request in OUT: the section starts (chapters)
    capped = None if a.no_split else split_and_join(a, R, ff, files, chunks, out, spans)
    per = "turn"
    if capped is None:
        per, spans = "request", []
        capped = R.join_wavs(ff, files, a.section_gap, a.section_gap, out, a.level, pause_from=10.0, keep=1.0, starts=spans)
    secs = sum(len(R.read_wav(f)) for _, f in files) / R.SR
    print(f"wrote {out}: {secs / 60:.1f} min, {words} words ({words / (secs / 60):.0f} wpm), {len(files)} request(s); "
          f"A = {a.voice_a}, B = {a.voice_b}, model {a.model}" + f"; every {per} at {a.level} dBFS" + (f", {capped} held lower by the peak cap" if capped else ""))
    sections_file = write_sections(out, chunks, spans, per == "turn", ideas)
    if sections_file:
        print(f"section times: {sections_file}")
    if a.check:
        check(a, files, chunks, out, ff)


def check(a, files: list, chunks: list[list], out: Path, ff: str) -> None:
    """Transcribe every chunk and report the words that differ from the script, with the turn and a rough time in OUT."""
    cli = Path(a.asr_cli).expanduser()
    model = Path(a.asr_model if a.language == "en" else a.align_model).expanduser()
    if not cli.exists() or not model.exists():
        sys.exit(f"--check needs audiocpp_cli ({cli}) and {'Canary 180M Flash' if a.language == 'en' else 'CrisperWhisper'} ({model})")
    R = _load("render_dialogue")
    lines, total, sure, start = [], 0, 0, 0.0
    speaker = {}
    for (sec, wav), chunk in zip(files, chunks):
        dur = len(R.read_wav(wav)) / R.SR
        expected = [(t[3], w) for t in chunk for w in norm_words(heard_text(t[1]))]
        speaker.update({t[3]: t[0] for t in chunk})
        # CrisperWhisper writes non-speech sounds as [yawn], [laugh]...: an audio tag's sound, not a word
        passes = [compare(expected, norm_words(SOUND_EVENT.sub(" ", transcribe(wav, cli, model, ff, v, a.language))))
                  for v in (0, 1)]
        total += len(expected)
        for d in agreed(*passes, len(expected)):
            sure += d["sure"]
            lines.append(f"~{mmss(start + d['at'] * dur)}\t{'BOTH' if d['sure'] else 'one'}\tturn {d['turn']} "
                         f"({speaker[d['turn']]})\t{d['kind']}\tscript: {d['said'] or '-'}\theard: {d['heard'] or '-'}")
        start += dur + a.section_gap
    rep = out.with_suffix(".check.txt")
    head = (f"# {out.name}: {total} script words; {sure} difference(s) heard in BOTH transcription passes (likely real: listen "
            f"there), {len(lines) - sure} in one pass only (likely a transcriber slip). {'Canary 180M Flash' if a.language == 'en' else 'CrisperWhisper'}, two passes; times are rough.\n"
            "# time\tpasses\tturn (host)\tkind\tscript\theard (first pass)\n")
    rep.write_text(head + "\n".join(lines) + "\n", encoding="utf-8")
    print(f"check: {total} words; {sure} likely real difference(s), {len(lines) - sure} one-pass only -> {rep}")
    for ln in lines:
        if ln.split("\t")[1] == "BOTH":
            print("  " + ln.replace("\t", "  "))


if __name__ == "__main__":
    main()
