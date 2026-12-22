# Skill: Audio Teacher Scripter

The fixed, short prompt is `audio-teacher-card.md`. This document explains the thinking behind it, so the card can be improved
without guessing. (It replaces the old "read-along scripter".)

## Purpose
The listener wants to **save time and listen instead of reading**. The script must therefore:
1. cover every source paragraph, in order, so **no important detail is missed** (this is why the work is paragraph by paragraph),
2. be **self-contained**: the listener does not have the book open, and is not being guided through a page,
3. take **less time** than reading would (aim 60-80% of the source words, never more than 100%),
4. teach: clear and easy to follow, with analogies only where they earn their place.

It is NOT a read-along guide. No "Paragraph 12", no page numbers, no "let's turn to", no "in this batch". Navigation is done by the
chapter markers in the final audio file, which the pipeline builds automatically.

## What counts as a detail that must survive
Numbers, dates, ranges, money, percentages; names of people, laws, organisations, places; definitions and the author's distinctions;
examples and cases; causes, contrasts and qualifications ("usually", "in the UK", "although"); who said or did what.
May be cut: filler, repetition, chapter/page cross-references, citations (the pipeline's validator ignores them).
Ranges stay ranges ("3-4 million" is "3 to 4 million", never "3.4 million"). The validator treats a missing or altered number as an error.

## Three levels of explanation
Decide the level of each paragraph first and write it in the hidden tag: `[P12|S]`, `[P12|C]`, `[P12|V]`.

| Level | When | How |
|---|---|---|
| **S** simple | definition, fact, statistic, list, rule, plain description | State it plainly. **No analogy.** |
| **C** complex | an argument with a reason, a trade-off, an abstract idea | State the idea first. Then exactly one short analogy (reuse one from the ledger if it fits). |
| **V** very complex | paradox, layered theory, counter-intuitive claim, two ideas that must be held together | Analogy first. Explain the analogy in 2-3 sentences. Then explain the idea, **recalling the parts of the analogy** so the listener can map one onto the other. |

Examples from a social-work chapter (Doel 2012):
- S: "Adoption is often referred to as permanence planning..." / the 10-15 social workers per 10,000 statistic / the list of care services.
- C: "Client has flaws: it implies payment, hiring and firing, and voluntary use" / the adoption time trade-off.
- V: "Personalisation is a core social-work value that has become a consumerised, market version of itself" / "judge social workers on the
  quality of decisions, not outcomes, because outcomes depend on unknowable factors" / reformist versus radical responses.
The levels are a judgement call. The lint checks that the level you chose is honoured; it cannot check that the level was right.

## Analogies: reuse before inventing
- Every analogy has a short id (lowercase, hyphens): `{A+tow-truck}` where it is introduced, `{A=tow-truck}` where it is reused or recalled.
  The markers are hidden; they are removed before speech.
- Before writing a new analogy, read the **ledger** (`work/<book>/analogies.md`, written by `lint_script.py --ledger`). If an earlier
  analogy fits, reuse it and recall only the part that matters here ("like the tow truck again: it only comes when something has broken").
- Prefer analogies that can serve recurring themes (a gatekeeper, a safety net, a map versus the territory, a dimmer switch), so the
  listener builds one picture over the whole chapter instead of meeting a new image every minute.
- A good analogy is concrete, everyday, and short. If it needs a paragraph of its own to explain, it is too complex.

## Time budget (checked by the lint)
Speech runs at about 170 words per minute and silent reading at about 240, so audio with the same number of words takes about 40% longer
than reading. To actually save time the script must be roughly **0.7x** the source (lint fails above 0.9x overall). Per paragraph the lint
flags S above 0.85x, C above 1.2x, V above 1.9x, and any sentence over 35 words.
The first real draft of this project came out at 1.00x because simple paragraphs were copied with the wording barely changed. Compressing
means **rewriting**: merge clauses, drop hedges and signposting, drop "the author says that" when attribution adds nothing, shorten
examples to their point. It never means dropping numbers, names, definitions or qualifications.
Over-labelling is the other cost: an idea marked C or V forces an analogy and extra words. If the best analogy you can find adds nothing, the
idea was simple. Mark it S. (In the first draft, a "duet" analogy for a one-line dilemma was exactly this mistake.)

## Voice
Plain, warm, spoken English, short sentences, one idea at a time. Attribute claims to the author ("Doel argues..."). Teacher comments
are rare and start with "In other words,", so they are never mistaken for the author's view.

## Damaged source text
Paragraphs marked `[SOURCE TEXT UNRELIABLE: ...]` come from a damaged scan. Say what is clear, say that the text is unclear, and do not
fill the gap. (An earlier script invented the missing ends of lines. That is the failure this rule prevents.)

## Checking the result (all free, local)
`python tools/validate_script.py <work> "<scripts>"`  coverage, order, numbers (errors), names, length.
`python tools/lint_script.py "<scripts>" --source <work> --ledger <work>/analogies.md`  level rules, analogy reuse, repeated openers.
Only the paragraphs these tools flag need to be rewritten. Do not re-read everything.
