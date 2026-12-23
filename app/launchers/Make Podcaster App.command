#!/bin/bash
# Make Podcaster.app for this copy of the repository: double-click this file in Finder (or run it in Terminal).
# The app goes to ~/Applications and starts Podcaster without a Terminal window (app/make_mac_app.py says how).
# Arguments go to app/make_mac_app.py: --dest DIR (e.g. /Applications), --open.
set -u
cd "$(dirname "$0")/../.." || exit 1
for d in /opt/homebrew/bin /usr/local/bin "$HOME/.local/bin" "$HOME/.cargo/bin"; do
  case ":$PATH:" in *":$d:"*) ;; *) [ -d "$d" ] && PATH="$PATH:$d" ;; esac
done
export PATH
pause() { [ -t 0 ] && read -r -p "Press Enter to close this window. " _; }

if ! command -v uv >/dev/null 2>&1; then
  echo "Podcaster needs uv, which was not found. With Homebrew: brew install uv"
  pause
  exit 1
fi
uv run --no-project --python ">=3.10" python app/make_mac_app.py --open "$@"
code=$?
pause
exit $code
