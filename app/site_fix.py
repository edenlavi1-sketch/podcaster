"""Installed by app/build_app.py as the app Python's site-packages/sitecustomize.py (Python runs it at every start).

The embeddable Python runs isolated because of its python3NN._pth file: it may ignore PYTHONUTF8 / PYTHONIOENCODING, and
it does not put the script's folder first on sys.path. Today's tools expect both: run_pipeline.py sets those variables for
every tool it starts, and a terminal Python puts tools\\ first on sys.path. This restores them, so each tool runs as it does
in a terminal, without touching the tools. Standard library only; never raises.
"""
import os
import sys


def restore(argv=None, path=None, flags=None):
    argv = getattr(sys, "argv", []) if argv is None else argv
    path = sys.path if path is None else path
    flags = sys.flags if flags is None else flags
    # 1) the script's folder first, as without the ._pth file (tools load their neighbours from it). Only when Python itself
    #    won't add it (safe_path, which the ._pth file turns on); otherwise Python adds it right after this hook.
    script = argv[0] if argv else ""
    if getattr(flags, "safe_path", False) and script and script not in ("-c", "-m", "-") and os.path.isfile(script):
        folder = os.path.dirname(os.path.abspath(script))
        if not path or os.path.normcase(os.path.abspath(path[0] or ".")) != os.path.normcase(folder):
            path.insert(0, folder)
    # 2) UTF-8 text on stdin/stdout/stderr, as PYTHONIOENCODING=utf-8 gives (stderr keeps backslashreplace)
    if not flags.utf8_mode:
        for stream, errors in ((sys.stdin, "strict"), (sys.stdout, "strict"), (sys.stderr, "backslashreplace")):
            try:
                if stream is not None and (stream.encoding or "").lower().replace("-", "") != "utf8":
                    stream.reconfigure(encoding="utf-8", errors=errors)
            except (AttributeError, ValueError, OSError):
                pass


try:
    restore()
except Exception:   # a start-up hook must never stop Python from starting
    pass
