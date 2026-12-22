# Listening notes

What the author heard in each round of test podcasts, and the rule or code that came out of it. This is the public version: the
sources are not named, and work folders are written as `<work>/`. Each lesson is still here.

## Round 1: a textbook sample, first listen (2026-11-21)
The text itself was right ("exactly what I want"); how it is narrated was the next focus.

| # | Note | Where it went | Status |
|---|---|---|---|
| 1 | **Register.** A professional or uncommon word gets a few words of explanation at its first appearance, once only. | Writer's rule; step 2 flags terms; code checks that nothing is explained twice | `skills/audio-teacher-card.md`; `flow.py check-terms` lists rare words never explained (info) |
| 2 | **Key phrases.** Using the source's exact phrase when a big idea comes up works well. | Step 2 labels each idea's key phrase; code checks it is spoken verbatim | `check-talk` per paragraph, `flow.py check-keys` per chapter |
| 3 | **Tone.** A flat narrator is hard to listen to over time. | A separate narration stage after the text is settled | Led to the voice work (rounds 5, 6, 9, 10) |
| 4 | **Umbrella framing.** When a passage lists many alternatives to one thing, frame them under one umbrella: pros, cons and a conclusion for each. | Step 3 (it sees every idea, so it can group scattered ones) | Recorded in `design-ideas-compressor.md` |

### Umbrella framing: the limits
It is the riskiest feature, because it reorganises the source, so:
- **Facts only from the text.** A pro or con must be something the source says about that item. If it gives only a con, the frame shows only a con.
- **Scattered pieces.** Items that come back later in the source extend the frame when they appear (through the memory).
- **Order.** The one place where the source's order is deliberately changed. It is made explicit in the outline, and every paragraph is still covered once.
- **When it applies.** Several paragraphs discussing alternatives to one thing (names, methods, theories); step 2 tags them "one of a set: [set name]".

An invented example, the names a library uses for the people it serves:
| Name | Pros (per the text) | Cons (per the text) | Conclusion |
|---|---|---|---|
| patron | traditional, polite | sounds formal and old | still used in older branches |
| member | suggests belonging | implies a fee | used where cards are paid |
| customer | fits the service idea | makes reading sound like shopping | rejected by the staff |
| user | simple | cold, technical | the text's own choice for the website |

### Narration ideas from this round
- Punctuation and sentence rhythm shape delivery: short and long sentences alternating, questions, a deliberate pause between ideas.
- Per-paragraph rendering: each paragraph with its own speed and pauses.
- Voices: test what feels natural over 30 minutes, not 30 seconds.
- Test method: the same 3 minutes in each variant, heard blind.

## Round 2: a first-person narrative (2026-11-21)
A personal story, translated, retold at 0.76x of its length (6.5 min).
- **Very precise:** no detail missing, nothing misunderstood, even through the translation.
- **Almost too full:** in a story each part follows from the one before, so little can be dropped. A story tests faithfulness, translation
  and flow well, and compression poorly (realistic target 0.6-0.7x). Textbook passages are the better compression test.
- **Rule:** the script keeps the same person as the source (first-person source, first person; a textbook, third person about its author).
- **Rule:** the text type decides the mode (study / retelling / summary); see `design-ideas-compressor.md`.
- A one-line spoken opener that says where the story goes works well.

