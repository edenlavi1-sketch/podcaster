---
name: find-in-sources
description: Find in sources. 1-4 documents and one question (for example "male loneliness") -> every paragraph judged YES / PARTLY / NO by meaning, not by keyword, then the key points of the YES paragraphs with where each came from. Checked by tools/find.py.
---
# Find in sources: everything the sources say about one question

PURPOSE: a student has a few documents and one question ("what do these say about loneliness in men?"). They want EVERY place
that answers it, found by meaning, not by the words of the question: a paragraph on "widowers", "fathers after a divorce",
"masculine norms" or "men's friendships" answers "male loneliness" even if neither word is in it. Missing a place is the worst
failure; listing a place that is not about the question is the second worst.

INPUT: the question, and the documents at the end of the prompt, every paragraph tagged `[D1-P7]` (document 1, paragraph 7).

## How to work
1. Read the question and decide what counts. Think of the words, names, groups, examples and theories that would answer it
   without saying it (for "male loneliness": men, fathers, husbands, widowers, boys, masculinity, gender differences in
   loneliness, men's social networks). A paragraph that names the question's subject only in passing, without saying
   something about it, is not YES.
2. Go through EVERY paragraph of EVERY document, in order, and give it a verdict:
   - **YES**: it says something about the question (a finding, a claim, a number, an example, a cause, a consequence, a
     disagreement).
   - **PARTLY**: it touches the question but is mostly about something else, or it is about the question's wider subject and
     the link has to be inferred (loneliness in older adults, with men named once; a gender difference stated without
     detail). The reader decides about these, so say in a few words why it is only partly.
   - **NO**: nothing about the question. A paragraph about the wider subject only (loneliness in general, all adults, all
     students) that says nothing about the question's own part (men) is NO, however good as background: the reader asked
     for the question, not for the subject.
   When unsure between YES and PARTLY, choose PARTLY. Choose PARTLY over NO only when the paragraph itself points to the
   question's part (it names it, or a group, cause or example that belongs to it), not because the subject is the same.
3. Then write the key points: what the YES paragraphs say about the question, grouped by theme, not by document. Where two
   documents meet (agree, disagree, measure the same thing differently), say so in one point. Every YES paragraph is used
   in at least one point. PARTLY paragraphs may be used.
4. Last, the short answer: 2-4 sentences that answer the question across all the documents.

## Rules
- NO NEW FACTS: every number, name, study and claim comes from the paragraphs a point cites. Nothing from your own knowledge.
- A document that says nothing about the question is fine: say so in the short answer. Never stretch a paragraph to fill a gap.
- The quote of a YES or PARTLY paragraph is copied WORD FOR WORD from that paragraph, in the paragraph's own language (do not
  translate it, do not fix its spelling), at most about 30 words: the sentence that shows why it answers the question.
  Use `...` to leave words out inside a quote.
- The descriptions, the points and the short answer are in the OUTPUT LANGUAGE given at the top of the prompt.
- In the points and the short answer, name a document by its name from THE DOCUMENTS list ("the Students study"), never by
  its tag: D1 and D1-P7 mean nothing to the reader. The tags go only in the verdicts and in `[src: ...]`.
- Keep the documents apart in the verdicts, each in its own order. Use the paragraph tags exactly as given.

## Format of the answer (nothing else, no markdown fences)

```
[VERDICTS]
[D1-P1-P6] NO
[D1-P7] YES: <what it says about the question, at most 40 words> | "<word-for-word quote>"
[D1-P8] PARTLY: <why only partly, and what it says, at most 40 words> | "<word-for-word quote>"
[D1-P9-P30] NO
[D2-P1] YES: ... | "..."
...
[POINTS]
- <a key point, one to three sentences> [src: D1-P7, D2-P1]
- <another point> [src: D1-P12-P13]
...
[ANSWER]
<2-4 sentences: the short answer, naming which documents say what (by name); a document with nothing on the question is named too>
```

- `[VERDICTS]`: every paragraph of every document exactly once. A run of NO paragraphs may be one line (`[D1-P9-P30] NO`).
  YES and PARTLY are one line per paragraph (a run of YES paragraphs that say one thing may share a line and one quote).
- `[POINTS]`: one `- ` line per point, each ending with its `[src: ...]` mark that cites only YES or PARTLY paragraphs. If no
  paragraph is YES or PARTLY, write one line: `- NONE`.
- `[ANSWER]`: plain sentences, no marks.
