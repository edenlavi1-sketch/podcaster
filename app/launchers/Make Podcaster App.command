#!/bin/bash
# Make Podcaster.app from this copy of the repository (a git clone or GitHub's "Download ZIP"): double-click this file in
# Finder. It runs install-mac.sh --here: uv and Tesseract if they're missing, the app in ~/Applications, the self-check, and
# opens the app. Without a copy of the repository, install-mac.sh downloads one (README, "Download for Mac").
cd "$(dirname "$0")/../.." || exit 1
/bin/bash install-mac.sh --here "$@"
code=$?
[ -t 0 ] && read -r -p "Press Enter to close this window. " _
exit $code
