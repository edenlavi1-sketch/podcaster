# Tool registry: every step and how it is handled

Handling types:
- **Code**: automatic, deterministic script. Free, repeatable. Preferred whenever it is good enough.
- **Local AI**: a model that runs on this machine (Intel Core Ultra 7 155U, 31 GB RAM, Intel iGPU, no NVIDIA). No tokens, but it
  must pass the quality bar below.
- **AI chat**: Claude (or another chat model) writing with a prompt from `skills/`. Costs tokens; only for steps that need real
  language understanding: writing the script, and judging it on request.
- **Cloud TTS**: Gemini text-to-speech (free tier, key in `.env`). The only step that sends text to a cloud service, by the author's
  choice (2026-12-09, `decisions.md`).

## Quality bar (a local AI tool replaces Code or an AI chat only if it passes)
- **OCR**: on the 5-page sample set it must be no worse than the current Tesseract pipeline: word error rate (WER) vs hand-checked text
  equal or lower, and the non-dictionary-word rate equal or lower. Under 30 s per page on this machine.
- **Scripts**: the step's `flow.py check-*` reports zero errors, and the author rates a sample acceptable after listening.
- **Any local tool**: installs from a verified PyPI name or official release into a throwaway `uv` environment (nothing as admin), its licence
  allows personal use, and it sends nothing to a cloud service. Large downloads wait for the author's go (`downloads.md`).

Rule of thumb: if a step can be written as code that gives the same answer every time, it is Code. If it needs a model, try Local AI
first and keep it only if it passes the bar. The AI chat is the fallback.

