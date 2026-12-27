"""The optional heavy tools (design-ui.md 8.3): downloaded on request, never part of the installer. Standard library only.

    python app/extras.py list                      what each extra is, its size, whether it's installed
    python app/extras.py install ID... [--dir D]   download (resumable), check SHA-256, unpack; prints progress lines
    python app/extras.py find                      take files already on this PC (~/StudyAudio/engines, the author's layout)

Each file is pinned to the version the tools use today (requirements.md, downloads.md) by URL, size and SHA-256. Files live
in %LOCALAPPDATA%\\Podcaster\\extras (a Mac: ~/Library/Application Support/Podcaster/extras; outside the app folder, so updates never remove them). extras.json there records where
each extra is; app/server.py turns that into the environment variables the tools already read: AUDIOCPP_CLI, CANARY_MODEL,
CRISPERWHISPER_MODEL (tools/render_gemini.py).
Progress lines (for the app): "PROGRESS <id> <done bytes> <total bytes>", then "DONE <id>" or "ERROR <id> <message>".
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

HF = "https://huggingface.co/audio-cpp/audio.cpp-gguf/resolve/main"
EXTRAS = {
    "audiocpp": {
        "name": "audio.cpp 0.9.6 (Vulkan): runs the speech-to-text models", "needs": [],
        "files": [{"url": "https://github.com/0xShug0/audio.cpp/releases/download/v0.9.6/audio-v0.9.6-bin-windows-x64-vulkan.zip",
                   "size": 87148788, "sha256": "94c6e1df6d98176eb5f0e3ad6c16e419f548bce3c65ccd8da97abf4c3966a7aa",
                   "unzip": True}],
        "licence": "Apache-2.0", "env": "AUDIOCPP_CLI", "target": "audiocpp_cli.exe" if sys.platform == "win32" else "audiocpp_cli",
        "systems": ["win32"],   # the pinned download is the Windows x64 build: on a Mac, only files already there ("find")
    },
    "crisperwhisper": {
        "name": "CrisperWhisper 2.0 (q8_0): per-turn loudness and the Hebrew listening check", "needs": ["audiocpp"],
        "files": [{"url": f"{HF}/CrisperWhisper2.0-GGUF/crisperwhisper-2-large-q8_0.gguf", "size": 1716306528,
                   "sha256": "392e636876d6d5ae8716f0f98b78480b61bb8c199d63f20523e95308b3425c2e"},
                  {"url": f"{HF}/CrisperWhisper2.0-GGUF/LICENSE.md", "size": 17784, "sha256": None}],
        "licence": "nyra health Non-Commercial Research License: personal study only", "licence_url":
            "https://huggingface.co/audio-cpp/audio.cpp-gguf/blob/main/CrisperWhisper2.0-GGUF/LICENSE.md",
        "env": "CRISPERWHISPER_MODEL", "target": ".",
    },
    "canary": {
        "name": "Canary 180M Flash (q8_0): the English listening check", "needs": ["audiocpp"],
        "files": [{"url": f"{HF}/Canary-180M-Flash-GGUF/canary-180m-flash-q8_0.gguf", "size": 249496928,
                   "sha256": "fa751a543aa0db02ce6f0487ed836f95255f09a34db021cd4c280ed301089517"},
                  {"url": f"{HF}/Canary-180M-Flash-GGUF/LICENSE", "size": 424, "sha256": None}],
        "licence": "CC BY 4.0 (NVIDIA)", "env": "CANARY_MODEL", "target": ".",
    },
}
# where the author keeps them today (tools/render_gemini.py defaults)
EXISTING = {"audiocpp": "~/StudyAudio/engines/audiocpp/vulkan", "crisperwhisper": "~/StudyAudio/engines/models/crisperwhisper-2",
            "canary": "~/StudyAudio/engines/models/canary-180m-flash"}


def base_dir() -> Path:
    if os.environ.get("PODCASTER_EXTRAS_DIR"):
        return Path(os.environ["PODCASTER_EXTRAS_DIR"])
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "Podcaster" / "extras"
    return Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Podcaster" / "extras"


def available(xid: str) -> bool:
    """Can this system download XID (and what it needs)? The audio.cpp download is a Windows build."""
    x = EXTRAS[xid]
    return sys.platform in x.get("systems", [sys.platform]) and all(available(n) for n in x["needs"])


def record() -> dict:
    f = base_dir() / "extras.json"
    try:
        return json.loads(f.read_text(encoding="utf-8")) if f.is_file() else {}
    except ValueError:
        return {}


def save_record(data: dict) -> None:
    base_dir().mkdir(parents=True, exist_ok=True)
    (base_dir() / "extras.json").write_text(json.dumps(data, indent=1), encoding="utf-8")


def env_vars() -> dict[str, str]:
    """The tools' variables for each installed extra whose files are still there."""
    out = {}
    for xid, path in record().items():
        x = EXTRAS.get(xid)
        if not x:
            continue
        p = Path(path) / x["target"] if x["target"] != "." else Path(path)
        if p.exists():
            out[x["env"]] = str(p)
    return out


