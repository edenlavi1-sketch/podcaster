"""MP3 chapters (tbd.md S1, changes-needed-in-code.md C): render_gemini.py writes OUT.sections.json (each section's start);
this module names the sections and writes them into the finished MP3 as ID3v2.3 CHAP frames with a CTOC table of contents,
which podcast players show as chapters. Standard library only.

The tag written replaces the one ffmpeg left (only its encoder name), so the file holds: the podcast's title (TIT2), the
table of contents, one CHAP per section with its title. ID3v2.3, text in UTF-16 (Hebrew and Arabic titles), because more
players read 2.3 than 2.4.
"""
from __future__ import annotations

import json
import os
import struct
from pathlib import Path

# The fixed sections' names; a batch section is named by its ideas ({C:n|name} marks), else "Part n".
NAMES = {
    "en": {"B0": "Opening", "KEYS": "Key points", "part": "Part {}"},
    "he": {"B0": "פתיחה", "KEYS": "נקודות מפתח", "part": "חלק {}"},
    "ar": {"B0": "المقدّمة", "KEYS": "النقاط الرئيسية", "part": "الجزء {}"},
}
IDEAS_PER_TITLE = 2       # "idea one · idea two": enough to tell the sections apart, short enough for a phone's list
TITLE_MAX = 80


def chapter_title(section: dict, lang: str, number: int) -> str:
    """A section's chapter title: Opening / Key points, else its first ideas' names, else "Part n" (n counts from 1)."""
    names = NAMES.get(lang, NAMES["en"])
    label = section.get("label", "")
    if label in ("B0", "KEYS"):
        return names[label]
    ideas = [" ".join(str(x).split()) for x in section.get("ideas") or [] if str(x).strip()]
    title = " · ".join(dict.fromkeys(ideas[:IDEAS_PER_TITLE])) if ideas else names["part"].format(number)
    return title if len(title) <= TITLE_MAX else title[: TITLE_MAX - 1].rstrip() + "…"


def load_chapters(sections_json: Path, lang: str) -> tuple[list[dict], float]:
    """OUT.sections.json -> ([{"title", "start", "estimated"}], duration in seconds); ([], 0) if missing or unreadable."""
    try:
        data = json.loads(sections_json.read_text(encoding="utf-8"))
        secs = [s for s in data["sections"] if isinstance(s, dict) and isinstance(s.get("start"), (int, float))]
        duration = float(data.get("duration") or 0)
    except (OSError, ValueError, KeyError, TypeError):
        return [], 0.0
    out, part = [], 0
    for s in sorted(secs, key=lambda s: s["start"]):
        if s.get("label") not in ("B0", "KEYS"):
            part += 1
        out.append({"title": chapter_title(s, lang, part), "start": round(float(s["start"]), 2),
                    "estimated": bool(s.get("estimated"))})
    return out, duration


# ------------------------------------------------------------------------------------------------ ID3v2.3
def _syncsafe(n: int) -> bytes:
    return bytes([(n >> 21) & 0x7F, (n >> 14) & 0x7F, (n >> 7) & 0x7F, n & 0x7F])


def _unsyncsafe(b: bytes) -> int:
    return (b[0] << 21) | (b[1] << 14) | (b[2] << 7) | b[3]


def _frame(fid: str, payload: bytes) -> bytes:
    return fid.encode("ascii") + struct.pack(">I", len(payload)) + b"\0\0" + payload


def _text_frame(fid: str, text: str) -> bytes:
    return _frame(fid, b"\x01" + text.encode("utf-16") + b"\0\0")   # 1 = UTF-16 with a byte order mark


def id3_tag(title: str, chapters: list[dict], duration: float) -> bytes:
    """An ID3v2.3 tag: TIT2, a CTOC listing every chapter in order, a CHAP per chapter (start to the next start; the last
    to the end of the audio), each with its TIT2."""
    chapters = sorted(chapters, key=lambda c: c["start"])[:255]   # CTOC counts its entries in one byte
    ids = [f"ch{i}".encode("ascii") for i in range(len(chapters))]
    frames = [_text_frame("TIT2", title)] if title else []
    if chapters:
        frames.append(_frame("CTOC", b"toc\0" + bytes([0x03, len(ids)]) + b"".join(i + b"\0" for i in ids)))
        end_all = max(round(duration * 1000), round(chapters[-1]["start"] * 1000))
        for k, (cid, c) in enumerate(zip(ids, chapters)):
            start = round(c["start"] * 1000)
            end = round(chapters[k + 1]["start"] * 1000) if k + 1 < len(chapters) else end_all
            frames.append(_frame("CHAP", cid + b"\0" + struct.pack(">IIII", start, max(start, end), 0xFFFFFFFF, 0xFFFFFFFF)
                                 + _text_frame("TIT2", c["title"])))
    body = b"".join(frames)
    return b"ID3\x03\x00\x00" + _syncsafe(len(body)) + body


def strip_id3v2(data: bytes) -> bytes:
    """The MP3 without the ID3v2 tag at its start (if any)."""
    if len(data) >= 10 and data[:3] == b"ID3" and all(x < 0x80 for x in data[6:10]):
        size = 10 + _unsyncsafe(data[6:10]) + (10 if data[5] & 0x10 else 0)   # 0x10: a footer follows the tag (2.4)
        return data[size:]
    return data


def write_chapters(mp3: Path, title: str, chapters: list[dict], duration: float) -> None:
    """Write the title and the chapters into the MP3 (its old ID3v2 tag replaced), through a temporary file so a failure
    leaves the MP3 as it was."""
    audio = strip_id3v2(mp3.read_bytes())
    tmp = mp3.with_name(mp3.name + ".tmp")
    tmp.write_bytes(id3_tag(title, chapters, duration) + audio)
    os.replace(tmp, mp3)


def read_chapters(mp3: Path) -> list[tuple[str, int, int]]:
    """(title, start ms, end ms) of each CHAP frame in an ID3v2.3 tag: for the tests and for checking a file by hand."""
    data = mp3.read_bytes()
    if data[:3] != b"ID3" or data[3] != 3:
        return []
    end, pos, out = 10 + _unsyncsafe(data[6:10]), 10, []
    while pos + 10 <= end and data[pos:pos + 4].strip(b"\0"):
        fid, size = data[pos:pos + 4].decode("ascii", "replace"), struct.unpack(">I", data[pos + 4:pos + 8])[0]
        body = data[pos + 10:pos + 10 + size]
        if fid == "CHAP":
            cut = body.index(b"\0") + 1
            start, stop = struct.unpack(">II", body[cut:cut + 8])
            sub = body[cut + 16:]
            title = sub[11:].decode("utf-16").rstrip("\0") if sub[:4] == b"TIT2" else ""
            out.append((title, start, stop))
        pos += 10 + size
    return out
