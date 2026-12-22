# Skill: Local Audio Renderer (`kokoro-tts`)

> **Superseded (2026-11-21).** Rendering now goes through `tools/speak.py` (default engine of `run_pipeline.py` and
> `render_dialogue.py`); see `README.md`. The `kokoro-tts` command below is kept only as `--engine cli`. Voices are picked from
> `~/StudyAudio/voice_audition/`, not hard-coded here.

## Purpose
Convert a finalized read-along script file into a local audio file (`.mp3` or `.wav`) on Windows 11 with controlled playback speed and voice selection.

## Prerequisites
- `uv` and `kokoro-tts` installed on Windows 11.
- Model files (`kokoro-v1.0.onnx` and `voices-v1.0.bin`) available in the working directory if required by the CLI version.

## Execution Steps
1. Open PowerShell in the folder containing your script file (`chapter_01_script.txt`).
2. Check available voices if needed:
   `kokoro-tts --help-voices`
3. Render the script to audio at a comfortable read-along speed:
   `kokoro-tts chapter_01_script.txt chapter_01.mp3 --speed 1.05 --format mp3`
4. If a specific batch needs adjustment, edit only that portion of the text script and re-render.