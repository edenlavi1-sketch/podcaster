"""The app's settings and Gemini keys (design-ui.md section 2 and 8.2a). Standard library only.

Settings: %APPDATA%\\Podcaster\\settings.json on Windows, ~/Library/Application Support/Podcaster/settings.json on a Mac
(PODCASTER_SETTINGS_DIR overrides it: tests, portable mode).
Keys: Windows Credential Manager, one generic credential per key ("Podcaster/gemini/1", "/2", ...), so a key never sits in a
file in the work folders. On a Mac the login Keychain, one generic password per key under the same names (through
/usr/bin/security, part of macOS). Elsewhere (Linux), a keys.json beside the settings, readable by the user only.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

DEFAULTS = {"output_dir": "", "ui_lang": "en", "podcast_lang": "he", "report_consent": "ask", "setup_done": False, "theme": "system",
            "count_podcasts": True, "quick_mode": True, "auto_prompt": True, "voice_a": "Sulafat", "voice_b": "Achird", "copy_to": "",
            "author_voice": True, "update_channel": "",
            "term_pairs": {}, "my_world": []}   # my_world (beta): words about the user's life, for everyday examples   # "he>ar": False = say the source's own terms in the podcast, True = translate them   # update_channel: "" = this build's own (release or beta)
KEY_PREFIX = "Podcaster/gemini/"


def settings_dir() -> Path:
    env = os.environ.get("PODCASTER_SETTINGS_DIR")
    if env:
        base = Path(env)
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support" / "Podcaster"
    else:
        base = Path(os.environ.get("APPDATA", Path.home())) / "Podcaster"
    base.mkdir(parents=True, exist_ok=True)
    return base


def known_folder(name: str) -> Path:
    """Windows' real Documents or Desktop folder (OneDrive often moves them), else the usual place under the home folder."""
    guids = {"Documents": "{FDD39AD0-238F-46AF-ADB4-6C85480369C7}", "Desktop": "{B4BFCC3A-DB2C-424C-B029-7FE99A87C641}"}
    if sys.platform == "win32":
        import ctypes
        import uuid
        from ctypes import wintypes as wt
        g = uuid.UUID(guids[name])
        guid = (ctypes.c_byte * 16).from_buffer_copy(g.bytes_le)
        path = ctypes.c_wchar_p()
        shell32, ole32 = ctypes.windll.shell32, ctypes.windll.ole32
        if shell32.SHGetKnownFolderPath(ctypes.byref(guid), wt.DWORD(0), None, ctypes.byref(path)) == 0:
            try:
                return Path(path.value)
            finally:
                ole32.CoTaskMemFree(path)
    return Path.home() / name


def output_choices() -> dict[str, str]:
    """The two places offered on the setup page; Documents is the default (a Desktop fills up with folders)."""
    return {"documents": str(known_folder("Documents") / "Podcaster"), "desktop": str(known_folder("Desktop") / "Podcaster")}


def default_output() -> Path:
    return known_folder("Documents") / "Podcaster"


def load() -> dict:
    f = settings_dir() / "settings.json"
    data = dict(DEFAULTS)
    if f.is_file():
        try:
            data.update({k: v for k, v in json.loads(f.read_text(encoding="utf-8")).items() if k in DEFAULTS})
        except ValueError:
            pass
    if not data["output_dir"]:
        data["output_dir"] = str(default_output())
    return data


def save(changes: dict) -> dict:
    data = load()
    data.update({k: v for k, v in changes.items() if k in DEFAULTS})
    if data["ui_lang"] not in ("en", "he", "ar"):
        data["ui_lang"] = "en"
    if data["podcast_lang"] not in ("he", "en", "ar"):     # ar: added 2026-12-23, untested
        data["podcast_lang"] = "he"
    data["count_podcasts"] = bool(data["count_podcasts"])
    data["quick_mode"] = bool(data["quick_mode"])
    data["auto_prompt"] = bool(data["auto_prompt"])
    data["author_voice"] = bool(data["author_voice"])
    pairs = data["term_pairs"] if isinstance(data["term_pairs"], dict) else {}
    data["term_pairs"] = {k: bool(v) for k, v in pairs.items() if isinstance(k, str) and len(k) <= 12 and ">" in k}
    world = data["my_world"] if isinstance(data["my_world"], list) else []
    data["my_world"] = list(dict.fromkeys(" ".join(str(x).split())[:40] for x in world if str(x).strip()))[:15]
    if data["update_channel"] not in ("", "release", "beta"):
        data["update_channel"] = ""
    if data["theme"] not in ("system", "light", "dark"):
        data["theme"] = "system"
    (settings_dir() / "settings.json").write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    return data


