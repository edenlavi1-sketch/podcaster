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
| S5 | **The audio request in flight when the app closes** is lost (Google counts it). Since 1.1 the rest of the audio goes on at the next start, from the cache | small | low | A tool change (`changes-needed-in-code.md` E): Gemini's background mode; whether TTS models accept it needs one test request (the author's go) |
| S6 | **Network drops during the audio**: `render_gemini.py` retries HTTP 429/5xx five times, but a lost connection or a timeout ends the audio step at once (finished requests stay cached, so "Try again" sends only the rest) | small | medium | A tool change: retry `URLError` / timeouts in `call` like a 5xx (the author's go) |
| M11 | **A long podcast in separate parts on purpose** (since 1.1: one part grows by whole sections a day and is finished into one file) | small | low | Only if one file made over several days is not enough |
| M1 | **OCR review screen**, what's left (the screen is in 1.1, `design-ui.md` 1b): the doubtful words marked on the page picture; a Hebrew page's text shown after the automatic repairs; fixes once a script exists; undoing an automatic spelling fix (`decisions.md`, 2026-12-23) | small (the app) + the tool change of D | low | The author's look at the screen; the author's go for `changes-needed-in-code.md` D |
| M2 | **Class mode in the app**: built 2026-12-23 as the beta **modes** (`design-ui.md` 11): 1-4 files first, then Single file podcast / Lesson prep / Summary. Lesson prep: the files with names, course and lesson, the ideas prompts and answers, the ideas check, the script's prompt, the class check, the audio. Summary: a written summary with "(page 8, paragraph 5)" places, checked by `check-summary`. Left: the author's look at the screens; one real lesson end to end through a chat (and one Gemini render of a class script from the app); "make what fits today" for a lesson; pages for text and Hebrew PDFs (`changes-needed-in-code.md` H); `check-summary` fixes (F, G); (out of beta: released in 1.2, 2026-12-23) | small (what's left) | **high** | The author's look; F-H need the author's go |
| M3 | **Periodic checklist runs by itself** (`checklists.md` section 2): a script that checks the links, the Gemini model and free tier, the Extras downloads, on a schedule | medium | medium | |
| M4 | **CPU and GPU data online**, to match a PC to a local voice AI (if Gemini's free tier ends). The app now keeps this PC's data in `machine.json` | medium-large | medium, **high if the Gemini free tier ends** | Research first; downloads queued in `downloads.md` |
| M5 | **Better tags** (the author, 2026-12-23): how tags are processed (today: a comma list typed per podcast, kept in `_app.json`, used only by the search) and how they are added (suggested from the article, picked from tags already used, kept in the audio file as ID3). First learn from `playlist_enhancer` (the author's other repo) and propose a design | medium | low | The author's go on the design |
| M6 | Local claim check (MiniCheck or AlignScore: a wrong claim in plain words) | medium | low | A download (0.5-3 GB): the author's go |
| M7 | Paragraphs without first-line indents (block paragraphs) need a spacing-based rule in `clean_text.py` | medium | low | A book that needs it |
| M8 | Study aids from the same script: quiz, flashcards (Anki), one-page summary PDF | medium | low | |
| M9 | Upload to Google Drive through Google's API (today: copied into the folder Drive for desktop syncs) | medium-large | low | Only for users without Drive for desktop |
| M10 | cross-articles-sum: hosts link a source to the course's other readings (a per-course ledger) | medium-large | low | |
| L1 | **Russian and French** (screens, then podcasts; order: English, Hebrew, Arabic, Russian, French) | large | low-medium | Screens are about half a day; podcasts are like Arabic (about a day per language) |
| L2 | Arabic podcasts, what's left after the first version (out since 1.0, marked untested): rows 1-3 of `changes-needed-in-code.md` (a few small fixes, one Arabic sample by ear, Arabic OCR) | small-medium | medium | An Arabic sample (2-3 Gemini requests) and Arabic speakers' reviews; the Arabic OCR model is a small download (the author's go) |
| L3 | Any LLM key for the writing step (code writes and revises the script instead of the copy-paste chat) | large | low | |
| L4 | Claude Desktop extension (MCP): Claude writes, checks and fixes the script by itself | large | parked | Not everyone has Claude (the author, 2026-12-22) |
