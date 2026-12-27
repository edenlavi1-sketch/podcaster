# podcaster

![podcasts made](https://img.shields.io/endpoint?url=https%3A%2F%2Fscript.google.com%2Fmacros%2Fs%2FAKfycbzsY40hxebwxifogppm5XvAsJgGxuAjeYYM1rjTYs_nLS7TQT3nAlbTnsJf31lznpcd%2Fexec)
![rating](https://img.shields.io/endpoint?url=https%3A%2F%2Fscript.google.com%2Fmacros%2Fs%2FAKfycbzsY40hxebwxifogppm5XvAsJgGxuAjeYYM1rjTYs_nLS7TQT3nAlbTnsJf31lznpcd%2Fexec%3Fshow%3Drating)
[![latest release](https://img.shields.io/github/v/release/edenlavi1-sketch/podcaster?label=release)](https://github.com/edenlavi1-sketch/podcaster/releases/latest)
[![latest beta](https://img.shields.io/github/v/release/edenlavi1-sketch/podcaster?include_prereleases&label=beta&color=orange)](https://github.com/edenlavi1-sketch/podcaster/releases)

Turn something you have to study (a journal article, a book chapter, a lesson summary) into a **spoken script you can trust**:
usually a two-host conversation that talks the text through, section by section. Then it goes to cloud voices as the last step.

The repo's job is the text in the middle: get clean paragraphs out of the source, give an AI chat the right prompt to write
the script, and **check the script against the source with code**. The code catches invented numbers and names, quotes that aren't
verbatim, terms used before they're explained, a summary that is too long or too short, and a script that reads like two people
taking turns reading out a summary. Everything except the writing runs locally and free. Audio is one short command at the end
(Gemini text-to-speech, free tier).

> **A word from the author.** Read your sources fully. Active reading (underlining, questioning, putting it in your own
> words) can't be replaced by any tool. Podcaster is the second-best option: for the reading you can't get to, and for
> going over it again on the way.
>
> Every subject is handled for educational purposes only: the prompts ask the AI chat to talk any topic of a reading
> through factually and neutrally, sensitive ones included (`skills/flow-step7-dialogue.md`, SUBJECT MATTER).

```
source (.docx / .pptx / .txt / PDF) --> clean paragraphs + batches --(AI chat + skills/ prompt)--> script --> code checks --> Gemini audio
        code, local                    code, local                    the only paid step             code, local     cloud, free tier
```

Why it changed: until 2026-12-09 the repo also made the audio on this machine (Kokoro, then Qwen3-TTS through audio.cpp). The
author rejected the local voices by ear, the machine was too slow for the better ones, and Gemini's voices won. The local
engines were deleted, so the work that matters now is the script. The local rendering code is still here (see
[Legacy: local audio](#legacy-local-audio)) but no longer part of the normal path. The reasons are in `decisions.md`.

## Download the app (Windows, no programming needed)
**[Download Podcaster for Windows](https://github.com/edenlavi1-sketch/podcaster/releases/latest/download/Podcaster-Setup.exe)**
(the installer, about 150 MB, the latest version; [all versions](https://github.com/edenlavi1-sketch/podcaster/releases)).
1. Open the downloaded **Podcaster-Setup.exe**. It installs for your user only (no admin) and adds Start-menu and desktop icons.
2. If Windows says "Windows protected your PC" (the app isn't signed yet): **More info**, then **Run anyway**.
3. The app opens in your browser and walks you through a short setup, including a free Gemini key for the voices.

The installed app updates itself: it offers **Update now** when a new version is out. Without an installer, take the
[zip](https://github.com/edenlavi1-sketch/podcaster/releases/latest/download/Podcaster-windows.zip) instead: Extract All, then open
`Podcaster.exe` (it tells you about new versions, but you download them yourself).

**Beta** (new features first, may have rough edges): the newest release marked *Pre-release* on the
[releases page](https://github.com/edenlavi1-sketch/podcaster/releases), file `Podcaster-Beta-Setup.exe`. Or, in an installed
app, **Settings -> Version and updates -> Updates from: Beta**. Back to **Release** there installs the latest release.

Windows 10 or 11, 64-bit. Nothing else to install: Python, the OCR and the audio tools are inside the folder.
What the app sends, and to whom: `CODE_SIGNING_POLICY.md` (Privacy).
Code signing: Podcaster has applied to the [SignPath Foundation](https://signpath.org/) for free code signing of open-source
projects; once accepted, releases are signed by them (`CODE_SIGNING_POLICY.md`).

## Download for Mac (no programming needed)
macOS 13 or later, Apple silicon or Intel. Nothing needs an administrator password.
1. Open **Terminal** (press Cmd+Space, type *Terminal*, press Enter).
2. Paste this line and press Enter:
   ```bash
   curl -fsSL https://raw.githubusercontent.com/edenlavi1-sketch/podcaster/main/install-mac.sh | bash
   ```
3. Wait a few minutes the first time. Podcaster opens in your browser with a short setup, including a free Gemini key for the
   voices. From then on open **Podcaster** like any app: Launchpad, Spotlight, or keep it in the Dock (right-click its icon,
   Options, Keep in Dock). Quit it from its menu, the Dock, or the page.

**To update**, paste the same line again; your settings, keys and podcasts are kept. **To remove it**, delete Podcaster from
`~/Applications` and the folder `~/Library/Application Support/Podcaster` (your podcasts stay in `Documents/Podcaster`).

What the line does (`install-mac.sh`, all inside your user folder): it installs [uv](https://docs.astral.sh/uv/) (which brings
Python), downloads Podcaster into `~/Library/Application Support/Podcaster`, uses your Tesseract if you have one or installs a
private copy for scanned PDFs (English and Hebrew), makes **Podcaster.app** in `~/Applications`, runs the self-check and opens
the app. Files fetched by Terminal aren't marked as downloaded, so macOS opens the app without asking; a browser download would
need an Apple developer signature for that. From a git clone or GitHub's **Download ZIP**, double-click
`app/launchers/Make Podcaster App.command` instead (the same steps, with that copy; a downloaded ZIP's file may first need
**System Settings -> Privacy & Security -> Open Anyway**), or run `app/launchers/Podcaster.command` in Terminal.

On a Mac the Gemini keys are kept in the login **Keychain**, settings in `~/Library/Application Support/Podcaster`, deleted
podcasts go to the **Trash**, and notifications go to Notification Center. Not on a Mac yet: updates from inside the app (paste
the line again instead), and the optional extra tools (audio.cpp is downloaded as a Windows build; without it the audio is
levelled per request instead of per turn). The self-check (Settings, or `app/launchers/Podcaster.command --doctor`) tests the
rest; the app's log is `~/Library/Logs/Podcaster/app.log`.

## Quick start from the code (for programmers): a source becomes a two-host podcast
1. Install [uv](https://docs.astral.sh/uv/) and Python 3.10+.
2. Copy `.env.example` to `.env`. Set `PODCASTER_OUTPUT` to the folder for your work (e.g. this repo's `output/`). For the
   audio step, also paste a free Gemini key (https://aistudio.google.com/apikey) after `GEMINI_API_KEY=`.
   `.env` and `output/` are in `.gitignore`: never commit your key.
3. **Get the text in** (see [Getting text in](#getting-text-in) for scanned and Hebrew PDFs):
   ```bash
   python tools/run_pipeline.py import lesson.docx --work lesson6     # .docx, .pptx, .txt or a text-layer .pdf -> output/lesson6/
   ```
4. **Write the script** in an AI chat (Claude, Gemini...):
   ```bash
   python tools/run_pipeline.py prompt --work lesson6                 # -> output/lesson6/dialogue/prompt.md
   ```
   Paste or attach `prompt.md` in a new chat (one new conversation per podcast; send the fixes later in that same one). It holds the step-7 prompt, the length to aim for per section, and the source cut into batches.
   Save the answer as `output/lesson6/dialogue/dialogue_he.txt`. **Hebrew is the default**, also for an English source;
   `--language en` writes the prompt for an English `dialogue.txt`, and `--language ar` for an Arabic `dialogue_ar.txt`
   (new and untested: reviews from Arabic speakers are welcome).
5. **Check it**, and fix what it flags (errors first; warnings are aims):
   ```bash
   python tools/flow.py check-dialogue output/lesson6
   ```
6. **Make the audio**:
   ```bash
   python tools/run_pipeline.py dialogue --work lesson6 --sections B0,B1   # a short test first, if the voices are new to you
   python tools/run_pipeline.py dialogue --work lesson6                    # -> output/lesson6/audio_dialogue/dialogue_gemini.mp3
   ```

## Several documents for one class (multi-source mode)
2-4 documents set for the same class become one two-host dialogue: every idea of every document, ordered by theme, each host
representing one or two documents, then a connecting talk on what ties them (design: `design-multi-source.md`).
```bash
python tools/run_pipeline.py import-multi cohen.pdf strier.docx --work class3 --name Cohen --name Strier [--topic "..."]
python tools/run_pipeline.py prompt-multi --work class3        # 1) ideas prompt(s) -> save the answer as ideas/ideas.txt
python tools/multi.py check output/class3 --stage ideas         #    fix every ERROR
python tools/run_pipeline.py prompt-multi --work class3        # 2) dialogue prompt -> save as dialogue/dialogue_he.txt
python tools/multi.py check output/class3                       #    coverage, facts per document, attribution, step-7 checks
python tools/run_pipeline.py dialogue --work class3 [--sections T0,T1,CONNECT]
```
A document may also be an earlier work folder (`output/strier`): its text and ideas are reused. Re-running `import-multi` keeps
every document whose file is unchanged. Pick `--name` values that aren't everyday words of the topic (a surname, not
"Loneliness"): the attribution checks look for them.

## Getting text in
A source may be in any language: Word, PowerPoint, plain text and PDFs with a text layer are read as they are, and the
prompt tells the chat to write the script in the podcast's language (Hebrew, English or Arabic) and to translate as it goes.
Scanned pages (OCR) are read in English and Hebrew only. When the script is a translation, the check skips what can't be
compared word for word (quotes, key phrases, and names in another alphabet) and says so; numbers are still checked.

| Source | Command | Notes |
|---|---|---|
| Word or plain text | `run_pipeline.py import FILE --work NAME` | One paragraph per line; a `## Title` line starts a section. Word tables aren't imported (the writer reads them from the file) |
| PowerPoint slides (.pptx) | `run_pipeline.py import slides.pptx --work NAME` | Each visible slide is a section named by its title; its text boxes, bullets and tables, then its speaker notes, become paragraphs. Pictures and charts aren't read |
| PDF with a selectable text layer (most journal articles) | `run_pipeline.py import article.pdf --work NAME` (`--pages`, `--keep-back-matter`, `--repair`, `--fixes FILE`) | `tools/pdf_import.py` reads the PDF's own text: headings from font size, footnotes, captions, tables and running headers left out, stops at References. Writes `WORK/source.txt`; read it once against the PDF. An old scan's text layer: `--repair` (see below) |
| Scanned PDF (book pages, photocopies) | `run_pipeline.py source book.pdf --work NAME --skip 1`, then `flow.py batches WORK` | OCR (Tesseract) with fold splitting, shadow removal and deskew, then cleanup and reliability flags. Read only `clean/low_reliability.md` and `ocr/review.md`; repairs go in `fixes.tsv` / `manual_fixes.tsv` (`clean_text.py --manual`), never retyped |
| Hebrew or Arabic PDF | `uv run tools/pdf_text_layer.py article.pdf --out WORK/source_he.txt --repair [--fixes FILE]`, then `import` (`--translation` for an English working copy) | Tesseract's plain text keeps right-to-left order; leave out references and tables with `--pages` |

**Improve the OCR as we go** (the author, 2026-12-20). A repair found while reading one source becomes an option of the tools, so the
next source gets it for free; only what is true of one source stays in that source's own `fixes.tsv`.
1. Run with `--repair`: every generic repair in `tools/text_repair.py` (browser print headers, scan-mark headings, page-turn and
   line-split paragraphs, maqaf read as `"`, flipped brackets, two-line headings, margin pull-quotes, boxed case studies, OCR letter
   confusions checked against a word list or the text's own frequent words, the shared Hebrew list `tools/ocr_fixes_he.tsv`). Each
   change goes to `OUT.repairs.log`; Hebrew also gets `OUT.review.md` (Latin "words" inside Hebrew text, mostly misread words).
2. Read the text once against the page images. What is wrong in this source only goes in its `fixes.tsv` (`wrong<TAB>right`, and
   `DROP` / `SPLIT` / `HEAD` rows for table fragments, glued headings, a reference list); run again with `--fixes`.
3. A mistake that will come back in other sources becomes a generic repair or a row of the shared list, with a test
   (`tests/test_text_repair.py`). The OCR of each page is cached (`OUT.ocr.json`), so a re-run takes seconds.
Text joined from several PDFs (a chapter in two parts): `python tools/text_repair.py part1.txt part2.txt --out source.txt --repair`.

A batch is about 1,000-2,500 words of the source, cut at section boundaries. The dialogue has one section per batch.

## Writing the script
The prompts live in `skills/`.
- **The default: a two-host dialogue** (`skills/flow-step7-dialogue.md`). An opening `[B0]`, one section per batch `[B1]..[Bn]`, and the
  key points `[KEYS]`. Its rules: a critical-reader host who asks "how do we know?", everyday analogies said out loud, the author's
  key phrases quoted word for word, and terms explained where they're first heard (`{T:term}`). A controversy score per idea
  (`{C:NN|idea}`) sets Gemini's speaking style. Its length follows the source: 25-55% of its words.
- **The longer flow for a whole chapter** (`skills/flow-step2-ideas.md` ... `flow-step6-summary.md`, `design-ideas-compressor.md`): per batch,
  ideas with importance labels, then an outline, a script and a one-host talk-through, plus a short summary of all batches. It is
  more thorough and costs more tokens. Its checks are `flow.py check-ideas`, `check-outline`, `check-script`, `check-talk`, `check-summary`,
  `check-terms`, `check-callbacks` and `check-keys`.
- **The first flow** (`skills/audio-teacher-card.md`, `current-workflow.md`): a script written paragraph by paragraph, checked by `validate_script.py`
  and `lint_script.py`. Still works for quick jobs.

## What the checks catch (`flow.py check-dialogue`)
- **Facts:** every number and name in a section is in that section's batch (error for numbers). Quotes are verbatim (error from 4 words).
  A number's sentence is compared with its source sentence (a warning names the paragraph to read).
- **Terms:** each `{T:term}` is explained once, where it's first heard. Rare words never explained are listed (info).
- **Shape:** both hosts in every section, no turn over 130 words, no section ending on a question, a short opening and short
  signposts, and `[KEYS]` 60 words up to 12% of the dialogue (under 500 words: half of 12% up to 12%).
- **Length:** 25-55% of the source's words, at 183 words a minute (Gemini speaks about 150; 183 is about what you hear at 1.25x playback).
  Hebrew and Arabic count 152 (a Hebrew lesson measured 122 words a minute at 1x: a word carries its prefixes); `flow.py` `LISTEN_WPM` / `AUDIO_WPM`.
  Any one section can be up to 70% of its batch. `--min-minutes`, `--max-minutes` and `--max-share` override.
- **Conversation (warnings):** how often a turn picks up the one before, varied turn length, short turns, I/we/you, questions not
  fired in volleys, stock openers, why/how questions. The warnings list the turns they're about (section, host, turn number),
  so a fix is one pass through the list.

## Audio: the last step (Gemini)
`run_pipeline.py dialogue` calls `tools/render_gemini.py`. Both hosts go in one request: Sulafat (A) and Achird (B), changeable in `.env`.
Whole sections are packed into requests of about 3,500 characters (4-5 minutes of audio), and each request is cached, so a re-run
pays only for what changed.
- **Time:** Gemini takes about 20-30 s per request. A ~3,900-word dialogue (25.6 min of audio) was 10 requests and about 4 minutes.
  Then **per-turn loudness** (on by default) runs locally. CrisperWhisper finds each turn in the audio so every turn is set to
  the same level. That takes about 0.65x real time here (about 16 minutes for that dialogue) and is cached per request. Without the
  model, or with `--no-split`, whole requests are levelled instead.
- **Quota:** the free tier allows 10 requests a day per key (about one 25-minute dialogue). Extra keys go in `.env` as `GEMINI_API_KEY_2`, `_3`...
  and are used in turn. Google may use free-tier text to improve its products.
- `--check` (optional): local speech-to-text of the audio, listing words that differ from the script. Information only for Hebrew.
- Hebrew is the default (since 2026-12-14): `dialogue_he.txt` (rules in the prompt's HEBREW DIALOGUE section) is picked first;
  `--language en` renders an English `dialogue.txt`, `--language ar` an Arabic `dialogue_ar.txt` (ARABIC DIALOGUE section;
  untested). `render_gemini.py` on its own picks the language from the text.

## Legacy: local audio
Kept because it works and is tested, but not used since 2026-12-09:
- Kokoro narrator: `run_pipeline.py render` / `build` (summary, batches, `full.mp3`), `tools/speak.py`, `build_m4b.py`, `merge_mp3.py`, `render_picks.py`.
  The Kokoro model files are still in `~/StudyAudio`.
- Local dialogue rendering: `tools/render_dialogue.py` (Kokoro, or Qwen3-TTS through audio.cpp, whose model was deleted; about 2.8 GB to get it back).
  `tools/dialogue_to_engine.py` writes scripts for other dialogue engines.
## Find in sources (beta)
In the app, on the beta channel only (Settings -> Version and updates -> Updates from: Beta).
1-4 documents and one question: every paragraph is judged YES / PARTLY / NO by meaning (the AI chat reads them), then the key
points with where each came from. Code checks that every paragraph got a verdict and every quote is word for word
(design: `design-find-mode.md`).
```bash
python tools/run_pipeline.py import-multi a.pdf b.docx --work loneliness --find
python tools/find.py prompt output/loneliness --question "loneliness in men"   # -> find/prompt.md; save the answer as find/answer.txt
python tools/find.py check output/loneliness
```

- Voice research and listening rounds: `research.md`, `listening-notes.md`, `intonation-task.md`.

## Files
- `skills/` the prompts
- `tools/` the code: `run_pipeline.py` (one command per stage), `flow.py` (batches and every check), `import_text.py`, `pdf_import.py`, `ocr_pdf.py`,
  `clean_text.py`, `pdf_text_layer.py`, `render_gemini.py` (audio); the rest is listed in `tool-registry.md`
- `current-workflow.md` the order of work for one source; `tool-registry.md` every step and whether code, a local model or an AI chat does it
- `design-ideas-compressor.md` design of the chapter flow and the dialogue; `design-multi-source.md` the multi-source mode
  (`tools/multi.py`, `skills/multi-source-dialogue.md`)
- `design-find-mode.md` Find in sources (`tools/find.py`, `skills/find-in-sources.md`)
- `design-ui.md` blueprint for a desktop app (one exe or an installer), connecting an AI agent without a terminal, and updates from GitHub (not built)
- `decisions.md` everything dropped or parked, and why; `downloads.md` every download; `requirements.md` what the tools need
- `tbd.md` what we want to add next, sorted by effort and urgency; `listener-profile-template.md` optional profile the analogies can draw on
- `tests/` (`python -m unittest discover tests -v`)
- `checklists.md` before every push (automatic part: `.githooks/pre-push`, turned on with `git config core.hooksPath .githooks`) and every so often

On Windows with Git Bash, pass Windows-style paths to `python` (`$(cygpath -m path)`).
Known limit: text the scan itself cuts off can't be recovered; the pipeline flags it instead of guessing.

## Licence
Podcaster's code is MIT (`LICENSE`). The Windows app bundles PyMuPDF, so the app as a whole is AGPL-3.0, with this repository as
its source; FFmpeg inside it is GPL-3.0. Every part and its licence: `THIRD-PARTY-NOTICES.md` (texts in `licenses/`).
