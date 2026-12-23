"""Semesters (beta, 2026-12-23): the podcasts page groups podcasts by semester, and courses belong to a semester, as at a
university. Kept in OUTPUT/.semesters.json beside the podcasts (it travels with the folder). Standard library only.

A semester is {"id", "term", "year", "name", "courses"}: term "a" (October-February), "b" (March-June) or "summer"
(July-September), the Israeli academic calendar; year is the calendar year the semester starts in (2026-12 -> term a of
2026, 2027-03 -> term b of 2027). "name" is the user's own name, or null: the page then shows the default name in the
interface language (סמסטר א' 2026, Fall semester 2026, الفصل الأول 2026), so a default name follows a language change.
A podcast keeps its semester's id in its notes ("semester"); one made before semesters gets the semester of the day its
folder was made.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

FILE = ".semesters.json"
TERMS = ("a", "b", "summer")


def term_of(when: float | None = None) -> tuple[str, int]:
    """(term, year) of a moment: October-February a, March-June b, July-September summer."""
    t = time.localtime(time.time() if when is None else when)
    if t.tm_mon >= 10:
        return "a", t.tm_year
    if t.tm_mon <= 2:
        return "a", t.tm_year - 1
    return ("b" if t.tm_mon <= 6 else "summer"), t.tm_year


def sem_id(term: str, year: int) -> str:
    return f"{year}-{term}"


def order_key(s: dict) -> tuple[int, int]:
    """Older first: a (autumn of YEAR) comes before b and summer of YEAR+1."""
    return (s["year"] * 3 + {"a": 2, "b": 0, "summer": 1}[s["term"]], 0) if s["term"] in TERMS else (0, 0)


def following(term: str, year: int) -> tuple[str, int]:
    """The semester after (term, year): a YEAR -> b YEAR+1 -> summer YEAR+1 -> a YEAR+1."""
    return {"a": ("b", year + 1), "b": ("summer", year), "summer": ("a", year)}[term]


def load(out: Path) -> dict:
    try:
        data = json.loads((out / FILE).read_text(encoding="utf-8"))
        if isinstance(data.get("semesters"), list):
            return data
    except (OSError, ValueError, AttributeError):
        pass
    return {"semesters": [], "active": ""}


def save(out: Path, data: dict) -> None:
    data["semesters"].sort(key=order_key)
    (out / FILE).write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def ensure(data: dict, term: str, year: int) -> dict:
    """The semester (term, year), added if missing."""
    sid = sem_id(term, year)
    for s in data["semesters"]:
        if s["id"] == sid:
            return s
    s = {"id": sid, "term": term, "year": year, "name": None, "courses": []}
    data["semesters"].append(s)
    return s


def of_podcast(meta: dict, folder: Path) -> str:
    """A podcast's semester id: its own, else the semester of the day its folder was made."""
    if meta.get("semester"):
        return meta["semester"]
    try:
        made = folder.stat().st_ctime
    except OSError:
        made = None
    return sem_id(*term_of(made))


def listing(out: Path, works: list[dict]) -> dict:
    """{"semesters": [...newest first, each with "count" and "courses" (its own and its podcasts')], "active", "current"}.
    The current semester and every semester a podcast is in always exist (saved when one was missing)."""
    data = load(out)
    before = json.dumps(data, sort_keys=True)
    cur = ensure(data, *term_of())
    for w in works:
        term, year = w["semester"].split("-", 1)[1], int(w["semester"].split("-", 1)[0])
        if term in TERMS:
            ensure(data, term, year)
    if json.dumps(data, sort_keys=True) != before:
        save(out, data)
    sems = []
    for s in sorted(data["semesters"], key=order_key, reverse=True):
        mine = [w for w in works if w["semester"] == s["id"]]
        courses = list(dict.fromkeys([*s.get("courses", []), *sorted({w["course"] for w in mine if w.get("course")})]))
        sems.append({**s, "courses": courses, "count": len(mine)})
    active = data.get("active") or ""
    return {"semesters": sems, "active": active if any(s["id"] == active for s in sems) else "", "current": cur["id"]}


def rename(out: Path, sid: str, name: str) -> None:
    data = load(out)
    for s in data["semesters"]:
        if s["id"] == sid:
            s["name"] = name.strip()[:60] or None   # empty: back to the default name
            save(out, data)
            return
    raise LookupError(f"no semester {sid!r}")


def add_next(out: Path) -> str:
    """A new semester after the newest one (or the current one): -> its id."""
    data = load(out)
    newest = max(data["semesters"], key=order_key) if data["semesters"] else None
    term, year = following(newest["term"], newest["year"]) if newest else term_of()
    s = ensure(data, term, year)
    save(out, data)
    return s["id"]


def select(out: Path, sid: str) -> None:
    """The semester the podcasts page shows, and new podcasts go into ("" = all)."""
    data = load(out)
    data["active"] = sid if any(s["id"] == sid for s in data["semesters"]) else ""
    save(out, data)


def add_course(out: Path, sid: str, course: str) -> None:
    data = load(out)
    term, year = sid.split("-", 1)[1], int(sid.split("-", 1)[0])
    s = ensure(data, term, year)
    if course and course not in s["courses"]:
        s["courses"].append(course)
    save(out, data)


def for_new_podcast(out: Path) -> str:
    """The semester a new podcast goes into: the one the page shows, else the current one."""
    data = load(out)
    return data.get("active") or sem_id(*term_of())
