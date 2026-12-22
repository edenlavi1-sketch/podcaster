# /// script
# requires-python = ">=3.10"
# dependencies = ["imageio-ffmpeg"]
# ///
"""Join the batch mp3s into ONE plain mp3, in batch order. Free, local.

    uv run tools/merge_mp3.py audio_talk/01.mp3 audio_talk/02.mp3 ... --out chapter_full.mp3

The files are joined in the order given (run_pipeline.py build passes them in batch order), decoded and encoded again
as one mp3 so players do not click or lose time at the joins. Afterwards the length is checked against the sum of the parts.
ffmpeg comes from the imageio-ffmpeg wheel (no system install).
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import imageio_ffmpeg

FF = imageio_ffmpeg.get_ffmpeg_exe()


def run(args: list[str]) -> str:
    return subprocess.run([FF, "-hide_banner", "-nostdin", *args], capture_output=True).stderr.decode("utf-8", "replace")


def duration(path: str) -> float:
    times = re.findall(r"time=(\d+):(\d+):(\d+\.\d+)", run(["-i", path, "-f", "null", "-"]))
    if not times:
        sys.exit(f"could not measure {path}")
    h, m, s = times[-1]
    return int(h) * 3600 + int(m) * 60 + float(s)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("inputs", nargs="+")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    for f in a.inputs:
        if not Path(f).exists():
            sys.exit(f"missing {f}")
    lst = Path(tempfile.mkdtemp(prefix="merge_")) / "list.txt"
    lst.write_text("".join(f"file '{Path(f).resolve().as_posix()}'\n" for f in a.inputs), encoding="utf-8")
    run(["-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c:a", "libmp3lame", "-q:a", "4", a.out])
    if not Path(a.out).exists():
        sys.exit("ffmpeg failed to write output")
    parts, got = sum(duration(f) for f in a.inputs), duration(a.out)
    ok = abs(parts - got) < 1.5
    print(f"wrote {a.out} ({Path(a.out).stat().st_size / 1e6:.1f} MB), {got / 60:.1f} min; sum of parts {parts / 60:.1f} min: "
          f"{'OK' if ok else 'MISMATCH - check'}")
    for f in a.inputs:
        print("  ", Path(f).name)
    if not ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
