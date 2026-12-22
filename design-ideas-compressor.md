# Design: ideas-compressor flow (agreed so far, not yet built)

Branch `ideas-compressor`. Goal: a **reliable spoken summary** of a chapter, not a read-aloud: understand each paragraph, keep what is
important, say it clearly, make the whole thing flow, and never state anything the book does not say.

## Flow
| Step | Who | Input -> artifact | Free check at the handoff |
|---|---|---|---|
| 1 Batches | code | clean text -> batches cut at headings, about 1,500-2,500 words (not as large as will fit: models lose the middle) | every paragraph in exactly one batch, in order |
| 2 Ideas per paragraph | LLM (candidate for a local model, to be benchmarked) | each paragraph -> one idea record: idea text, difficulty level S/C/V, labelled facts (see below) | every paragraph has a record; idea within its length budget; "keep exactly" facts present (code extracts them, not the LLM) |
| 3 Rebuild the batch | LLM | all idea records of a batch -> ordered outline: connection between ideas, overlap labels (NEW / BUILDS-ON / RESTATES), analogy plan for the batch, 1-2 sentence overview | every idea appears once, in source order; BUILDS-ON targets really overlap |
| 4 Script | LLM (best model) | outline + facts + small memory -> spoken script. The batch overview becomes a short spoken intro | validator: no new numbers or names (anything in the script must exist in the source); "keep exactly" facts present; length; sentence length; analogy rules |
| 5 Audio | code | scripts -> speech text -> one merged file (single mp3; the chaptered m4b can be kept too) | existing |

Paragraph keys stay attached to every record, so each artifact can be checked against the original source paragraph.

## What counts as important (decided with the author)
Exact numbers are NOT important for their own sake. Step 2 labels each fact in a paragraph:
- **Keep exactly:** definitions and terms, names of laws or organisations the text builds on, numbers that ARE the point, causes, qualifications, the author's positions.
- **Illustrative:** numbers or examples that only show contrast or scale (e.g. 10-15 social workers vs 380 teachers per 10,000). The script gives the relationship, not the figures ("far fewer than teachers, doctors or police, because few people ever need one").
- **Drop:** citations, cross-references, signposting.
Safety check that replaces "every number must appear": **nothing new may appear** (every number and name in the script exists in the source paragraph).
The idea records are a readable file the author can review and correct instead of reading finished scripts.

## Length budget per paragraph
idea words <= 8 + 0.22 x source words, capped at 60 (1 sentence about 13, 3 sentences about 21, 6 about 39, 10 about 52, 300+ words 60).
Labelled facts and the level/analogy note do not count. About 4x shorter for a 1-sentence paragraph than a 10-sentence one. Tolerance 25%.
Values are a first guess; tune on real Doel paragraphs (median 72 words).

## Memory carried between batches (fixed size)
Per earlier batch only: 2-3 sentence overview; analogies (name + one line); terms already defined; ideas already stated (one line each, same
length budget). Older overviews merge into one "story so far" of about 150 words. Plus the last two sentences of the previous script for the
hand-off. Kept per BOOK, so analogies and ideas carry across chapters. Reason: pass-everything memory grows with the square of the batch
count, and running summaries grow and degrade (BooookScore, see `research.md`).

## Repeated ideas
If an idea was already stated, the later paragraph says only what it adds, with a reminder short enough for a listener (a few words within
a batch, one clause from an earlier batch). Detected in step 3 (sees the whole batch) and via the memory in step 4. Candidate pairs found
first with plain word overlap, no model. The validator then checks coverage across the whole script for a fact stated only in the earlier part.

## From the author's first listening (see `listening-notes.md`)
- **Terms explained once.** Step 2 flags specialised terms; the memory holds the terms already explained; the script explains each term in a few
  words at its first appearance only. Code check: rare words in the script that were never explained, and terms explained twice.
- **Key phrases.** Step 2 stores, for each big idea, the author's exact phrase. The script uses it verbatim (quoted). Code check, same as
  keep-exactly facts.
- **Umbrella frames (step 3).** When several paragraphs discuss alternatives to one thing (the many titles for a service user), step 3 groups them
  under one frame: pros, cons, conclusion per alternative, using only what the text says. Can be extended across batches via the memory.
  The one place the author's order is deliberately changed; made explicit in the outline. Details and a worked example in `listening-notes.md`.
- **Narration/tone** is a separate later stage; text is settled first.

## Modes (the author chooses per source)
The right amount of compression depends on the kind of text, so one budget does not fit all (learned from a first-person narrative, where nothing
big can be dropped because each step causes the next).
| Mode | For | What it does | Typical length |
|---|---|---|---|
| Study | textbooks, articles | idea per paragraph, importance labels, analogies for complex ideas, umbrella frames | about 0.3-0.7x (budget per paragraph) |
| Retelling | personal stories, narratives | keep the whole chain of events and causes; trim only texture (details nothing later depends on); no analogies; keep the author's voice | about 0.6-0.75x |
| Summary | any text, when only the gist is wanted | key steps and the lesson | about 0.3-0.45x |
Person: the script keeps the same grammatical person as the source (a first-person story stays first person; a textbook is explained in third person).
Narrative importance test: a detail stays if it is used again later or needed to understand a later step; otherwise it can be shortened or cut.
A cheap code aid: names and numbers that appear once and are never referred to again are candidates.

