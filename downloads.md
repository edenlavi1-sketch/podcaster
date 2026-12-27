# Download register

Everything downloaded onto this machine for the project: where it is, its size, and whether the repo uses it.
Updated with every download (rule in `CLAUDE.md`). `requirements.md` lists only what the repo's tools need.

**Status key**
- **used**: a repo tool needs it. Keep.
- **pending**: test download, waiting for the author's decision. Remove if not picked.
- **rejected**: tested, doesn't fit the repo (reason given). Remove.
- **removed**: already deleted.

## Used by the repo
| What | Version | Where | Size | Source | Status |
|---|---|---|---|---|---|
| uv | 0.13.9 | user install (astral.sh installer) | small | astral.sh | used: runs every tool script |
| GitHub CLI (`gh`) | 2.108.0 | Program Files (winget `GitHub.cli`, MSI, hash verified; 2026-12-22) | about 40 MB installed (13 MB MSI) | github.com/cli/cli | used by the author, not by the tools: checking the GitHub repo (Actions, releases, issues) and recreating it before it goes public |
| velopack (Python package, `pip install --user --no-deps`) | 1.2.161 | user site-packages of the system Python | 1.3 MB wheel (cp38-abi3 win_amd64) | PyPI | used: the app's installer and in-app updates (`app/main.py`, `app/server.py`); the app build installs the same pin on GitHub's machine (`app/requirements-app.txt`). Installed here to check its API and run the tests |
| kokoro-tts (uv tool: kokoro-onnx 0.3.9, numpy, librosa, soundfile) | 2.3.2 | `uv tool dir`/kokoro-tts | - | PyPI | used: `speak.py` runs on its Python |
| Kokoro model | v1.0 | `~/StudyAudio/kokoro-v1.0.onnx` | 325 MB | kokoro-onnx release `model-files-v1.0` | used: all speech |
| Kokoro voices | v1.0 | `~/StudyAudio/voices-v1.0.bin` | 26 MB | same | used: all speech |
| Tesseract with `eng`, `heb` | 5.5.0 | Program Files | - | official Windows installer | used: `ocr_pdf.py`, `pdf_text_layer.py` |
| Script packages: pymupdf, opencv-python-headless, numpy, symspellpy, python-docx, imageio-ffmpeg | per `uv run` | uv cache (`uv cache dir`) | uv cache 4.2 GB (2026-11-25), also holds wheels from the test venvs (PyTorch) | PyPI | used: declared at the top of each script. `uv cache prune` drops unused entries; `uv cache clean` empties it (files come back on the next run) |
| edge-tts (with aiohttp and its small dependencies) | 7.4.2 | uv cache (`uv run --with edge-tts`) | a few MB | PyPI | test only (2026-12-13): checked the version and the voice list (Ava/Andrew multilingual, Hebrew Hila/Avri) for a possible second voice provider; no repo tool uses it yet. `uv cache prune` drops it if unused |
| uv on the second Windows machine | 0.13.15 | `~/.local/bin` (astral.sh installer, 2026-12-14) | small | astral.sh | used: runs every tool script; the script packages above were cached through it the same day (`uv run tools/<script>.py --help` for each) |
| pymupdf, opencv-python-headless, numpy, symspellpy, python-docx, imageio-ffmpeg for the system Python (`pip install --user`) | pymupdf 2.2, opencv-python-headless 5.1.0.95, numpy 2.5.5, symspellpy 6.10.2, python-docx 1.2.0, imageio-ffmpeg 0.8.2 | Python 3.13 user site-packages (second Windows machine, 2026-12-14) | about 150 MB | PyPI | used by the tests only: `python -m unittest` imports pymupdf directly (`test_pdf_import` was skipped without it); the tools themselves run through uv |
| pymupdf, imageio-ffmpeg (plain pip venv, no uv) | latest from PyPI on 2026-12-14 (imageio-ffmpeg ships ffmpeg 9.0.2) | a temporary Claude scratch folder (`%LOCALAPPDATA%\Temp\claude\...\scratchpad\venv`) | about 60 MB | PyPI | test only (2026-12-14, a second Windows machine without uv or Tesseract): read the text layer of a Hebrew PDF and ran `render_gemini.py` directly. Remove with the temp folder; install uv here to use the normal `uv run` path |
| heb-apa7 (the author's own GitHub repo, `git clone`) | main, 2026-11-29 | `C:\Users\eden\Desktop\Repos\personal\heb-apa7` (next to this repo) | 189 KB | github.com/edenlavi1-sketch/heb-apa7 | not used by this repo: cloned 2026-12-14 to build the scientific-writing course papers (APA 7 Word files, Hebrew). Needs python-docx, already installed. Remove the folder when no longer needed |

## Test downloads (outside the repo, under `~/StudyAudio/engines/`)
| What | Version | Where | Size | Downloaded | Status and reason |
|---|---|---|---|---|---|
| Kyutai Pocket TTS (venv + PyTorch CPU) | 4.0.1 | `engines/pocket`, model in `engines/hf_cache` | 0.97 GB venv (measured 2026-11-25) | 2026-11-21 | **removed** (2026-12-09, the author: "delete all the unused engines"; Gemini cloud TTS replaced the local engines): was voice-engine comparison (`doel2012/v3/audio_compare/pocket_*`) |
| Chatterbox Turbo (chatterbox-tts venv + PyTorch CPU) | - | `engines/chatterbox`, model in `engines/hf_cache` | 1.9 GB venv + 4.1 GB `engines/hf_cache` (both models) | 2026-11-21 | **removed** (2026-12-09, the author: "delete all the unused engines"; Gemini cloud TTS replaced the local engines): was same comparison. Already leaning out: about 4x slower than real time, retired upstream (Aug 2026), watermarked |
| UTMOS (SpeechMOS `utmos22_strong`, torch.hub) | 1.2.0 | `engines/torch_hub` | 0.39 GB | 2026-11-21 | **removed** (2026-12-09, the author: "delete all the unused engines"; Gemini cloud TTS replaced the local engines): was (scoring aid only): doesn't tell warm voices from cold ones. Runs in the Chatterbox venv, so it goes when Chatterbox goes |
| kokoro-onnx + misaki + v1.1 model file | 0.6.1 / 0.9.4 | was `engines/` | ~1.2 GB | 2026-11-21 | **removed**: no measurable gain in tone over 0.3.9 |

## Downloads of 2026-11-25 (stopped by the author partway; finish later)
Nothing here is used by the repo yet. No global cache was touched: each engine kept its own `uv_cache` and `hf_home` inside its folder.

**Hebrew speech test** (blind set finished: `~/StudyAudio/hebrew_tts_test/sample_1-6.mp3`, key in `KEY_open_after_listening.txt`; don't open `wav/`, its file names give the engines away)
| What | Version | Where | Size | Licence | Status and reason |
|---|---|---|---|---|---|
| BlueTTS v3 ONNX bundle (model, frontend, voices noa, maya, adam) | 3.0.1 | `engines/hebrew/bluetts/bluev3_onnx` | 1.70 GB | MIT code; decoder OpenRAIL-M | **removed** (2026-11-26): Phonikud + Piper won the Hebrew comparison |
| BlueTTS source + venv (`src/.venv`) | repo HEAD | `engines/hebrew/bluetts/src` | 0.51 GB | MIT | **removed** (2026-11-26): same (BlueTTS dropped) |
| BlueTTS private uv cache | - | `engines/hebrew/bluetts/uv_cache` | 0.47 GB | - | **removed** (2026-11-26): install leftovers |
| Phonikud 1.0 int8 diacritizer + Piper voices (`model`, `michael`, `shaul`) | phonikud-onnx 1.0 | `engines/hebrew/phonikud_piper/models` | 0.46 GB | diacritizer MIT / CC BY 4.0; Piper voices **non-commercial** | **removed** (2026-12-09, the author: "delete all the unused engines"; Gemini cloud TTS replaced the local engines): was Hebrew blind test. ~1.6x faster than real time. Personal study use only |
| Phonikud-TTS source + venv | repo HEAD | `engines/hebrew/phonikud_piper/src` | 0.19 GB | see above | **removed** (2026-12-09, the author: "delete all the unused engines"; Gemini cloud TTS replaced the local engines): was same |
| Phonikud private uv cache | - | `engines/hebrew/phonikud_piper/uv_cache` | 0.18 GB | - | **removed** (2026-11-26): install leftovers |

**Local LLM for flow steps 2-3** (stopped mid-test: Gemma ran on Doel batches 3 and 5, Qwen not run yet; partial outputs in `~/StudyAudio/llm_bench/`)
| What | Version | Where | Size | Licence | Status and reason |
|---|---|---|---|---|---|
| llama.cpp Windows CPU x64 build | b12359 | `engines/llamacpp/b12359` | 0.06 GB | MIT | **removed** (2026-12-09, the author: "delete all the unused engines"; Gemini cloud TTS replaced the local engines): was runtime for the test |
| llama.cpp zip (already unpacked) | b12359 | `engines/downloads_tmp/llama-b12359-bin-win-cpu-x64.zip` | 0.02 GB | - | **removed** (2026-11-26): duplicate of the unpacked folder |
| Gemma 4 E4B instruct, GGUF Q4_0 | - | `engines/models/gemma-4-E4B_q4_0-it.gguf` | 5.15 GB | not checked (Gemma terms or Apache 2.0) | **removed** (2026-12-09, the author: "delete all the unused engines"; Gemini cloud TTS replaced the local engines): was . First look (2 batches): no invented facts, but it missed 10 keep-exactly facts in batch 3 and mostly disagreed with the reference on NEW/BUILDS-ON links. Not usable as-is |
| Qwen3.5 9B instruct, GGUF Q4_K_M | - | `engines/models/Qwen3.5-9B-Q4_K_M.gguf` | 5.68 GB | Apache 2.0 (not checked) | **removed** (2026-12-09, the author: "delete all the unused engines"; Gemini cloud TTS replaced the local engines): was downloaded, not tested yet |

## Downloads of 2026-11-26: dialogue-native speech (author's OK, "download all the files you wanted")
Why: the author found all six Kokoro host pairs (`voice_audition/hosts_1..6`) not good. Kokoro renders each turn alone, so no intonation
carries from one speaker to the next. These models render the whole conversation in one go (research in `research.md`, "Voice tone, round 3").
All run through audio.cpp: a single native program, no Python or PyTorch. Nothing in the repo uses them yet.
All downloaded 2026-11-26 (VibeVoice resumed after a dropped connection; all three checked against the Hugging Face sha256).
The repo's `tools/dialogue_to_engine.py` writes their script formats (text only, no dependency on these files).
| What | Version | Where | Size | Licence | Status and reason |
|---|---|---|---|---|---|
| audio.cpp Windows x64 CPU build (zip, unpacked) | v0.9.6 (2026-11-21) | `engines/audiocpp/cpu` (zip in `engines/audiocpp/zips`) | 33 MB zip | Apache-2.0 | **removed** (2026-12-09, the author: "delete all the unused engines"; Gemini cloud TTS replaced the local engines): was runtime for the three models below |
| audio.cpp Windows x64 Vulkan build (zip, unpacked) | v0.9.6 | `engines/audiocpp/vulkan` (zip removed 2026-12-09) | 83 MB zip | Apache-2.0 | **used**: runs `render_gemini.py` (Canary `--check`, CrisperWhisper alignment); `render_dialogue.py --engine qwen` too, if its model is downloaded again |
| audio.cpp sample voices `a.wav`, `b.wav`, `c.wav` | repo main | `engines/audiocpp/voices` | 1.6 MB | Apache-2.0 (repo) | **removed** (2026-12-09, the author: "delete all the unused engines"; Gemini cloud TTS replaced the local engines): was reference voices for the first cloning test |
| VibeVoice-1.5B, GGUF Q8_0 | audio.cpp-gguf | `engines/models/vibevoice-1.5b` | 3.22 GB, sha256 checked | MIT (Microsoft calls it research-only) | **removed** (2026-11-26): the author heard it as bad; slowest engine (9.5x slower than real time) |
| MOSS-TTSD v1.0, GGUF Q4_K (heads kept at f16) | christopherthompson81/MOSS-TTSD-GGUF | `engines/models/moss-ttsd` | 10.20 GB, sha256 checked | Apache-2.0 | **removed** (2026-12-09, the author: "delete all the unused engines"; Gemini cloud TTS replaced the local engines): was second choice. 8B, built for podcasts. Expected to be the slowest |
| Qwen3-TTS 1.7B CustomVoice, GGUF Q8_0 | audio.cpp-gguf | `engines/models/qwen3-tts-1.7b-customvoice` | 2.82 GB, sha256 checked | Apache-2.0 | **removed** (2026-12-09, the author: "delete all the unused engines"; Gemini cloud TTS replaced the local engines): was fallback. Not dialogue-native, but takes a plain-language style note per turn ("warm, curious") |
Not downloaded: Dia2-2B (its GGUF port is a Linux-only community fork), Fish S2 Pro (non-commercial licence, 6 GB), the VibeVoice 7B (too slow for this CPU).

**English voice, round 10 (2026-11-27, the author: "do all the tasks" in `english-voice-tasks.md`)**
| What | Version | Where | Size | Licence | Status and reason |
|---|---|---|---|---|---|
| Qwen3-TTS 1.7B Base, GGUF Q8_0 (`qwen3-tts-12hz-1.7b-base-q8_0_v2.gguf`) | audio-cpp/audio.cpp-gguf | `engines/models/qwen3-tts-1.7b-base` | 2.70 GB, sha256 checked | Apache-2.0 | **removed** (2026-12-09, the author: "delete all the unused engines"; Gemini cloud TTS replaced the local engines): was task 3, cloning a lively male voice for host B (CustomVoice has no voice reference). Q8 like the CustomVoice file, so the 4.2 GB bf16 was skipped |

**Hebrew dialogue, round 2 (2026-11-26, author's OK: "run 4 then 1-3")**
| What | Version | Where | Size | Licence | Status and reason |
|---|---|---|---|---|---|
| ReNikud G2P model (`renikud/renikud` model.onnx) | HF 2026-09-23 | `engines/hebrew/renikud/model.onnx` | 21 MB | CC BY 4.0 | **removed** (2026-12-09, the author: "delete all the unused engines"; Gemini cloud TTS replaced the local engines): was compared with Phonikud's G2P in the blind set `intonation_test/hebrew/phonikud_tuning/`. On the test text it was wrong more often than Phonikud (20 differing words) |
| ReNikud venv (renikud-onnx 0.1.1, piper-onnx 1.0.6, onnxruntime 1.32.0, soundfile, numpy) | - | `engines/hebrew/renikud/.venv` (+ `uv_cache` 12 MB) | 183 MB | MIT/Apache | **removed** (2026-12-09, the author: "delete all the unused engines"; Gemini cloud TTS replaced the local engines): was same test. Reuses the Phonikud voices in `engines/hebrew/phonikud_piper/models` |
| renikud-onnx source (sdist, read only) | 0.1.1 | `engines/downloads_tmp/renikud_src` | <0.1 MB | - | **removed** (2026-11-26): read-only check done |
| Fish S2 Pro Hebrew LoRA samples (README + 4 wav) | notmax123/Fish-Audio-S2-Pro-He | `~/StudyAudio/intonation_test/fish_samples` | 7.8 MB | Fish Audio Research License (non-commercial) | **pending**: listen-only, to decide whether the 5B model is worth a download |
| Fish Audio S2 Pro, GGUF Q8_0 (base model, for audio.cpp) | audio.cpp-gguf | `engines/models/fish-s2-pro` | 6.32 GB | Fish Audio Research License (non-commercial) | **removed** (2026-12-09, the author: "delete all the unused engines"; Gemini cloud TTS replaced the local engines): was speed test done (13x slower than real time on CPU, 9.7x Vulkan). Can't run the Hebrew LoRA (extra IPA tokens), so English only for now |

**Fish S2 Pro Hebrew via PyTorch (2026-11-26/27, the author: "focus on practicing shaul in a single speech, download whatever is needed")**
audio.cpp loads the Hebrew LoRA's weight deltas but not its 26 extra IPA tokens, so Hebrew Fish runs in the adapter author's PyTorch fork.
| What | Version | Where | Size | Licence | Status and reason |
|---|---|---|---|---|---|
| maxmelichov/fish-speech (Hebrew fork, source) | git 95672e3 (2026-08-24) | `engines/fish_speech/src` | small | Fish Audio Research License | **removed** (2026-12-09, the author: "delete all the unused engines"; Gemini cloud TTS replaced the local engines): was runs `tools/hebrew/infer_hebrew.py` |
| Its venv (`uv sync --extra cpu`: torch 2.8.0+cpu, transformers, lightning, ...) + renikud-plus 0.6.0 | - | `engines/fish_speech/.venv`, cache `engines/fish_speech/uv_cache` | about 2-3 GB (not measured) | various | **removed** (2026-12-09, the author: "delete all the unused engines"; Gemini cloud TTS replaced the local engines): was  |
| Fish Audio S2 Pro base (safetensors + codec.pth) | HF fishaudio/s2-pro | `engines/fish_speech/checkpoints/s2-pro` | 11.0 GB | Fish Audio Research License | **removed** (2026-12-09, the author: "delete all the unused engines"; Gemini cloud TTS replaced the local engines): was . `checkpoints/s2-pro-he-ipa` is built from it by `build_ipa_checkpoint.py` with hard links (`engines/fish_speech/build_ipa_winlinks.py`), so it takes no extra space |
| Hebrew LoRA (safetensors, config, IPA map, tokenizer, LICENSE, NOTICE) | notmax123/Fish-Audio-S2-Pro-He step 2200 | `engines/fish_speech/checkpoints/hebrew` | 0.14 GB | Fish Audio Research License (non-commercial) | **removed** (2026-12-09, the author: "delete all the unused engines"; Gemini cloud TTS replaced the local engines): was  |
| RenikudPlus G2P model (fetched on first run) | notmax123/RenikudPlus | `engines/fish_speech/hf_home` | small | see its card | **removed** (2026-12-09, the author: "delete all the unused engines"; Gemini cloud TTS replaced the local engines): was  |
| SASPEECH gold standard (4 h, Shaul Amsterdamski, manual transcripts with niqqud) | OpenSLR 134 v1.0 | `engines/saspeech` (tar.gz 0.97 GB + unpacked `gold/`) | about 2 GB | custom non-commercial (IPBC; `robo_shaul_terms.pdf`) | **removed** (2026-12-09, the author: "delete all the unused engines"; Gemini cloud TTS replaced the local engines): was real shaul clips as Fish voice references (copies in `intonation_test/hebrew/fish_shaul/refs`). The tar.gz can go once unpacked |

**English voice clips and speech-to-text (2026-11-27, approved with the English blind set)**
| What | Version | Where | Size | Licence | Status and reason |
|---|---|---|---|---|---|
| DailyTalk sample (200 utterances, 2 speakers) as parquet + extracted wav + Canary transcripts | DynamicSuperb/DialogueActClassification_DailyTalk | `engines/voice_refs/dailytalk` | 56 MB + ~60 MB wav | CC BY-SA 4.0 (DailyTalk) | **removed** (2026-12-09, the author: "delete all the unused engines"; Gemini cloud TTS replaced the local engines): was conversational voice clips for cloning (`intonation_test/english_r2/refs`) |
| Canary 180M Flash, GGUF Q8_0 (English speech-to-text for audio.cpp) | audio.cpp-gguf | `engines/models/canary-180m-flash` | 0.25 GB | CC BY 4.0 (NVIDIA) | **used** (2026-12-09): `render_gemini.py --check` transcribes the rendered audio to catch skipped or changed words; also transcribes reference clips |

**Speech-to-text with word timestamps (2026-12-09, the author: "run 1 - 4", task 4 = per-turn loudness for Gemini audio)**
| What | Version | Where | Size | Licence | Status and reason |
|---|---|---|---|---|---|
| CrisperWhisper 2.0 Large, GGUF Q8_0 (`crisperwhisper-2-large-q8_0.gguf`, for audio.cpp) | audio-cpp/audio.cpp-gguf, from nyralabs/CrisperWhisper2.0_large f4334f6 | `engines/models/crisperwhisper-2` | 1.72 GB, sha256 392e6368... checked (+ LICENSE.md) | nyra health Non-Commercial Research License (weights and outputs; personal study only) | **used** (downloaded 2026-12-09): `render_gemini.py` aligns the script to each request's audio (Vulkan, about 0.5x real time) to cut it into turns and match loudness per host, in English and Hebrew; and it is the `--check` transcriber for Hebrew (tested: only same-sound spelling slips). Canary (no timestamps) stays for the English check |

## Downloads of 2026-12-21 for the app trial (the author: "download now")
| What | Version | Where | Size | Source | Status |
|---|---|---|---|---|---|
| Chocolatey package `tesseract` (holds the official installer `tesseract-ocr-w64-setup-5.5.0.20241111.exe`, sha256 f3fc4236... = the GitHub release's) | 5.5.0.20241111 | `%TEMP%/tessnupkg` | 21 MB | packages.chocolatey.org | test only: Tesseract for the trial app folder (OCR inside the app). Installed with `/S` (2026-12-21): the installer ignored the requested scratch folder and went to `C:\Program Files\Tesseract-OCR` (as on the first machine; eng + osd; not added to PATH). The trial app copies its files. Remove: Windows Settings -> Apps -> Tesseract-OCR, then delete `%TEMP%/tessnupkg` |
| `heb.traineddata` (tessdata_fast) | main | `scratchpad/tessdata` | 0.9 MB | github.com/tesseract-ocr/tessdata_fast | test only: Hebrew for the trial app's Tesseract (the same model size as the author's install) |

## Vendored into the app (small; part of the repo)
| What | Version | Where | Size | Source | Status |
|---|---|---|---|---|---|
| qrcode-generator (Kazuhiko Arase), `qrcode.js` | 1.4.4 | `app/ui/qrcode.js` | about 50 KB | cdn.jsdelivr.net/npm/qrcode-generator@1.4.4 (MIT) | used: the QR code that opens the app on a phone (Settings -> Use from your phone), 2026-12-21 |

## On GitHub's machines only (not on this PC)
| What | Size | Where | Why |
|---|---|---|---|
| Windows embeddable Python 3.13.14, the pinned wheels of `app/requirements-app.txt`, Tesseract (Chocolatey), `heb.traineddata` (tessdata_fast) | about 150 MB per run | `.github/workflows/app-build.yml`, on each push of `app/`, `tools/`, `skills/`, `tests/` to `ui-blueprint` | phase 0 (2026-12-21): build the app folder on a clean machine and run its self-check. The result is a 5-day artifact (a zip) the author can download to try |
| Python 3.13 (setup-python), the pinned wheels of `app/requirements-app.txt` (without velopack), uv 0.13.9 | about 100 MB per run | `.github/workflows/tests-macos.yml`, on each push or pull request that changes `app/`, `tools/`, `skills/` or `tests/` | the tests on macOS (the Mac version, stage 1: `decisions.md`). Nothing is published |

## On a Mac user's machine, by `install-mac.sh` (the user runs it; nothing on the author's PC)
| What | Size | Where | Why |
|---|---|---|---|
| uv 0.13.9 (astral.sh installer) | about 100 MB | `~/.local/bin` | runs the tools; skipped when uv is there |
| Podcaster (GitHub's .tar.gz of the branch) | about 3 MB | `~/Library/Application Support/Podcaster/podcaster` | the app; replaced on each run (the update) |
| micromamba (latest release, SHA-256 checked; deleted after use) and conda-forge `tesseract` 5.x with its libraries | about 124 MB kept | `~/Library/Application Support/Podcaster/tesseract` | OCR for scanned PDFs; skipped when the Mac has a Tesseract |
| Python 3.13 and the tools' packages (by uv, on the self-check) | about 750 MB | `~/.cache/uv` | as `uv run` gets them in a terminal |

Trial app folder of 2026-12-21 (built here from this machine's own Python, its installed packages and the Tesseract above;
nothing else downloaded): `dist/Podcaster` in the repo (git-ignored), about 366 MB, with `dist/sandbox` (the Windows Sandbox
files). Test only: delete `dist/` when done; `app/build_app.py` makes it again. The `fake-embed.zip` (9 MB) it was built from
is in the Claude scratch folder and goes with it.


## Queued downloads (the author's rule, 2026-12-09: large files wait for the author's go)
| What | URL | Size | Why |
|---|---|---|---|
| The app's extra tools on this (second) machine, through the app's own setup page: audio.cpp v0.9.6 Vulkan (sha256 94c6e1df...), CrisperWhisper 2.0 q8_0 (392e6368..., the same file as on the first machine), Canary 180M Flash q8_0 (fa751a54...) | github.com/0xShug0/audio.cpp releases; huggingface.co/audio-cpp/audio.cpp-gguf | 83 MB + 1.72 GB + 250 MB | to try setup's extra tools and the check that uses them (`app/extras.py`). On the first machine nothing is downloaded: "Use files already on this PC" takes `~/StudyAudio/engines` |
| Windows embeddable Python 3.13 (python.org, ~11 MB zip), pywebview (+ pythonnet, proxy_tools), keyring, Velopack Python package; `vpk` CLI (needs the .NET SDK) | PyPI; dotnet tool; jrsoftware.org | tens of MB each (not measured); the .NET SDK about 200-300 MB | `design-ui.md` phase 2-3: the desktop app and its updates. Not fetched: the build is meant to run on GitHub Actions; local copies only on the author's go |
| Tesseract 5.5 Windows installer (UB Mannheim), unpacked to a scratch folder only | github.com/UB-Mannheim/tesseract | 48 MB | **not needed** (2026-12-21): the exact size of the program + its DLLs + `eng` + `heb` will be measured on the first machine, where Tesseract is installed (`design-ui.md` 9.2) |
| sentry-sdk | PyPI | ~0.5 MB | `design-ui.md` 10.3: only if Sentry is picked as the bug-report channel |
| Nothing downloaded for the size study of 2026-12-20: it compressed the packages already installed here (row "pymupdf, opencv... for the system Python" above) and read wheel sizes from the PyPI JSON API | - | - | - |

## Removal commands
- 2026-12-09, the author: "delete all the unused engines". Removed (about 54 GB): `engines/pocket`, `chatterbox`, `hf_cache`,
  `torch_hub`, `hebrew` (Phonikud + Piper, ReNikud), `llamacpp`, `fish_speech`, `saspeech`, `voice_refs`, `audiocpp/cpu`,
  `audiocpp/zips`, `audiocpp/voices`, and in `engines/models`: the Gemma and Qwen3.5 LLMs, `moss-ttsd`, `fish-s2-pro`,
  `qwen3-tts-1.7b-base`, `qwen3-tts-1.7b-customvoice`. Why: `decisions.md`.
- Kept, used by `render_gemini.py`: `engines/audiocpp/vulkan`, `engines/models/canary-180m-flash`, `engines/models/crisperwhisper-2`
  (about 2.4 GB). Kept outside `engines/`: the Kokoro model files (`run_pipeline.py render/build`, `render_dialogue.py`).
- Test outputs we generated (not downloads): `~/StudyAudio/hebrew_tts_test`, `~/StudyAudio/llm_bench`. Removed 2026-11-26: `doel2012/v3/tone_test`, and the audio
  in `voice_audition/` (its `KEY_open_after_listening.txt` stays: `tools/render_picks.py` reads it).
- Stray folder `StudyAudio\engines\hebrew\bluetts\bluev3_onnx` (under a mistyped copy of the home folder) (51 small voice files, 4 MB, made 2026-11-25 by a
  wrong path during the BlueTTS download; BlueTTS itself was removed 2026-11-26): delete the whole `C:\c` folder by hand.
- After deleting PyTorch venvs: `uv cache prune`.