## Round 3: the new flow, first batch (2026-11-21)
Part of what made it hard to listen to was **cold language**. Measured per 100 words:
| | the cold batch | a warm script | the book |
|---|---|---|---|
| contractions | 0.3 | 1.7 | 0.0 |
| stiff forms ("does not", "is not") | 0.7 | 0.0 | 0.7 |
| colons and semicolons | 0.9 | 0.6 | 0.8 |
| talking to the listener (we, let's, questions) | 0.7 | 0.6 | 1.1 |

Causes: the script kept the book's register; compression removed connecting words but kept the vocabulary; nobody spoke to the
listener; and every check pulled towards the book while nothing rewarded sounding natural. Radio-writing advice: write the way you'd
say it, smaller words, short sentences, no colons or parentheses, read it aloud.
Fix: voice rules in `skills/flow-step4-script.md`; `tools/lint_script.py --voice` enforces contractions at least 1.0, stiff forms at most
0.3, colons and semicolons at most 0.4, talking to the listener at least 1.0 per 100 words.
Measured and NOT enforced: long and uncommon words (a topic's own words are long and rare, so they don't separate cold from warm) and
passive phrases ("is often called" is normal speech). Printed for information only.

## Round 4: the talk-through (2026-11-21)
- A warm script was more human, but not yet a conversation. Questions left at the end of a paragraph confused the listener ("I had to look
  at the file"). -> step 5, the talk-through (one host, up to 1.5x the length). Rule: a question is never left unanswered.
- An abstract analogy (a street of hat shops) didn't land. -> easy-analogy rules and the tie-back check.
- The talk-through: "the improvement is massive"; the text could be followed without the file. The voice was still robotic.
- A short overview at the start of each batch helps focus. A recap linking to the previous batch was rejected: the batches are heard as one
  file, so a recap stops the flow. Linking is by callbacks and transitions inside the text.
- Wanted: a short summary file with only the main ideas of every batch. -> step 6.

## Round 5: the two-host dialogue (2026-11-21)
Asked for as "two narrators talking back and forth about the text, more informative than the summary, 15-20 minutes". -> step 7.
Reaction: the format works well; the voices still sound robotic and not fluent between turns.
- **Keep:** two hosts who both know the material, alternating leads, short turns, analogies reused by name, nothing invented.
- **Improve:** the voices. The script passed every check, so this is narration, not text.

## Round 6: tone, not pauses (2026-11-21)
"The problem isn't with the pauses, it's with the tone of their voice." Pause tuning was dropped; the work went into the voice itself
(`research.md`, "Voice tone, round 2"). A blind audition followed: the same passage in several voices and engines, with a key file opened
only after choosing.

## Round 9: a dialogue and the host audition (2026-11-26)
- **Messy intro:** too long and too detailed, "I forget all the steps by the time the intro is over". Rule: a hook, a one-line promise, at
  most three signposts; each section opens with its own short signpost.
- **Analogy that missed:** playing guitar for love versus for a graded exam, to explain intrinsic versus extrinsic motivation; the link
  to grades didn't come through. Wanted: day-to-day experiences and simple goals (for example, two people learning to code, one out of
  curiosity, one for a better start at university).
- **Analogy background:** an optional profile of the listener (interests, past jobs) so analogies come from their own world.
  Template: `listener-profile-template.md`; a filled copy stays out of the repo.
- **Voices:** none of the six host pairs was good ("terrible and flat"). -> `intonation-task.md`, `research.md` round 3.
- **Focus:** the dialogue only ("it has the best potential").

## Round 10: four engines, heard blind (2026-11-27)
The same humanized passage (35 turns) in four engines:
| Sample | Engine | Note |
|---|---|---|
| 1 | Kokoro, af_heart + am_fenrir | female fine, male bad |
| 2 | Fish S2 Pro Q8, turn by turn, cloned from DailyTalk | both very flat |
| 3 | MOSS-TTSD, one pass, cloned from DailyTalk | male intonation OK but not fitting, female very flat |
| 4 | Qwen3-TTS CustomVoice, Vivian (A) + Ryan (B) | female great; male a bit confusing; the most promising |

- **Decision:** continue with Qwen3-TTS (second fastest, about 2x slower than real time on an integrated GPU).
- **What confused in the male voice:** the rhythm (Ryan speaks at 115-143 wpm with uneven turns) and the text: host B asked a question in
  10 of 17 turns, so it played as an interview. The conversation checks counted why/how questions, not who asks. -> fixed in round 11.

### Round 10, second listen
- **Male audition:** best was Aiden with the note "relaxed and curious, chatting with a friend" (159 wpm).
  **The target for all tuning:** calm and easy to listen to for hours, alive but never over-acted, never flat.
- **Female:** Vivian needed her own audition with intonation in mind (clips up to 1 min, many options).
- **Volume:** the hosts must be about equally loud. Measured: Vivian -19.9 dB, Aiden -17.7, Ryan -21.8, single turns from -24.1 to -16.6,
  so jumps between turns (up to 7 dB) were bigger than the gap between hosts. Fix: match the loudness of every turn when joining.
- **Order of work:** short tuning rounds first (clips up to 3 min), long files only after.
- **Breaks:** "too long, find the middle". Measured about 0.47 s between turns (natural turn-taking is about 0.2 s) and inner pauses up to
  0.8 s. Fix: 0.03 s of edge silence plus a 0.25 s gap (about 0.3 s), 0.7 s between sections, and the part of a pause beyond 0.3 s halved.
  In `render_dialogue.py --engine qwen` (`--gap`, `--section-gap`, `--pause-from`, `--pause-keep`).
- **Text:** test passages should look like real material, without question volleys. -> check-dialogue question warnings and the skill's
  question rules.
