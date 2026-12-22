"""The environment the app gives each tool run (design-ui.md section 2: the tools are not touched).

Every setting goes through what the tools already read today: `uv` on PATH (here the app's stand-in), TESSERACT_CMD and PATH
for Tesseract, GEMINI_API_KEY / GEMINI_API_KEY_2... for the keys, PODCASTER_OUTPUT for the output folder. Standard library only.

Two layouts, found by what exists:
  app folder   ROOT\\python\\python.exe (+ uv.exe), ROOT\\tools, ROOT\\tesseract\\tesseract.exe   (the installed app)
  repo         ROOT\\tools and no python\\ folder: the current Python and the real uv, as in a terminal today

Trial from a terminal (runs a tool exactly as the app will):
    python app/appenv.py run [--output DIR] [--app-dir DIR] -- tools/run_pipeline.py import lesson.docx --work lesson
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(os.environ.get("PODCASTER_APP_DIR") or Path(__file__).resolve().parent.parent)
KEY_VAR = re.compile(r"GEMINI_API_KEY(_\d+)?")


def layout(root: Path = ROOT) -> dict[str, Path | None]:
    """The parts of an app folder that exist under ROOT (None when missing, as in a repo checkout)."""
    py = root / "python" / "python.exe"
    uv = root / "python" / "uv.exe"
    tess = root / "tesseract" / "tesseract.exe"
    return {"root": root, "tools": root / "tools", "python": py if py.is_file() else None,
            "uv": uv if uv.is_file() else None, "tesseract": tess if tess.is_file() else None}


def python_exe(root: Path = ROOT) -> str:
    """The Python that runs the tools: the app's own, else the one running this file (a repo checkout)."""
    return str(layout(root)["python"] or sys.executable)


def tool_env(base: dict | None = None, *, root: Path = ROOT, output: str | Path | None = None,
             keys: list[str] | None = None) -> dict[str, str]:
    """A copy of BASE (default os.environ) set up for one tool run.
    output: the folder relative --work names go under (PODCASTER_OUTPUT). keys: the Gemini keys in the order to use them;
    when given they replace every GEMINI_API_KEY* already in BASE (so a stray .env or variable can't mix in)."""
    env = dict(os.environ if base is None else base)
    lay = layout(root)
    front: list[str] = []
    if lay["uv"]:
        front.append(str(lay["uv"].parent))        # the stand-in, before any real uv
    if lay["tesseract"]:
        env["TESSERACT_CMD"] = str(lay["tesseract"])
        front.append(str(lay["tesseract"].parent))  # pdf_text_layer.py looks for `tesseract` on PATH
        # the app's eng/heb, even if the user's own Tesseract set TESSDATA_PREFIX to its folder
        env["TESSDATA_PREFIX"] = str(lay["tesseract"].parent / "tessdata")
    if front:
        env["PATH"] = os.pathsep.join(front + [p for p in env.get("PATH", "").split(os.pathsep) if p])
    if lay["python"]:
        env["PYTHONNOUSERSITE"] = "1"
        for name in ("PYTHONHOME", "PYTHONPATH", "PODCASTER_PYTHON"):   # the stand-in must use the app's own Python
            env.pop(name, None)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    if output is not None:
        env["PODCASTER_OUTPUT"] = str(output)
    if keys is not None:
        for name in [n for n in env if KEY_VAR.fullmatch(n)]:
            del env[name]
        for i, k in enumerate(k for k in keys if k.strip()):
            env["GEMINI_API_KEY" if i == 0 else f"GEMINI_API_KEY_{i + 1}"] = k.strip()
    return env


def tool_cmd(script: str, *args: str, root: Path = ROOT) -> list[str]:
    """[python, ROOT/tools/script or the given path, args...]: a tool run as `python tools/x.py ...` is run today."""
    path = Path(script)
    if not path.is_absolute() and not path.exists():
        path = root / "tools" / path.name
    return [python_exe(root), str(path), *args]


