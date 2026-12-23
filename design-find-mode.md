# Design: Find in sources (built 2026-12-23, beta; first real run pending)

Branch `find-mode`. Goal: a student gives 1-4 documents and one question ("what do these say about loneliness in men?") and gets
**every** place that answers it, found by meaning, not by keyword: a paragraph on widowers, fathers after a divorce or masculine
norms answers "male loneliness" even when neither word is in it. Then the key points, each with where it came from.

Why it fits Podcaster: any AI chat can answer the question, but its answer reads well and is incomplete, and you can't see
what it skipped. Here every paragraph gets a verdict and code checks that none is missing, which matches the promise of the
other modes (say only what the sources say, and lose nothing). The risk it targets is the one `research.md` names as the most
common error of summarising long text: leaving things out.

## Flow
| Step | Who | Input -> output | Code check |
|---|---|---|---|
| 1 Read | code (`run_pipeline.py import-multi FILES --work W --find`) | 1-4 files -> `docs/D1..D4/` (normal work folders), `multi.json` | as a lesson's files |
| 2 Prompt | code (`tools/find.py prompt W --question "..." --language he`) | -> `find/prompt.md`: the question, the output language, `skills/find-in-sources.md`, every paragraph tagged `[D1-P7]` | - |
| 3 Answer | AI chat | -> `find/answer.txt`: `[VERDICTS]`, `[POINTS]`, `[ANSWER]` | `tools/find.py check W` |
| 4 Read | the app | the findings as text: question, short answer, key points with places, each file's YES / PARTLY paragraphs with quotes | - |

The answer:
```
[VERDICTS]
[D1-P1-P6] NO
[D1-P7] YES: what it says about the question | "a word-for-word quote"
[D1-P8] PARTLY: why only partly | "a quote"
[POINTS]
- a key point [src: D1-P7, D2-P3]
[ANSWER]
2-4 sentences.
```
Verdicts come first so the chat reads every paragraph before it writes a point. PARTLY is for a paragraph that only touches
the question: the reader decides about those, so unsure cases go there, not to YES or NO.

## The check (`tools/find.py check`)
- ERROR: a missing section; a line not in the format; a paragraph with no verdict, or two different ones; a verdict for a
  paragraph that doesn't exist; a YES / PARTLY with no quote, or a quote not word for word in its paragraph (Unicode
  normalised, case, punctuation and niqqud ignored, `...` may skip words); a point with no `[src: ...]`, or citing a
  paragraph that isn't YES / PARTLY; a YES paragraph that no point uses; `- NONE` while something is YES / PARTLY; an empty
  `[ANSWER]`.
- WARN: a number in a point that isn't in the paragraphs it cites (in `[ANSWER]`: in any YES / PARTLY paragraph); a quote
  over 40 words or a description over 50; more than 60% of the paragraphs YES / PARTLY (the question is too wide, or YES
  too loose).
- Quotes stay in the document's language (so they can be checked); descriptions, points and the answer are in the podcast
  language.

## In the app
- A fourth tile, **Find in sources**, open with 1-4 files. Kept in `_app.json` as `kind: "find"`, with `question` and
  `find_names`.
- Steps: 1 the question and files (a short name per file, a PDF's language; "Read the files and make the prompt" runs
  `find_read`: OCR when needed, `import-multi --find`, `find.py prompt`), 2 the prompt and the answer, 3 the check (must
  fix / should fix and a fix request, as for a summary), then the findings to read, copy or save. No audio.
- **Ask another question** (`find_ask`) makes the prompt again for the same files; an answer to the old question is put
  aside as `find/answer.txt.bak`. **Ask another question of these files** on the finished card makes a new podcast with the
  same files and question (the old findings stay).
- The places use the same words as a summary's ("page 8, paragraph 5"); with several files each place starts with the
  file's name.

## Not done yet (on purpose)
- One prompt for all the files. Four long articles fit current chats, and the app warns about a long prompt. If answers
  come back short of verdicts on long sets, split per document (as the lesson ideas prompt does) and merge the points.
- No audio. The findings could become a short podcast later, from the YES paragraphs only.
- No local search model: with at most 4 documents the chat reads everything, so an embedding model (a large download)
  adds nothing yet.
