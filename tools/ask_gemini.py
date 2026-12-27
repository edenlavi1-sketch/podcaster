#!/usr/bin/env python3
"""Auto prompt (design-embedded-ai.md): send a prompt to Gemini with the user's own key (the audio's key) and save the answer,
so nobody copies a prompt into a chat and pastes the answer back.

One conversation per JSON file (CHAT): a list of {"role": "user" | "model", "text": ...}. Each run adds the prompt and the
answer to it, so an improvement request continues the conversation the script was written in, as a chat would.

  python tools/ask_gemini.py --chat w/auto/script.json --prompt-file p.txt --out answer.txt

Keys: GEMINI_API_KEY, GEMINI_API_KEY_2... (as render_gemini.py); a key whose daily limit is used up hands over to the next.
Model: GEMINI_TEXT_MODEL, else the newest Flash model the key can use (the free tier; the audio model is another model with
its own limits). Standard library only."""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).parent


def _render_gemini():
    """render_gemini.py's call(): retries on network drops and 429/5xx, DailyLimit on a used-up day, keys from .env."""
    spec = importlib.util.spec_from_file_location("render_gemini_ask", HERE / "render_gemini.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RG = _render_gemini()
API = RG.API
CONTINUE = ("Your answer was cut off by the length limit. Continue exactly where you stopped: no repeat, no preface, "
            "the same format.")
MAX_CONTINUES = 3
SKIP = re.compile(r"tts|image|embed|live|audio|vision|aqa|imagen|veo|learnlm|gemma|robotics|computer|thinking-exp|lite|nano",
                  re.I)


def pick_model(models: list[dict]) -> str:
    """The model for writing: gemini-flash-latest when offered (Google keeps it on the current Flash), else the highest
    numbered stable gemini-N-flash, else a preview Flash, else any text model. MODELS: the API's model list."""
    names = [m["name"].split("/", 1)[-1] for m in models if "generateContent" in (m.get("supportedGenerationMethods") or [])]
    names = [n for n in names if not SKIP.search(n)]
    if not names:
        raise SystemExit("Gemini: this key can't use any text model (the model list had none)")
    if "gemini-flash-latest" in names:
        return "gemini-flash-latest"

    def version(n: str) -> tuple:
        m = re.match(r"gemini-(\d+(?:\.\d+)?)-", n)
        return (float(m.group(1)) if m else 0.0,)
    for pattern in (r"gemini-\d+(?:\.\d+)?-flash$", r"gemini-\d+(?:\.\d+)?-flash-preview(?:-[\w-]+)?$", r"flash"):
        found = [n for n in names if re.search(pattern, n)]
        if found:
            return max(found, key=version)
    return max(names, key=version)


def list_models(key: str) -> list[dict]:
    req = urllib.request.Request(f"{API}/models?pageSize=1000", headers={"x-goog-api-key": key})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read()).get("models") or []
    except urllib.error.HTTPError as e:
        raise SystemExit(f"Gemini API error {e.code}: {e.read().decode(errors='replace')[:300]}")
    except (urllib.error.URLError, OSError) as e:
        raise SystemExit(f"Gemini API: no connection ({getattr(e, 'reason', e)})")


def request_body(chat: list[dict]) -> dict:
    return {"contents": [{"role": m["role"], "parts": [{"text": m["text"]}]} for m in chat]}


def answer_of(resp: dict) -> tuple[str, str]:
    """(the answer's text, why it ended: STOP, MAX_TOKENS, SAFETY...). A blocked prompt has no candidate at all."""
    cands = resp.get("candidates") or []
    if not cands:
        why = (resp.get("promptFeedback") or {}).get("blockReason") or "no answer"
        raise SystemExit(f"Gemini refused the prompt ({why})")
    c = cands[0]
    parts = (c.get("content") or {}).get("parts") or []
    text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
    return text, c.get("finishReason") or "STOP"


class Keys:
    """The keys in order: one is used until its daily limit is reached, then the next."""

    def __init__(self, keys: list[str]):
        self.keys, self.i = keys, 0

    def call(self, url: str, body: dict) -> dict:
        reset = ""
        while self.i < len(self.keys):
            try:
                return RG.call(url, self.keys[self.i], body)
            except RG.DailyLimit as e:
                reset = e.args[0] if e.args else ""
                self.i += 1
                if self.i < len(self.keys):
                    print(f"  key {self.i} of {len(self.keys)}: daily limit reached, switching to key {self.i + 1}", flush=True)
        n = len(self.keys)
        raise SystemExit(f"Gemini's daily limit for writing is used up on {'the key' if n == 1 else f'all {n} keys'}"
                         + (f" (resets in {reset})" if reset else "") + ". Try again after the reset, or copy the prompt "
                         "into a chat by hand.")


def ask(chat: list[dict], prompt: str, keys: Keys, model: str) -> str:
    """Adds PROMPT and the answer to CHAT (in place) -> the answer. An answer cut off by the length limit is continued in the
    same conversation and joined."""
    url = f"{API}/models/{model}:generateContent"
    chat.append({"role": "user", "text": prompt})
    pieces: list[str] = []
    for round_ in range(MAX_CONTINUES + 1):
        t0 = time.time()
        text, why = answer_of(keys.call(url, request_body(chat)))
        pieces.append(text)
        chat.append({"role": "model", "text": text})
        print(f"  {len(text.split()):,} words in {time.time() - t0:.0f} s ({why})", flush=True)
        if why != "MAX_TOKENS" or round_ == MAX_CONTINUES:
            break
        print("  cut off by the length limit: asking Gemini to continue", flush=True)
        chat.append({"role": "user", "text": CONTINUE})
    if why not in ("STOP", "MAX_TOKENS"):
        raise SystemExit(f"Gemini stopped before the end ({why}): try again, or copy the prompt into a chat by hand")
    answer = "".join(pieces).strip()
    if not answer:
        raise SystemExit("Gemini sent back an empty answer: try again")
    return answer


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--chat", required=True, help="the conversation (JSON); made when missing")
    ap.add_argument("--prompt-file", required=True)
    ap.add_argument("--out", required=True, help="the answer is written here")
    ap.add_argument("--model", default=None, help="default: GEMINI_TEXT_MODEL, else the newest Flash the key can use")
    a = ap.parse_args()
    keys = RG.read_keys()
    chat_f = Path(a.chat)
    chat = json.loads(chat_f.read_text(encoding="utf-8")) if chat_f.is_file() else []
    prompt = Path(a.prompt_file).read_text(encoding="utf-8-sig")
    model = a.model or RG.os.environ.get("GEMINI_TEXT_MODEL") or pick_model(list_models(keys[0]))
    print(f"Sending the prompt to Gemini ({model}, {len(prompt):,} characters"
          + (f", message {sum(m['role'] == 'user' for m in chat) + 1} of this conversation" if chat else "") + ")", flush=True)
    answer = ask(chat, prompt, Keys(keys), model)
    chat_f.parent.mkdir(parents=True, exist_ok=True)
    chat_f.write_text(json.dumps(chat, ensure_ascii=False, indent=1), encoding="utf-8")
    Path(a.out).write_text(answer + "\n", encoding="utf-8")
    print(f"Answer saved ({len(answer.split()):,} words)", flush=True)


if __name__ == "__main__":
    try:
        main()
    except SystemExit as e:
        if e.code not in (None, 0) and not isinstance(e.code, int):
            print(e.code, flush=True)   # the reason on the job's last line, where the page shows it
            sys.exit(1)
        raise
