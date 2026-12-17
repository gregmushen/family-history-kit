#!/usr/bin/env bash
# Install Family History Kit: run `bash ./install.sh` from the kit folder.
#
#   1. checks for Python 3.9+ (built into macOS once the developer tools are installed)
#   2. puts the `fhk` command on your PATH (a link in ~/.local/bin)
#   3. builds the FamilySearch exporter; if Go is not installed, downloads the
#      official Go release from go.dev into this folder (.tools/), checks it
#      against go.dev's published checksum, and uses it only for this kit
#
#   4. adds a small Claude Code skill (~/.claude/skills/family-history-kit) so an
#      assistant started in any folder knows the kit exists
#
# Nothing is installed system-wide and nothing needs sudo. To uninstall: delete
# this folder, ~/.local/bin/fhk and ~/.claude/skills/family-history-kit.
set -euo pipefail

KIT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN_DIR="$HOME/.local/bin"
say() { printf '  %s\n' "$*"; }
step() { printf '\n== %s\n' "$*"; }

# --- 1. Python -------------------------------------------------------------
step "Python"
PY=""
for c in python3.13 python3.12 python3.11 python3.10 python3; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(sys.version_info < (3, 9))' 2>/dev/null; then
    PY="$(command -v "$c")"; break
  fi
done
if [ -z "$PY" ]; then
  if [ "$(uname)" = "Darwin" ]; then
    say "Python is not installed yet. A window will open to install Apple's developer tools;"
    say "click Install, wait for it to finish, then run: bash ./install.sh"
    xcode-select --install 2>/dev/null || true
  else
    say "Please install Python 3.9 or newer (e.g. sudo apt install python3), then run: bash ./install.sh"
  fi
  exit 1
fi
say "using $("$PY" --version 2>&1) at $PY"
command -v openssl >/dev/null 2>&1 || say "note: openssl not found; fhk login will need --paste"

# --- 2. fhk on the PATH -----------------------------------------------------
step "The fhk command"
mkdir -p "$BIN_DIR"
ln -sf "$KIT/fhk" "$BIN_DIR/fhk"
chmod +x "$KIT/fhk"
say "linked $BIN_DIR/fhk -> $KIT/fhk"
case ":$PATH:" in
  *":$BIN_DIR:"*) say "$BIN_DIR is already on your PATH" ;;
  *)
    case "${SHELL##*/}" in
      zsh) RC="$HOME/.zshrc" ;;
      bash) if [ "$(uname)" = "Darwin" ]; then RC="$HOME/.bash_profile"; else RC="$HOME/.bashrc"; fi ;;
      *) RC="$HOME/.profile" ;;
    esac
    if ! grep -qsE '(family-history-kit|familyhistory-kit): fhk' "$RC"; then
      printf '\n# family-history-kit: fhk\nexport PATH="$HOME/.local/bin:$PATH"\n' >> "$RC"
      say "added $BIN_DIR to your PATH in $RC"
    fi
    NEW_TERMINAL=1
    ;;
esac

# --- 3. The FamilySearch exporter --------------------------------------------
step "The FamilySearch exporter"
GO=""
if command -v go >/dev/null 2>&1; then
  GO="$(command -v go)"
elif [ -x "$KIT/.tools/go/bin/go" ]; then
  GO="$KIT/.tools/go/bin/go"
else
  say "Go (the language the exporter is written in) is not installed; fetching the official"
  say "release from go.dev into $KIT/.tools (about 70 MB, used only by this kit)."
  read -r GO_URL GO_SHA <<<"$("$PY" - <<'PYEOF'
import json, platform, urllib.request
osname = {"Darwin": "darwin", "Linux": "linux"}[platform.system()]
arch = {"x86_64": "amd64", "amd64": "amd64", "arm64": "arm64", "aarch64": "arm64"}[platform.machine().lower()]
rel = json.load(urllib.request.urlopen("https://go.dev/dl/?mode=json", timeout=30))
stable = next(r for r in rel if r["stable"])
f = next(f for f in stable["files"] if f["os"] == osname and f["arch"] == arch and f["kind"] == "archive")
print("https://go.dev/dl/" + f["filename"], f["sha256"])
PYEOF
)"
  if [ "${FHK_INSTALL_DRY_RUN:-}" = "1" ]; then
    say "dry run: would download $GO_URL (sha256 $GO_SHA)"; exit 0
  fi
  TMP="$(mktemp -d)"
  curl -fL --progress-bar "$GO_URL" -o "$TMP/go.tgz"
  GOT="$(shasum -a 256 "$TMP/go.tgz" 2>/dev/null || sha256sum "$TMP/go.tgz")"
  if [ "${GOT%% *}" != "$GO_SHA" ]; then
    rm -rf "$TMP"; say "the download did not match go.dev's checksum; stopping."; exit 1
  fi
  mkdir -p "$KIT/.tools"
  tar -C "$KIT/.tools" -xzf "$TMP/go.tgz"
  rm -rf "$TMP"
  GO="$KIT/.tools/go/bin/go"
  say "Go ready: $("$GO" version)"
fi
say "building (the first time also fetches the exporter's libraries; a minute or two)"
mkdir -p "$KIT/bin"
(cd "$KIT/cli" && GOTOOLCHAIN="${GOTOOLCHAIN:-auto}" "$GO" build -o "$KIT/bin/familysearch-pp-cli" ./cmd/familysearch-pp-cli)
say "built $KIT/bin/familysearch-pp-cli"

# --- 4. Teach AI assistants about the kit ------------------------------------
step "AI assistant"
# A Claude Code skill loads in every folder, so "help me make my family history
# site" works wherever the user starts Claude, not only inside the kit.
SKILL_DIR="$HOME/.claude/skills/family-history-kit"
# An earlier version installed it under another name; keep only one copy.
OLD_SKILL="$HOME/.claude/skills/familyhistory-kit/SKILL.md"
if [ -f "$OLD_SKILL" ] && grep -q "fhk" "$OLD_SKILL"; then rm -rf "$(dirname "$OLD_SKILL")"; fi
mkdir -p "$SKILL_DIR"
sed "s|{{KIT}}|$KIT|g" "$KIT/kit/template/skill/SKILL.md" > "$SKILL_DIR/SKILL.md"
say "Claude Code will now recognise family history requests in any folder"
say "($SKILL_DIR)"

# --- Done ------------------------------------------------------------------
step "Done"
if [ -n "${NEW_TERMINAL:-}" ]; then
  say "Open a new terminal window (so it picks up the PATH change), then:"
else
  say "Next:"
fi
cat <<'EOF'

    fhk init         # asks for the family name and where to keep it
    cd ~/smith-family-history
    fhk login        # uses your FamilySearch sign-in from your browser
    fhk sync         # downloads your tree and builds the site
    fhk serve        # look at it: http://localhost:8000

  Or start Claude Code in any folder (type: claude) and say:
  "help me make my family history site"
  Just curious? `make sample` in the kit folder builds a demo from an invented family.
EOF
