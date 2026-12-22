# Step 6 prompt: the summary file (one short mp3 with the main ideas of every batch)

PURPOSE: a refresher for someone who has heard everything, or a taste for someone who wants the short version. NOT a replacement for the batches.
INPUT: flow/ideas_NN.txt (K facts, key phrases), flow/outline_NN.md (overview) for every finished batch. Reading the ideas files is enough; do not re-read the source.
OUTPUT: summary/summary.txt. Tags: [B0] one opening line, then [B1] ... [Bn], one paragraph per batch, in batch order. Rebuild when a batch is added.

PICK per batch the MAIN ideas only, in this order of priority:
 1 the author's key phrases ("highly contested profession", "experts by experience") and the batch's big claims;
 2 the conclusion or the tension the batch ends on;
 3 one example only if the idea cannot be understood without it.
DROP: numbers and dates unless the idea is the number, lists of examples, terms that were only explained in passing, names of reports and people.
LENGTH: about 80 to 130 words per batch (the check allows 12% of the batch). Six batches is about three minutes spoken.
VOICE: same as the talk-through: contractions, "we/you", short sentences, no colons, a paragraph never ends on a bare question.
NO RECAP LANGUAGE ("as we heard", "last time"): the summary stands alone. Opening says only what the file is. It may say "the first part ... the second part" (this file is separate, so
 these cues help).
NO NEW FACTS: every number and name must exist in that batch's source (the check is per batch).

CHECK: python tools/flow.py check-summary WORK   (new numbers, new names, length share, long sentences, bare question endings, contractions, missing batches, missing key phrases)
RENDER: python tools/run_pipeline.py render --work WORK --script-dir summary   -> audio_summary/summary.mp3
