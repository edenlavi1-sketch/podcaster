#!/bin/bash
# Podcaster on a Mac, from a copy of this repository: double-click this file in Finder (or run it in Terminal).
# It starts app/main.py with uv's Python; the app opens in the default browser. Keep the Terminal window open while you
# work: closing it, or Ctrl-C, quits Podcaster (and stops a running step, as Quit does).
#
# Needs uv, and Tesseract for scanned PDFs: install-mac.sh sets up both (README, "Download for Mac"). uv brings a Python if
# none is installed, and gives each tool its packages on first use.
# Arguments go to app/main.py: --doctor (the self-check), --port N, --no-open.
set -u
cd "$(dirname "$0")/../.." || exit 1

# A Finder double-click starts a login shell, but Homebrew's and uv's folders may still be missing from PATH. Tesseract from
# install-mac.sh (its own copy, when the Mac had none) comes first. PODCASTER_IGNORE_HOMEBREW=1: as on a Mac without Homebrew.
dirs="$HOME/Library/Application Support/Podcaster/tesseract/bin:$HOME/.local/bin:$HOME/.cargo/bin"
[ -z "${PODCASTER_IGNORE_HOMEBREW:-}" ] && dirs="$dirs:/opt/homebrew/bin:/usr/local/bin"
IFS=: read -r -a extra <<< "$dirs"
for d in "${extra[@]}"; do
  case ":$PATH:" in *":$d:"*) ;; *) [ -d "$d" ] && PATH="$PATH:$d" ;; esac
done
tess="$HOME/Library/Application Support/Podcaster/tesseract"
if [ -x "$tess/bin/tesseract" ]; then
  PATH="$tess/bin:$PATH"
  export TESSDATA_PREFIX="$tess/share/tessdata"   # its English and Hebrew, whatever another Tesseract set
fi
export PATH
export UV_PYTHON="${UV_PYTHON:-3.13}"   # the Python the Windows app has (app-build.yml); uv fetches it if needed

pause() { [ -t 0 ] && read -r -p "Press Enter to close this window. " _; }

if ! command -v uv >/dev/null 2>&1; then
  echo "Podcaster needs uv, which was not found. Install Podcaster with install-mac.sh (README, \"Download for Mac\"):"
  echo "  curl -fsSL https://raw.githubusercontent.com/edenlavi1-sketch/podcaster/main/install-mac.sh | bash"
  pause
  exit 1
fi
if ! command -v tesseract >/dev/null 2>&1; then
  echo "Note: Tesseract was not found, so scanned PDFs can't be read (Word, PowerPoint, text and most PDFs still work)."
  echo "  install-mac.sh installs it (README, \"Download for Mac\")"
fi

# (Podcaster.app runs this file too, with no Terminal: then the words about the window don't apply)
[ -t 1 ] && echo "Starting Podcaster. Keep this window open; close it or press Ctrl-C to quit."
uv run --no-project python app/main.py "$@"
code=$?
[ $code -ne 0 ] && pause
exit $code
