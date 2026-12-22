# Design: multi-source mode (built 2026-12-20; first real run pending)

Branch `multi-source-mode`. Goal: a student uploads the 2-4 documents set for one class and gets **one** listen that covers every
idea of every document, plus a short connecting talk on what ties them together. Same promise as the single-source dialogue: say
only what the sources say, and lose nothing that matters. Order may differ from the sources'; completeness may not.

## Agreed with the author (2026-12-20)
- **CLI only** for now (`run_pipeline.py`, one class work folder). A UI may come later.
- **Up to 4 documents.** Test runs use 2 until we trust it.
- **Two stages, not one dialogue per document:** ideas per document first (the inventory), then one combined dialogue.
- **Hosts represent documents.** With 2 documents each host carries one; with 3-4 each carries two. A host *represents* the
  ideas of their document, never *defends* them. The "doubt everyone" stance holds for both hosts and every document.
- **Ordered by theme, not by document.** Where the documents touch the same point the two reps talk it out; ideas only one
  document has get their own stretch.
- **Attribution now and then**, not on every idea: often enough that the listener can follow which document says what
  ("in Cohen's article..."). The model judges where it is needed (after a switch of document, on a contested point).
- **The connection type is not given.** Shared idea, opposite views, or a tension the lecturer likely meant: the model reads it
  from the texts and the hosts say it as their reading, with the evidence from each side.
- **Optional `--topic`** (course name, class topic, syllabus line) to steer the connection when it is not obvious.
- **Length: about 50% of the documents' combined words** (the current band, 25-55%, now over the sum). The connecting talk is
  not counted in it (aim 300-600 words, about 2-3 min; my suggestion, WARN only, until the author says otherwise).
- **Reuse:** a document whose file is unchanged since the last `import-multi` (hash) is kept with its ideas; a changed one is
  imported again (`--force` when it already has ideas). An earlier work folder can be passed instead of a file: its text and
  ideas are copied (the way in for a scan, or a PDF that needs `--pages`).

## Flow
| Step | Who | Input -> output | Code check |
|---|---|---|---|
| 1 Import | code (`run_pipeline.py import-multi`) | each file -> `docs/D1..D4/` (normal work folder: paragraphs, batches); an earlier work folder is copied with its ideas | file hash in `docs/Dk/manifest.json`: unchanged = kept |
| 2 Ideas | AI chat (`prompt-multi`: one prompt up to 15,000 source words together, else one per document) | batches -> `ideas/ideas.txt`, records `[D1-P7|C]` (the step-2 format) | `multi.py check --stage ideas`: split into `docs/Dk/flow/ideas_NN.txt`, then `check-ideas` per batch |
| 3 Combined dialogue | AI chat (`prompt-multi`: `skills/multi-source-dialogue.md` + step 7 + ideas + sources) | -> `dialogue/dialogue_he.txt` | `multi.py check`, see below |
| 4 Audio | code (`run_pipeline.py dialogue`) | a copy in step-7 tags (`dialogue_he.render.txt`: [Tn] -> [Bn], [CONNECT] -> the next [Bn]) -> Gemini, one file | as today |

Dialogue format: theme sections tagged with the ideas they cover, e.g. `[T3: D1-P4 D1-P5 D2-P10]`, then `[CONNECT]` (the
connecting talk), then `[KEYS]`. The opening `[T0]` names the documents and which host carries which. A first line
`# names: D1=כהן; D2=...` tells the checks how the dialogue spells each document's name (Hebrew).

## New checks (`tools/multi.py check`)
- **Coverage:** every idea ID of every document is tagged in some section (ERROR if missing), and that section's words overlap
  its idea (WARN if weak; only when the ideas and the dialogue share a language).
- **Facts per document:** numbers, names and quotes checked against the paragraphs the section's tags name, so a fact is
  checked against the document it comes from. A sentence that names one document and holds a number only another document
  has is an ERROR (wrong attribution).
- **Attribution:** WARN when the opening doesn't name every document, when a theme section switches documents and names none
  of its own, and when [CONNECT] doesn't name every document. Info: how often each is named.
- **Length:** total of the `[T..]` sections against 25-55% of the combined source words; `[CONNECT]` reported apart.
- The existing step-7 checks (hosts, monologues, quotes, number claims, terms, [KEYS], conversation) run unchanged;
  the rare-word list not yet.

## Open
- Length aim for `[CONNECT]`: 300-600 words for now; the author's first listen decides.
- Whether the combined prompt fits in one chat with 4 long documents, or step 3 needs splitting by theme (`prompt-multi`
  prints the word count; the two masculinity articles together: about 15,000 source words).
- The rare-word list of check-dialogue is not run on a class folder yet.
- Audio: only Gemini (the local engines read `dialogue/dialogue.txt` directly).

## Build order (done 2026-12-20)
1. `run_pipeline.py import-multi` (folders, hashes, reuse).
2. `skills/multi-source-dialogue.md` and `run_pipeline.py prompt-multi` (ideas stage, dialogue stage).
3. `tools/multi.py check` (20 tests in `tests/test_multi.py`).
4. First real run, 2026-12-20 (`output/class_preservation_change/`, topic: בין שימור לשינוי): an English textbook chapter (Social
   Work's Dual Focus, a scan's text layer, 4,626 words) and Kaufman & Amos ch. 11 (Hebrew, OCR of browser screenshots, two PDFs,
   4,032 words). 72 ideas, all tagged; Hebrew dialogue 4,188 words (48%) + [CONNECT] 354 words, about 25 min (20 at 1.25x playback); passes
   with no warnings. Fixed on the way: a term inside a {C:..|label} counted as heard; Hebrew reply openers with ו and after an
   audio tag; a new check for a turn glued into another (ERROR) and Latin letters in Hebrew (WARN). Audio and listening: pending.
