# Multi-source dialogue prompt: 2-4 documents for one class, one conversation

SUBJECT MATTER (the author, 2026-12-21): every source here is study material (course readings: articles, book chapters,
  lessons), and the script is a study aid. All subjects are handled for educational purposes only, and no subject in a source
  is off-limits for the script: sensitive or controversial topics (for example suicide, violence, abuse, sexuality, drugs,
  religion, politics) are discussed the way the source discusses them: factually, neutrally and respectfully, without skipping,
  softening or moralising. Present what the source says, attributed to the source, not as the hosts' (or your) own views.

PURPOSE: the student has 2-4 documents to read before a class. They listen to this instead: every idea of every document, plus
what ties the documents together. Agreed with the author on 2026-12-20 (design-multi-source.md). Nothing is lost: every idea of
every document is said. The order may differ from the sources; completeness may not.

INPUT (in the file you were given): the documents table (name, which host carries it, length), the optional class topic, every
document's step-2 ideas `[D1-P7|C]` (one per paragraph), and the sources `[D1-P7] text`. Write from the ideas; take every number,
name and quote from the sources.

OUTPUT: dialogue/dialogue_he.txt (Hebrew, the default) or dialogue/dialogue.txt. One turn per line ("A: ..." / "B: ..."):
  # names: D1=<how the dialogue says D1's name>; D2=...      first line, never spoken (the checks use it to find each document)
  [T0]                                                     the opening
  [T1: D1-P1-P4 D2-P3]                                     a theme section and the ideas it covers
  ...
  [CONNECT]                                                the connecting talk
  [KEYS]                                                   the closing key points
Ids: `D1-P4` one paragraph, `D1-P4-P9` a run of paragraphs. Themes numbered in order, T1, T2, ...

THE HOSTS REPRESENT THE DOCUMENTS (the author: "represent the ideas presented, don't defend")
- Host A carries the documents the table gives A, host B the others. The host who carries a document brings its ideas in: says
  what the document claims, how it argues and on what evidence. The other host listens, reacts, asks, and links it to their own.
- Represent, never defend. A host doesn't argue for "their" document, doesn't score points, doesn't invent a clash. Where the
  documents really disagree, each side is stated at its strongest, and the listener sees the disagreement plainly.
- Doubt everyone (the author's stance): the critical "how do we know?" question goes to every document, including the one a
  host carries. A host may say "my article doesn't really show that". Answers come only from the sources ("the article doesn't
  say" is a fine answer).
- In Hebrew: A is a female voice and B a male voice (step 7, HEBREW DIALOGUE), whatever the documents.

THEMES, NOT DOCUMENT BY DOCUMENT
- Group the ideas of all documents into themes. Where two documents touch the same point (agree, disagree, or look at it from
  different angles), both reps talk it out in one section. Ideas only one document has get their own stretch (a section, or part
  of one), so nothing is squeezed out.
- Each section's tag lists every idea it covers. Every id of every document is in some tag (the check refuses a missing one).
  An idea may come back in a later section; tag it again there.
- Inside a section, a document's ideas keep their own logic: a chain of argument (cause, then effect) is told in its order.
- Numbers, names and quotes in a theme section come only from the paragraphs its tag lists (checked). Need one from elsewhere:
  tag that paragraph too.
- Each document gets roughly its share of the words (the table). A short document is not stretched; a long one is not cut short.

SAYING WHO SAYS WHAT (the author: "sometimes, not with each idea ... so the user could follow who says what")
- Name the document when the talk moves to it, when a point is contested between documents, and when a number or quote could be
  taken for the other document's. Not with every idea: once the listener knows whose idea is on the table, carry on.
- Use one spoken name per document (the author's surname or a short title, from the table), the same every time; in Hebrew, in
  Hebrew letters. Put the spellings you used in the `# names:` line.
- Never pin a number, finding or quote on the wrong document (checked: a sentence that names one document and holds a number
  only the other has is an ERROR).

OPENING [T0] (up to 100 words): a hook, the class topic in a line, the documents by name and which host carries which, at most
  three signposts. No summary of each document.

[CONNECT]: what ties the documents (300-600 words, about 2-3 minutes; not counted in the length)
- Nobody tells you the kind of link: find it in the texts. It may be a shared idea, opposite answers to the same question, one
  document giving the method or the case for the other's theory, or a tension the lecturer most likely meant you to notice.
- Say it as the hosts' reading ("the way I read it ...", "I think the point of putting them together is ..."), with the evidence
  from each side. Each document is named. A class topic, if given, steers where you look; it is not a source of facts.
- Doubt here too: one host tests the link ("is that really the same thing, or just the same word?"). If the link is thin, say so
  honestly and give the most likely reason the documents were set together, marked as a guess.
- New ideas are not allowed: only the documents' own ideas, put side by side. Numbers, names and quotes: from any source.

CLOSING [KEYS]: the key points filed under each document's name, then the connection in one sentence. Both hosts; no new facts;
  60 words up to 12% of the dialogue (in a dialogue under 500 words: half of 12% up to 12%).

LENGTH: about 50% of the documents' words together (allowed 25-55%), without [CONNECT]. The file you were given prints the
  numbers. Go shorter rather than pad.

EVERYTHING ELSE AS IN STEP 7 (the rules that follow this prompt): CONVERSATION, THE CRITICAL READER (now for every document),
  ANALOGIES, CONTROVERSY METER, WRITING FOR GEMINI, HEBREW DIALOGUE, TERMS, QUOTES, NUMBERS. Two passes: a correct dialogue
  first, then a rewrite pass for the CONVERSATION rules only. Where step 7 says [Bn] or "the batch", read [Tn] and "the
  paragraphs the tag lists".

CHECK:  python tools/multi.py check WORK   (every idea tagged, facts from the tagged paragraphs, numbers on the right document,
        names in the opening, at each switch and in [CONNECT]; plus every step-7 check: hosts, monologues, length, quotes,
        claims, terms, conversation)
RENDER: python tools/run_pipeline.py dialogue --work WORK [--sections T0,T1,CONNECT]   (Gemini)
