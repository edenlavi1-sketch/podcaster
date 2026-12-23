"""Podcaster app entry point (started by Podcaster.exe; on a Mac by app/launchers/Podcaster.command; design-ui.md section 2).

    python app/main.py                 start the app: the local server (app/server.py) and the UI in the default browser
        [--port N] [--no-open]         (phase 2 puts the UI in its own window)
    python app/main.py --doctor        check the app folder: Python and the tools' packages, https certificates, ffmpeg,
                                       Tesseract (eng, heb) and one OCR, the uv stand-in, how a tool starts (its folder on
                                       sys.path, UTF-8 output through a pipe), and one real tool run (`run_pipeline.py import`)
    --doctor without a console (pythonw.exe): the report goes to %LOCALAPPDATA%/Podcaster/logs/doctor.txt and is opened.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import appenv  # noqa: E402

SHALOM = "שלום"

PACKAGES = """
import json, importlib.metadata as md
out = {}
for mod, dist in [("pymupdf", "pymupdf"), ("cv2", "opencv-python-headless"), ("numpy", "numpy"), ("symspellpy", "symspellpy"),
                  ("docx", "python-docx"), ("lxml", "lxml"), ("imageio_ffmpeg", "imageio-ffmpeg")]:
    try:
        __import__(mod)
        out[dist] = md.version(dist)
    except Exception as e:
        out[dist] = "MISSING: " + type(e).__name__ + ": " + str(e)[:160]
try:
    import imageio_ffmpeg
    out["ffmpeg exe"] = imageio_ffmpeg.get_ffmpeg_exe()
except Exception as e:
    out["ffmpeg exe"] = "MISSING: " + str(e)[:160]
import sys, ssl
out["python"] = sys.version.split()[0] + " " + sys.executable
n = len(ssl.create_default_context().get_ca_certs())
out["https certificates"] = str(n) if n else "MISSING: none loaded"
print(json.dumps(out))
"""

# What a tool sees when the app starts it through `uv run`: its own folder on sys.path, UTF-8 output through a pipe.
TOOL_PROBE = """
import json, sys
import neighbour   # a file beside this script, as tools load theirs
print(json.dumps({"utf8_mode": sys.flags.utf8_mode, "safe_path": getattr(sys.flags, "safe_path", None),
                  "stdout": sys.stdout.encoding, "neighbour": neighbour.OK}))
print("\\u05e9\\u05dc\\u05d5\\u05dd")
"""

# Tesseract end to end, as ocr_pdf.py calls it (an image, -l eng, --psm 4, the tsv config).
OCR_PROBE = """
import subprocess, sys, pymupdf
doc = pymupdf.open()
page = doc.new_page(width=400, height=120)
page.insert_text((20, 70), "Hello podcast", fontsize=36)
page.get_pixmap(dpi=200).save(sys.argv[1])
r = subprocess.run([sys.argv[2], sys.argv[1], "stdout", "-l", "eng", "--psm", "4", "tsv"], capture_output=True)
words = [ln.split(b"\\t")[-1].decode("utf-8", "replace") for ln in r.stdout.splitlines()[1:]]
print("OK" if r.returncode == 0 and "Hello" in words else f"FAIL exit {r.returncode}: {words} {r.stderr[-200:]!r}")
"""

SAMPLE = f"## {SHALOM}\nA first short paragraph for the self-check, {SHALOM}.\n\nA second paragraph.\n"


def probe_python(root: Path = appenv.ROOT) -> list[str]:
    """The Python the probes run in. The app folder: its own Python, which holds the tools' packages. A repo checkout: the
    tools start through `uv run`, which gives each the packages in its `# dependencies` header, so the probes get the
    same packages the same way (app/requirements-app.txt's names, unpinned: uv's cache serves what the tools already got)
    instead of being checked in whatever Python started the app (reported bug, 2026-12-23: every package "MISSING" in a
    system Python that never runs a tool)."""
    if appenv.layout(root)["python"]:
        return [appenv.python_exe(root)]
    names = [ln.split("==")[0].strip() for ln in (root / "app" / "requirements-app.txt").read_text(encoding="utf-8").splitlines()
             if ln.strip() and not ln.startswith("#") and ln.split("==")[0].strip() not in ("velopack", "typing_extensions")]
    return ["uv", "run", "--no-project", "--quiet", *[x for n in names for x in ("--with", n)], "python"]


def run(cmd: list[str], env: dict, cwd: str | None = None) -> tuple[int, str]:
    try:
        r = subprocess.run(cmd, env=env, cwd=cwd, capture_output=True, timeout=300)
        return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace").strip()
    except (OSError, subprocess.TimeoutExpired) as e:
        return -1, f"{type(e).__name__}: {e}"


# What the self-check does, in order, with a rough time for each (measured on a test PC, 2026-12-21;
# the extras' times from tools/render_gemini.py: CrisperWhisper about 0.8x real time, plus loading 1.7 GB). The setup page
# lists these before running and ticks each key as its "[ok] key: ..." / "[FAIL] key: ..." line arrives.
PLAN = [
    ("python", 2, None), ("packages", 4, None), ("https", 1, None), ("internet", 4, None), ("ffmpeg", 1, None), ("tesseract", 1, None),
    ("ocr", 4, None), ("uv", 1, None), ("startup", 2, None), ("toolrun", 4, None),
    ("voice", 4, "AUDIOCPP_CLI"), ("crisperwhisper", 45, "CRISPERWHISPER_MODEL"), ("canary", 12, "CANARY_MODEL"),
]


def plan(env: dict | None = None) -> list[dict]:
    """The checks that will run with ENV (default: the tool environment), and their rough seconds."""
    env = appenv.tool_env() if env is None else env
    return [{"key": k, "seconds": s} for k, s, need in PLAN
            if need is None or (env.get(need) and env.get("AUDIOCPP_CLI"))]


VOICE_TEXT = "Welcome to the podcast. Today we talk about loneliness."
# A short English sentence from Windows' own speech voice (System.Speech, part of Windows), or on a Mac from `say` (part of
# macOS): something to transcribe.
VOICE_PS = ("Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            "$s.Rate = -1; $s.SetOutputToWaveFile('{wav}'); $s.Speak('Welcome to the podcast. Today we talk about loneliness.'); "
            "$s.Dispose()")

# Each installed speech-to-text model hears that sentence, through audio.cpp as tools/render_gemini.py calls it
ASR_PROBE = """
import subprocess, sys, tempfile, pathlib, imageio_ffmpeg
wav, cli, family, model, backend = sys.argv[1:6]
tmp = pathlib.Path(tempfile.mkdtemp())
subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-y", "-i", wav, "-ac", "1", "-ar",
                "16000", "-c:a", "pcm_s16le", str(tmp / "a16.wav")], check=True)
