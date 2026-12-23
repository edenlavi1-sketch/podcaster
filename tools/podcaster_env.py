"""Settings from .env (standard library only): the Gemini key, the output folder and engine paths. Template: .env.example.

load_env() reads KEY=VALUE lines from ./.env, then the repo's .env, into os.environ without overriding a variable that is
already set (a real environment variable wins over .env; a command-line option wins over both).
output_dir() is PODCASTER_OUTPUT (relative = from the repo folder), or None when it isn't set.
load_settings(work) reads a source's own settings (WORK/settings.json: language, length aim, host roles, analogies, notes,
writer model, voice engine and voices) over DEFAULT_SETTINGS.
"""
from __future__ import annotations

import os
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def load_env(paths: list[Path] | None = None) -> list[Path]:
    """KEY=VALUE lines from .env files into os.environ, never overriding a variable that is already set. Blank lines, # comments,
    an optional 'export ' and quotes around the value are allowed. Default files: ./.env, then the repo's .env. -> files read."""
    read: list[Path] = []
    for f in paths if paths is not None else [Path.cwd() / ".env", REPO / ".env"]:
        if not f.is_file() or f.resolve() in [r.resolve() for r in read]:
            continue
        read.append(f)
        for raw in f.read_text(encoding="utf-8-sig").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            name, value = line.removeprefix("export ").split("=", 1)
            name, value = name.strip(), value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
                value = value[1:-1]
            elif " #" in value:
                value = value.split(" #", 1)[0].rstrip()
            if name and name not in os.environ:
                os.environ[name] = value
    return read


def output_dir() -> Path | None:
    """PODCASTER_OUTPUT as a folder (~ expanded; a relative path is taken from the repo folder), or None if unset."""
    value = os.environ.get("PODCASTER_OUTPUT", "").strip()
    if not value:
        return None
    p = Path(value).expanduser()
    return p if p.is_absolute() else REPO / p


def work_path(arg: str) -> Path:
    """A --work argument: absolute stays as given; relative goes under PODCASTER_OUTPUT when it is set (else the current folder)."""
    p = Path(arg).expanduser()
    out = output_dir()
    return p if p.is_absolute() or out is None else out / p


# ------------------------------------------------------------------ per-source settings (WORK/settings.json)
# One small file per source for what changes between sources, so the prompt files stay the same for everyone (podcastfy keeps
# the same kind of settings in a conversation config). A command-line option wins over the file; the file wins over .env.
SETTINGS_FILE = "settings.json"
DEFAULT_SETTINGS: dict = {
    "language": "en",          # en, he or ar: the dialogue file that prompt / write / dialogue use (dialogue.txt,
                               # dialogue_he.txt, dialogue_ar.txt)
    "aim_share": 0.40,         # the dialogue's length to aim for, as a share of the source's words (check-dialogue allows 0.25-0.55)
    "host_a": "",              # an extra role for host A, e.g. "explains the method" (empty: the prompt's own rules)
    "host_b": "",              # the same for host B
    "analogies": "everyday",   # everyday (the prompt's rules) | few (one at most per section) | none
    "notes": "",               # anything else the writer should know: the course, what to stress, what to skip
    "writer_model": "",        # `write`: the Gemini text model (empty: GEMINI_TEXT_MODEL from .env, else gemini-3.8-flash)
    "revisions": 2,            # `write`: rounds of check -> revise after the first draft
    "engine": "gemini",        # `dialogue`: gemini (default) | edge (free Microsoft voices, one turn at a time) | speak | qwen
    "voice_a": "",             # host A's voice for that engine (empty: the engine's default)
    "voice_b": "",
}
ANALOGY_MODES = ("everyday", "few", "none")
ENGINES = ("gemini", "edge", "speak", "qwen")


def load_settings(work: Path) -> tuple[dict, list[str]]:
    """The source's settings: DEFAULT_SETTINGS updated from WORK/settings.json if it exists. -> (settings, problems).
    Keys starting with "_" are comments. An unknown key, a wrong type or a value out of range is reported and its default kept."""
    import json
    s = dict(DEFAULT_SETTINGS)
    problems: list[str] = []
    f = Path(work) / SETTINGS_FILE
    if not f.is_file():
        return s, problems
    try:
        given = json.loads(f.read_text(encoding="utf-8-sig"))
    except ValueError as e:
        return s, [f"{f}: not valid JSON ({e}); using the defaults"]
    if not isinstance(given, dict):
        return s, [f"{f}: must be one JSON object; using the defaults"]
    for k, v in given.items():
        if k.startswith("_"):
            continue
        if k not in DEFAULT_SETTINGS:
            problems.append(f"{f.name}: unknown setting {k!r} (known: {', '.join(DEFAULT_SETTINGS)})")
            continue
        want = type(DEFAULT_SETTINGS[k])
        ok = isinstance(v, (int, float)) and not isinstance(v, bool) if want in (int, float) else isinstance(v, want)
        if ok and k == "language":
            ok = v in ("en", "he", "ar")
        elif ok and k == "aim_share":
            ok = 0.25 <= v <= 0.55
        elif ok and k == "analogies":
            ok = v in ANALOGY_MODES
        elif ok and k == "engine":
            ok = v in ENGINES
        elif ok and k == "revisions":
            ok = 0 <= v <= 5 and int(v) == v
        if not ok:
            problems.append(f"{f.name}: {k} = {v!r} is not allowed; using {DEFAULT_SETTINGS[k]!r}")
            continue
        s[k] = int(v) if k == "revisions" else v
    return s, problems


def write_default_settings(work: Path) -> Path | None:
    """WORK/settings.json with the defaults and a one-line guide, unless it already exists. -> the path written, or None."""
    import json
    f = Path(work) / SETTINGS_FILE
    if f.exists():
        return None
    body = {"_about": "Settings for this source; see README 'Settings per source'. Empty text = the default.", **DEFAULT_SETTINGS}
    f.write_text(json.dumps(body, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return f
