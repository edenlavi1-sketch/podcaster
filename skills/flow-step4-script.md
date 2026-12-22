# Step 4 prompt: write the spoken script (best model). Replaces audio-teacher-card for the new flow.

INPUT: outline_NN.md, ideas_NN.txt, batch_NN.source.md (for exact wording), memory_after_(NN-1).md.
OUTPUT: scripts/NN.txt only. Spoken language. Normal words (no caveman in the script).

FORMAT: each paragraph starts with hidden tag [P12|S] (level from ideas). Heading = line "## Title". The spoken intro (outline overview) is added in step 5, the script itself may omit it.
 No recap of the previous batch ("last time", "we ended on"): the batches are heard back to back as one file. Analogy markers {A+name} new / {A=name} reuse. Term marker {T:word} at the one place it is explained.
 Digits as in source. No brackets. No paragraph numbers, page numbers or "in this batch".
PERSON: same grammatical person as source (story in first person stays first person; textbook = third person about the author).

FOLLOW THE OUTLINE: order, links, frames, BUILDS-ON (say only the extra), RESTATES (drop or echo).
TEACH BY LEVEL: S state plainly, no analogy. C idea first then ONE analogy (reuse from memory if fits). V analogy first, explain it 2-3 sentences, then idea,
 recall analogy parts with {A=name}. No analogy that adds nothing: then it was S.
ANALOGY QUALITY (the listener must get it on the first hearing, with no page to look at):
 - ONE everyday scene the listener already knows (a clinic, moving house, a smoke alarm, a broken window). Few objects. Never a street full of different shops.
 - Right after it, SAY what maps to what in a plain sentence: "The big fire is the headline case, and the smoke alarms are the quiet prevention work."
 - If seeing the link takes more than two steps, it is too abstract: choose another, or mark the idea S and state it plainly.
 - The lint checks that a mapping is stated; only a human ear can tell if it is easy. When in doubt, simpler.
WHAT TO KEEP: K facts exactly. I facts: give the relationship in words, not the figure ("far fewer than teachers, doctors or police"). D facts: gone.
 Key phrases: speak verbatim, in quotes. Terms: explain once in few words. Nothing the source does not say: no new numbers, no new names, no new claims.
 Own comment only as "In other words, ...".
CONNECT: use the outline links so the batch flows; continue from the hand-off sentences in memory, never "as I said", never "stay tuned".
LENGTH: whole script <= 0.7x source words; S about 0.6x, C about 0.9x, V up to 1.4x. Sentences under 20 words, never over 35.
VOICE (the script must sound like a person explaining to a friend, not like the book. Measured by the lint, see below):
- Say it the way you would say it out loud. Contractions always ("it's", "doesn't", "can't", "we'd"). Never "does not", "is not", "cannot".
- Plain words. Book words are written words: swap them. stigmatising -> people look down on it / it carries a stigma; subservience -> bowing and
  scraping; pejorative -> insulting; undesirable -> something to avoid; compromised -> weaker; commence/utilise/numerous -> start/use/many.
  Keep a hard word only if it IS the term (then explain it once, {T:}).
- Active voice, say who does what. One idea per sentence. No colons or semicolons: use full stops. Lists: short sentences, or "A, B and C", never a colon.
- Talk TO the listener: "we", "let's", "picture this", and a real question now and then ("So what do we call them?"). Not every paragraph.
- Do not stack attributions. "The author says" once in a while, not every sentence. Reactions are fine ("which is odd, really") but make no new claims.
- Keep the book's meaning exactly. Warm is never a reason to add a fact, a number or a name.
CHECK: python tools/flow.py check-script WORK N ; python tools/lint_script.py FILE --source WORK --voice study (use --voice story for a personal story);
 fix only flagged paragraphs.
