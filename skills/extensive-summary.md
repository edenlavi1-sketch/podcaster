---
name: extensive-summary
description: Turn a study source (article, book chapter, lesson, personal story) into an extensive, one-voice spoken summary that says only what the source says. Runs the podcaster repo's steps in one pass (source type, batches, ideas per paragraph, outline, writing, self-check) and leaves a file that `flow.py check-summary` can check. Use when the author wants the whole content in prose, not a two-host dialogue and not the short step-6 summary.
---

# Extensive summary (one voice, the repo's steps in one file)

PURPOSE: listen (or read) instead of reading the source, without losing what matters. More complete than the step-6 summary
(about 12% of the source), calmer and denser than the step-7 dialogue. One narrator explains the source section by section,
like a friend who has read it carefully. Every number, name and quote must come from the source. Code checks that afterwards,
so write as if nobody will proofread you against the source.

## Input and output
INPUT (any one of these):
- best: the "# THE SOURCE" part of `WORK/dialogue/prompt.md` (`run_pipeline.py prompt --work WORK`): already cut into batches
  `## [Bn] = paragraphs Pi-Pj`, with `### section` headings and `[Pn]` paragraphs.
- or `WORK/flow/batch_NN.source.md` files, one per batch.
- or plain pasted text. With the repo present, save it as a .txt and run `run_pipeline.py import FILE --work NAME` first: that
  writes `clean/paragraphs.json` and `flow/batches.json`, which the code check needs. Without the repo, do STEP 1 yourself.
FILES:
- the summary: `WORK/summary/extensive.txt` (Hebrew: `extensive_he.txt`).
- the working notes of STEPS 0-3: `WORK/summary/extensive_notes.md`. Write them down, never keep them only in your head: long
  sources don't fit in working memory, and STEP 5 checks the summary against them.
- in an AI chat (no files): answer with the notes first under `=== extensive_notes.md ===`, then the summary under
  `=== extensive.txt ===`, so the author can save both.
- with no WORK folder (no repo): use `./summary/` in the working directory.

## STEP 0: the source type
First line of the notes: `TYPE: Explainer` or `TYPE: Retelling`.
- Explainer: an article, chapter or lesson that argues or teaches. Most sources.
- Retelling: a personal story or narrative where each event causes the next, so dropping one breaks the chain.
The type sets the length (STEP 4) and the code-check command.

## STEP 1: batches (only without the repo)
- Split into paragraphs in reading order and number them P1..Pn. Don't rewrite, merge or drop any.
- Cut batches of about 1,200-2,500 words at section headings. Never as big as fits: models lose the middle.
- Leave out running headers, page numbers, footnote markers, the reference list and tables (the reader reads tables in the file).
- A paragraph that looks damaged (cut at a page turn, garbled words): mark it `!!` and use only what is clear. Never guess the gap.

## STEP 2: one idea per paragraph (notes)
- `[P12|S] the idea in the fewest true words`: what the author MEANS. Level: S simple (fact, definition, list), C complex
  (reasoned, trade-off, abstract), V very complex (paradox, layered, counter-intuitive). Unsure between S and C: S.
- label each fact: K keep exactly (a definition, a name the text builds on, a number that IS the point, a cause, a
  qualification, the author's position); I illustrative (a number or example that only shows size or contrast: keep the
  relationship in words, drop the figure); D drop (citations, cross-references, signposts, scan noise).
- key phrase: where the author gives a big idea its own wording, note it exactly. It will be quoted verbatim.
- terms: a specialised word the listener may not know, with a gloss of at most 12 words.
- set: when the paragraph is one item of a set of alternatives (titles, methods, theories).
- a pointer to a table or figure ("as Table 2 shows"): drop the pointer, keep only the claim the text makes in words.
- Retelling: keep the whole chain of cause and effect; K = anything a later step depends on.

## STEP 3: outline per batch (notes)
- overview: 1-2 plain sentences, what this batch is about (at most 45 words). It becomes the section's opening.
- each paragraph once, in the author's order, as NEW, BUILDS-ON Pn (say only the extra, with a short reminder) or RESTATES Pn
  (drop it, or a one-clause echo). BUILDS-ON and RESTATES point back to an earlier paragraph that really overlaps.
- frame: the only allowed change of order. When several paragraphs weigh alternatives to ONE thing, group them and give for each
  only what the text says (pros, cons, conclusion). If the text gives no pro, say none. Never fill a gap.
- a short link between ideas: WHY the next one follows.
- analogy plan: C and V ideas only, at most two NEW analogies per section. Reuse an earlier analogy before inventing one. A C idea
  that's clear when stated plainly gets none: save analogies for the ideas that are hardest without one.

