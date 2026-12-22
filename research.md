# Research log: what others have done, and where we can use it

Rule: before working on any improvement, search for people who solved the same problem. Keep every
repo that could help in more than one way, with where we would use it.
Facts below come from project pages read on 2026-11-21 (read-only). "Unverified" means I could not read it.

## Repo catalogue (one entry per repo, with every use)

| Repo / package | Licence | What it is | Where we could use it | Status |
|---|---|---|---|---|
| **RapidOCR** (`rapidocr` 3.10.0, RapidAI, 8.6k stars) | Apache-2.0 | PaddleOCR models run through ONNX Runtime. Small (27 MB wheel), no torch, Win/CPU. | OCR engine candidate (idea 4). Possible Hebrew later (model list unverified). | **Tested: failed** (WER 10.3% vs 6.0% at the time, 6x slower) |
| **docTR** (`python-doctr` 1.1.0, Mindee, 6.4k) | Apache-2.0 | OCR with layout regions (title, text, page header/footer), rotated-page handling, JSON export. Needs PyTorch. | OCR candidate; its header/footer detection could replace our regex header removal in `clean_text.py`. | **Tested: failed** (WER 3.9% vs 2.7%, ~110 s/page). Its layout idea (header/footer regions) is still a possible use |
| **Marker** (`marker-pdf` 2.2.0, datalab-to, 41k) | Apache-2.0 code, restricted model weights (personal use OK) | PDF to Markdown with layout, reading order, strips headers/footers. `fast` mode runs on CPU. `--use_llm` sends pages to a cloud API, so never use it. | OCR candidate; reading order and paragraph structure for books without indents. | Not tested; Tesseract met the bar. Revisit for books without indents |
| **PaddleOCR** (`paddleocr` 3.7.0, PaddlePaddle) | Apache-2.0 | Strong engine, layout (PP-StructureV3) and skew handling. Needs PaddlePaddle. Hebrew not in main model. | Last-resort OCR engine; layout ideas. | Not planned unless others fall short |
| **symspellpy** (6.10.2, 875 stars) | MIT | Fast spell correction, word segmentation. Pure Python, 2.6 MB. | Post-OCR cleanup (idea 5): flag/fix non-words with a domain word list. Also usable in `validate_script.py` to spot garbled words. | **In use** (`clean_text.py` suspect-word list) |
| **Poncelas et al. OCR post-edit tool** (paper 2004.11471) | research | Flags words missing from a vocabulary, suggests close matches with difflib, ranks by language model. | Design template for our post-OCR step (vocabulary + edit distance + human review list). | Idea only |
| **imageio-ffmpeg** (0.8.1) | BSD-2 (package) | pip wheel that contains a Windows ffmpeg.exe. No admin install. | Run ffmpeg for m4b chapters and `loudnorm` without installing ffmpeg system-wide (idea 15). | **In use** in `tools/build_m4b.py` (installed in a throwaway uv env; personal use) |
| **autiobooks** (tecmage fork, 3 stars) | MIT | Kokoro audiobook tool: m4b with chapter markers, per-chapter content-hash cache, pronunciation substitutions + IPA overrides (JSON), text normalisation (abbreviations, numerals, acronyms). Heavy deps; install instructions point at a different repo name, so provenance is unclear. | **Read its code and borrow ideas only, do not install it.** Chapter marker logic (ffprobe durations), substitution-table design, normalisation rules (ideas 13, 14, 15). | Used as design reference only (chapter timing from measured durations, substitution table). Not installed |
| **abogen** (denizsafak, 6.3k) | MIT | Kokoro audiobook GUI, m4b with chapters. PyQt UI, espeak-ng needed. | Second reference for chapter markers. | Reference only |
| **audiblez** (santinic, 8.9k) | MIT | Kokoro epub to m4b CLI. | Reference for chapter-per-file flow. | Reference only |
| **epub2tts** (aedocw, 958) | Apache-2.0 | EPUB to m4b with resume. Windows needs C++ build tools and admin. | Reference for resume idea; not installable under our rules. | Skip |
| **m4b-tool** (sandreas, 1.6k) | MIT | PHP wrapper for chapters. Poor on Windows. | Borrow the `chapters.txt` format (`HH:MM:SS.mmm Title`) only. | Reference only |
| **nazdridoy/kokoro-tts** (the CLI we use) | MIT | Has `--split-output` and `--merge-chunks`; no pronunciation overrides, no loudness, resume not documented. | Use split-output for per-paragraph caching (idea 14); apply pronunciation fixes to the text before calling it. | In use |
| **num2words** (0.5.14, LGPL) / **inflect** (7.6.0, MIT) | | Numbers, currency, ordinals to words. | Number and currency normalisation for TTS (idea 13). inflect is MIT and English. | To evaluate |
| **Antislop paper/framework** (arXiv 2510.15061), Suri 5/10-gram repeat metric, Shaib et al. syntactic templates (arXiv 2407.00211) | research | Repetition shows up as repeated openers/templates; word-swapping does not remove template repetition. Simple n-gram counting finds it. | Idea 11: local repetition lint (count repeated sentence openers and 5-grams per script), plus a prompt rule that bans overused openers and asks for varied sentence shape. | **Implemented** as `tools/lint_script.py` |
| **Scan Tailor forks, unpaper, OCRmyPDF, pdf-craft** | various | Scan cleanup and OCR wrappers. | Not needed: our own spread split and deskew work; pdf-craft needs a GPU. | Skipped |

## Per-improvement findings

### Idea 4: OCR engine benchmark
- No published benchmark covers CPU book scans. SROIE receipt tests (GPU) rank docTR and PaddleOCR above EasyOCR and Tesseract, but that is a different document type.
- Qualitative guidance: Tesseract is still the lightest dependable baseline on clean printed text; small PaddleOCR configs are strong on CPU.
- Conclusion: we must measure on our own scans (see `benchmarks/ocr/` once created).

### Idea 5/6 (supporting): post-OCR correction
- Practical, local approach in the literature: dictionary check (Hunspell/SymSpell) + edit distance + human review of flagged words only. That matches our `review.md` approach.

