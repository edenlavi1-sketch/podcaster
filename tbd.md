# TBD

Updates we want to add, sorted by effort (trivial, small, medium, large) and, within each, by urgency.

| # | Item | Effort | Urgency | Waiting for / notes |
|---|---|---|---|---|
| T1 | **Buy me a coffee**: set `COFFEE_URL` in `app/ui/app.js` (the button is built: Settings and the finished podcast's card) | trivial | low | The author's page address |
| T2 | Batch size rule of `paragraph-indexer`: 6-10 paragraphs, or 5-11 to follow section boundaries (the Doel run needed 5-11) | trivial (a decision) | low | The author |
| T3 | Strier talk-through 02 calls R. "she"; the translation doesn't give R.'s gender | trivial | low | The author checks the source (old sources are test data: only if named) |
| S1 | **MP3 chapters** (jump to a section): `render_gemini.py` writes section times, the app writes ID3 chapters and a "jump to" list (`changes-needed-in-code.md` C) | small-medium | medium | The author's go for the tool change |
| S2 | Pronunciations checked by ear (`tools/pronunciations.tsv`, still empty) | small | low | The author's listening |
| S3 | Command line: say when no LLM / no Gemini key is used, and stop after the transcript files. The app already does both (no key: the script and prompt stay in the podcast's folder; the AI step is the copy-paste chat) | small | low | Only if the command line is used by others |
| S4 | Check results as JSON (`changes-needed-in-code.md` B) | small | low | Only if reading the printed check breaks |
| S5 | **Audio cut off by closing the app** (the author, 2026-12-23): when the app is closed while Gemini makes the audio, the next start picks up the results and goes on by itself | small-medium | medium | Closing the app stops the running job (`serve()` in `app/server.py` cancels it). Every request that finished is already in the cache (`audio_dialogue/gemini_parts/`), so a re-run pays only for the rest; the request in flight is lost (paid for, no audio). Needed: a note in the podcast that its audio was running, and on start a resumed audio job that reads the cache. Check whether Gemini can keep a request going without the app and hand back its result later (a background mode in the Interactions API): only then is the request in flight saved too |
| M1 | **OCR review screen**: the page image beside its text, doubtful words, one-click fixes into `fixes.tsv` (`design-ui.md` 1b; word boxes need `changes-needed-in-code.md` D) | medium | **high** | The author's priority list (2026-12-22) |
| M2 | **Class mode in the app** (2-4 files, one podcast): screens over `import-multi`, `prompt-multi`, `multi.py check`; no tool change | medium | **high** | The author's priority list (2026-12-22) |
| M3 | **Periodic checklist runs by itself** (`checklists.md` section 2): a script that checks the links, the Gemini model and free tier, the Extras downloads, on a schedule | medium | medium | |
| M11 | **Requests before the audio** (the author, 2026-12-23): before the script goes to Gemini, show how many audio requests it will use against the requests left today (all keys); over the limit, paint it red and offer "make as much as fits" (whole sections, up to the requests left), and later split a long podcast into parts made on different days | medium | medium | Today the audio step shows only the estimate ("about N audio requests"). The requests used per key today are counted since 2026-12-23 (`key_usage` in `app/server.py`, shown in Settings). Needed: the sections that fit (`render_gemini.py --sections` already renders a part), and a way to finish the rest later (the cache already keeps every finished request) |
| M4 | **CPU and GPU data online**, to match a PC to a local voice AI (if Gemini's free tier ends). The app now keeps this PC's data in `machine.json` | medium-large | medium, **high if the Gemini free tier ends** | Research first; downloads queued in `downloads.md` |
| M5 | **Learn tag use from `playlist_enhancer`** (the author's other repo) and propose how Podcaster's tags could work | medium | low-medium | What to look for: tags in the audio file (ID3), or tags for sorting and search |
| M6 | Local claim check (MiniCheck or AlignScore: a wrong claim in plain words) | medium | low | A download (0.5-3 GB): the author's go |
| M7 | Paragraphs without first-line indents (block paragraphs) need a spacing-based rule in `clean_text.py` | medium | low | A book that needs it |
| M8 | Study aids from the same script: quiz, flashcards (Anki), one-page summary PDF | medium | low | |
| M9 | Upload to Google Drive through Google's API (today: copied into the folder Drive for desktop syncs) | medium-large | low | Only for users without Drive for desktop |
| M10 | cross-articles-sum: hosts link a source to the course's other readings (a per-course ledger) | medium-large | low | |
| L1 | **Russian and French** (screens, then podcasts; order: English, Hebrew, Arabic, Russian, French) | large | low-medium | Screens are about half a day; podcasts are like Arabic (about a day per language) |
| L2 | Arabic podcasts: **done 2026-12-23** (marked untested in the app, reviews requested). Left: the rows 1-3 of `changes-needed-in-code.md` (a few small fixes, one Arabic sample by ear, Arabic OCR) | small-medium | medium | An Arabic sample (2-3 Gemini requests) and Arabic speakers' reviews; the Arabic OCR model is a small download (the author's go) |
| L3 | Any LLM key for the writing step (code writes and revises the script instead of the copy-paste chat) | large | low | |
| L4 | Claude Desktop extension (MCP): Claude writes, checks and fixes the script by itself | large | parked | Not everyone has Claude (the author, 2026-12-22) |