def status() -> list[dict]:
    rec, env = record(), env_vars()
    return [{"id": xid, "name": x["name"], "size": sum(f["size"] for f in x["files"]), "licence": x["licence"],
             "licence_url": x.get("licence_url"), "needs": x["needs"], "installed": x["env"] in env, "available": available(xid),
             "path": rec.get(xid)} for xid, x in EXTRAS.items()]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def download(url: str, dest: Path, size: int, xid: str, report=print, tries: int = 8) -> None:
    """Resumable: a .part file keeps what arrived; a dropped connection continues from there (HTTP Range)."""
    part = dest.with_name(dest.name + ".part")
    last = 0.0
    for attempt in range(tries):
        have = part.stat().st_size if part.exists() else 0
        if have >= size:
            break
        req = urllib.request.Request(url, headers={"User-Agent": "Podcaster", **({"Range": f"bytes={have}-"} if have else {})})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                if have and r.status != 206:   # the server ignored Range: start again
                    have = 0
                    part.unlink(missing_ok=True)
                with part.open("ab") as f:
                    while True:
                        chunk = r.read(1 << 20)
                        if not chunk:
                            break
                        f.write(chunk)
                        have += len(chunk)
                        if time.time() - last > 0.5:
                            report(f"PROGRESS {xid} {have} {size}")
                            last = time.time()
        except (urllib.error.URLError, OSError, TimeoutError) as e:
            report(f"RETRY {xid} {type(e).__name__}: the connection dropped; continuing from {have} bytes")
            time.sleep(min(30, 2 ** attempt))
    if not part.exists() or part.stat().st_size != size:
        raise OSError(f"{dest.name}: got {part.stat().st_size if part.exists() else 0} of {size} bytes")
    part.replace(dest)


def install(xid: str, report=print) -> Path:
    x = EXTRAS[xid]
    if not available(xid):
        raise OSError(f"{xid}: no download for this system yet (Windows only)")
    folder = base_dir() / xid
    folder.mkdir(parents=True, exist_ok=True)
    for f in x["files"]:
        dest = folder / f["url"].rsplit("/", 1)[-1]
        if not (dest.is_file() and dest.stat().st_size == f["size"] and (not f["sha256"] or sha256(dest) == f["sha256"])):
            download(f["url"], dest, f["size"], xid, report)
            if f["sha256"]:
                report(f"VERIFY {xid} {dest.name}")
                got = sha256(dest)
                if got != f["sha256"]:
                    dest.unlink()
                    raise OSError(f"{dest.name}: SHA-256 {got[:12]}... is not the published {f['sha256'][:12]}...; deleted, try again")
        if f.get("unzip"):
            with zipfile.ZipFile(dest) as z:
                z.extractall(folder)
            exe = next(folder.rglob(x["target"]), None)
            if exe is None:
                raise OSError(f"{x['target']} not found in {dest.name}")
            folder = exe.parent
    rec = record()
    rec[xid] = str(folder)
    save_record(rec)
    report(f"DONE {xid}")
    return folder


def find_existing(report=print) -> list[str]:
    """Use files already on this PC (the author's layout) instead of downloading them again."""
    rec, found = record(), []
    for xid, where in EXISTING.items():
        p = Path(where).expanduser()
        x = EXTRAS[xid]
        ok = (p / x["target"]).exists() if x["target"] != "." else any(p.glob("*.gguf"))
        if ok:
            rec[xid] = str(p)
            found.append(xid)
            report(f"FOUND {xid} {p}")
    save_record(rec)
    return found


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    i = sub.add_parser("install")
    i.add_argument("ids", nargs="+", choices=sorted(EXTRAS))
    sub.add_parser("find")
    a = ap.parse_args()
    if a.cmd == "list":
        print(json.dumps(status(), indent=1))
        return 0
    if a.cmd == "find":
        find_existing()
        return 0
    order = []
    for xid in a.ids:   # what an extra needs comes first
        for need in EXTRAS[xid]["needs"] + [xid]:
            if need not in order:
                order.append(need)
    free = shutil.disk_usage(base_dir().parent if base_dir().parent.exists() else Path.home()).free
    need_bytes = sum(f["size"] for xid in order for f in EXTRAS[xid]["files"]) * 2
    if free < need_bytes:
        print(f"ERROR all not enough disk space: {free / 2**30:.1f} GB free, about {need_bytes / 2**30:.1f} GB needed")
        return 1
    for xid in order:
        if xid in env_vars_ids():
            print(f"DONE {xid} (already installed)")
            continue
        try:
            install(xid)
        except OSError as e:
            print(f"ERROR {xid} {e}")
            return 1
    return 0


def env_vars_ids() -> set[str]:
    env = env_vars()
    return {xid for xid, x in EXTRAS.items() if x["env"] in env}


if __name__ == "__main__":
    sys.exit(main())
