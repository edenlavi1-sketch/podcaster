# Workflow: one source, from file to checked script (and audio)

## Goal
Listen instead of reading, without losing what matters. The script must say only what the source says (no invented numbers,
names or quotes), explain every term where it's first heard, and sound like two people talking, not a summary read in turns.
Code checks all of that, so nobody has to proofread the script against the source by hand. The audio is the last, mechanical step.

Commands are in `README.md`; who does each step (code, a local model, an AI chat) is in `tool-registry.md`.

## The default: a two-host dialogue (since 2026-11-21; Gemini audio since 2026-12-09)
1. **Text in (code, no tokens).** `run_pipeline.py import` for .docx, .txt or a PDF with a text layer (read its `source.txt` once against the PDF). A scanned PDF goes through `run_pipeline.py source` then
   `flow.py batches`; a Hebrew PDF through `pdf_text_layer.py` then `import`. The result is `clean/paragraphs.json` (paragraphs P1..Pn with
   their section headings) and `flow/batch_NN.source.md` (the batches).
   For OCR, open only `clean/low_reliability.md` and `ocr/review.md`. Repairs go in `fixes.tsv` or `manual_fixes.tsv`, never retyped.
   **Improve the OCR as we go** (the author, 2026-12-20): import with `--repair`, read the text against the pages, put what is
   true of this source only in its `fixes.tsv` (`--fixes`), and turn a mistake that will come back into a generic repair in
   `tools/text_repair.py` or a row of `tools/ocr_fixes_he.tsv`, with a test. README, "Getting text in", has the list.
2. **Write (the only step that spends tokens).** `run_pipeline.py prompt` puts the step-7 prompt, the length aim per section and the
   batch sources into `dialogue/prompt.md`; give it to an AI chat and save the answer as `dialogue/dialogue_he.txt` (Hebrew, the default since 2026-12-14, whatever the source's language; `dialogue.txt` with `--language en`). The prompt asks for two passes: first a correct dialogue, then a rewrite
   pass for the CONVERSATION rules only.
3. **Check (code).** `flow.py check-dialogue WORK`. Fix every ERROR. Read each number WARN against the paragraph it names (a correct
   paraphrase can stay). The conversation WARNs are aims and list the turns they're about; get close, don't pad. The bounds it prints follow the source:
   25-55% of its words.
4. **Audio (cloud + local levelling).** `run_pipeline.py dialogue --work WORK`. Test `--sections B0,B1` first only when the voices or the
   style are new. Each request is cached; per-turn loudness stays on.
5. **Listen.** At 1.25x playback, the check's 183 words a minute is about what you hear. What the author notes after listening goes in
   `listening-notes.md`; a rule that changes goes in the prompt.

What belongs where: the source and its work folder in `output/<name>/` (or `~/StudyAudio/<name>/` for the older ones), not in git.
The prompt, the checks and the notes are in the repo.

## Several documents for one class (multi-source mode, built 2026-12-20, first real run pending)
1. `run_pipeline.py import-multi FILE... --work CLASS [--name ...] [--topic ...]`: 2-4 documents (or earlier work folders) -> `docs/D1..D4`.
2. `run_pipeline.py prompt-multi`: the step-2 ideas prompt for the documents that lack ideas -> answer in `ideas/ideas.txt`
   (`[D1-P7|C]` records); `multi.py check CLASS --stage ideas`.
3. `prompt-multi` again: the combined-dialogue prompt (`skills/multi-source-dialogue.md` + step 7) -> `dialogue/dialogue_he.txt`;
   `multi.py check CLASS`. Fix every ERROR (a missing idea, a number from an untagged paragraph or the wrong document).
4. Audio as above: `run_pipeline.py dialogue --work CLASS`. Test runs with 2 documents first.

## The longer chapter flow (when a whole chapter needs more than a dialogue)
Per batch, in order: ideas (`flow-step2-ideas.md`, `check-ideas`), outline (`flow-step3-outline.md`, `check-outline`),
script (`flow-step4-script.md`, `check-script` + `lint_script.py --voice study`), talk-through (`flow-step5-talk.md`, `check-talk`), then
`flow.py memory` for the next batch. After all batches: summary (`flow-step6-summary.md`, `check-summary`), `check-terms`, `check-callbacks`,
`check-keys`, and the dialogue (step 7) can then be written from the ideas and outline files. Design: `design-ideas-compressor.md`.
Its audio (summary, then each batch in order, then one joined file) is the legacy Kokoro path, `run_pipeline.py build`.

## The first flow (quick jobs)
One script per batch, paragraph by paragraph: `skills/audio-teacher-card.md` + `analogies.md` + `batches/batch_NN.input.txt` -> `scripts/NN.txt`,
then `run_pipeline.py check` (validator: coverage, numbers, names, length; lint: complexity levels, analogy reuse, repetition). Rewrite
only what it flags. Its audio (`render`, `m4b`) is legacy too.
