# Design: a desktop app (blueprint, 2026-12-20; nothing built yet)

Branch `ui-blueprint`. Goal: someone who never opened a terminal downloads **one thing**, double-clicks it, and turns a lesson
files into a checked podcast, a lesson prep or a summary to read. Everything the pipeline needs travels with it: Python, the tools, the prompts, Tesseract
(`eng` + `heb`), ffmpeg. The only things the user brings are an AI chat (or a key) for the writing and a Gemini key for the audio.

Same promise as the CLI: the code checks the script against the source; the UI only makes the steps clickable. The CLI stays.

## Agreed with the author (2026-12-20) and the next step
- **Open source is fine** (answers open question 3): keep PyMuPDF and its AGPL, and put a "Source code" link in the app's About
  page and the installer. What matters: someone who can't code never has to do any of it.
- **The repo goes public when the app is ready** (answers question 8): the public update path of section 5; no releases-only repo.
- **Installer size: up to 150 MB is OK, under 100 MB is the goal.**
- **The installer holds everything needed to run the current code.** Heavy files that aren't required are separate, optional
  installs from inside the app (CrisperWhisper and audio.cpp first; Canary; the legacy Kokoro files).
- **New: an automatic bug reporter** (not designed yet): a crash or a failed step should reach the author in some way, with
  the user's consent and without their source text or keys.
- **The rule for every part (2026-12-21): keep the exact packages and tools the code uses today, so no tool's code changes.**
  The only questions about a part: how big is it, and if big, can it be downloaded separately without a major change? Yes:
  it becomes a separate download. No: it stays in the installer. Trims that rewrite code (lameenc for ffmpeg, our own `.docx`
  reader, Pillow for OpenCV, a custom Tesseract build) are dropped (`decisions.md`); leaving out files the code never loads stays.
- **Installer: Velopack, everything in, about 128 MB (2026-12-21; answers questions 10 and 11).** The author: "the zip version,
  it's a good size". No packs fetched on first use; only the heavy optional files stay Extras. The install choices move to the
  app's first run (8.2); updates come as small deltas.
