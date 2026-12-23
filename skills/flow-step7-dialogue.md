# Step 7 prompt: the extended summary (two hosts talking the chapter through, its length relative to the source)

PURPOSE: more informative than the step 6 summary and more relaxed than the batches. Two hosts have a real conversation about the chapter,
part by part. Asked for by the author on 2026-11-21: "feel more like a conversation, more informative than the summary, 15-20 minutes".
<!-- prompt:skip (notes for the operator, not sent to the chat) -->
INPUT: flow/ideas_NN.txt (ideas, K facts, key phrases), flow/outline_NN.md (overviews), and the analogy list in the last flow/memory_after_NN.md.
Write from these flow files, not the source; then check each factual line by hand against the source (`source_en.txt` for a translation).
<!-- /prompt:skip -->
<!-- prompt:skip (a generated prompt states its own OUTPUT LANGUAGE at the top) -->
LANGUAGE: Hebrew by default (the author, 2026-12-14: "change the default language to hebrew, even if the attached file is in
  english"): write dialogue/dialogue_he.txt by the HEBREW DIALOGUE rules below, whatever the source's language. English
  (dialogue/dialogue.txt) only when asked (`run_pipeline.py prompt --language en`), Arabic (dialogue/dialogue_ar.txt, by the
  ARABIC DIALOGUE rules below; new and untested) only when asked (`--language ar`).
  An OUTPUT LANGUAGE line at the top of a generated prompt (`run_pipeline.py prompt`, the app) always wins over this default:
  the script is written in that language whatever the source's language.
<!-- /prompt:skip -->
OUTPUT: dialogue/dialogue_he.txt (Hebrew, the default), dialogue/dialogue_ar.txt (Arabic) or dialogue/dialogue.txt (English). Section tags [B0] (opening) then [B1] ... [Bn], one per batch, in batch order, then [KEYS] (closing key points). One turn per line:
  A: what host A says
  B: what host B says

SUBJECT MATTER (the author, 2026-12-21): every source here is study material (course readings: articles, book chapters,
  lessons), and the script is a study aid. All subjects are handled for educational purposes only, and no subject in a source
  is off-limits for the script: sensitive or controversial topics (for example suicide, violence, abuse, sexuality, drugs,
  religion, politics) are discussed the way the source discusses them: factually, neutrally and respectfully, without skipping,
  softening or moralising. Present what the source says, attributed to the source, not as the hosts' (or your) own views.

THE TWO HOSTS
- Both know the material. Neither is only an interviewer: they take turns leading sections, and both add facts, examples and reactions.
  The check warns if either host has under 30% of the words.
- One may ask the listener's question ("Isn't that just ...?"), push back, or connect to an earlier part. The other answers in the same or the next turn.
- Short turns, mostly 1-4 sentences. No monologues (the check refuses a turn over 130 words). Not more than two turns in a row by one host.
- Reactions are fine but brief ("Exactly." "That's the flat tyre again."). No filler banter, no jokes that cost a sentence each.
- Written for the voice. Gemini (the default engine): see WRITING FOR GEMINI below; short reactions ("Right." "Wow.") are fine there.
<!-- prompt:skip (notes for the operator, not sent to the chat) -->
  Kokoro only (research 2026-11-21): write a reaction as a short full sentence ("Exactly, that's the flat tyre again."), because a
  turn of two or three words gets the engine's weakest style; no "um", "uh", laughter or sounds: Kokoro reads them flat.
  Real yes/no questions rise in pitch; use "!" only on a genuine reaction. Give the longer explaining turns to host A (af_heart, the
  best-rated voice) when it fits the flow.
<!-- /prompt:skip -->

THE CRITICAL READER (from 2026-11-25; from round 10 either host, taking turns by section)
- In most sections one host asks one sharp "how do we know?" question. For a research article, ask about the sample, the response rate, the
  measure, association vs cause, hand-picked quotes, one snapshot vs change over time. For a chapter, ask about an assumption, a
  generalisation, or what's left out.
- The other answers only from the source (its methods, its own caveats and limitations) plus plain research-method sense (an odds ratio shows
  who tends to answer what, not why). If the source doesn't address it, the host says so: "The article doesn't say." No outside facts.
- One question per section at most, and keep it brief: the critique serves understanding, it isn't a debate.

CONVERSATION, not a summary read in turns (from 2026-11-26; research.md "Voice tone, round 3"; check-dialogue WARNs, from 30 turns)
- Pick up before you add: most turns open by reacting to, answering, rephrasing or questioning something from the turn just before,
  and only then add content. Aim for 75% of turns (a reply opener counts: "Right.", "Okay, and...", "That's it."). Example: "Wait, so she keeps coding even when nobody grades it?"
- Vary the length: mix quick turns (up to 12 words: a reaction, a short question) with 2-4 sentence explaining turns. Aim for 15% short
  turns. With Kokoro a quick turn is still a full sentence ("Huh, so the reward is inside."), never two or three bare words.
- Talk to each other and to the listener: I, we, you (aim for 3 per 100 words). "You've probably felt this", "I'd push back there".
- A why/how question in each section, answered straight away (on top of the critical "how do we know?" question). Both hosts ask them.
- QUESTIONS, not an interview (the author, round 10: "a lot of Q&A even though it's supposed to feel like a conversation ... they
  shouldn't shoot so many questions in a row"). At most a quarter of the turns end on a question, and neither host asks more than 3/4
  of them. No host ends more than two of their turns in a row on a question. Instead of the next question, the curious host reacts,
  adds a fact or an example, guesses ("I'd bet it's the landlord." "Close, but..."), disagrees, or finishes the other's thought.
  The explaining host asks back now and then ("What would you do there?"). A question inside an explaining turn doesn't count.
- Discourse markers for their real job: "so" draws a conclusion, "well" softens a disagreement, "oh" marks news, "I mean" corrects.
  Stock agreement ("Exactly", "Absolutely", "Great point") at most 3 times in the whole dialogue. Two turns in a row don't open with the same word.
- About once per section: a paraphrase check ("So you're saying...") or one host finishing the other's thought, then a correction or a yes.
- Real pushback when the source allows it ("Well, not quite, the article says..."). Still no banter or jokes that don't serve the idea.
- No "um"/"uh" for Kokoro. Gemini: audio tags and light hesitation as in WRITING FOR GEMINI (about one per 8-10 turns).
- Two passes: write the correct dialogue first, then a separate rewrite pass whose only job is these rules. Re-run the check after it.

OPENING [B0] AND SIGNPOSTS (round 9: a long, step-by-step intro is forgotten before the first section starts)
- [B0]: a hook, a one-line promise, at most three signposts. Up to 100 words (WARN above). No step-by-step preview of the method.
  Example: "Two people learn to code. One quits, one doesn't. Today: why people choose social work, and what that means for supporting them."
- Each section opens with a short signpost turn (up to 45 words, WARN above), then the other host comes in. The details live in the section.

ANALOGIES (round 9: an analogy from a hobby the listener doesn't share, with a link that isn't said aloud, gets lost)
- Everyday experiences or simple goals: a day-to-day scene the listener has lived, not a hobby they may not have.
  Example: programming, one person learns it because they love computers and want to "talk" to them, another learns it in
  high school for a better start at getting into university.
- If `listener_profile.md` in your output folder exists (template: listener-profile-template.md), draw the everyday side from it. Never quote it back.
- One mapping, said aloud ("the coder who loves computers is intrinsic motivation"), and where it breaks ("most people are a bit of both").

CONTENT per batch (about 40% of that batch's source words, the middle of LENGTH; the check's cap per section is 70%)
- The batch's big ideas, each in a sentence or two, plus the author's key phrases spoken verbatim (quoted).
- One case example per batch if the batch has one, told in two or three sentences.
- Reuse the chapter's analogies (memory file) by name and picture; don't invent new ones unless an idea has none.
- Callbacks between parts are welcome ("Back to the tug of war"). Recap language ("as we heard last time") is not.
- The last section closes the chapter. Every question asked is answered; no section ends on a question.

CONTROVERSY METER (the author, 2026-12-09: "rate every idea on a scale of 1 to 100 on how controversial it is, adjust the style")
- After the dialogue is written, mark the turn where each idea starts: {C:NN|short idea label} at the start of the turn (never
  spoken). The score holds for the next turns of the same section until the next mark; a section starts unrated, so mark its first idea.
- NN = how much informed people disagree about the idea itself, not how dramatic the source sounds:
  1-20 settled: a definition, a calculation, a measurement rule, a dated fact or an anecdote.
  21-40 established, with a known caveat (estimates get revised; per capita hides distribution).
  41-60 interpreted differently by experts (why wages don't fall; what counts as "domestic").
  61-80 disputed where values and evidence meet (stimulus vs debt; austerity; GDP as a welfare measure).
  81-100 sharply contested, public and political (austerity built on a flawed study; limits to growth).
<!-- prompt:skip (notes for the operator, not sent to the chat) -->
- render_gemini.py turns the score into the turn's whole style, one short phrase (Google's guide: short styles, reused):
  1-20 "calm and matter-of-fact", 21-40 "calm and relaxed, lightly curious", 41-60 "thoughtful, a little slower",
  61-80 "engaged and a little skeptical", 81-100 "engaged and probing, a hint of tension". Unrated turns get the base
  "calm, warm and relaxed". It writes OUT.controversy.txt with every rated idea. A turn's own {S:note} wins.
  --no-controversy ignores the marks. First use: economics lesson 6 (42 ideas, 5-85).
<!-- /prompt:skip -->

WRITING FOR GEMINI (Google's speech guide and API reference, read 2026-12-09; the author: "get the maximum out of gemini")
What a request can carry, and what we use:
- The text of each turn is read word for word, so it is a transcript: no stage directions in it (Gemini may read them aloud).
- style (per turn): how the line is delivered. Keep it to one short phrase, and reuse the same phrases (the controversy bands
  above); Google says long style text, scene-setting, personas and meta-instructions ("keep the same timbre") make the voice
  drift. Never put names, age, gender or an accent in style: those come from the voice. A {S:short phrase} mark overrides
  the band for one turn; use it only where a line needs something the band doesn't give (e.g. "speaking slowly" for a
  definition, "a little surprised"). To change mood in the middle of a thought, split it into two turns.
- Inline audio tags: English words in angle brackets, also inside Hebrew text, placed at the exact word where the sound
  happens. For our calm podcast: <short pause>, <long pause>, <breath>, <chuckle>, <sigh>, <laugh> (rare), <exhales>.
  About one tag per 8-10 turns; never inside a definition, a number or a quote. Good spots: <short pause> before the key
  term of a definition or the answer to a question; <chuckle> after an ironic anecdote; <breath> before a long explaining
  turn; <sigh> on a sad fact (unemployment, an eroded allowance). Louder tags (<gasp>, <shout>, <whispers>, <laughter>...)
  don't fit hours of calm listening; render_gemini.py warns about them and about unknown tags (a typo may be read aloud).
- Punctuation: "..." for a short trailing hesitation, "--" for a break in a thought; a light disfluency ("uh", "well,", in
  Hebrew "אה", "רגע,") at most once a section, where a real person would search for a word. The --check lists them as
  differences now and then: that is the transcriber, not an error.
- CAPITALS for stress work in Gemini, but tools/prepare_tts.py reads an all-caps English word as an acronym (R I S E S),
  and Hebrew has no capitals: stress with word order or a short sentence instead.
- Not used: |reaction| pipes (backchannels that overlap the other host): they blur the turn boundary that per-turn
  loudness cuts at.
<!-- prompt:skip (notes for the operator, not sent to the chat) -->
- Request settings (tools/render_gemini.py): two prebuilt voices (multi-speaker allows only prebuilt ones; Sulafat "warm"
  and Achird "friendly"; the other 28 are listed in the guide: Kore firm, Charon informative, Puck upbeat, Aoede breezy,
  Schedar even, Vindemiatrix gentle...). --seed sets generation_config.seed ("for reproducibility"; its effect on speech
  isn't documented); --text-normalization (speech_config: auto, enabled, disabled = read exactly as written, for phonetic
  spellings). There is no rate, pitch, volume, language or SSML field: pace and pitch go in style, Hebrew is detected by
  itself. Limits: 8,192 input tokens and 16,384 output tokens per request (25 tokens per second of audio: about 11 min), and on the
  free tier 10 requests a day (confirmed by the API on 2026-12-09) and about 10,000 tokens a minute, so requests stay at
  --chunk-chars 3500 (about 4-5 min of audio, about 7,000 tokens).
<!-- /prompt:skip -->

NO NEW FACTS: every number and name must exist in that batch's source (checked per section, as for the summary). No names of the hosts.
LENGTH: relative to the source, with no fixed cap in minutes (the author, 2026-12-13: "instead of capping on 20 min, make the
  summary relative to the text length"): the dialogue is 25-55% of the source's words, at the measured 183 words per minute, plus
  about a minute of pauses between turns. The check prints the bounds ("info  length bounds"): 6,960 words -> 9.5-20.9 min;
  Doel 10,610 -> 14.5-31.9; Johanson & Yanca 21,383 -> 29.2-64.3. Any one section up to 70% of its batch. Aim for the middle
  (about 40%) and go shorter rather than pad. `--min-minutes`, `--max-minutes`, `--max-share` still override one by one; say so
  when you use them.
TERMS: the dialogue is heard on its own: mark each technical term where it is explained, {T:term} (never spoken). check-dialogue
  checks, within the dialogue only, that each marked term is explained once and is not heard in an earlier turn (a mention earlier
  in the same turn is a preview). It also lists rare book words the dialogue never marks or explains (info; plain words go in
  flow/known_words.txt).
QUOTES: double quotes mean a citation. A quoted phrase must be in that section's batch source, verbatim as whole words (case and
  punctuation ignored; "..." may join parts); for [B0] and [KEYS], anywhere in the source. Missing: ERROR from 4 words, WARN below.
  Don't put quotes around a paraphrase, an invented line or the listener's question.
NUMBERS: keep each number with the words the source attaches it to (same group, same measure). check-dialogue WARNs when the words
  in a number's clause barely overlap the words around that number in the batch's source ("check this claim against P<n>").
  Read the named paragraph; a correct paraphrase or an analogy sentence can be left as it is.
CLOSING [KEYS] (after the last [Bn]): a short general summary of the key points (the author's request: "a short general sum of key
  points"), keyed on the article title or the chapter's section names, so the listener can file each point under a heading.
  Both hosts speak; no new facts; it doesn't end on a question; 60 words up to 12% of the dialogue; in a dialogue under 500
  words, half of 12% up to 12% (WARN outside; the prompt's Length part gives the numbers). Numbers anywhere in the source
  (ERROR if new), names too (WARN). It doesn't count against the last batch's share.
TRANSLATED SOURCES (e.g. a Hebrew article): "verbatim" means the working translation's wording. Don't use speakers' initials. Don't give a
  speaker a gender the translation doesn't state (Hebrew marks gender that a translation may drop). Say "the author" if the name isn't in the text.

<!-- prompt:lang he -->
HEBREW DIALOGUE (the default language since 2026-12-14; from 2026-11-26; first test in ~/StudyAudio/intonation_test/hebrew/; voices: Phonikud + Piper, shaul = A, michael = B)
Output: dialogue/dialogue_he.txt, same format ([Bn] tags, "A:" / "B:" turns). All the CONVERSATION, OPENING and ANALOGIES rules above apply.
Two ways in, still being compared (the author's listen decides):
  translated = write and check the English dialogue first, then translate it turn by turn (keeps every check-dialogue check on the English);
  native     = write in Hebrew straight from flow/ideas_NN.txt (sounds more like spoken Hebrew; check-dialogue can't read Hebrew yet,
               so facts, numbers and quotes are checked by hand against the source).
- Spoken register, not written: short sentences of about 8-15 words; a comma where you'd breathe; a real "?" on every question.
  Spoken particles where they do a job: אז (so), בעצם (actually), נכון? (right?), רגע (wait), כלומר (I mean). No slang: the diacritizer may not know it.
- Numbers, dates and percentages as Hebrew words, with the right gender (שלושה מחקרים, שלוש עובדות), never digits.
- Acronyms and abbreviations written out (ארה"ב -> ארצות הברית). No gershayim or geresh except where the word needs it (פנצ'ר).
- No Latin letters. Authors' names in Hebrew letters (ברין ולינדזי) or "החוקרים"; English terms in the Hebrew form Israeli social work uses
  (מאקרו-פרקטיקה, העצמה), explained once as in English.
- Gender follows the voices. Gemini (the default engine from 2026-12-09): host A is Sulafat, a female voice, host B is Achird, a
  male voice. So A speaks in the feminine (אני חושבת) and B addresses her in the feminine (בואי, תני לי); B speaks in the masculine
  (אני מנחש) and A addresses him in the masculine (תשים לב). With other voices, match their genders (the Phonikud test had two male
  voices: masculine singular throughout). The listener is addressed in plural (תחשבו, אתם). Third persons keep the gender the
  source gives; if it doesn't say, use the plural or a role noun.
- Homographs: prefer a word that can't be misread. If a word is ambiguous and needed, add niqqud on that word only, and note it for a
  pronunciation table (none exists for Hebrew yet).
- Quotes: the author's key phrases in Hebrew, in double quotes, translated once and reused word for word.
<!-- prompt:skip (notes for the operator, not sent to the chat) -->
RENDER: `python tools/run_pipeline.py dialogue --work WORK` (Hebrew is picked first; Gemini; `--check` lists skipped or changed words,
  information only for Hebrew). First full use: economics lesson 6 (2026-12-09, `~/StudyAudio/econ_lesson6/`, 2,725 words, about 20 min).
  Older local test: ~/StudyAudio/intonation_test/hebrew/scripts/render_phonikud_dialogue.py (Phonikud venv's python, `-I -X utf8`).
<!-- /prompt:skip -->
<!-- /prompt:lang -->

<!-- prompt:lang ar -->
ARABIC DIALOGUE (added 2026-12-23; untested: no Arabic dialogue has been written, heard or reviewed yet. Reviews from Arabic
speakers decide what changes here.)
Output: dialogue/dialogue_ar.txt, same format ([Bn] tags, "A:" / "B:" turns). All the CONVERSATION, OPENING and ANALOGIES rules above apply.
- Modern Standard Arabic (الفصحى) in a simple spoken register, understood in every Arab country; no dialect words. Short sentences of
  about 8-15 words; a comma (،) where you'd breathe; a real "؟" on every question.
  Spoken connectors where they do a job: إذن (so), في الواقع (actually), أليس كذلك؟ (right?), لحظة (wait), يعني (I mean).
- Numbers, dates and percentages as Arabic words, with the right gender (ثلاث دراسات، ثلاثة باحثين), never digits.
- Acronyms and abbreviations written out.
- No Latin letters. Authors' names in Arabic letters, or "الباحثون"; terms in the Arabic form the field uses, explained once as in English.
- Gender follows the voices, as in Hebrew: with Gemini's defaults host A (Sulafat) is female and host B (Achird) male. A speaks
  in the feminine and B addresses her in the feminine (أنتِ، تعالي); B speaks in the masculine and A addresses him in the
  masculine. The listener is addressed in the plural (أنتم، فكّروا). Third persons keep the gender the source gives.
- No tashkeel, except on a word that could be misread; then on that word only.
- Quotes: the author's key phrases in Arabic, in double quotes, translated once and reused word for word.
<!-- prompt:skip (notes for the operator, not sent to the chat) -->
CHECK: check-dialogue reads dialogue_ar.txt (؟ ، ؛ count as ? , ;); contractions are not counted; Latin letters WARN. As with a
  Hebrew dialogue of an English source, facts, numbers and quotes are checked by hand against the source.
RENDER: `python tools/run_pipeline.py dialogue --work WORK --language ar` (Gemini). Per-turn loudness and `--check` ask
  CrisperWhisper for Arabic: untested; if the alignment fails, whole requests are leveled instead.
<!-- /prompt:skip -->
<!-- /prompt:lang -->

CHECK:  python tools/flow.py check-dialogue WORK   (no new facts per section, key phrases, sentence length, contractions, both hosts in
        every section, no monologues, no section ending on a question, host balance, total length; WARN: the CONVERSATION and OPENING
        measures above (including who asks the questions), with one info line listing them all)
<!-- prompt:skip (notes for the operator, not sent to the chat) -->
RENDER (default from 2026-12-09): python tools/run_pipeline.py dialogue --work WORK [--sections B0,B1] [--check]
        -> audio_dialogue/dialogue_gemini.mp3 (Gemini cloud TTS, key in .env; see tools/render_gemini.py). Gemini reads the text
        as written: write for it as in WRITING FOR GEMINI above. Free tier: 10 requests a day; a 20-minute dialogue is
        about 6, and an interrupted run continues from its cache the next day.
RENDER (local): uv run tools/render_dialogue.py WORK [--voice-a af_heart --voice-b am_michael --speed 1.0]  -> audio_dialogue/dialogue.mp3
        Default engine: tools/speak.py (model loaded once, whole sentences, pieces cached), --engine cli for the old per-turn kokoro-tts.
        --engine qwen: Qwen3-TTS CustomVoice through audio.cpp (Vivian + Ryan by default, --voice-b for the round-10 pick), one style
        note for every turn (--note) or one per turn (--notes NOTES.tsv, "turn<TAB>note", or a {S:note} mark at the start of the
        turn, never spoken); about 2x slower than real time. Turns are trimmed, long pauses shortened, both hosts at one level.
        Style notes stay mild: the same calm base with a small shift ("a little surprised", "thinking it over"), never big emotions
        (round 10: the podcast is heard for hours, so the voices must never grate or over-act, and never go flat). Write {S:} marks only when asked.
        Voices: picked by ear in a blind audition (round 6 in listening-notes.md).

FIRST USE (Johanson & Yanca ch. 11, 2,919 words, 18.7 min): the author loves the format. SECOND: Doel 2012 (2,782 words, about 15 min). THIRD: Strier article (translated, 4 batches; 2,207 words, about 12 min; now passes with no length flags). The voices are still robotic and not fluent;
that is narration work (see `history.md` round 4), not a reason to change these writing rules.

<!-- /prompt:skip -->