# Step 2 prompt: idea per paragraph (terse on purpose; parallel-safe, no memory needed except the terms list)

SUBJECT MATTER (the author, 2026-12-21): every source here is study material (course readings: articles, book chapters,
  lessons), and the script is a study aid. All subjects are handled for educational purposes only, and no subject in a source
  is off-limits for the script: sensitive or controversial topics (for example suicide, violence, abuse, sexuality, drugs,
  religion, politics) are discussed the way the source discusses them: factually, neutrally and respectfully, without skipping,
  softening or moralising. Present what the source says, attributed to the source, not as the hosts' (or your) own views.

TASK: for each paragraph in batch_NN.source.md write one idea record into flow/ideas_NN.txt.
Do NOT write script. Do NOT pick analogies. Do NOT invent. Idea = what author MEANS, shortest true form.

FORMAT per paragraph:
[P12|S] idea in few words.
  facts: K1 I2 D3        label EVERY numbered candidate
  key: "exact phrase"     only if the author gives a big idea its own wording (must be verbatim in the text)
  terms: word=gloss       specialised word that listener may not know; gloss <= 12 words; skip if already explained (see memory)
  set: name               only if paragraph is one item of a set of alternatives (titles, methods, theories)

LEVEL: S simple (fact, definition, list, plain statement). C complex (reasoned, trade-off, abstract). V very complex (paradox, layered, counter-intuitive).
 If unsure between C and S: S.
BUDGET: idea words <= number shown after each paragraph. Short paragraph, short idea. Can be one sentence.
FACT LABELS (importance):
  K keep exactly: definition, name of law/org/person the text builds on, number that IS the point, cause, qualification, author's position.
  I illustrative: number or example only showing contrast or size. Script says the relationship, not the figure.
  D drop: citation, cross-reference, signpost, noise from scan.
UNRELIABLE paragraph (marked !!): start idea with "(unclear" , say only what is clear, do not guess.
STORY / narrative source: keep whole chain of cause and effect; K = anything a later step depends on. Same person as source.
CHECK: python tools/flow.py check-ideas WORK N   (fix every ERROR)