# The places the app talks to. Gemini makes every podcast (needed); the other two serve the extra tools' download.
NET_SITES = (("gemini", "https://generativelanguage.googleapis.com/", True),
             ("github", "https://github.com/", False),
             ("huggingface", "https://huggingface.co/", False))


def net_reason(err: BaseException) -> str:
    """Why a site couldn't be reached, in one word: offline (no name lookup: no internet), timeout (slow, or silently
    blocked), tls (HTTPS altered on the way: an antivirus or proxy that inspects it, or a wrong clock), blocked (a
    firewall refused it), else error."""
    import socket
    import ssl
    import urllib.error
    r = err.reason if isinstance(err, urllib.error.URLError) else err
    if isinstance(r, socket.gaierror):
        return "offline"
    if isinstance(r, (TimeoutError, socket.timeout)):
        return "timeout"
    if isinstance(r, ssl.SSLError) or isinstance(err, ssl.SSLError):
        return "tls"
    if isinstance(r, (ConnectionRefusedError, ConnectionResetError, ConnectionAbortedError)):
        return "blocked"
    return "error"


def internet(timeout: float = 4.0) -> dict:
    """Can this PC reach what the app needs? One HTTPS request to each of NET_SITES, all at once, so the whole check takes
    at most TIMEOUT seconds. Any answer from the site counts, an error page too (Gemini answers 404 without a key): it
    proves the name lookup, the route and the secure connection. The system's proxy settings are used, as the tools do.
    -> {"ok": every needed site answered, "why": the first needed site's problem or "", "ms": the slowest answer,
        "sites": {name: "ok" | reason}}."""
    import threading
    import time
    import urllib.error
    import urllib.request
    sites: dict[str, str] = {}
    took: dict[str, float] = {}

    def probe(name: str, url: str) -> None:
        t0 = time.monotonic()
        try:
            urllib.request.urlopen(urllib.request.Request(url, method="HEAD", headers={"User-Agent": "Podcaster"}),
                                   timeout=timeout).close()
            sites[name] = "ok"
        except urllib.error.HTTPError:   # the site answered, with an error page: reachable
            sites[name] = "ok"
        except Exception as e:  # noqa: BLE001 (any failure is a reason, never raised)
            sites[name] = net_reason(e)
        took[name] = time.monotonic() - t0

    threads = [threading.Thread(target=probe, args=(n, u), daemon=True) for n, u, _ in NET_SITES]
    for th in threads:
        th.start()
    for th in threads:
        th.join(timeout + 1)
    for n, _, _ in NET_SITES:
        sites.setdefault(n, "timeout")
    needed = [sites[n] for n, _, need in NET_SITES if need]
    return {"ok": all(s == "ok" for s in needed), "why": next((s for s in needed if s != "ok"), ""),
            "ms": round(1000 * max(took.values(), default=timeout)), "sites": sites}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Run one tool with the environment the app gives it.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="run SCRIPT ARGS (after --)")
    r.add_argument("--app-dir", type=Path, default=ROOT, help="an app folder (default: this repo or app)")
    r.add_argument("--output", help="PODCASTER_OUTPUT for this run")
    r.add_argument("rest", nargs=argparse.REMAINDER)
    sub.add_parser("show", help="print the layout found and the variables set (keys hidden)")
    a = ap.parse_args(argv)
    if a.cmd == "show":
        for k, v in layout().items():
            print(f"{k:10} {v}")
        env = tool_env()
        for k in ("TESSERACT_CMD", "PODCASTER_OUTPUT"):
            print(f"{k:16} {env.get(k, '-')}")
        print("PATH starts   ", env["PATH"].split(os.pathsep)[:3])
        return 0
    rest = a.rest[1:] if a.rest[:1] == ["--"] else a.rest
    if not rest:
        ap.error("give a script after --")
    return subprocess.run(tool_cmd(rest[0], *rest[1:], root=a.app_dir),
                          env=tool_env(root=a.app_dir, output=a.output)).returncode


if __name__ == "__main__":
    sys.exit(main())
