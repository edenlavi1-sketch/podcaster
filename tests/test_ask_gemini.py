"""Tests for tools/ask_gemini.py (Auto prompt, design-embedded-ai.md): the model it picks, the answer it reads, an answer cut
off by the length limit continued in the same conversation, a used-up key handing over to the next. No request is sent.
Run: python -m unittest tests.test_ask_gemini -v"""
import importlib.util
import os
import unittest
from pathlib import Path

os.environ.setdefault("GEMINI_API_KEY", "AIzaFAKE-test-key")   # render_gemini.py reads .env at import; never a real key here
TOOLS = Path(__file__).parent.parent / "tools"
spec = importlib.util.spec_from_file_location("ask_gemini", TOOLS / "ask_gemini.py")
ag = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ag)


def model(name, *methods):
    return {"name": f"models/{name}", "supportedGenerationMethods": list(methods or ["generateContent"])}


def reply(text, why="STOP"):
    return {"candidates": [{"content": {"parts": [{"text": text}]}, "finishReason": why}]}


class FakeKeys:
    def __init__(self, *responses):
        self.responses, self.bodies = list(responses), []

    def call(self, url, body):
        self.bodies.append(body)
        return self.responses.pop(0)


class PickModel(unittest.TestCase):
    def test_flash_latest_first(self):
        self.assertEqual(ag.pick_model([model("gemini-9-pro"), model("gemini-flash-latest"), model("gemini-3.8-flash")]),
                         "gemini-flash-latest")

    def test_newest_stable_flash_never_the_audio_or_lite_models(self):
        models = [model("gemini-3.8-flash-tts"), model("gemini-3.8-flash-lite"), model("gemini-3.5-flash"),
                  model("gemini-3.8-flash"), model("gemini-4.0-flash-preview-11-2026"), model("text-embedding-9", "embedContent")]
        self.assertEqual(ag.pick_model(models), "gemini-3.8-flash")

    def test_preview_flash_when_no_stable_one(self):
        self.assertEqual(ag.pick_model([model("gemini-4.0-flash-preview-11-2026"), model("gemini-3.8-pro")]),
                         "gemini-4.0-flash-preview-11-2026")

    def test_no_text_model(self):
        with self.assertRaises(SystemExit):
            ag.pick_model([model("gemini-3.8-flash-tts"), model("text-embedding-9", "embedContent")])


class Ask(unittest.TestCase):
    def test_answer_and_conversation(self):
        chat = [{"role": "user", "text": "the first prompt"}, {"role": "model", "text": "TITLE: x\n[B0]\nA: hi"}]
        keys = FakeKeys(reply("TITLE: x\n[B0]\nA: hello"))
        self.assertEqual(ag.ask(chat, "fix it", keys, "gemini-3.8-flash"), "TITLE: x\n[B0]\nA: hello")
        self.assertEqual([m["role"] for m in chat], ["user", "model", "user", "model"])
        sent = keys.bodies[0]["contents"]
        self.assertEqual([c["role"] for c in sent], ["user", "model", "user"])   # the whole conversation goes each time
        self.assertEqual(sent[-1]["parts"][0]["text"], "fix it")

    def test_cut_off_answer_is_continued_and_joined(self):
        chat = []
        keys = FakeKeys(reply("[B0]\nA: first half, ", "MAX_TOKENS"), reply("second half.\n"))
        self.assertEqual(ag.ask(chat, "write", keys, "m"), "[B0]\nA: first half, second half.")
        self.assertEqual(keys.bodies[1]["contents"][-1]["parts"][0]["text"], ag.CONTINUE)

    def test_thoughts_are_not_the_answer(self):
        resp = {"candidates": [{"content": {"parts": [{"text": "thinking...", "thought": True}, {"text": "the answer"}]},
                                "finishReason": "STOP"}]}
        self.assertEqual(ag.answer_of(resp), ("the answer", "STOP"))

    def test_refused_or_stopped_early(self):
        with self.assertRaises(SystemExit):
            ag.answer_of({"promptFeedback": {"blockReason": "SAFETY"}})
        with self.assertRaises(SystemExit):
            ag.ask([], "write", FakeKeys(reply("half", "SAFETY")), "m")

    def test_used_up_key_hands_over_to_the_next(self):
        calls = []

        def fake_call(url, key, body):
            calls.append(key)
            if key == "k1":
                raise ag.RG.DailyLimit("3h")
            return reply("ok")
        real, ag.RG.call = ag.RG.call, fake_call
        try:
            self.assertEqual(ag.Keys(["k1", "k2"]).call("u", {}), reply("ok"))
            self.assertEqual(calls, ["k1", "k2"])
            with self.assertRaises(SystemExit) as e:
                ag.Keys(["k1"]).call("u", {})
            self.assertIn("resets in 3h", str(e.exception.code))
        finally:
            ag.RG.call = real


if __name__ == "__main__":
    unittest.main()