## STEP 4: write
> **Hebrew output (`extensive_he.txt`)**: read the HEBREW overrides at the bottom of STEP 4 before drafting.

### Structure and markers
- `[B0]` the opening, then `[B1]` ... `[Bn]`, one section per batch, in batch order. No other tags in square brackets.
- `[B0]` (60-150 words): one line saying what this is and what the source is (title, author if the text names one), then,
  with no label, the source's 3-5 key points in plain sentences, so the listener knows where it's going. No figures in [B0],
  in digits or in words ("most", "a small minority", never "forty percent": the check reads number words too).
- each `[Bn]`: starts with the batch overview in warm words, then the ideas one at a time, then a 1-2 sentence "so, in a line"
  in different words. A sub-heading may go on its own line as `## Title` (not counted, not spoken).
- markers (never spoken, not counted):
  - `{T:term}` right before the sentence where the listener first hears the term, once; explain it in that sentence or the next.
  - `{A+name}` where a new analogy starts, `{A=name}` at a reuse.

### Grounding (what to keep, nothing new)
WHAT TO KEEP
- every K fact; the author's key phrases verbatim, in double quotes; I facts as relationships ("far fewer than teachers or
  doctors"); no D facts.
- a case example the batch has, in two or three sentences, when an idea is hard without it.
- each number with the words the source attaches to it (same group, same measure, same year). In English, digits as in the source.
- the source's own caveats and limitations. Once per section at most, a fair "how do we know?" (the sample, the measure,
  association vs cause, one snapshot vs change, hand-picked quotes; for a chapter: an assumption, a generalisation, what's left
  out), answered only from the source. You may NAME a limit the method plainly has ("it's one snapshot, so it can't show
  change"), but never add a fact to answer it. If the source doesn't say: "The article doesn't say."
NOTHING NEW
- no number, name, date, study, quote or claim that isn't in THAT batch's source. [B0] may draw on the whole source, without figures.
- double quotes only for the source's exact words, never for a paraphrase. Your own comment only as "In other words, ...".
- no outside facts, even true ones. Warmth is never a reason to add a fact.
- don't spell out an acronym the source doesn't, and don't shorten a name the source writes out.
- analogies are the one allowed invention, always marked, and an analogy never carries a claim about the subject that the
  source doesn't make.

### Analogies (C and V ideas only; S ideas are stated plainly)
- C: the idea first, then one analogy. V: the analogy first, 2-3 sentences, then the idea, then point back to its parts.
- one everyday scene the listener has lived (a clinic, moving house, a smoke alarm), few objects, not a hobby they may not have.
- say what maps to what in one plain sentence, and where it stops fitting. The "where it stops" sentence is about the analogy
  or about what the source leaves unsaid, never a new claim about the subject.
- if the link takes more than two steps, choose another or state the idea plainly.

### Voice (written for the ear; these rules cover YOUR words)
- text in double quotes is the source's and stays exactly as written, even if formal, without contractions or with a colon.
  Quote the key phrase, not the whole sentence around it: the check counts quoted words too, so a sentence with its quote stays
  at or under 35 words.
- contractions always (it's, doesn't, can't); plain words for book words (pejorative -> insulting, utilise -> use). Keep a hard
  word only if it IS the term, and explain it once.
- active voice, one idea per sentence, mostly under 20 words, never over 35. No colons or semicolons outside quotes; lists as
  "A, B and C" (`## Title` lines and markers are exempt).
- talk to the listener now and then: we, you, let's, "picture this".
- person: match the source. Explainer: "the author says" once in a while, not every sentence. First-person Retelling: the
  narrator speaks as "I" and never says "the author".
- every question is answered in the next sentence or two. A section never ends on a question. A question the source leaves
  open: say it stays open.
- the sections are heard back to back as one file: no recap ("last time", "as we saw"), no "in this batch", no paragraph or
  page numbers. Link by a smooth transition and short callbacks to an earlier idea or analogy, only when it truly fits.

### Length (relative to the source's words; the listener hears about 183 words a minute at 1.25x playback)
| type | whole file | per section | `--max-share` |
|---|---|---|---|
| Explainer | 25-55%, aim about 40% | aim 40%, never over 55% | 0.55 |
| Retelling | 60-75%, aim about 65% | never over 75% | 0.75 |
- S paragraphs get less, V paragraphs more. Go shorter rather than pad: no filler, no repeating a point to fill the budget.

### HEBREW (`extensive_he.txt`; these override the English rules where they differ)
- spoken register, sentences of about 8-15 words, a real "?" on every question. The listener addressed in plural.
- numbers, dates and percentages as Hebrew words with the right gender, never digits. Acronyms written out. No Latin letters.
- key phrases in Hebrew in double quotes, translated once and reused word for word. Don't give a person a gender the source doesn't state.
- the code check can't read Hebrew: check numbers, names and quotes by hand against the source.

## WORKED EXAMPLE (form and density; the source is invented)
Source, one batch of 223 words:
> [P1] In a survey of 412 rural libraries, 61% reported that their busiest hours were after school, between three and six in the
> afternoon. Only 18% named the morning, when most of their staff are on duty. The authors call this pattern the "second shift"
> of public libraries, and they argue that it has gone largely unnoticed by the people who plan library budgets, partly because
> visitor counts are reported as daily totals rather than by hour.
> [P2] This matters, the authors write, because staffing schedules in most of the libraries surveyed were set decades ago, when
> the typical visitor was an adult reader who came during the working day. Schedules have barely changed since, even though the
> people walking through the door have. Several librarians interviewed for the study described afternoons in which one staff
> member was left to manage homework help, computer queues and the front desk at once.
> [P3] Libraries that moved staff from mornings to afternoons reported longer visits and fewer complaints. However, the authors
> caution that the survey is cross-sectional: it captures a single point in time, so it cannot show whether the change in
> staffing caused the longer visits, or whether busier, better-funded libraries were simply more likely to make the change in
> the first place. They call for a follow-up study that tracks the same libraries over several years.

Notes:
```
TYPE: Explainer
[P1|S] most rural libraries are busiest after school; planners miss it. K: 412, 61% (the point). I: 18% morning (contrast).
       key: "second shift". cause K: counts are daily, not hourly.
[P2|C] schedules were set for daytime adult readers and never changed. I: one staff member doing three jobs. analogy: bus timetable (new).
[P3|C] moving staff is linked to longer visits, cause unknown. K: the caveat. term: cross-sectional = one snapshot in time.
overview: when rural libraries are really used, and whether staff are there then.
P1 NEW | link: why it matters -> P2 NEW | link: what changing it does -> P3 BUILDS-ON P2
```

Output (115 words, 52% of the batch: passes `check-summary --max-share 0.55`; a tiny batch is dense, a real section aims at 40%):
```
[B1]
When are rural libraries busy, and are the staff there then?
In a survey of 412 rural libraries, 61% are busiest after school. The authors call it the "second shift" of public
libraries. Planners miss it, as visits are counted daily.
Staff schedules were set decades ago, for daytime adult readers. {A+bus timetable} It's like a bus timetable nobody's
changed since the town grew. The timetable is the schedule, and the after-school crowd are riders it wasn't written for.
It's only about timing, though.
Moving staff to afternoons went with longer visits. {T:cross-sectional} But the survey is cross-sectional, one snapshot,
so it can't show cause.
So, in a line, the busy hours moved, and the staff mostly didn't.
```

## STEP 5: self-check before answering
Go through the file once per line below; fix, don't explain.
1. Every batch has a section, in order; every K fact and key phrase in the notes for that batch is in its section.
2. Every number and name in [Bn] is in batch n's source; [B0] has no figures, in digits or words.
3. Every quoted phrase is in the source word for word.
4. Each `{T:term}` sits right before the first sentence where the term is heard, once, and the term is explained there or next.
5. No sentence over 35 words (quotes included), no colon or semicolon outside quotes, contractions throughout, no section ending on "?".
6. No recap language, no page or paragraph numbers, no outside facts, no host names, no analogy that carries a new claim.
7. Length per section and in total inside the table for this TYPE.

## THE CODE CHECK (after saving the file)
`python tools/flow.py check-summary WORK --file WORK/summary/extensive.txt --max-share <0.55 or 0.75, from the length table>`
- Fix every ERROR (a new number, a section over its share, a sentence over 35 words, a question at the end, too few contractions).
- Read each WARN (a name not in the batch, a key phrase missing) and fix it unless it's a false alarm, such as a name inside a
  verbatim quote or a word the check took for a name.
- If the batches have `flow/ideas_NN.txt` files, the check also looks for their key phrases.
- The check's minutes use 215 words a minute; for listening at 1.25x playback use 183. It doesn't check the whole-file minimum: count it.
Without the repo, or for a Hebrew file, the code check can't run: do STEP 5 a second time, slowly, with the source beside the
summary, and check lines 2 and 3 for every single number, name and quote.
