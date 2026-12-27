#!/bin/bash
# Podcaster for Mac: install or update, no programming and no administrator needed. Open Terminal and paste:
#
#   curl -fsSL https://raw.githubusercontent.com/edenlavi1-sketch/podcaster/main/install-mac.sh | bash
#
# What it does (README, "Download for Mac"), all inside your own user folder:
#   1. uv (astral.sh's official installer, pinned): runs Podcaster's Python tools and brings a Python
#   2. Podcaster itself, from GitHub, into ~/Library/Application Support/Podcaster/podcaster (no git needed)
#   3. Tesseract with English and Hebrew, for scanned PDFs: the one already installed, else a private copy from conda-forge
#      (micromamba, checked against its published SHA-256) in ~/Library/Application Support/Podcaster/tesseract
#   4. Podcaster.app in ~/Applications (app/make_mac_app.py), the self-check (it also fetches the tools' packages once), and
#      opens the app
# Running it again updates Podcaster; your settings, keys and podcasts are kept (they live elsewhere).
# Files fetched by Terminal aren't marked as downloaded from the internet, so macOS opens the app without a warning.
#
# From a copy of the repository (a git clone or GitHub's "Download ZIP"): bash install-mac.sh --here uses that copy in place
# (app/launchers/Make Podcaster App.command does this).
# For testing: PODCASTER_REF=branch (default main), PODCASTER_ARCHIVE=URL of a .tar.gz instead of GitHub's,
# PODCASTER_IGNORE_HOMEBREW=1 (behave as on a Mac without Homebrew), PODCASTER_NO_OPEN=1.
set -euo pipefail

GITHUB="https://github.com/edenlavi1-sketch/podcaster"
REF="${PODCASTER_REF:-main}"
UV_VERSION="0.13.9"   # the version the tools are used with (requirements.md)
export UV_PYTHON="3.13"   # as the Windows app (app-build.yml); uv fetches it if this Mac has no Python 3.13
BASE="$HOME/Library/Application Support/Podcaster"
TESS_DIR="$BASE/tesseract"
APPS="$HOME/Applications"
HEB_URL="https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/heb.traineddata"   # as the Windows app ships

say() { printf '\n\033[1m==> %s\033[0m\n' "$*"; }
note() { printf '    %s\n' "$*"; }
fail() { printf '\n\033[1mPodcaster could not be installed:\033[0m %s\n' "$*" >&2; exit 1; }

HERE=""
[ "${1:-}" = "--here" ] && HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

[ "$(uname -s)" = "Darwin" ] || fail "this installer is for macOS (Windows: README, \"Download the app\")."
major="$(sw_vers -productVersion | cut -d. -f1)"
[ "$major" -ge 13 ] || fail "Podcaster needs macOS 13 (Ventura) or later; this Mac has $(sw_vers -productVersion)."
case "$(uname -m)" in arm64) ARCH=osx-arm64 ;; x86_64) ARCH=osx-64 ;; *) fail "unknown processor $(uname -m)" ;; esac

export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
if [ -z "${PODCASTER_IGNORE_HOMEBREW:-}" ]; then
  for d in /opt/homebrew/bin /usr/local/bin; do [ -d "$d" ] && PATH="$PATH:$d"; done
else   # a Mac without Homebrew, for testing: drop its folders
  PATH="$(printf '%s' "$PATH" | tr ':' '\n' | grep -v -e '^/opt/homebrew' -e '^/usr/local/bin' | paste -sd: -)"
fi
TMP="$(mktemp -d -t podcaster-install)"
trap 'rm -rf "$TMP"' EXIT
mkdir -p "$BASE"

echo "Podcaster for Mac: install or update. It takes a few minutes the first time; nothing needs an administrator."

# ---- 1. uv
if command -v uv >/dev/null 2>&1; then
  say "uv: already here ($(uv --version))"
else
  say "Installing uv $UV_VERSION (runs Podcaster's tools)"
  curl -LsSf "https://astral.sh/uv/$UV_VERSION/install.sh" | env UV_NO_MODIFY_PATH=1 INSTALLER_NO_MODIFY_PATH=1 sh >/dev/null \
    || fail "uv's installer failed (is the internet on?)"
  command -v uv >/dev/null 2>&1 || fail "uv was installed but isn't found in ~/.local/bin"
fi

# ---- 2. Podcaster itself
if [ -n "$HERE" ]; then
  CODE="$HERE"
  say "Podcaster: this copy, $CODE"
