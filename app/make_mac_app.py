"""Make Podcaster.app on a Mac: an app in Applications and the Dock that starts this copy of the repository (README, "Run it
on a Mac"; decisions.md, the Mac version's stage 1). Standard library only; everything else is part of macOS.

    python app/make_mac_app.py              ~/Applications/Podcaster.app (no administrator needed)
        [--dest DIR] [--open]               another folder (e.g. /Applications), and start it when made
    python app/make_mac_app.py --icns       app/launchers/podcaster.icns again from app/ui/icon.svg (needs pymupdf: uv run --with pymupdf)

The app is a stay-open AppleScript applet (osacompile, part of macOS), so it is a real Mac app: its icon in the Dock while it
runs, Quit in its menu and the Dock's. It runs app/launchers/Podcaster.command without a Terminal window, in its own process
group, with the output in ~/Library/Logs/Podcaster/app.log. Opening it again while it runs shows the page again; Quit (the
app's, or the page's) ends the server and everything it started. It needs this folder where it is: after moving the folder,
make the app again. Updates stay a `git pull` in the folder; the app doesn't change.
Not signed by an Apple developer account: it is made on this Mac (signed ad hoc here), so macOS doesn't quarantine it.
"""
from __future__ import annotations

import argparse
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ICNS = ROOT / "app" / "launchers" / "podcaster.icns"
BUNDLE_ID = "org.podcaster.mac"
LOG = "~/Library/Logs/Podcaster/app.log"

# The applet. REPO and LOG are filled in (as AppleScript strings). groupId: the process group of Podcaster.command and all
# it starts (uv, the server, its tool jobs have their own), so Quit can end them together.
APPLET = r'''-- Podcaster.app, made by app/make_mac_app.py: starts the Podcaster in REPO (see that file).
property repo : "@REPO@"
property logFile : "@LOG@"
property groupId : ""

on run
	startServer()
end run

on reopen
	if serverAlive() then
		set u to pageURL()
		if u is not "" then open location u
	else
		startServer()
	end if
end reopen

on idle
	-- the page's Quit, or the server ended: the app ends too
	if not serverAlive() then quit
	return 5
end idle

on quit
	if serverAlive() then
		do shell script "kill -TERM -- -" & groupId & " 2>/dev/null; for i in $(seq 40); do pgrep -g " & groupId & " >/dev/null || exit 0; sleep 0.25; done; kill -KILL -- -" & groupId & " 2>/dev/null; true"
	end if
	continue quit
end quit

on startServer()
	set logPath to (do shell script "eval echo " & quoted form of logFile)
	do shell script "mkdir -p \"$(dirname " & quoted form of logPath & ")\""
	set launcher to repo & "/app/launchers/Podcaster.command"
	if (do shell script "test -x " & quoted form of launcher & " && echo yes || echo no") is "no" then
		display dialog "Podcaster's folder is not where this app expects it:" & return & repo & return & return & "Make the app again from the folder (app/make_mac_app.py)." buttons {"OK"} default button 1 with icon stop with title "Podcaster"
		quit
		return
	end if
	-- set -m: the launcher gets its own process group (its id is its pid), apart from this app
	set groupId to do shell script "cd " & quoted form of repo & " && /bin/bash -c " & quoted form of ("set -m; " & quoted form of launcher & " > " & quoted form of logPath & " 2>&1 < /dev/null & echo $!")
	-- the first start can take a minute or two: uv fetches Python and the tools' packages once
	repeat 480 times
		delay 0.5
		if pageURL() is not "" then return
		if not serverAlive() then exit repeat
	end repeat
	set tail to do shell script "tail -n 12 " & quoted form of logPath & " 2>/dev/null; true"
	display dialog "Podcaster could not start." & return & return & tail & return & return & "The whole log: " & logPath buttons {"OK"} default button 1 with icon stop with title "Podcaster"
	quit
end startServer

on serverAlive()
	if groupId is "" then return false
	return (do shell script "pgrep -g " & groupId & " >/dev/null && echo yes || echo no") is "yes"
end serverAlive

on pageURL()
	set logPath to (do shell script "eval echo " & quoted form of logFile)
	return do shell script "grep -o 'http://127.0.0.1:[0-9]*/#t=[A-Za-z0-9_-]*' " & quoted form of logPath & " 2>/dev/null | tail -n 1; true"
end pageURL
'''


def as_string(text: str) -> str:
    """TEXT inside an AppleScript string literal."""
    return text.replace("\\", "\\\\").replace('"', '\\"')


def applet_source(repo: Path = ROOT, log: str = LOG) -> str:
    return APPLET.replace("@REPO@", as_string(str(repo))).replace("@LOG@", as_string(log))


def version(repo: Path = ROOT) -> str:
    try:
        v = (repo / "app" / "VERSION").read_text(encoding="utf-8").strip()
        return v if re.fullmatch(r"\d+\.\d+", v) else "1.0"
    except OSError:
        return "1.0"


def run(cmd: list[str]) -> None:
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"{cmd[0]} failed: {(r.stderr or r.stdout).strip()[:400]}")


