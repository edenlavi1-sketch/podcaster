"""The app's local web server (design-ui.md sections 1 and 2): the UI in app/ui, and a JSON API that runs the repo's tools
unchanged, as child processes, with the environment of app/appenv.py. Standard library only.

Listens on 127.0.0.1 only, on a free port; every /api call needs the session token the page got in its address.
One tool job runs at a time; its printed lines are kept for the page to poll; Cancel ends it and everything it started.
"""
from __future__ import annotations

import hashlib
import json
import mimetypes
import os
import platform
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import appenv  # noqa: E402
import audio_plan  # noqa: E402
import chapters  # noqa: E402
import semesters  # noqa: E402
import extras  # noqa: E402
import store  # noqa: E402

UI = HERE / "ui"
NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0   # CREATE_NO_WINDOW: no console windows popping up
# macOS and Linux: each job in its own process group, so Cancel can end the whole tree (run_pipeline.py, uv, the tool it started)
OWN_GROUP = sys.platform != "win32"
OS_NAME = {"win32": "windows", "darwin": "mac"}.get(sys.platform, "linux")   # the page words a few things per system
SOURCE_KINDS = (".pdf", ".docx", ".pptx", ".txt")
MAX_LINES = 5000


# ---------------------------------------------------------------- jobs
class Job:
    def __init__(self, title: str, cmd: list[str], cwd: Path, env: dict, then=None):
        self.id = secrets.token_hex(4)
        self.title, self.cmd, self.lines, self.code = title, cmd, [], None
        self.started, self.ended, self.cancelled = time.time(), None, False
        self.steps = [(cmd, then)]
        self.proc = None
        self.cwd, self.env = cwd, env

    def chain(self, cmd: list[str], then=None) -> "Job":
        """Another command after this one, run only if this one succeeds."""
        self.steps.append((cmd, then))
        return self

    def run(self) -> None:
        for cmd, then in self.steps:
            if self.cancelled:
                break
            self.lines.append("$ " + " ".join(Path(c).name if i < 2 else c for i, c in enumerate(cmd)))
            try:
                self.proc = subprocess.Popen(cmd, cwd=self.cwd, env=self.env, stdout=subprocess.PIPE,
                                             stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, creationflags=NO_WINDOW,
                                             start_new_session=OWN_GROUP)
            except OSError as e:
                self.lines.append(f"ERROR could not start: {e}")
                self.code = -1
                break
            if self.cancelled:   # cancelled while it was starting (the app closing at once): end it too
                self.cancel()
            for raw in iter(self.proc.stdout.readline, b""):
                self.lines.append(raw.decode("utf-8", "replace").rstrip("\r\n"))
                if len(self.lines) > MAX_LINES:
                    del self.lines[: len(self.lines) - MAX_LINES]
                if getattr(self, "on_line", None):
                    try:
                        self.on_line(self, self.lines[-1])
                    except Exception:   # a hook must never break a job
                        pass
            self.code = self.proc.wait()
            if then and (self.code == 0 or getattr(then, "always", False)):
                then(self)
            if self.code != 0:
                break
        if self.cancelled:
            self.code = self.code if self.code not in (None, 0) else -2
            self.lines.append("Cancelled.")
        # Auto prompt: the answer is saved (and its check started) by App.job_ended once this job has ended; until then
        # the job still shows as running, so the page doesn't see a gap between the two
        self.handing_off = self.code == 0 and not self.cancelled and getattr(self, "after", None) is not None
        self.ended = time.time()
        if getattr(self, "on_end", None):
            try:
                self.on_end(self)
            except Exception:   # a hook must never break a job
                pass
        self.handing_off = False

    def cancel(self) -> None:
        self.cancelled = True
        if self.proc and self.proc.poll() is None:
            if sys.platform == "win32":   # the whole tree: run_pipeline.py, uv.exe, the tool it started
                subprocess.run(["taskkill", "/PID", str(self.proc.pid), "/T", "/F"], capture_output=True,
                               creationflags=NO_WINDOW)
            else:   # its process group (OWN_GROUP): the tools it started too
                import signal
                try:
                    os.killpg(self.proc.pid, signal.SIGKILL)
                except OSError:
                    self.proc.kill()

    def state(self, since: int = 0) -> dict:
        return {"id": self.id, "title": self.title, "running": self.ended is None or getattr(self, "handing_off", False),
                "code": self.code,
                "where": getattr(self, "where", {}),
                "cancelled": self.cancelled, "lines": self.lines[since:], "next": len(self.lines),
                "seconds": round((self.ended or time.time()) - self.started), "eta": audio_eta_left(self)}


