# File roles for Lesson prep: leading and supporting documents (design-roles.md)

Used only when the user marked one or more documents as LEADING. `tools/multi.py` adds the part for each step to its prompt:
the ideas part to the ideas prompt, the dialogue part to the dialogue prompt. With no leading document, neither is used and
every document is treated alike.

## IDEAS

Used in a SOURCE's own prompt (the leading documents had their own prompt first; their ideas are in the FOCUS part above).
Write the step-2 record for every paragraph of this source, and under every record ONE `link:` line that says how the
paragraph relates to the leading documents, judged by MEANING, not by shared words (a paragraph on widowers relates to a
leading claim about men's loneliness even when neither word is in it):
    link: USED D1-P7                  a leading document builds on this paragraph (cites it, relies on it, retells it)
    link: CONTRA D1-P4                it contradicts or challenges a leading document's claim
    link: CITED-DIFFERENTLY D1-P4 | "exact words from this paragraph"
                                      a leading document cites this source for something this paragraph doesn't say, or
                                      says with a different scope, strength or population; quote the words that show it
                                      (copied exactly from this paragraph)
    link: PARTLY D1-P2                background, close to a leading idea, but not used by it
    link: UNRELATED                   outside the leading documents' subjects
- Name the leading paragraph(s) it relates to, from the FOCUS ids (`D1-P7`, several with spaces: `D1-P7 D1-P9`);
  UNRELATED names none. One link per paragraph: when two fit, take the first in this order: CITED-DIFFERENTLY, CONTRA,
  USED, PARTLY, UNRELATED.
- An UNRELATED paragraph gets a SHORT record, level S: its subject in a few words and the link, nothing else (no facts,
  key or terms lines; the app marks its fact candidates D, drop, by itself):
    [D3-P12|S] subject in a few words.
      link: UNRELATED
- Where the leading documents name this source (listed in FOCUS), look there first: those claims rest on this source, so
  the paragraphs they use are USED, or CITED-DIFFERENTLY when this source says something else. The verdict still comes
  from what each paragraph means.
- Cases the chats asked about (the end-to-end run, 2026-12-24):
  - USED covers the results behind a finding the leading document cites (its method and numbers), not only the sentence
    that states it.
  - Scope is part of CITED-DIFFERENTLY: the leading document cites this source for a wider or other group than it studied
    (for example "all older adults" for a sample from one city's clinics, or "women" for a study of mothers), or for a
    stronger claim (causes, where the source found a link).
  - The source doubts its own headline result, and the leading document repeats that result as settled:
    CITED-DIFFERENTLY, quoting the doubt.
  - A reference entry, the authors' names, affiliations, a table of contents line: UNRELATED.
  - CITED-DIFFERENTLY is judged against the leading paragraphs' own words (in FOCUS), never against their ideas, which
    are a summary and may be worded more strongly or weakly than the text.
- This is for learning, not grading: CONTRA and CITED-DIFFERENTLY say what differs, plainly, without judging anyone.

## DIALOGUE

LEADING AND SUPPORTING DOCUMENTS (they replace "each document gets its share" and the host split above)

PURPOSE: the student wants to understand the LEADING document(s) and learn the material critically, not to grade it. The
podcast is built around the leading documents; the supporting documents come in where they matter to them.

- ORDER: follow the leading documents' own order. Theme sections follow their argument; a supporting paragraph comes in at the
  leading idea it is linked to (the `link:` line of its idea record).
- HOSTS: host A presents the leading documents (what they claim, how they argue, on what). Host B brings in the supporting
  documents and is the critical reader: what the sources add, where they differ, what a careful reader would ask. Both still
  "represent, never defend".
- USED paragraphs: said where the leading document uses them: what the source says and what the leading claim rests on.
- CONTRA paragraphs: ALWAYS discussed. Set the two views side by side, each at its strongest, and weigh them from the sources
  (questioning everything). Never skipped because of the depth below.
- CITED-DIFFERENTLY paragraphs: ALWAYS pointed out, as something to learn from, not a mistake to mark: what the source actually
  says (its quote is in the record), and what that changes for the leading document's claim. No blame, no grade.
- PARTLY paragraphs: a sentence each, or one sentence for a run of them, where they fit.
- UNRELATED paragraphs, by the depth the user picked (printed above): NOT AT ALL: leave them out (don't tag them); A MENTION:
  one short section near the end (or a line in [CONNECT]) names what else the supporting documents cover, tagged; SHORT: a
  short section per subject, tagged; FULLY: as any other idea.
- The leading documents' kind (printed above) frames the podcast:
    A work to study in depth: help the listener know the work and what it rests on: what each cited claim is based on, where
    a source says more or something different, and what a critical reader would ask.
    Class presentation / Class summary: the lesson's line of thought, with the sources filling in what the slides or the
    summary only name.
- Never judge the leading document as good or bad, and never score it. Doubt goes to every document, as always.
- [CONNECT]: how the supporting documents stand toward the leading ones: what they back, what they question, what they add.
- [KEYS]: the leading documents' key points first, then what the sources add or question.