def build(dest_dir: Path, repo: Path = ROOT) -> Path:
    """Podcaster.app in DEST_DIR (an older one made here is replaced). -> its path."""
    if sys.platform != "darwin":
        raise SystemExit("Podcaster.app is made on a Mac (it needs osacompile, part of macOS)")
    dest = dest_dir / "Podcaster.app"
    if dest.exists():
        try:
            ours = plistlib.loads((dest / "Contents" / "Info.plist").read_bytes()).get("CFBundleIdentifier") == BUNDLE_ID
        except (OSError, ValueError):
            ours = False
        if not ours:
            raise SystemExit(f"{dest} exists and wasn't made by this script: move it away first")
    with tempfile.TemporaryDirectory(prefix="podcaster-app-") as tmp:
        src, app = Path(tmp) / "Podcaster.applescript", Path(tmp) / "Podcaster.app"
        src.write_text(applet_source(repo), encoding="utf-8")
        run(["/usr/bin/osacompile", "-s", "-o", str(app), str(src)])   # -s: stay open (idle, reopen, quit)
        res = app / "Contents" / "Resources"
        shutil.copy2(ICNS, res / "applet.icns")
        (res / "Assets.car").unlink(missing_ok=True)   # osacompile's default icon, which would win over applet.icns
        info = app / "Contents" / "Info.plist"
        plist = plistlib.loads(info.read_bytes())
        plist.pop("CFBundleIconName", None)
        # only what the applet uses: no camera, contacts... permission texts (it asks for none of them)
        for k in [k for k in plist if k.startswith("NS") and k.endswith("UsageDescription")]:
            del plist[k]
        plist.update({"CFBundleName": "Podcaster", "CFBundleDisplayName": "Podcaster", "CFBundleIdentifier": BUNDLE_ID,
                      "CFBundleShortVersionString": version(repo), "CFBundleVersion": version(repo),
                      "NSHumanReadableCopyright": "Podcaster contributors, open source (MIT; the app as a whole AGPL-3.0)",
                      "LSMinimumSystemVersion": "13.0"})
        info.write_bytes(plistlib.dumps(plist))
        run(["/usr/bin/codesign", "--force", "--deep", "--sign", "-", str(app)])   # ad hoc: the files changed after osacompile
        dest_dir.mkdir(parents=True, exist_ok=True)
        if dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(app, dest, symlinks=True)
    subprocess.run(["/usr/bin/touch", str(dest)])   # Finder and the Dock pick up the new icon
    return dest


def make_icns(out: Path = ICNS) -> Path:
    """podcaster.icns from app/ui/icon.svg: transparent corners and Apple's margin (the shape is 824 of 1024 pixels)."""
    import pymupdf  # noqa: PLC0415 (only for remaking the icon: uv run --with pymupdf python app/make_mac_app.py --icns)
    svg = (ROOT / "app" / "ui" / "icon.svg").read_text(encoding="utf-8")
    # the rounded square spans 60 of the 64 units; 60 units -> 824 px of 1024: a wider view box, the drawing moved to its
    # centre (a transform: MuPDF ignores a view box that starts below 0)
    side = 60 * 1024 / 824
    shift = side / 2 - 32
    svg = svg.replace('viewBox="0 0 64 64">', f'viewBox="0 0 {side:.3f} {side:.3f}" width="1024" height="1024">'
                                              f'<g transform="translate({shift:.3f} {shift:.3f})">', 1)
    svg = svg.replace("</svg>", "</g></svg>")
    with tempfile.TemporaryDirectory() as tmp:
        iconset = Path(tmp) / "podcaster.iconset"
        iconset.mkdir()
        doc = pymupdf.open(stream=svg.encode("utf-8"), filetype="svg")
        page = doc[0]
        for size in (16, 32, 128, 256, 512):
            for scale, suffix in ((1, ""), (2, "@2x")):
                px = size * scale
                pix = page.get_pixmap(matrix=pymupdf.Matrix(px / page.rect.width, px / page.rect.height), alpha=True)
                pix.save(iconset / f"icon_{size}x{size}{suffix}.png")
        run(["/usr/bin/iconutil", "-c", "icns", "-o", str(out), str(iconset)])
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Make Podcaster.app (macOS) for this copy of the repository.")
    ap.add_argument("--dest", type=Path, default=Path.home() / "Applications", help="folder for Podcaster.app")
    ap.add_argument("--open", action="store_true", help="start the app when it is made")
    ap.add_argument("--icns", action="store_true", help="remake app/launchers/podcaster.icns from app/ui/icon.svg")
    a = ap.parse_args(argv)
    if a.icns:
        print(f"Made {make_icns()}")
        return 0
    app = build(a.dest.expanduser())
    print(f"Made {app}\nOpen it from {a.dest} (Finder, Launchpad or Spotlight); to keep it in the Dock: right-click its icon, "
          "Options, Keep in Dock.")
    if a.open:
        subprocess.run(["/usr/bin/open", str(app)])
    return 0


if __name__ == "__main__":
    sys.exit(main())
