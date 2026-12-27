# Requirements and tools

Everything the repo's tools need, and the optional engines tested on 2026-11-21. Updated with every commit that changes them.
Every download on this machine (sizes, paths, what to remove and why) is in `downloads.md`.

## Required
| What | Version used | Install | Used by |
|---|---|---|---|
| Python | 3.14 (any 3.10+) | python.org | every tool; `flow.py`, `lint_script.py`, `validate_script.py`, `prepare_tts.py`, `index_paragraphs.py`, `run_pipeline.py`, `render_picks.py` use only the standard library |
| uv | 0.13.9 | official PowerShell installer (astral.sh) | runs the tools that declare their own packages (below), and finds the kokoro-tts tool |
| kokoro-tts (uv tool) | 2.3.2, with kokoro-onnx 0.3.9, numpy, librosa, soundfile | `uv tool install kokoro-tts` | `speak.py` runs with this tool's Python (the default speech engine); `--engine cli` calls the `kokoro-tts` command |
| Kokoro model files | `kokoro-v1.0.onnx`, `voices-v1.0.bin` | in `~/StudyAudio` (kokoro-onnx release `model-files-v1.0`) | all speech |
| Tesseract | 5.5.0 with `eng` and `heb` | official Windows installer | `ocr_pdf.py`, `pdf_text_layer.py` (OCR only) |

