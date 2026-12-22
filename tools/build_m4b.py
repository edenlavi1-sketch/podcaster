# /// script
# requires-python = ">=3.10"
# dependencies = ["imageio-ffmpeg"]
# ///
"""Stage 7: merge batch mp3s into ONE chaptered, loudness-normalised .m4b. Free, local.

    uv run tools/build_m4b.py "audio/*_batch_*.mp3" --out chapter.m4b [--index 00_paragraph_index.md] [--title "Doel ch.3"]

* Chapters = one per input file, in filename order. Titles come from --index (the batch table written by
  index_paragraphs.py or by hand: `| 01 | file.mp3 | P1-P9 | 62-63 | sections |`) or default to "Part N".
* Durations are measured by decoding (exact, no VBR drift), not from mp3 headers.
* Loudness: ffmpeg `loudnorm` two-pass (target -16 LUFS, speech), AAC 64 kbps mono.
* ffmpeg comes from the `imageio-ffmpeg` wheel (no system install, no admin).
* Afterwards the chapter list is read back from the m4b and compared with the plan.
"""
from __future__ import annotations

import argparse
import glob
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import imageio_ffmpeg

FF = imageio_ffmpeg.get_ffmpeg_exe()


def run(args: list[str]) -> str:
    p = subprocess.run([FF, "-hide_banner", "-nostdin", *args], capture_output=True)
    return p.stderr.decode("utf-8", "replace")


def duration(path: str) -> float:
    err = run(["-i", path, "-f", "null", "-"])
    times = re.findall(r"time=(\d+):(\d+):(\d+\.\d+)", err)
    if not times:
        sys.exit(f"could not measure {path}")
    h, m, s = times[-1]
    return int(h) * 3600 + int(m) * 60 + float(s)


def titles_from_index(index: Path, n: int) -> list[str]:
    out = {}
    for ln in index.read_text(encoding="utf-8").splitlines():
        m = re.match(r"\|\s*(\d+)\s*\|\s*[^|]*\.mp3\s*\|\s*([^|]+)\|\s*([^|]+)\|\s*([^|]+)\|", ln)
        if m:
            out[int(m.group(1))] = f"Part {int(m.group(1))}: {m.group(4).strip()} ({m.group(2).strip()})"
    return [out.get(i, f"Part {i}") for i in range(1, n + 1)]


def esc(s: str) -> str:
    return re.sub(r"([=;#\\\n])", r"\\\1", s)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("inputs")
    ap.add_argument("--out", required=True)
    ap.add_argument("--index")
    ap.add_argument("--title", default="Study audio")
    ap.add_argument("--lufs", type=float, default=-16.0)
    a = ap.parse_args()
    files = sorted(glob.glob(a.inputs))
    if not files:
        sys.exit("no input files")
    titles = titles_from_index(Path(a.index), len(files)) if a.index else [f"Part {i}" for i in range(1, len(files) + 1)]

    durs = [duration(f) for f in files]
    starts = [0.0]
    for d in durs[:-1]:
        starts.append(starts[-1] + d)
    total = sum(durs)
    print(f"{len(files)} files, {total / 60:.1f} min total")

    tmp = Path(tempfile.mkdtemp(prefix="m4b_"))
    lst = tmp / "list.txt"
    lst.write_text("".join(f"file '{Path(f).resolve().as_posix()}'\n" for f in files), encoding="utf-8")
    meta = [";FFMETADATA1", f"title={esc(a.title)}"]
    for t, s, d in zip(titles, starts, durs):
        meta += ["[CHAPTER]", "TIMEBASE=1/1000", f"START={int(s * 1000)}", f"END={int((s + d) * 1000)}", f"title={esc(t)}"]
    metaf = tmp / "meta.txt"
    metaf.write_text("\n".join(meta) + "\n", encoding="utf-8")

    # pass 1: measure loudness of the whole concatenation
    tgt = f"I={a.lufs}:TP=-1.5:LRA=11"
    err = run(["-f", "concat", "-safe", "0", "-i", str(lst), "-af", f"loudnorm={tgt}:print_format=json", "-f", "null", "-"])
    js = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", err, re.S)
    if js:
        m = json.loads(js.group(0))
        af = (f"loudnorm={tgt}:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
              f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
        print(f"measured {m['input_i']} LUFS -> normalising to {a.lufs}")
    else:
        af = f"loudnorm={tgt}"
        print("could not parse loudness measurement; using single-pass loudnorm")

    run(["-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-i", str(metaf), "-map", "0:a", "-map_metadata", "1",
         "-map_chapters", "1", "-af", af, "-c:a", "aac", "-b:a", "64k", "-ac", "1", a.out])
    if not Path(a.out).exists():
        sys.exit("ffmpeg failed to write output")

    # verify chapters
    back = run(["-i", a.out])
    got = re.findall(r"Chapter #\d+:\d+: start ([\d.]+), end ([\d.]+)", back)
    ok = len(got) == len(files) and all(abs(float(g[0]) - s) < 0.25 for g, s in zip(got, starts))
    print(f"wrote {a.out} ({Path(a.out).stat().st_size / 1e6:.1f} MB); chapters read back: {len(got)}/{len(files)}; "
          f"start times match plan: {'YES' if ok else 'NO - check'}")
    for i, (t, s) in enumerate(zip(titles, starts), 1):
        print(f"  {int(s // 60):3d}:{int(s % 60):02d}  {t}")


if __name__ == "__main__":
    main()
