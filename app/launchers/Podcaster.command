#!/bin/bash
# Podcaster on a Mac, from a copy of this repository: double-click this file in Finder (or run it in Terminal).
# It starts app/main.py with uv's Python; the app opens in the default browser. Keep the Terminal window open while you
# work: closing it, or Ctrl-C, quits Podcaster (and stops a running step, as Quit does).
#
# Needs uv (https://docs.astral.sh/uv/; with Homebrew: brew install uv). uv brings a Python if none is installed, and gives
# each tool its packages on first use. Scanned PDFs also need Tesseract with English and Hebrew (README, "Run it on a Mac").
# Arguments go to app/main.py: --doctor (the self-check), --port N, --no-open.
set -u
cd "$(dirname "$0")/../.." || exit 1

# A Finder double-click starts a login shell, but Homebrew's folders may still be missing from PATH
for d in /opt/homebrew/bin /usr/local/bin "$HOME/.local/bin" "$HOME/.cargo/bin"; do
  case ":$PATH:" in *":$d:"*) ;; *) [ -d "$d" ] && PATH="$PATH:$d" ;; esac
done
export PATH

pause() { [ -t 0 ] && read -r -p "Press Enter to close this window. " _; }

if ! command -v uv >/dev/null 2>&1; then
  echo "Podcaster needs uv, which was not found."
  echo "  With Homebrew:  brew install uv"
  echo "  Or:             curl -LsSf https://astral.sh/uv/install.sh | sh"
  echo "Then open Podcaster.command again."
  pause
  exit 1
fi
if ! command -v tesseract >/dev/null 2>&1; then
  echo "Note: Tesseract was not found, so scanned PDFs can't be read (Word, PowerPoint, text and most PDFs still work)."
  echo "  brew install tesseract   (and the Hebrew model: README, \"Run it on a Mac\")"
fi

# (Podcaster.app runs this file too, with no Terminal: then the words about the window don't apply)
[ -t 1 ] && echo "Starting Podcaster. Keep this window open; close it or press Ctrl-C to quit."
uv run --no-project --python ">=3.10" python app/main.py "$@"
code=$?
[ $code -ne 0 ] && pause
exit $code