### Idea 11: repetitive style
- Repetition is measurable cheaply (n-grams, repeated openers), so the check can be automatic code and Claude only rewrites flagged spots.
- Template-level repetition survives word swaps, so the prompt must vary sentence structure as well as words.
- Untested adaptation: prompt = list of banned/overused openers + "vary sentence shape" + a self-audit step. We must test it.

### Idea 15: chapters and loudness
- Standard recipe: build a chapter list from each file's measured duration, mux it with an ffmetadata file (`-map_metadata`, `-map_chapters`), output m4b (AAC).
- Check chapter times after muxing (an ffmpeg ticket reports drift when re-importing metadata from mp3).
- Loudness: `loudnorm` needs a two-pass run and re-encoding, so it does not combine with `-c copy`.
- No project documents loudness; do it with ffmpeg ourselves.

### Analogy reuse across chunks (round 2)
Search: how others keep chunked LLM output consistent. Found a document-level translation agent that keeps a persistent memory and a
proper-noun record between chunks (arXiv 2605.17041 and the context-aware MT survey 2506.07583), RecurrentGPT-style long-term plus short-term
memory (long-context survey 2503.17407), and the warning that chunking loses flow and causes contradictions. Adapted here as the
**analogy ledger**: `lint_script.py --ledger` lists analogies used so far; the writer receives it with every batch and must reuse before inventing.
Not tested at chapter scale yet (4 batches so far: 6 analogies introduced, 3 reuses).


### How other tools handle long sources (ideas-compressor research, 2026-11-21)
Read-only. Used when deciding the batch -> idea -> outline -> script flow.

| Source | What it does for long input | Useful for us |
|---|---|---|
| **Podcastfy** (`souzatharsis/podcastfy`, longform mode, code in `podcastfy/content_generator.py`) | Splits text by character count (`len(text)//max_num_chunks`, naive split on ". "), one LLM call per chunk. Prompt gives each chunk a role: part 0 = intro ("don't cover any topics yet"), middle = "part i of N", last = conclusion. Tells the model to continue the flow, not repeat points, avoid "picking up where we left off". **Context = ALL previous outputs verbatim** (no summary), so cost grows with every part. Stitching is a plain `"\n".join`. Cleanup is deterministic code (strip markup, merge repeated speaker tags); the LLM clean-up pass is disabled in the code. | Chunk roles (intro/middle/end) and the no-repeat / no-"as we said" instructions. Deterministic clean-up instead of an LLM pass. Counter-example: passing everything forward is costly and has no measured benefit. |
| **NotebookLM Audio Overview** (Google) | Not documented. Third-party write-ups (Descript) report: analyse sources, outline, write script, a second agent reviews/critiques, then edit. Unconfirmed. | The outline -> script -> critique shape, which our flow already mirrors (outline step, free lint as critic). |
| **Google Cloud "podcasts from commentary" reference** | Transcript -> one Gemini prompt -> draft script -> **human review/edit** -> TTS. No chunking, no coherence mechanism described. | Human review as the final gate (our listening test). |
| **Meta NotebookLlama** | Steps reported as pre-process -> transcript writer -> rewriter -> TTS; "a single model writes the podcast outline". Cookbook page could not be read. | Weak evidence for outline-first. Not verified. |
| **BooookScore** (arXiv 2310.00785, book-length summarisation) | Compared **hierarchical merging** (summarise chunks, merge) with **incremental updating** (running summary updated chunk by chunk). Hierarchical: fewer coherence errors of every kind except inconsistency; humans preferred it for structure and logic. Incremental: more detail (83% vs 11% preferred for detail) but more omissions, duplication and discontinuity; its running summary keeps growing and needs a separate compression step. **Omission of entities, events and causes is the dominant error in both.** Repetition is a distinct failure. Large chunks cause "lost in the middle". | Directly applicable: omissions are the risk for a "miss no detail" product; keep any running ledger small and compressed; avoid very large batches. |
| Ou and Lapata 2025, context-aware hierarchical merging (ACL Findings; page not readable) | Per the search summary: recursive merging can amplify hallucinations; feeding source context back into each merge step reduces it. Unverified. | Supports giving later stages the source text or facts, not only the previous stage's summary. |

Conclusion so far: no tool found does per-paragraph idea extraction followed by an ordered outline per batch. The closest published
evidence is hierarchical merging (good for structure) combined with incremental updating (good for detail), which is what the proposed
flow amounts to. It has not been tested on spoken study scripts by anyone I could find.

