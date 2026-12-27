# Embedded AI: the app talks to the AI itself (branch `embedded-ai`, from beta)

## The problem
Every mode has the same loop: copy the prompt (or save it as a file when it is too long to paste, over 32,000
characters), paste or attach it in a new AI chat, wait, copy the whole answer, paste it back. Improvement requests have to go
to *the same* chat. Lesson prep has one ideas prompt per file, each with its own answer. Users complain about this:
saving and attaching files, cut-off pastes, the wrong chat, a lost chat.

## The idea
Each user connects one AI provider in Settings. Every "Copy the prompt" step gets a **Send to AI** button: the app sends
the prompt, shows progress, and saves the answer where a pasted answer goes today. The check, the improvement requests and
the audio then run as they do now. Copy/paste stays as the fallback (no key set, the provider refused, the user prefers it).

## How users connect: API keys, not chat logins
Third-party apps can't use a consumer chat subscription (Claude Pro, ChatGPT Plus, Gemini Advanced): the providers offer no
login for that, and their terms forbid reusing the chat apps' sign-in. What works is an **API key** the user makes once:

| Provider | Where the key comes from | Cost to the user | Notes |
|---|---|---|---|
| Gemini | Google AI Studio (the same key the app already uses for the audio) | free tier, then pay as you go | nothing new to set up: zero extra steps for current users |
| Claude | Claude Console (platform.claude.com) | pay as you go, prepaid credit | best writing quality |
| OpenAI | OpenAI Platform | pay as you go, prepaid credit | |

Gemini first: every user already has that key, so most users get Send to AI with no new setup.

## Built (first version, 2026-12-27): Gemini only, the audio's key
The author's choices: Gemini only for now; each user's own key, the same one the audio uses; the button is called
**Auto prompt**, with an (i) that says it uses the user's Gemini key, the same one that makes the audio.

- `tools/ask_gemini.py` (standard library only, nothing downloaded): sends a prompt with the whole conversation so far,
  writes the answer, adds both to the conversation file. Retries and key hand-over come from `render_gemini.py`'s `call()`
  (network drops, 429/5xx; a key whose daily limit is used up hands over to the next). An answer cut off by the length
  limit is continued in the same conversation and joined (up to 3 times). Model: `GEMINI_TEXT_MODEL`, else
  `gemini-flash-latest` when the key offers it, else the newest stable Flash (never the TTS, image or Lite models).
- `app/server.py`: the `auto` action (`what`: script, improve, ideas). The answer is saved through the same paths as a
  pasted one (`save`, `ideas_save`), so the title, the check and the improvement rounds are unchanged. Conversations live
  in the podcast folder, `auto/script.json` and `auto/ideas_Dk.json`. An improvement round on a script that came from a
  chat by hand starts the conversation from the prompt and that script. `App.start(after=...)` runs the save once the
  Gemini job has ended; the job shows as running until then, so the page sees no gap.
- Quick mode: a podcast started with **Settings -> Auto prompt** on (the default) and a key sends its prompt by itself, and
  sends the check's findings back, up to `ROUND_LIMIT` rounds. Podcasts started before have no mark and still wait for the
  user, so no old podcast spends requests by surprise.
- The page: an **Auto prompt** button before Copy the prompt in the script step, the improve step, quick mode, and each
  lesson ideas prompt (that prompt, then any other without an answer). Copy and paste stays next to it for any other chat.

Measured: one short request on 2026-12-27 went through only after Gemini's "503 overloaded" answers were retried (about 7
minutes in all). The retries handle it, but a long wait is possible at busy times.

## Not yet
- Claude and OpenAI keys (parked: Gemini first, everyone already has that key).
- A lesson's ideas fix requests (the per-chat fix requests on beta) have no Auto prompt yet.
- Falling back to another Flash model when one stays overloaded.