extra = ["--backend", "vulkan", "--device", "0"] if backend == "vulkan" else ["--backend", "cpu"]
subprocess.run([cli, "--task", "asr", "--family", family, "--model", model, *extra, "--threads", "8", "--language", "en",
                "--audio", str(tmp / "a16.wav"), "--text-out", str(tmp / "a.txt")], capture_output=True)
print((tmp / "a.txt").read_text(encoding="utf-8").strip() if (tmp / "a.txt").exists() else "NO TRANSCRIPT")
"""

STREAM = False   # --doctor prints each line as it is checked, so a page can follow along


def doctor() -> tuple[bool, list[str]]:
    """-> (all fine, report lines). Each check is independent; a failure is reported, never raised.
    Lines: "[ok] KEY: detail" or "[FAIL] KEY: detail", KEY from PLAN."""
    lay = appenv.layout()
    env = appenv.tool_env()
    lines = [f"Podcaster self-check, app folder {lay['root']}",
             f"layout: {'app folder' if lay['python'] else 'repo checkout (the packages through uv run, as the tools get them)'}"]
    ok = True

    def check(key: str, good: bool, detail: str) -> None:
        nonlocal ok
        ok &= good
        lines.append(f"[{'ok' if good else 'FAIL'}] {key}: {detail}")
        if STREAM and sys.stdout is not None:
            sys.stdout.buffer.write((lines[-1] + "\n").encode("utf-8"))
            sys.stdout.flush()

    code, out = run([*probe_python(), "-c", PACKAGES], env)
    try:
        info = json.loads(out.splitlines()[-1])
    except (ValueError, IndexError):
        info = {}
    check("python", bool(info.get("python")), info.get("python") or out[-300:] or f"exit {code}")
    pkgs = {k: v for k, v in info.items() if k not in ("python", "ffmpeg exe", "https certificates")}
    missing = [k for k, v in pkgs.items() if str(v).startswith("MISSING")]
    check("packages", bool(pkgs) and not missing, "; ".join(f"{k} {v}" for k, v in pkgs.items()) or "none found")
    certs = str(info.get("https certificates", "MISSING"))
    check("https", not certs.startswith("MISSING"), f"{certs} certificates")
    net = appenv.internet()
    check("internet", net["ok"], f"{net['why'] or 'reached'} in {net['ms']} ms; "
          + ", ".join(f"{k} {v}" for k, v in net["sites"].items()))
    ff = str(info.get("ffmpeg exe", "MISSING"))
    code, out = run([ff, "-hide_banner", "-version"], env) if not ff.startswith("MISSING") else (-1, ff)
    check("ffmpeg", code == 0, (out.splitlines() or ["no output"])[0])

    tess = env.get("TESSERACT_CMD") or "tesseract"
    code, out = run([tess, "--list-langs"], env)
    langs = {ln.strip() for ln in out.splitlines()[1:] if ln.strip()} if code == 0 else set()
    tess_ok = code == 0 and {"eng", "heb"} <= langs
    check("tesseract", tess_ok, f"{tess}; languages: {' '.join(sorted(langs)) or out[-200:]}")

    with tempfile.TemporaryDirectory(prefix="podcaster-doctor-") as tmp:
        t = Path(tmp)
        if tess_ok and "pymupdf" not in missing:
            code, out = run([*probe_python(), "-c", OCR_PROBE, str(t / "ocr.png"), tess], env)
            check("ocr", code == 0 and out.endswith("OK"), out[-300:])
        else:
            check("ocr", False, "needs Tesseract and PyMuPDF")

        code, out = run(["uv", "--version"], env)
        check("uv", code == 0, out.splitlines()[0] if out else f"exit {code}")

        (t / "neighbour.py").write_text("OK = True\n", encoding="utf-8")
        (t / "probe.py").write_text(TOOL_PROBE, encoding="utf-8")
        code, out = run(["uv", "run", str(t / "probe.py")], env)
        check("startup", code == 0 and out.endswith(SHALOM), out.splitlines()[0] if code == 0 and out else out[-400:])

        src = t / "sample.txt"
        src.write_text(SAMPLE, encoding="utf-8")
        code, out = run(appenv.tool_cmd("run_pipeline.py", "import", str(src), "--work", str(t / "work")), env, cwd=tmp)
        made = sorted(p.name for p in (t / "work").glob("*")) if (t / "work").is_dir() else []
        check("toolrun", code == 0 and bool(made),
              f"exit {code}; work folder: {', '.join(made) or 'empty'}" + ("" if code == 0 else "\n" + out[-800:]))

        keys = {p["key"] for p in plan(env)}
        if "voice" in keys:   # the extra tools: a test sentence, then each installed model must hear it
            wav = t / "voice.wav"
            if sys.platform == "darwin":
                code, out = run(["/usr/bin/say", "-r", "160", "-o", str(wav), "--data-format=LEI16@22050", VOICE_TEXT], env)
            else:
                ps = Path(os.environ.get("WINDIR", r"C:\Windows")) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
                code, out = run([str(ps), "-NoProfile", "-Command", VOICE_PS.format(wav=wav)], env)
            check("voice", wav.is_file() and wav.stat().st_size > 10000,
                  f"{wav.stat().st_size // 1000} KB of speech" if wav.is_file() else out[-300:])
            cli = env["AUDIOCPP_CLI"]
            for key, family, var, backend in (("crisperwhisper", "crisperwhisper", "CRISPERWHISPER_MODEL", "vulkan"),
                                              ("canary", "canary_asr", "CANARY_MODEL", "cpu")):
                if key in keys:
                    code, out = run([*probe_python(), "-c", ASR_PROBE, str(wav), cli, family, env[var], backend], env)
                    heard = out.lower()
                    check(key, "podcast" in heard and "lonel" in heard,
                          f"heard: {out.splitlines()[-1][:120] if out else 'nothing'}")
    lines.append("All fine." if ok else "Something failed: see FAIL above.")
    return ok, lines


def installed_by_velopack(root: Path = appenv.ROOT) -> bool:
    """The installer (Podcaster-Setup.exe, Velopack) puts the app in %LOCALAPPDATA%\\PodcasterApp\\current with an sq.version
    beside it and Update.exe one folder up. The plain zip and a repo checkout have neither."""
    return (root / "sq.version").is_file() and (root.parent / "Update.exe").is_file()


def velopack_hooks(argv: list[str]) -> bool:
    """Velopack runs Podcaster.exe with --veloapp-install / -updated / -obsolete / -uninstall VERSION and kills it after
    15-30 s; nothing may be shown. Answered first, before anything else starts. -> True when this run was such a call."""
    if installed_by_velopack():
        try:
            import velopack
            velopack.App().run()   # handles the call and ends the process; a normal start goes on
        except Exception:  # noqa: BLE001 (a broken updater must never stop the app from starting)
            pass
    return any(a.startswith("--veloapp-") for a in argv)


def main(argv: list[str]) -> int:
    if velopack_hooks(argv):
        return 0
    if "--doctor" in argv:
        global STREAM
        STREAM = sys.stdout is not None   # each line as it is checked
        ok, lines = doctor()
        text = "\n".join(lines) + "\n"
        if sys.stdout is not None:
            sys.stdout.buffer.write((lines[-1] + "\n").encode("utf-8"))
            sys.stdout.flush()
        else:   # pythonw.exe: no console
            logs = Path(os.environ.get("LOCALAPPDATA", tempfile.gettempdir())) / "Podcaster" / "logs"
            logs.mkdir(parents=True, exist_ok=True)
            (logs / "doctor.txt").write_text(text, encoding="utf-8")
            if sys.platform == "win32":
                os.startfile(logs / "doctor.txt")   # noqa: S606 (Windows only)
            else:
                subprocess.run(["/usr/bin/open" if sys.platform == "darwin" else "xdg-open", str(logs / "doctor.txt")])
        return 0 if ok else 1
    import argparse
    import server
    ap = argparse.ArgumentParser(description="Podcaster")
    ap.add_argument("--port", type=int, default=0)
    ap.add_argument("--no-open", action="store_true", help="don't open the browser")
    ap.add_argument("--console", action="store_true", help="(Podcaster.exe: run with a console)")
    a = ap.parse_args(argv)
    server.serve(a.port, open_browser=not a.no_open)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
