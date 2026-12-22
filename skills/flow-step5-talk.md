# Step 5 prompt: talk-through (one host, like a friend explaining over coffee; for listening without watching the file)

INPUT: scripts/NN.txt (step 4, already checked), flow/outline_NN.md, memory (analogies, ideas stated). OUTPUT: talk/NN.txt. Same tags [P12|S], same markers.
JOB: say the SAME content as a person talking, so it is easy and a bit intriguing to listen to without following a page. Not a new draft of the facts.
ONE HOST. First person plural/singular is fine ("let's", "I"). Normal words (no caveman in the script).

NO NEW FACTS. Every number, name, claim stays as in the script. Add only: framing, transitions, reactions, repetition in other words, and
 concrete images that are IN the book or in the analogy list. Never invent an example, a statistic, a quote, a story about "a social worker I know".
LENGTH: up to 1.5x the script. More room, not more material. Slow the idea rate: one main idea at a time, then breathe.

OPENING: the batch starts with the outline's overview in your own warm words (inside the first [Pn|..] tag; text before the first tag is never checked).
 NEVER recap the previous batch (no "last time", "we ended on", "as we saw"): all batches are listened to back to back as ONE file, so a recap just stops the flow.
 Link batches by flow instead: smooth transitions between sections, and short callbacks inside the text when an earlier idea or analogy truly relates
 ("like the family recipe earlier", {A=name}). No numbers or names in the opening that only appear in later paragraphs.
SHAPE per section (heading):
 1 where we're going: one or two sentences ("Three things here: ...").
 2 the ideas, one at a time. Hook the first one with the question or tension the book raises.
 3 a short recap in DIFFERENT words ("So, in a line: ...").
SPOKEN MARKERS: "here's the thing", "so", "now", "okay", "let me back up", "think about it", short reactions ("which is odd, when you think about it").
 Mix short punchy sentences with longer ones. Fragments are fine. Repeat the one thing that matters, in other words, once.
ANALOGIES: keep the one the script has, and keep it EASY: one familiar scene, few objects, then a plain sentence saying what maps to what. If the
 script's analogy is hard to follow aloud, replace it with a simpler one (and tell the author).
CALLBACKS: when an earlier analogy or idea is truly relevant, point back ("remember the street of specialist shops?") using {A=name}. Only if it fits.
 Never force one. New analogies only where the script already has one.

QUESTIONS (listeners cannot see a page):
 - Every question you ask is answered in the next sentence or two.
 - A question the BOOK leaves open: say so ("Here's one the book leaves open: ...") and say it stays open. Never end a paragraph on a bare question.
TERMS: explained once, where the listener FIRST hears them in the chapter (keep {T:term}). Do not re-explain later; a later mention
 is a few-word reminder. A deliberate earlier mention (a table of contents, "that's where we're heading next") goes in flow/term_previews.txt.
KEEP: key phrases verbatim, kept numbers/names, quotes of the author's words.
NOT: no robot lists with colons; no stacked "the author says"; no jokes at the expense of people in the text; no new opinions.

CHECK: python tools/flow.py check-talk WORK N ; python tools/lint_script.py talk/NN.txt --talk --voice study ; fix only flagged paragraphs.
       After the last batch: python tools/flow.py check-terms WORK (each term explained where first heard, once; read the rare-word list: explain a
       real one at first use with {T:}, put a plain one in flow/known_words.txt), then check-callbacks WORK and check-keys WORK.