class App:
    def __init__(self):
        self.token = secrets.token_urlsafe(24)
        self.jobs: dict[str, Job] = {}
        self.current: Job | None = None
        self.download: Job | None = None   # the extra tools' download, beside the tool jobs
        self.phone = None                   # the second server for a phone on the home network (Settings)
        self.phone_token = self.phone_url = ""
        self.lock = threading.Lock()
        self.next_where: dict = {}   # the step and podcast the next job belongs to (the page shows a failure there)
        self.updates = Updates()
        self.session = secrets.token_hex(6)   # this run of the app: audio marked with another one was cut off by closing it
        self.stopping = False                 # the app is closing: a job it stops is resumed on the next start

    # ---- places
    def output(self) -> Path:
        out = Path(store.load()["output_dir"]).expanduser()
        out.mkdir(parents=True, exist_ok=True)
        return out

    def work(self, name: str) -> Path:
        w = (self.output() / name).resolve()
        if w.parent != self.output().resolve() or not w.is_dir():
            raise LookupError(f"no work folder named {name!r}")
        return w

    def dialogue_file(self, w: Path) -> Path:
        """The script the chat writes and the check reads: the two-host dialogue, or a Summary podcast's written summary
        (the modes, beta; a summary is read, not made into audio)."""
        lang = store.load()["podcast_lang"]
        if meta(w).get("kind") == "summary":
            return summary_file(w, lang)
        if meta(w).get("kind") == "find":   # Find in sources: the chat's verdicts, points and answer
            return find_file(w)
        return w / "dialogue" / DIALOGUE_FILE.get(lang, DIALOGUE_FILE["he"])

    # ---- quick mode runs here, not in the page: it goes on while the page is closed
    def quick_next(self, w: Path) -> tuple[str, dict] | None:
        """The next step of a quick podcast that needs no one, or None (the user's turn, waiting, finished, failed)."""
        m = meta(w)
        if m.get("mode") != "quick" or m.get("quick_failed") or m.get("kind", "single") != "single":
            return None   # quick mode is the single-file flow's; a mode not picked yet, a lesson or a summary has its own steps
        d = self.detail(w)
        if not d["has_text"]:
            if not d["upload"]:
                return None
            return ("reuse_from", {"source": d["same_as"]["name"]}) if d["same_as"] else ("import", {"repair": True})
        if not d["has_prompt"]:
            return ("prompt", {})
        auto = bool(m.get("auto")) and bool(store.keys())   # Auto prompt: set when the podcast was started (design-embedded-ai.md)
        if not d["has_dialogue"]:
            return ("auto", {"what": "script"}) if auto else None
        if not d["check"]:
            return ("check", {})
        if auto and d["check"]["errors"] and not m.get("anyway") and (m.get("rounds") or 0) < ROUND_LIMIT:
            return ("auto", {"what": "improve"})   # the same conversation fixes what the check found, as a user would ask
        if ((d["check"]["errors"] or d["check"].get("short")) and not m.get("anyway")) or d["final"] or not store.keys():
            return None
        pair = term_pair(w)
        if pair and pair not in store.load()["term_pairs"]:
            return None   # the user's choice for translated terms comes first (the page asks for it)
        if (m.get("quota_until") or 0) > time.time():   # the notes hold null once a wait is over (a crash on "Try again", 2026-12-23)
            return None
        return ("audio", {"fit": True})   # more than today's requests left: the whole sections that fit, the rest later

    def advance(self, w: Path | None = None) -> None:
        """Start the next automatic step: of W, else of the first podcast that has one (audio cut off when the app closed,
        quick mode, or audio stopped by the daily limit whose reset has passed). Does nothing while a tool job runs."""
        if self.current and self.current.ended is None:
            return
        works = [w] if w else [d for d in self.output().iterdir() if d.is_dir() and not d.name.startswith(".")]
        for x in works:
            m = meta(x)
            cut = m.get("audio_job")
            if cut and cut.get("session") != self.session:   # the app closed while this audio was made (tbd.md S5)
                set_meta(x, audio_job=None, audio_resumed=time.time())
                step = ("audio", cut.get("body") or {})
            elif m.get("quota_until") and m["quota_until"] <= time.time() and not m.get("final"):
                set_meta(x, quota_until=None)
                step = ("audio", {"fit": True})
            else:
                step = self.quick_next(x)
            if step:
                try:
                    self.run_action(x, *step)
                except RuntimeError:   # another job got in first: the next tick tries again
                    pass
                except (ValueError, LookupError):   # e.g. the keys were removed meanwhile: the page shows the step as it is
                    continue
                return

    def job_line(self, job: "Job", line: str) -> None:
        """Each printed line of a job. Audio requests are counted as they are sent (Settings, the audio step), so the count
        holds even when the app is closed in the middle of the audio. Also when each request started and ended (the timer)."""
        if job.title == "Making the audio":
            if REQUEST_LINE.match(line):
                job.req_started = time.time()
            elif REQ_DONE.match(line):
                job.req_done_at = time.time()
        if job.title != "Making the audio" or not (REQUEST_LINE.match(line) or SWITCH_LINE.match(line)
                                                   or "daily request limit is used up" in line
                                                   or line.startswith("Gemini API error 4")):
            return
        keys = store.keys()
        now = requests_by_key(job.lines, len(keys))
        before = getattr(job, "counted", [(0, False)] * len(now))
        for key, (used, full), (used0, full0) in zip(keys, now, before):
            if used != used0 or full != full0:
                usage_add(key, used - used0, full and not full0)
        job.counted = now

    def job_ended(self, job: "Job") -> None:
        w_name = (job.where or {}).get("work")
        if not w_name:
            return
        w = self.output() / w_name
        if not w.is_dir():
            return
        if getattr(job, "handing_off", False) and not self.stopping:   # Auto prompt: Gemini's answer, saved as a pasted one
            try:
                job.after(job)
            except (ValueError, LookupError, RuntimeError) as e:
                job.lines.append(AUTO_SAVE_ERRORS.get(str(e), f"Gemini's answer could not be saved ({e})."))
                job.code = 1
        if job.title == "Making the audio":
            timing_add([int(m.group(1)) for ln in job.lines if (m := REQ_DONE.match(ln))])
        if job.title == "Making the audio" and not self.stopping:   # ended here, not cut off by closing the app
            set_meta(w, audio_job=None, audio_resumed=None)
        text = "\n".join(job.lines[-30:])
        if job.title == "Making the audio" and job.code and "daily request limit is used up" in text:
            set_meta(w, quota_until=quota_reset(text))   # finished by itself after Google's reset (the scheduler)
        elif job.code and not job.cancelled and job.title != "Checking the script" and meta(w).get("mode") == "quick":
            set_meta(w, quota_failed=None, quick_failed=True)   # a real failure: quick mode stops, the page shows it
        if job.code == 0 or job.title == "Checking the script":
            threading.Timer(0.3, self.advance, args=(w,)).start()

    def scheduler(self) -> None:
        """Every minute: resume audio after a daily-limit reset, and any quick podcast left waiting (e.g. after a restart)."""
        while True:
            try:
                self.advance()
            except Exception:
                pass
            time.sleep(60)

    def token_ok(self, token: str) -> bool:
        return bool(token) and (secrets.compare_digest(token, self.token)
                                or bool(self.phone_token) and secrets.compare_digest(token, self.phone_token))

    def phone_on(self) -> str:
        """A second server on the home network, for a phone on the same Wi-Fi, with its own token (shown as a QR code)."""
        if self.phone:
            return self.phone_url
        self.phone_token = secrets.token_urlsafe(24)
        self.phone = ThreadingHTTPServer(("0.0.0.0", 0), make_handler(self))
        threading.Thread(target=self.phone.serve_forever, daemon=True).start()
        self.phone_url = f"http://{lan_ip()}:{self.phone.server_address[1]}/#t={self.phone_token}"
        return self.phone_url

    def phone_off(self) -> None:
        if self.phone:
            self.phone.shutdown()
            self.phone.server_close()
        self.phone, self.phone_token, self.phone_url = None, "", ""

    def close(self) -> None:
        """The app is closing (Quit, an update's restart): stop the running job and everything it started. An audio job
        stopped here keeps its mark (audio_job in the podcast's notes), so the next start makes it again: every finished
        request is in the cache, so only the rest is sent. The request in flight is lost (Google counts it)."""
        self.stopping = True
        self.phone_off()
        job = self.current
        if job and job.ended is None:
            job.cancel()
            for _ in range(50):   # its end hook must see self.stopping before the process goes
                if job.ended is not None:
                    break
                time.sleep(0.1)

    def run_action(self, w: Path, action: str, b: dict) -> "Job":
        return _run_action(self, w, action, b)

    def env(self) -> dict:
        """The tools' environment: app/appenv.py, the keys, and the extras' variables (AUDIOCPP_CLI...)."""
        env = appenv.tool_env(output=self.output(), keys=store.keys())
        env.update(extras.env_vars())
        return env

    # ---- jobs
    def start(self, title: str, cmd: list[str], cwd: Path, then=None, extra: list | None = None,
              background: bool = False, after=None) -> Job:
        """One tool job at a time (self.current). A background job (the extra tools' download) has its own slot, so the
        user can go on, and the tools run, while it downloads. AFTER(job): run once the job has ended well, when another
        job may start (Auto prompt saves the answer and starts its check there; job_ended)."""
        with self.lock:
            slot = self.download if background else self.current
            if slot and slot.ended is None:
                raise RuntimeError(f"busy: {slot.title} is still running")
            job = Job(title, cmd, cwd, self.env(), then)
            job.where, self.next_where = self.next_where, {}
            job.on_end = self.job_ended
            job.on_line = self.job_line
            if after:
                job.after = after
            for c in extra or []:   # a command, or (command, then)
                job.chain(*c) if isinstance(c, tuple) else job.chain(c)
            self.jobs[job.id] = job
            if background:
                self.download = job
            else:
                self.current = job
        threading.Thread(target=job.run, daemon=True).start()
        return job

    # ---- what the page shows
    def works(self) -> list[dict]:
        out = []
        for d in sorted(self.output().iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
            if d.is_dir() and not d.name.startswith(".") and any((d / n).exists() for n in
                                                                  ("clean", "dialogue", "flow", "source.txt", "source_he.txt", "_upload")):
                out.append(self.summary(d))
        return out

    def summary(self, w: Path) -> dict:
        para = w / "clean" / "paragraphs.json"
        n_para = 0
        if para.is_file():
            try:
                n_para = len(json.loads(para.read_text(encoding="utf-8")))
            except (ValueError, TypeError):
                pass
        dlg = self.dialogue_file(w)
        audio = sorted(a for a in (w / "audio_dialogue").glob("*.mp3") if a.name not in ("sample.mp3", PART)) if (w / "audio_dialogue").is_dir() else []
        upload = sorted((w / "_upload").glob("*")) if (w / "_upload").is_dir() else []
        m = meta(w)
        sample = (m.get("sample") if m.get("sample") and (w / "audio_dialogue" / m["sample"]).is_file()
                  and m.get("sample_script") == script_sha(dlg) else None)   # a changed script: the sample no longer fits
        part = m.get("part") if (m.get("part") and not m.get("final") and (w / "audio_dialogue" / PART).is_file()
                                 and m["part"].get("script") == script_sha(dlg)) else None   # the audio made so far (M11)
        return {"name": w.name, "modified": w.stat().st_mtime, "paragraphs": n_para, "title": m.get("title"), "sample": sample,
                "rating": m.get("rating"), "rating_comment": m.get("rating_comment"),
                "course": m.get("course"), "tags": m.get("tags") or [], "listened": bool(m.get("listened")),
                "semester": semesters.of_podcast(m, w),
                "copied_to": m.get("copied_to"), "quota_until": m.get("quota_until"), "quick_failed": bool(m.get("quick_failed")),
                "anyway": bool(m.get("anyway")), "part": part, "rounds": m.get("rounds") or 0, "round_limit": ROUND_LIMIT,
                "audio_running": bool(m.get("audio_job")), "audio_resumed": m.get("audio_resumed"),
                "final": m.get("final") if m.get("final") and (w / m["final"]).is_file() else None,
                "chapters": m.get("chapters") or [],   # the finished podcast's sections, for "jump to" (tbd.md S1)
                "check": m.get("check") if (m.get("check") or {}).get("script_mtime") == (dlg.stat().st_mtime if dlg.is_file() else None) else None,
                "batches": len(list((w / "flow").glob("batch_*.source.md"))) if (w / "flow").is_dir() else 0,
                "has_text": n_para > 0, "has_prompt": prompt_file(w).is_file(),
                "prompt_chars": len(full_prompt(w)) if prompt_file(w).is_file() else 0,
                "has_dialogue": dlg.is_file() and dlg.stat().st_size > 0, "audio": [a.name for a in audio],
                "upload": upload[0].name if upload else None,
                # the modes (beta): none = a podcast made before them (the single-file flow); "new" = the mode is not picked yet
                "kind": m.get("kind") or "single", "files": uploads(w) if m.get("kind") in ("new", "lesson", "find") else None,
                "lesson_read": (w / "multi.json").is_file()}

    def audio_plan(self, w: Path) -> dict | None:
        """The audio requests this podcast needs against the requests left today (tbd.md M11): app/audio_plan.py's fit(),
        plus "left" (all keys), "keys", and the minutes of the whole podcast and of the part that fits. None when it
        can't be told (a class podcast's sections, a script the renderer can't read)."""
        dlg = self.dialogue_file(w)
        if (w / "multi.json").exists() or not dlg.is_file() or meta(w).get("kind") == "summary":   # a summary is read: no audio
            return None
        s = store.load()
        lang = s["podcast_lang"]
        try:
            reqs = audio_plan.requests(audio_text(self, w), lang, s["voice_a"], s["voice_b"],
                                       w / "pronunciations.tsv" if lang == "en" else None, w / "audio_dialogue" / "gemini_parts")
        except (ValueError, OSError):
            return None
        keys = store.keys()
        left = requests_left(keys)
        f = audio_plan.fit(reqs, left)
        f.update(left=left, keys=len(keys), minutes=audio_minutes(f["words"]), part_minutes=audio_minutes(f["part_words"]))
        per = req_seconds()
        f["eta"] = round(f["needed"] * per + after_seconds(f["minutes"]))        # making all of it, in seconds
        f["part_eta"] = round(f["part_needed"] * per + after_seconds(f["part_minutes"]))
        return f

    def detail(self, w: Path) -> dict:
        d = self.summary(w)
        d["source_preview"] = source_preview(w)
        dlg = self.dialogue_file(w)
        d["dialogue"] = dlg.read_text(encoding="utf-8-sig", errors="replace") if dlg.is_file() else ""
        words = len(re.sub(r"\{[^}]*\}|\[[^\]]*\]|^[AB]:", " ", d["dialogue"], flags=re.M).split())
        first_two = re.split(r"^\[B2\]", d["dialogue"], flags=re.M)[0]   # the sample: the opening and the first part
        sample_words = len(re.sub(r"\{[^}]*\}|\[[^\]]*\]|^[AB]:", " ", first_two, flags=re.M).split())
        d["estimate"] = {"words": words, "minutes": audio_minutes(words), "sample_minutes": audio_minutes(sample_words),
                         "requests": max(1, -(-len(d["dialogue"]) // 3500)) if d["dialogue"] else 0}   # render_gemini --chunk-chars 3500
        job = self.current   # a step of this podcast the server started by itself (quick mode, a resume): the page follows it
        d["job_running"] = bool(job and job.ended is None and (getattr(job, "where", None) or {}).get("work") == w.name)
        # translated terms: the language pair and the user's choice. A lesson reads its files into docs/ (no has_text), and
        # the audio step still asks for the choice: without the pair here the page had no box to answer (run, 2026-12-24)
        pair = term_pair(w) if d["has_text"] or d["has_dialogue"] or (w / "multi.json").is_file() else None
        d["terms"] = {"pair": pair, "choice": store.load()["term_pairs"].get(pair) if pair else None,
                      "count": len(meta(w).get("terms") or [])}
        d["audio_plan"] = self.audio_plan(w) if d["has_dialogue"] else None
        if d["audio_plan"]:
            d["estimate"]["requests"] = d["audio_plan"]["total"]
        d["dialogue_file"] = str(dlg.relative_to(w))
        up = w / "_upload" / d["upload"] if d["upload"] else None
        d["pdf"] = pdf_info(up) if up and up.suffix.lower() == ".pdf" else None
        d["review"] = review_summary(w) if d["has_text"] else None   # 1b. Read the text: an OCR'd source only
        d["mode"] = meta(w).get("mode") or "detailed"   # podcasts made before quick mode keep every step
        d["same_as"] = None
        if d["kind"] in ("new", "lesson", "find"):   # several files: each one's kind (a PDF: its pages, scan, Hebrew text)
            d["files_info"] = [{"name": n, "pdf": pdf_info(w / "_upload" / n) if n.lower().endswith(".pdf") else None}
                               for n in d["files"]]
        if d["kind"] == "lesson":
            d["lesson"] = lesson_info(w)
        if d["kind"] == "find":   # Find in sources: the documents, the question, the findings as they are read
            d["find"] = find_info(w)
            d["find_text"] = find_reading(w, d["dialogue"], store.load()["podcast_lang"]) if d["dialogue"] else ""
        if d["kind"] == "summary":   # the summary as it is read: the places in the source instead of the [src: Pn] marks
            d["summary_text"] = reading_text(w, d["dialogue"], store.load()["podcast_lang"]) if d["dialogue"] else ""
            d["summary_notes"] = summary_notes(d["dialogue"], store.load()["podcast_lang"])   # set off on the page
        if not d["has_text"] and d["upload"] and d["kind"] in ("single", "summary"):   # the same file (any name) already read?
            mine = upload_hash(w)
            lib = self.output() / LIBRARY
            places = [*self.output().iterdir(), *(lib.iterdir() if lib.is_dir() else [])]
            for other in places:
                if other != w and other.is_dir() and (other / "clean" / "paragraphs.json").is_file() and upload_hash(other) == mine:
                    m2 = meta(other)
                    d["same_as"] = {"name": (f"{LIBRARY}/{other.name}" if other.parent.name == LIBRARY else other.name),
                                    "title": m2.get("title") or m2.get("source_name") or other.name,
                                    "deleted": other.parent.name == LIBRARY}
                    break
        return d


BIN = ".bin"           # OUTPUT/.bin/<id>: what the user deleted, restorable until "Delete forever" or "Empty the bin"
LIBRARY = ".library"   # OUTPUT/.library/<sha256>: the read article of a deleted podcast, for the same file next time
PART = "part.mp3"      # audio_dialogue/part.mp3: the whole sections made so far when the day's requests didn't cover all


def quota_reset(text: str) -> float:
    """When the daily limit resets: Google's "resets in 5h3m12s" from render_gemini.py's message, else the next midnight in
    California (Google's reset time; taken as 08:00 UTC), plus a few minutes."""
    m = re.search(r"resets in ((?:\d+h)?(?:\d+m)?(?:\d+(?:\.\d+)?s)?)", text)
    if m and m.group(1):
        parts = {u: v for v, u in re.findall(r"(\d+(?:\.\d+)?)([hms])", m.group(1))}
        secs = float(parts.get("h", 0)) * 3600 + float(parts.get("m", 0)) * 60 + float(parts.get("s", 0))
        return time.time() + secs + 300
    now = time.time()
    day = now - now % 86400 + 8 * 3600
    return (day if day > now else day + 86400) + 300


# ---------------------------------------------------------------- requests per key today (Settings, 2026-12-23)
# Google doesn't say how many requests a key has left, so the app counts its own: every audio request render_gemini.py
# prints ("[B1] 9 turns, 3,412 chars -> model"), and every voice sample. The day is Google's: it starts at midnight in
# California (taken as 08:00 UTC, as quota_reset does). A daily-limit error marks the key as used up.
FREE_DAILY = 10                      # free-tier audio requests a day per key's project (gemini-3.8-flash-tts, 2026-12)
REQUEST_LINE = re.compile(r"^\[[^\]]*\] \d+ turns, \d+ chars -> ")
SWITCH_LINE = re.compile(r"^\s*key (\d+) of \d+: daily limit reached, switching to key (\d+)")


def quota_day(now: float | None = None) -> int:
    return int(((time.time() if now is None else now) - 8 * 3600) // 86400)


def key_id(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()[:12]    # the count file never holds a key


def usage_load() -> dict:
    try:
        data = json.loads((store.settings_dir() / "usage.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    return data if data.get("day") == quota_day() else {"day": quota_day(), "keys": {}}


def usage_add(key: str, used: int = 0, full: bool = False) -> None:
    data = usage_load()
    k = data["keys"].setdefault(key_id(key), {"used": 0, "full": False})
    k["used"] = max(0, k["used"] + used)
    k["full"] = k["full"] or full
    (store.settings_dir() / "usage.json").write_text(json.dumps(data), encoding="utf-8")


def requests_by_key(lines: list[str], n_keys: int) -> list[tuple[int, bool]]:
    """(requests sent, daily limit reached) per key, from an audio job's output. A request refused for the daily limit is
    sent again on the next key, so it counts there."""
    used, full, i = [0] * max(1, n_keys), [False] * max(1, n_keys), 0
    for line in lines:
        if REQUEST_LINE.match(line):
            used[i] += 1
        elif m := SWITCH_LINE.match(line):
            k, i = int(m.group(1)) - 1, min(int(m.group(2)) - 1, len(used) - 1)
            full[k], used[k], used[i] = True, max(0, used[k] - 1), used[i] + 1
        elif "daily request limit is used up" in line:
            full[i], used[i] = True, max(0, used[i] - 1)
        elif line.startswith("Gemini API error 4"):   # refused (a key that doesn't work...): not one of the day's requests
            used[i] = max(0, used[i] - 1)
    return list(zip(used, full))


def requests_left(keys: list[str]) -> int:
    """Audio requests left today on all keys, as the app counts them (key_usage)."""
    return sum(0 if k["full"] else max(0, k["limit"] - k["used"]) for k in key_usage(keys))


def key_usage(keys: list[str]) -> list[dict]:
    """Per key, in order: requests used today, the free daily limit, used up or not."""
    data = usage_load()["keys"]
    return [{"used": data.get(key_id(k), {}).get("used", 0), "limit": FREE_DAILY,
             "full": data.get(key_id(k), {}).get("full", False)} for k in keys]


# ---------------------------------------------------------------- how long the audio takes (the timer, 2026-12-23)
# A request's time is learned on this PC: render_gemini.py prints "  250 s of audio in 41 s" after each one; the average of
# the last ones is kept in timing.json (settings). Before any, REQ_SECONDS. After the requests: joining, and the optional
# per-turn levelling (CrisperWhisper, about half the audio's length) and listening check (as the audio step's notes say).
REQ_SECONDS = 30   # README: Gemini takes about 20-30 s a request (measured); the app then learns this PC's own
REQ_DONE = re.compile(r"^\s+\d+ s of audio in (\d+) s")


def req_seconds() -> float:
    try:
        return float(json.loads((store.settings_dir() / "timing.json").read_text(encoding="utf-8"))["request"])
    except (OSError, ValueError, KeyError, TypeError):
        return REQ_SECONDS


def timing_add(times: list[int]) -> None:
    """A moving average of a request's seconds: each new one counts for a tenth."""
    if not times:
        return
    avg = req_seconds() if (store.settings_dir() / "timing.json").is_file() else times[0]
    for x in times:
        avg += (x - avg) / 10
    (store.settings_dir() / "timing.json").write_text(json.dumps({"request": round(avg, 1)}), encoding="utf-8")


AUDIO_WPM = {"en": 150, "he": 122, "ar": 122}   # the audio file's words a minute at 1x, as tools/flow.py AUDIO_WPM (measured:
# a Hebrew lesson, 5,458 words = 44.6 min, 2026-12-24; Gemini speaks English at about 150; Arabic as Hebrew until measured)


def audio_minutes(words: int) -> float:
    """Minutes of audio for WORDS words of script in the podcast's language (the file's own length, at 1x)."""
    return round(words / AUDIO_WPM.get(store.load()["podcast_lang"], AUDIO_WPM["en"]), 1)


def after_seconds(audio_minutes: float, listen_check: bool = False) -> float:
    """Seconds after the last request: joining and mp3, the per-turn levelling, the listening check."""
    ex = {x["id"]: x["installed"] for x in extras.status()}
    secs = 20 + audio_minutes * 2
    if ex.get("audiocpp") and ex.get("crisperwhisper"):
        secs += audio_minutes * 60 * 0.65   # README: CrisperWhisper took about 0.65x real time
    if listen_check:
        secs += audio_minutes * 60 * (0.3 if store.load()["podcast_lang"] == "en" else 1.6)
    return secs


def audio_eta_left(job) -> int | None:
    """Seconds left of an audio job (an estimate), or None when it can't be told."""
    info = getattr(job, "eta_info", None)
    if not info or job.ended is not None:
        return None
    times = [int(m.group(1)) for ln in job.lines if (m := REQ_DONE.match(ln))]
    per = sum(times) / len(times) if times else req_seconds()
    now = time.time()
    left = max(0, info["requests"] - len(times))
    if left:
        running = now - getattr(job, "req_started", job.started) if getattr(job, "req_started", 0) > getattr(job, "req_done_at", 0) else 0
        secs = left * per - min(running, per * 0.9) + info["after"]
    else:
        secs = info["after"] - (now - getattr(job, "req_done_at", job.started))
    return max(15, round(secs))


MAC_NOTIFY = "on run argv\ndisplay notification (item 2 of argv) with title (item 1 of argv)\nend run"


def notify(title: str, text: str) -> None:
    """A Windows notification (toast), through Windows PowerShell; the words go in by environment, never into the script.
    On a Mac, a Notification Center banner through osascript; the words go in as arguments, never into the script."""
    if os.environ.get("PODCASTER_NO_NOTIFY"):
        return
    if sys.platform == "darwin":
        try:
            subprocess.Popen(["/usr/bin/osascript", "-e", MAC_NOTIFY, title, text], stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            pass
        return
    if sys.platform != "win32":
        return
    ps = Path(os.environ.get("WINDIR", r"C:\Windows")) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    script = ("[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] > $null;"
              "$t = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02);"
              "$x = $t.GetElementsByTagName('text'); $x.Item(0).AppendChild($t.CreateTextNode($env:PODCASTER_NT)) > $null;"
              "$x.Item(1).AppendChild($t.CreateTextNode($env:PODCASTER_NB)) > $null;"
              "$id = '{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\\WindowsPowerShell\\v1.0\\powershell.exe';"
              "[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($id).Show([Windows.UI.Notifications.ToastNotification]::new($t))")
    try:
        subprocess.Popen([str(ps), "-NoProfile", "-NonInteractive", "-Command", script], creationflags=NO_WINDOW,
                         env={**os.environ, "PODCASTER_NT": title, "PODCASTER_NB": text})
    except OSError:
        pass


def drive_folder() -> str | None:
    """Google Drive for desktop's "My Drive" (G:\\My Drive or another letter; on a Mac
    ~/Library/CloudStorage/GoogleDrive-ACCOUNT/My Drive), if installed: finished podcasts can be copied there and so reach the
    user's phone, with no Google sign-in inside the app."""
    if sys.platform == "win32":
        candidates = [Path(f"{c}:/My Drive") for c in "GHIJKLMNOPQRSTUVWXYZDEF"]
    else:
        cloud = Path.home() / "Library" / "CloudStorage"
        try:
            candidates = sorted(cloud.glob("GoogleDrive-*/My Drive")) if cloud.is_dir() else []
        except OSError:
            candidates = []
    candidates += [Path.home() / "Google Drive" / "My Drive", Path.home() / "Google Drive"]
    for c in candidates:
        try:
            if c.is_dir():
                return str(c)
        except OSError:
            continue
    return None


def lan_ip() -> str:
    """This PC's address on the home network (no packet is sent)."""
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


# ---------------------------------------------------------------- voices: Gemini's, with a sample made once and kept
VOICES = [   # Google's own one-word description of each (Gemini TTS); the first eight suit calm study listening
    ("Sulafat", "warm"), ("Achird", "friendly"), ("Vindemiatrix", "gentle"), ("Charon", "informative"), ("Achernar", "soft"),
    ("Iapetus", "clear"), ("Despina", "smooth"), ("Sadaltager", "knowledgeable"),
    ("Kore", "firm"), ("Puck", "upbeat"), ("Zephyr", "bright"), ("Aoede", "breezy"), ("Leda", "youthful"), ("Orus", "firm"),
    ("Fenrir", "excitable"), ("Callirrhoe", "easy-going"), ("Autonoe", "bright"), ("Enceladus", "breathy"),
    ("Umbriel", "easy-going"), ("Algieba", "smooth"), ("Erinome", "clear"), ("Algenib", "gravelly"),
    ("Rasalgethi", "informative"), ("Laomedeia", "upbeat"), ("Alnilam", "firm"), ("Schedar", "even"), ("Gacrux", "mature"),
    ("Pulcherrima", "forward"), ("Zubenelgenubi", "casual"), ("Sadachbia", "lively"),
]
SAMPLE_TEXT = {"he": "שלום, זה הקול שלי. ככה אשמע כשנדבר על השיעור שלך.",
               "en": "Hi, this is my voice. This is how I'll sound when we talk your lesson through.",
               "ar": "مرحبًا، هذا صوتي. هكذا سأبدو عندما نتحدث عن درسك."}


def voice_sample_path(voice: str, lang: str) -> Path | None:
    """A shipped sample (app/ui/voices) first, else the one made on this PC (settings folder), else None."""
    for f in (UI / "voices" / f"{voice}-{lang}.wav", store.settings_dir() / "voices" / f"{voice}-{lang}.wav"):
        if f.is_file():
            return f
    return None


def make_voice_sample(voice: str, lang: str, key: str) -> Path:
    """One Gemini request: a short sentence in VOICE, kept so it's never made again. Uses render_gemini.py's own request."""
    import importlib.util
    import wave
    spec = importlib.util.spec_from_file_location("render_gemini_app", appenv.ROOT / "tools" / "render_gemini.py")
    R = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(appenv.ROOT / "tools"))
    spec.loader.exec_module(R)
    body = R.request_body(R.MODEL, [("A", SAMPLE_TEXT.get(lang, SAMPLE_TEXT["en"]), "calm, warm and relaxed")],
                          {"A": voice, "B": voice})
    try:
        resp = R.call(f"{R.API}/interactions", key, body)
    except R.DailyLimit:
        usage_add(key, 0, True)
        raise
    usage_add(key, 1)
    pcm = R.pcm_from_response(resp)
    out = store.settings_dir() / "voices" / f"{voice}-{lang}.wav"
    out.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(24000)
        f.writeframes(pcm)
    return out


def download_progress(job: "Job") -> dict:
    """The download's latest PROGRESS line (app/extras.py): which tool, bytes done and total."""
    for line in reversed(job.lines):
        m = re.match(r"PROGRESS (\S+) (\d+) (\d+)", line)
        if m:
            return {"id": m.group(1), "done": int(m.group(2)), "total": int(m.group(3))}
    return {}


def bin_items(out: Path) -> list[dict]:
    items = []
    folder = out / BIN
    for d in sorted(folder.iterdir(), reverse=True) if folder.is_dir() else []:
        try:
            info = json.loads((d / "_bin.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        size = sum(f.stat().st_size for f in d.rglob("*") if f.is_file())
        items.append({**info, "id": d.name, "mb": round(size / 2**20, 1)})
    return items


def to_bin(out: Path, w: Path, kind: str) -> str:
    """Move a podcast (kind "podcast") or its audio (kind "audio") into the bin; -> the bin item's id."""
    m = meta(w)
    item = out / BIN / f"{time.strftime('%Y%m%d-%H%M%S')}-{w.name}-{kind}"
    k = 2
    while item.exists():
        item = item.with_name(item.name + f"-{k}")
        k += 1
    (item / "files").mkdir(parents=True)
    info = {"kind": kind, "work": w.name, "title": m.get("title") or w.name, "deleted": time.time()}
    if kind == "audio":
        moved = []
        for name in [m.get("final"), "audio_dialogue"]:
            if name and (w / name).exists():
                shutil.move(str(w / name), str(item / "files" / name))
                moved.append(name)
        info.update(files=moved, final=m.get("final"), sample=m.get("sample"), sample_script=m.get("sample_script"),
                    part=m.get("part"))
        set_meta(w, final=None, sample=None, sample_script=None, part=None, quota_until=None)
    else:
        shutil.move(str(w), str(item / "files" / w.name))
    (item / "_bin.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
    return item.name


def restore_from_bin(out: Path, item_id: str) -> str:
    """Put a bin item back; -> the podcast's folder name. A podcast whose name is taken comes back as NAME-restored."""
    root = (out / BIN).resolve()
    item = (root / item_id).resolve()
    if item.parent != root or not (item / "_bin.json").is_file():
        raise LookupError(f"no bin item {item_id!r}")
    info = json.loads((item / "_bin.json").read_text(encoding="utf-8"))
    if info["kind"] == "podcast":
        target, k = out / info["work"], 2
        while target.exists():
            target = out / f"{info['work']}-restored{'' if k == 2 else '-' + str(k)}"
            k += 1
        shutil.move(str(item / "files" / info["work"]), str(target))
    else:
        target = out / info["work"]
        if not target.is_dir():
            raise LookupError("the podcast this audio belongs to isn't here: restore the podcast first")
        for name in info.get("files", []):
            if (target / name).exists():   # made again since: the restored audio would overwrite it
                raise RuntimeError(f"busy: {name} exists again in the podcast; delete it first")
        for name in info.get("files", []):
            shutil.move(str(item / "files" / name), str(target / name))
        set_meta(target, final=info.get("final"), sample=info.get("sample"), sample_script=info.get("sample_script"),
                 part=info.get("part"))
    shutil.rmtree(item, ignore_errors=True)
    return target.name


def open_folder(target: Path) -> None:
    """Show a folder in Explorer (Windows), Finder (macOS) or the desktop's file manager."""
    if sys.platform == "win32":
        os.startfile(str(target))   # noqa: S606 (Windows only)
    else:
        subprocess.Popen(["/usr/bin/open" if sys.platform == "darwin" else "xdg-open", str(target)],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def script_sha(dlg: Path) -> str | None:
    return hashlib.sha256(dlg.read_bytes()).hexdigest() if dlg.is_file() else None


# macOS: Foundation's trashItemAtURL (what Finder uses, so "Put Back" works), through JavaScript for Automation: part of
# macOS, and it needs no permission to control Finder. The path goes in as an argument, never into the script.
MAC_TRASH = """function run(argv) {
  ObjC.import("Foundation");
  const ok = $.NSFileManager.defaultManager.trashItemAtURLResultingItemURLError($.NSURL.fileURLWithPath(argv[0]), null, null);
  return ok ? "ok" : "failed";
}"""


def recycle(path: Path) -> None:
    """To the Recycle Bin (Windows) or the Trash (macOS), so a mistaken delete can be undone; elsewhere deleted."""
    if not path.exists():
        return
    if sys.platform == "darwin" and not os.environ.get("PODCASTER_NO_RECYCLE"):   # tests delete outright
        try:
            r = subprocess.run(["/usr/bin/osascript", "-l", "JavaScript", "-e", MAC_TRASH, str(path.resolve())],
                               capture_output=True, text=True, timeout=30)
            if r.stdout.strip() == "ok" and not path.exists():
                return
        except (OSError, subprocess.SubprocessError):
            pass
    if sys.platform == "win32" and not os.environ.get("PODCASTER_NO_RECYCLE"):   # tests delete outright
        import ctypes
        from ctypes import wintypes as wt

        class SHFILEOPSTRUCTW(ctypes.Structure):
            _fields_ = [("hwnd", wt.HWND), ("wFunc", wt.UINT), ("pFrom", wt.LPCWSTR), ("pTo", wt.LPCWSTR),
                        ("fFlags", ctypes.c_ushort), ("fAnyOperationsAborted", wt.BOOL), ("hNameMappings", ctypes.c_void_p),
                        ("lpszProgressTitle", wt.LPCWSTR)]
        op = SHFILEOPSTRUCTW(wFunc=3, pFrom=str(path.resolve()) + "\0\0",   # FO_DELETE
                             fFlags=0x0040 | 0x0010 | 0x0004 | 0x0400)    # ALLOWUNDO, NOCONFIRMATION, SILENT, NOERRORUI
        if ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op)) == 0 and not path.exists():
            return
    if path.is_dir():
        shutil.rmtree(path, ignore_errors=True)
    else:
        path.unlink(missing_ok=True)


# ---------------------------------------------------------------- the app's notes on a podcast (WORK/_app.json)
def meta(w: Path) -> dict:
    f = w / "_app.json"
    try:
        return json.loads(f.read_text(encoding="utf-8")) if f.is_file() else {}
    except ValueError:
        return {}


def set_meta(w: Path, **changes) -> dict:
    m = meta(w)
    m.update(changes)
    (w / "_app.json").write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
    return m


def source_preview(w: Path, limit: int = 6000) -> str:
    """The imported text: source*.txt (a PDF's text) or, for .docx/.pptx/.txt, the paragraphs the import made."""
    src = next((w / n for n in ("source_he.txt", "source.txt") if (w / n).is_file()), None)
    if src:
        return src.read_text(encoding="utf-8", errors="replace")[:limit]
    para = w / "clean" / "paragraphs.json"
    try:
        items = json.loads(para.read_text(encoding="utf-8")) if para.is_file() else []
    except ValueError:
        items = []
    out, section = [], None
    for it in items if isinstance(items, list) else []:
        if it.get("section") and it.get("section") != section:
            section = it["section"]
            out.append(f"## {section}")
        out.append(str(it.get("text", "")))
        if sum(len(x) for x in out) > limit:
            break
    return "\n\n".join(out)[:limit]


# the tools' names (tools/flow.py DIALOGUE_FILE, LANGUAGE_NAME); Arabic added 2026-12-23, untested
DIALOGUE_FILE = {"he": "dialogue_he.txt", "ar": "dialogue_ar.txt", "en": "dialogue.txt"}
LANG_NAME = {"he": "Hebrew", "ar": "Arabic", "en": "English"}
TITLE_LINE = re.compile(r"^\s*(?:\*\*|#+\s*)?\s*(?:TITLE|Title|title|כותרת|שם|العنوان|عنوان)\s*[:：]\s*(.+?)\s*(?:\*\*)?\s*$")


def full_prompt(w: Path) -> str:
    """What the chat gets: the tools' prompt (dialogue/prompt.md), the author's voice when on, the title request. The Copy
    button and the "Save as a file" button give the same text."""
    if meta(w).get("kind") == "summary":   # a Summary podcast (the modes, beta): the skill and the source part of prompt.md
        return summary_prompt(w)
    if meta(w).get("kind") == "find":   # Find in sources: tools/find.py's prompt as it is (its own title line; no voice)
        return _read(prompt_file(w))
    f = w / "dialogue" / "prompt.md"
    text = f.read_text(encoding="utf-8") if f.is_file() else ""
    if not text:
        return ""
    s = store.load()
    m = meta(w)
    lesson = course_request(m.get("course") or "", m.get("lesson_name") or "") if m.get("kind") == "lesson" else ""
    src = source_language(w)
    terms = terms_request(src, s["podcast_lang"]) if src and src != s["podcast_lang"] else ""
    world = world_request(s["my_world"]) if s["my_world"] else ""
    return text + (voice_request() if s["author_voice"] else "") + world + lesson + title_request(s["podcast_lang"]) + terms


CONTINUES_LINE = "CONTINUES"   # the chat's mark where a script runs on into its next reply (dropped when the script is saved)
CONTINUES = re.compile(r"^[ \t*_]*CONTINUES[ \t*_.:]*$\n?", re.M)


def title_request(lang: str) -> str:
    """Added to the copied prompt: the chat names the podcast on its first line (the tools' prompt itself is unchanged)."""
    return (f"\n\n---\nOne more thing: on the very first line of your answer, before the script, write a short name for this "
            f"podcast in {LANG_NAME.get(lang, 'Hebrew')}: at most 6 words, without the characters / \\ : * ? \" < > |, "
            f"in exactly this form:\nTITLE: <the name>\nThen the script, as asked above, all of it in "
            f"{LANG_NAME.get(lang, 'Hebrew')} (whatever language the source is in).\n"
            # a long script is more than one chat reply can hold (the end-to-end run, 2026-12-24: ~5,000 Hebrew words)
            f"If the whole script doesn't fit in one reply, stop at the end of a section and write a line that says only "
            f"{CONTINUES_LINE}; when the user writes \"continue\", go on from the next section without repeating anything.\n")


# ---------------------------------------------------------------- translated terms (2026-12-23)
# Students reported that a term translated word by word into the podcast's language misses the point (בידוד חברתי in an
# Arabic podcast). So when the podcast's language isn't the article's, the chat lists, after the script, each term it
# translated with the article's own term. Per language pair (Settings, "term_pairs") the user decides once, before the first
# audio for that pair, whether the podcast says the terms translated, or the article's own term (with the translation in
# brackets the first time). The script and its check stay as written; only the text sent to the voices changes.
TERMS_HEAD = re.compile(r"^\s*(?:\*\*|#+\s*)?\s*TERMS\s*[:：]?\s*(?:\*\*)?\s*$")
TERM_LINE = re.compile(r"^\s*[-*•]?\s*(.+?)\s+=\s+(.+?)\s*$")
SCRIPT_LETTERS = (("he", re.compile(r"[\u05d0-\u05ea]")), ("ar", re.compile(r"[\u0621-\u064a]")), ("en", re.compile(r"[A-Za-z]")))


def text_language(text: str) -> str:
    """he, ar or en by the letters most used (other Latin-alphabet languages count as en here)."""
    counts = {k: len(p.findall(text)) for k, p in SCRIPT_LETTERS}
    return max(counts, key=counts.get) if any(counts.values()) else "en"


def source_language(w: Path) -> str | None:
    """The article's language, from its read paragraphs (or source text); None before any is read (unknown)."""
    text = ""
    for para in [w / "clean" / "paragraphs.json", *sorted(w.glob("docs/*/clean/paragraphs.json"))]:   # a lesson: each document
        try:
            text += " " + " ".join(p.get("text", "") for p in json.loads(para.read_text(encoding="utf-8"))[:200])
        except (OSError, ValueError, AttributeError):
            continue
    if not text.strip():
        text = next((f.read_text(encoding="utf-8", errors="replace")[:50000] for f in (w / "source_he.txt", w / "source.txt")
                     if f.is_file()), "")
    return text_language(text) if text.strip() else None


def term_pair(w: Path) -> str | None:
    """"he>ar" when the podcast's language isn't the article's, else None (nothing to translate)."""
    src, out = source_language(w), store.load()["podcast_lang"]
    return f"{src}>{out}" if src and src != out else None


def terms_request(src: str, out: str) -> str:
    return (f"\n\nAnd at the very end, after the whole script: the technical terms you translated from the article's "
            f"{LANG_NAME.get(src, src)} into {LANG_NAME.get(out, out)}, one per line, under a line that says only TERMS, in "
            f"exactly this form:\nTERMS\n<the term as written in your script> = <the article's own term>\nOnly real terms "
            f"of the field (concepts, theories, methods), as many as the script has; no names of people. This list is for "
            f"the app and is never read aloud.\n")


def split_terms(text: str) -> tuple[list[list[str]], str]:
    """(the [script term, article term] pairs of a closing TERMS list, the script without it)."""
    lines = text.split("\n")
    for i in range(len(lines) - 1, -1, -1):
        if TERMS_HEAD.match(lines[i]):
            pairs = [[m.group(1).strip(), m.group(2).strip()] for ln in lines[i + 1:] if (m := TERM_LINE.match(ln))
                     and m.group(1).strip() != m.group(2).strip()]
            return pairs[:200], "\n".join(lines[:i]).rstrip("\n") + "\n"
    return [], text


SPEECH_MARKS = re.compile(r"(\{[^}]*\}|\[[^\]]*\]|<[^<>]{1,40}>)")   # {T:..} {S:..} marks, [B1] tags, <pause> audio tags


def swap_terms(script: str, pairs: list[list[str]]) -> str:
    """The script as the voices get it when the pair keeps the article's terms: each translated term becomes the article's
    own term, with the translation in brackets the first time it is heard. Marks, tags and the speaker letters stay."""
    pairs = sorted((p for p in pairs if p[0] and p[1]), key=lambda p: -len(p[0]))
    seen: set[str] = set()
    out = []
    for line in script.split("\n"):
        m = re.match(r"^(\s*[AB]\s*:\s*)(.*)$", line)
        if not m:
            out.append(line)
            continue
        parts = SPEECH_MARKS.split(m.group(2))
        for i in range(0, len(parts), 2):   # the spoken text only, never inside a mark
            for said, own in pairs:
                if said in parts[i]:
                    first = said not in seen
                    seen.add(said)
                    head, _, rest = parts[i].partition(said)
                    parts[i] = head + (f"{own} ({said})" if first else own) + rest.replace(said, own)
        out.append(m.group(1) + "".join(parts))
    return "\n".join(out)


def audio_text(app: "App", w: Path) -> Path:
    """The dialogue the voices get: the script itself, or with the pair set to keep the article's terms and a TERMS list
    saved, a copy with them swapped in (dialogue/<name>.terms.txt)."""
    dlg = app.dialogue_file(w)
    pair, m = term_pair(w), meta(w)
    if not pair or store.load()["term_pairs"].get(pair, True) or not m.get("terms") or not dlg.is_file():
        return dlg
    copy = dlg.with_name(dlg.stem + ".terms.txt")
    text = swap_terms(dlg.read_text(encoding="utf-8-sig"), m["terms"])
    if not copy.is_file() or copy.read_text(encoding="utf-8") != text:   # written only when it changes (the page asks often)
        copy.write_text(text, encoding="utf-8")
    return copy


VOICE_FILE = appenv.ROOT / "skills" / "author-voice.md"
VOICE_PARTS = ("1", "2", "3", "6", "7", "8", "9")   # thinking, surface, core rules, delivery, blacklist, examples, self-check
# (left out: 4 critical reading for study notes, 5 papers and emails: not for a podcast script)


PROMPT_SKIP = re.compile(r"^<!-- prompt:skip\b.*?^<!-- /prompt:skip -->[ \t]*\n?", re.M | re.S)   # as tools/flow.py


def world_request(tags: list[str]) -> str:
    """"My world" (beta, 2026-12-23): the user's words about their life, so a podcast's everyday examples come from it now and
    then and the listener feels it's about them. A light touch on purpose: a few examples at most, the article's facts
    untouched, never said as facts about the listener, never the list itself. Not for a summary (it keeps to the article).
    The same idea as listener_profile.md in the step-7 prompt (ANALOGIES), for app users."""
    return ("\n\n---\nTHE LISTENER'S WORLD (use lightly): the listener's life includes: " + "; ".join(tags) + ".\n"
            "Where an analogy or an everyday example would help an idea land, prefer one from these worlds: about three in "
            "the whole script at most, never two in a row, and only where it fits naturally (skip it otherwise). Paint the "
            "scene (\"think of a shift change on a hospital ward\"), never state facts about the listener (\"as a nurse, "
            "you...\"). No numbers or names in these examples, nothing that changes or adds to the article's facts, and "
            "never mention this list.\n")


def voice_request() -> str:
    """Added to the copied prompt when the author's voice is on (Settings, on by default): the parts of skills/author-voice.md
    that shape a dialogue. The tools' prompt itself is unchanged; its rules win on any conflict."""
    try:
        text = VOICE_FILE.read_text(encoding="utf-8")
    except OSError:
        return ""
    text = PROMPT_SKIP.sub("", text)     # notes on making and testing the audio: not for the writer (tools/flow.py prompt_view)
    parts = re.split(r"(?m)^(?=## )", text)
    keep = [p.strip() for p in parts if (m := re.match(r"## (\d+)\.", p)) and m.group(1) in VOICE_PARTS]
    if not keep:
        return ""
    return ("\n\n---\nTHE VOICE OF THIS PODCAST. Write the dialogue the way the author of Podcaster thinks and talks, as described "
            "below. It is a layer on top of everything above: every rule above still holds and wins on any conflict (no new facts, "
            "quotes word for word, the lengths and checks). The examples show the moves; never copy their content or opinions into "
            "the script.\n\n" + "\n\n".join(keep) + "\n")


def split_title(text: str) -> tuple[str | None, str]:
    """(the name from a "TITLE: ..." line, the script without it). Code fences around the whole answer are dropped too."""
    lines = text.replace("\r\n", "\n").strip("\n").split("\n")
    while lines and lines[0].strip().startswith("```"):
        lines.pop(0)
    while lines and lines[-1].strip().startswith("```"):
        lines.pop()
    title = None
    for i, line in enumerate(lines[:5]):
        m = TITLE_LINE.match(line)
        if m:
            title = m.group(1).strip().strip("\"'`*").strip() or None
            del lines[i]
            break
    return title, "\n".join(lines).strip("\n") + "\n"


RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}


def safe_filename(name: str, fallback: str = "podcast") -> str:
    """A name Windows accepts as a file name: no \\ / : * ? " < > | or control characters, no trailing dot or space."""
    s = re.sub(r'[\\/:*?"<>|\x00-\x1f]', " ", name or "")
    s = re.sub(r"\s+", " ", s).strip(" .")[:80].strip(" .")
    if not s or s.lower() in RESERVED:
        s = fallback
    return s


# check-dialogue's length ERROR ("length: 301 words is about 1.6 min, outside 2.4-5.2 min")
LENGTH_OUT = re.compile(r"^length: [\d,]+ words is about ([\d.]+) min, outside ([\d.]+)-([\d.]+) min")


def parse_check(lines: list[str]) -> dict:
    """flow.py check-dialogue's printout -> counts and the findings (each with its indented turn list).
    A script under the minimum length is not a must-fix error here (2026-12-23): the app warns once and lets the user make
    the podcast anyway. It becomes a WARN with "short" set, and the result's "short" holds its minutes and the minimum."""
    items: list[dict] = []
    short = None
    for raw in lines:
        if raw.startswith("$ ") or not raw.strip():
            continue
        m = re.match(r"^(ERROR|WARN)\b:?\s*(.*)$", raw)
        s = LENGTH_OUT.match(m.group(2)) if m and m.group(1) == "ERROR" else None
        if s and float(s.group(1)) < float(s.group(2)):
            short = {"minutes": float(s.group(1)), "min": float(s.group(2))}
            items.append({"level": "WARN", "text": m.group(2), "short": True})
        elif m:
            items.append({"level": m.group(1), "text": m.group(2)})
        elif raw.startswith((" ", "\t")) and items:
            items[-1]["text"] += "\n" + raw.strip()
        else:
            items.append({"level": "info", "text": raw.strip()})
    found = [i for i in items if i["level"] in ("ERROR", "WARN")]
    return {"errors": sum(i["level"] == "ERROR" for i in found), "warnings": sum(i["level"] == "WARN" for i in found),
            "items": found, "short": short, "at": time.time()}


ROUND_LIMIT = 3   # improvement rounds after which a finding left is likely Podcaster's problem, not the chat's (2026-12-23)
DIGITS = re.compile(r"\d+(?:[.,]\d+)*")


def finding_key(text: str) -> str:
    """A finding without its numbers (word counts, turn numbers move between rounds): the same problem in two checks."""
    return DIGITS.sub("#", text.split("\n", 1)[0]).strip()


def mark_repeats(check: dict, before: dict | None) -> None:
    """Each finding's "rounds": how many checks in a row have found it (1 = new). A finding found again after the chat's
    fix is what a loop is made of (2026-12-23: a [KEYS] length no script could meet, asked for four times)."""
    seen = {finding_key(i["text"]): i.get("rounds", 1) for i in (before or {}).get("items", [])}
    for i in check.get("items", []):
        i["rounds"] = seen.get(finding_key(i["text"]), 0) + 1


def check_report(w: Path, d: dict) -> str:
    """The report for a script the chat couldn't fix in ROUND_LIMIT rounds: the checker's findings, scrubbed like a
    problem report's lines (no names, quotes or lesson text), with the rounds and the lengths."""
    check = d.get("check") or {}
    version = "development (repo checkout)"
    info = appenv.ROOT / "build-info.json"
    if info.is_file():
        try:
            version = json.loads(info.read_text(encoding="utf-8")).get("built", version)
        except ValueError:
            pass
    est = d.get("estimate") or {}
    lines = [f"Step: 3 (the script check: still not fixed after {meta(w).get('rounds') or 0} improvement round(s))",
             f"App build: {version}", f"Podcast language: {store.load()['podcast_lang']}",
             (f"Sources: {len(d.get('files') or [])} file(s)" if d.get("kind") in ("lesson", "find") else   # several files have their own text
              f"Source: {d.get('paragraphs')} paragraphs, {d.get('batches')} batch(es)")
             + f"; script: {est.get('words')} words (about {est.get('minutes')} min)", "",
             "Findings (level, checks in a row that found it, text):"]
    for i in check.get("items", []):
        first, *rest = i["text"].split("\n")
        lines.append(f"{i['level']} x{i.get('rounds', 1)}: {scrub(first)}")
        lines += [f"    {scrub(x)}" for x in rest[:5]]
    return "\n".join(lines)


SENTENCE_MAX = 35   # the checks' longest sentence a listener can follow (tools/flow.py, multi.py, lint_script.py)


def improvement_request(check: dict, lang: str, kind: str = "single", who: str = "") -> str:
    """What the user pastes back into the same chat: the checker's findings and how to answer. KIND: single (today's
    dialogue), lesson (the combined dialogue of several files), summary (the written summary), ideas (a lesson's ideas)."""
    must = [i["text"] for i in check.get("items", []) if i["level"] == "ERROR"]
    could = [i["text"] for i in check.get("items", []) if i["level"] == "WARN" and not i.get("speech")]   # "speech": a check saved before --reading
    name = LANG_NAME.get(lang, "Hebrew")
    first = {
        "single": f"A script checker read the script you wrote and found {len(must) + len(could)} things to improve. Fix them, "
                  f"keep everything else as it is, and send back the WHOLE corrected script in exactly the same format ([B0]... "
                  f"sections, \"A:\" / \"B:\" turns, and the same {{...}} marks), in {name}. Keep the first line \"TITLE: ...\" "
                  f"as it is. \"turn N\" counts the turns from the top of the script (1 = the first turn).",
        "lesson": f"A script checker read the script you wrote and found {len(must) + len(could)} things to improve. Fix them, "
                  f"keep everything else as it is, and send back the WHOLE corrected script in exactly the same format (the "
                  f"\"# names:\" line, [T0], [Tn: ids] theme sections, [CONNECT], [KEYS], \"A:\" / \"B:\" turns, and the same "
                  f"{{...}} marks), in {name}. Keep the first line \"TITLE: ...\" as it is. \"turn N\" counts the turns from "
                  f"the top of the script (1 = the first turn).",
        "summary": f"A checker read the summary you wrote and found {len(must) + len(could)} things to improve. Fix them, keep "
                   f"everything else as it is, and send back the WHOLE corrected summary in exactly the same format ([B0], "
                   f"[B1]... sections, every paragraph ending with its [src: Pn] mark), in {name}. Keep the first line "
                   f"\"TITLE: ...\" as it is.",
        "find": f"A checker read the findings you wrote and found {len(must) + len(could)} things to improve. Fix them, keep "
                f"everything else as it is, and send back the WHOLE corrected answer in exactly the same format ([VERDICTS] "
                f"with a verdict for every paragraph, [POINTS] with their [src: ...] marks, [ANSWER]), the descriptions, points "
                f"and answer in {name}, the quotes word for word in the document's language. Keep the first line \"TITLE: ...\" "
                f"as it is.",
        "ideas": f"A checker read the ideas records you wrote{' for ' + who if who else ''} and found "
                 f"{len(must) + len(could)} things to improve. Fix them and send back only the records you changed, each "
                 f"whole, in exactly the same format ([D1-P12|C] ... and its indented lines): the app puts them in place of "
                 f"the old ones. (The whole ideas file again is fine too.) The findings name the document and the paragraph "
                 f"(D1-P12).",
    }[kind]
    what = {"single": "script", "lesson": "script", "summary": "summary", "ideas": "ideas", "find": "findings"}[kind]
    out = [first, "", f"This request continues the conversation where you wrote the {what}: fix it from the sources and the "
           "rules you were given there. If this conversation has no earlier prompt with the sources in it, and the prompt and "
           f"the {what} aren't attached to this message as files, say so in one line and stop: the user has to send this "
           "request in the conversation that has the first prompt, or attach both files in a new chat."
           if kind != "single" else
           "This request continues the conversation where you wrote the script: fix it from the article and the rules "
           "you were given there. If this conversation has no earlier prompt with the article in it, and the prompt and the "
           "script aren't attached to this message as files, say so in one line and stop: the user has to send this request "
           "in the conversation that has the first prompt, or attach both files in a new chat."]
    # the checker lists 15 turns of a kind, then "... and N more": the chat can't see those, so it is told to find them
    # itself (the end-to-end run, 2026-12-24)
    def more(x: str) -> str:
        return re.sub(r"\.\.\. and (\d+) more\s*$", r"... and \1 more like these, not listed: go through the whole script "
                      r"and fix every one of the same kind", x)
    must, could = [more(x) for x in must], [more(x) for x in could]
    if must:
        out += ["", "Must fix:"] + [f"- {x}" for x in must]
    if could:
        out += ["", "Suggestions (fix where it makes the script better; don't pad it to reach a number):"] + [f"- {x}" for x in could]
    if kind in ("single", "lesson") and (must or could):
        # a rewritten part brings findings of its own (the run: round 1 fixed 3 errors and made a 42-word sentence)
        out += ["", "Whatever you rewrite keeps the first prompt's rules: sentences short enough to follow by ear (none over "
                f"{SENTENCE_MAX} words), every term explained the first time it is heard, the same tags and marks."]
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------- one article, several podcasts
# What a podcast folder holds beside the article's processed text: the script, the audio, the app's notes. Everything else
# (the upload, source*.txt, clean/, flow/, ocr/, settings.json, manifest.json) is the article, read once and reused.
NOT_ARTICLE = {"dialogue", "audio_dialogue", "_app.json", "summary", "find"}   # summary/, find/: a mode's own (beta)


def copy_article(src: Path, dst: Path) -> None:
    """The processed article of SRC into DST: no reading or OCR again."""
    import shutil as sh
    final = meta(src).get("final")   # a written summary's finished text (the modes): the podcast's, not the article's
    for item in src.iterdir():
        if item.name in NOT_ARTICLE or item.suffix.lower() in (".mp3", ".bak") or item.name == final:
            continue
        target = dst / item.name
        if item.is_dir():
            sh.copytree(item, target, dirs_exist_ok=True)
        else:
            sh.copy2(item, target)


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def upload_hash(w: Path) -> str | None:
    """The uploaded file's SHA-256 (kept in _app.json; computed once for folders made before it was kept)."""
    m = meta(w)
    if m.get("source_sha256"):
        return m["source_sha256"]
    up = sorted((w / "_upload").glob("*")) if (w / "_upload").is_dir() else []
    if not up:
        return None
    h = file_sha256(up[0])
    set_meta(w, source_sha256=h)
    return h


# ---------------------------------------------------------------- the modes (beta, 2026-12-23; design-ui.md section 11)
# A new podcast starts with 1-7 files; then the mode: "single" (today's flow), "lesson" (2-7 files: the class mode of
# tools/multi.py) or "summary" (one file: a short WRITTEN summary to read, from skills/flow-step6-summary.md; no audio;
# the author's correction of 2026-12-23) or "find" (1-7 files and one question: Find in sources, tools/find.py; read in
# the app, no audio; design-find-mode.md). Kept in _app.json as "kind"; "new" until picked. A podcast without "kind" was made before the modes and is a single-file podcast. The tools run unchanged.
KINDS = ("single", "lesson", "summary", "find")
MAX_FILES = 7                      # tools/multi.py MAX_DOCS; the page warns before the 4th file and past the 5th
STAGING = ".staging"               # OUTPUT/.staging/<podcast>: a lesson's files while import-multi reads them (see lesson_read)
IDEAS_PROMPT = re.compile(r"ideas_prompt(?:_D\d)?\.md")
IDEAS_ANSWER = re.compile(r"(?:ideas|D\d)\.txt")
IDEA_RECORD = re.compile(r"^\s*\[D\d+-P\d+\|[SCV]\]", re.M)


def uploads(w: Path) -> list[str]:
    """The podcast's files in the order they were added (_app.json "files"), then any others by name."""
    have = sorted(p.name for p in (w / "_upload").glob("*") if p.is_file()) if (w / "_upload").is_dir() else []
    order = [n for n in meta(w).get("files") or [] if n in have]
    return order + [n for n in have if n not in order]


SUMMARY_SKILL = appenv.ROOT / "skills" / "flow-step6-summary.md"
SUMMARY_FILE = {"he": "summary_he.txt", "ar": "summary_ar.txt", "en": "summary.txt"}
SUMMARY_TAG = re.compile(r"^\s*\[B(\d+)\]\s*(.*)$")
SRC_MARK = re.compile(r"\s*\[src:\s*([^\]]*)\]")          # "[src: P12, P13-P15]" at the end of a summary paragraph
SRC_ID = re.compile(r"P(\d+)(?:\s*[-–]\s*P?(\d+))?")
# "[explained: TERM = short explanation]": a term the source leaves unexplained, explained by the chat (the author's rule,
# 2026-12-23); shown as a note marked as added by Podcaster, left out of what check-summary reads
EXPLAINED = re.compile(r"\s*\[explained:\s*([^=\]]*?)\s*=\s*([^\]]*?)\s*\]")
EXPLAINED_NOTE = {"en": "({}: {}. Explained by Podcaster; not in the text.)",
                  "he": "({}: {}. הוסבר על ידי Podcaster; לא מופיע בטקסט.)",
                  "ar": "({}: {}. شرحه Podcaster؛ غير موجود في النص.)"}
EXPLAINED_MAX_WORDS = 40
FENCE = re.compile(r"^[ \t]*```.*$", re.M)
MARKUP = re.compile(r"\{(?:A[+=][^}]*|T:[^}]+|S:[^}]+|C:[^}]+)\}\s*")   # prepare_tts.py's marks: never shown to a reader
LRM = "‎"   # around a number range in Hebrew and Arabic text, so "5-8" never shows as "8-5" (Arabic digits' bidi rules)
PLACE_WORDS = {   # the places in the summary's language (the podcast language): "(page 8, paragraphs 5-8)"
    "en": {"page": "page {}", "par": "paragraph {}", "pars": "paragraphs {}-{}", "slide": "slide {}", "slides": "slides {}-{}",
           "sep": ", ", "join": "; ", "to": " - "},
    "he": {"page": "עמוד {}", "par": "פסקה {}", "pars": f"פסקאות {LRM}{{}}-{{}}{LRM}", "slide": "שקף {}",
           "slides": f"שקפים {LRM}{{}}-{{}}{LRM}", "sep": ", ", "join": "; ", "to": " - "},
    "ar": {"page": "الصفحة {}", "par": "الفقرة {}", "pars": f"الفقرات {LRM}{{}}-{{}}{LRM}", "slide": "الشريحة {}",
           "slides": f"الشرائح {LRM}{{}}-{{}}{LRM}", "sep": "، ", "join": "؛ ", "to": " - "},
}


def lesson_topic(course: str, lesson: str) -> str:
    """import-multi's / prompt-multi's --topic for a lesson: "Course: X. Lesson: Y." (either may be missing; "" for none)."""
    return " ".join(x for x in (f"Course: {course}." if course else "", f"Lesson: {lesson}." if lesson else "") if x)


def course_request(course: str, lesson: str) -> str:
    """Added to a Lesson prep podcast's copied prompt (like the voice and the title): the hosts say early which course and
    lesson this is, and tie a few points to them where the sources allow. Nothing about the course is invented."""
    if not course and not lesson:
        return ""
    what = " and ".join(x for x in (f"the course \"{course}\"" if course else "", f"the lesson \"{lesson}\"" if lesson else "") if x)
    return ("\n\n---\nTHE COURSE AND THE LESSON. These sources are the reading for " + what + ". In the opening [T0], say which "
            "course and lesson this is. Where the sources allow, tie a few points to the course and the lesson (in a theme "
            "section, in [CONNECT] or in [KEYS]): why an idea matters for this lesson, how two sources meet on its subject. "
            "Take every fact from the sources: say nothing about the course, the lecturer or the syllabus that the sources "
            "don't say. Every rule above still holds and wins on any conflict.\n")


def summary_file(w: Path, lang: str) -> Path:
    """A Summary podcast's file (the chat's answer, with its [src: ...] marks): summary/summary_he.txt, summary_ar.txt or
    summary.txt; flow.py check-summary reads any of them with --file."""
    return w / "summary" / SUMMARY_FILE.get(lang, SUMMARY_FILE["he"])


def summary_prompt(w: Path) -> str:
    """What the chat gets for a Summary podcast: skills/flow-step6-summary.md (its picking, length and no-new-facts rules),
    what changes for a summary that is read, the output language, the source marks, the title, and the "# THE SOURCE"
    part of the podcast's prompt (dialogue/prompt.md, made when the text is read: already cut into batches). "" until
    the text is read. The skill itself is unchanged; its spoken-only rules are lifted here."""
    f = w / "dialogue" / "prompt.md"
    text = f.read_text(encoding="utf-8") if f.is_file() else ""
    at = text.find("\n# THE SOURCE")
    if at < 0:
        return ""
    source = text[at + 1:]
    end = source.rfind("\n---\n")
    if end > 0 and "REMINDER" in source[end:]:   # the dialogue prompt's closing language line: about a script, not this
        source = source[:end]
    try:
        skill = SUMMARY_SKILL.read_text(encoding="utf-8")
    except OSError:
        return ""
    skill = "\n".join(x for x in PROMPT_SKIP.sub("", skill).splitlines() if not x.startswith(("CHECK:", "RENDER:"))).strip()
    lang = store.load()["podcast_lang"]
    name = LANG_NAME.get(lang, "Hebrew")
    out = ["# Write a short written summary of the source at the end of this message", "",
           f"## OUTPUT LANGUAGE: {name.upper()}",
           f"Write the whole summary in {name}: the opening, every paragraph and the title, whatever language the source is "
           f"in. If the source is in another language, translate as you write (names in {name} spelling, each key phrase "
           f"translated once and then reused word for word). This overrides anything below that names another language.",
           "", "## What this summary is",
           "A short WRITTEN summary, for someone who wants to read the article's ideas instead of the whole article. Follow "
           "the step-6 rules below for what to pick and drop, the length, the [B0] / [B1] ... [Bn] tags and NO NEW FACTS, "
           "with these changes, which win over them:",
           "- INPUT: the source at the end of this message, already cut into batches (`## [Bn] = paragraphs Pi-Pj`, "
           "`### section` headings, `[Pn]` paragraphs). Write [B0] (one line saying what this summary is and what the source "
           "is), then one section [Bn] per batch, in batch order. There are no ideas or outline files: read the source.",
           "- It is read, not heard: plain written sentences are fine. The VOICE rules for speech (contractions, \"we/you\", "
           "no colons, \"never ends on a bare question\") and the minutes do not apply. Keep the sentences clear and not too long.",
           "- Keep every main idea of each batch and the author's key phrases (in double quotes, word for word or translated "
           "once). Shorter than a podcast: about 80-130 words per batch, at most 12% of the batch's words.",
           "- WHERE IT CAME FROM: end every paragraph of [B1] ... [Bn] with the source paragraphs it was written from, in "
           "exactly this form: `[src: P12, P13]` (a run may be written `[src: P12-P15]`). Use only the [Pn] numbers of that "
           "batch. [B0] needs none.",
           "- TERMS THE SOURCE DOESN'T EXPLAIN: when the source names a term, concept or theory without explaining it, you "
           "may add one short explanation, right after the term's first mention, in exactly this form: "
           "`[explained: TERM = short explanation]`. Give the widely accepted meaning only (a textbook definition: no "
           "opinion, no numbers, names or studies), at most 40 words, in the summary's language. Only for terms the source "
           "really leaves unexplained, at most a few in the whole summary. Podcaster shows each one as added by Podcaster, "
           "not taken from the text. Apart from these marked explanations, add nothing that is not in the source.",
           "- Write nothing else in square brackets than the [Bn] tags, the [src: ...] marks and the [explained: ...] marks.",
           "", "---", "", skill, "", "---", "",
           f"HOW TO ANSWER: on the very first line, a short name for this summary in {name}: at most 6 words, without the "
           "characters / \\ : * ? \" < > |, in exactly this form:", "TITLE: <the name>",
           f"Then the summary, [B0] first, all of it in {name}, and nothing else.", "", "---", ""]
    return ("\n".join(out) + source.rstrip()
            + f"\n\n---\n\nREMINDER: write the summary in {name} only, each paragraph ending with its [src: Pn] mark.\n")


def src_ids(mark: str) -> list[int]:
    """"P12, P13-P15" -> [12, 13, 14, 15]."""
    out = []
    for m in SRC_ID.finditer(mark):
        a, b = int(m.group(1)), int(m.group(2)) if m.group(2) else None
        out += list(range(a, (b if b and b >= a else a) + 1))[:200]
    return out


def paragraph_places(w: Path, pptx: bool | None = None) -> dict[int, dict]:
    """Each paragraph id -> where it is in the source: {"page": N, "k": its place among that page's paragraphs} for a scan
    (clean_text.py keeps the PDF page), {"slide": N} for a .pptx (a section per slide), else {"n": its place in the text}."""
    pars = _json(w / "clean" / "paragraphs.json", [])
    pars = sorted((p for p in pars if isinstance(p, dict) and isinstance(p.get("id"), int)), key=lambda p: p["id"])
    pptx = any(n.lower().endswith(".pptx") for n in uploads(w)) if pptx is None else pptx
    out, per_page, slide, last_section = {}, {}, 0, object()
    for n, p in enumerate(pars, 1):
        page = p.get("page") or 0
        if page > 0:
            per_page[page] = per_page.get(page, 0) + 1
            out[p["id"]] = {"page": page, "k": per_page[page]}
        elif pptx:
            m = re.fullmatch(r"Slide (\d+)", str(p.get("section") or ""))
            if p.get("section") != last_section:
                slide, last_section = slide + 1, p.get("section")
            out[p["id"]] = {"slide": int(m.group(1)) if m else slide}
        else:
            out[p["id"]] = {"n": n}
    return out


def place_text(ids: list[int], places: dict[int, dict], lang: str) -> str:
    """The cited paragraphs in words: "page 8, paragraphs 5-6; page 9, paragraph 1 - page 10, paragraph 2", "paragraph 12",
    "slide 3". Paragraphs next to each other (by id) are one run; ids not in the text are left out."""
    W = PLACE_WORDS.get(lang, PLACE_WORDS["en"])
    ids = sorted({i for i in ids if i in places})
    runs, cur = [], []
    for i in ids:
        if cur and i != cur[-1] + 1:
            runs.append(cur)
            cur = []
        cur.append(i)
    if cur:
        runs.append(cur)
    out = []
    for run in runs:
        a, b = places[run[0]], places[run[-1]]
        if "page" in a and "page" in b:
            if a["page"] == b["page"]:
                par = W["par"].format(a["k"]) if a["k"] == b["k"] else W["pars"].format(a["k"], b["k"])
                out.append(W["page"].format(a["page"]) + W["sep"] + par)
            else:
                out.append(W["page"].format(a["page"]) + W["sep"] + W["par"].format(a["k"]) + W["to"]
                           + W["page"].format(b["page"]) + W["sep"] + W["par"].format(b["k"]))
        elif "slide" in a and "slide" in b:
            out.append(W["slide"].format(a["slide"]) if a["slide"] == b["slide"] else W["slides"].format(a["slide"], b["slide"]))
        else:
            na, nb = a.get("n", run[0]), b.get("n", run[-1])
            out.append(W["par"].format(na) if na == nb else W["pars"].format(na, nb))
    seen = []
    for x in out:   # two runs on one slide say it once
        if x not in seen:
            seen.append(x)
    return W["join"].join(seen)


def reading_text(w: Path, text: str, lang: str, title: str | None = None) -> str:
    """The summary as it is read (the app's view, Copy, the saved file, the copy-to folder): the [Bn] tags become paragraph
    breaks, every [src: ...] mark becomes its place in the source, "(page 8, paragraph 5)", every [explained: ...] mark a
    note marked as Podcaster's, "(TERM: explanation. Explained by Podcaster; not in the text.)", and no markup is left."""
    places = paragraph_places(w)

    def place(mm: re.Match) -> str:
        where = place_text(src_ids(mm.group(1)), places, lang)
        return f" ({where})" if where else ""
    paras: list[str] = []
    for raw in text.splitlines():
        m = SUMMARY_TAG.match(raw)
        line = (m.group(2) if m else raw).strip()
        if (m or not line) and paras and paras[-1] != "":
            paras.append("")
        if line:
            line = EXPLAINED.sub(lambda mm: (" " + explained_note(mm.group(1), mm.group(2), lang)) if mm.group(1) and mm.group(2)
                                 else "", MARKUP.sub("", line))
            paras.append(SRC_MARK.sub(place, line).strip())
    body = re.sub(r"\n{3,}", "\n\n", "\n".join(paras).strip())
    return (f"{title}\n\n" if title else "") + body + "\n"


def explained_note(term: str, text: str, lang: str) -> str:
    """An added explanation as the reader sees it, in the summary's language."""
    return EXPLAINED_NOTE.get(lang, EXPLAINED_NOTE["en"]).format(term.strip(), text.strip().rstrip(".").strip())


def summary_notes(text: str, lang: str) -> list[str]:
    """The added explanations' notes, as reading_text writes them (the page sets them off)."""
    return [explained_note(a, b, lang) for a, b in EXPLAINED.findall(text) if a and b]


def source_findings(w: Path, text: str) -> list[dict]:
    """The app's own check of the source marks: every paragraph of [B1]...[Bn] ends with one, and every cited paragraph is
    in the text. A should-fix finding each (the same list as check-summary's). A section for a batch the source doesn't
    have is check-summary's own ERROR (changes-needed-in-code.md F, done)."""
    known = {p.get("id") for p in _json(w / "clean" / "paragraphs.json", []) if isinstance(p, dict)}
    out, sec, k = [], None, 0
    for raw in text.splitlines():
        m = SUMMARY_TAG.match(raw)
        if m:
            sec, k = int(m.group(1)), 0
            raw = m.group(2)
        line = raw.strip()
        for term, expl in EXPLAINED.findall(line) if sec is not None else []:   # an added explanation: short, no figures
            where = f"B{sec}: the explanation of \"{term or '?'}\""
            if not term or not expl:
                out.append({"level": "WARN", "text": f"{where} is empty: write [explained: TERM = short explanation]"})
            elif len(expl.split()) > EXPLAINED_MAX_WORDS:
                out.append({"level": "WARN", "text": f"{where} has {len(expl.split())} words (at most {EXPLAINED_MAX_WORDS})"})
            elif re.search(r"\d", expl):
                out.append({"level": "WARN", "text": f"{where} has a number: an added explanation gives no figures"})
        if not line or sec in (None, 0) or line.startswith("#"):
            continue
        k += 1
        marks = SRC_MARK.findall(line)
        if not marks:
            out.append({"level": "WARN", "text": f"B{sec}: paragraph {k} has no [src: Pn] mark (where in the source it came from)"})
            continue
        ids = [i for mk in marks for i in src_ids(mk)]
        unknown = sorted({i for i in ids if i not in known})
        if unknown:
            out.append({"level": "WARN", "text": f"B{sec}: paragraph {k} cites " + ", ".join(f"P{i}" for i in unknown)
                        + ", not in the text"})
        elif not ids:
            out.append({"level": "WARN", "text": f"B{sec}: paragraph {k} has a [src: ] mark with no paragraph number"})
    return out


def summary_check_copy(f: Path) -> Path:
    """The summary without its [src: Pn] marks (check-summary would take the paragraph numbers for new numbers) and its
    [explained: ...] marks (not the source's, so not checked as new facts): NAME.checked.txt next to it."""
    lines = [EXPLAINED.sub("", SRC_MARK.sub("", raw)) for raw in _read(f).splitlines()]   # an added explanation: never the source's
    out = f.with_name(f.stem + ".checked.txt")
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


def summary_finish(app: "App", w: Path) -> None:
    """The summary is ready (nothing must be fixed, or "use it as it is"): its reading text goes in the podcast's folder as
    "<title>.txt" (the podcast's "final"), and is copied to the copy-to folder, as a finished podcast is."""
    f = app.dialogue_file(w)
    if not f.is_file():
        return
    m = meta(w)
    lang = store.load()["podcast_lang"]
    final = safe_filename(m.get("title") or "", w.name) + ".txt"
    old = m.get("final")
    if old and old != final and old.endswith(".txt"):
        (w / old).unlink(missing_ok=True)
    text = (find_reading(w, _read(f), lang, m.get("title")) if m.get("kind") == "find"
            else reading_text(w, _read(f), lang, m.get("title")))
    (w / final).write_text(text, encoding="utf-8-sig")   # BOM: Notepad reads it right
    set_meta(w, final=final)
    copy_out(w, final)


def ideas_stamp(w: Path) -> list:
    """The ideas answers as they are now (names, sizes, times): a check is valid only for the answers it read."""
    return [[f.name, f.stat().st_size, f.stat().st_mtime] for f in sorted((w / "ideas").glob("*.txt"))] if (w / "ideas").is_dir() else []


def lesson_info(w: Path) -> dict:
    """Where a Lesson prep podcast stands: the documents read (multi.json, docs/Dk), the ideas prompts and their saved
    answers, each document's ideas, the ideas check, the names and topic."""
    m = meta(w)
    mj = _json(w / "multi.json", None) or {}
    docs = []
    for k, doc in enumerate(mj.get("docs") or [], 1):
        dw = w / "docs" / f"D{k}"
        batches = _json(dw / "flow" / "batches.json", [])
        missing = [b.get("batch") for b in batches if not (dw / "flow" / f"ideas_{b.get('batch', 0):02d}.txt").is_file()]
        docs.append({"id": f"D{k}", "name": doc.get("name"), "paragraphs": len(_json(dw / "clean" / "paragraphs.json", [])),
                     "batches": len(batches), "ideas": bool(batches) and not missing})
    roles = [x.get("role") or "supporting" for x in mj.get("docs") or []]
    focus = _json(w / "dialogue" / "ideas_focus.json", {}) if "leading" in roles else {}
    prompts = []
    for f in sorted((w / "dialogue").glob("ideas_prompt*.md")) if (w / "dialogue").is_dir() else []:
        answer = "ideas.txt" if f.stem == "ideas_prompt" else f.stem.rsplit("_", 1)[-1] + ".txt"
        doc = None if f.stem == "ideas_prompt" else f.stem.rsplit("_", 1)[-1]
        k = int(doc[1:]) if doc and doc[1:].isdigit() else 0
        source = "leading" in roles and 0 < k <= len(roles) and roles[k - 1] != "leading"   # file roles: a source's prompt
        prompts.append({"file": f.name, "answer": answer, "doc": doc, "source": source, "focus": focus.get(doc) if source else None,
                        "saved": (w / "ideas" / answer).is_file(), "chars": f.stat().st_size})
    prompts.sort(key=lambda p: (p["source"], p["file"]))   # the leading files' prompt first, then each source in order
    check = m.get("ideas_check") if (m.get("ideas_check") or {}).get("stamp") == ideas_stamp(w) else None
    links = _json(w / "links.json", None) if check and "leading" in roles else None
    info = {"docs": docs, "prompts": prompts, "check": check}
    for p in prompts:   # each chat's own findings: one fix request per chat (the end-to-end run, 2026-12-24)
        found = prompt_findings(info, p["answer"])
        p["errors"], p["warnings"] = sum(i["level"] == "ERROR" for i in found), sum(i["level"] == "WARN" for i in found)
    return {"read": bool(docs), "docs": docs, "prompts": prompts, "check": check,
            "roles": roles, "lead_kind": mj.get("lead_kind") or "", "depth": mj.get("depth") or "", "links": links,
            "roles_set": bool(docs) and bool(m.get("roles_set") or prompts),   # the roles step (made before it: its prompts)
            "ideas_done": bool(docs) and all(d["ideas"] for d in docs),
            "names": m.get("lesson_names") or [], "lesson_name": m.get("lesson_name") or "", "topic": mj.get("topic") or ""}


# ---------------------------------------------------------------- Find in sources (beta, design-find-mode.md)
# 1-7 files and one question ("male loneliness"): the chat judges every paragraph YES / PARTLY / NO by meaning, then writes
# the key points with where each came from (skills/find-in-sources.md); tools/find.py writes the prompt and checks the
# answer. The files are read as a lesson's are (import-multi, docs/D1..D7); the findings are read in the app, no audio.
FIND_MAX_QUESTION = 500            # tools/find.py MAX_QUESTION_CHARS
FIND_WORDS = {
    "en": {"q": "Question", "points": "Key points", "where": "Where the sources talk about it", "partly": "partly",
           "nothing": "{}: nothing on this question.", "none": "No paragraph in these sources is about this question."},
    "he": {"q": "השאלה", "points": "נקודות מרכזיות", "where": "איפה המקורות מדברים על זה", "partly": "חלקית",
           "nothing": "{}: אין בו דבר על השאלה הזאת.", "none": "אף פסקה במקורות האלה לא עוסקת בשאלה הזאת."},
    "ar": {"q": "السؤال", "points": "النقاط الرئيسية", "where": "أين تتحدث المصادر عن ذلك", "partly": "جزئيًا",
           "nothing": "{}: لا شيء فيه عن هذا السؤال.", "none": "لا توجد فقرة في هذه المصادر تتناول هذا السؤال."},
}


def find_file(w: Path) -> Path:
    """A Find podcast's answer from the chat (without its TITLE line): find/answer.txt, read by tools/find.py check."""
    return w / "find" / "answer.txt"


def prompt_file(w: Path) -> Path:
    """The prompt the tools wrote for this podcast: find/prompt.md for Find in sources, else dialogue/prompt.md."""
    return w / "find" / "prompt.md" if meta(w).get("kind") == "find" else w / "dialogue" / "prompt.md"


def find_info(w: Path) -> dict:
    """Where a Find podcast stands: the documents read (multi.json, docs/Dk), their names, the question."""
    m = meta(w)
    mj = _json(w / "multi.json", None) or {}
    docs = [{"id": f"D{k}", "name": doc.get("name"), "paragraphs": len(_json(w / "docs" / f"D{k}" / "clean" / "paragraphs.json", []))}
            for k, doc in enumerate(mj.get("docs") or [], 1)]
    return {"read": bool(docs), "docs": docs, "question": m.get("question") or "", "names": m.get("find_names") or []}


def find_question(b: dict) -> str:
    q = " ".join(str(b.get("question") or "").split())
    if not q or len(q) > FIND_MAX_QUESTION:
        raise ValueError("question")
    return q


def find_reading(w: Path, text: str, lang: str, title: str | None = None) -> str:
    """The findings as they are read (the app's view, Copy, the saved file): the question, the short answer, the key points
    with their places in the sources ("Cohen: page 8, paragraph 5"), then each document's YES and PARTLY paragraphs with
    what they say and the quote; a document with nothing on the question says so."""
    FD = audio_plan._load("find")
    W = FIND_WORDS.get(lang, FIND_WORDS["en"])
    a = FD.parse_answer(text)
    mj = _json(w / "multi.json", None) or {}
    docs = mj.get("docs") or []
    names = {k: str(d.get("name") or f"D{k}") for k, d in enumerate(docs, 1)}
    places = {k: paragraph_places(w / "docs" / f"D{k}", str(d.get("file") or "").lower().endswith(".pptx"))
              for k, d in enumerate(docs, 1)}

    def named(t: str) -> str:   # a chat that wrote "(D1, D2)" anyway: the reader knows the documents by their names
        return re.sub(r"\bD(\d)\b(?!-P)", lambda x: names.get(int(x.group(1)), x.group(0)), t)

    def where(ids: list[tuple[int, int]]) -> str:
        by: dict[int, list[int]] = {}
        for k, i in ids:
            by.setdefault(k, []).append(i)
        parts = [(names.get(k, f"D{k}"), place_text(sorted(v), places.get(k, {}), lang)) for k, v in sorted(by.items())]
        if len(docs) == 1:
            return "; ".join(x for _, x in parts if x)
        # "; " parts the documents, so one document's own places are parted by ", " ("Cohen: paragraph 4, paragraph 7")
        return "; ".join(f"{n}: {x.replace('; ', ', ')}" if x else n for n, x in parts)

    out = [title, ""] if title else []
    q = meta(w).get("question")
    if q:
        out += [f"{W['q']}: {q}", ""]
    if a["answer"]:
        out += [named(a["answer"]), ""]
    points = [p for p in a["points"] if not p["none"]]
    if points:
        out.append(W["points"])
        for p in points:
            at = where(p["ids"])
            out.append(f"• {named(p['plain'])}" + (f" ({at})" if at else ""))
        out.append("")
    found = [v for v in a["verdicts"] if v["verdict"] in ("YES", "PARTLY")]
    if not found and a["verdicts"]:
        out += [W["none"], ""]
    elif found:
        out += [W["where"], ""]
        for k in sorted(names):
            mine = [v for v in found if v["doc"] == k]
            if not mine:
                out += [W["nothing"].format(names[k]), ""]
                continue
            out.append(names[k])
            for v in mine:
                at = place_text(v["ids"], places.get(k, {}), lang)
                tag = f" ({W['partly']})" if v["verdict"] == "PARTLY" else ""
                out.append(f"• {at}{tag}: {v['desc']}" if at else f"•{tag} {v['desc']}")
                if v["quote"]:
                    out.append(f"  “{v['quote']}”")
            out.append("")
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out).strip()) + "\n"


def find_read(app: "App", w: Path, b: dict, lang: str) -> "Job":
    """A Find podcast's files and question -> run_pipeline.py import-multi --find (docs/D1..D7), then find.py prompt. As a
    lesson's files (lesson_read): staged outside the folder, a Hebrew PDF or a scan read by pdf_text_layer.py first.
    B: question, names (how the findings name each document), langs ({file: "he" | "en"}, a PDF's language)."""
    files = uploads(w)
    if not 1 <= len(files) <= MAX_FILES:
        raise ValueError("count")
    q = find_question(b)
    if has_script(w):   # the answer cites the documents' paragraphs: reading them again could renumber them
        raise ValueError("locked")
    if app.current and app.current.ended is None:
        raise RuntimeError(f"busy: {app.current.title} is still running")
    given = [str(x or "").strip()[:60] for x in (b.get("names") or [])]
    names = [given[i] if i < len(given) and given[i] else Path(n).stem for i, n in enumerate(files)]
    langs = b.get("langs") if isinstance(b.get("langs"), dict) else {}
    set_meta(w, question=q, find_names=names)
    stage = app.output() / STAGING / w.name
    shutil.rmtree(stage, ignore_errors=True)
    stage.mkdir(parents=True)
    ocr, srcs = [], []
    for k, n in enumerate(files, 1):
        up = w / "_upload" / n
        info = pdf_info(up) if up.suffix.lower() == ".pdf" else None
        hebrew = bool(info) and langs.get(n, "he" if info.get("hebrew_text") else "en") == "he"
        if info and (hebrew or info.get("scan")):
            txt = stage / f"D{k}.txt"
            ocr.append(tools("pdf_text_layer.py", up, "--out", txt, "--lang", HE_OCR[0] if hebrew else "eng", "--repair"))
            srcs.append(txt)
        else:
            srcs.append(stage / f"D{k}{up.suffix.lower()}")
            shutil.copy2(up, srcs[-1])
    prompt_file(w).unlink(missing_ok=True)

    def tidy(job: "Job") -> None:
        shutil.rmtree(stage, ignore_errors=True)
    tidy.always = True
    steps = [*ocr, tools("run_pipeline.py", "import-multi", *srcs, "--work", w, "--find", "--force",
                         *[x for nm in names for x in ("--name", nm)]),
             tools("find.py", "prompt", w, "--question", q, "--language", lang)]
    return app.start("Reading the files", steps[0], w, extra=[*steps[1:-1], (steps[-1], tidy)])


def find_ask(app: "App", w: Path, b: dict, lang: str) -> "Job":
    """A new question for files already read: the prompt again. An answer to the old question is put aside (answer.txt.bak)
    with its check and its finished text: it answered another question."""
    if not (w / "multi.json").is_file():
        raise ValueError("notread")
    q = find_question(b)
    if app.current and app.current.ended is None:
        raise RuntimeError(f"busy: {app.current.title} is still running")
    f = find_file(w)
    if f.is_file():
        shutil.copy2(f, f.with_suffix(".txt.bak"))
        f.unlink()
    m = meta(w)
    if m.get("final"):
        (w / m["final"]).unlink(missing_ok=True)
    set_meta(w, question=q, final=None, check=None, anyway=None, rounds=0)
    return app.start("Making the prompt", tools("find.py", "prompt", w, "--question", q, "--language", lang), w)


def find_save(app: "App", w: Path, b: dict, check_cmd, record_check) -> "Job":
    """A Find podcast's answer from the chat: its "TITLE:" line names the findings, the rest goes to find/answer.txt; then
    tools/find.py check. Saved again, it is not finished until it is checked again."""
    f = find_file(w)
    title, text = split_title(b.get("text") or "")
    ans = FENCE.sub("", text).strip("\n") + "\n"
    if len(ans.strip()) < 20:
        raise ValueError("empty")
    if not re.search(r"^[\s*#>]*\[VERDICTS\]", ans, re.M | re.I):
        raise ValueError("noverdicts")
    m = meta(w)
    old = _read(f) if f.is_file() else None
    rounds = (m.get("rounds") or 0) + 1 if old is not None and (m.get("check") or {}).get("items") else 0
    if old is not None and " ".join(old.split()) == " ".join(ans.split()):
        set_meta(w, rounds=rounds)
        raise ValueError("same")
    if title:
        set_meta(w, title=title)
    f.parent.mkdir(parents=True, exist_ok=True)
    if f.is_file():
        shutil.copy2(f, f.with_suffix(".txt.bak"))
    f.write_text(ans, encoding="utf-8")
    if m.get("final"):
        (w / m["final"]).unlink(missing_ok=True)
    set_meta(w, anyway=None, rounds=rounds, final=None)
    return app.start("Checking the findings", check_cmd(), w, then=record_check)


# ---------------------------------------------------------------- the problem report (design-ui.md section 10)
REPO_URL = "https://github.com/edenlavi1-sketch/podcaster"
REPO_ISSUES = REPO_URL + "/issues/new"


# ---------------------------------------------------------------- updates (design-ui.md section 5)
def app_version() -> str:
    """This build's version (MAJOR.MINOR.RUN: app/VERSION and the build's run number; the release tag), written by
    app/build_app.py; "" in a repo checkout. Builds before 2026-12-23 were 0.YYYYMMDD.RUN."""
    try:
        return json.loads((appenv.ROOT / "build-info.json").read_text(encoding="utf-8")).get("version") or ""
    except (OSError, ValueError):
        return ""


def build_channel() -> str:
    """The channel this build came from ("release" or "beta", written by app/build_app.py); "" in a repo checkout."""
    try:
        return json.loads((appenv.ROOT / "build-info.json").read_text(encoding="utf-8")).get("channel") or ""
    except (OSError, ValueError):
        return ""


def update_channel() -> str:
    """Where updates come from: the user's choice in Settings, else the channel this build came from (a beta installer
    stays on beta), else release."""
    return store.load().get("update_channel") or build_channel() or "release"


def beta_features() -> bool:
    """Features still in beta show on the beta channel; PODCASTER_BETA=1 shows them in a dev copy. Now: Find in sources
    (a new podcast of kind "find"; one made on beta stays usable). The modes, semesters and "My world" were released in 1.2."""
    return update_channel() == "beta" or os.environ.get("PODCASTER_BETA") == "1"


def version_key(v: str) -> tuple[int, ...]:
    return tuple(int(x) for x in re.findall(r"\d+", v or ""))


def latest_release(channel: str = "release") -> tuple[str, str]:
    """The newest version on GitHub and its page: the latest release, or on the beta channel the newest of the releases
    and pre-releases (no token: 60 checks an hour per address, plenty for one every 6 hours)."""
    api = f"https://api.github.com/repos/{REPO_URL.split('github.com/')[1]}/releases"
    req = urllib.request.Request(api + ("?per_page=20" if channel == "beta" else "/latest"),
                                 headers={"Accept": "application/vnd.github+json", "User-Agent": "Podcaster"})
    with urllib.request.urlopen(req, timeout=20) as r:
        data = json.loads(r.read())
    rel = max((x for x in data if not x.get("draft")), key=lambda x: version_key(x.get("tag_name", "")), default={})         if isinstance(data, list) else data
    return rel.get("tag_name", "").lstrip("v"), rel.get("html_url") or REPO_URL + "/releases/latest"


class Updates:
    """A newer Podcaster on GitHub Releases. Installed with Podcaster-Setup.exe (Velopack): downloaded and applied in place,
    then the app restarts. The plain zip: the page only links to the download. A repo checkout has no version: no check.
    state["status"]: idle, none, available (installer), manual (zip), downloading, restarting, error."""
    EVERY = 6 * 3600

    def __init__(self):
        self.state = {"status": "idle", "current": app_version()}
        self.info = None
        self.checked = 0.0
        self.lock = threading.Lock()

    def manager(self):
        import main as appmain
        if not appmain.installed_by_velopack():
            return None
        import velopack
        # the release channel is Velopack's default ("win"); beta builds are pre-releases packed with --channel beta.
        # A downgrade is allowed: going back from beta to release installs the latest release, which may be older.
        beta = update_channel() == "beta"
        options = velopack.UpdateOptions(AllowVersionDowngrade=True, MaximumDeltasBeforeFallback=10,
                                         ExplicitChannel="beta" if beta else "win")
        return velopack.UpdateManager(velopack.GithubSource(REPO_URL, None, beta), options)

    def check(self) -> dict:
        with self.lock:
            if self.state["status"] in ("downloading", "restarting"):
                return dict(self.state)
            self.checked = time.time()
            base = {"current": self.state["current"], "checked": self.checked, "channel": update_channel()}
            try:
                um = self.manager()
                if um:
                    self.info = um.check_for_updates()
                    target = self.info.TargetFullRelease if self.info else None
                    self.state = base | ({"status": "available", "version": target.Version, "mb": round(target.Size / 2**20)}
                                         if target and target.Version != base["current"] else {"status": "none"})
                elif base["current"]:
                    latest, url = latest_release(base["channel"])
                    newer = version_key(latest) > version_key(base["current"])
                    # the zip on the release channel after a beta: the latest release counts too, though its number is lower
                    other = base["channel"] == "release" and "beta" in base["current"] and latest and latest != base["current"]
                    self.state = base | ({"status": "manual", "version": latest, "url": url} if newer or other else {"status": "none"})
                else:
                    self.state = base | {"status": "none"}
            except Exception as e:  # noqa: BLE001 (offline, GitHub busy...: try again later)
                self.state = base | {"status": "error", "why": str(e)[:200]}
            return dict(self.state)

    def loop(self) -> None:
        """A first check a little after the start, then every 6 hours (design-ui.md 5: on start and every few hours)."""
        time.sleep(20)
        while True:
            if time.time() - self.checked >= self.EVERY - 60:
                self.check()
            time.sleep(600)

    def apply(self, app: "App") -> dict:
        """Download the update (progress in state["percent"]), then let Velopack swap the app folder and restart it."""
        with self.lock:
            if self.state["status"] != "available" or not self.info:
                return dict(self.state)
            self.state["status"], self.state["percent"] = "downloading", 0

        def run() -> None:
            try:
                um = self.manager()
                um.download_updates(self.info, lambda p: self.state.__setitem__("percent", int(p)))
                self.state["status"] = "restarting"
                app.close()   # a running audio job goes on after the restart (tbd.md S5)
                um.apply_updates_and_restart(self.info)   # Update.exe waits for this process to end, then restarts the app
                time.sleep(3)
                os._exit(0)
            except Exception as e:  # noqa: BLE001
                self.state.update(status="error", why=str(e)[:200])
        threading.Thread(target=run, daemon=True).start()
        return dict(self.state)
HEBREW_RUN = re.compile(r"[\u0590-\u05ff][\u0590-\u05ff\s\"'.,:;!?()-]{2,}")
ARABIC_RUN = re.compile(r"[\u0600-\u06ff][\u0600-\u06ff\s\"'.,:;!?()-]{2,}")     # an Arabic lesson's or script's words
SELF_CHECK = re.compile(r"^\[(?:ok|FAIL)\] \w+: ")   # a self-check line (app/main.py --doctor): never lesson text
IDENTIFIER = re.compile(r"[A-Za-z_][\w.]{0,40}")      # a module name or a JSON key, not words
QUOTED = re.compile(r"(?<!\w)(['\"“„])(?!<path>)[^'\"”\n]{3,}(['\"”])(?!\w)")   # not the apostrophe in "can't"


PATH_START = re.compile(r"(%USERPROFILE%|\b[A-Za-z]:[\\/]|\\\\[\w.-]+\\)")


def scrub(line: str) -> str:
    """What a report may hold of a log line: no keys, no user name, no file names, no text from the lesson or the script."""
    line = re.sub(r"AIza[\w-]{20,}|sk-[\w-]{20,}|[A-Za-z0-9_-]{40,}", "[key]", line)
    home = str(Path.home())
    line = line.replace(home, "%USERPROFILE%").replace(home.replace("\\", "/"), "%USERPROFILE%")
    pos = 0
    while (m := PATH_START.search(line, pos)):   # every path (names may hold spaces): keep only its kind of file
        start = m.start()
        quote = line[start - 1] if start and line[start - 1] in "\"'" else None
        if quote:   # 'C:\...\x.pdf': up to the closing quote
            end = line.find(quote, start)
        else:       # C:\...\x.pdf: message  -> up to ": " or a quote, else the end of the line
            end = min([k for k in (line.find(": ", start), line.find("'", start), line.find('"', start)) if k != -1] or [-1])
        end = len(line) if end == -1 else end
        ext = re.search(r"\.(\w{2,4})\s*$", line[start:end])
        rep = "<path>" + (f".{ext.group(1)}" if ext else "")
        line = line[:start] + rep + line[end:]
        pos = start + len(rep)
    # in a self-check line the quoted names stay ("No module named 'cv2'", the startup probe's JSON keys), so a report says
    # which module is missing (reported bug, 2026-12-23); anywhere else, and for quoted words, the quote is hidden
    keep = bool(SELF_CHECK.match(line))
    line = QUOTED.sub(lambda m: m.group(0) if keep and IDENTIFIER.fullmatch(m.group(0)[1:-1])
                      else f"{m.group(1)}[text]{m.group(2)}", line)
    line = HEBREW_RUN.sub("[text]", line)
    line = ARABIC_RUN.sub("[text]", line)
    return line[:300]


# ---------------------------------------------------------------- this PC's processor and graphics (shown in the setup)
# Kept in machine.json beside the settings, so later the app can tell which local voice AI this PC can run (tbd.md).
# Win32_VideoController.AdapterRAM stops at 4 GB (a 32-bit field); the display driver's registry entry has the real size.
MACHINE_PS = r"""
$ErrorActionPreference = 'SilentlyContinue'
$cpu = Get-CimInstance Win32_Processor | Select-Object -First 1
$cs = Get-CimInstance Win32_ComputerSystem
$reg = @{}
Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0*' |
  ForEach-Object { if ($_.DriverDesc) { $reg[$_.DriverDesc] = $_.'HardwareInformation.qwMemorySize' } }
$gpus = @(Get-CimInstance Win32_VideoController | ForEach-Object {
  $m = $reg[$_.Name]; if (-not $m) { $m = $_.AdapterRAM }
  [pscustomobject]@{ name = $_.Name; vram = [int64]$m; driver = $_.DriverVersion } })
[pscustomobject]@{ cpu = $cpu.Name.Trim(); cores = $cpu.NumberOfCores; threads = $cpu.NumberOfLogicalProcessors;
  ram = [int64]$cs.TotalPhysicalMemory; gpus = $gpus } | ConvertTo-Json -Depth 4 -Compress
"""


def mac_size(text: str) -> int:
    """'8 GB', '1536 MB' (system_profiler's VRAM) -> bytes; 0 when it can't be read."""
    m = re.match(r"\s*([\d.]+)\s*([KMGT])B", text or "")
    return int(float(m.group(1)) * 1024 ** "KMGT".index(m.group(2)) * 1024) if m else 0


def detect_mac(info: dict) -> dict:
    """A Mac's processor, cores and RAM (sysctl), and its graphics (system_profiler). Apple silicon shares the RAM with its
    graphics, so its VRAM is the RAM."""
    def sysctl(name: str) -> str:
        try:
            return subprocess.run(["/usr/sbin/sysctl", "-n", name], capture_output=True, text=True, timeout=10).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            return ""
    cpu, cores, threads, ram = (sysctl(n) for n in ("machdep.cpu.brand_string", "hw.physicalcpu", "hw.logicalcpu", "hw.memsize"))
    info.update({k: v for k, v in {"cpu": cpu, "cores": int(cores) if cores.isdigit() else None,
                                   "threads": int(threads) if threads.isdigit() else None,
                                   "ram": int(ram) if ram.isdigit() else None}.items() if v})
    try:
        out = subprocess.run(["/usr/sbin/system_profiler", "-json", "SPDisplaysDataType"], capture_output=True, text=True,
                             timeout=30).stdout
        for g in json.loads(out).get("SPDisplaysDataType", []):
            vram = mac_size(g.get("spdisplays_vram") or g.get("spdisplays_vram_shared") or "")
            if not vram and "apple" in (g.get("sppci_model") or "").lower():
                vram = info.get("ram") or 0   # unified memory
            info["gpus"].append({"name": g.get("sppci_model") or g.get("_name") or "?", "vram": vram,
                                 "driver": g.get("spdisplays_mtlgpufamilysupport") or ""})
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return info


def os_line() -> str:
    """The system, for a problem report: 'Windows: Windows-11-10.0.26100-SP0' or 'macOS: 15.2 (arm64)'."""
    if sys.platform == "darwin":
        return f"macOS: {platform.mac_ver()[0] or '?'} ({platform.machine()})"
    return f"{'Windows' if sys.platform == 'win32' else 'System'}: {platform.platform()}"


def detect_machine() -> dict:
    """CPU, cores, RAM and each graphics adapter with its memory (bytes). Windows and macOS; elsewhere the CPU name alone."""
    info = {"cpu": platform.processor() or platform.machine(), "cores": os.cpu_count(), "threads": os.cpu_count(), "ram": 0, "gpus": []}
    if sys.platform == "darwin":
        detect_mac(info)
    if sys.platform == "win32":
        try:
            ps = Path(os.environ.get("WINDIR", r"C:\Windows")) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
            out = subprocess.run([str(ps), "-NoProfile", "-NonInteractive", "-Command", MACHINE_PS], capture_output=True,
                                 text=True, timeout=30, creationflags=NO_WINDOW).stdout
            got = json.loads(out)
            got["gpus"] = got.get("gpus") or []
            info.update({k: v for k, v in got.items() if v not in (None, "")})
        except (OSError, ValueError, subprocess.SubprocessError):
            pass
    info["checked"] = time.strftime("%Y-%m-%d")
    return info


def machine_info(again: bool = False) -> dict:
    f = store.settings_dir() / "machine.json"
    if not again and f.is_file():
        try:
            return json.loads(f.read_text(encoding="utf-8"))
        except ValueError:
            pass
    info = detect_machine()
    f.write_text(json.dumps(info, indent=1, ensure_ascii=False), encoding="utf-8")
    return info


def machine_line(m: dict) -> str:
    gb = lambda b: f"{b / 2 ** 30:.0f} GB" if b else "?"   # noqa: E731
    gpus = "; ".join(f"{g.get('name') or '?'} ({gb(g.get('vram') or 0)})" for g in m.get("gpus") or []) or "?"
    return f"CPU: {m.get('cpu') or '?'} ({m.get('cores')} cores, {m.get('threads')} threads) · RAM: {gb(m.get('ram') or 0)} · GPU: {gpus}"


def problem_report(job: "Job", step: str, extras_ids: list[str]) -> str:
    version = "development (repo checkout)"
    info = appenv.ROOT / "build-info.json"
    if info.is_file():
        try:
            version = json.loads(info.read_text(encoding="utf-8")).get("built", version)
        except ValueError:
            pass
    tail = [scrub(ln) for ln in job.lines if not ln.startswith("$ ")][-40:]
    return "\n".join([
        f"Step: {step} ({job.title})", f"Exit code: {job.code}", f"App build: {version}",
        os_line(), f"Python: {platform.python_version()}", machine_line(machine_info()),
        f"Layout: {'app folder' if appenv.layout()['python'] else 'repo checkout'}",
        f"Extra tools: {', '.join(extras_ids) or 'none'}", "", "Last lines (names, paths, keys and text removed):", *tail])


# ---------------------------------------------------------------- the public counter (design-ui.md 10.4)
def form_config() -> dict:
    try:
        return json.loads(Path(os.environ.get("PODCASTER_COUNTER_CONFIG") or HERE / "counter.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def post_form(fields: dict, done=None) -> bool:
    """One row on the project's Google Form, in the background. False when no form is set (app/counter.json)."""
    cfg = form_config()
    if not cfg.get("form_url"):
        return False

    def send() -> None:
        try:
            urllib.request.urlopen(urllib.request.Request(cfg["form_url"], data=urllib.parse.urlencode(fields).encode(),
                                                          method="POST"), timeout=20).close()
            if done:
                done()
        except (urllib.error.URLError, OSError):
            pass
    threading.Thread(target=send, daemon=True).start()
    return True


def count_podcast(w: Path) -> None:
    """One more finished podcast on the project's public counter: the form's "event" gets the word "podcast" and nothing
    else (no name, no text, no language). Once per podcast, only with the user's setting on and a form set in
    app/counter.json. A failure (offline) is retried on the next finished podcast."""
    cfg = form_config()
    if not (cfg.get("field") and store.load().get("count_podcasts")) or meta(w).get("counted"):
        return
    post_form({cfg["field"]: "podcast"}, done=lambda: set_meta(w, counted=True))


def send_request(text: str) -> bool:
    """A request row (an idea, a wish, a missing feature): event "request" and the user's own words in the comment column
    (shown to them before sending). Without a form it is kept on this PC (requests.jsonl beside the settings)."""
    cfg = form_config()
    if cfg.get("field") and cfg.get("comment_field") and post_form({cfg["field"]: "request", cfg["comment_field"]: text[:2000]}):
        return True
    with (store.settings_dir() / "requests.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps({"at": time.time(), "text": text[:2000]}, ensure_ascii=False) + "\n")
    return False


def send_rating(stars: float, comment: str) -> bool:
    """A rating row: event "rating", the stars (0.5-5), and the words the user typed (shown to them before sending)."""
    cfg = form_config()
    if not (cfg.get("field") and cfg.get("rating_field")):
        return False
    fields = {cfg["field"]: "rating", cfg["rating_field"]: f"{stars:g}"}
    if comment and cfg.get("comment_field"):
        fields[cfg["comment_field"]] = comment[:2000]
    return post_form(fields)


def can_send_report() -> bool:
    cfg = form_config()
    return bool(cfg.get("form_url") and cfg.get("field") and cfg.get("report_field"))


SOURCE_CHUNK = 40000     # characters per "source" row: a form answer lands in one sheet cell (at most 50,000 characters)
SOURCE_MAX_PARTS = 12    # about 480,000 characters at most; a longer text goes cut, and says so


def report_source(w: Path | None) -> str:
    """The podcast's own texts for a problem report, when the user leaves "include the article's text" on (2026-12-23): the
    article as the tools read it ([Pn] paragraphs), the script and a summary. No file names, keys or paths. "" if none."""
    if not w or not w.is_dir():
        return ""
    parts = []
    for para in sorted(w.rglob("clean/paragraphs.json")):
        try:
            rows = json.loads(para.read_text(encoding="utf-8"))
            parts.append("=== THE ARTICLE (as the tools read it) ===\n" + "\n\n".join(f"[P{r.get('id')}] {r.get('text', '')}" for r in rows))
        except (OSError, ValueError, AttributeError):
            continue
    if not parts:
        for f in (w / "source_he.txt", w / "source.txt"):
            if f.is_file():
                parts.append("=== THE ARTICLE ===\n" + f.read_text(encoding="utf-8", errors="replace"))
                break
    for label, folder in (("THE SCRIPT", "dialogue"), ("THE SUMMARY", "summary"), ("THE FINDINGS", "find")):
        for f in sorted((w / folder).glob("*.txt")) if (w / folder).is_dir() else []:
            if not f.name.endswith(".bak") and f.stat().st_size:
                parts.append(f"=== {label} ===\n" + f.read_text(encoding="utf-8-sig", errors="replace"))
    return "\n\n".join(parts)


SHOT_MAX = 3                 # screenshots per report
SHOT_MAX_BYTES = 700_000     # each, as a JPEG (the page shrinks a picture to at most 1600 px first: usually 100-300 KB)


def clean_shots(images) -> list[str]:
    """The screenshots a report may carry: base64 JPEG or PNG, at most SHOT_MAX, each at most SHOT_MAX_BYTES."""
    import base64
    out = []
    for x in images if isinstance(images, list) else []:
        data = str(x).split(",", 1)[-1].strip()          # a data: URL or the bare base64
        try:
            raw = base64.b64decode(data, validate=True)
        except (ValueError, TypeError):
            continue
        if raw[:3] == b"\xff\xd8\xff" or raw[:8] == b"\x89PNG\r\n\x1a\n":
            if len(raw) <= SHOT_MAX_BYTES:
                out.append(data)
    return out[:SHOT_MAX]


def send_report(report: str, source: str = "", images: list[str] | None = None) -> bool:
    """A problem report row: event "report" and the cleaned report the user saw (problem_report), only on their press.
    With SOURCE (the user left "include the article's text and the script" on): more rows, event "source", each starting
    "Report <id>, part i of n". With IMAGES (screenshots the user added, base64): rows of event "screenshot", "Report <id>,
    screenshot k of m, part i of n". A form takes text only and a cell at most 50,000 characters, so both are cut into
    parts; tools/read_form.py --save puts them together. Only to the author's form, never to GitHub."""
    cfg = form_config()
    if not can_send_report():
        return False
    shots = clean_shots(images or [])
    if not source and not shots:
        return post_form({cfg["field"]: "report", cfg["report_field"]: report[:6000]})
    rid = secrets.token_hex(4)
    chunks = [source[i:i + SOURCE_CHUNK] for i in range(0, len(source), SOURCE_CHUNK)]
    cut = len(chunks) > SOURCE_MAX_PARTS
    chunks = chunks[:SOURCE_MAX_PARTS]
    said = []
    if chunks:
        said.append(f"the article's text and the script in {len(chunks)} 'source' row(s)" + (" (cut)" if cut else ""))
    if shots:
        said.append(f"{len(shots)} screenshot(s) in 'screenshot' rows")
    ok = post_form({cfg["field"]: "report", cfg["report_field"]: (f"Report {rid}: " + " and ".join(said) + " follow"
                                                                   + "\n\n" + report)[:6000]})
    for i, c in enumerate(chunks, 1):
        post_form({cfg["field"]: "source", cfg["report_field"]: f"Report {rid}, part {i} of {len(chunks)}\n" + c})
    for k, shot in enumerate(shots, 1):
        parts = [shot[i:i + SOURCE_CHUNK] for i in range(0, len(shot), SOURCE_CHUNK)]
        for i, c in enumerate(parts, 1):
            post_form({cfg["field"]: "screenshot",
                       cfg["report_field"]: f"Report {rid}, screenshot {k} of {len(shots)}, part {i} of {len(parts)}\n" + c})
    return ok


RUNNABLE = {"import", "reuse_from", "fixes", "prompt", "save", "check", "audio", "lesson_read", "ideas_check", "find_read",
            "find_ask", "lesson_depth", "lesson_roles", "auto"}
# a Lesson prep podcast's steps on the page: 1 the files, 6 the roles (shown second), 5 the ideas (third), 2 the script,
# 3 improve, 4 the audio
STEP_OF = {"import": 1, "reuse_from": 1, "fixes": 1, "prompt": 2, "save": 3, "check": 3, "audio": 4, "lesson_read": 1,
           "ideas_check": 5, "find_read": 1, "find_ask": 1, "lesson_depth": 5,
           "lesson_roles": 6, "auto": 2}


def tools(name: str, *args) -> list[str]:
    return appenv.tool_cmd(name, *[str(a) for a in args])


def _run_action(app: "App", w: Path, action: str, b: dict) -> "Job":
    """Start one step of a podcast -> its job. Used by the page (the handler) and by quick mode on the server.
    Raises ValueError("empty" | "nokey" | "noupload"), LookupError, RuntimeError (busy)."""
    s = store.load()
    app.next_where = {"step": STEP_OF[action], "work": w.name}
    prompt = tools("run_pipeline.py", "prompt", "--work", w, "--language", s["podcast_lang"])
    kind = meta(w).get("kind") or "single"
    if kind == "new":   # the mode is picked first
        raise ValueError("nokind")
    if kind == "lesson" and action in ("import", "reuse_from", "fixes", "prompt"):
        raise ValueError("lesson")   # a lesson's files are read by lesson_read
    if action in ("lesson_read", "ideas_check", "lesson_depth", "lesson_roles") and kind != "lesson":
        raise ValueError("notlesson")
    if kind == "find" and action in ("import", "reuse_from", "fixes", "prompt", "audio"):
        raise ValueError("find")   # Find in sources reads its files with find_read and is read, never made into audio
    if action in ("find_read", "find_ask") and kind != "find":
        raise ValueError("notfind")
    def check_cmd() -> list[str]:
        """The script's check: flow.py check-dialogue, multi.py check (a lesson), flow.py check-summary (a summary)."""
        if kind == "lesson":
            return tools("multi.py", "check", w, "--stage", "dialogue", "--file", app.dialogue_file(w))
        if kind == "find":
            return tools("find.py", "check", w, "--file", app.dialogue_file(w))
        if kind == "summary":   # a copy without the [src: Pn] marks; the default --max-share 0.12 (flow-step6-summary.md);
            # --reading: a summary is read, so the checks that only matter for the ear are skipped (the author, 2026-12-23)
            return tools("flow.py", "check-summary", w, "--file", summary_check_copy(app.dialogue_file(w)), "--reading")
        return tools("flow.py", "check-dialogue", w)
    def record_check(job: "Job") -> None:
        """The check's findings go in the podcast's notes. The check exits 1 when it finds must-fix items: that is its
        result, not a failure, so the job counts as done (reported twice, 2026-12-23: the page said "Something went wrong
        while checking the script" over a list of findings). A crash (a Python traceback) stays a failure."""
        check = parse_check(job.lines)
        if kind == "summary":   # the source marks, checked by the app
            check["items"] += source_findings(w, _read(app.dialogue_file(w)))
            check["warnings"] = sum(i["level"] == "WARN" for i in check["items"])
        mark_repeats(check, meta(w).get("check"))   # findings still there after the chat's last fix (the loop, 2026-12-23)
        set_meta(w, check={**check, "script_mtime": app.dialogue_file(w).stat().st_mtime})
        crashed = any(line.startswith("Traceback (most recent call last)") for line in job.lines)
        if job.code == 1 and not crashed:
            job.code = 0
        if kind in ("summary", "find") and job.code == 0 and not crashed and not check["errors"]:
            summary_finish(app, w)   # nothing must be fixed: the summary (the findings) is ready to read, and copied out
    record_check.always = True   # the check exits 1 when it finds errors: record them anyway
    if action == "auto":   # Auto prompt: Gemini writes what a chat would (design-embedded-ai.md)
        return auto_prompt(app, w, b, s["podcast_lang"], kind)
    if action == "lesson_read":
        return lesson_read(app, w, b, s["podcast_lang"])
    if action == "ideas_check":
        return ideas_check(app, w, s["podcast_lang"])
    if action == "lesson_depth":
        return lesson_depth(app, w, b, s["podcast_lang"])
    if action == "lesson_roles":
        return lesson_roles(app, w, b, s["podcast_lang"])
    if action == "save" and kind == "summary":
        return summary_save(app, w, b, check_cmd, record_check)   # the check's copy is made from the saved summary
    if action == "save" and kind == "find":
        return find_save(app, w, b, check_cmd, record_check)
    if action == "find_read":
        return find_read(app, w, b, s["podcast_lang"])
    if action == "find_ask":
        return find_ask(app, w, b, s["podcast_lang"])
    if action == "reuse_from":   # this upload is a file read before: take that podcast's processed article
        source = b.get("source", "")
        if source.startswith(LIBRARY + "/"):   # a deleted podcast's read article: only a folder right in the library
            lib = (app.output() / LIBRARY).resolve()
            src = (lib / source.split("/", 1)[1]).resolve()
            if src.parent != lib or not src.is_dir():
                raise LookupError(f"no read article named {source!r}")
        else:
            src = app.work(source)
        copy_article(src, w)
        set_meta(w, reused_from=src.name)
        return app.start("Making the prompt", prompt, w)
    if action == "import":
        d = app.detail(w)
        if not d["upload"]:
            raise ValueError("noupload")
        src = w / "_upload" / d["upload"]
        pages = ["--pages", b["pages"]] if b.get("pages") else []
        # the paths of current-workflow.md, step 1: a Hebrew PDF (text layer or scan) is read page by page by
        # pdf_text_layer.py; an English scan goes through `source` (OCR, clean, index) and then `flow.py batches`
        hebrew = b.get("doc_lang", "he" if d["pdf"] and d["pdf"].get("hebrew_text") else "en") == "he"
        if d["pdf"] and hebrew:
            return app.start("Reading the Hebrew PDF (OCR)",
                             tools("pdf_text_layer.py", src, "--out", w / "source_he.txt", "--lang", "heb+eng", *pages,
                                   *(["--repair"] if b.get("repair") else [])),
                             w, extra=[tools("run_pipeline.py", "import", w / "source_he.txt", "--work", w, "--force"), prompt])
        if d["pdf"] and d["pdf"]["scan"]:
            return app.start("Reading the scan (OCR)", tools("run_pipeline.py", "source", src, "--work", w, "--lang", "eng"),
                             w, extra=[tools("flow.py", "batches", w), prompt])
        args = ["import", src, "--work", w, *pages, "--force"]
        if src.suffix.lower() == ".pdf" and b.get("repair"):
            args.append("--repair")
        return app.start("Importing the text", tools("run_pipeline.py", *args), w, extra=[prompt])
    if action == "fixes":   # 1b. Read the text: the table goes to fixes.tsv, and only the steps after OCR run again
        kind = review_kind(w)
        if not kind:
            raise ValueError("noreview")
        if has_script(w):
            raise ValueError("locked")
        if app.current and app.current.ended is None:   # before the file is written: a refused save changes nothing
            raise RuntimeError(f"busy: {app.current.title} is still running")
        pairs = clean_fixes(b.get("fixes"), kind)
        if kind == "scan":
            write_fixes(w, pairs)
            return app.start("Fixing the text", tools("clean_text.py", w), w,
                             extra=[tools("index_paragraphs.py", w), tools("flow.py", "batches", w), prompt])
        src = next(iter(sorted((w / "_upload").glob("*.pdf"))), None) if (w / "_upload").is_dir() else None
        if not src or not he_cache_fits(w, src):   # the pages' OCR is not all kept: a new reading would OCR again
            raise ValueError("noocr")
        write_fixes(w, pairs)
        repair = ["--repair"] if (w / "source_he.review.md").is_file() else []   # the app writes it only with --repair
        return app.start("Fixing the text",
                         tools("pdf_text_layer.py", src, "--out", w / "source_he.txt", "--lang", HE_OCR[0],
                               "--pages", page_spec(he_page_numbers(w)), *repair, "--fixes", w / "fixes.tsv"),
                         w, extra=[tools("run_pipeline.py", "import", w / "source_he.txt", "--work", w, "--force"), prompt])
    if action == "prompt":
        return app.start("Making the prompt", prompt, w)
    if action == "save":   # the chat's answer: its "TITLE:" line names the podcast, the rest is the script
        f = app.dialogue_file(w)
        f.parent.mkdir(parents=True, exist_ok=True)
        title, text = split_title(CONTINUES.sub("", b.get("text") or ""))   # the parts of a long script, pasted in order
        terms, text = split_terms(text)
        if len(text.strip()) < 20:
            raise ValueError("empty")
        m = meta(w)
        old = f.read_text(encoding="utf-8-sig", errors="replace") if f.is_file() else None
        # an improvement round: a script after a check that found something (the round limit counts them, 2026-12-23)
        rounds = (m.get("rounds") or 0) + 1 if old is not None and (m.get("check") or {}).get("items") else 0
        if old is not None and " ".join(old.split()) == " ".join(text.split()):
            set_meta(w, rounds=rounds)
            raise ValueError("same")   # the chat sent back the very same script: say so, don't check it again
        if title:
            set_meta(w, title=title)
        if f.is_file():
            shutil.copy2(f, f.with_suffix(".txt.bak"))
        f.write_text(text, encoding="utf-8")
        set_meta(w, anyway=None, rounds=rounds)   # a new script is checked afresh
        if terms or not meta(w).get("terms"):
            set_meta(w, terms=terms or None)   # an improved script without the list keeps the one it had
        if meta(w).get("sample"):   # a new script: the old sample doesn't fit it any more
            (w / "audio_dialogue" / "sample.mp3").unlink(missing_ok=True)
            set_meta(w, sample=None, sample_script=None)
        return app.start("Checking the script", check_cmd(), w, then=record_check)
    if action == "check":
        return app.start({"summary": "Checking the summary", "find": "Checking the findings"}.get(kind, "Checking the script"),
                         check_cmd(), w, then=record_check)
    if action == "audio":
        if kind == "summary":   # a written summary (the author, 2026-12-23): read in the app, never made into audio
            raise ValueError("noaudio")
        if not store.keys():
            raise ValueError("nokey")
        pair = term_pair(w)
        if pair and pair not in s["term_pairs"]:
            raise ValueError("terms")   # the user decides once per language pair, before its first audio (2026-12-23)
        args = ["dialogue", "--work", w, "--language", s["podcast_lang"], "--voice-a", s["voice_a"], "--voice-b", s["voice_b"]]
        part = None
        if b.get("sections"):
            args += ["--sections", b["sections"]]
        elif b.get("fit"):   # "make as much as fits": the whole sections today's requests cover, the rest after the reset (M11)
            plan = app.audio_plan(w)
            if plan and not plan["fits"] and plan["sections"] and plan["part_needed"] > 0:
                part = plan
                args += ["--sections", plan["sections"]]
        if b.get("listen_check"):
            args.append("--check")
        # a lesson too: run_pipeline.py renders a class folder's multi.json dialogue (audio_command, with or without the terms)

        def finish(job, w=w, sample=bool(b.get("sections")), part=part):
            made = w / "audio_dialogue" / f"{app.dialogue_file(w).stem}_gemini.mp3"
            if not made.is_file():
                return
            if sample:   # a sample of the full podcast: its first parts, kept apart from the finished file
                shutil.copy2(made, w / "audio_dialogue" / "sample.mp3")
                set_meta(w, sample="sample.mp3", sample_script=script_sha(app.dialogue_file(w)))
                return
            m = meta(w)
            if part:   # the first part: listenable now; the scheduler makes the rest after Google's reset
                shutil.copy2(made, w / "audio_dialogue" / PART)
                chs = add_chapters(made, w / "audio_dialogue" / PART, m.get("title") or w.name, s["podcast_lang"])
                set_meta(w, part={"sections": part["part_sections"], "of": part["all_sections"],
                                  "minutes": part["part_minutes"], "script": script_sha(app.dialogue_file(w)),
                                  "chapters": chs},
                         quota_until=quota_reset(""))
                notify("Podcaster", f"The first part of your podcast is ready: {m.get('title') or w.name}")
                return
            # the finished podcast, named by the chat, next to its folders; a copy in the chosen folder (Google Drive...)
            final = safe_filename(m.get("title") or "", w.name) + ".mp3"
            shutil.copy2(made, w / final)
            chs = add_chapters(made, w / final, m.get("title") or w.name, s["podcast_lang"])   # before the copy out
            (w / "audio_dialogue" / PART).unlink(missing_ok=True)
            set_meta(w, final=final, quota_until=None, part=None, chapters=chs)
            copy_out(w, final)
            count_podcast(w)
            notify("Podcaster", f"Your podcast is ready: {m.get('title') or w.name}")
        if b.get("sections"):   # a sample: its own requests
            plan = None
            try:
                reqs = audio_plan.requests(audio_text(app, w), s["podcast_lang"], s["voice_a"], s["voice_b"],
                                           cache=w / "audio_dialogue" / "gemini_parts", sections=b["sections"].split(","))
                eta = {"requests": sum(not r["cached"] for r in reqs), "minutes": audio_minutes(sum(r["words"] for r in reqs))}
            except (ValueError, OSError):
                eta = None
        else:
            plan = part or app.audio_plan(w)
            eta = None if not plan else ({"requests": plan["part_needed"], "minutes": plan["part_minutes"]} if part
                                         else {"requests": plan["needed"], "minutes": plan["minutes"]})
        # marked while it runs: if the app closes before it ends, the next start makes it again from the cache (S5)
        set_meta(w, audio_job={"session": app.session, "body": {k: b[k] for k in ("sections", "listen_check", "fit") if b.get(k)}})
        try:
            job = app.start("Making the audio", audio_command(app, w, args), w, then=finish)
        except RuntimeError:
            set_meta(w, audio_job=None)
            raise
        if eta:
            job.eta_info = {"requests": eta["requests"], "after": after_seconds(eta["minutes"], bool(b.get("listen_check")))}
        return job
    raise LookupError(f"unknown action {action}")


def add_chapters(made: Path, target: Path, title: str, lang: str) -> list[dict]:
    """The section times render_gemini.py wrote beside the audio it made (OUT.sections.json, from the same run) -> the
    title and ID3 chapters in target (a copy of it); the chapters for the page's "jump to" list. [] when there are none."""
    side = made.with_suffix(".sections.json")
    try:
        if not side.is_file() or side.stat().st_mtime < made.stat().st_mtime - 5:
            return []
        chs, duration = chapters.load_chapters(side, lang)
        if chs:
            chapters.write_chapters(target, title, chs, duration)
        return chs
    except OSError:   # the file in use (a player has it open): the podcast is fine without chapters
        return []


def audio_command(app: "App", w: Path, args: list) -> list[str]:
    """The audio step's command: `run_pipeline.py dialogue` as always, or, when the voices get the copy with the article's
    terms (audio_text), render_gemini.py on that copy with the same options run_pipeline.py would give it (a class
    podcast's copy first goes through multi.py's render copy, as run_pipeline.py does)."""
    text = audio_text(app, w)
    dlg = app.dialogue_file(w)
    if text == dlg:
        return tools("run_pipeline.py", *args)
    opt = {a: args[i + 1] for i, a in enumerate(args) if isinstance(a, str) and a.startswith("--") and i + 1 < len(args)}
    sections = opt.get("--sections")
    if (w / "multi.json").exists():
        M = audio_plan._load("multi")
        try:
            text, parsed = M.write_render_copy(text)
        except SystemExit as e:   # the class script doesn't parse: the check says why
            raise ValueError(f"multi: {e}") from None
        sections = M.render_sections(sections, parsed) if sections else None
    lang = opt["--language"]
    cmd = [text, "--language", lang, "--out", w / "audio_dialogue" / f"{dlg.stem}_gemini.mp3",
           "--voice-a", opt["--voice-a"], "--voice-b", opt["--voice-b"]]
    if lang == "en" and (w / "pronunciations.tsv").exists():
        cmd += ["--pronunciations", w / "pronunciations.tsv"]
    if sections:
        cmd += ["--sections", sections]
    if "--check" in args:
        cmd.append("--check")
    return tools("render_gemini.py", *cmd)


def lesson_read(app: "App", w: Path, b: dict, lang: str) -> "Job":
    """A Lesson prep podcast's files -> run_pipeline.py import-multi (docs/D1..D7, multi.json). The ideas prompts come in
    the next step, the file roles (lesson_roles). import-multi refuses files inside the class folder, so the files go to
    OUTPUT/.staging/<podcast> first (removed after). A Hebrew PDF or a scan is read by pdf_text_layer.py first (OCR, as the
    single-file flow does), and its text is what import-multi reads. B: names (how the hosts call each document), course,
    lesson, langs ({file: "he" | "en"}, a PDF's language)."""
    files = uploads(w)
    if not 2 <= len(files) <= MAX_FILES:
        raise ValueError("count")
    if has_script(w):   # the script cites the documents' paragraphs: reading them again could renumber them
        raise ValueError("locked")
    if app.current and app.current.ended is None:   # before anything is moved: a refused read changes nothing
        raise RuntimeError(f"busy: {app.current.title} is still running")
    given = [str(x or "").strip()[:60] for x in (b.get("names") or [])]
    names = [given[i] if i < len(given) and given[i] else Path(n).stem for i, n in enumerate(files)]
    course, lesson = str(b.get("course") or "").strip()[:80], str(b.get("lesson") or "").strip()[:120]
    topic = lesson_topic(course, lesson)
    langs = b.get("langs") if isinstance(b.get("langs"), dict) else {}
    set_meta(w, lesson_names=names, lesson_name=lesson or None, roles_set=None, **({"course": course} if course else {}))
    stage = app.output() / STAGING / w.name
    shutil.rmtree(stage, ignore_errors=True)
    stage.mkdir(parents=True)
    ocr, srcs = [], []
    for k, n in enumerate(files, 1):
        up = w / "_upload" / n
        info = pdf_info(up) if up.suffix.lower() == ".pdf" else None
        hebrew = bool(info) and langs.get(n, "he" if info.get("hebrew_text") else "en") == "he"
        if info and (hebrew or info.get("scan")):
            txt = stage / f"D{k}.txt"
            ocr.append(tools("pdf_text_layer.py", up, "--out", txt, "--lang", HE_OCR[0] if hebrew else "eng", "--repair"))
            srcs.append(txt)
        else:
            srcs.append(stage / f"D{k}{up.suffix.lower()}")
            shutil.copy2(up, srcs[-1])
    for f in [*(w / "dialogue").glob("ideas_prompt*.md"), w / "dialogue" / "prompt.md"] if (w / "dialogue").is_dir() else []:
        f.unlink(missing_ok=True)   # made again after the roles step: the ideas prompts, then the script's prompt
    def tidy(job: "Job") -> None:
        shutil.rmtree(stage, ignore_errors=True)
    tidy.always = True
    # the roles of an earlier read are kept for the same files (import-multi without --lead); the roles step confirms them
    steps = [*ocr, tools("run_pipeline.py", "import-multi", *srcs, "--work", w, *[x for nm in names for x in ("--name", nm)],
                         "--topic", topic)]
    if len(steps) == 1:
        return app.start("Reading the lesson files", steps[0], w, then=tidy)
    return app.start("Reading the lesson files", steps[0], w, extra=[*steps[1:-1], (steps[-1], tidy)])


LEAD_KINDS = ("work", "presentation", "summary", "other")   # file roles (design-roles.md, tools/multi.py KINDS)
DEPTHS = ("none", "mention", "short", "full")


def clear_ideas(w: Path) -> None:
    """A Lesson prep podcast's ideas, removed when its file roles change (the ideas of a supporting file carry its links
    to the leading files): the chat's answers, each document's split ideas, the links report and the check."""
    shutil.rmtree(w / "ideas", ignore_errors=True)
    for f in (w / "docs").glob("D*/flow/ideas_*.txt") if (w / "docs").is_dir() else []:
        f.unlink(missing_ok=True)
    (w / "links.json").unlink(missing_ok=True)
    set_meta(w, ideas_check=None)


def lesson_roles(app: "App", w: Path, b: dict, lang: str) -> "Job":
    """The roles step (after the files are read): which files are LEADING, what they are and the depth for unrelated
    parts -> prompt-multi --stage ideas --lead ... (the ideas prompts: the leading files first). Other roles than the
    ones the ideas were written for: the ideas are asked again. B: roles (["leading" | "supporting"] per file), lead_kind,
    depth. All supporting: every file alike."""
    mj = _json(w / "multi.json", None)
    if not mj:
        raise ValueError("notread")
    if has_script(w):
        raise ValueError("locked")
    n = len(mj.get("docs") or [])
    lead = [k for k, r in enumerate(b.get("roles") or [], 1) if r == "leading" and k <= n]
    kind = b.get("lead_kind") if b.get("lead_kind") in LEAD_KINDS else "other"
    depth = b.get("depth") if b.get("depth") in DEPTHS else None
    old_lead = [k for k, x in enumerate(mj.get("docs") or [], 1) if x.get("role") == "leading"]
    if old_lead != lead or (lead and mj.get("lead_kind") != kind):   # other roles: the ideas are asked again
        clear_ideas(w)
    for f in (w / "dialogue").glob("ideas_prompt*.md") if (w / "dialogue").is_dir() else []:
        f.unlink(missing_ok=True)
    (w / "dialogue" / "prompt.md").unlink(missing_ok=True)
    args = [x for k in lead for x in ("--lead", str(k))] or ["--lead", "0"]   # 0: no leading file, every file alike
    if lead:
        args += ["--lead-kind", kind] + (["--depth", depth] if depth else [])
    def done(job: "Job") -> None:
        if job.code == 0:
            set_meta(w, roles_set=True)
    m = meta(w)
    return app.start("Making the ideas prompt", tools("run_pipeline.py", "prompt-multi", "--work", w, "--stage", "ideas",
                                                      "--language", lang, *args, "--topic",
                                                      lesson_topic(m.get("course") or "", m.get("lesson_name") or "")),
                     w, then=done)


def lesson_depth(app: "App", w: Path, b: dict, lang: str) -> "Job":
    """File roles: the depth for the unrelated paragraphs of the supporting files, changed after the ideas -> the script's
    prompt again (prompt-multi --depth). Only before the script is saved."""
    depth = b.get("depth")
    if depth not in DEPTHS:
        raise ValueError("depth")
    if has_script(w):
        raise ValueError("locked")
    m = meta(w)
    stage = ["--stage", "dialogue"] if (w / "dialogue" / "prompt.md").is_file() else ["--stage", "ideas"]
    return app.start("Making the prompt", tools("run_pipeline.py", "prompt-multi", "--work", w, *stage, "--language", lang,
                                                "--depth", depth,
                                                "--topic", lesson_topic(m.get("course") or "", m.get("lesson_name") or "")), w)


def name_ideas_findings(lines: list[str], check: dict) -> None:
    """Each finding of the ideas check gets its document ("doc": "D4") and a bare "P6: ..." becomes "D4-P6: ...": the
    check prints each document's findings under "== D4 name", or names it first ("D4-P6: ...", "D4 (name): ..."). So each
    chat gets only its own findings, named so the user can tell (the end-to-end run, 2026-12-24)."""
    cur, docs = None, []
    for raw in lines:
        h = re.match(r"^== (D\d+) ", raw)
        if h or raw.startswith("== "):
            cur = h.group(1) if h else None
            continue
        f = re.match(r"^(ERROR|WARN)\b:?\s*(.*)$", raw)
        if f:
            own = re.match(r"(D\d+)\b", f.group(2))
            docs.append(own.group(1) if own else cur)
    for item, doc in zip(check["items"], docs):
        if doc:
            item["doc"] = doc
            item["text"] = re.sub(r"^(P\d+)\b", rf"{doc}-\1", item["text"])


def prompt_docs(info: dict, answer: str) -> set[str] | None:
    """The documents a lesson's ideas prompt asked about (its answer ideas.txt, D2.txt...): a prompt of its own for Dk, or
    the shared prompt for every document without one. None: no such prompt."""
    own = {p["doc"] for p in info["prompts"] if p["doc"]}
    for p in info["prompts"]:
        if p["answer"] == answer:
            return {p["doc"]} if p["doc"] else {d["id"] for d in info["docs"]} - own
    return None


def prompt_findings(info: dict, answer: str) -> list[dict]:
    """The ideas check's findings for one prompt (one chat); a finding no document claims goes to the first prompt."""
    docs = prompt_docs(info, answer)
    items = (info["check"] or {}).get("items") or []
    if docs is None:
        return []
    first = info["prompts"][0]["answer"] if info["prompts"] else ""
    return [i for i in items if (i.get("doc") in docs) or (not i.get("doc") and answer == first)]


def ideas_check(app: "App", w: Path, lang: str) -> "Job":
    """multi.py check --stage ideas: the chat's ideas answers (ideas/*.txt) are split into each document's step-2 files and
    checked. The findings go in the podcast's notes; when nothing must be fixed, the script's prompt is made at once
    (prompt-multi --stage dialogue), or, with file roles, after the leading files' ideas, each source's ideas prompt
    (prompt-multi --stage ideas). Findings are the check's result, not a failure (as record_check)."""
    def record(job: "Job") -> None:
        crashed = any(line.startswith("Traceback (most recent call last)") for line in job.lines)
        check = parse_check(job.lines)
        name_ideas_findings(job.lines, check)
        mark_repeats(check, meta(w).get("ideas_check"))
        set_meta(w, ideas_check={**check, "stamp": ideas_stamp(w)})
        if job.code == 0 and not check["errors"]:
            m = meta(w)
            stage = "dialogue" if lesson_info(w)["ideas_done"] else "ideas"   # file roles: the sources come next
            job.chain(tools("run_pipeline.py", "prompt-multi", "--work", w, "--stage", stage, "--language", lang,
                            "--topic", lesson_topic(m.get("course") or "", m.get("lesson_name") or "")))
        elif job.code == 1 and not crashed:
            job.code = 0
    record.always = True
    return app.start("Checking the ideas", tools("multi.py", "check", w, "--stage", "ideas"), w, then=record)


def merge_records(old: str, new: str) -> str:
    """A fix answer may hold only the records the chat changed (the end-to-end run: a source of 162 records was sent back
    whole to fix two lines): when every record in NEW is already in OLD and NEW has fewer, NEW's records replace OLD's
    (each record runs from its [Dk-Pn|L] line to the next). Otherwise NEW is the whole answer."""
    def records(text: str) -> tuple[str, dict[str, str], list[str]]:
        starts = [m.start() for m in IDEA_RECORD.finditer(text)]
        head = text[:starts[0]] if starts else text
        recs, order = {}, []
        for a, b in zip(starts, starts[1:] + [len(text)]):
            chunk = text[a:b].strip("\n") + "\n"
            rid = re.match(r"\s*\[(D\d+-P\d+)\|", chunk).group(1)
            recs[rid] = chunk
            order.append(rid)
        return head, recs, order
    if not old.strip():
        return new
    head, old_recs, order = records(old)
    _, new_recs, _ = records(new)
    if not new_recs or len(new_recs) >= len(old_recs) or any(r not in old_recs for r in new_recs):
        return new
    old_recs.update(new_recs)
    return head + "".join(old_recs[r] for r in order)


# ---------------------------------------------------------------- Auto prompt (design-embedded-ai.md)
# The prompt goes to Gemini with the user's own key (the one the audio uses), and the answer is saved as if pasted: the
# same check, the same improvement rounds. One conversation per script (auto/script.json), so an improvement request
# continues the conversation the script was written in; one per ideas prompt. Copy and paste stays for any other chat.
AUTO_TITLE = "Writing with Gemini"
AUTO_SAVE_ERRORS = {
    "empty": "Gemini's answer was empty. Try Auto prompt again, or copy the prompt into a chat by hand.",
    "same": "Gemini sent back the same text, unchanged. Try Auto prompt again, or fix it by hand.",
    "nosections": "Gemini's answer isn't in the summary's format ([B1], [B2]... sections). Try Auto prompt again.",
    "noverdicts": "Gemini's answer has no [VERDICTS] part. Try Auto prompt again.",
    "noideas": "Gemini's answer has no ideas records in the expected format. Try Auto prompt again.",
}


def auto_prompt(app: "App", w: Path, b: dict, lang: str, kind: str) -> "Job":
    """Start tools/ask_gemini.py on one prompt -> its job; the answer is saved once it ends (App.job_ended). B["what"]:
    script (the first prompt: a new conversation), improve (the improvement request, in the script's conversation),
    ideas (a lesson's ideas prompt: B["answer"], else the first without an answer; B["all"]: then the next, until all are in)."""
    if not store.keys():
        raise ValueError("nokey")
    what = b.get("what") or "script"
    folder = w / "auto"
    folder.mkdir(exist_ok=True)
    if what in ("script", "improve"):
        def save(answer: str) -> None:
            app.run_action(w, "save", {"text": answer})
        chat = folder / "script.json"
        if what == "script":
            text, step = (full_prompt(w) if prompt_file(w).is_file() else ""), 2
            if not text.strip():
                raise ValueError("noprompt")
            chat.unlink(missing_ok=True)   # a new script, a new conversation (as the copy-and-paste way asks)
        else:
            check = app.summary(w).get("check") or {}
            if not check.get("items") or not app.dialogue_file(w).is_file():
                raise ValueError("noimprove")
            text, step = improvement_request(check, lang, kind if kind in ("lesson", "summary", "find") else "single"), 3
            if not chat.is_file():   # the script came from a chat by hand: the conversation starts from its prompt and it
                title = meta(w).get("title")
                chat.write_text(json.dumps([{"role": "user", "text": full_prompt(w)},
                                            {"role": "model", "text": (f"TITLE: {title}\n\n" if title else "")
                                             + _read(app.dialogue_file(w))}], ensure_ascii=False), encoding="utf-8")
    elif what == "ideas":
        if kind != "lesson":
            raise ValueError("notlesson")
        want = b.get("answer")
        p = next((x for x in lesson_info(w)["prompts"] if (x["answer"] == want if want else not x["saved"])), None)
        if not p:
            raise ValueError("answer")
        text, step = _read(w / "dialogue" / p["file"]), 5
        chat = folder / f"ideas_{Path(p['answer']).stem}.json"
        chat.unlink(missing_ok=True)

        def save(answer: str, p=p) -> None:
            if ideas_save(app, w, {"answer": p["answer"], "text": answer}) is None and b.get("all"):
                app.run_action(w, "auto", {"what": "ideas", "all": True})   # the next prompt without an answer
    else:
        raise ValueError("what")
    pf, out = chat.with_suffix(".prompt.txt"), chat.with_suffix(".answer.txt")
    pf.write_text(text, encoding="utf-8")
    out.unlink(missing_ok=True)
    app.next_where = {"step": step, "work": w.name}
    return app.start(AUTO_TITLE, tools("ask_gemini.py", "--chat", chat, "--prompt-file", pf, "--out", out), w,
                     after=lambda job: save(_read(out)))


def ideas_save(app: "App", w: Path, b: dict):
    """A lesson's ideas answer from the chat -> ideas/<answer> (ideas.txt, or D1.txt... when each document had its own
    prompt). Once every prompt's answer is saved, the ideas are checked (a job); until then -> None."""
    answer = str(b.get("answer") or "")
    info = lesson_info(w)
    if not IDEAS_ANSWER.fullmatch(answer) or answer not in [p["answer"] for p in info["prompts"]]:
        raise ValueError("answer")
    text = FENCE.sub("", b.get("text") or "").strip("\n") + "\n"
    if not IDEA_RECORD.search(text):
        raise ValueError("noideas")
    (w / "ideas").mkdir(exist_ok=True)
    text = merge_records(_read(w / "ideas" / answer), text)
    (w / "ideas" / answer).write_text(text, encoding="utf-8")
    if all((w / "ideas" / p["answer"]).is_file() for p in info["prompts"]):
        return app.run_action(w, "ideas_check", {})
    return None


def summary_save(app: "App", w: Path, b: dict, check_cmd, record_check) -> "Job":
    """A Summary podcast's answer from the chat: its "TITLE:" line names the podcast, the summary (with its [src: Pn]
    marks) goes to summary/summary_he.txt (summary_ar.txt, summary.txt); then flow.py check-summary. A summary saved
    again is not finished until it is checked again."""
    f = app.dialogue_file(w)
    title, text = split_title(b.get("text") or "")
    summ = FENCE.sub("", text).strip("\n") + "\n"
    if len(summ.strip()) < 20:
        raise ValueError("empty")
    if not any(SUMMARY_TAG.match(x) for x in summ.splitlines()):
        raise ValueError("nosections")
    m = meta(w)
    old = _read(f) if f.is_file() else None
    rounds = (m.get("rounds") or 0) + 1 if old is not None and (m.get("check") or {}).get("items") else 0
    if old is not None and " ".join(old.split()) == " ".join(summ.split()):
        set_meta(w, rounds=rounds)
        raise ValueError("same")
    if title:
        set_meta(w, title=title)
    f.parent.mkdir(parents=True, exist_ok=True)
    if f.is_file():
        shutil.copy2(f, f.with_suffix(".txt.bak"))
    f.write_text(summ, encoding="utf-8")
    if m.get("final"):   # the finished text belonged to the summary before: made again once this one is checked
        (w / m["final"]).unlink(missing_ok=True)
    set_meta(w, anyway=None, rounds=rounds, final=None)
    return app.start("Checking the summary", check_cmd(), w, then=record_check)


def copy_out(w: Path, final: str) -> None:
    """The finished podcast also into the user's chosen folder (a Google Drive / OneDrive folder reaches the phone)."""
    target = store.load().get("copy_to")
    if not target:
        return
    m = meta(w)
    dst = Path(target) / "Podcaster" / safe_filename(m.get("course") or "", "")
    try:
        dst.mkdir(parents=True, exist_ok=True)
        shutil.copy2(w / final, dst / final)
        set_meta(w, copied_to=str(dst / final))
    except OSError:
        set_meta(w, copied_to=None)


def slug(name: str) -> str:
    """A folder name from a file name: letters (any script), digits and dashes."""
    stem = unicodedata.normalize("NFKC", Path(name).stem).strip().lower()
    s = re.sub(r"[^\w]+", "-", stem, flags=re.UNICODE).strip("-_")
    return s[:60] or "lesson"


def pdf_info(path: Path) -> dict:
    """Pages, and whether it has a text layer (else it's a scan and needs OCR)."""
    try:
        import pymupdf
    except ImportError:
        return {"pages": None, "scan": False}
    try:
        doc = pymupdf.open(str(path))
    except Exception:   # a damaged file: the import will say so, in its step
        return {"pages": None, "scan": False, "hebrew_text": False}
    with doc:
        n = doc.page_count
        sample = [doc[i] for i in range(min(n, 5))]
        chars = sum(len(p.get_text().strip()) for p in sample)
        hebrew = sum(1 for p in sample for ch in p.get_text() if "֐" <= ch <= "׿")
    return {"pages": n, "scan": chars < 200 * max(1, len(sample)) // 4, "hebrew_text": hebrew > chars * 0.3 if chars else False}


# ---------------------------------------------------------------- 1b. Read the text (design-ui.md section 1, tbd.md M1)
# Only the files the tools already write are read, and only the steps after OCR run again, with the tools' own options:
#   an English scan (run_pipeline.py source):  ocr/page_NNN.txt, ocr/pages.json, ocr/review.md (words under 60% confidence),
#     img/page_NNN.png (the page as Tesseract saw it), clean/low_reliability.md via paragraphs.json, clean/auto_fixes.tsv,
#     clean/suspect_words.md (suggestions). Fixes: fixes.tsv (wrong<TAB>right), read by clean_text.py -> clean, index,
#     batches, prompt.
#   a Hebrew PDF (pdf_text_layer.py):  source_he.ocr.json (each page's OCR, kept by the tool so a new run reads no page again),
#     source_he.review.md (Latin tokens in Hebrew text, with --repair), source_he.repairs.log. Fixes: fixes.tsv passed with
#     --fixes (text_repair.py: exact text, every occurrence) -> pdf_text_layer.py from its cache, import, prompt.
# A text PDF, .docx, .pptx or .txt has no OCR and nothing the tools doubt: no review.
REVIEW_PAGE = re.compile(r"^## (page_\d{3})\b")
REVIEW_WORD = re.compile(r"^- `(.*?)` \((\d+)\) in: ")
SUSPECT_ROW = re.compile(r"^- `(.+?)` x\d+ \([^)]*\): (.*)$")
HE_FIX_LOG = re.compile(r"^\[fixes\.tsv\] fix (?:x(\d+)|NOT FOUND): (.*?)(?: -> .*)?$")   # text_repair.repair's log
HE_OCR = ("heb+eng", 300, 4)     # pdf_text_layer.py as the app runs it: --lang heb+eng, its default --dpi and --psm
RTL_MARKS = re.compile(r"[‎‏‪-‮⁦-⁩]")   # as pdf_text_layer.py's MARKS
FIX_KINDS = ("DROP", "SPLIT", "HEAD")   # text_repair.py's other rows: kept as they are when the app writes fixes.tsv
FIXES_HEAD = "# wrong<TAB>right: the app's \"Read the text\" screen writes these rows; other lines are kept"
MAX_FIXES = 500


def review_kind(w: Path) -> str | None:
    if (w / "ocr" / "pages.json").is_file() and (w / "clean" / "paragraphs.json").is_file():
        return "scan"
    if (w / "source_he.ocr.json").is_file() and (w / "source_he.txt").is_file():
        return "hebrew"
    return None


def has_script(w: Path) -> bool:
    """A script cites the paragraphs by number: reading the text again could renumber them, so fixes wait for a new podcast."""
    return any(f.stat().st_size > 0 for f in [*(w / "dialogue").glob("dialogue*.txt"),   # a Summary podcast's summary too
                                               *(w / "summary").glob("summary*.txt"), w / "find" / "answer.txt"] if f.is_file())


def _read(f: Path) -> str:
    try:
        return f.read_text(encoding="utf-8-sig", errors="replace") if f.is_file() else ""
    except OSError:
        return ""


def _json(f: Path, default):
    try:
        return json.loads(f.read_text(encoding="utf-8")) if f.is_file() else default
    except (OSError, ValueError):
        return default


def scan_doubts(w: Path) -> dict[str, list[dict]]:
    """ocr/review.md -> {"page_001": [{"word", "conf"}]}."""
    out: dict[str, list[dict]] = {}
    page = None
    for line in _read(w / "ocr" / "review.md").splitlines():
        m = REVIEW_PAGE.match(line)
        if m:
            page = out.setdefault(m.group(1), [])
            continue
        m = REVIEW_WORD.match(line)
        if m and page is not None:
            page.append({"word": m.group(1), "conf": int(m.group(2))})
    return out


def he_review_tokens(w: Path) -> list[str]:
    """source_he.review.md rows `line N<TAB>token<TAB>context` -> the tokens, each once."""
    seen: dict[str, None] = {}
    for line in _read(w / "source_he.review.md").splitlines():
        parts = line.split("\t")
        if len(parts) >= 3 and parts[0].startswith("line "):
            seen.setdefault(parts[1], None)
    return list(seen)


def he_cache(w: Path) -> dict:
    c = _json(w / "source_he.ocr.json", {})
    return c if isinstance(c, dict) and isinstance(c.get("pages"), dict) else {"pages": {}}


def he_page_numbers(w: Path) -> list[int]:
    return sorted(int(p) for p in he_cache(w)["pages"] if str(p).isdigit())


def page_spec(pages: list[int]) -> str:
    """[1, 2, 3, 5] -> "1-3,5" (pdf_text_layer.py --pages)."""
    out, start = [], None
    for i, p in enumerate(pages):
        if start is None:
            start = p
        if i + 1 == len(pages) or pages[i + 1] != p + 1:
            out.append(f"{start}" if start == p else f"{start}-{p}")
            start = None
    return ",".join(out)


def he_cache_fits(w: Path, pdf: Path) -> bool:
    """True when pdf_text_layer.py will take every page from its cache (its key: the PDF and the OCR settings): no new OCR."""
    lang, dpi, psm = HE_OCR
    key = hashlib.sha256(pdf.read_bytes() + f"{lang}|{dpi}|{psm}".encode()).hexdigest()[:16]
    return he_cache(w).get("key") == key and bool(he_page_numbers(w))


def read_fixes(w: Path) -> list[dict]:
    """fixes.tsv's wrong<TAB>right rows (not comments, not text_repair.py's DROP/SPLIT/HEAD rows)."""
    rows = []
    for line in _read(w / "fixes.tsv").splitlines():
        parts = line.split("\t")
        if not line.strip() or line.lstrip().startswith("#") or parts[0] in FIX_KINDS or len(parts) < 2 or not parts[0].strip():
            continue
        rows.append({"wrong": parts[0].strip(), "right": parts[1].strip()})
    return rows


def clean_fixes(rows, kind: str) -> list[tuple[str, str]]:
    """The page's table -> (wrong, right) pairs to write. One line each (no tabs, single spaces); a row with no `right`, or
    the same text on both sides, is left out (a word clicked by mistake never deletes text). An English scan's fixes are
    whole words (clean_text.py matches them between word boundaries), so punctuation at their ends is dropped."""
    out: dict[str, str] = {}
    for r in rows if isinstance(rows, list) else []:
        if not isinstance(r, dict):
            continue
        wrong, right = (" ".join(str(r.get(k) or "").split()) for k in ("wrong", "right"))
        if kind == "scan":
            wrong, right = (re.sub(r"^\W+|\W+$", "", x) for x in (wrong, right))
        if not wrong or not right or wrong == right or wrong.startswith("#") or wrong in FIX_KINDS:
            continue
        out[wrong] = right
    return list(out.items())[:MAX_FIXES]


def write_fixes(w: Path, pairs: list[tuple[str, str]]) -> None:
    """fixes.tsv: the comments and DROP/SPLIT/HEAD rows already there stay, the wrong<TAB>right rows become PAIRS."""
    kept = [line for line in _read(w / "fixes.tsv").splitlines()
            if line != FIXES_HEAD and (line.lstrip().startswith("#") or line.split("\t")[0] in FIX_KINDS)]
    text = "\n".join([FIXES_HEAD, *kept, *(f"{a}\t{b}" for a, b in pairs)]) + "\n"
    (w / "fixes.tsv").write_text(text, encoding="utf-8")


def fix_status(w: Path, kind: str, rows: list[dict]) -> None:
    """Each saved row's result after the last reading: found (it changed the text) or not found (nothing matched)."""
    if kind == "hebrew":   # the tool's own log: "[fixes.tsv] fix x3: a -> b" or "[fixes.tsv] fix NOT FOUND: a"
        counts = {}
        for line in _read(w / "source_he.repairs.log").splitlines():
            m = HE_FIX_LOG.match(line)
            if m:
                counts[m.group(2)] = int(m.group(1) or 0)
        for r in rows:
            r["found"] = counts.get(r["wrong"])
        return
    text = "\n".join(str(p.get("text", "")) for p in _json(w / "clean" / "paragraphs.json", []) if isinstance(p, dict))
    # what the OCR read, its lines joined as clean_text.py joins them (a word broken by a hyphen at a line end made whole)
    raw = "\n".join(_read(f) for f in sorted((w / "ocr").glob("page_*.txt")))
    raw = " ".join(re.sub(r"(\w)[-¬]\n(\w)", r"\1\2", raw).split())
    for r in rows:   # clean_text.py applies a fix wherever it matches: found = in the OCR's text and gone from the clean text
        word = re.compile(rf"\b{re.escape(r['wrong'])}\b")
        r["found"] = None if not text else int(bool(word.search(raw)) and not word.search(text))


def review_summary(w: Path) -> dict | None:
    """For the podcast's page: is there a review, and how many places do the tools doubt."""
    kind = review_kind(w)
    if not kind:
        return None
    fixed = {r["wrong"] for r in read_fixes(w)}
    if kind == "scan":   # the doubtful words with no correction yet, and the flagged paragraphs
        doubts = sum(1 for page in scan_doubts(w).values() for x in page
                     if x["word"] not in fixed and re.sub(r"^\W+|\W+$", "", x["word"]) not in fixed)
        flagged = _read(w / "clean" / "low_reliability.md").count("\n- **P")
    else:
        doubts, flagged = sum(1 for x in he_review_tokens(w) if not any(x in f for f in fixed)), 0
    return {"kind": kind, "doubts": doubts, "flagged": flagged, "fixes": len(fixed)}


def review_data(w: Path) -> dict:
    """Everything the review screen shows: each page's text and doubtful words, flagged paragraphs, the automatic changes,
    suggestions, and the saved fixes with their result."""
    kind = review_kind(w)
    if not kind:
        raise LookupError("nothing to review")
    pages, auto, suggest, notes = [], [], {}, []
    if kind == "scan":
        meta_pages = [p for p in _json(w / "ocr" / "pages.json", []) if isinstance(p, dict) and "idx" in p]
        doubts = scan_doubts(w)
        offs: dict[int, int] = {}
        for p in meta_pages:   # clean_text.py: book page = image index + the most common (printed - index)
            if p.get("printed_page"):
                offs[p["printed_page"] - p["idx"]] = offs.get(p["printed_page"] - p["idx"], 0) + 1
        offset = max(offs, key=offs.get) if offs else 0
        flagged: dict[int, list[dict]] = {}
        for p in _json(w / "clean" / "paragraphs.json", []):
            if isinstance(p, dict) and p.get("reliability") == "review":
                flagged.setdefault(int(p.get("page") or 0) - offset, []).append(
                    {"id": p.get("id"), "flags": p.get("flags") or [], "text": str(p.get("text", ""))[:300]})
        for p in meta_pages:
            name = f"page_{p['idx']:03d}"
            pages.append({"n": p["idx"], "scan": p.get("scan_page"), "half": p.get("half"), "printed": p.get("printed_page"),
                          "conf": p.get("mean_conf"), "text": _read(w / "ocr" / (p.get("file") or name + ".txt")),
                          "doubts": doubts.get(name, []), "flagged": flagged.get(p["idx"], [])})
        for line in _read(w / "clean" / "auto_fixes.tsv").splitlines()[1:]:
            parts = line.split("\t")
            if len(parts) == 3:
                auto.append({"where": parts[0], "wrong": parts[1], "right": parts[2]})
        for line in _read(w / "clean" / "suspect_words.md").splitlines():
            m = SUSPECT_ROW.match(line)
            if m and m.group(2) != "no suggestion":
                suggest[m.group(1)] = [s.strip() for s in m.group(2).split(",") if s.strip()]
    else:
        tokens = he_review_tokens(w)
        cache = he_cache(w)["pages"]
        for n in he_page_numbers(w):
            blocks = [re.sub(r"\s+", " ", RTL_MARKS.sub("", b)).strip() for b in re.split(r"\n\s*\n", str(cache[str(n)]))]
            text = "\n\n".join(b for b in blocks if b)
            words = set(re.findall(r"\S+", text))
            pages.append({"n": n, "text": text, "flagged": [],
                          "doubts": [{"word": tk, "conf": None} for tk in tokens if any(tk in x for x in words)]})
        notes = [x for x in _read(w / "source_he.repairs.log").splitlines() if x.strip() and not HE_FIX_LOG.match(x)][:300]
    fixes = read_fixes(w)
    fix_status(w, kind, fixes)
    return {"kind": kind, "dir": "rtl" if kind == "hebrew" else "ltr", "pages": pages, "auto": auto[:500], "notes": notes,
            "suggest": suggest, "fixes": fixes, "locked": has_script(w)}


def page_png(w: Path, n: int) -> bytes | Path | None:
    """Page N's picture: an English scan's page as Tesseract saw it (img/page_NNN.png, kept by ocr_pdf.py), else the
    uploaded PDF's page drawn by PyMuPDF (the scan page's half for a two-page spread)."""
    kind = review_kind(w)
    if kind == "scan":
        f = w / "img" / f"page_{n:03d}.png"
        if f.is_file():
            return f
        info = next((p for p in _json(w / "ocr" / "pages.json", []) if isinstance(p, dict) and p.get("idx") == n), None)
        if not info:
            return None
        pno, half = info.get("scan_page"), info.get("half")
    elif kind == "hebrew":
        if n not in he_page_numbers(w):
            return None
        pno, half = n, "single"
    else:
        return None
    up = sorted((w / "_upload").glob("*.pdf")) if (w / "_upload").is_dir() else []
    if not up or not pno:
        return None
    try:
        import pymupdf
        with pymupdf.open(str(up[0])) as doc:
            if not 1 <= pno <= doc.page_count:
                return None
            page = doc[pno - 1]
            r = page.rect
            clip = (pymupdf.Rect(r.x0, r.y0, (r.x0 + r.x1) / 2, r.y1) if half == "left"
                    else pymupdf.Rect((r.x0 + r.x1) / 2, r.y0, r.x1, r.y1) if half == "right" else None)
            return page.get_pixmap(dpi=130, clip=clip).tobytes("png")
    except Exception:   # a damaged file: no picture, the text still shows
        return None


def test_key(key: str) -> tuple[bool, str]:
    """Lists the Gemini models with KEY: a free call that uses none of the day's audio requests."""
    req = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models?pageSize=1",
                                 headers={"x-goog-api-key": key.strip()})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status == 200, "ok"
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        if "API_KEY_INVALID" in body or e.code == 400:
            return False, "invalid"
        if "location" in body.lower() or "region" in body.lower():
            return False, "region"
        return False, f"http {e.code}"
    except (urllib.error.URLError, OSError):
        return False, "offline"


NET = {"at": 0.0, "result": None}
NET_LOCK = threading.Lock()


def net_status(again: bool = False) -> dict:
    """appenv.internet(), kept for a minute when fine and 15 seconds when not, so the page can ask on every refresh. One
    check at a time: a second caller waits for the running one and gets its answer."""
    with NET_LOCK:
        r = NET["result"]
        if again or r is None or time.time() - NET["at"] > (60 if r["ok"] else 15):
            NET["result"], NET["at"] = appenv.internet(), time.time()
        return NET["result"] | {"age": round(time.time() - NET["at"])}


# ---------------------------------------------------------------- HTTP
def make_handler(app: App):
    tools = lambda name, *args: appenv.tool_cmd(name, *[str(a) for a in args])  # noqa: E731

    class H(BaseHTTPRequestHandler):
        server_version = "Podcaster"

        def log_message(self, *a):   # quiet
            pass

        # ---- helpers
        def send(self, code: int, body, ctype="application/json; charset=utf-8"):
            data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def send_file(self, f: Path, ctype: str):
            """A file, or the part a player asks for (HTTP Range): seeking and resuming need it."""
            size = f.stat().st_size
            m = re.match(r"bytes=(\d*)-(\d*)", self.headers.get("Range", ""))
            start, end = 0, size - 1
            if m and (m.group(1) or m.group(2)):
                if m.group(1):
                    start, end = int(m.group(1)), int(m.group(2)) if m.group(2) else size - 1
                else:   # the last N bytes
                    start = max(0, size - int(m.group(2)))
                end = min(end, size - 1)
                if start > end:
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{size}")
                    self.end_headers()
                    return None
            with f.open("rb") as fh:
                fh.seek(start)
                data = fh.read(end - start + 1)
            self.send_response(206 if m and (m.group(1) or m.group(2)) else 200)
            self.send_header("Content-Type", ctype)
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(len(data)))
            if m and (m.group(1) or m.group(2)):
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.end_headers()
            self.wfile.write(data)
            return None

        def body(self) -> dict:
            """The JSON body, read once. Every POST except an upload reads it first, even when unused: a connection closed with
            unread data in it is reset by Windows, and the page then sees an error instead of the answer."""
            if not hasattr(self, "_body"):
                n = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(n) if n else b""
                try:
                    self._body = json.loads(raw or b"{}")
                except ValueError:
                    self._body = {}
            return self._body

        def authorised(self) -> bool:
            return app.token_ok(self.headers.get("X-Token", ""))

        # ---- GET
        def do_GET(self):
            u = urllib.parse.urlparse(self.path)
            p, q = u.path, urllib.parse.parse_qs(u.query)
            if not p.startswith("/api/"):
                f = (UI / (p.lstrip("/") or "index.html")).resolve()
                if f.parent != UI.resolve() or not f.is_file():
                    return self.send(404, {"error": "not found"})
                return self.send(200, f.read_bytes(), (mimetypes.guess_type(f.name)[0] or "text/plain") + "; charset=utf-8")
            if p.startswith("/api/voicefile/"):   # a voice sample (wav), for <audio>: the token in the address
                if not app.token_ok(q.get("t", [""])[0]):
                    return self.send(403, {"error": "token"})
                f = voice_sample_path(urllib.parse.unquote(p.rsplit("/", 1)[1]), store.load()["podcast_lang"])
                return self.send_file(f, "audio/wav") if f else self.send(404, {"error": "no sample"})
            m = re.fullmatch(r"/api/work/([^/]+)/prompt\.txt", p)
            if m:   # a download link can't send headers either: the token comes in the address
                if not app.token_ok(q.get("t", [""])[0]):
                    return self.send(403, {"error": "token"})
                w = app.work(urllib.parse.unquote(m.group(1)))
                text = full_prompt(w)
                if not text:
                    return self.send(404, {"error": "no prompt yet"})
                data = text.encode("utf-8-sig")      # with a BOM, so Notepad and every chat read the Hebrew right
                fname = f"{safe_filename(meta(w).get('title') or w.name, 'podcast')} - prompt.txt"
                self.send_response(200)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Disposition", "attachment; filename=\"prompt.txt\"; filename*=UTF-8''"
                                 + urllib.parse.quote(fname))
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(data)
                return
            m = re.fullmatch(r"/api/work/([^/]+)/(ideas_prompt|summary|find|script)\.txt", p)
            if m:   # the modes: a lesson's ideas prompt (?file=), a summary's reading text, as a file to save; the script as
                # the chat wrote it (its TITLE line first), for a new chat when the first one is lost (run, 2026-12-24)
                if not app.token_ok(q.get("t", [""])[0]):
                    return self.send(403, {"error": "token"})
                w = app.work(urllib.parse.unquote(m.group(1)))
                if m.group(2) == "find":   # Find in sources: the findings as they are read
                    f = app.dialogue_file(w)
                    text = find_reading(w, _read(f), store.load()["podcast_lang"], meta(w).get("title")) if f.is_file() else ""
                    fname = f"{safe_filename(meta(w).get('title') or w.name, 'findings')}.txt"
                elif m.group(2) == "script":
                    f = app.dialogue_file(w)
                    title = meta(w).get("title")
                    text = ((f"TITLE: {title}\n" if title else "") + _read(f)) if f.is_file() else ""
                    fname = f"{safe_filename(title or w.name, 'podcast')} - script.txt"
                elif m.group(2) == "summary":
                    f = app.dialogue_file(w)
                    text = reading_text(w, _read(f), store.load()["podcast_lang"], meta(w).get("title")) if f.is_file() else ""
                    fname = f"{safe_filename(meta(w).get('title') or w.name, 'summary')}.txt"
                else:
                    fname = q.get("file", [""])[0]
                    text = _read(w / "dialogue" / fname) if IDEAS_PROMPT.fullmatch(fname) else ""
                    fname = f"{safe_filename(meta(w).get('title') or w.name, 'lesson')} - {Path(fname).stem}.txt"
                if not text:
                    return self.send(404, {"error": "nothing yet"})
                data = text.encode("utf-8-sig")
                self.send_response(200)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Disposition", "attachment; filename=\"text.txt\"; filename*=UTF-8''"
                                 + urllib.parse.quote(fname))
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(data)
                return
            m = re.fullmatch(r"/api/work/([^/]+)/page/(\d{1,4})\.png", p)
            if m:   # a page's picture for the review screen (<img>: the token in the address)
                if not app.token_ok(q.get("t", [""])[0]):
                    return self.send(403, {"error": "token"})
                try:
                    img = page_png(app.work(urllib.parse.unquote(m.group(1))), int(m.group(2)))
                except LookupError as e:
                    return self.send(404, {"error": str(e)})
                if img is None:
                    return self.send(404, {"error": "no picture"})
                return self.send_file(img, "image/png") if isinstance(img, Path) else self.send(200, img, "image/png")
            if p.startswith("/api/audio/"):   # <audio> can't send headers: the token comes in the address
                if not app.token_ok(q.get("t", [""])[0]):
                    return self.send(403, {"error": "token"})
                _, _, name, fname = p.split("/", 4)[1:]
                w = app.work(urllib.parse.unquote(name))
                f = (w / "audio_dialogue" / urllib.parse.unquote(fname)).resolve()
                if not f.is_file():   # the finished file sits in the podcast's own folder
                    f = (w / urllib.parse.unquote(fname)).resolve()
                if f.parent not in ((w / "audio_dialogue").resolve(), w) or not f.is_file() or f.suffix != ".mp3":
                    return self.send(404, {"error": "not found"})
                return self.send_file(f, "audio/mpeg")
            if not self.authorised():
                return self.send(403, {"error": "token"})
            try:
                if p == "/api/machine":   # this PC's processor and graphics; ?again=1 looks again
                    return self.send(200, machine_info(again=q.get("again", [""])[0] == "1"))
                if p == "/api/net":   # can this PC reach Gemini (and the downloads)? ?again=1 checks now
                    return self.send(200, net_status(again=q.get("again", [""])[0] == "1"))
                if p == "/api/update":   # a newer version on GitHub Releases (checked in the background)
                    return self.send(200, dict(app.updates.state))
                if p == "/api/current":   # the running tool job, if any: every screen looks every few seconds (follow it)
                    job = app.current
                    return self.send(200, {"job": job.state(10**9) if job and job.ended is None else None})
                if p == "/api/state":
                    s = store.load()
                    import main as appmain
                    works = app.works()
                    return self.send(200, {"settings": s, "keys": [store.masked(k) for k in store.keys()],
                                           "semesters": semesters.listing(app.output(), works),
                                           "key_usage": key_usage(store.keys()),
                                           "extras": extras.status(), "plan": appmain.plan(app.env()),
                                           "folders": store.output_choices(), "drive": drive_folder(),
                                           "phone": app.phone_url,
                                           "works": works, "app_dir": str(appenv.ROOT),
                                           "job": app.current.state(10**9) if app.current else None,
                                           "channel": update_channel(), "beta": beta_features(),
                                           "download": (app.download.state(10**9) | {"progress": download_progress(app.download)}
                                                        if app.download else None),
                                           "bin": len(bin_items(app.output())), "os": OS_NAME,
                                           "layout": "app" if appenv.layout()["python"] else "repo"})
                if p == "/api/voices":
                    lang = store.load()["podcast_lang"]
                    return self.send(200, {"voices": [{"name": n, "style": st, "sample": bool(voice_sample_path(n, lang))}
                                                      for n, st in VOICES], "featured": 8})
                if p == "/api/search":   # the words in titles, courses, tags and scripts
                    needle = (q.get("q", [""])[0]).strip().lower()
                    hits = []
                    for d in app.works():
                        hay = " ".join([d["name"], d.get("title") or "", d.get("course") or "", " ".join(d.get("tags") or [])])
                        dlg = app.dialogue_file(app.output() / d["name"])
                        if needle and (needle in hay.lower() or (dlg.is_file() and needle in dlg.read_text(
                                encoding="utf-8-sig", errors="replace").lower())):
                            hits.append(d["name"])
                    return self.send(200, {"names": hits})
                if p == "/api/bin":
                    return self.send(200, {"bin": bin_items(app.output())})
                m = re.fullmatch(r"/api/work/([^/]+)", p)
                if m:
                    return self.send(200, app.detail(app.work(urllib.parse.unquote(m.group(1)))))
                m = re.fullmatch(r"/api/work/([^/]+)/prompt", p)
                if m:
                    return self.send(200, {"text": full_prompt(app.work(urllib.parse.unquote(m.group(1))))})
                m = re.fullmatch(r"/api/work/([^/]+)/review", p)
                if m:
                    return self.send(200, review_data(app.work(urllib.parse.unquote(m.group(1)))))
                m = re.fullmatch(r"/api/work/([^/]+)/ideas_prompt", p)
                if m:   # a lesson's ideas prompt (?file=ideas_prompt.md or ideas_prompt_D2.md)
                    w = app.work(urllib.parse.unquote(m.group(1)))
                    fname = q.get("file", [""])[0]
                    return self.send(200, {"text": _read(w / "dialogue" / fname) if IDEAS_PROMPT.fullmatch(fname) else ""})
                m = re.fullmatch(r"/api/work/([^/]+)/improve", p)
                if m:
                    w = app.work(urllib.parse.unquote(m.group(1)))
                    kind = meta(w).get("kind") or "single"
                    who = ""
                    if q.get("stage", [""])[0] == "ideas":   # a lesson's ideas check: one request per chat (?answer=D2.txt)
                        info, kind = lesson_info(w), "ideas"
                        check, answer = info["check"] or {}, q.get("answer", [""])[0]
                        if answer and check:
                            check = {**check, "items": prompt_findings(info, answer)}
                            names = {d["id"]: d["name"] for d in info["docs"]}
                            who = ", ".join(f"{x} ({names.get(x, '')})" for x in sorted(prompt_docs(info, answer) or [],
                                                                                         key=lambda x: int(x[1:])))
                    else:
                        check = app.summary(w).get("check") or {}
                    kind = kind if kind in ("lesson", "summary", "ideas", "find") else "single"
                    return self.send(200, {"text": improvement_request(check, store.load()["podcast_lang"], kind, who)
                                           if check and check.get("items") else ""})
                m = re.fullmatch(r"/api/job/(\w+)", p)
                if m:
                    job = app.jobs.get(m.group(1))
                    return self.send(200, job.state(int(q.get("since", ["0"])[0])) if job else {"error": "no job"})
                return self.send(404, {"error": "not found"})
            except LookupError as e:
                return self.send(404, {"error": str(e)})
            except Exception as e:  # noqa: BLE001 - an answer, not a dropped connection (the page said "network error")
                return self.internal(e)

        def internal(self, e: Exception):
            """A bug on the server: its trace in the console, and a 500 answer the page shows as an error."""
            import traceback
            traceback.print_exc()
            return self.send(500, {"error": f"internal error: {type(e).__name__}: {e}"[:300]})

        # ---- POST
        def do_POST(self):
            p = urllib.parse.urlparse(self.path).path
            name = urllib.parse.unquote(self.headers.get("X-Filename", ""))
            if p != "/api/upload" or not self.authorised() or Path(name).suffix.lower() not in SOURCE_KINDS:
                self.body() if p != "/api/upload" else self.rfile.read(int(self.headers.get("Content-Length") or 0))
            if not self.authorised():
                return self.send(403, {"error": "token"})
            try:
                if p == "/api/upload":
                    return self.upload()
                if p == "/api/settings":
                    before = update_channel()
                    saved = store.save(self.body())
                    if update_channel() != before:   # another channel: look for its newest version now
                        threading.Thread(target=app.updates.check, daemon=True).start()
                    return self.send(200, saved)
                if p == "/api/keys/test":
                    ok, why = test_key(self.body().get("key", ""))
                    return self.send(200, {"ok": ok, "why": why})
                if p == "/api/keys/add":
                    key = self.body().get("key", "").strip()
                    dup = bool(key) and key in store.keys()   # said on the page: it was skipped silently (run, 2026-12-24)
                    if key and not dup:
                        store.set_keys(store.keys() + [key])
                    return self.send(200, {"keys": [store.masked(k) for k in store.keys()], "dup": dup})
                if p == "/api/keys/remove":
                    i = int(self.body()["index"])
                    ks = store.keys()
                    store.set_keys(ks[:i] + ks[i + 1:])
                    return self.send(200, {"keys": [store.masked(k) for k in store.keys()]})
                if p == "/api/voices/sample":   # one Gemini request, once per voice and language; kept afterwards
                    voice = self.body().get("voice", "")
                    if voice not in dict(VOICES):
                        return self.send(400, {"error": "voice"})
                    lang = store.load()["podcast_lang"]
                    if not voice_sample_path(voice, lang):
                        if not store.keys():
                            return self.send(400, {"error": "nokey"})
                        try:
                            make_voice_sample(voice, lang, store.keys()[0])
                        except (SystemExit, Exception) as e:   # the tool's call exits on API errors
                            return self.send(502, {"error": f"sample failed: {str(e)[:200]}"})
                    return self.send(200, {"ok": True})
                if p == "/api/request":   # the home page's request box: the user's words only
                    text = (self.body().get("text") or "").strip()
                    if not text:
                        return self.send(400, {"error": "empty"})
                    return self.send(200, {"sent": send_request(text)})
                if p == "/api/phone":
                    if self.body().get("on"):
                        return self.send(200, {"url": app.phone_on()})
                    app.phone_off()
                    return self.send(200, {"url": ""})
                if p == "/api/bin/restore":
                    return self.send(200, {"work": restore_from_bin(app.output(), self.body().get("id", ""))})
                if p in ("/api/bin/delete", "/api/bin/empty"):   # forever (Windows' Recycle Bin or the Mac's Trash still gets it)
                    root = (app.output() / BIN).resolve()
                    ids = [self.body().get("id", "")] if p == "/api/bin/delete" else [x["id"] for x in bin_items(app.output())]
                    for item_id in ids:
                        item = (root / item_id).resolve()
                        if item.parent == root and item.is_dir():
                            recycle(item)
                    return self.send(200, {"bin": bin_items(app.output())})
                if p == "/api/update/check":   # Settings: "Check for updates"
                    self.body()
                    return self.send(200, app.updates.check())
                if p == "/api/update/apply":   # installer only: download, swap, restart (never during a job)
                    self.body()
                    if (app.current and app.current.ended is None) or (app.download and app.download.ended is None):
                        return self.send(409, {"error": "busy"})
                    return self.send(200, app.updates.apply(app))
                if p == "/api/setup/done":
                    return self.send(200, store.save({"setup_done": True}))
                if p.startswith("/api/extras/"):
                    app.next_where = {"step": "extras"}
                if p == "/api/extras/install":
                    ids = [i for i in self.body().get("ids", []) if i in extras.EXTRAS and extras.available(i)]
                    if not ids:
                        return self.send(400, {"error": "nothing chosen"})
                    job = app.start("Downloading the extra tools", [sys.executable, str(HERE / "extras.py"), "install", *ids],
                                    appenv.ROOT, background=True)
                    return self.send(200, job.state())
                if p == "/api/extras/find":
                    job = app.start("Looking for the extra tools on this PC", [sys.executable, str(HERE / "extras.py"), "find"],
                                    appenv.ROOT)
                    return self.send(200, job.state())
                if p == "/api/doctor":
                    app.next_where = {"step": "check"}
                    if app.download and app.download.ended is None:   # the check tests the new tools too: after them
                        return self.send(409, {"error": "downloading"})
                    job = app.start("Self-check", [sys.executable, str(HERE / "main.py"), "--doctor"], appenv.ROOT)
                    return self.send(200, job.state())
                if p == "/api/open":
                    b = self.body()
                    target = app.work(b["work"]) if b.get("work") else app.output()
                    if b.get("sub"):
                        target = target / b["sub"]
                    open_folder(target)
                    return self.send(200, {"ok": True})
                if p.startswith("/api/job/") and p.endswith("/cancel"):
                    job = app.jobs.get(p.split("/")[3])
                    if job:
                        job.cancel()
                    return self.send(200, {"ok": True})
                m = re.fullmatch(r"/api/job/(\w+)/report(/send)?", p)
                if m:   # .../report: the report to show; .../report/send: the same report to the author's form
                    job = app.jobs.get(m.group(1))
                    if not job:
                        return self.send(404, {"error": "no job"})
                    b = self.body()
                    report = problem_report(job, b.get("step", "?"), [x["id"] for x in extras.status() if x["installed"]])
                    work = (getattr(job, "where", None) or {}).get("work")
                    source = report_source(app.output() / work) if work else ""
                    if m.group(2):
                        return self.send(200, {"sent": send_report(report, source if b.get("attach") else "", b.get("images"))})
                    title = f"Problem: {job.title} (exit {job.code})"
                    url = REPO_ISSUES + "?" + urllib.parse.urlencode({"title": title, "labels": "bug", "body": report[:6000]})
                    return self.send(200, {"text": report, "issue_url": url, "can_send": can_send_report(), "attach_chars": len(source)})
                m = re.fullmatch(r"/api/semesters/(rename|add|select)", p)
                if m:   # beta: the podcasts page's semesters (app/semesters.py)
                    b = self.body()
                    if m.group(1) == "rename":
                        semesters.rename(app.output(), str(b.get("id", "")), str(b.get("name") or ""))
                    elif m.group(1) == "add":
                        semesters.select(app.output(), semesters.add_next(app.output()))
                    else:
                        semesters.select(app.output(), str(b.get("id") or ""))
                    return self.send(200, semesters.listing(app.output(), app.works()))
                if p == "/api/quit":
                    self.send(200, {"ok": True})
                    threading.Thread(target=self.server.shutdown, daemon=True).start()
                    return None
                m = re.fullmatch(r"/api/work/([^/]+)/(\w+)", p)
                if m:
                    return self.work_action(app.work(urllib.parse.unquote(m.group(1))), m.group(2), self.body())
                return self.send(404, {"error": "not found"})
            except LookupError as e:
                return self.send(404, {"error": str(e)})
            except RuntimeError as e:
                return self.send(409, {"error": str(e)})
            except Exception as e:  # noqa: BLE001
                return self.internal(e)

        def upload(self):
            name = urllib.parse.unquote(self.headers.get("X-Filename", "lesson.txt"))
            if Path(name).suffix.lower() not in SOURCE_KINDS:
                return self.send(400, {"error": "Use a .pdf, .docx, .pptx or .txt file"})
            return self.upload_files(name)   # the modes: 1-7 files first, then the mode (beta until 1.2)

        def upload_files(self, name: str):
            """The modes: a new podcast starts with its first file, the mode not picked yet (kind "new": nothing is
            read until it is); X-Work adds a file to such a podcast, up to MAX_FILES."""
            left = int(self.headers.get("Content-Length") or 0)
            target = urllib.parse.unquote(self.headers.get("X-Work", ""))
            if target:
                try:
                    w = app.work(target)
                except LookupError:
                    self.rfile.read(left)
                    raise
                if meta(w).get("kind") != "new" or len(uploads(w)) >= MAX_FILES:
                    self.rfile.read(left)
                    return self.send(400, {"error": "full" if meta(w).get("kind") == "new" else "nokind"})
            else:
                base, k = slug(name), 2
                w = app.output() / base
                while w.exists():
                    w = app.output() / f"{base}-{k}"
                    k += 1
            (w / "_upload").mkdir(parents=True, exist_ok=True)
            dest, k = w / "_upload" / Path(name).name, 2
            while dest.exists():   # the same name twice: "name (2).pdf"
                dest = w / "_upload" / f"{Path(name).stem} ({k}){Path(name).suffix}"
                k += 1
            h = hashlib.sha256()
            with dest.open("wb") as f:
                while left > 0:
                    chunk = self.rfile.read(min(left, 1 << 20))
                    if not chunk:
                        break
                    f.write(chunk)
                    h.update(chunk)
                    left -= len(chunk)
            if target:
                set_meta(w, files=[*(n for n in (meta(w).get("files") or []) if n != dest.name), dest.name])
            else:
                set_meta(w, source_sha256=h.hexdigest(), source_name=dest.name, files=[dest.name], kind="new",
                         mode="quick" if store.load()["quick_mode"] else "detailed",   # quick mode: once "single" is picked
                         auto=store.load()["auto_prompt"],   # quick mode writes the script with Gemini (Auto prompt)
                         semester=semesters.for_new_podcast(app.output()))   # the semester the podcasts page shows
            return self.send(200, app.detail(w))

        def work_action(self, w: Path, action: str, b: dict):
            if action in RUNNABLE:   # the same steps quick mode starts by itself (App.run_action)
                set_meta(w, quick_failed=None)   # the user acted: quick mode may go on
                try:
                    job = app.run_action(w, action, b)
                except ValueError as e:
                    return self.send(400, {"error": str(e)})
                return self.send(200, {**job.state(), **({"title": meta(w).get("title")} if action == "save" else {})})
            if action == "retry":   # quick mode: go on after a failure the user has seen, or after adding a key
                set_meta(w, quick_failed=None, quota_until=None)
                app.advance(w)
                return self.send(200, {"ok": True})
            if action == "check_report":   # the chat couldn't fix the script in ROUND_LIMIT rounds: a report (send: to the form)
                text = check_report(w, app.detail(w))
                source = report_source(w)
                if b.get("send"):
                    return self.send(200, {"sent": send_report(text, source if b.get("attach") else "", b.get("images"))})
                url = REPO_ISSUES + "?" + urllib.parse.urlencode({"title": "Script check: not fixed after several rounds",
                                                                   "labels": "bug", "body": text[:6000]})
                return self.send(200, {"text": text, "issue_url": url, "can_send": can_send_report(), "attach_chars": len(source)})
            if action == "anyway":   # make the podcast although the check found must-fix items (after ROUND_LIMIT rounds)
                set_meta(w, anyway=True, quick_failed=None)
                if meta(w).get("kind") in ("summary", "find"):   # used as it is: ready to read, and copied out
                    summary_finish(app, w)
                app.advance(w)
                return self.send(200, {"ok": True})
            if action == "kind":   # the modes (beta): the mode of a new podcast, picked after its files are added
                k, n = b.get("kind"), len(uploads(w))
                if meta(w).get("kind") != "new" or k not in KINDS:
                    return self.send(400, {"error": "kind"})
                if k == "find" and not beta_features():   # Find in sources is still in beta (design-find-mode.md)
                    return self.send(400, {"error": "beta"})
                if (k == "lesson" and not 2 <= n <= MAX_FILES) or (k == "find" and not 1 <= n <= MAX_FILES) \
                        or (k in ("single", "summary") and n != 1):
                    return self.send(400, {"error": "count"})
                set_meta(w, kind=k, **({} if k == "single" else {"mode": "detailed"}))   # quick mode: the single-file flow's
                if k == "single":
                    app.advance(w)   # quick mode reads the file at once, as a podcast made before the modes
                return self.send(200, app.detail(w))
            if action == "unupload":   # a file added by mistake, before the mode is picked
                files = uploads(w)
                fname = str(b.get("file") or "")
                if meta(w).get("kind") != "new" or fname not in files:
                    return self.send(400, {"error": "file"})
                if len(files) == 1:
                    return self.send(400, {"error": "last"})
                (w / "_upload" / fname).unlink()
                rest = [x for x in files if x != fname]
                set_meta(w, files=rest, source_name=rest[0], source_sha256=None)   # upload_hash() works it out again
                return self.send(200, app.detail(w))
            if action == "ideas_save":   # a lesson's ideas answer; checked once every prompt's answer is in
                try:
                    job = ideas_save(app, w, b)
                except ValueError as e:
                    return self.send(400, {"error": str(e)})
                return self.send(200, job.state() if job else {"saved": True})
            if action == "organise":   # a course and tags, for the podcasts page
                tags = [x.strip() for x in str(b.get("tags", "")).split(",") if x.strip()][:12]
                course = (b.get("course") or "").strip()[:80] or None
                set_meta(w, course=course, tags=tags)
                sem = str(b.get("semester") or "")
                if re.fullmatch(r"\d{4}-(a|b|summer)", sem):   # beta: the podcast's semester; its course belongs to it
                    set_meta(w, semester=sem)
                    semesters.add_course(app.output(), sem, course or "")
                return self.send(200, app.detail(w))
            if action == "listened":
                set_meta(w, listened=bool(b.get("value")))
                return self.send(200, {"ok": True})
            s = store.load()
            app.next_where = {"step": {"import": 1, "reuse_from": 1, "prompt": 2, "save": 3, "check": 3, "audio": 4,
                                       "another": 2}.get(action), "work": w.name}
            if action == "mode":   # quick (only what needs the user) or detailed (every step)
                set_meta(w, mode="quick" if b.get("mode") == "quick" else "detailed")
                return self.send(200, app.detail(w))
            if action == "rename":   # the podcast's name; its finished file follows it
                title = (b.get("title") or "").strip()
                if not title:
                    return self.send(400, {"error": "empty"})
                m0 = meta(w)
                if m0.get("final") and (w / m0["final"]).is_file():
                    new = safe_filename(title, w.name) + (Path(m0["final"]).suffix or ".mp3")   # .txt: a written summary
                    if new != m0["final"]:
                        (w / m0["final"]).replace(w / new)
                        set_meta(w, final=new)
                set_meta(w, title=title)
                return self.send(200, app.detail(w))
            if action == "rate":   # 0.5 to 5 stars, halves allowed; words asked for under 4
                try:
                    stars = float(b.get("stars"))
                except (TypeError, ValueError):
                    return self.send(400, {"error": "stars"})
                if not (0.5 <= stars <= 5 and (stars * 2).is_integer()):
                    return self.send(400, {"error": "stars"})
                comment = (b.get("comment") or "").strip()
                set_meta(w, rating=stars, rating_comment=comment, rated_at=time.time())
                return self.send(200, {"ok": True, "sent": send_rating(stars, comment)})
            if action == "delete":
                job = app.current
                # the same folder however it is written (a short 8.3 name, as on GitHub's test machine, is the same folder)
                if job and job.ended is None and Path(job.cwd).resolve() == w.resolve():
                    # an unfinished podcast whose step is running: with "stop", the step is stopped first (the page asks)
                    if not (b.get("stop") and b.get("what") != "audio"):
                        raise RuntimeError("busy: a job of this podcast is running")
                    job.cancel()
                    for _ in range(150):           # up to 15 s for the tool to end and let go of its files
                        if job.ended is not None:
                            break
                        time.sleep(0.1)
                    else:
                        raise RuntimeError("busy: the running step did not stop; try again")
                if b.get("what") == "audio":   # the audio only, to the bin: the podcast and its script stay
                    to_bin(app.output(), w, "audio")
                    return self.send(200, app.detail(w))
                # the whole podcast: its read article stays in the library, so the same file isn't read again
                if (w / "clean" / "paragraphs.json").is_file():
                    m0 = meta(w)
                    key = upload_hash(w) or ("folder-" + w.name)
                    lib = app.output() / LIBRARY / key
                    lib.mkdir(parents=True, exist_ok=True)
                    copy_article(w, lib)
                    set_meta(lib, source_sha256=m0.get("source_sha256") or upload_hash(w), title=m0.get("title"),
                             source_name=m0.get("source_name"), deleted_from=w.name)
                shutil.rmtree(app.output() / STAGING / w.name, ignore_errors=True)   # a lesson's files left from a failed read
                to_bin(app.output(), w, "podcast")
                return self.send(200, {"ok": True})
            if action == "another":   # a new podcast from the same article: its text is not read again
                base = re.sub(r"-\d+$", "", w.name)
                k, new = 2, None
                while new is None or new.exists():
                    new = app.output() / f"{base}-{k}"
                    k += 1
                m0 = meta(w)
                if m0.get("kind") == "new":
                    return self.send(400, {"error": "nokind"})
                new.mkdir()
                copy_article(w, new)
                set_meta(new, reused_from=w.name, source_sha256=m0.get("source_sha256"),
                         mode=m0.get("mode") or "detailed",   # the new podcast keeps its parent's mode
                         semester=semesters.of_podcast(m0, w))   # and its semester
                kept = {k: m0[k] for k in ("kind", "files", "lesson_names", "lesson_name", "ideas_check", "question") if m0.get(k)}
                if m0.get("kind") == "lesson" and m0.get("course"):
                    kept["course"] = m0["course"]
                if kept:   # the modes: the same mode; a lesson keeps its documents, names and checked ideas
                    set_meta(new, **kept)
                if m0.get("kind") == "find":   # the same files: the prompt again, the question ready to change
                    cmd = tools("find.py", "prompt", new, "--question", m0.get("question") or "?", "--language", s["podcast_lang"])
                elif m0.get("kind") == "lesson":   # its ideas are kept: the script's prompt at once
                    cmd = tools("run_pipeline.py", "prompt-multi", "--work", new, "--stage", "dialogue", "--language",
                                s["podcast_lang"], "--topic", lesson_topic(m0.get("course") or "", m0.get("lesson_name") or ""))
                else:
                    cmd = tools("run_pipeline.py", "prompt", "--work", new, "--language", s["podcast_lang"])
                job = app.start("Making the prompt", cmd, new)
                return self.send(200, {**job.state(), "work": new.name})
            return self.send(404, {"error": f"unknown action {action}"})

    return H


def serve(port: int = 0, open_browser: bool = True) -> None:
    app = App()
    httpd = ThreadingHTTPServer(("127.0.0.1", port), make_handler(app))
    url = f"http://127.0.0.1:{httpd.server_address[1]}/#t={app.token}"
    threading.Thread(target=app.scheduler, daemon=True).start()   # quick mode and the daily-limit wait go on by themselves
    threading.Thread(target=app.updates.loop, daemon=True).start()   # a newer version: checked soon after the start, then every 6 h
    if OWN_GROUP and threading.current_thread() is threading.main_thread():
        # macOS, Linux: closing the Terminal window (SIGHUP) or a kill ends the jobs too, as Quit does
        import signal

        def stop(signum, frame):
            for s in (signal.SIGHUP, signal.SIGTERM):   # a second signal (uv passes it on too) must not cut app.close short
                signal.signal(s, signal.SIG_IGN)
            raise SystemExit(0)
        for sig in (signal.SIGHUP, signal.SIGTERM):
            signal.signal(sig, stop)
    print(f"Podcaster is running at {url}", flush=True) if sys.stdout else None
    if open_browser:
        import webbrowser
        webbrowser.open(url)
    try:
        httpd.serve_forever()
    finally:
        app.close()
