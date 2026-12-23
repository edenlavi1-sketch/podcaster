# Changes needed in the tools' code

The author's rule (2026-12-21): the app runs the repo's tools unchanged (`design-ui.md` section 2). Some wanted features
can't be built that way. This file lists, per feature, exactly which tool code would change and how, so each can be
approved, or skipped, on its own. Each item says what is done. Line numbers are from commit `3eb51e2` (2026-12-21) and
drift as files change: search for the quoted code.

Features that need **no** tool change are at the end; they are app work only (`app/`).

Sorted by urgency, then difficulty (2026-12-23).

**Tool changes the author asked for in chat on 2026-12-23** (released in 1.0): most of A (Arabic podcasts, marked untested in
the app); .pptx import (`import_text.py`); sources in any language (the prompt's OUTPUT LANGUAGE lines, language detection,
number formats, word counts without spaces, and the checks that skip quotes, key phrases and other-alphabet names in a
translated script: `flow.py`, `multi.py`); a slimmer prompt (`flow.py prompt_view`, `prompt:skip` / `prompt:lang` markers in
`skills/`); `read_form.py` (the form's rows, for the author). Later the same day (after release, the improvement-loop report): the
[KEYS] length rule could not be met by a dialogue under 500 words (60 words or more, and under 12%), so the app's
improvement step looped; `flow.py keys_range` lowers the minimum to half of 12% there, the prompt's Length part gives the
numbers (`run_pipeline.py`), and `skills/flow-step7-dialogue.md` / `multi-source-dialogue.md` say the same.

| # | Change | Urgency | Difficulty | Tool files touched | Blocked on |
|---|---|---|---|---|---|
| 1 | A-rest: the Arabic leftovers that need no sample: the language note in `skills/multi-source-dialogue.md` (A6), Arabic spellings evened out in the listening check (A4), the Hebrew-only names rule in `multi.py` (A3), the missing tests (A9) | high: Arabic is offered in the app now | small (1-2 h) | `multi.py`, `render_gemini.py`, `skills/multi-source-dialogue.md`, tests | the author's go |
| 2 | A-measure: Arabic by ear and by clock: words a minute (A2), Gemini's Arabic voices, CrisperWhisper in Arabic (A4), Modern Standard Arabic or a dialect (A9) | high: decides whether Arabic stays "untested" | small code; needs one Arabic sample (2-3 Gemini requests) and an Arabic speaker's review | `flow.py` (a per-language rate) | a sample; reviews |
| 3 | A7: Arabic documents in (OCR) | medium: Arabic users will bring Arabic PDFs | medium (half a day) | `app/build_app.py`, `.github/workflows/app-build.yml`, `app/main.py`; `pdf_text_layer.py` unchanged | `ara.traineddata` (about 1.4 MB, queued in `downloads.md` first) |
| 4 | D: OCR review with the doubtful words marked on the page (the screen itself is built without it, 2026-12-23) | low | small for English scans, medium for Hebrew (a second OCR pass) | `ocr_pdf.py`; `pdf_text_layer.py` for Hebrew | the author's go |
| 5 | B: check results as data (`--json`) | low: only if reading the printed check breaks | small | `flow.py`, `multi.py` | nothing broken yet |
| 6 | E: keep the audio request in flight when the app closes (Gemini background mode) | low: one request a closing at most | small, plus one test request | `render_gemini.py` | the author's go (a test request) |
| 7 | H: pages for text PDFs and Hebrew PDFs, so a summary paragraph says "(page 8, paragraph 5)" for them too | low-medium | small-medium | `pdf_import.py`, `pdf_text_layer.py`, `import_text.py` | the author's go |

---

## A. Podcasts in Arabic (the output language)
**Status 2026-12-23:** A1, A2 (all but the words-a-minute rate), A3 (all but the names rule at ~620), A4 (all but the Arabic
word evening-out and the one-sample test), A5, A6 (step 7's ARABIC DIALOGUE section; not yet `multi-source-dialogue.md`) and
A8 are done, with tests. The app marks Arabic podcasts as new and untested and asks for a review. Left: rows 1-3 of the table
above. The text below is the original plan, kept for the details.

The Arabic **interface** is done (app only). Arabic **podcasts** are not: every tool knows two output languages, Hebrew
(`dialogue_he.txt`) and English (`dialogue.txt`), and decides "Hebrew or not" from Hebrew letters, so Arabic text would be
treated as English.

### A1. `tools/run_pipeline.py`: the language option and the file names
- `--language` accepts only he/en in three places: `pr.add_argument("--language", choices=["he", "en"], default="he"` (prompt,
  ~line 489), the same for `prompt-multi` (~502) and for `dialogue` (~506). Add `"ar"` to each.
- The dialogue's file name is chosen by `"dialogue_he.txt" if language == "he" else "dialogue.txt"` in `build_prompt` (~278)
  and in two messages (~261, ~337); the import's "next:" hint (~135). Replace with one mapping used everywhere:
  `DIALOGUE_FILE = {"he": "dialogue_he.txt", "ar": "dialogue_ar.txt", "en": "dialogue.txt"}`.
- `build_prompt` (~288): "...and its HEBREW DIALOGUE section" only for he; add "...and its ARABIC DIALOGUE section" for ar.
- `dialogue_file()` (~342-352): `files = {"en": ..., "he": ...}` and the search order `for lang in ("he", "en")`: add ar
  (order he, ar, en), and the "no dialogue" message.
- The module docstring (lines 1-40): mention ar.

### A2. `tools/flow.py`: the checks
- `is_hebrew()` (~line 81) decides "Hebrew or English" by counting Hebrew vs Latin letters. Add `ARABIC_LETTER =
  re.compile(r"[؀-ۿ]")` and a `script_of(text) -> "he" | "ar" | "en"`; keep `is_hebrew` for the callers that mean
  Hebrew only, use `script_of` where the meaning is "a right-to-left language".
- The summary check (~612-616): contractions are counted only for English (`if rate < 1.0 and not hebrew`). Arabic has
  none either: skip for ar too, and print "Arabic, no contraction count".
- `check_turn_text()` (~682-692): "Latin letters in a Hebrew dialogue" WARN. Apply to Arabic too, with the message
  naming the language.
- `check-dialogue`'s file choice (~873-875): `dialogue_he.txt` first, else `dialogue.txt`. Add `dialogue_ar.txt`.
- The spoken-length estimate uses **183 words a minute** (the check's bounds, the per-section caps). Arabic words are
  longer on average; the right rate for Gemini's Arabic voices must be measured (one sample: time a known number of
  words), then made a per-language constant.
- Verify: the rare-word check (`check-terms`, `tools/common_words.txt`, English) and anything else keyed on Latin words
  must skip Arabic as it skips Hebrew. Search `flow.py` for `hebrew`, `LATIN`, `common_words`.
- The `check-dialogue` sub-command's help text (~1599).

### A3. `tools/multi.py`: the multi-source checks
- `out_name = "dialogue_he.txt" if language == "he" else "dialogue.txt"` (~280) and the prompt note (~289): the same
  mapping as A1.
- The dialogue search (~591, ~593 message) and the stage choice (~687): add `dialogue_ar.txt`.
- `F.is_hebrew(...)` (~476: a document's language vs the dialogue's; ~620: Hebrew-specific names rule): decide per call
  whether Arabic behaves like Hebrew there (it should for ~476).

### A4. `tools/render_gemini.py`: the audio
- `HEBREW = re.compile(r"[א-ת]")` (~72) and the automatic language (~533: `"he" if HEBREW.search(...) else "en"`): add an
  Arabic pattern so Arabic text is "ar", not "en".
- `--language` choices (~500): add "ar".
- The text sent to Gemini (~561): `P.prepare(text, ...)` (the English pronunciation clean-up of `prepare_tts.py`) runs for
  everything that isn't Hebrew. For Arabic it must take the Hebrew path: markup removed, sent as written (`P.MARK.sub`).
- Speech-to-text (`transcribe` ~325-345, `align` ~350-365): Canary for en, CrisperWhisper for everything else, with
  `--language` passed through. CrisperWhisper is a Whisper model and Whisper knows Arabic, but this fine-tune's Arabic
  quality is unknown: **test it on one sample** before relying on per-turn levelling and the listening check in Arabic.
- The word comparison of the listening check: `HEBREW_SOUND` (~269-284) evens out Hebrew spellings that sound alike before
  comparing. Arabic needs its own: drop diacritics (tashkeel, U+064B-U+0652) and tatweel (U+0640), and unify أ إ آ -> ا,
  ة -> ه, ى -> ي.
- The checker's names in messages (~639-660): "CrisperWhisper" for ar.

### A5. `tools/podcaster_env.py`
- `DEFAULT_SETTINGS["language"]` (~61, comment "en or he") and its check (~100): accept "ar".

### A6. The prompts (`skills/`)
- `skills/flow-step7-dialogue.md`, LANGUAGE (line 7): Hebrew stays the default; Arabic when asked.
- A new **ARABIC DIALOGUE** section beside HEBREW DIALOGUE (~line 147), written the same way: which Arabic (see A9),
  no Latin letters (names in Arabic letters, a foreign term once in brackets), numbers as Gemini reads them well, how to
  write the reactions and audio tags for Gemini's Arabic voices. It should be read by an Arabic speaker before use.
- `skills/multi-source-dialogue.md`: the same language note.

### A7. Arabic documents in (OCR)
- Tesseract's Arabic model `ara.traineddata` (tessdata_fast, about 1.4 MB): add `"ara"` to `LANGS` in
  `app/build_app.py`, download it in `.github/workflows/app-build.yml` beside `heb`, and add it to the self-check's
  language check (`app/main.py`, `tesseract`: needs eng, heb, ara).
- `pdf_text_layer.py` already reads right-to-left PDFs (Hebrew, Arabic) with `--lang`: an Arabic PDF goes through it with
  `--lang ara+eng`. Its repairs `--maqaf`, `--confusions`, `--he-common` are Hebrew-specific: off for Arabic.
- App side (no tool change): `pdf_info` in `app/server.py` detects Arabic letters; the import offers "Arabic" as the
  document's language and picks `--lang ara+eng`.

### A8. App side (not tools; done after A1-A7)
`app/store.py` (`podcast_lang` accepts "ar"), `app/server.py` (`dialogue_file` mapping, `LANG_NAME`, the title request in
Arabic), `app/ui/app.js` (Arabic in the podcast-language choice).

### A9. Tests and open questions
- Tests: `tests/test_prompt.py` (`--language ar` writes `dialogue_ar.txt` and names the Arabic section),
  `tests/test_flow.py` (an Arabic dialogue: no contraction ERROR, the Latin-letters WARN), `tests/test_render_gemini.py`
  (Arabic detected as ar, the text not run through the English clean-up, the Arabic word normalising),
  `tests/test_multi.py`, `tests/test_app_shell.py` (the self-check wants ara). A short Arabic dialogue as a test fixture.
- **Which Arabic:** Modern Standard Arabic (written, formal; what Gemini reads most reliably) or a spoken dialect (more
  natural for a podcast, less predictable)? The prompt section depends on it.
- **Words a minute** for Arabic (A2): measured on one sample.
- **Gemini's Arabic voices** by ear: one sample (2 requests).
- **CrisperWhisper in Arabic** (A4): one sample, before trusting levelling and the listening check.

---

## B. Check results as data (optional robustness)
Today the app reads `flow.py check-dialogue`'s printed lines (`parse_check` in `app/server.py`). If a message's wording
changes, a finding could be counted wrongly. If that happens:
- `tools/flow.py` `check-dialogue`: a `--json` option that prints one JSON object (`level`, `code`, `section`, `host`,
  `turn`, `message`) per finding instead of the text. The text stays the default.
- `tools/multi.py check`: the same.
- App: `parse_check` uses `--json`.

## C. MP3 chapters and jump to a section
**Done (beta 1.3):** `render_gemini.py` writes `OUT.sections.json` (each section's start, its `{C:n|name}` idea names, and
whether the start is estimated: without the aligner, a section that starts inside a request is placed by its share of the
request's characters); `render_dialogue.py join_wavs` takes an optional `starts` list for that. The app (`app/chapters.py`)
writes ID3v2.3 `CHAP`/`CTOC` frames and the title into the finished MP3 (and the part made so far), and the player shows a
"jump to a part" list. Chapter titles: Opening, Key points, else the section's first two idea names, else "Part n".
The original plan:
The finished MP3 has no chapters. To add them:
- `tools/render_gemini.py`, after joining the audio (`join_turns` ~385, or `R.join_wavs` ~628): write
  `OUT.sections.json` with each section's start time, from the durations it already sums (~655-657: `start += dur +
  a.section_gap`).
- App (no tool change): write ID3v2 `CHAP`/`CTOC` frames into the finished file from that JSON (a small writer, standard
  library), and a player list "jump to section".

## D. OCR review with the doubtful words marked on the page
**Status 2026-12-23:** the review screen (`design-ui.md` 1b) is built with no tool change: the page's picture (`img/page_NNN.png`
kept by `ocr_pdf.py`, or the PDF page drawn by PyMuPDF), its text with the doubtful words marked in the text, and fixes into
`fixes.tsv`. To also mark the doubtful words on the picture:
- `tools/ocr_pdf.py` `build_text` (~266-276) keeps only `(word, line, confidence)` for words under 60%; add the word's box
  (`left`, `top`, `width`, `height`, already in Tesseract's TSV rows) and write them to `pages.json` (`low` per page).
- Hebrew PDFs (`pdf_text_layer.py`) use Tesseract's plain-text output, which has no boxes: marking words there means a
  second, TSV pass per page (slower; larger change). Its `--review` list (Latin tokens in Hebrew text) works without it.
- Hebrew PDFs, smaller: the screen shows each page's text as Tesseract read it (the tool's page cache), before the automatic
  repairs, because `source_he.txt` has no page breaks. `pdf_text_layer.py` could write the repaired text per page (or a page
  marker per paragraph in a side file), so the screen shows what the podcast will be made from.

## E. The audio request in flight when the app closes (tbd.md S5)
Since 2026-12-23 the app makes an audio job cut off by closing it again at the next start: every finished request is in
the cache, so only the rest is sent. The request that was running is lost, though Google counts it. To keep it too:
- `tools/render_gemini.py` `call` (~243): send the request with `"background": true` (Interactions API; needs `store`,
  the default), write the returned interaction id to `gemini_parts/<hash>.pending`, then poll `GET {API}/interactions/{id}`
  until its status leaves `in_progress`, and take the audio from it as now (`pcm_from_response`).
- On a re-run, a request with a `.pending` file polls that interaction instead of sending a new one (if it is gone or
  failed, it sends anew).
- First: one test request, to see whether TTS models accept background mode (Google's page lists standard models and
  agents; TTS is not mentioned, 2026-12).

## F. `check-summary` stops on a section for a batch the source doesn't have (found 2026-12-23, the Summary mode)
**Done (beta 1.3):** an `ERROR B{n}: the source has no batch {n} (it has ...)`, the other sections still checked; the app's
workaround (leaving the section out of its copy, its own ERROR) is removed.
`tools/flow.py` `cmd_check_summary` (~730): `ids = batch_ids(work, n)` raises `StopIteration` (a traceback, exit 1) when the
summary has `[B2]` and the source has one batch. Found in a real run of the app's Summary mode. Change: catch it, add
`ERROR B{n}: the source has no batch {n}` and go on to the next section. Until then the app leaves such a section out of
the copy it checks and reports it itself as must-fix (`app/server.py` `summary_check_copy`, `source_findings`). Small.

## G. `check-summary` for a summary that is read, and for a translated one (the Summary mode, 2026-12-23)
**Done (beta 1.3):** `latin_punct` on the summary, an `info  translated: ...` line, and `--reading` (the app passes it and no
longer lowers the speech-only findings). Left: reading Hebrew and Arabic number words (also for `check-dialogue`).
The app's Summary mode is a short WRITTEN summary (the author's correction, 2026-12-23), in the podcast language, so often
translated (a Hebrew summary of an English article). What `check-summary` does with that today:
- Copes: names spelled in another alphabet are skipped (`new_facts`), key phrases are skipped when the language differs
  (`translated`), contractions are counted only for English.
- Doesn't: numbers written as Hebrew or Arabic words are never read (`number_values` reads digits and English number
  words), so a translated summary's numbers are only checked where they are digits; no line says the summary is
  translated (check-dialogue prints `translation_note`); Arabic `؟` and `،` are not turned into `?` and `,`
  (`latin_punct`), so the bare-question and sentence checks miss Arabic sentences. The same number-word gap is in
  `check-dialogue`.
- Speech-only findings: contractions, "ends on a bare question", "too long to follow by ear". The app lowers them to
  should-fix (marked "for listening only") and leaves them out of the request to the chat.

Change (`tools/flow.py` `cmd_check_summary`, ~703): run `latin_punct` on each section; print an `info` line like
`translation_note` when the summary and the source differ in language; an optional `--reading` flag that skips the
speech-only checks (the app would pass it and stop lowering them). Reading Hebrew and Arabic number words is a larger,
separate change (it would help `check-dialogue` too). Small, plus tests.

## H. Pages for text PDFs and Hebrew PDFs (the Summary mode's "where it came from", 2026-12-23)
Each summary paragraph ends with its place in the source: "(page 8, paragraph 5)" for a scan, whose paragraphs carry the
PDF page (`clean_text.py`); "(paragraph 12)" of the whole text for a text PDF, a Hebrew PDF, a .docx or a .txt, which have
`"page": 0` in `clean/paragraphs.json`. To give those pages too:
- `tools/pdf_import.py` (a text PDF -> `source.txt`) and `tools/pdf_text_layer.py` (a Hebrew PDF -> `source_he.txt`):
  write a page-break line between pages, e.g. `<!-- page 8 -->` on its own line (the PDF's page number, also with
  `--pages`), which a reader correcting `source.txt` can leave alone.
- `tools/import_text.py`: read those lines (never as text), and set each paragraph's `"page"` to the page it starts on.
  A .docx or .txt without them keeps page 0.
- Nothing changes in the app: `paragraph_places` already uses a page above 0. The words: a scan's page and these pages
  are the PDF's pages, which can differ from the numbers printed on them; a two-page spread split into two counts as two.
Small to medium (three tools and their tests).

---

## No tool change needed (app work only)
| Feature | Why no tool change |
|---|---|
| Claude Desktop extension (way B, MCP) | the MCP tools call the same commands the app runs |
| Quick mode going on with the app closed, a Windows notification at the end | the order of steps lives in the app (`app/server.py` would run it instead of the page) |
| Requests needed before the audio, "make what fits today" (M11) | `app/audio_plan.py` loads `render_gemini.py` and builds the requests with its own functions; `--sections` renders whole sections; a test runs the real renderer to check both name the same requests |
| Audio cut off by closing the app goes on at the next start (S5) | the renderer's cache already skips every finished request |
| Daily limit: finish tomorrow by itself | `render_gemini.py` already stops with a clear "daily limit" error (`DailyLimit`, ~251, with Google's "retry in") and caches every finished request, so a run the next day only makes what's missing |
| Phone remote (QR code, home Wi-Fi) | the server listens on the network too, with the token |
| Class mode (2-4 files, one podcast) | `run_pipeline.py import-multi`, `prompt-multi`, `multi.py check` exist (built in the app as "Lesson prep", beta, 2026-12-23: a scan or Hebrew PDF is read by `pdf_text_layer.py` first, and the files go through a staging folder because `import-multi` refuses files inside the class folder) |
| The modes' Summary (a written summary to read) | the prompt is built in the app from `skills/flow-step6-summary.md`; `flow.py check-summary --file` checks it with `--reading` (see H for what would make it better) |
| Courses, tags, search, listened marks | the app's own notes (`_app.json`) |
| Choosing the two voices | `run_pipeline.py dialogue --voice-a/--voice-b` exist |
| Problem reports through the Google Form | `app/` only (`google-form-setup.md`, the last section) |
| Study aids (quiz, flashcards, a summary PDF) | a new tool and prompt beside the others; no existing tool changes |