- **Answers of 2026-12-21:**
  - **UI language: English and Hebrew, with a switch** (Q1). The UI language changes only the app's own screens: the
    output (dialogue, audio) stays Hebrew by default and never follows the UI language or the source's language. The output
    language is its own setting (today's `--language`, default `he`).
  - **First users: a few early testers** (Q2). It must work on a PC with no Python; polish for the public later.
  - **No code signing for now** (Q4): the download message shows the two clicks past "Windows protected your PC".
  - **AI chats: a mix** (Q5): the copy-paste helper first (phase 1, works with any chat), the Claude Desktop extension after.
  - **A guided flow to add a Gemini API key** (asked instead of the way-C trial, Q6): 8.2a. The trial of a Gemini-written
    script is not started.
  - **Updates on every push to `main`** by default (Q9), "stable" selectable in Settings.
  - **Bug reports: a Google Form posted by the app, plus a "Report on GitHub" button; "ask each time" by default** (Q12, Q13).
- **The app runs the tools untouched** (option 1): its own embeddable Python and packages, a small `uv.exe` stand-in, and the
  environment variables the tools already read (section 2). No refactor, no PyInstaller.
- **Next:** phase 0 (section 6), when the author says go. Downloads for phases 2-3 stay queued (`downloads.md`).

## 1. What the user sees
One window, a list on the left (works), the current work on the right as five steps. Each step shows its state (not started /
done / needs attention) and the next button to press.

| Screen | What the user does | What runs underneath |
|---|---|---|
| **Home** | "New podcast" (one file) or "New class" (2-4 files); open an earlier work | lists the work folders under the output folder |
| **1. Text in** | drop a .docx / .txt / .pdf; for a PDF: page range, "repair OCR" on by default; a scan is detected and goes to OCR by itself | `run_pipeline.py import` / `source` + `flow.py batches`; `import-multi` for a class |
| **1b. Read the text** (optional; built 2026-12-23) | step 1's "Read the text: N places to check" (also in quick mode, while it waits for the chat): the page's picture beside the text the OCR read, the doubtful words marked and listed, the flagged paragraphs, the automatic changes; a "wrong -> right" table (a click on a word, or a selection, adds a row) and "Save and read again". English scans and Hebrew PDFs; a text PDF, .docx, .pptx or .txt has nothing to review. Closed once a script exists (reading again could renumber the paragraphs it cites) | English scan: `ocr/page_NNN.txt`, `ocr/review.md`, `img/page_NNN.png`, `clean/low_reliability.md`, `auto_fixes.tsv`, `suspect_words.md`; saving writes `fixes.tsv` and runs `clean_text.py`, `index_paragraphs.py`, `flow.py batches`, the prompt. Hebrew PDF: `source_he.ocr.json` (each page's kept OCR), `source_he.review.md`, `source_he.repairs.log`; saving runs `pdf_text_layer.py --fixes fixes.tsv` (its cache: no page is read again), the import, the prompt. Never a new OCR, no tool change. No word boxes on the picture (`changes-needed-in-code.md` D) |
| **2. Write the script** | one of the ways in section 3: "Copy prompt and open chat", "Write with Claude Desktop", or "Write automatically (API key)" | `run_pipeline.py prompt` / `prompt-multi`; the answer is saved as `dialogue/dialogue_he.txt` |
| **3. Check** | errors in red, warnings in amber, each with its turn (section, host, turn number); a click opens that turn in the editor; "Check again" | `flow.py check-dialogue` / `multi.py check`, results as data instead of printed text |
| **4. Audio** | "Test 2 sections" / "Make the whole podcast"; a progress bar per request, the requests left today per key, a player, "Open folder" | `run_pipeline.py dialogue` (Gemini, cached per request, per-turn loudness when the extra is installed) |
| **Settings** | Gemini keys (with a "Get a free key" link to AI Studio), voices A/B, output folder, AI connection, Extras (download CrisperWhisper) | writes the settings file (section 4) |

- **Hebrew first.** The dialogue editor and the check results are right-to-left with mixed English; the browser engine does this
  well, which is one reason for a web-based UI (section 4). The UI's own language: English or Hebrew (a switch); it never changes the output language.
- Long jobs (OCR of a book, the audio) run in the background and can be cancelled; their log goes to the work folder as now.

## 2. Architecture (option 1, chosen 2026-12-21: the tools are not touched)
The app runs the repo's tools exactly as a terminal does today and reads the files and text they already write. No tool's code
changes; the repo checkout and its CLI keep working as now.
```
 %LOCALAPPDATA%\Podcaster\current\         (Velopack's app folder; replaced as a whole on update)
   Podcaster.exe     launcher (C#, app\launchers\Podcaster.cs): starts python\pythonw.exe app\main.py (python.exe for --mcp, --doctor)
   python\uv.exe     stand-in for uv (C#, app\launchers\uv.cs, 9 KB): "uv run <script> <args>" -> python.exe <script> <args>
                     same exit code; ending it ends the script (a job object). Beside python.exe, so Windows finds it first
   python\           the official Windows embeddable Python 3.13 (python.org), + Lib\site-packages: the exact packages of today
                     (pymupdf, opencv-python-headless, numpy, symspellpy, python-docx, imageio-ffmpeg with its ffmpeg), unused files left out
   tesseract\        Tesseract 5.5 program + its DLLs + tessdata\eng, heb (the same files as the UB Mannheim install)
   tools\, skills\   copied from the repo as they are
   app\              new: main.py (local web server, standard library), ui\ (HTML/JS), the MCP mode
 Extras (downloaded on request, outside the app folder): audio.cpp Vulkan + CrisperWhisper (+ Canary, Kokoro)
```
**How each tool finds what it needs, with no change to it** (all already read by the tools today):
| Need | Today in a terminal | In the app (set by `Podcaster.exe` / `app\main.py` for each run) |
|---|---|---|
| `uv run tools/x.py` (`run_pipeline.py`, `render_picks.py`) | the real uv | `python\uv.exe`: Windows looks in the starting program's folder first, and `python\` is also first on `PATH`; it runs the bundled Python, whose `site-packages` already has every package |
| `sys.executable tools/x.py` | the uv/system Python | the bundled `python.exe` |
| Tesseract | `TESSERACT_CMD`, `PATH`, `C:\softwares\...` | `TESSERACT_CMD=...\tesseract\tesseract.exe`, `tesseract\` on `PATH`, `TESSDATA_PREFIX=...\tesseract\tessdata` (so a user's own Tesseract settings can't swap the languages) |
| ffmpeg | imageio-ffmpeg's own binary | the same (inside `site-packages`) |
| Gemini keys | `.env`, `GEMINI_API_KEY`, `GEMINI_API_KEY_2`... | the same variables, filled from Windows Credential Manager for that run only (never written to a file) |
| Output folder | `PODCASTER_OUTPUT` in `.env` | `PODCASTER_OUTPUT` = the folder picked on first run (`Documents\Podcaster`) |
| Extras | `--asr-cli`, `--align-model`... defaults under `~/StudyAudio` | the same flags, pointing into the Extras folder |
| UTF-8 console | `PYTHONUTF8`, set by `run_pipeline.py` | `PYTHONUTF8=1`, `PYTHONIOENCODING=utf-8`; and `site-packages\sitecustomize.py` (`app\site_fix.py`), because the embeddable Python's `._pth` file makes it isolated: it may ignore those variables. It sets UTF-8 on stdin/stdout/stderr when UTF-8 mode is off |
| The tool's own folder on `sys.path` | added by Python | the same `sitecustomize.py` adds it when the `._pth` file's isolation leaves it out (the tools that import a neighbour also add it themselves) |
| Microsoft C++ runtime (`msvcp140.dll`, needed by PyMuPDF) | installed with Visual Studio / other programs | copied into `python\` by the build: the embeddable Python ships only `vcruntime140*.dll`. The build checks every DLL every file imports: inside the folder or part of Windows, or the build stops |

**How the UI gets results:** it starts `python tools\run_pipeline.py ...` (and `flow.py check-dialogue`, `multi.py check`) as
child processes, streams their printed lines to the progress view, and reads the work folder (`manifest.json`, `review.md`,
`dialogue\dialogue_he.txt`, the audio). Check results are read from the printed text: each line is shown as printed, and a
pattern finds "section / host / turn" to make it a link to that turn. If a message's wording changes, the line still shows;
only its link can be lost (a test in the app's suite catches that). Cancel = end the child process, as Ctrl+C does now.

The Claude Desktop extension (phase 4) starts `python\python.exe app\main.py --mcp` directly: `Podcaster.exe` is a window
program, and a window program's stdin/stdout don't reliably reach a console child.

Phase 0 (no tool changes; built 2026-12-21): the two small C# programs (compiled with the C# compiler that ships with Windows'
.NET Framework 4.x: nothing to download, and the exes run on every Windows 10/11), `app\appenv.py` (the table above),
`app\build_app.py` (lays out the folder: embeddable Python + `pip install --target --no-deps` of `app\requirements-app.txt` + the
unused-file list of section 9 + Tesseract + `tools\`, `skills\`, `app\`), `app\main.py --doctor` (self-check), and the workflow
`.github/workflows/app-build.yml` that builds the folder on a clean GitHub machine and runs the self-check there.
The build also writes `THIRD-PARTY-NOTICES.txt` (each part, its licence, where its source is), and can run offline:
`--site-packages DIR` copies the pinned packages from a Python that already has them (exact versions checked).

**Trial of 2026-12-21 (this machine, offline):** an embeddable-style Python made from this machine's Python 3.13.14 files
(same layout and `._pth` file as python.org's zip), the packages copied from the installed ones, no Tesseract. Results:
- the folder is 293 MB on disk without Tesseract; the build added `python\msvcp140.dll` and found no other DLL missing;
- with `PATH` cut to Windows' own folders, the self-check passed everything but Tesseract: packages, https certificates,
  ffmpeg, the stand-in, a Hebrew `run_pipeline.py import`. `Podcaster.exe --doctor` gave the same result;
- the `._pth` file does turn on `safe_path` (the script's folder is left off `sys.path`; `site_fix` puts it back and the
  tool found its neighbour), and `PYTHONUTF8` is still honoured (`utf8_mode` 1);
- the whole test suite (305 tests) passed when run by that app Python, with only the pinned packages.
Settings: `%APPDATA%\Podcaster\settings.json`; keys in Windows Credential Manager (`keyring`). **Portable mode:** a `portable`
file next to the exe keeps settings, keys (in a local file, with a warning) and work beside it.

Why a web UI in a native window: Hebrew/RTL and mixed text render correctly; the same API serves the window, a browser, and the
MCP tools; no build step is needed (plain HTML/JS, or Preact + htm as one vendored file). Not chosen: Tkinter (weak RTL),
PySide6/Qt (about 100 MB more, LGPL to honour), Electron or Tauri (a second runtime beside Python). Reasons in `decisions.md`.

## 3. Connecting the AI agent (research of 2026-12-20; sources at the end)
The writing step needs a strong language model. The question: can a non-developer connect one with clicks and links only?
**Yes, in two ways that need no technical step: the copy-paste helper (A) and a Claude Desktop extension (B).** A plain web link
cannot connect a chat on claude.ai to a program on the user's PC: that needs a server on the internet (D).

| Way | What the user does | Cost | Limits | Plan |
|---|---|---|---|---|
| **A. Copy-paste helper** (any chat) | Press "Copy prompt and open chat": `prompt.md` goes to the clipboard (or is shown as a file to attach), the chosen chat opens in the browser. Paste, wait, then paste the answer into the app's box (or drop the saved file on it) | the user's own chat plan | The prompt with the whole source is long: attaching the file is safer than pasting. Claude Desktop opens with a prefilled message through `claude://claude.ai/new?q=...` (up to about 14,000 characters): enough for an instruction, not the source. The web `claude.ai/new?q=` prefill is reported broken: don't rely on it | **Phase 1.** Works for everyone; this is today's workflow made clickable |
| **B. Claude Desktop extension** (`.mcpb`) | Double-click `Podcaster.mcpb` (or drag it into Claude Desktop) once. Then in Claude: "make a podcast of lesson 6". Claude reads the prompt, writes, calls the check, fixes the errors, saves the dialogue and can start the audio | the user's own Claude plan (Claude Desktop calls our local tools; that is Anthropic's own app, which is allowed) | Needs the Claude Desktop app (Windows or macOS), not the web page. The extension directory no longer takes `.mcpb` listings, so we hand out the file ourselves. Long chapters still meet the chat's context limit; the tools hand the source over batch by batch | **Phase 4.** The real "agent" way: what Claude does in this repo today, without a terminal |
| **C. API key in the app** (one button, no chat) | Settings: "Get a key" opens the provider's page; paste the key (the same steps as the Gemini audio key today). "Write automatically" then writes, checks and fixes in a loop | Gemini: the key the user already has (free tier, but its text may be used by Google; daily limits on text models are unclear, reported as low as 20 a day: check AI Studio). Claude: an Anthropic Console key, paid per token, separate from a Claude subscription | Quality of a Gemini-written script is untested against the checks and by ear | **Phase 5, after a trial**: offered only if a Gemini-written script passes `check-dialogue` and the author's listening |
| **D. Remote connector** (paste a URL into claude.ai "Add custom connector", or ChatGPT developer mode) | Paste one URL in the chat's settings: the most "link-like" way, and it works on the web and phone | needs a server | The chat's servers call the URL over public HTTPS (no custom port), so a program on the user's PC needs a tunnel, or we host a server that holds the user's files and keys | **Parked** (`decisions.md`) |
| **E. "Sign in with Claude" inside our app**, using the user's Pro/Max plan | - | - | Anthropic's terms: third-party apps may not offer claude.ai login or use a subscription's credentials; products use API keys | **Dropped** (`decisions.md`) |

**Way B in detail.** `Podcaster.exe --mcp` is a stdio MCP server over the same core. Tools (names are a first draft):
`list_works`, `new_work(file)`, `get_prompt(work, part)` (the step-7 rules, then one batch at a time), `save_dialogue(work, text)`,
`check_dialogue(work)` (the findings as data), `render_audio(work, sections)` (starts a job), `job_status(job)`.
The `.mcpb` bundle holds a manifest and a tiny launcher that starts the installed exe; the installer can open it for the user
at the end ("Connect to Claude Desktop"). A write-and-check loop like this is how the scripts are made today, so the checks keep
the model honest the same way.

## 4. Packaging: one build, three forms
| Form | What it is | For |
|---|---|---|
| **Installer** (default) | Velopack `Podcaster-Setup.exe`, per-user install (no admin) into `%LOCALAPPDATA%\Podcaster`, Start-menu shortcut, uninstaller; the choices on first run (section 8) | most users |
| **Portable folder** | the same folder as a `.zip`, with the `portable` marker: settings and work stay beside it | a USB stick, a locked-down PC |
| ~~Single-file exe~~ | dropped 2026-12-21 with PyInstaller (option 1 runs loose `.py` tools); `Podcaster-Setup.exe` is already one file | - |

- **Builder:** no freezer (chosen 2026-12-21, option 1): the official embeddable Python + the packages + the tools as files,
  laid out by a build script and packed by Velopack. No unpacking on start, and fewer antivirus false alarms than PyInstaller.
- **WebView2** is part of Windows 11 and most Windows 10 machines; the installer adds Microsoft's small bootstrapper for the
  rest. Without it the app opens in the default browser.
- **Size:** measured per part in section 9: about 128 MB as Velopack's zip package with everything in (unused files left out;
  91 MB would be the LZMA equivalent), about 350 MB on disk. Chosen 2026-12-21.