else
  CODE="$BASE/podcaster"
  if pgrep -f "Podcaster.app/Contents/MacOS/applet" >/dev/null 2>&1; then
    say "Closing Podcaster for the update"
    osascript -e 'tell application id "org.podcaster.mac" to quit' >/dev/null 2>&1 || true
    sleep 3
  fi
  say "Downloading Podcaster ($REF)"
  url="${PODCASTER_ARCHIVE:-$GITHUB/archive/refs/heads/$REF.tar.gz}"
  mkdir -p "$TMP/src"
  curl -fsSL "$url" | tar -xz -C "$TMP/src" || fail "could not download $url"
  new="$(find "$TMP/src" -mindepth 1 -maxdepth 1 -type d | head -n 1)"
  [ -f "$new/app/main.py" ] || fail "the download has no app/main.py"
  rm -rf "$CODE.old"
  [ -d "$CODE" ] && mv "$CODE" "$CODE.old"
  mv "$new" "$CODE"
  rm -rf "$CODE.old"
  note "in $CODE"
fi

# ---- 3. Tesseract (English and Hebrew), for scanned PDFs
[ -x "$TESS_DIR/bin/tesseract" ] && PATH="$TESS_DIR/bin:$PATH"
if command -v tesseract >/dev/null 2>&1; then
  say "Tesseract: already here ($(command -v tesseract))"
else
  say "Installing Tesseract (reads scanned PDFs) from conda-forge"
  mm="https://github.com/mamba-org/micromamba-releases/releases/latest/download/micromamba-$ARCH"
  curl -fsSL "$mm" -o "$TMP/micromamba" || fail "could not download micromamba"
  want="$(curl -fsSL "$mm.sha256" | awk '{print $1}')"
  got="$(shasum -a 256 "$TMP/micromamba" | awk '{print $1}')"
  [ -n "$want" ] && [ "$want" = "$got" ] || fail "micromamba's SHA-256 doesn't match the published one"
  chmod +x "$TMP/micromamba"
  # straight into its own folder: conda's Tesseract keeps the folder it was installed in, so it can't be moved afterwards
  rm -rf "$TESS_DIR"
  "$TMP/micromamba" create --yes --quiet --root-prefix "$TMP/mamba" --prefix "$TESS_DIR" \
    --override-channels --channel conda-forge "tesseract>=5.3,<6" >/dev/null || { rm -rf "$TESS_DIR"; fail "Tesseract's install failed"; }
  # only what Podcaster reads (English, Hebrew, and orientation): conda-forge ships every language, about 340 MB
  find "$TESS_DIR/share/tessdata" -maxdepth 1 -name '*.traineddata' ! -name eng.traineddata ! -name heb.traineddata \
    ! -name osd.traineddata -delete
  rm -rf "$TESS_DIR/include"
  PATH="$PATH:$TESS_DIR/bin"
  note "in $TESS_DIR"
fi
# our own copy: its language folder by name (as app/launchers/Podcaster.command does)
[ "$(command -v tesseract)" = "$TESS_DIR/bin/tesseract" ] && export TESSDATA_PREFIX="$TESS_DIR/share/tessdata"
langs="$(tesseract --list-langs 2>&1 || true)"
if ! printf '%s\n' "$langs" | grep -qx heb; then
  tessdata="$(printf '%s\n' "$langs" | sed -n 's/^List of available languages in "\(.*\)".*/\1/p' | head -n 1)"
  tessdata="${tessdata%/}"
  if [ -n "$tessdata" ] && [ -w "$tessdata" ]; then
    say "Adding Tesseract's Hebrew model"
    curl -fsSL "$HEB_URL" -o "$tessdata/heb.traineddata" || note "could not download it: Hebrew scans won't be read"
  else
    note "Tesseract's language folder isn't writable ($tessdata): Hebrew scans won't be read"
  fi
fi

# ---- 4. The app, the self-check, and open it
say "Making Podcaster.app in $APPS"
(cd "$CODE" && uv run --no-project --quiet python app/make_mac_app.py --dest "$APPS") || fail "could not make the app"

say "Self-check (the first time it also fetches the tools' packages, about a minute)"
if "$CODE/app/launchers/Podcaster.command" --doctor; then
  note "all fine"
else
  note "something failed (above). Podcaster may still work: the self-check is in its Settings too."
fi

say "Done. Podcaster is in your Applications folder (Launchpad, Spotlight, or keep it in the Dock)."
note "It opens in your web browser. To update later, paste the same line in Terminal again."
[ -z "${PODCASTER_NO_OPEN:-}" ] && open "$APPS/Podcaster.app"
exit 0
