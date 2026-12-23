"""Read the rows the app sent to the project's Google Form: problem reports, ratings, requests, the counter (author only).

    python tools/read_form.py                    every row except the counter's, oldest first
    python tools/read_form.py --new              only rows not shown before (the last row read is kept in .form_seen)
    python tools/read_form.py --event report     only problem reports (or rating, request, podcast, test)
    python tools/read_form.py --row 12           one row in full
    python tools/read_form.py --json             the raw rows
    python tools/read_form.py --save DIR         a report's screenshots (report-<id>-shot<k>.jpg) and article text
                                                 (report-<id>-source.txt), put together from their rows, into DIR

It calls the form's Apps Script web app (google-form-setup.md, "Reading the responses"): the same address as the README
badges, with ?rows and a secret key. PODCASTER_FORM_URL (the web app's .../exec address) and PODCASTER_FORM_KEY (made by the
script's makeReadKey) come from the environment or .env, never from the repo. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import re
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import podcaster_env as ENV  # noqa: E402

SEEN = ENV.REPO / ".form_seen"      # in .gitignore: the number of the last row --new showed
TEXT_COLS = ("comment", "report")


def fetch(url: str, key: str, since: int = 0) -> list[dict]:
    """The sheet's rows after row `since` (row 2 is the first response), each {row, Timestamp, event, rating, comment, report}."""
    q = urllib.parse.urlencode({"rows": "1", "key": key, "since": str(since)})
    req = urllib.request.Request(f"{url}{'&' if '?' in url else '?'}{q}", headers={"User-Agent": "podcaster-read-form"})
    with urllib.request.urlopen(req, timeout=60) as r:      # Google answers with a redirect to the result; urllib follows it
        body = r.read().decode("utf-8")
    try:
        data = json.loads(body)
    except ValueError:
        raise SystemExit("the web app did not answer with JSON: is PODCASTER_FORM_URL the .../exec address, deployed as "
                         "'Anyone', with the new version (google-form-setup.md, 'Reading the responses')?")
    if "rows" not in data:
        raise SystemExit(f"the web app refused: {data.get('error') or data} (an old deployment answers with a badge: deploy "
                         "a new version; a key error: run makeReadKey again and update PODCASTER_FORM_KEY)")
    return data["rows"]


PART = re.compile(r"^Report (\w+), (?:screenshot (\d+) of \d+, )?part (\d+) of (\d+)\n", re.S)


def save_parts(rows: list[dict], folder: Path) -> list[Path]:
    """The "source" and "screenshot" rows of each report put together (by report id, screenshot and part number) and
    written to FOLDER; a screenshot missing a part is skipped. -> the files written."""
    import base64
    groups: dict[tuple, dict[int, str]] = {}
    totals: dict[tuple, int] = {}
    for r in rows:
        if r.get("event") not in ("source", "screenshot"):
            continue
        m = PART.match(str(r.get("report") or ""))
        if not m:
            continue
        key = (m.group(1), r["event"], int(m.group(2) or 0))
        groups.setdefault(key, {})[int(m.group(3))] = str(r["report"])[m.end():]
        totals[key] = int(m.group(4))
    folder.mkdir(parents=True, exist_ok=True)
    written = []
    for (rid, event, k), parts in sorted(groups.items()):
        if len(parts) != totals[(rid, event, k)]:
            print(f"report {rid}: {event} {k or ''} has {len(parts)} of {totals[(rid, event, k)]} parts, skipped", file=sys.stderr)
            continue
        text = "".join(parts[i] for i in sorted(parts))
        if event == "source":
            out = folder / f"report-{rid}-source.txt"
            out.write_text(text, encoding="utf-8")
        else:
            raw = base64.b64decode(text)
            out = folder / f"report-{rid}-shot{k}.{'png' if raw[:4] == b'\x89PNG' else 'jpg'}"
            out.write_bytes(raw)
        written.append(out)
    return written


def show(rows: list[dict], full: bool) -> str:
    out = []
    for r in rows:
        head = f"#{r.get('row')}  {str(r.get('Timestamp', ''))[:19]}  {r.get('event') or '-'}"
        if r.get("rating"):
            head += f"  {r['rating']} stars"
        out.append(head)
        for col in TEXT_COLS:
            text = str(r.get(col) or "").strip()
            if text:
                lines = text.splitlines()
                if not full and len(lines) > 25:
                    lines = lines[:25] + [f"... ({len(text.splitlines()) - 25} more lines: --row {r.get('row')})"]
                out += [f"  {col}:"] + ["    " + x for x in lines]
        out.append("")
    return "\n".join(out)


def main() -> None:
    for stream in (sys.stdout, sys.stderr):      # Hebrew and Arabic words in comments, on a Windows console
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--event", help="only rows of this event: report, rating, request, podcast, test")
    ap.add_argument("--new", action="store_true", help="only rows after the last one shown with --new (kept in .form_seen)")
    ap.add_argument("--since", type=int, default=0, help="only rows after this row number")
    ap.add_argument("--row", type=int, help="one row, in full")
    ap.add_argument("--all", action="store_true", help="include the counter's 'podcast' rows and 'test' rows")
    ap.add_argument("--json", action="store_true", help="print the rows as JSON")
    ap.add_argument("--save", metavar="DIR", help="write each report's screenshots and article text, put together, into DIR")
    a = ap.parse_args()
    ENV.load_env()
    url, key = os.environ.get("PODCASTER_FORM_URL", "").strip(), os.environ.get("PODCASTER_FORM_KEY", "").strip()
    if not (url and key):
        sys.exit("set PODCASTER_FORM_URL and PODCASTER_FORM_KEY in .env (google-form-setup.md, 'Reading the responses')")
    since = a.since
    if a.new and SEEN.is_file():
        since = max(since, int(SEEN.read_text(encoding="utf-8").strip() or 0))
    try:
        rows = fetch(url, key, since)
    except urllib.error.URLError as e:
        sys.exit(f"could not reach the web app: {e}")
    last = max((int(r.get("row", 0)) for r in rows), default=since)
    if a.save:
        for f in save_parts(rows, Path(a.save).expanduser()):
            print(f)
        return
    if a.row:
        rows = [r for r in rows if int(r.get("row", 0)) == a.row]
    elif a.event:
        rows = [r for r in rows if r.get("event") == a.event]
    elif not a.all:
        rows = [r for r in rows if r.get("event") not in ("podcast", "test", "source", "screenshot")]   # --save for those
    print(json.dumps(rows, ensure_ascii=False, indent=1) if a.json else show(rows, full=bool(a.row)) or "no rows")
    if a.new:
        SEEN.write_text(str(last), encoding="utf-8")
        print(f"(read up to row {last}; next --new starts after it)", file=sys.stderr)


if __name__ == "__main__":
    main()
