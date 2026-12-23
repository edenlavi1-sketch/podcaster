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
| S5 | **Audio cut off by closing the app**: the request in flight when the app closes is lost (paid for, no audio). Done 2026-12-23 (app only): the job is marked in the podcast's notes while it runs, Quit and an update's restart keep the mark, and the next start makes the audio again from the cache (only the rest is sent); requests are counted as they are sent. Left: saving the request in flight too | small | low | A tool change (`changes-needed-in-code.md` E): Gemini's background mode (`background: true`, then poll `GET /interactions/{id}`). Google's docs list it for standard models; whether TTS models accept it is unconfirmed, so it needs one test request (the author's go) |
| M1 | OCR review screen, what's left. **Built 2026-12-23** (`design-ui.md` 1b): the page beside its text, the doubtful words, a "wrong -> right" table into `fixes.tsv`, only the steps after OCR run again; English scans and Hebrew PDFs. Left: the doubtful words marked on the picture (`changes-needed-in-code.md` D); a Hebrew page's text is shown as the OCR read it, before the automatic repairs; fixes once a script exists and undoing an automatic spelling fix (`decisions.md`, 2026-12-23) | small (the app) + the tool change of D | low | The author's look at the screen; the author's go for D |
| M2 | **Class mode in the app** (2-4 files, one podcast): screens over `import-multi`, `prompt-multi`, `multi.py check`; no tool change | medium | **high** | The author's priority list (2026-12-22) |
| M3 | **Periodic checklist runs by itself** (`checklists.md` section 2): a script that checks the links, the Gemini model and free tier, the Extras downloads, on a schedule | medium | medium | |
| M11 | **Requests before the audio**, what's left: split a very long podcast into separate parts on purpose (today: one growing part, made a few whole sections a day, finished into one file). Done 2026-12-23: the audio step shows the requests needed (the renderer's own packing, `app/audio_plan.py`, minus its cache) against the requests left today on all keys, red when over, and "Make what fits today": whole sections now (`part.mp3`, listenable), the rest by itself after Google's reset; quick mode does this by itself | small | low | Only if a one-file podcast over several days is not enough |
| M4 | **CPU and GPU data online**, to match a PC to a local voice AI (if Gemini's free tier ends). The app now keeps this PC's data in `machine.json` | medium-large | medium, **high if the Gemini free tier ends** | Research first; downloads queued in `downloads.md` |
| M5 | **Learn tag use from `playlist_enhancer`** (the author's other repo) and propose how Podcaster's tags could work | medium | low-medium | What to look for: tags in the audio file (ID3), or tags for sorting and search |
| M6 | Local claim check (MiniCheck or AlignScore: a wrong claim in plain words) | medium | low | A download (0.5-3 GB): the author's go |
| M7 | Paragraphs without first-line indents (block paragraphs) need a spacing-based rule in `clean_text.py` | medium | low | A book that needs it |
| M8 | Study aids from the same script: quiz, flashcards (Anki), one-page summary PDF | medium | low | |
| M9 | Upload to Google Drive through Google's API (today: copied into the folder Drive for desktop syncs) | medium-large | low | Only for users without Drive for desktop |
| M10 | cross-articles-sum: hosts link a source to the course's other readings (a per-course ledger) | medium-large | low | |
| L1 | **Russian and French** (screens, then podcasts; order: English, Hebrew, Arabic, Russian, French) | large | low-medium | Screens are about half a day; podcasts are like Arabic (about a day per language) |
| L2 | Arabic podcasts, what's left after the first version (out since 1.0, marked untested): rows 1-3 of `changes-needed-in-code.md` (a few small fixes, one Arabic sample by ear, Arabic OCR) | small-medium | medium | An Arabic sample (2-3 Gemini requests) and Arabic speakers' reviews; the Arabic OCR model is a small download (the author's go) |
| L3 | Any LLM key for the writing step (code writes and revises the script instead of the copy-paste chat) | large | low | |
| L4 | Claude Desktop extension (MCP): Claude writes, checks and fixes the script by itself | large | parked | Not everyone has Claude (the author, 2026-12-22) |
