# Intonation task: dialogue engine configurations

Public version: model paths are written as `<engines>/` (the folder you keep audio.cpp and its models in; see `requirements.md` and
`.env.example`), and machine details are left out.

**Status 2026-11-26:** step 1 done (results in `research.md`, "Step 1 speed test"). VibeVoice rejected by ear. The focus then moved to
Hebrew dialogue; the English engines below stay for English sources. The local engines were later deleted in favour of Gemini
(`decisions.md`); this file keeps their settings in case one comes back.
Research behind it: `research.md`, "Voice tone, round 3". Downloads: `downloads.md`, 2026-11-26.

## Goal
- None of six Kokoro host pairs sounded human: "look online how to improve the intonation, making it feel like humans".
- The problem is the tone of the voices, not the pauses (don't tune pauses).

Why Kokoro can't get there: it renders each turn on its own, so pitch and stress never answer the previous speaker, and its voices were
trained on read speech. What to test: models that render the whole conversation in one pass.

## Machine notes
- Tested on a laptop CPU with an integrated GPU through Vulkan (no NVIDIA). Vulkan sees an iGPU as `Vulkan:0 ... [IGPU]`.
- An NPU can't be used: no dialogue model runs on it.

## Runtime: audio.cpp 0.9.6 (git 04a37f2e, 2026-11-21)
| Build | Path | Backends |
|---|---|---|
| CPU | `<engines>/audiocpp/cpu/audiocpp_cli.exe` | cpu |
| Vulkan | `<engines>/audiocpp/vulkan/audiocpp_cli.exe` | cpu, vulkan |

Global options used in every run:
- `--backend cpu` (CPU build) or `--backend vulkan --device 0` (Vulkan build)
- `--threads N`: the default is 4; use the logical cores minus 2.
- `--metrics`: prints wall time, audio length and real-time factor.
- `--log-file <out>.log`
- `--out <file>.wav`
- `--model`: the docs pass a model *directory*. Each folder below holds one `.gguf`. Unverified: if the folder isn't accepted, pass the `.gguf` file.

## Engines
### 1. VibeVoice-1.5B (first choice)
- **File:** `<engines>/models/vibevoice-1.5b/vibevoice-1.5b-q8_0.gguf` (3.1 GB, MIT, research-only per Microsoft).
- **Family:** `vibevoice`. Task `tts`.
- **Script format:** lines `Speaker 1: ...` / `Speaker 2: ...`. Host A = Speaker 1, host B = Speaker 2.
- **Voices:** `--request-option voice_samples=<A.wav>,<B.wav>`, in speaker order. Up to 4 voices.
- **Length:** up to 90 min in one context, with no text chunking.

```
audiocpp_cli --task tts --family vibevoice --model <engines>/models/vibevoice-1.5b --backend cpu --threads N \
  --text "$(cat script.txt)" --request-option voice_samples=<A.wav>,<B.wav> --metrics --out out.wav
```

The CLI has no single-file text option (checked with `--help`). Pass the text in one of two ways:
- with `--text "$(cat file)"`
- with `--batch-text-dir <dir>`, which runs one request per `.txt` file, so a folder of section files renders one section per request

| Option | Default | Notes |
|---|---|---|
| `--guidance-scale` | 1.3 | Higher follows the voice clip more closely. Try 1.3, then 1.6 |
| `--num-inference-steps` | model default | Fewer steps is faster and rougher. Try the default, then 5 |
| `--do-sample` | false | true + `--temperature 0.9`: more varied intonation, less stable |
| `seed` (request option) | 1234 | Keep fixed for A/B tests |

### 2. MOSS-TTSD v1.0 (second choice)
- **File:** `<engines>/models/moss-ttsd/moss_ttsd_q4_k_codec_f16.gguf` (10.2 GB, Apache-2.0).
  - This package keeps the heads at f16. A plain Q4 build stops after the first turn.
- **Family:** `moss_ttsd`. Task `tts` with invented voices, or `clon` with cloned ones. `--language English`.
- **Script format:** `[S1] ... [S2] ...` on one line, tags positional.
- **Cloning:** `--request-option voice_samples=<A.wav>,<B.wav>` plus `"reference_text=[S1] <what A.wav says> [S2] <what B.wav says>"`.
  - The model continues the clip, so the transcript is needed.
  - `A.wav,` (trailing comma) clones only S1, and the model invents S2.
- **Sampling:** request options `temperature` (default 1.5), `text_temperature` (default 1.5), `repetition_penalty` (default 1.1).
  - Optional `instruct=<text>`.
- **Speed:** 8B parameters, so expect the slowest of the three.

```
audiocpp_cli --task clon --family moss_ttsd --model <engines>/models/moss-ttsd --backend cpu --threads N --language English \
  --request-option voice_samples=<A.wav>,<B.wav> --request-option "reference_text=[S1] ... [S2] ..." \
  --text "[S1] ... [S2] ..." --metrics --out out.wav
```

### 3. Qwen3-TTS 1.7B CustomVoice (fallback, not dialogue-native; won the blind test, `listening-notes.md` round 10)
- **File:** `<engines>/models/qwen3-tts-1.7b-customvoice/qwen3-tts-12hz-1.7b-customvoice-q8_0.gguf` (2.7 GB, Apache-2.0).
- **Family:** `qwen3_tts`. Task `tts`.
- **Voices:** built-in speakers through `--speaker <name>` (for example `Vivian`, `Ryan`, `Aiden`). List the rest with `audiocpp_cli --inspect --family qwen3_tts --model <dir>`.
- **Batching:** `--batch-text-dir` with one `.txt` file per turn renders all turns with the model loaded once. The style note is then the same for every turn in the batch.
- **Style:** a plain-language note per turn through `--instruct`, for example "warm, curious, talking to a friend" or "amused, slightly surprised".
- **Rendering:** one call per turn, like Kokoro, so it only helps if the per-turn style notes carry the tone.
- **Per-turn notes in one session:** `--request-sequence <json>` takes `{"requests": [{"id", "text", "language", "speaker", "instruct", "seed"}, ...]}`.
  The model loads once, each request has its own speaker and note, and the output is `<out-dir>/<id>.wav`. Both hosts fit in one run.
  `tools/render_dialogue.py WORK --engine qwen [--voice-a Vivian --voice-b Aiden] [--note "..."] [--notes NOTES.tsv]` does this,
  caches each turn, and joins them. Each turn is brought to the same speech level (-20 dBFS) and trimmed to 0.03 s at both ends.
  The part of a pause inside a turn beyond 0.3 s is halved, then the turns are joined with a 0.25 s gap (0.7 s between sections).
- **Speaking rate (66 words of host B):** Aiden 159-183 wpm, Ryan 115-143 wpm, Uncle_Fu 141 wpm. The note changes the pace.
- **Base model (cloning):** `<engines>/models/qwen3-tts-1.7b-base` (Q8_0, 2.7 GB). Same family and task. Pass `--voice-ref <clip.wav>` and
  `--reference-text "<its transcript>"`. It takes no style note, so the clip sets the tone.

```
audiocpp_cli --task tts --family qwen3_tts --model <engines>/models/qwen3-tts-1.7b-customvoice --backend cpu --threads N \
  --speaker Vivian --instruct "warm, curious, talking to a friend" --text "<one turn>" --metrics --out turn_001.wav
```

## Voice reference clips (for cloning)
- **Starting point:** the sample clips that come with audio.cpp. Good enough for a speed test only.
- **Problem:** a clone copies the clip's speaking style. A read clip gives read intonation. That is why a test that cloned Kokoro voices
  sounded no better.
- **Wanted:** 10-30 s per host of relaxed conversational speech, mono WAV, 24 kHz, one speaker, no music. MOSS-TTSD also needs the clip's transcript.
- **Sources:** your own recordings, someone who agrees to it, a CC-licensed podcast clip, or (MOSS-TTSD) no clip at all, letting the model invent both voices.

## Script conversion (from `dialogue/dialogue.txt`)
- **Drop:** section tags `[B0]`..`[Bn]`, `[KEYS]`; term marks `{T:...}`; blank lines.
- **Map A/B per engine:** `Speaker 1:` / `Speaker 2:` (VibeVoice), `[S1]` / `[S2]` (MOSS-TTSD), one file per turn (Qwen3).
- **Keep punctuation as written.** Text written for Kokoro (no "um", reactions as full sentences) is fine for a first test.
- `tools/dialogue_to_engine.py` does this conversion.

## Test plan (one step at a time)
1. **Smoke and speed:** one 30-second exchange (about 6 turns of a dialogue), each engine, CPU and Vulkan. Record the real-time factor.
   - **Stop rule:** drop any engine that needs more than about 10 hours for 20 minutes of audio.
2. **Blind listen:** the same ~2-minute section in each surviving engine plus the best Kokoro pair, files numbered, with a key file opened
   only after choosing.
3. **Clip test:** the winning engine with conversational reference clips versus the sample clips.
4. **Full render:** one whole dialogue, overnight if needed. Then wire it into `render_dialogue.py` as `--engine <name>` and update `requirements.md`.

**Measure on every file:** render time, real-time factor, length versus the Kokoro version (to catch skipped or repeated text).
The ear decides; UTMOS doesn't separate warm voices from cold ones.

## Cloud options (as checked on 2026-11-26)
| Service | Steering | Cost for ~20 min | Privacy note |
|---|---|---|---|
| Gemini 3.8 Flash TTS, multi-speaker | 2 voices per request; style text; tags like `<laugh>` | ~$0.27 (price doubles 1 Jan 2027); free tier | free-tier text may be used and read by Google reviewers |
| ElevenLabs v3/v4 Text-to-Dialogue | `[laughs]`-style tags | ~$1.45; free tier 10k characters | zero retention is Enterprise-only |
| Azure MultiTalker | one fixed voice pair (Ava + Andrew) | not checked | Azure standard terms |
| OpenAI gpt-4o-mini-tts, Hume Octave 2 | - | - | **skip**: deprecated, or may be ending |

Gemini was picked later and is what the app uses (`tools/render_gemini.py`).

## Text side
A dialogue engine changes what the text should look like:
- shorter reactions (2-6 words) mixed with longer turns
- one documented tag at most every ~10 turns, never in a definition
- a turn that picks up the previous one before adding content

Full list: `research.md` round 3, "Humanizing the dialogue text". The Kokoro-only rules in `skills/flow-step7-dialogue.md` ("reactions as
full sentences", "no um") are revisited only after an engine is picked.

## Cleanup
Keep the picked model. Remove the rest with the commands in `downloads.md` ("Dialogue speech (2026-11-26)").