# ---------------------------------------------------------------- keys
if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes as wt

    class _CRED(ctypes.Structure):
        _fields_ = [("Flags", wt.DWORD), ("Type", wt.DWORD), ("TargetName", wt.LPWSTR), ("Comment", wt.LPWSTR),
                    ("LastWritten", wt.FILETIME), ("CredentialBlobSize", wt.DWORD),
                    ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)), ("Persist", wt.DWORD),
                    ("AttributeCount", wt.DWORD), ("Attributes", ctypes.c_void_p), ("TargetAlias", wt.LPWSTR),
                    ("UserName", wt.LPWSTR)]

    _adv = ctypes.WinDLL("advapi32", use_last_error=True)
    _adv.CredWriteW.argtypes = [ctypes.POINTER(_CRED), wt.DWORD]
    _adv.CredDeleteW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD]
    _adv.CredEnumerateW.argtypes = [wt.LPCWSTR, wt.DWORD, ctypes.POINTER(wt.DWORD),
                                    ctypes.POINTER(ctypes.POINTER(ctypes.POINTER(_CRED)))]
    _adv.CredFree.argtypes = [ctypes.c_void_p]
    _GENERIC, _PERSIST_LOCAL = 1, 2

    def _write(target: str, secret: str) -> None:
        blob = secret.encode("utf-8")
        buf = (ctypes.c_ubyte * len(blob)).from_buffer_copy(blob)
        c = _CRED(Type=_GENERIC, TargetName=target, CredentialBlobSize=len(blob),
                  CredentialBlob=ctypes.cast(buf, ctypes.POINTER(ctypes.c_ubyte)), Persist=_PERSIST_LOCAL,
                  UserName="Podcaster", Comment="Gemini API key for Podcaster")
        if not _adv.CredWriteW(ctypes.byref(c), 0):
            raise OSError(ctypes.get_last_error(), "could not save the key in Windows Credential Manager")

    def _enum(prefix: str) -> dict[str, str]:
        count, creds = wt.DWORD(), ctypes.POINTER(ctypes.POINTER(_CRED))()
        if not _adv.CredEnumerateW(prefix + "*", 0, ctypes.byref(count), ctypes.byref(creds)):
            return {}
        try:
            out = {}
            for i in range(count.value):
                c = creds[i].contents
                out[c.TargetName] = bytes(c.CredentialBlob[:c.CredentialBlobSize]).decode("utf-8", "replace")
            return out
        finally:
            _adv.CredFree(creds)

    def _delete(target: str) -> None:
        _adv.CredDeleteW(target, _GENERIC, 0)
elif sys.platform == "darwin" and not os.environ.get("PODCASTER_KEYS_FILE"):   # PODCASTER_KEYS_FILE=1: keys.json instead
    # The login Keychain through /usr/bin/security. The key goes in on stdin (security -i), hex-encoded, so it never shows in
    # a command line (ps) and needs no quoting. Items made by `security` are readable by it without a prompt.
    import subprocess

    SECURITY = "/usr/bin/security"

    def _security(*args: str, stdin: str | None = None) -> subprocess.CompletedProcess:
        return subprocess.run([SECURITY, *args], input=stdin, capture_output=True, text=True, timeout=20)

    def _write(target: str, secret: str) -> None:
        line = (f'add-generic-password -U -a Podcaster -s "{target}" -l "{target}" -j "Gemini API key for Podcaster" '
                f'-X {secret.encode("utf-8").hex()}\n')
        r = _security("-i", stdin=line)
        if r.returncode != 0 or "error" in (r.stderr or "").lower() or _read(target) != secret:
            raise OSError(r.returncode, "could not save the key in the macOS Keychain: " + (r.stderr or "").strip()[:200])

    def _read(target: str) -> str | None:
        r = _security("find-generic-password", "-a", "Podcaster", "-s", target, "-w")
        return r.stdout.rstrip("\n") if r.returncode == 0 else None

    def _enum(prefix: str) -> dict[str, str]:
        """Keys are saved as PREFIX1, PREFIX2, ... with no gaps (set_keys), so the first missing number ends the list."""
        out = {}
        for i in range(1, 100):
            secret = _read(f"{prefix}{i}")
            if secret is None:
                break
            out[f"{prefix}{i}"] = secret
        return out

    def _delete(target: str) -> None:
        _security("delete-generic-password", "-a", "Podcaster", "-s", target)
else:
    def _file() -> Path:
        return settings_dir() / "keys.json"

    def _all() -> dict[str, str]:
        f = _file()
        return json.loads(f.read_text(encoding="utf-8")) if f.is_file() else {}

    def _save(data: dict) -> None:
        f = _file()
        f.touch(mode=0o600, exist_ok=True)
        os.chmod(f, 0o600)   # the user only, also for a file made before this rule
        f.write_text(json.dumps(data), encoding="utf-8")

    def _write(target: str, secret: str) -> None:
        data = _all()
        data[target] = secret
        _save(data)

    def _enum(prefix: str) -> dict[str, str]:
        return {k: v for k, v in _all().items() if k.startswith(prefix)}

    def _delete(target: str) -> None:
        data = _all()
        data.pop(target, None)
        _save(data)


def _prefix() -> str:
    """Tests set PODCASTER_KEY_PREFIX so they never touch the real keys."""
    return os.environ.get("PODCASTER_KEY_PREFIX", KEY_PREFIX)


def keys() -> list[str]:
    """The Gemini keys in the order they are used."""
    found = _enum(_prefix())
    return [found[t] for t in sorted(found, key=lambda t: int(t.rsplit("/", 1)[-1]) if t.rsplit("/", 1)[-1].isdigit() else 0)]


def set_keys(new: list[str]) -> None:
    for t in _enum(_prefix()):
        _delete(t)
    for i, k in enumerate(k.strip() for k in new if k.strip()):
        _write(f"{_prefix()}{i + 1}", k)


def masked(key: str) -> str:
    return key[:4] + "..." + key[-3:] if len(key) > 10 else "..."
