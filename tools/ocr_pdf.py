# /// script
# requires-python = ">=3.10"
# dependencies = ["pymupdf", "opencv-python-headless", "numpy"]
# ///
"""Stage 1: local OCR of a scanned PDF. No LLM, no tokens.

    uv run tools/ocr_pdf.py book.pdf --out work/mybook [--lang eng] [--pages 1-17]

Writes into <out>/ocr/:
    page_001.txt ...   text per page (two-page spreads are split into 2 pages)
    pages.json         page list: file, scan page, half, printed page number guess
    review.md          low-confidence words to eyeball (instead of re-reading everything)
Intermediate preprocessed images go to <out>/img/ (delete any time).

What it does: render -> auto-split spreads -> crop binding shadow/edges ->
remove shadows (background division) -> deskew -> Tesseract (TSV for confidence
and line positions) -> rebuild paragraphs from indentation.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import csv
import io
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
import pymupdf

FALLBACK_TESSERACT = r"C:\softwares\Tesseract-OCR\tesseract.exe"
SENTENCE_END = tuple('.?!:;"\'’”)]')


def find_tesseract(explicit: str | None) -> str:
    for cand in (explicit, os.environ.get("TESSERACT_CMD"), shutil.which("tesseract"), FALLBACK_TESSERACT):
        if cand and (Path(cand).exists() or shutil.which(cand)):
            return cand
    sys.exit("tesseract not found. Install it or pass --tesseract / set TESSERACT_CMD.")


def parse_pages(spec: str | None, n: int) -> list[int]:
    if not spec:
        return list(range(n))
    out: list[int] = []
    for part in spec.split(","):
        if "-" in part:
            a, b = part.split("-")
            out += range(int(a) - 1, min(int(b), n))
        else:
            out.append(int(part) - 1)
    return out


# ---------------------------------------------------------------- image steps
def render(page: pymupdf.Page, dpi: int) -> np.ndarray:
    pix = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY)
    return np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width).copy()


def split_spread(img: np.ndarray, ratio: float) -> list[np.ndarray]:
    """Cut a landscape scan (two book pages) at the fold.

    The fold shows up as a dark vertical stripe, i.e. the column with the MOST dark pixels
    near the centre. Left page = everything before the stripe, right page = everything after.
    """
    h, w = img.shape
    if w < ratio * h:
        return [img]
    lo, hi = int(w * 0.35), int(w * 0.65)
    ink = (img < 140).sum(axis=0).astype(float)
    smooth = np.convolve(ink, np.ones(9) / 9, mode="same")
    peak = lo + int(np.argmax(smooth[lo:hi]))
    thr = max(smooth[peak] * 0.4, np.median(smooth[lo:hi]) * 1.5)
    a = peak
    while a > lo and smooth[a] > thr:
        a -= 1
    b = peak
    while b < hi and smooth[b] > thr:
        b += 1
    pad = 2
    return [img[:, : max(a - pad, 1)], img[:, min(b + pad, w - 1) :]]


def crop_edges(img: np.ndarray, side: str, frac: float) -> np.ndarray:
    """Trim the scan border on the OUTER edges only. The fold side is left alone: the cut in
    split_spread already removed the fold stripe, and trimming again clips the first/last letters."""
    h, w = img.shape
    t, m = int(h * frac), int(w * frac)
    left = 0 if side == "right" else m   # right page: fold is on its left
    right = 0 if side == "left" else m   # left page: fold is on its right
    return img[t : h - t, left : w - right]


def remove_shadow(img: np.ndarray) -> np.ndarray:
    """Divide by a heavily blurred copy -> flat white background, shadows gone."""
    k = max(31, (min(img.shape) // 15) | 1)
    bg = cv2.medianBlur(cv2.dilate(img, np.ones((7, 7), np.uint8)), k)
    return cv2.divide(img, bg, scale=255)


def estimate_skew(img: np.ndarray, max_angle: float = 3.0) -> float:
    """Skew angle (degrees) by projection profile: the right angle makes text lines line up, so the
    row-sum profile has maximum variance. Robust against the noisy fold band, unlike a bounding-box estimate."""
    small = cv2.resize(img, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA)
    ink = 255 - cv2.threshold(small, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)[1]
    h, w = ink.shape

    def score(a: float) -> float:
        rot = cv2.warpAffine(ink, cv2.getRotationMatrix2D((w / 2, h / 2), a, 1.0), (w, h), flags=cv2.INTER_NEAREST)
        return float(np.var(rot.sum(axis=1, dtype=np.float64)))

    coarse = max(np.arange(-max_angle, max_angle + 0.01, 0.25), key=score)
    return float(max(np.arange(coarse - 0.25, coarse + 0.2501, 0.05), key=score))


def deskew(img: np.ndarray, max_angle: float = 3.0) -> np.ndarray:
    angle = estimate_skew(img, max_angle)
    if abs(angle) < 0.3:   # tiny rotations gain nothing and cost sharpness
        return img
    h, w = img.shape
    rot = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
    return cv2.warpAffine(img, rot, (w, h), flags=cv2.INTER_CUBIC, borderValue=255)


def _shear(img: np.ndarray, t: float) -> np.ndarray:
    """Vertical shear: output(x, y) = input(x, y + (x - cx) * t). t = slope of the text lines (rise per pixel)."""
    h, w = img.shape
    m = np.float32([[1, 0, 0], [t, 1, -t * w / 2]])
    return cv2.warpAffine(img, m, (w, h), flags=cv2.INTER_NEAREST | cv2.WARP_INVERSE_MAP, borderValue=0)


def dewarp(img: np.ndarray, win: int = 500, step: int = 150, max_slope: float = 0.07) -> np.ndarray:
    """Straighten a page whose text lines lean differently at different heights (curled or photographed pages), which one
    rotation (deskew) cannot fix. The slope of the lines is measured in overlapping horizontal windows with the same
    projection-profile idea as estimate_skew, smoothed down the page, and every row is then shifted by its own slope."""
    h, w = img.shape
    f = 0.5
    small = cv2.resize(img, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
    ink = 255 - cv2.threshold(small, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)[1]
    sh, wn, st = small.shape[0], int(win * f), int(step * f)
    slopes = np.arange(-max_slope, max_slope + 1e-9, 0.004)
    ys, ts, ws = [], [], []
    for y0 in range(0, max(sh - wn, 0) + 1, st):
        strip = ink[y0 : y0 + wn]
        if strip.sum() < 255 * strip.shape[1] * 6:   # almost no ink: a gap between blocks
            continue
        scores = [float(np.var(_shear(strip, t).sum(axis=1, dtype=np.float64))) for t in slopes]
        best = int(np.argmax(scores))
        base = float(np.var(strip.sum(axis=1, dtype=np.float64)))
        ys.append((y0 + wn / 2) / f)
        ts.append(slopes[best])
        ws.append(scores[best] / (base + 1.0))   # how much better the best slope is than none: confidence
    if len(ys) < 2:
        return img
    ts = np.array(ts)
    ts = np.array([np.median(ts[max(0, i - 1) : i + 2]) for i in range(len(ts))])   # smooth down the page
    row_t = np.interp(np.arange(h), ys, ts)
    xs = (np.arange(w, dtype=np.float32) - w / 2)[None, :]
    map_x = np.tile(np.arange(w, dtype=np.float32), (h, 1))
    map_y = np.arange(h, dtype=np.float32)[:, None] + xs * row_t.astype(np.float32)[:, None]
    return cv2.remap(img, map_x, map_y, cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT, borderValue=255)


def despeckle_fold(img: np.ndarray, side: str, frac: float = 0.10) -> np.ndarray:
    """The fold leaves a speckled shadow band that touches line ends; Tesseract then drops the last
    letter. A 3x3 median over the fold-side strip removes the speckle but keeps the letters.
    (Measured on 2 gold pages: WER 12.4% -> 1.9% and 6.3% -> 3.4%.)"""
    if side == "single":
        return img
    h, w = img.shape
    s = int(w * frac)
    out = img.copy()
    if side == "left":
        out[:, w - s :] = cv2.medianBlur(img[:, w - s :], 3)
    else:
        out[:, :s] = cv2.medianBlur(img[:, :s], 3)
    return out


def preprocess(img: np.ndarray, side: str, crop: float, binarize: bool, warp: bool = False) -> np.ndarray:
    img = crop_edges(img, side, crop)
    img = remove_shadow(img)
    img = despeckle_fold(img, side)   # BEFORE rotating: interpolation would smear the speckle into blobs
    img = deskew(img)
    if warp:
        img = dewarp(img)
    if binarize:
        img = cv2.adaptiveThreshold(img, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 41, 15)
    # white margin: Tesseract drops first/last letters of lines that touch the image border
    return cv2.copyMakeBorder(img, 40, 40, 60, 60, cv2.BORDER_CONSTANT, value=255)


# ------------------------------------------------------------------ OCR step
def run_tesseract(tess: str, img_path: Path, lang: str, psm: int) -> list[dict]:
    env = dict(os.environ, OMP_THREAD_LIMIT="1")
    p = subprocess.run(
        [tess, str(img_path), "stdout", "-l", lang, "--psm", str(psm), "tsv"],
        capture_output=True, env=env, check=True,
    )
    rows = csv.DictReader(io.StringIO(p.stdout.decode("utf-8", "replace")), delimiter="\t", quoting=csv.QUOTE_NONE)
    return [r for r in rows if r["level"] == "5" and r["text"].strip() and float(r["conf"]) >= 0]


def is_caps_line(text: str) -> bool:
    """Short ALL-CAPS line = section heading (the book prints headings in caps/small caps)."""
    letters = [c for c in text if c.isalpha()]
    return (len(letters) >= 4 and len(text.split()) <= 10
            and sum(c.isupper() for c in letters) / len(letters) > 0.85)


def build_text(words: list[dict], img_w: int, indent_frac: float) -> tuple[str, list[tuple[str, str, float]]]:
    """Group words into lines, lines into paragraphs (indent after a sentence end)."""
    lines: dict[tuple, list[dict]] = {}
    for w in words:
        lines.setdefault((int(w["block_num"]), int(w["par_num"]), int(w["line_num"])), []).append(w)
    def geom(ws):
        top = min(int(x["top"]) for x in ws)
        bot = max(int(x["top"]) + int(x["height"]) for x in ws)
        return (top + bot) / 2, bot - top

    # Tesseract sometimes splits one visual line into several pieces: merge pieces on the same row
    pieces = sorted(lines.values(), key=lambda ws: geom(ws)[0])
    ordered: list[list[dict]] = []
    row_c = row_h = None
    for ws in pieces:
        c, h = geom(ws)
        if ordered and abs(c - row_c) < 0.5 * min(h, row_h):
            ordered[-1] = ordered[-1] + ws
        else:
            ordered.append(list(ws))
            row_c, row_h = c, h
    infos = []
    for ws in ordered:
        ws.sort(key=lambda x: int(x["left"]))
        infos.append({
            "text": " ".join(x["text"] for x in ws),
            "left": int(ws[0]["left"]),
            "n": len(ws),
            "block": (int(ws[0]["block_num"]), int(ws[0]["par_num"])),
            "words": ws,
        })
    long_lines = [i["left"] for i in infos if i["n"] >= 4] or [i["left"] for i in infos] or [0]
    margin = float(np.percentile(long_lines, 15))
    indent = indent_frac * img_w

    out: list[str] = []
    low: list[tuple[str, str, float]] = []
    prev = None
    prev_heading = False
    for info in infos:
        new_par = False
        heading = is_caps_line(info["text"])
        if prev is None or heading or prev_heading:
            new_par = True
        else:
            indented = info["left"] - margin > indent
            ended = prev["text"].rstrip().endswith(SENTENCE_END)
            if (indented and ended) or (info["block"] != prev["block"] and ended):
                new_par = True
        if new_par:
            out.append(info["text"])
        else:
            out[-1] += "\n" + info["text"]
        for w in info["words"]:
            c = float(w["conf"])
            if c < 60 and re.search(r"[A-Za-z0-9]", w["text"]):
                low.append((w["text"], info["text"], c))
        prev, prev_heading = info, heading
    return "\n\n".join(out) + "\n", low


PRINTED_NO = [
    re.compile(r"^\s*(\d{1,4})\s*$"),
    re.compile(r"^\s*(\d{1,4})\s+[A-Z][A-Z ,'’-]{4,}\s*$"),
    re.compile(r"^\s*[A-Z][A-Z ,'’-]{4,}\s+(\d{1,4})\s*$"),
]


def guess_printed_page(text: str) -> int | None:
    lines = [l for l in text.splitlines() if l.strip()]
    for l in lines[:3] + lines[-2:]:
        for rx in PRINTED_NO:
            m = rx.match(l)
            if m:
                return int(m.group(1))
    return None


def process_unit(job: dict) -> dict:
    img = preprocess(job["img"], job["side"], job["crop"], job["binarize"], job.get("dewarp", False))
    img_path = job["img_dir"] / f"page_{job['idx']:03d}.png"
    cv2.imwrite(str(img_path), img)
    words = run_tesseract(job["tess"], img_path, job["lang"], job["psm"])
    text, low = build_text(words, img.shape[1], job["indent"])
    txt_path = job["ocr_dir"] / f"page_{job['idx']:03d}.txt"
    txt_path.write_text(text, encoding="utf-8")
    confs = [float(w["conf"]) for w in words]
    return {
        "idx": job["idx"], "file": txt_path.name, "scan_page": job["scan"], "half": job["half"],
        "printed_page": guess_printed_page(text),
        "mean_conf": round(sum(confs) / len(confs), 1) if confs else 0.0,
        "low": low,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pdf")
    ap.add_argument("--out", required=True, help="work folder for this book")
    ap.add_argument("--lang", default="eng")
    ap.add_argument("--pages", help="e.g. 1-17 or 2,5,7 (1-based scan pages)")
    ap.add_argument("--dpi", type=int, default=250)
    ap.add_argument("--psm", type=int, default=4, help="tesseract page segmentation mode (4 = columns of text)")
    ap.add_argument("--spread-ratio", type=float, default=1.1, help="width/height above this = two-page spread")
    ap.add_argument("--crop", type=float, default=0.01, help="border to trim, fraction of width/height")
    ap.add_argument("--indent", type=float, default=0.018, help="indent (fraction of page width) that marks a new paragraph")
    ap.add_argument("--binarize", action="store_true", help="adaptive threshold (try if scan is very noisy)")
    ap.add_argument("--dewarp", action="store_true", help="straighten pages whose lines lean differently at different heights (curled pages)")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    ap.add_argument("--tesseract")
    a = ap.parse_args()

    tess = find_tesseract(a.tesseract)
    out = Path(a.out)
    ocr_dir, img_dir = out / "ocr", out / "img"
    ocr_dir.mkdir(parents=True, exist_ok=True)
    img_dir.mkdir(parents=True, exist_ok=True)

    doc = pymupdf.open(a.pdf)
    jobs, idx = [], 0
    for pno in parse_pages(a.pages, len(doc)):
        parts = split_spread(render(doc[pno], a.dpi), a.spread_ratio)
        for k, part in enumerate(parts):
            idx += 1
            side = "single" if len(parts) == 1 else ("left" if k == 0 else "right")
            jobs.append(dict(img=part, side=side, crop=a.crop, binarize=a.binarize, dewarp=a.dewarp, img_dir=img_dir, ocr_dir=ocr_dir,
                             idx=idx, scan=pno + 1, half=side, tess=tess, lang=a.lang, psm=a.psm, indent=a.indent))
    print(f"{len(jobs)} page images from {len(set(j['scan'] for j in jobs))} scan pages; OCR with {a.workers} workers...")
    with cf.ThreadPoolExecutor(a.workers) as ex:
        results = sorted(ex.map(process_unit, jobs), key=lambda r: r["idx"])

    meta = [{k: v for k, v in r.items() if k != "low"} for r in results]
    (ocr_dir / "pages.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")

    rev = ["# OCR review list (words with confidence < 60)\n",
           "Only look at these spots; everything else is considered fine. Edit `ocr/page_NNN.txt` directly.\n"]
    for r in results:
        pg = f"page_{r['idx']:03d} (scan {r['scan_page']}{'' if r['half'] == 'single' else r['half'][0]}, printed {r['printed_page']}, mean conf {r['mean_conf']})"
        if r["low"]:
            rev.append(f"\n## {pg}")
            for word, line, conf in r["low"]:
                rev.append(f"- `{word}` ({conf:.0f}) in: {line}")
    (ocr_dir / "review.md").write_text("\n".join(rev) + "\n", encoding="utf-8")
    total_low = sum(len(r["low"]) for r in results)
    mean = sum(r["mean_conf"] for r in results) / max(1, len(results))
    print(f"done. mean confidence {mean:.1f}; {total_low} low-confidence words listed in {ocr_dir / 'review.md'}")


if __name__ == "__main__":
    main()