### Tone and narration of the voice (2026-11-21, read-only web search, nothing downloaded)
Problem: the author hears the Kokoro voice as robotic and cold; the text is settled. Findings (third-party blogs, mostly unverified; our own blind test decides):
| Direction | What the sources say | Cost here |
|---|---|---|
| Voice choice and blends | `kokoro-tts --voice "a:60,b:40"` already blends (mean of embeddings; the model card's default `af` is bella+sarah). Blends work best within one language and similar voices. `af_heart` is described as warm/expressive, `af_bella` as warm or bright (sources differ). No source ranks blends for narration. Training data is mostly long-form reading, not conversation. | Free: voices are in the installed `voices-v1.0.bin` |
| Other engines on CPU | Kokoro is the best quality-per-CPU in the comparisons found (MOS about 4.2). Piper is faster but more mechanical (MOS about 3.5). Chatterbox, XTTS-v2 and Orpheus are GPU-oriented; XTTS-v2 is non-commercial licence. No source measured them on this CPU. | Downloads: ask first. Not recommended until voices and text tricks are exhausted |
| Text-side pacing | Periods give longer pauses than commas; ellipses soften; repeating punctuation does not lengthen a pause; very long input hurts prosody, so chunk by paragraph or sentence; contractions help; over-punctuated fragments sound choppy. | Free: `prepare_tts.py` and per-paragraph rendering (`--split-output`) |
| Checking | Judge at paragraph level, not sentence by sentence; compare with a recording of yourself reading the same text. | The author's blind listen |
Sources: Kokoro model card (huggingface.co/hexgrad/Kokoro-82M), nazdridoy/kokoro-tts README, pykokoro advanced features, ttsforge voices page, ElevenLabs and Inworld prompting guides, localaimaster / codesota Kokoro-vs-Chatterbox-vs-XTTS comparisons.
First experiment: blind A/B of 4 Kokoro voice settings on the same 2 minutes (`~/StudyAudio/doel2012/v3/tone_test/`, files `v1..v4.mp3`, settings in `render_variants.sh`).

### Hebrew speech, locally (2026-11-21, read-only web research, nothing downloaded)
Kokoro has no Hebrew voice, so Hebrew sources are rendered as English study audio for now (`tools/pdf_text_layer.py` -> `import_text.py --translation`).
Candidates for real Hebrew audio (figures are the projects' own claims, unverified here):
| Option | License | CPU speed | Plain text without niqqud | Notes |
|---|---|---|---|---|
| BlueTTS v3 (github.com/maxmelichov/BlueTTS, huggingface notmax123/BlueV3-onnx) | MIT, decoder OpenRAIL-M | 14-18x real time (Ryzen 7950X), 5.4x on 2 vCPU | yes, own G2P (RenikudPlus) | Hebrew works on Windows; voices are LibriTTS-R speakers, so an accent is possible |
| Phonikud + Piper/StyleTTS2 (github.com/phonikud/phonikud-tts) | TTS non-commercial; G2P CC BY 4.0 | "real time", runs on a Raspberry Pi | yes, phonikud-onnx (MIT) | native Israeli voice; paper arXiv 2506.12311 |
| Chatterbox Multilingual | MIT, output watermarked | likely slow on CPU (0.5B) | adds niqqud itself | heavy PyTorch install |
| MMS-TTS heb, Robo-Shaul | non-commercial | not stated | Robo-Shaul needs niqqud | older; the Kokoro-Hebrew fine-tune is Apple-only (MLX) |
| XTTS v2 | - | - | - | no Hebrew |
Diacritizers: Dicta's dictabert-large-char-menaked (CC BY 4.0, local; dicta-onnx build), D-Nikud (MIT). Online for comparison only: edge-tts Hila/Avri
(unofficial use of Microsoft's service, text leaves the machine), Google Chirp 3 HD he-IL, ElevenLabs v3.
Plan if Hebrew audio is wanted: test BlueTTS first, Phonikud + Piper as the fallback; blind test on one 120-word paragraph with a number, an English
term, a homograph and an acronym, edge-tts Hila as the reference; ask the author before any download.
Update after the two-host dialogue (2026-11-21): the author hears the af_heart / am_michael conversation as "a bit robotic, not as fluent as expected".
Kokoro renders each turn alone, so nothing carries intonation from one speaker to the next, and the gaps are fixed. Directions to research next
(nothing downloaded): gap length by turn type, per-host speed, short spoken joiners at turn starts, and multi-speaker dialogue models that see the whole
exchange (Dia, Sesame CSM, Higgs Audio, MOSS-TTSD); for each, CPU speed on this machine and licence decide. Ask before any download.

### Voice tone, round 2 (2026-11-21): what the engine does, voice grades, and the engines worth a download test
The author's note: the problem is the TONE of the voices (robotic, cold), not the pauses. Read-only research (two helpers, sources below) plus
measurements on this machine with the files already installed. Nothing downloaded.

**What our setup actually did (read in the installed code, kokoro-tts 2.3.2 / kokoro-onnx 0.3.9).** `kokoro-tts` joins the file into one line
(paragraph breaks are lost), cuts it into ~1,000-character chunks at full stops only, and kokoro-onnx cuts each chunk again at ANY punctuation,
a comma too, once it passes 510 phonemes. Each piece is trimmed and glued on with no gap. Kokoro picks its speaking style from a table indexed by
the piece's phoneme count, and the model's author says voices sound best at 100-200 phonemes, weak under about 20, rushed above about 400
(VOICES.md). The CLI's pieces are mostly 400-510. -> `tools/speak.py`: cuts only between whole sentences, packs pieces of ~100-250 phonemes
(Doel batch 3: median 179), keeps paragraph breaks, loads the model once, caches pieces.

**Official voice grades** (hexgrad VOICES.md; the author's grades of training data quality and quantity, not a listening test):
af_heart A, af_bella A-, af_nicole B-, bf_emma B-; af_sarah C+ and am_michael C+ (our narrator and host B until now); every male voice is C+ or
lower (am_fenrir, am_puck C+; am_adam F+). So two of our three voices were mid-tier.

**Measured on the same 30-second passage, all 28 English voices** (pitch with librosa pyin; scratch script, not in the repo):
pitch range does NOT follow the grades. af_heart 7.0 semitones (p10-p90), af_bella 6.3, af_sarah 10.0, am_michael 8.0, am_fenrir 13.1,
am_puck 11.5, bm_fable 16.9. A 2025 benchmark (arXiv 2509.19928) also found such acoustic measures correlate poorly with listeners. Conclusion:
measure to shortlist, the author's ear decides (blind audition in `~/StudyAudio/voice_audition/`).
Style row by length, tested: rendering a 17-phoneme question with the style row for 60/120/200 phonemes makes it slower (1.13 -> 1.47-1.60 s)
with the same pitch spread; no clear gain, so `speak.py` keeps the natural row and avoids tiny pieces by packing.

**Sound/prosody split (new, our own test).** Each style row is 256 numbers: the first 128 drive the decoder (how the voice sounds), the last 128
the prosody predictor (pitch, timing) (hexgrad `model.py`). Swapping halves works: am_michael with am_fenrir's prosody half keeps a male voice
(134 Hz) with a pitch range of 13.3 vs 8.0 semitones; am_michael with af_heart's prosody jumps to 196 Hz (the prosody half sets the pitch
level, so keep it within one sex). `speak.py` voice syntax `am_michael/am_fenrir`. Whether it sounds better is for the blind test.

**Text-side (Kokoro):** it ignores SSML, emotion tags and capitals; punctuation is the control (`? ! , . ; : — …`); yes/no questions rise;
"um", laughter and sound tags come out flat (NotebookLlama's own prompt warns its TTS "cannot do umms, hmms well"); a turn of two or three words
gets the weakest style. In the JY dialogue only 1 of 118 turns is that short, so the text is not the cause. Rule added to the step 7 prompt.

**Other engines (late 2025 / 2026), for a download test only with the author's OK:**
| Engine | Licence | On this CPU (estimate from an M4 benchmark) | Dialogue-native | Note |
|---|---|---|---|---|
| Chatterbox Turbo (350M; official ONNX export) | MIT | ~0.3-0.5x real time: 20 min of audio in ~40-70 min | no | most expressive candidate; needs a ~10 s reference clip per voice; output watermarked; ~2-3 GB + PyTorch |
| Kyutai Pocket TTS (100M) | MIT code, CC-BY-4.0 weights | faster than real time (2.3-2.5x on a 4-vCPU x86 VM, measured by Kyutai) | no | 26 fixed voices + cloning (cloning weights gated); a few hundred MB; standalone Windows binary |
| kokoro-onnx 0.6.1 + misaki G2P | MIT | same as now | no | newer library: sentence/clause pauses, `continuous=True` needs model files v1.1 (~300 MB / 80 MB quantized); misaki = better English pronunciation and stress |
| Sesame CSM-1B, VibeVoice 1.5B, Dia2, MOSS-TTSD, Higgs Audio v2 | various | hours to 12+ h for 20 min, or GPU only | **yes** | the only ones that hear the whole conversation; not feasible here |
Kokoro v1.0 (January 2025) is still the newest Kokoro model. Supertonic 3 and Kitten/Piper/MeloTTS: no gain over Kokoro.
Sources: huggingface.co/hexgrad/Kokoro-82M (VOICES.md, model card), hexgrad/kokoro `model.py`/`pipeline.py`, huggingface.co/spaces/hexgrad/Kokoro-TTS
(punctuation and stress tips), github.com/thewh1teagle/kokoro-onnx (releases, examples), 5uck1ess.github.io/tts-bench (M4 speed table),
huggingface.co/ResembleAI/chatterbox-turbo, github.com/kyutai-labs/pocket-tts, FastSpeech 2 (arXiv 2006.04558: human F0 SD 54.4 Hz vs 41-44 for
older TTS), arXiv 2509.19928 (metric validity), NotebookLlama Step-3 notebook, latent.space NotebookLM interview, MoonCast (arXiv 2503.14345).

### Engine download test (2026-11-21, with the author's OK)
Installed each in its own uv venv under `~/StudyAudio/engines/` (model cache in `engines/hf_cache`), from the projects' own install lines.
Same 30-second passage for all; scored with UTMOS (SpeechMOS `utmos22_strong` v1.2.0, a learned predictor of listener naturalness ratings,
averaged over 10-second windows) and with pitch movement (librosa pyin, semitones).
| Engine (version) | Speed on this CPU | UTMOS (best voice) | Pitch SD | Notes |
|---|---|---|---|---|
| Kokoro v1.0, `speak.py` (kokoro-onnx 0.3.9) | ~2x faster than real time | af_heart 4.51 | 2.73 | baseline; narrator sample via `speak.py` 4.52 vs old command line 4.49 (af_sarah) |
| kokoro-onnx 0.6.1 + misaki 0.9.4 (+ v1.1-release model file) | same; `continuous=True` 1.5x slower | 4.45 (espeak in the same run 4.39) | 2.69-2.74 | misaki pulls in PyTorch and spaCy `en_core_web_sm`; no measurable gain in tone -> **deleted** |
| Kyutai Pocket TTS 4.0.1 (PyTorch 2.15 CPU) | ~2x faster than real time; no login | mary 4.47, jane 4.47, george 4.41 | 2.2-2.8 | 21 English voices; flatter pitch than Kokoro |
| Chatterbox Turbo (chatterbox-tts, PyTorch CPU) | ~0.25x real time (30 s audio in ~130 s) | af_heart clone 4.49, am_michael clone 4.40 | 3.78 (heart clone) | needs a >5 s reference clip (we clone Kokoro voices); always watermarked; the project says it is retired (Aug 2026); needs `setuptools<81` on Windows (its watermark library imports `pkg_resources`) |
UTMOS on the audition files: every pair with am_michael scored lowest (4.15-4.23, the michael/fenrir split 4.15); af_heart + af_bella 4.46,
+ bf_emma 4.45, + am_fenrir 4.44. UTMOS separates clean from glitchy, not warm from cold: nearly everything lands at 4.3-4.5. Pitch SD
suggests Chatterbox moves most. Final judgement: the author's listen of the Doel summary and dialogue in all three engines (`audio_compare/`).
Doel renders for the author's comparison (UTMOS mean over 10-second windows; length; render time on this CPU):
| File | Engine, voices | Length | Render time | UTMOS |
|---|---|---|---|---|
| `audio_summary/summary.mp3` | Kokoro `speak.py`, af_heart | 6.0 min | ~3 min | 4.53 |
| `audio_compare/old_kokoro_cli_af_sarah_summary.mp3` | Kokoro command line, af_sarah 1.05 (before this round) | 5.2 min | - | 4.48 |
| `audio_compare/chatterbox_heartclone_summary.mp3` | Chatterbox Turbo, clone of af_heart | 6.0 min | 33 min | 4.48 |
| `audio_compare/pocket_mary_summary.mp3` | Pocket TTS, mary | 5.6 min | 6 min (CPU shared) | 4.47 |
| `audio_dialogue/dialogue.mp3` | Kokoro `speak.py`, af_heart + am_fenrir | 17.3 min | ~15 min (CPU shared) | 4.44 |
| `audio_compare/pocket_mary_george_dialogue.mp3` | Pocket TTS, mary + george | 16.0 min | ~15 min (CPU shared) | 4.39 |
| `audio_compare/chatterbox_heart_michael_clones_dialogue.mp3` | Chatterbox Turbo, clones of af_heart + am_michael | 17.4 min | 83 min | 4.32 |
Lengths agree across engines (no skipped or repeated text). UTMOS favours the new Kokoro files, but it rates cleanliness, not warmth; the
author's listen decides which engine stays.

### Voice tone, round 3 (2026-11-26): dialogue-native engines, cloud options, and humanizing the dialogue text
The author's note: all six Kokoro host pairs in `voice_audition/` sound wrong; look online for how to make the intonation feel human.
Read-only research (two helpers), then downloads with the author's OK (`downloads.md`, 2026-11-26).

**Why the hosts sound read, not spoken.** Two causes, both named by the model papers (VibeVoice, MOSS-TTSD, SoulX-Podcast, arXiv 2505.07202):
each turn is rendered alone, so pitch and stress never answer the previous turn; and the voices were trained on read speech (audiobooks).
Dialogue-native models generate the whole exchange in one context and are trained on real podcasts.

**New since round 2:** audio.cpp (Apache-2.0, v0.9.6, 2026-11-21) is one native program with prebuilt Windows CPU and Vulkan builds. It runs
VibeVoice-1.5B, MOSS-TTSD, Qwen3-TTS and others as GGUF files, with no Python or PyTorch. No published speed on a CPU like ours: the round-2
estimates ("hours for 20 min") are untested. The Intel NPU is no route (the only NPU text-to-speech port targets Lunar Lake; ours is Meteor Lake).
| Local option | Licence, size | Dialogue in one context | Control | Notes |
|---|---|---|---|---|
| VibeVoice-1.5B (Q8_0) | MIT, 3.1 GB | yes, up to 4 speakers, 90 min | voice cloned from a WAV per speaker | Microsoft calls it research-only and pulled its own code (Sept 2025); weights stay MIT |
| MOSS-TTSD v1.0 (Q4_K, heads f16) | Apache-2.0, 10.2 GB | yes, 60 min | cloning needs a transcript of the clip (it continues the clip) | 8B; a plain Q4 stops after the first turn, the package used keeps the heads at f16 |
| Qwen3-TTS 1.7B CustomVoice (Q8_0) | Apache-2.0, 2.7 GB | no | a plain-language style note per turn | fallback |
| Dia2-2B | Apache-2.0 | yes, 2-min chunks | `[S1]`/`[S2]`, audio of earlier turns as context | GGUF port is Linux-only: not downloaded |
**Cloud, for comparison (not used; needs an account and a key):** Gemini 3.8 Flash TTS multi-speaker (about $0.27 per 20 min, free tier,
free-tier text may be read by Google reviewers; per-turn style text, tags like `<laugh>`); ElevenLabs v3/v4 Text-to-Dialogue (best
reputation, about $1.45 per episode, 2,000 characters per request); Azure MultiTalker (one fixed voice pair). OpenAI gpt-4o-mini-tts is deprecated.
**Cheap techniques with any engine:** render whole exchanges, not single turns; clone from 10-30 s of relaxed conversation, not read speech
(the Chatterbox test cloned Kokoro voices, so it copied read speech); keep style tags sparse.

**Humanizing the dialogue text (evidence: [MA] meta-analysis, [S] study, [P] practitioner).**
1. Each turn picks up something from the turn before it before adding content. Spontaneous talk is 40-50% feedback, scripted and LLM
   dialogue 10-20% [S, Pilán et al. 2024]. Lintable: share of turns whose first sentence reuses a word of the previous turn or answers it.
2. Two passes: a correct script first, then a separate rewrite whose only job is to make it conversational (NotebookLM and Meta's
   NotebookLlama both do this) [P].
3. Host B asks two or three "why/how" questions per section, each answered straight away; overheard deep questions improve recall
   [S, Driscoll et al. 2003; Craig et al. 2006].
4. Conversational person (I, you, we): retention d = 0.30, transfer d = 0.54 [MA, Ginns, Martin & Marsh 2013].
5. Intro: a hook, a one-line promise, at most three signposts (under ~200 words); signpost at the start of each section instead.
   Signalling d = 0.38 [MA, Alpizar et al. 2020]; intro length is practitioner opinion only.
6. Analogies: everyday source the listener knows, one mapping, the mapping said aloud, and where it breaks [Glynn, Teaching-With-Analogies].
   Examples tailored to the learner's interests: interest g = 0.55, retention g = 0.48, transfer g = 0.36 [MA, Lin et al. 2024; Cordova & Lepper 1996].
7. Vary turn length: mix 2-6 word reactions with 2-4 sentence turns. Our "reactions as full sentences" rule makes turns uniform; revisit
   it once the engine changes (it was written for Kokoro).
8. Discourse markers for their real job ("so" = conclusion, "well" = soft disagreement, "oh" = news, "I mean" = repair); cap stock
   agreement ("Exactly", "Absolutely") [S, Mayor, Bietti & Bangerter 2025: LLM dialogue over-agrees and misuses these].
9. Repair and co-construction: a paraphrase check ("so you're saying...") and the odd finished sentence, once per section [S, Pilán 2024].
10. Fillers ("um"): no comprehension gain in synthetic speech [S, Dall et al. 2014] and they lower perceived competence [S, Kirkland et al.].
    With Kokoro: none; use dashes and "I mean" instead. With a tag-aware engine: at most one per ~10 turns, never inside a definition.
Irrelevant anecdotes or jokes hurt learning [MA, Sundararajan & Adesope 2020]: the no-banter rule stays.
Sources: github.com/0xShug0/audio.cpp (README, docs/tts.md, docs/models/moss_ttsd.md), huggingface.co/audio-cpp/audio.cpp-gguf,
huggingface.co/christopherthompson81/MOSS-TTSD-GGUF, github.com/microsoft/VibeVoice, github.com/OpenMOSS/MOSS-TTS, github.com/nari-labs/dia2,
arXiv 2505.07202, arXiv 2510.23541 (SoulX-Podcast), aistudio.google.com/docs/speech-generation, elevenlabs.io/docs (text-to-dialogue, v3 prompting),
learn.microsoft.com (Azure HD voices, MAI voices); arXiv 2309.15656 (Pilán), PMC12401190 (Mayor et al.), Ginns et al. 2013, Alpizar et al. 2020,
Lin et al. 2024, Glynn (csun.edu sourcebook), Fraundorf & Watson 2011, Dall et al. 2014 (cstr.ed.ac.uk), Kirkland et al. 2023 (speech.kth.se),
simonwillison.net (NotebookLM), latent.space/p/notebooklm, NotebookLlama Step-3 notebook, open-notebooklm prompts.py, NPR Training (2025).

### Step 1 speed test and first Hebrew dialogue (2026-11-26, with the author's OK)
Same 4-turn passage (JY ch. 11 [B1], 140 words) per engine, audio.cpp 0.9.6, 12 threads, nothing else on the CPU.
Files in `~/StudyAudio/intonation_test/step1/`.
| Engine | Backend | Audio | Wall time | Slower than real time | 20 min of audio | Peak RAM | Author's ear |
|---|---|---|---|---|---|---|---|
| VibeVoice-1.5B Q8_0 (sample voices a/b) | CPU | 49.6 s | 7.8 min | 9.5x | ~3.2 h | 8.3 GB | **bad** |
| MOSS-TTSD Q4_K (voices invented, no clone) | CPU | 45.3 s | 3.2 min | 4.2x | ~1.4 h | 19.4 GB | not heard yet |
| MOSS-TTSD Q4_K | Vulkan (iGPU) | 45.3 s | 2.8 min | 3.7x | ~1.2 h | 18.6 GB | same audio as CPU |
| Qwen3-TTS 1.7B CustomVoice (Vivian/Ryan, one style note) | CPU | 56.8 s | 2.9 min | ~3.1x | ~1 h | - | not heard yet |
| Qwen3-TTS 1.7B CustomVoice | Vulkan | 63.1 s | 2.5 min | ~2.4x | ~48 min | - | not heard yet |
Vulkan on the Intel iGPU is only 10-25% faster. Qwen batch runs exit 1 after writing every file (probably `--metrics` in batch
mode); times are from the session logs.

**Hebrew.** None of the dialogue engines speak Hebrew (VibeVoice, MOSS-TTSD: en/zh; Qwen3-TTS: no Hebrew). Two Hebrew versions of
the same section, both rendered one turn at a time with the engines from the 2026-11-25 Hebrew test (`~/StudyAudio/intonation_test/hebrew/`):
"translated" (the English dialogue turns put into Hebrew) and "native" (written in Hebrew from the ideas file, with the new conversation rules).
BlueTTS v3 (noa + adam): 2.2-2.9x faster than real time. Phonikud + Piper (shaul + michael): 3.6-5.7x faster.
The author's verdict: **Phonikud is better, voice shaul**; intonation can still improve there, and Hebrew via Phonikud is the focus.
Phonikud on Windows needs `-X utf8` (with `python -I`, the `PYTHONUTF8` variable is ignored).
Hebrew options found (read-only research): Phonikud's StyleTTS2 checkpoints (1.69 GB PyTorch, non-commercial), ReNikud G2P (2026),
Chatterbox Multilingual (Hebrew, PyTorch; audio.cpp's Chatterbox has no Hebrew), PocketTTS ONNX Hebrew adapter, Qwen3-TTS and Fish S2 Pro
Hebrew LoRAs (notmax123), Gemini 3.8 Flash TTS multi-speaker (Hebrew listed), ElevenLabs v3/v4 (Hebrew listed). OmniVoice has only 13 h of Hebrew.
**Hebrew round 2 (same day, the author's picks):** Phonikud + Piper with shaul is the path. Two male hosts are fine.
- Text rules for Hebrew dialogue: `skills/flow-step7-dialogue.md`, HEBREW DIALOGUE.
- Phonikud tuning blind set: `~/StudyAudio/intonation_test/hebrew/phonikud_tuning/sample_1..7.wav` (key in `KEY_open_after_listening.txt`;
  don't open `wav/`, its file names give it away). Variants: whole turn vs sentence by sentence; noise_scale 0.64-0.80, noise_w 0.7-1.0,
  length_scale 1.12-1.20; and ReNikud instead of Phonikud's G2P. Rendering is 5-9x faster than real time.
- ReNikud vs Phonikud G2P on the 190-word native text: 20 words differ; Phonikud is right in about 11 (הספר, למען, ציבוריות, פנצ'ר,
  נראה, בעיה, עם), ReNikud in about 6 (המטופל, במקצוע, בכביש, stress of מופיע); neither says בלם (belem) right. Both use only
  symbols in shaul's phoneme map. The paper's lower error rate didn't show on this text.
- Fish S2 Pro Hebrew LoRA: only its samples downloaded (`~/StudyAudio/intonation_test/fish_samples/`), including a 63 s two-host sample.
**Fish S2 Pro speed (base model, Q8_0 GGUF, audio.cpp 0.9.6, same 140-word English passage as step 1, 12 threads):**
CPU 59 s of audio in 12.9 min (13.1x slower than real time; 20 min of audio about 4.4 h), Vulkan iGPU 58 s in 9.3 min (9.7x; about 3.2 h).
Peak RAM 12-13 GB. Overnight on the test laptop is feasible. An Apple Silicon Mac (Metal build of audio.cpp) should be roughly
2-7x faster depending on the chip's memory bandwidth (estimate, not measured). The Hebrew LoRA runs in its author's PyTorch fork, which
is probably slower than audio.cpp; audio.cpp's LoRA loader may not handle the extra IPA tokens (untested).

### Using good intonation from reference audio (2026-11-26, read-only research)
Goal: Fish-like intonation (its samples sounded "surprisingly amazing") with shaul or another voice used with consent.
1. **Fish clones shaul, optionally plus voice conversion (VC):** Fish + Hebrew LoRA clones from a 10-15 s clip + transcript (the
   `07_clone_LORA_ranlevi` sample shows it). If the likeness falls short, a VC that keeps the source pitch: RVC (needs a trained shaul model,
   about 1 h on a free Colab/Kaggle GPU, about real time on CPU; whether audio.cpp loads custom RVC voices is unverified), OpenVoice v2
   converter (`tone_color_vc` in audio.cpp, no training, MIT), Seed-VC (GPL-3), Vevo2 `style_preserved_vc` (CC-BY-NC-ND, slow).
   Not Chatterbox VC (no Hebrew, rebuilds pitch) or kNN-VC (flattens toward shaul's read style). Fish stays the bottleneck: 20 min about
   3.3-4.3 h on the test laptop, or one Mac night; VC adds 10-40 min (estimate).
2. **Fine-tune Piper shaul on expressive Hebrew** (2-3 h of Fish output in shaul's voice, or licensed expressive recordings): piper1-gpl with
   `--ckpt_path` and `--data.phoneme_type text`; about 8 GB GPU; free Colab/Kaggle over 1-2 weeks. Keeps Piper's speed (20 min in 2-4 min).
   Moderate gain: sentence melodies, not conversation-level prosody. Whether the shaul `.ckpt` loads in piper1-gpl is unverified.
3. **Pitch/timing transplant** from a Fish rendering of the same text onto Piper (forced alignment + pyworld or Praat PSOLA): 3-5 days,
   artifact-prone, still needs Fish. `pitput` (small Hebrew prosody predictor, non-commercial) could supply contours without Fish.
4. **Phonikud StyleTTS2 (`stts2-light`)**: probably StyleTTS2-lite (no diffusion or prosody encoder), so a reference clip sets overall
   pace/energy/pitch level, not sentence melody. Small to moderate gain, 1-2 days.
5. **Piper settings**: noise_scale 0.8-1.0, noise_w 1.0-1.2, punctuation. Small gain.
Licences (personal use): Fish research licence allows hobby use; a voice fine-tuned on Fish output is a derivative under the same terms.
SASPEECH/phonikud-tts non-commercial. Avoid the ranlevi/ranspeech voices (consent unclear).

### Fish Hebrew with real shaul clips (2026-11-27)
Single speaker, 83-word Hebrew speech (`~/StudyAudio/intonation_test/hebrew/fish_shaul/speech.txt`). Fish S2 Pro + Hebrew LoRA step 2200
through the adapter author's PyTorch fork (`infer_hebrew.py`, CPU, float32, atomic IPA tokens, temperature 0.7, top_p 0.7, seed 7),
voice cloned from a real SASPEECH clip with its transcript: `gold_011_line_010` (10.7 s, warm, ends "נכון?") and `gold_009_line_033`
(9.0 s, lively Q&A). Each: 4 chunks, about 33.5 s of audio in 22 min, about 40x slower than real time (20 min of audio about 13 h here).
audio.cpp ran the same model about 3-4x faster (Q8, no LoRA); the PyTorch path is float32 on CPU. Baseline for the same text:
Piper shaul, sentence by sentence (`piper_shaul_sent_base.wav`, 32.8 s, 4 s to render).

### English round 2: humanized passage in four engines (2026-11-27)
The author parked Hebrew Fish (too slow for the gain) and asked to improve English: a humanized test passage (rules 2) and a blind set (3).
- Passage: `~/StudyAudio/intonation_test/english_r2/passage.txt`, JY ch. 11 section 1 rewritten to the CONVERSATION rules: 35 turns, 464 words,
  pickup 88%, length variation 0.54, short turns 57%, I/we/you 4.1 per 100 words, 3 why/how questions, opening 49 words: no warnings.
- `picks_up` now also counts reply openers ("Right.", "Okay, and...", "That's it."); with them the four old dialogues score 39-63%, so
  CONV_PICKUP went from 0.60 to 0.75.
- Voice clips for cloning: DailyTalk (CC BY-SA 4.0, two speakers performing everyday dialogues), three relaxed lines per speaker
  (20 s, 18 s), transcribed locally with Canary 180M Flash (audio.cpp `canary_asr`); `english_r2/refs/host_A|B.wav/.txt`.
- Blind set `english_r2/blind/sample_1..4.wav` (RMS-matched, key in `KEY_open_after_listening.txt`). Render times for about 3 min of audio
  (Vulkan, 12 threads): Kokoro ~1.5 min; Qwen3-TTS ~7 min (about 1.9x slower than real time); MOSS-TTSD cloned, whole conversation in one pass,
  15 min (4.7x); Fish cloned, turn by turn, ~30 min (about 9.6x). For 20 min of dialogue: Kokoro ~10 min, Qwen ~40 min, MOSS ~1.6 h, Fish ~3.2 h.
- **Outcome (the author's blind listen, round 10 in `listening-notes.md`):** Qwen3-TTS wins (Vivian "great"; Ryan "a bit confusing":
  his rhythm, and a text heavy on questions and answers). Kokoro: female fine, male bad. Fish and MOSS: flat.
- **Why the cloned voices were flat:** a clone copies the reference clip's tone, and the DailyTalk clips are acted and fairly flat.
  Fish in Hebrew was lively because the shaul clips came from lively radio speech. So cloning is only worth trying with lively,
  unscripted clips (for example, consenting friends from radio), not read or acted ones.
- **Round 10 follow-ups (2026-11-27):** a male audition (Ryan, Aiden: 3 notes each; Uncle_Fu: 1 note) in `english_r2/male_audition/`.
  The passage with a style note per turn is in `english_r2/turn_notes/`. Qwen is wired into `render_dialogue.py --engine qwen`, which
  uses `--request-sequence`, so one model load covers every turn with its own speaker and note.
  - Speaking rate varies a lot by voice: Aiden 159-183 wpm, Ryan 115-143 wpm. Sample 4 had both hosts at about 130 wpm.
  - Clip sources checked for cloning: AMI meetings (CC BY 4.0, consented speakers) are hesitant meeting talk full of "um", at 16 kHz,
    so they're the wrong tone. Emilia (in-the-wild podcasts) is gated on Hugging Face. Expresso's open "read" config is acted.
    Still needed: a lively clip from the author.

## Gemini TTS request surface (2026-12-09)
Read: aistudio.google.com/docs/speech-generation.md.txt, docs/models/gemini-3.8-flash-tts.md.txt, api-reference/interactions-api
(+ create-interaction). Used: per-turn `speech_metadata.style` kept short and reused (long style text and personas cause drift),
inline audio tags (`<short pause>`, `<breath>`, `<chuckle>`, `<sigh>`...; English even in Hebrew text), `...`/`--` for hesitation,
optional `generation_config.seed` and `speech_config.text_normalization`. Not used: `|reaction|` overlap pipes, CAPS stress (clashes
with prepare_tts acronyms), loud tags, `start_index`/`end_index` style spans, Voice design / replicated voices (multi-speaker takes
prebuilt voices only), `system_instruction` (not documented for TTS). No rate/pitch/volume/language/SSML fields; Hebrew is
auto-detected. Limits: 8,192 input / 16,384 output tokens per request (25 tokens per second of audio); free tier 10 requests a
day for gemini-3.8-flash-tts (the API's own 429 message, 2026-12-09). Details: skills/flow-step7-dialogue.md, WRITING FOR GEMINI.

### Gemini TTS after the free period (2026-12-13, read-only web search, not confirmed by Google)
- Third-party sources (LiteLLM's launch notes, a pricing comparison) say gemini-3.8-flash-tts (released 2026-09-23) is at
  promotional / free pricing **until 2026-12-31**, with Google's standard pricing from 2027-01-01. No official Google statement
  on that date was found; the Google Cloud TTS pricing page shows a free period to 2026-12-31 for the model, but it is unclear
  whether that covers the Gemini API (AI Studio) key the repo uses.
- The quoted prices disagree: OpenRouter $0.50 per million input tokens and $9 per million audio output tokens; one comparison
  $1 input / $18 output (a mirror of it says $12). Audio is 25 tokens per second, so a 25-minute dialogue (about 38,000 output
  tokens) would cost about $0.35-0.70 at those rates; the text input is a few thousand tokens per request.
- A forum report (AI Studio, November 2026) says the free speech quota was cut sharply on 2026-11-03; the API's own 429 message
  on 2026-12-09 said 10 requests a day per key.
- What to do (not done yet): check Google's official pricing page in late December; add a cost estimate to `render_gemini.py`
  (a `--dry-run` that prints requests, characters and an estimated price before anything is sent); if the free tier ends, add a
  row to `decisions.md` (keep Gemini at its price, try gemini-3.8-flash-lite-tts, or a fallback in the cloud-options list above).
- Sources: docs.litellm.ai/blog/gemini_3_8_flash_tts, ai.google.dev/gemini-api/docs/models/gemini-3.8-flash-tts,
  openrouter.ai/google/gemini-3.8-flash-tts, cloud.google.com/text-to-speech/pricing,
  discuss.ai.google.dev/t/ai-studio-generate-speech-gemini-tts-11-3/198051, ai.google.dev/gemini-api/docs/rate-limits.

## Desktop app: AI connection, packaging, updates (2026-12-20, web search, read-only)
Full write-up and links: `design-ui.md` (sections 3-5 and Sources). In short:
- **Claude Desktop extensions (`.mcpb`)**: a zip with a local MCP server and a manifest; installed by double-click, drag-in, or
  Settings -> Extensions -> Install Extension. The extension directory no longer accepts `.mcpb` listings (hand the file out
  ourselves). Uses the user's own Claude plan through Anthropic's app. The non-developer way to connect an agent.
- **Custom connectors (claude.ai, remote MCP)**: paste a URL in Settings -> Connectors (Free plan: one connector). The calls come
  from Anthropic's servers over public HTTPS with no custom port, so a program on the user's PC isn't reachable without a tunnel.
  ChatGPT developer mode is the same model (remote MCP); OpenAI's pages disagree on which plans have it.
- **Subscription login in third-party apps**: not allowed (Anthropic, 2026; read through secondary sources): products use API keys.
- **Prefilled chat links**: `claude://claude.ai/new?q=` opens Claude Desktop with up to about 14,000 characters prefilled
  (official); the web `claude.ai/new?q=` is reported broken.
- **Gemini text on the free tier**: limits per project, shown only in AI Studio; third-party reports say about 20 requests a day
  for the newest Flash. Free-tier text may be used by Google.
- **PyInstaller**: one-folder mode recommended by its maintainers; one-file unpacks to temp on each start and is flagged by
  antivirus tools more often; signing is the lasting fix. Measured here: imageio-ffmpeg's ffmpeg 105 MB, the Tesseract install 95 MB.
- **Licences**: PyMuPDF is AGPL-3.0 (bundling it makes the app AGPL); ffmpeg GPL or LGPL by build; Tesseract Apache-2.0.
- **Updates**: Velopack (installer, portable, deltas, GitHub Releases source, official Python package published as dev builds on
  PyPI). GitHub REST API: 60 unauthenticated calls an hour per IP; private release assets need a token (so a private repo needs
  a public releases-only repo for non-developer users). PyUpdater is no longer maintained; tufup not researched further.

## Desktop app: installer size and bug reports (2026-12-20, measured on a test PC + web search, read-only)
- **Compressed sizes** (LZMA2 preset 9 solid / zip deflate-9, MB): Python runtime 6.6 / 9.1, PyMuPDF core 14.3 / 19.5, OpenCV
  31.3 (19.1 without `opencv_videoio_ffmpeg`), numpy 7.2, lxml + python-docx 2.2, symspellpy 2.0 (0.5 without the bigram list),
  ffmpeg 26.7. Totals and trims: `design-ui.md` section 9.
- **PyMuPDF 2.2** requires `pymupdf-layout`, `pymupdf4llm`, onnxruntime, networkx, pyyaml, psutil, tabulate (46.5 MB LZMA);
  `import pymupdf` loads none of them.
- **Velopack** packages are zip files: the first download is about 40% bigger than an LZMA installer; its setup has no wizard pages.
- **Bug-report channels**: GitHub prefilled issue URLs (title, body, labels, template, issue-form fields; 414 when too long; the user
  must be signed in); Google Forms accepts an anonymous POST to `formResponse` (unofficial; breaks if the form needs sign-in);
  Sentry free plan 5,000 errors a month, retention 14 or 30 days (sources disagree), the Python SDK sends stack-frame local
  variables by default; Web3Forms 250 and Formspree 50 submissions a month free.