## 1. Text in
| Step | Handled by | Tool / file | Status and notes |
|---|---|---|---|
| Word / text file to paragraphs, `## Title` sections, optional translation | Code | `tools/import_text.py` (`run_pipeline.py import`) | In use. Word tables aren't imported |
| Scanned PDF: pages to images, split spreads at the fold, shadow removal, deskew, edge trim, fold despeckle | Code | PyMuPDF + OpenCV in `tools/ocr_pdf.py` | Done. Fold despeckle took gold-page WER from 6.0% to 2.7% |
| Text recognition (OCR) | Code (Tesseract 5.5) | `tools/ocr_pdf.py` | Done. RapidOCR and docTR failed the bar (worse WER, 6-30x slower); tessdata_best no gain |
| Paragraph detection | Code | indent rule in `tools/ocr_pdf.py` | Done. Weak for books without indents |
| Low-confidence words; headers, hyphens, page breaks; spelling flags (SymSpell); reliability score, fragment joins, safe typo fixes, headings | Code | `ocr/review.md`, `tools/clean_text.py` | Done. Auto-fix only when unambiguous, logged in `auto_fixes.tsv`; real terms via `domain_words.txt` |
| Manual source repairs | Code | `clean_text.py --manual` (log `manual_fixes.tsv`) | Done. Never renumbers, clears only the flags a fix resolves |
| Hebrew / Arabic PDF to paragraphs | Local AI (Tesseract `heb`) | `tools/pdf_text_layer.py`, then `import_text.py [--translation]` | In use (Strier article) |
| PowerPoint slides (.pptx) to paragraphs | Code (standard library) | `tools/import_text.py` | Built 2026-12-23: slides in show order, titles as sections, notes kept, 1 test |
| Reading the app's form rows (problem reports, ratings, requests) | Code (standard library) | `tools/read_form.py` + the form's Apps Script (`google-form-setup.md`) | Built 2026-12-23, 3 tests; needs the script's new version and a key in `.env` |
| PDF with a selectable text layer to paragraphs: body text by its font size, headings, front matter, running headers, footnotes, captions and tables left out, stop at the back matter, column and page joins, hyphens, footnote markers, TeX accents | Code | `tools/pdf_import.py` (`run_pipeline.py import file.pdf`) | Done 2026-12-13, 19 tests. Szikra & Öktem: matches the hand extraction (61 paragraphs); SWDE: 5,755 words vs 5,879 by hand |
| Optional repairs for PDF text (`--repair`, `--fixes`): browser print headers, scan-mark headings, page-turn / line-split paragraphs, Hebrew maqaf read as `"`, flipped RTL brackets, two-line headings, margin pull-quotes, boxed case studies, OCR letter confusions (English word list; Hebrew: the text's own frequent words), shared Hebrew list, per-source wrong/right + DROP/SPLIT/HEAD rows, Latin-in-Hebrew review list, OCR page cache | Code | `tools/text_repair.py` (used by `pdf_import.py`, `pdf_text_layer.py`, and on its own for joined text), `tools/ocr_fixes_he.tsv` | Built 2026-12-20, 13 tests. First used on a textbook scan (reproduced the hand repair exactly) and a Hebrew chapter printed from a browser. Grows as sources show new mistakes |
| Paragraph numbering, batches cut at headings, fact candidates | Code | `flow.py batches`; `tools/index_paragraphs.py` (first flow) | Done |

## 2. Writing the script
| Step | Handled by | Tool / file | Status and notes |
|---|---|---|---|
| **Two-host dialogue** (default) | AI chat | `skills/flow-step7-dialogue.md` | In use: JY ch. 11, Doel, Strier, SWDE, economics lesson 6 (Hebrew), Szikra & Öktem. Critical-reader host, [KEYS] closing, controversy scores, Gemini audio tags, Hebrew rules |
| Chapter flow: ideas (K/I/D labels, key phrases, terms), outline, script, talk-through, summary | AI chat | `skills/flow-step2-ideas.md` ... `flow-step6-summary.md`; memory between batches: `flow.py memory` (Code) | Done for Doel and JY ch. 11. A local LLM for steps 2-3 was tried (Gemma 4 E4B: no invented facts, but missed keep-exactly facts) and deleted |
| First flow: script paragraph by paragraph | AI chat | `skills/audio-teacher-card.md` (+ `analogies.md` ledger) | Still works for quick jobs |
| One file to paste into the chat: step-7 prompt, length aim and maximum per section, the source by batch with paragraph numbers | Code | `run_pipeline.py prompt` -> `dialogue/prompt.md` | Done 2026-12-13, 2 tests. Aim 40% of each batch (the middle of 25-55%) |
| Judging a script ("is this faithful?") | AI chat | on request | Only for flagged batches |
| **Find in sources**: 1-4 documents and one question, every paragraph judged YES / PARTLY / NO by meaning, then the key points with their places | AI chat; Code for the prompt | `skills/find-in-sources.md`; `run_pipeline.py import-multi --find`, `tools/find.py prompt` | Built 2026-12-23 (beta). Design: `design-find-mode.md` |
| **Multi-source dialogue**: 2-4 documents of one class, ideas per document, then one dialogue by theme, hosts representing documents, [CONNECT] | AI chat; Code for the prompts | `skills/multi-source-dialogue.md`; `run_pipeline.py import-multi / prompt-multi` | Built 2026-12-20; first class run the same day (2 documents, English + Hebrew, Hebrew dialogue, passes the check; not yet listened to). Design: `design-multi-source.md` |

## 3. Checks
| Step | Handled by | Tool / file | Status and notes |
|---|---|---|---|
| Dialogue (warnings name their turns: section, host, turn number): no new numbers or names per section, quotes verbatim, number claims vs their source sentence, `{T:}` terms once and in order, rare words, [KEYS], both hosts, no monologues, no closing question, length 25-55% of the source's words, conversation measures, opening and signpost length | Code | `flow.py check-dialogue` | Done. Length relative to the source since 2026-12-13 (was 15-20 min). Number-claim warning: --claim-overlap 0.30 catches 92% of numbers swapped in from another sentence |
| Multi-source dialogue: every idea of every document tagged in a [Tn] section, numbers and names from the tagged paragraphs, a number named on the wrong document, documents named in the opening / at each switch / in [CONNECT], [CONNECT] length apart; then every check-dialogue check | Code | `tools/multi.py check` (`--stage ideas`: flow.py check-ideas per document) | Built 2026-12-20, 20 tests. Dry run on two masculinity articles: 93 ideas, no false errors. Rare-word list not run yet |
| Find in sources: every paragraph of every document has one verdict, quotes word for word, points cite YES / PARTLY paragraphs only, every YES used, numbers from the cited paragraphs | Code | `tools/find.py check` | Built 2026-12-23 (beta), 16 tests + an app test. First real run pending. Design: `design-find-mode.md` |
| Chapter flow checks: ideas, outline, script, talk-through, summary | Code | `flow.py check-ideas / check-outline / check-script / check-talk / check-summary` | Done |
| Across a chapter: term order, callbacks to things not yet heard, key phrases spoken verbatim | Code | `flow.py check-terms / check-callbacks / check-keys` (`tools/common_words.txt`, `flow/known_words.txt`) | Done. Rare-word list is info only |
| First flow: coverage, numbers (ranges, money, decades), names, length; complexity levels, analogy rules, repetition, voice | Code | `tools/validate_script.py`, `tools/lint_script.py` | Done |

## 4. Audio (the last step)
| Step | Handled by | Tool / file | Status and notes |
|---|---|---|---|
| Dialogue to speech, both hosts per request, sections packed to ~3,500 characters, cached per request, style per turn from the controversy score | Cloud TTS (Gemini, `gemini-3.8-flash-tts`) | `tools/render_gemini.py` (`run_pipeline.py dialogue`) | Default since 2026-12-09. About 20-30 s per request; free tier about 10 requests a day; backup keys supported |
| Per-turn loudness: forced alignment cuts each request into turns, every turn at one level | Local AI (CrisperWhisper 2.0 through audio.cpp, Vulkan) | `render_gemini.py` (default; `--no-split` levels whole requests) | Kept on by the author's choice (2026-12-13). About 0.65x real time, cached per request |
| Speech-to-text check of the audio against the script | Local AI (Canary 180M Flash for English, CrisperWhisper for Hebrew) | `render_gemini.py --check` | Optional; information only for Hebrew |
| Prepare text for speech: markup, acronyms, numbers, money, decades, pronunciation table | Code | `tools/prepare_tts.py`, `tools/pronunciations.tsv` | Done; used by the Gemini and Kokoro paths |

## 5. Legacy: local audio (not used since 2026-12-09, kept and tested)
| Step | Handled by | Tool / file | Notes |
|---|---|---|---|
| Kokoro speech renderer (whole sentences, ~100-250 phoneme pieces, cached, voice blends) | Local AI (Kokoro-82M via kokoro-onnx) | `tools/speak.py`, `run_pipeline.py render` | Rejected by ear for dialogue (round 9: "terrible and flat"). Model files still in `~/StudyAudio` |
| Render order: summary, each batch, one joined file; chaptered m4b | Code | `run_pipeline.py build`, `tools/merge_mp3.py`, `tools/build_m4b.py` | Two-pass loudnorm, chapters read back and matched |
| Local dialogue renderer (Kokoro, or Qwen3-TTS through audio.cpp) | Local AI | `tools/render_dialogue.py` | Qwen model deleted 2026-12-09 (about 2x slower than real time here) |
| Render named sources with the audition picks | Code | `tools/render_picks.py` | Picks never made; Kokoro only |
| Script converter for dialogue-native engines (VibeVoice, MOSS-TTSD, one file per turn) | Code | `tools/dialogue_to_engine.py` | Engines deleted; settings in `intonation-task.md` |