## Where the first draft of the old flow went wrong (carried over)
Length 1.00x of the source (now limited), long sentences, forced analogies for simple ideas, brackets read as commas, renumbering after a
re-run (guarded). See `history.md` round 2.

## Decision rule for adopting this flow (A/B on 3 batches against the current flow)
Adopt only if: zero invented facts; keep-exactly facts equal or better; the author prefers it when listening blind; token cost acceptable
(estimate 1.2x output of the old flow unless steps 2-3 run on a local model).

## Open
- Ask the author right before downloading any local model (step 2 benchmark; quality bar in `tool-registry.md`).
- Tune the budget formula; decide the exact tag syntax for BUILDS-ON / RESTATES.
- Single mp3 output (plus optional m4b).

## Build status (2026-11-21)
Built and tested (`tools/flow.py`, `tests/test_flow.py`, 65 tests in total):
- step 1: batches of about 1,200-2,500 words cut at headings; per paragraph the length budget and numbered fact candidates found by code
  (numbers, ranges, money, quoted terms, acronyms, names).
- step 2 check: every paragraph has an idea within budget, every fact candidate labelled K/I/D, key phrases verbatim in the source, terms not
  already explained.
- step 3 check: every idea once, author's order kept outside declared frames, BUILDS-ON / RESTATES point backwards and really overlap.
- memory: fixed-size memory for the next batch (story so far, analogies, terms already explained, ideas stated, hand-off sentences).
- step 4 check: kept facts present, key phrases spoken verbatim, each term explained once, **nothing new invented** (numbers, names), plus the
  existing lint (levels, analogies, time budget, sentence length).
- prompts for the three LLM steps: `skills/flow-step2-ideas.md`, `flow-step3-outline.md`, `flow-step4-script.md`.
Not built yet: LLM steps are written by Claude in the session (no API automation); local-model benchmark for step 2 (needs the author's OK before
any download); automatic candidate finder for repeated ideas and for frames; narration/tone; single merged mp3 builder for the new flow (the
existing `build_m4b.py` merges chapters).
First rework: Doel batch 1 (P1-P20): ideas 0.26x of source, script 0.74x, frame for the names (client, patient, customer, service user, user,
self-advocate), 3 analogies, 4 terms explained once, key phrases "shelf-life", "highly contested profession", "cinemascopic view".


## Build status (2026-11-21, later): steps 5 and 6, batches 1-6
Tests: 74 in `tests/`. Doel chapter: batches 1-8 written (P1-P136, the whole chapter; the chapter has 8 batches, not 14 as in the old flow). Batches 1-2 still need their talk-through.
- **Step 5, talk-through** (`skills/flow-step5-talk.md`, checks `flow.py check-talk` and `lint_script.py --talk --voice study`). One host, up to 1.5x the script
  (real batches: 1.2-1.3x), "where we're going" per section, recap in other words, every question answered, callbacks to earlier analogies allowed,
  no new facts (same number/name check as the script). The talk-through is what gets rendered (`run_pipeline.py render --script-dir talk` -> `audio_talk/`).
  The author's verdict on batches 3-4: "the improvement is massive ... the text is great, I can listen without reading the file". Tone of the voice is still cold (next stage).
- **Step 6, summary** (`skills/flow-step6-summary.md`, check `flow.py check-summary`). One short file with the main ideas of every batch, tags `[B1]..[Bn]`
  (`[B0]` is the opening line). Per batch at most 12% of the source, no numbers or names that are not in that batch, stands alone. Six batches = about 3 minutes
  (`audio_summary/summary.mp3`). Re-written whenever a batch is added.
- **Linking batches (decision).** The author wants the merged file to feel connected, and likes the short overview at the start of each batch. A recap of the
  previous batch ("last time we ended on ...") was tried and rejected: when all batches are heard back to back it only stops the flow. So: the overview stays
  (it says what this part is about, it does not look back), linking is done by smooth transitions between sections and short callbacks to earlier ideas and
  analogies inside the text. The memory keeps the ideas and analogies available for that. `bridge:` lines in the outline were removed again.
- **Opening paragraph and the checks.** Text before the first `[Pn|..]` tag is never read by the checkers, so the overview is spoken inside the first paragraph's tag.
  Numbers and names in it must exist in that first paragraph's source (a number that only appears later in the batch is flagged), so the overview names no figures.
- **Analogy quality** (author: "the street of hat shops was too abstract"): one everyday scene, few objects, the mapping said aloud, checked by a tie-back rule in the lint.
  Reuse an earlier analogy before inventing one; complex ideas get the idea first and then one analogy, very complex ideas the analogy first.
- **Voice** measured per 100 words (study mode): contractions at least 1.0, stiff forms at most 0.3, colons and semicolons at most 0.4, talking to the listener
  at least 1.0, no paragraph ending on a bare question. Sentences at most 35 words. Real batches land at contractions 2-4, address 1-2.