- **Not inside:** audio.cpp + CrisperWhisper (1.72 GB, non-commercial licence) and Canary: an "Extras" download in Settings, with
  its size shown. Without it the audio is still made (whole requests levelled, as today). The legacy Kokoro path is not shipped.
- **Signing:** an unsigned exe gets Windows SmartScreen's "Windows protected your PC" warning (More info -> Run anyway). A code
  signing certificate removes it over time; until then the download page says what to expect. See open question 4.
- **Build machine:** a GitHub Actions Windows runner builds all three forms on each push to `main` (section 5), so nothing large
  is downloaded on the author's PC. A macOS build (`.app`/`.dmg`) can come later from the same code.

**Licences to honour when we hand out the exe** (the repo is MIT):
| Part | Licence | What it asks |
|---|---|---|
| PyMuPDF | **AGPL-3.0** (or a paid licence) | handing it out makes the whole bundle AGPL: the source must be offered to every user (easy if the repo is public; not compatible with a private repo, section 6). Or replace it with pypdfium2 (Apache/BSD) for rendering and text. Open question 3 |
| ffmpeg (imageio-ffmpeg's build) | GPL or LGPL, depending on the build flags | licence text + a pointer to the source; prefer an LGPL build |
| Tesseract + tessdata | Apache-2.0 | licence and notice files |
| CrisperWhisper | non-commercial | not bundled (Extras); the user accepts it on download |
| Python (embeddable), pywebview, Velopack | PSF; BSD; MIT | notices |

## 5. Updates: push to `main`, the user's app offers the new version (research of 2026-12-20)
The source stays in the GitHub repo and nothing else is hosted: GitHub Actions builds the app, **GitHub Releases** holds the
files, and the app asks GitHub for the latest version. There is no server to push a message to the users, so the app **polls**:
on start and every few hours while it is open. The pop-up shows within hours of the push, not seconds.

**Two channels (2026-12-23).** `main` builds the release (Velopack's default channel, `win`); the `beta` branch builds a
GitHub pre-release on the `beta` channel (`MAJOR.MINOR.RUN-beta`). Settings -> "Version and updates" -> "Updates from:
Release / Beta" (`update_channel`; empty = the channel the build came from, in `build-info.json`). The updater asks for
that channel (`UpdateOptions(ExplicitChannel=...)`, pre-releases read only on beta) and allows a downgrade, so going back
to Release installs the latest release. Beta-only features check `beta_features()`. The update offer shows in three places:
the green bar under the top with its button beside the words, a "⬆ Update" badge in the top bar on every screen, and the
first panel of Settings.

```
git push main --> GitHub Actions (Windows runner): tests -> lay out the app folder -> vpk pack -> Release "v1.0.N" (app/VERSION + the run number)
                                                                     (Setup.exe, portable zip, full + delta package, feed file)
user's app, on start and every 6 h --> reads the feed of the latest release --> newer? --> pop-up:
   "Version 1.0.N is ready. What's new: <commit titles since your version>   [Update and restart] [Later]"
   --> downloads in the background (a delta: a few MB when only code or prompts changed) --> swaps on restart
```

**The workflow** (`.github/workflows/release.yml`, phase 3):
- `on: push: branches: [main]`, with `paths-ignore` for the notes (`*.md` outside `skills/`, `benchmarks/`), so a pushed note
  doesn't pop up an update. Tests must pass, or nothing is published.
- Version from the date and the run number (`0.YYYY.MMDD.N`), so every build is newer than the last without a manual bump.
- Release notes: the commit titles since the previous release (they already read as plain sentences).
- Build minutes: free for a public repo. A private repo on the free plan gets 2,000 minutes a month and Windows runners count
  double, so at about 10 minutes a build roughly 100 pushes to `main` a month (verify on the account's billing page).

**The updater: Velopack (chosen 2026-12-21).** One tool gives the installer, the portable zip, delta packages, a GitHub Releases
source and the in-app update call, with an official Python package and a PyInstaller example. It installs per user (no admin)
and swaps the app folder on restart, so a running app is never overwritten. It replaces the Inno Setup installer of
section 4. Caution: its Python package on PyPI was published as development builds (PyPI shows a plain `1.2.161` on 2026-12-20);
trial it in phase 3 before relying on it. Two costs found while designing the installer (section 8, 9): its `Setup.exe` is
one-click (no wizard pages: no install location, no component choice), and its packages are zip files, so the first download
is about 40% bigger than an Inno Setup LZMA installer (128 MB against 91 MB with everything in, section 9). Its deltas make every
later update small.

**Fallback without Velopack** (more code, same pop-up): read the latest release (`api.github.com/repos/OWNER/REPO/releases/latest`),
compare versions, download the asset, check its SHA-256 (published beside it), then
- installer: run the new `Podcaster-Setup.exe /VERYSILENT /CLOSEAPPLICATIONS` and quit;
- portable zip: unpack beside the app; a small `update.cmd` swaps the folders after the app quits;
- single-file exe: download `Podcaster.new.exe`, rename the running exe to `.old` (Windows allows renaming a running exe), move the
  new one in, restart, delete `.old` on the next start. Velopack doesn't update a single-file exe, so this form uses this path, or
  only says "a new version is on the download page".

**Rules that keep updates safe and quiet:**
- Never during a job: the pop-up waits until an OCR run or an audio render ends. "Update and restart" is offered, never forced.
- Settings, keys and work folders live outside the app folder (section 2), so an update never touches them. A change to the
  work-folder format comes with a migration that runs once on the new version's first start (each work's `manifest.json`
  records the app version that wrote it).
- Prompts, checks and data files ship inside the app version, never as a separate download, so a prompt always matches the
  checks that read its output.
- A bad release is fixed by pushing a fix or a revert to `main`: it becomes the next, newer version.
- Integrity: files come over HTTPS from GitHub and their hash is checked against the feed. The GitHub account needs two-factor
  sign-in: whoever can push to `main` ships code to every user. Signing the exe in the workflow (section 4) also keeps
  SmartScreen quiet after each update.
- Optional channels: "main" (every push, the author's ask) and "stable" (tagged versions only), picked in Settings.

**Public or private repo** (its visibility couldn't be checked from here; open question 8):
| | Public repo | Private repo |
|---|---|---|
| Update check | no token. The feed comes from the release's download link, which isn't API rate-limited (the REST API allows 60 calls an hour per IP without a token, still enough for a check on start) | every request needs a token. A token inside the exe can be pulled out by anyone who has the exe, and it opens the source |
| Way out | - | keep the source private and publish only the builds to a second, **public releases-only repo** (`podcaster-releases`); the private repo's workflow uploads there with a token kept in its secrets. Still nothing hosted beyond GitHub |
| PyMuPDF (AGPL) | the source is already offered | conflicts with a private source: switch to pypdfium2 first (open question 3) |

## 6. Phases (each ends with tests passing and something the author can try)
0. **App shell, no tool changes** (section 2), **built 2026-12-21**: the `python\uv.exe` stand-in and the `Podcaster.exe`
   launcher (C#), the environment table (`app\appenv.py`), the build script (`app\build_app.py`), the self-check
   (`app\main.py --doctor`), tests (`tests\test_app_shell.py`). Tried here offline: a whole app folder built and checked
   (section 2, "Trial"); the same build with Tesseract runs on GitHub Actions (`app-build.yml`). No UI yet.
1. **UI in the browser** (`app\main.py`, standard-library server): text in, way A for writing, the check view with
   jump-to-turn links, audio. Single source first. Runs the tools as child processes. **First version built 2026-12-21:**
   `app\server.py` (local server on 127.0.0.1, a session token, one job at a time, Cancel ends the whole tool tree),
   `app\store.py` (settings in `%APPDATA%\Podcaster`, Gemini keys in Windows Credential Manager), `app\ui\` (plain HTML/JS/CSS,
   English and Hebrew, right to left in Hebrew). Screens: Podcasts (drop a file; each podcast's steps), a podcast's four steps
   (import with the paths of `current-workflow.md`: a Hebrew PDF through `pdf_text_layer.py`, an English scan through `source`;
   make and copy the prompt, open a chat, paste the answer; check with links from "B3 A (turn 41)" to that turn in the editor;
   test 2 sections / the whole podcast, players), Settings (languages, output folder, the guided key flow of 8.2a, self-check,
   quit). Tests: `tests\test_app_ui.py` (upload -> import -> prompt -> save -> check through the API). Not yet: a window
   (phase 2), the first-run pages, review of the OCR text (screen 1b; built 2026-12-23), multi-source, a folder picker.
   **Round 2, the author's notes of 2026-12-21:** (1) a first-run setup: screen and podcast languages, the Gemini key,
   the output folder (Documents\Podcaster by default, Desktop offered; Windows' real folders, OneDrive included), the extra
   tools, then the self-check; (2) a running step is unmistakable: a moving bar at the top, the step's card outlined with a
   live box (what runs, the time, the last line), buttons disabled; (3) "Show the text" works for .txt/.docx too (from
   `clean/paragraphs.json`); (4) the prompt is made right after the import, and one big "Copy the prompt" button copies it
   (no file to attach); (5) step 3 "Improve the script": the check runs by itself when a script is saved, and the page shows
   only how many improvements are possible ("N of them must be fixed"), one "Copy the improvement request" button (the
   checker's findings and how to answer, for the same chat) and a box for the improved script, again while improvements
   remain; the findings list and the editor are no longer shown; (6) Google Cloud's own 1:33 video on getting a key, played
   on request inside the key page (`KEY_VIDEO` in `app/ui/app.js` sets the start and end); (7) the copied prompt asks the chat
   for a name on its first line ("TITLE: ..."); the app takes that line off the script, keeps the name in `WORK\_app.json`,
   and saves the finished audio as `WORK\<name>.mp3` (a name Windows accepts); (8) setup's extra tools (`app/extras.py`:
   audio.cpp 0.9.6 Vulkan, CrisperWhisper q8_0, Canary q8_0, pinned by URL, size and SHA-256, resumable, or the files already
   on the PC), and a last check that lists each step with its rough time before it runs, ticking them as they pass; with the
   extras it adds: Windows' own voice speaks a test sentence and each installed model must hear it. The audio step shows the
   minutes and Gemini requests a script needs, and, with the extras, per-turn levelling and an optional listening check with
   their extra minutes. Icon: option 4 ("turns": a waveform whose bars change colour halfway, one host handing
   over to the other; the author's pick, after first choosing option 5), `app/ui/icon.svg` + a 4-bar drawing for 16-24 px,
   `app/launchers/podcaster.ico` made by `app/make_icon.py` (Edge draws each size; no download).
   The free tier, as told to users: "about 10 audio requests a day" (community reports for Gemini TTS, 2026; Google publishes
   no number), not "10 files": one request is about 4-5 minutes of audio, so a 20-minute podcast takes about 5.
   **Round 3 (2026-12-21):** rename a podcast (its finished file follows the name); a theme setting (like Windows, light,
   dark); a failed step shows a panel in that step, also after a reload: run the self-check, or see and send a report
   (section 10's rules: step, exit code, versions, the last 40 log lines with paths, file names, keys and any Hebrew or quoted
   text removed; "Copy the report" or a prefilled GitHub issue; the Google Form comes when the author has made it); the
   "Test 2 sections" button is now "Listen to a sample", explained as a short piece of the full podcast (its opening and first
   part, with their minutes, 2 of the day's requests), played on its own until the full podcast is made; a finished podcast greys out its steps and offers
   "Make another podcast from this article": a new podcast folder with the article already read (upload, `source*.txt`,
   `clean/`, `flow/`, `ocr/`, settings) and a fresh prompt, without the script, the audio or the name; the same file uploaded
   again under any name is recognised by its SHA-256 and its read text offered instead of reading (or OCR) again.
   **Round 4 (2026-12-21):** ratings (10.4); delete, from the podcast's page: "Delete the audio only" (the podcast and its
   script stay) or "Delete this podcast" (to the Recycle Bin; the article's read text moves to `OUTPUT\.library\<sha256>`,
   so the same file uploaded later under any name is offered "its text is still here" and isn't read again); a sample is
   tied to the exact script it was made from (its SHA-256): saving a new script in the app deletes it, a script changed
   outside the app hides it; the podcasts list marks a podcast that has a sample.
   **Round 5 (2026-12-21):** the extra tools download in the background (their own job slot, beside the tool jobs): setup goes
   on at once, the header shows the progress, and the Check page, if reached during the download, says the check waits for the
   new tools (it tests them too) and offers "Start using Podcaster now"; the check runs once they're installed, or later
   from Settings. Users who skip the extra tools, or already have them, see the check as before. Deleting moves to
   Podcaster's own bin (`OUTPUT\.bin`): the audio only, or the whole podcast, as chosen; the bin (🗑 in the header, with
   a count) restores either (a podcast whose name was taken meanwhile comes back as NAME-restored) or deletes it forever
   (then to Windows' Recycle Bin); deleted podcasts are not on the main page.
   **Quick mode, "I trust you, Podcaster" (2026-12-21):** on by default for new podcasts (Settings switches the default;
   a link on each podcast switches it; podcasts made before stay detailed; "another podcast" keeps its parent's mode). One card
   with five stages (reading, your AI chat, checking, audio, done) shows only what needs the user: copy the prompt and paste
   the answer; must-fix items (one more round in the chat, or "Make the podcast anyway"); the Gemini key if missing. The rest
   starts by itself: reading with defaults (all pages, repairs on, the language detected; a file read before is reused), the
   prompt, the script check, the full audio (no sample, no listening check: the long one). Suggestions are skipped. A failure
   stops it with the problem panel; nothing retries in a loop. A finished quick podcast shows its finished card only.
   Why on by default: the users are people who want the podcast, not the steps; asking each time would be one more step.
   **Arabic (2026-12-21):** the screens in Arabic (a third interface language, right to left; job names translated
   in Hebrew and Arabic too). Podcasts in Arabic need changes to the tools: listed in `changes-needed-in-code.md`, parked.
   **Round 6 (2026-12-22, from the 10 ideas):** quick mode runs on the server (`App.advance`: after an upload, after each
   step, and a one-minute scheduler), so it goes on with the page closed, and a Windows notification says when a podcast is
   ready; a real failure stops it ("Try again"). The daily limit: the audio step's "daily request limit is used up (resets
   in ...)" is remembered and the same step runs again after the reset (the tool's cache makes only what's missing); the
   page says when. The player: 1x-1.75x, carries on where you stopped (HTTP Range), marks a podcast listened at 95%; a "jump to a part" list from the MP3's chapters (beta 1.3).
   Organising: a course and tags per podcast, search in titles/courses/tags/scripts, course filters, "not listened yet".
   Voices: setup page 3 and Settings, 30 Gemini voices (8 shown first) with a sample made once per voice and language
   (one request) and kept; the two hosts are passed to `run_pipeline.py dialogue --voice-a/--voice-b`. A copy of each
   finished podcast into a chosen folder (Google Drive for desktop's "My Drive" detected), the phone link on the home
   network (its own token, a QR code; `app/ui/qrcode.js`, MIT). Parked in `tbd.md`: the Claude Desktop extension, the
   Drive API route, MP3 chapters, OCR review and class mode (high), study aids (low).
   **Try it:** double-click `dist\Podcaster\Podcaster.exe` (built here, see "Trial"), or `python app\main.py` in the repo;
   on a clean Windows: `python app\sandbox.py --app dist\Podcaster`, then double-click `dist\sandbox\Podcaster-sandbox.wsb`.
2. **Window + app folder + portable zip** (pywebview); tried on a second Windows account that has no Python, uv or Tesseract.
3. **Release workflow and updates** (section 5): build on push to `main`, Velopack installer and portable zip, the update
   pop-up, the Extras download, the bug reporter (section 10).
4. **MCP mode + `.mcpb`** (way B).
5. **Multi-source screens; way C** if its trial passes.

## 7. Open questions for the author
1. ~~UI language~~ answered 2026-12-21: English and Hebrew with a switch; the output stays Hebrew, independent of it.
2. ~~Who first~~ answered 2026-12-21: a few early testers.
3. ~~PyMuPDF's AGPL~~ answered 2026-12-20: keep PyMuPDF, open source with a source link.
4. ~~Code signing~~ answered 2026-12-21: not for now; the download message explains the warning.
5. ~~Claude Desktop or web chat~~ answered 2026-12-21: a mix; way A first, way B after.
6. Way C (a Gemini-written script): the author asked for a guided Gemini-key flow (8.2a); the trial itself is not started.
7. Downloads for phases 2-3 (the embeddable Python, pywebview, Velopack's `vpk`) are queued in `downloads.md`; the build runs on GitHub's machines.
8. ~~Public or private repo~~ answered 2026-12-20: public when the app is ready.
9. ~~Update channel~~ answered 2026-12-21: every push to `main` by default; "stable" in Settings.
10. ~~Packs fetched on first use~~ answered 2026-12-21: none, everything in.
11. ~~Inno Setup or Velopack~~ answered 2026-12-21: Velopack (zip, about 128 MB).
12. ~~Bug-report channel~~ answered 2026-12-21: a Google Form posted by the app, plus a "Report on GitHub" button.
13. ~~Reports by default~~ answered 2026-12-21: ask each time.

## 8. Installer, first run, Extras and uninstall (draft of 2026-12-20)
Per user, no admin, nothing asked twice. **Velopack was chosen (2026-12-21)**: its `Setup.exe` shows only a progress splash
and installs to `%LOCALAPPDATA%\Podcaster`, so the choices of 8.1 are made on the app's first-run pages (8.2). 8.1 stays as the
list of those choices (and the design if Inno Setup ever comes back). The portable zip and the single-file exe use 8.2 too.

### 8.1 Installer pages (Inno Setup design, not used: its choices move to 8.2)
| Page | What the user sees | Notes |
|---|---|---|
| **Welcome** | "Podcaster turns a lesson file into a two-host podcast. It installs for you only: no administrator needed." Version, size on disk (~235 MB), links "Licence and source code" (AGPL; opens the repo) | no licence click-through: the AGPL doesn't ask for one |
| **Install location** | `%LOCALAPPDATA%\Programs\Podcaster`, [Browse], free space on that drive | a folder the user can write to; warns if the folder is synced by OneDrive (thousands of small files) |
| **Optional components** | [x] Start-menu shortcut (always) · [ ] Desktop shortcut · [x] Connect to Claude Desktop (shown only if `%APPDATA%\Claude` exists) · [ ] Download the word-by-word levelling (1.75 GB) after the first start | nothing large is downloaded by the installer: the Extras box only queues the download in the app (8.3), so the installer works offline |
| **Installing** | one progress bar; then "Checking the Edge WebView2 runtime" | WebView2 missing (rare on Windows 10/11): the bundled 2 MB bootstrapper installs it per user (needs internet). Offline: the app opens in the default browser instead (section 2) |
| **Finish** | [x] Open Podcaster · [Connect to Claude Desktop] button (if picked or detected) · "What's new" link | the button opens `Podcaster.mcpb`; Claude Desktop shows its own "Install extension?" dialog. Claude not installed: the button reads "Get Claude Desktop" and opens its download page |

Updates never show these pages: they run silently (`/VERYSILENT`, or Velopack's swap on restart, section 5).

### 8.2 First run of the app (5 short pages, each can be skipped and found again in Settings)
1. **Welcome**: what the app does in 3 lines; UI language: English / עברית (screens only; the podcasts stay Hebrew).
2. **Audio key (Gemini)**: the guided flow of 8.2a. Skip: the audio step starts the same flow when it first needs a key.
3. **How to write the script**: "Copy into my AI chat" (way A, default) · "Claude Desktop" (way B; preselected if Claude
   Desktop is installed and connected) · "API key" (way C, only after its trial).
4. **Where your podcasts go**: `Documents\Podcaster`, [Change]. Portable copies default to a `work` folder beside the app.
5. **Problem reports** (section 10): "Ask me each time" (default) · "Send automatically" · "Never". [Show an example report].
Then the Home screen with "New podcast" and a small sample lesson ("Try it with a sample") so the first run ends with audio.
With Velopack (open question 11, option 2), pages 1-5 also hold the installer's choices: desktop shortcut, Claude Desktop, Extras.

### 8.2a Guided flow: add a Gemini API key (the author's ask, 2026-12-21)
For a classmate who has never seen an API key. About 2 minutes, one screen per step, each with a screenshot of the Google page
(English and Hebrew), a [Back] and a "Something looks different" link to the help text.
| Step | The user sees | The app does |
|---|---|---|
| 0. Why | "The voices are made by Google's Gemini. You need your own free key: like a password that lets this app ask Gemini for audio. It's free; keep it to yourself." [Start] | - |
| 1. Sign in | [Open Google AI Studio] "Sign in with your Google account (a Gmail account works)." | opens `aistudio.google.com/apikey` in the default browser |
| 2. Create | "Press **Create API key**. If asked for a project, pick the one offered or press Create." Screenshot with the button circled | - |
| 3. Copy | "Press **Copy** next to the new key, then come back here." | watches the clipboard while this step is open for text shaped like a Gemini key (`AIza` + 35 characters) and fills it in (the user sees "Key found"); a [Paste] button and a box as the fallback |
| 4. Test | "Checking your key..." then "Your key works" | lists the models (uses none of the day's audio requests). Errors in plain words: wrong or partly copied key; Gemini not available in this country; no internet; Google's terms not accepted yet (open AI Studio once) |
| 5. Saved | "Saved on this PC only (Windows Credential Manager)." Optional: [Add a second key] | a second key helps only if it is in **another Google project** (limits are per project): the step says so and shows how to make a new project |

- Settings -> Keys: each key masked (`AIza...x7Q`), [Test], [Remove], and requests used today per key (the daily limits,
  section 1, screen 4). The key never goes into work folders, logs or bug reports (section 10).
- Privacy line on step 0: "On the free tier Google may use the text it receives to improve its products" (the dialogue text).

### 8.3 Optional heavy installs (Settings -> Extras)
```
 Extras                                                                    Disk free: 41 GB
 +--------------------------------------------------------------------------------------+
 | Word-by-word levelling and listening check                   1.75 GB download       |
 | Cuts the audio into turns so both hosts sound equally loud; checks the audio for      |
 | skipped words. CrisperWhisper + audio.cpp (Vulkan) + ffmpeg. Licence: non-commercial,  |
 | personal study only [Read licence]                                                    |
 | [ Download ]   or [ Use files I already have... ]                                    |
 +--------------------------------------------------------------------------------------+
 | English listening check (Canary 180M)                        0.25 GB   [ Download ]  |
 | Narrator voice, legacy (Kokoro)                              0.35 GB   [ Download ]  |
 +--------------------------------------------------------------------------------------+
 While downloading: [=========>          ] 41%  720 MB of 1.75 GB  1.2 MB/s  ~14 min  [Pause] [Cancel]
 Installed:  Word-by-word levelling  v2.0  1.8 GB on disk                       [ Remove ]
```
- Files come from their upstream homes (Hugging Face `audio-cpp/audio.cpp-gguf`, audio.cpp's GitHub release, an LGPL ffmpeg
  build), each pinned in the app by URL, size and SHA-256; a file that fails the hash is deleted and fetched again.
- **Weak internet first:** resumable downloads (HTTP Range); a dropped connection resumes by itself; Pause survives a restart.
  Disk space is checked before starting. A licence that needs acceptance (CrisperWhisper) is shown and accepted first.
- Kept in `%LOCALAPPDATA%\Podcaster\extras\<name>\<version>`, outside the app folder, so updates never remove them.
- "Use files I already have" points at an existing folder (the author's `~/StudyAudio/engines`) and checks the hashes.
- The audio step offers the Extra only where it helps: "Turns are levelled per request. For per-turn levelling, add the Extra".

### 8.4 Uninstall
- From Windows Settings -> Apps (per-user entry, no admin) or the Start-menu "Uninstall Podcaster".
- One page: "Remove Podcaster. Your podcasts in `Documents\Podcaster` are kept." Two boxes, unchecked:
  [ ] Also remove the Extras (1.8 GB) · [ ] Also remove my settings and keys (Credential Manager entries, `%APPDATA%\Podcaster`).
- Work folders are never deleted by the uninstaller. The Claude Desktop extension belongs to Claude Desktop: the page says
  "Remove 'Podcaster' in Claude Desktop -> Settings -> Extensions"; until then its launcher answers "Podcaster is not installed".
- Portable copy: delete the folder; nothing else was written outside it.

## 9. The smallest installer (measured 2026-12-20)
### 9.1 Method
Second Windows machine, Python 3.13 (Store) and the pip packages of `downloads.md` (pymupdf 2.2, opencv-python-headless
5.1.0.95, numpy 2.5.5, symspellpy 6.10.2, python-docx 1.2.0 + lxml 6.2.1, imageio-ffmpeg 0.8.2). Each part compressed in
Python: **LZMA2 preset 9, solid** (what Inno Setup's `lzma2/ultra64` does) and **zip deflate-9 per file** (what a zip or a
Velopack package does). About 1.5 min on 16 cores. Not on this machine, so estimated: Tesseract (from its 48 MB installer and the
earlier install), the UI libraries (from their PyPI wheel sizes, 2026-12-20). The script (a
throwaway, not in the repo) read each part's files and summed the compressed sizes.

Found on the way (and corrected by the trial build of 2026-12-21: the 50 MB of layout models and 7 MB of C headers,
`pymupdf/layout` and `pymupdf/mupdf-devel`, ship inside the pymupdf package itself; the build leaves them out, the tools never
load them): **PyMuPDF 2.2 now pulls in `pymupdf-layout`, `pymupdf4llm`, onnxruntime, networkx** and more as required
packages (105 MB unpacked, 46.5 MB LZMA). `import pymupdf` loads none of them (checked), so the build must leave them out
explicitly, or the installer gains 46 MB for nothing.

### 9.2 Sizes per part (MB). Rule: exact packages, no code change (Agreed, 2026-12-21)
"Left out" means files the code never loads; every package and its version stay as today.
| Part | Unpacked | LZMA as is | Left out (no code change) | LZMA in the build | Zip in the build | Separate download possible without a code change? |
|---|---|---|---|---|---|---|
| Python runtime (about the embeddable Python's size) | 25.9 | 6.6 | tests, tkinter, idle | 6.6 | 9.1 | no: it runs everything |
| PyMuPDF 2.2 core | 49.1 | 14.3 | the 2.2 extras (layout, onnxruntime, networkx...: 46.5 MB), never imported | 14.3 | 19.5 | **yes**: the same wheel's files on `sys.path` from the packs folder |
| OpenCV (opencv-python-headless 5.1.0.95) | 125.8 | 31.3 | `opencv_videoio_ffmpeg` (video only, never loaded) | 19.1 | 29.4 | **yes** (with numpy), as above |
| numpy 2.5.5 (+ OpenBLAS) | 39.8 | 7.2 | tests, `.pyi`, headers | 5.9 | 9.8 | **yes**: used only by `ocr_pdf.py`, so it goes with OpenCV |
| lxml + python-docx | 9.1 | 2.2 | - | 2.2 | 3.8 | small: stays in |
| symspellpy | 6.3 | 2.0 | the bigram list (never read) | 0.5 | 0.6 | small: stays in |
| ffmpeg (imageio-ffmpeg 0.8.2, ffmpeg 9.0.2) | 100.6 | 26.7 | - | 26.7 | 36.9 | **yes**: imageio-ffmpeg stays in; its exe comes later and the app sets `IMAGEIO_FFMPEG_EXE` (already read by `get_ffmpeg_exe()`) |
| Tesseract 5.5 program + its DLLs + `eng` + `heb` | ~30 (est.) | ~11 (est.) | the training tools, `osd` and other languages (never called) | ~11 | ~14 | **yes**: the app sets `TESSERACT_CMD` / `PATH` (already read by `ocr_pdf.py`, `pdf_text_layer.py`) |
| UI: pywebview, pythonnet, clr-loader, cffi, bottle, proxy-tools; keyring | ~4 (est.) | ~1.1 | - | 1.1 | 1.2 | no: the app itself |
| Setup and update program, the two small launchers, WebView2 bootstrapper | ~8 (est.) | ~3 | - | 3 | 3 | no |
| Our code: `tools/`, `skills/`, the HTML UI | 0.6 | 0.2 | - | 0.3 | 0.3 | no |
| **Total, everything in** | **~400** | **~106** | | **~91** | **~128** | |

Tesseract is estimated (not installed on this machine); it will be measured on the first machine, where it is installed
(no 48 MB download here).

### 9.3 Packs fetched on first use (parked 2026-12-21: the author chose everything in, option A with Velopack)
A pack holds the exact files the build would have held, taken from the same release build, compressed with LZMA and published
as an asset of the same GitHub release (so a pack always matches its app version; hash checked). The app fetches it when a step
first needs it, asks first, and keeps it in `%LOCALAPPDATA%\Podcaster\packs\<name>\<version>` (survives updates; fetched again
only when its contents change). No tool's code changes: packages go on `sys.path`, programs through the environment variables
the tools already read. To prove in phase 2: a frozen app importing `cv2`, `numpy` and `pymupdf` from such a folder.
| Pack | Holds | Download (LZMA) | Asked for when |
|---|---|---|---|
| **Scan pack** | OpenCV + numpy + Tesseract + `eng` + `heb` | ~36 MB | the first PDF without a text layer (a scan), or OCR of selected pages |
| **Audio pack** | ffmpeg | ~27 MB | the first "Make audio" (the audio step needs the internet anyway, for Gemini) |
| **PDF pack** | PyMuPDF | ~14 MB | the first PDF (`.docx` and `.txt` don't need it) |

| Option | What is separate | Installer, Inno (LZMA) | Installer, Velopack (zip) |
|---|---|---|---|
| A | nothing | ~91 | ~128 (over the goal, under the 150 cap) |
| B | Scan pack | ~55 | ~75 |
| **C (recommended)** | Scan + Audio packs | ~28 | ~38 |
| D (strictest reading) | Scan + Audio + PDF packs | ~14 | ~18 |
Why C: the two packs come exactly when that step needs the internet or a rare input; nearly every lesson is a PDF, so the
14 MB PDF pack would only add a wait to the first use for almost everyone.

### 9.4 Size guard
The release workflow fails a build whose installer passes 150 MB (the author's cap) and warns when it grows more than 10%
over the last release, so a new dependency can't swell the download unnoticed. Today: about 128 MB.

## 10. Automatic bug reporter (draft of 2026-12-20)
Goal: when a step fails, the author learns what failed and where, with the user's consent, and with nothing from the user's
lesson, script or keys. The user never copies logs or opens a terminal.

### 10.1 What is sent, and what never is
| Sent (each shown to the user before sending) | Never sent |
|---|---|
| App version and channel, Windows version, build id | the source text, OCR text, prompts, the dialogue, audio |
| The step (import, OCR, repair, prompt, check, audio, Extras) and its settings that aren't text (dpi, pages count, voices, chunk size, Extras installed yes/no) | API keys and tokens: never in a report field; a last scrub removes anything shaped like a key (`AIza...`, `sk-...`, long base64/hex runs) |
| Error type, message, and the stack trace as file name, line, function (no local variables) | file and folder names: paths become `<work>\file.pdf` (extension only), `C:\Users\<name>` becomes `%USERPROFILE%` |
| The last 50 lines of the **diagnostic log**: counts, timings, HTTP status codes, tool exit codes | anything quoted from the text: check findings ("script: ... heard: ..."), OCR words, Gemini response bodies |
| A random install id (to group repeats; can be reset in Settings) | the user's name, email, IP (as far as the channel allows: every web request shows an IP to its host) |

To make the log safe by design (phase 0): the tools write two streams, **diagnostic** (no text from the work) and **content**
(quotes, findings). Reports take only the diagnostic stream; the scrub is a second line of defence, not the first.

### 10.2 Consent and flow
- First run (8.2, page 5): "Ask me each time" (default), "Send automatically", "Never". Changeable in Settings.
- On a failure: "Step 4 (audio) stopped: Gemini answered 'quota exceeded' too often. [Send report] [Don't send] [See what is sent]".
  The preview shows the exact text that would leave the PC. An optional box: "What were you doing? (optional)".
- The same error (version + step + error type + top frame) is sent once a day at most. No network: the report waits in
  `%APPDATA%\Podcaster\reports\` and goes with the next start; deleted unsent after 7 days.
- Errors the user can fix (no key, quota reached, no internet, a PDF with a password) show the fix and are not reports.

### 10.3 Where reports go with no host of our own (research of 2026-12-20; chosen 2026-12-21: Google Form + GitHub button)
| Channel | User needs | Limits | Author gets | Plan |
|---|---|---|---|---|
| **Google Form, posted by the app** (POST to the form's `formResponse` with `entry.N` fields) | nothing: no account, no browser | Unofficial endpoint (works for public forms, can change); the form must not collect emails or limit responses; anyone with the form id can post (spam); Sheets cells hold 50,000 characters | a Google Sheet row per report, email notice per response (Forms setting) | **Recommended as the default** |
| **Prefilled GitHub issue link** (`issues/new?template=bug.yml&title=...&body=...`; issue-form fields fill from the URL too) | a GitHub account, signed in, presses "Submit" | most of our users have no GitHub account; the issue is public; a too-long URL gets "414 URI too long" (keep under ~8 KB) | a normal issue with labels | **Second button**: "Report on GitHub" for users who have an account |
| **Sentry, free Developer plan** (`sentry-sdk`, ~0.5 MB) | nothing | 5,000 errors a month, 1 user; retention reported as 14 or 30 days (check); the SDK sends local variables of stack frames by default: must be turned off, plus a `before_send` scrub; a third-party processor holds the reports | grouping, counts per version, email alerts | Option if the reports grow past a form |
| **Form-to-email** (Web3Forms 250 a month free; Formspree 50) | nothing | low monthly caps; the access key is public by design | an email per report | Option |
| `mailto:` / Gmail compose link | a configured mail program or Gmail | ~2,000 characters in some mail programs; fails silently without a mail app | an email | Fallback "Copy report" + "Email it" |
| GitHub token or a Discord/Slack webhook inside the app | - | anyone can pull it out of the exe and post, edit or delete as the app | - | **Dropped** (`decisions.md`) |
| A relay (e.g. a free Cloudflare Worker that holds the token and files issues) | nothing | it is a host of our own, even if free | issues on GitHub | **Parked** (`decisions.md`) |

### 10.4 The public counter of finished podcasts (the author's ask, 2026-12-21)
A number on the GitHub page that grows with every podcast the app finishes, with no host of our own: the same kind of
Google Form as the bug reports (10.3), a few lines of Apps Script that turn its row count into a badge, and shields.io.
- **What is sent:** the word "podcast", once per finished podcast (`WORK/_app.json` "counted"), in the background; nothing
  else (no name, no title, no language, no text). A user's choice in setup's last page and in Settings, on by default, with
  that sentence beside it. Offline: tried again with the next finished podcast. Code: `count_podcast` in `app/server.py`.
- **The author sets it up once** (about 15 minutes, a Google account): every step, the form's questions and settings,
  the Apps Script, the badges and how to test them are in `google-form-setup.md`.
- **Ratings (the author's ask, 2026-12-21):** under a finished podcast, "How was this podcast?" with 5 stars, halves
  allowed (0.5-5). From 4 up the rating is sent at once; under 4 the app first asks "What could be better?" (the words are
  optional: "Send without words"). Sent: event "rating", the stars, the user's words, nothing else; the app says so after
  sending. Kept in `WORK/_app.json` too, shown on the podcast's card, and can be changed. A second badge for the README:
  the same web app address with `?show=rating`.
- Limits: the Form's address is in the app, so anyone could add rows (the same as the bug-report form); Google Forms takes
  far more responses than this needs. Only podcasts finished in the app are counted, not ones made with the CLI.

## 11. Modes (built 2026-12-23, released in 1.2)
Built on the beta channel, released to everyone in 1.2 (2026-12-23): the `beta_features()` checks are gone (the function stays
for the next beta feature). A podcast made before the modes has no kind and is a single-file podcast.

**A new podcast** starts with 1 to 4 files (.pdf, .docx, .pptx, .txt). The first file makes the podcast folder (its
`_app.json` `kind` is `"new"`, nothing is read yet); the others join it (`X-Work` on the upload), up to 4, and can be
removed again. Then three tiles:

| Files | Single file podcast | Lesson prep | Summary |
|---|---|---|---|
| 1 | can be picked | grey; pointing at it: it needs 2-4 files | can be picked |
| 2-4 | grey; pointing at it: use Lesson prep | **green, "Suggested"** | grey; pointing at it: one file only |

A fourth tile, **Find in sources** (beta, 2026-12-23; shown only where `beta_features()` is on), is open with 1-4 files: one question, every paragraph judged by
meaning, the key points with their places; read, no audio (`design-find-mode.md`).

The mode stays in `_app.json` as `kind` (`single`, `lesson`, `summary`, `find`); a podcast with no `kind` was made before the
modes and is a single-file podcast. The main page's cards show the mode and their pills follow it.

**Single file podcast**: today's flow, unchanged, quick and detailed views included (quick mode starts once the mode is
picked).

**Lesson prep** (the class mode, `tools/multi.py`; the author's correction of 2026-12-23: several sources plus a few points
about the course and the lesson). Steps on the page: 1 the files, 2 an idea per paragraph, 3 the script, 4 improve, 5 audio.
- The files: D1-D4 in the order added, the short name the hosts use for each, a PDF's language, the **course** (prefilled
  from the podcast's course, and saved back to it) and the **lesson name**, both optional. "Read the files" runs
  `run_pipeline.py import-multi FILES --work W --name ... --topic "Course: X. Lesson: Y."`, then `prompt-multi --stage ideas`.
  `import-multi` refuses files inside the class folder, so they are copied to `OUTPUT/.staging/<podcast>` first (removed
  after); a Hebrew PDF or a scan is read by `pdf_text_layer.py` first, as in the single-file flow, and its text is imported.
  Reading again is closed once a script exists (it cites the paragraphs).
- The ideas: each ideas prompt (`dialogue/ideas_prompt.md`, or one per document when they are long) with Copy and Save as a
  file, and a box for its answer (`ideas/ideas.txt` or `ideas/D1.txt`...). Once every answer is in, `multi.py check --stage
  ideas` runs; its findings show as must-fix / should-fix with a fix request to copy. When nothing must be fixed, the
  script's prompt is made at once (`prompt-multi --stage dialogue --topic ...`).
- The script, improve, audio: as for a single file, with `multi.py check --stage dialogue --file ...` as the check, a fix
  request in the class format, the sample as `--sections T0,T1`, and `run_pipeline.py dialogue` for the audio (it reads
  `multi.json`). The copied prompt gets an app-side paragraph, like the voice and the title: the hosts say early which
  course and lesson this is and tie a few points to them where the sources allow, never inventing facts about the course.
- No "make what fits today" for a lesson (the request plan can't read `[Tn]` sections).

**Summary** (the author's correction of 2026-12-23: a short WRITTEN summary to read; no audio, no Gemini). Steps: 1 text
in (as a single file, "Read the text" included), 2 write the summary, 3 check it, then the summary itself.
- The prompt is built in the app: an output-language line (the podcast language; a source in another language is
  translated, as for the podcast), what changes for a summary that is read (plain written sentences; the step-6 VOICE rules
  for speech don't apply; every main idea and the key phrases; about 80-130 words a batch, at most 12%), the source marks,
  `skills/flow-step6-summary.md` (its CHECK and RENDER lines left out), the title, and the "# THE SOURCE" part of the
  podcast's prompt (`dialogue/prompt.md`). The skill is unchanged.
- **Where each paragraph came from**: the chat ends every paragraph of [B1]... with `[src: P12, P13]`. The app turns the ids
  into places from `clean/paragraphs.json`, at the end of the paragraph, on the same line, in parentheses: "(page 8,
  paragraph 5)", "(page 8, paragraphs 5-8)", "(page 8, paragraph 5 - page 9, paragraph 2)", "(page 8, paragraphs 5-6; page
  11, paragraph 1)", and "(paragraphs 12-15)" when no page is known; a .pptx says "(slide 3)". In Hebrew and Arabic: "(עמוד 8,
  פסקאות 5-8)", "(الصفحة 8، الفقرات 5-8)", with a left-to-right mark around a number range so it never flips. A scan's page
  is the PDF's page, which can differ from the number printed on it, and a split two-page spread counts as two pages. Text
  PDFs and Hebrew PDFs have no pages yet (`changes-needed-in-code.md` H): they say "paragraph N" of the whole text.
- **Terms the source doesn't explain** (the author's rule, 2026-12-23): the summary may add one short explanation of a
  term, concept or theory the source names without explaining, right after its first mention, as
  `[explained: TERM = short explanation]`: the widely accepted meaning only (no opinion, numbers, names or studies), at
  most a few in a summary. The app shows each as a note marked as Podcaster's, in the output language: "(TERM: short
  explanation. Explained by Podcaster; not in the text.)", "(TERM: הסבר קצר. הוסבר על ידי Podcaster; לא מופיע בטקסט.)",
  "(TERM: شرح قصير. شرحه Podcaster؛ غير موجود في النص.)"; muted and italic on screen, the same plain text in Copy, the saved
  file and the copy-to folder. An explanation gets no source place. Over 40 words, or with a digit: a should-fix finding.
- The answer is saved to `summary/summary_he.txt` (`summary_ar.txt`, `summary.txt`); `flow.py check-summary --file` checks
  a copy without the marks (`*.checked.txt`: no `[src: ...]`, no `[explained: ...]`, so an explanation is never taken for a
  new fact). The app adds its own should-fix findings (a paragraph without a mark, a cited
  paragraph that doesn't exist) and a must-fix one for a section whose batch doesn't exist (check-summary stops on it:
  `changes-needed-in-code.md` F). Findings that only matter for listening (contractions, a bare question at the end, a
  sentence too long by ear) are should-fix at most, marked "for listening only", and left out of the fix request.
- When nothing must be fixed (or "use it as it is" after the round limit), the reading text (places, no markup, the title on
  top) is written as `<title>.txt` (the podcast's `final`), copied to the copy-to folder like a finished podcast, shown in
  the app with Copy and Save as a file. Not counted as a podcast in the public counter.
- `check-summary` and a translated summary: names in another alphabet and key phrases are skipped, contractions are counted
  only in English; Hebrew and Arabic number words are not read (`changes-needed-in-code.md` G).

**Dropped**: the first brief had the Summary as one-voice audio (`skills/extensive-summary.md`, rendered with only host A
speaking). The author changed it to a written summary the same day, before any Gemini request: whether Gemini accepts a
two-speaker request where only one speaker talks was never tried (`decisions.md`).

## Sources (read 2026-12-20; the research log is in `research.md`)
- Claude Desktop extensions: [anthropic.com/engineering/desktop-extensions](https://www.anthropic.com/engineering/desktop-extensions),
  [claude.com/docs/connectors/building/mcpb](https://claude.com/docs/connectors/building/mcpb), [github.com/modelcontextprotocol/mcpb](https://github.com/modelcontextprotocol/mcpb),
  [support.claude.com/en/articles/10949351](https://support.claude.com/en/articles/10949351-getting-started-with-local-mcp-servers-on-claude-desktop)
- Custom (remote) connectors: [support.claude.com/en/articles/11175166](https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp),
  [claude.com/docs/connectors/custom/add-unlisted](https://claude.com/docs/connectors/custom/add-unlisted)
- Claude Desktop link with a prefilled message: [support.claude.com/en/articles/14729294](https://support.claude.com/en/articles/14729294-open-claude-desktop-with-a-link);
  web `?q=` reported broken: [anthropics/claude-code#8827](https://github.com/anthropics/claude-code/issues/8827)
- Subscription login in third-party apps: [code.claude.com/docs/en/legal-and-compliance](https://code.claude.com/docs/en/legal-and-compliance) (not read directly; secondary:
  [winbuzzer, 2026-02-19](https://winbuzzer.com/2026/02/19/anthropic-bans-claude-subscription-oauth-in-third-party-apps-xcxwbn/),
  [autonomee.ai, updated 2026-10](https://autonomee.ai/blog/claude-code-terms-of-service-explained/))
- ChatGPT developer mode (remote MCP): [developers.openai.com/api/docs/guides/developer-mode](https://developers.openai.com/api/docs/guides/developer-mode/index.html),
  [help.openai.com/en/articles/12584461](https://help.openai.com/en/articles/12584461) (the two disagree on which plans have it)
- Gemini API limits: [ai.google.dev/gemini-api/docs/rate-limits](https://ai.google.dev/gemini-api/docs/rate-limits) (per project; the numbers are in AI Studio)
- PyInstaller one-file vs one-folder, antivirus flags: [discuss.python.org/t/106137](https://discuss.python.org/t/opinion-pyinstaller-onefile-or-onedir-for-program-distribution/106137),
  [discuss.python.org/t/43171](https://discuss.python.org/t/pyinstaller-false-positive/43171)
- Updates: [docs.velopack.io (Python)](https://docs.velopack.io/getting-started/python), [Velopack deltas](https://docs.velopack.io/packaging/deltas),
  [velopack on PyPI](https://pypi.org/project/velopack/), [GitHub REST rate limits](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api),
  [private release assets need a token](https://github.com/orgs/community/discussions/47453)
- Licences: [ffmpeg licence notes](https://ffmpeg.org/doxygen/8.0/md_LICENSE.html), [imageio-ffmpeg](https://pypi.python.org/pypi/imageio-ffmpeg),
  [UB Mannheim Tesseract](https://github.com/UB-Mannheim/tesseract/wiki)
- Sizes (2026-12-20): wheel sizes from the PyPI JSON API (pywebview 6.2.1, pythonnet 3.2.1, lameenc 1.9.0, velopack 1.2.161,
  pillow 13.0.0, pypdfium2 5.15.2); Tesseract: [UB-Mannheim releases](https://github.com/UB-Mannheim/tesseract/releases) (48 MB
  setup, 5.4.0), [tessdata_fast](https://github.com/tesseract-ocr/tessdata_fast) (eng 3.9 MB, heb 0.9 MB)
- Bug reports: [GitHub, creating an issue from a URL query](https://docs.github.com/en/issues/tracking-your-work-with-issues/using-issues/creating-an-issue),
  [query parameters, 414 for too-long URLs](https://docs.github.com/en/pull-requests/reference/using-query-parameters-to-create-a-pull-request),
  [Sentry pricing](https://sentry.io/pricing/) (5,000 errors a month on the free plan; retention 14 or 30 days in secondary sources:
  [costbench](https://costbench.com/software/developer-tools/sentry/free-plan/), [last9](https://last9.io/blog/sentry-pricing/)),
  [Sentry Python: sensitive data](https://docs.sentry.io/platforms/python/data-management/sensitive-data),
  Google Forms `formResponse` POST (unofficial: [dev.to](https://dev.to/kvizdos/til-1-how-to-post-to-a-google-form-using-html-10ia),
  [gist](https://gist.github.com/5un/02c7906429274d73a6657f36f769a8be)),
  [Formspree limits](https://help.formspree.io/articles/account-management/account-limits), [Web3Forms pricing](https://web3forms.com/pricing)