### On a Mac (README, "Download for Mac": `install-mac.sh` sets these up in the user's folder, no administrator)
| What | Version used | Install | Used by |
|---|---|---|---|
| uv | 0.13.9 | astral.sh's installer for that version, into `~/.local/bin` (or the user's own uv) | the launcher and every tool, as above; `UV_PYTHON=3.13` (the Windows app's Python), which uv fetches if the Mac has none |
| Tesseract | 5.5 with `eng`, `heb` and `osd` | the user's own (e.g. Homebrew; `heb.traineddata` from tessdata_fast is added if missing), else conda-forge's `tesseract` through micromamba (latest release, SHA-256 checked) into `~/Library/Application Support/Podcaster/tesseract`, the other languages removed (about 124 MB) | OCR, as above |
| `/usr/bin/security`, `osascript`, `open`, `say`, `sysctl`, `system_profiler` | part of macOS | - | `app/store.py` (keys in the Keychain), `app/server.py` (notifications, Trash, Finder, this Mac's processor and graphics), `app/main.py --doctor` (the test sentence) |
| `osacompile`, `codesign`, `iconutil` | part of macOS | - | `app/make_mac_app.py`: Podcaster.app (an AppleScript applet with `app/launchers/podcaster.icns`, signed ad hoc). The icon itself is remade only with `--icns` (pymupdf, through `uv run --with pymupdf`) |

## Optional: Qwen3-TTS dialogue engine (`render_dialogue.py --engine qwen`, added 2026-11-27)
| What | Version used | Install | Used by |
|---|---|---|---|
| audio.cpp `audiocpp_cli` (Windows x64 Vulkan build) | v0.9.6 | release zip, unpacked to `~/StudyAudio/engines/audiocpp/vulkan` (`--qwen-cli` for another path) | `render_dialogue.py --engine qwen` |
| Qwen3-TTS 1.7B CustomVoice, GGUF Q8_0 | audio-cpp/audio.cpp-gguf | `~/StudyAudio/engines/models/qwen3-tts-1.7b-customvoice` (`--qwen-model`) | same; built-in speakers (Vivian, Ryan, Aiden...) and a style note per turn |
Not the default: Gemini (below) replaced it on 2026-12-09, and the Qwen model was deleted that day (`decisions.md`). The code stays;
to use it again, download the model again (`downloads.md`, about 2.8 GB).

## Optional: Gemini cloud TTS (`render_gemini.py`, added 2026-12-09)
| What | Version used | Install | Used by |
|---|---|---|---|
| Gemini API key (free tier, Google AI Studio) | model `gemini-3.8-flash-tts` | aistudio.google.com/apikey; put it in `.env` (copy `.env.example`; gitignored), or pass `--key-file`, or set `GEMINI_API_KEY` | `render_gemini.py`, `run_pipeline.py dialogue` (the default dialogue engine; standard library + imageio-ffmpeg; nothing downloaded) |
| audio.cpp `audiocpp_cli` + Canary 180M Flash GGUF (same files as the Qwen engine above, and `~/StudyAudio/engines/models/canary-180m-flash`) | v0.9.6 | see `downloads.md` | `render_gemini.py --check` (speech-to-text, `--asr-cli`, `--asr-model`) |
| CrisperWhisper 2.0 Large GGUF Q8_0 (1.72 GB, non-commercial licence) | audio.cpp-gguf | `~/StudyAudio/engines/models/crisperwhisper-2` (`--align-model`) | `render_gemini.py`: per-turn loudness (forced alignment), Hebrew `--check`. Without it, whole requests are levelled |
Sends the dialogue text to Google; free-tier text may be used by Google and read by its reviewers.

## App build (desktop app, `design-ui.md` section 2; phase 0 of 2026-12-21)
The app runs the tools above unchanged. Nothing here is needed to run the pipeline from a terminal.
| What | Version | Install | Used by |
|---|---|---|---|
| C# compiler `csc.exe` (.NET Framework 4.x) | 4.8 (C# 5) | part of Windows (`%WINDIR%\Microsoft.NET\Framework64\v4.0.30319`) | `app/build_app.py`, `tests/test_app_shell.py`: compiles `app/launchers/uv.cs`, `Podcaster.cs` |
| Windows embeddable Python | 3.13.14 | python.org zip, downloaded by `app-build.yml` on GitHub Actions | the app's own Python |
| The tools' packages, pinned | `app/requirements-app.txt` (pymupdf 2.2, opencv-python-headless 5.1.0.95, numpy 2.5.5, symspellpy 6.10.2, python-docx 1.2.0, lxml 6.2.1, typing_extensions 4.16.0, imageio-ffmpeg 0.8.2) | `pip install --no-deps --target` by `app/build_app.py` | the app's `site-packages` |
| Tesseract (`eng`) + `heb` (tessdata_fast) | 5.5.0 (Chocolatey `tesseract` 5.5.0.20241111, the UB Mannheim build) on the build machine | `app-build.yml` | the app's `tesseract\` folder |
| Microsoft C++ runtime `msvcp140.dll` | the build machine's | copied by `app/build_app.py` (PyMuPDF needs it; the embeddable Python lacks it) | the app's `python\` folder |

## Data files shipped in `tools/`
| File | What | Used by |
|---|---|---|
| `pronunciations.tsv` | word -> spoken form | `prepare_tts.py` |
| `common_words.txt` | top 20,000 words of SymSpell's frequency list (MIT, credited in the file) | `flow.py check-terms` (rare words never explained) |

## Packages pulled in by `uv run` (declared at the top of each script)
| Script | Packages |
|---|---|
| `ocr_pdf.py` | pymupdf, opencv-python-headless, numpy |
| `pdf_text_layer.py`, `pdf_import.py` | pymupdf |
| `clean_text.py` | symspellpy |
| `import_text.py` | python-docx |
| `merge_mp3.py`, `build_m4b.py`, `render_dialogue.py`, `render_gemini.py` | imageio-ffmpeg (ships ffmpeg; `speak.py` finds the same binary in the uv cache) |

## Optional engines
The engines tested from 2026-11-21 to 2026-11-27 (Pocket TTS, Chatterbox, UTMOS, Phonikud + Piper, ReNikud, Fish, MOSS-TTSD,
Qwen3-TTS, and the local LLMs) were deleted on 2026-12-09 (about 54 GB): Gemini replaced them. What each was and why it went:
`downloads.md`, `decisions.md`. `~/StudyAudio/engines/` now holds only audio.cpp (Vulkan), Canary and CrisperWhisper (above).

## Tools used while working (not needed to run the pipeline)
Claude (writes the LLM steps), git, Git Bash / PowerShell. Web research is logged in `research.md`.