- **Memory** is fixed size (about 900 words): story so far, the last two overviews, analogies, terms already explained, ideas stated (last batch 12 words each,
  the one before 5 words), the last two sentences. Grows only with the number of analogies, terms and ideas lines.
- **Order of work per batch**: `flow.py batches` -> repair OCR damage with short pairs in `manual_fixes.tsv` (`Pn<TAB>wrong<TAB>right`),
  then `uv run tools/clean_text.py WORK --manual` (applies them, clears the flags they resolve) -> ideas (`check-ideas`) -> outline (`check-outline`) -> script (`check-script`, `lint_script.py --voice study`) -> talk-through (`check-talk`,
  `lint_script.py --talk --voice study`) -> `flow.py memory` -> render talk -> summary refresh.
- **Lint quirks to remember.** The analogy "reuse before introduction" rule needs every earlier script on the command line (`scripts/0*.txt`), otherwise a
  correct reuse is flagged. The old batch 1 script still breaks the C length limit on P17 (1.38x); it will be rewritten when batch 1 gets its talk-through.
  Spell out an acronym that is not in the source (write "general practitioner", not "GP"), because the name check flags it.

## Build status (2026-11-21, last): batches 7 and 8, summary of 8 batches
- Batches 7 (P103-P115: race, gender, risk and safeguarding) and 8 (P116-P136: touch, restraint, violence, sex, what users want, conclusion) went through all steps.
  Script 0.86x and 0.77x of the source, talk-through 1.25x of its script, all checks and the lint clean (only the known P17 and P38 flags of batches 1-2 remain).
- Source repairs first (OCR damage in both batches, 65 entries in `manual_fixes.tsv`): a sentence cut at a page turn (P135/P136) was completed on one side and the fragment removed from the other;
  a stray sub-heading ("SEX") was removed from P121; flags on P111, P129, P132 were cleared because the text was complete (a citation line at the end looks like a cut-off).
- New analogies: fruit-bowl (one label hides differences, reused for gender), umbrella-day (judge the decision, not the outcome); leaky-pipe reused for reformist vs radical.
- Book-level callbacks in the talk-throughs instead of recaps: risk-averse climate (batch 8 touch), care packages (batch 7 risk), ex-client boundaries (batch 8, twice), snapshot (batch 8).
- Lint behaviour noticed: the length rule does not bite on very short paragraphs, so a one-sentence paragraph that ends on a question needs "The book leaves it open." added to pass the unanswered-question rule.
- Summary: `[B1]..[B8]`, 915 words, about 4.3 minutes.

## Render order (rule from the author, 2026-11-21)
Whenever a source is worked on, the audio comes out in this order: 1) the summary, 2) each batch's talk-through in its original order, 3) one file that
joins all the batches in that order (`full.mp3`; the summary stays a separate file). Command: `run_pipeline.py build --work WORK`. The joined file is
refused while any batch lacks a talk-through, because a gap would silently change the order. Doel: waits on batches 1-2.

## Step 7: extended summary as a two-host conversation (2026-11-21)
Asked for by the author: two narrators talking back and forth, more informative than the step 6 summary, 15-20 minutes.
Built from the step 2-3 artifacts and the memory's analogy list, not from the source. Sections `[B0]` (opening), `[B1]..[Bn]` one per batch; lines `A:` / `B:`.
Checks (`flow.py check-dialogue`): the summary checks per section (no new facts, key phrases, contractions), plus both hosts in every section, no turn over
130 words, no section ending on a question, at most two turns in a row by one host (warning), each host at least 30% of the words (warning), a length of
25-55% of the source's words at the measured 183 words per minute, no fixed cap (from 2026-12-13; until then 15-20 min, shorter for a short source); max-share 0.7 per section; flags override. Render: `tools/render_dialogue.py`, one Kokoro voice per host, silence between turns and sections, cached per turn.
First one: Johanson & Yanca ch. 11, 2,919 words, 18.7 min. The first draft had host A at 85% of the words (an interviewer, not a conversation);
rewritten so the hosts take turns leading. The author's verdict: format loved, voices still robotic and not fluent (`listening-notes.md` round 5).

## Build status (2026-11-21, round 5): chapter-wide term order, Doel complete in text, speech renderer
- **Term order across batches** (`flow.py check-terms`): the per-batch check only knew terms explained in EARLIER batches, so a term mentioned in
  batch 1 and explained in batch 6 passed. The listener hears the batches back to back, so the rule is now chapter-wide: a `{T:term}` must be the
  first time the term is heard; a mention earlier in the same paragraph is a preview and fine; deliberate previews elsewhere go in
  `flow/term_previews.txt` with a reason. When a term moves to an earlier batch, update the `terms:` lines in both ideas files, the scripts and
  the talk-throughs, then re-run `check-ideas`, `check-script`/`check-talk` and `memory`.
- **Doel**: all 8 batches have talk-throughs; the step 7 dialogue exists (about 15 min). Rendering waits for the voice pick.
- **Speech**: `tools/speak.py` replaces the kokoro-tts command line as the default (whole sentences, ~100-250 phonemes per piece). Text rules for
  the voice are in the step 7 prompt.
