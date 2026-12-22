# Step 3 prompt: rebuild the batch as an ordered outline (sees ALL ideas of the batch + memory)

TASK: read flow/ideas_NN.txt and flow/memory_after_(NN-1).md. Write flow/outline_NN.md.

FORMAT:
overview: 1-2 spoken sentences, what this batch is about. Becomes the spoken intro. Plain words, max 45.
P12 | NEW | link: short connector to next idea (a few words, says WHY next idea follows)
P13 | BUILDS-ON P12 | link: ...     same idea as P12 plus extra: say only the extra, with a reminder short enough for a listener
P14 | RESTATES P3 | link: ...      nothing new: drop it or one-clause echo
frame NAME: P4 P5 P6 | note: what is compared, e.g. pros / cons / conclusion per item   (ids in order they will be told)

RULES:
- Keep author's order. Only exception: a frame, when several paragraphs discuss alternatives to ONE thing (the many titles for a person). Frame
  uses ONLY what the text says about each alternative. If text gives no pro, show no pro. Never fill gaps.
- Every idea of the batch exactly once.
- BUILDS-ON / RESTATES must point to EARLIER paragraph (this batch or memory) that really overlaps.
- Reminder distance: same batch = few words. Older batch = one clause.
- Analogy plan: for each C and V idea say reuse (name from memory) or new (name). Prefer reuse. Simple ideas get none.
- Terms: listed in ideas, explained once at first appearance.
CHECK: python tools/flow.py check-outline WORK N
