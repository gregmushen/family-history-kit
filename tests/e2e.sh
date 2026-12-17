#!/usr/bin/env bash
# Family History Kit: end-to-end test.
#
#   bash tests/e2e.sh            everything that needs no FamilySearch account (a few minutes)
#   bash tests/e2e.sh --live     also sign in with your browser and talk to FamilySearch
#                                (a macOS Keychain prompt appears: click Allow)
#   bash tests/e2e.sh --full     also test installing on a machine without Go
#                                (downloads the official Go release, about 70 MB)
#
# It works on a copy of the kit in a temporary folder, with a temporary home
# folder, so your real shell profile, ~/.local/bin, Claude skills and projects
# are never touched. Go builds reuse your normal Go caches. The --live test
# keeps its sign-in token in the temporary project and deletes it at the end.
set -uo pipefail

LIVE=0; FULL=0; KEEP=0
for a in "$@"; do
  case "$a" in
    --live) LIVE=1 ;;
    --full) FULL=1 ;;
    --keep) KEEP=1 ;;
    -h|--help) sed -n '2,13p' "$0"; exit 0 ;;
    *) echo "unknown option: $a" >&2; exit 2 ;;
  esac
done

SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TMP="$(cd "$(mktemp -d "${TMPDIR:-/tmp}/fhk-e2e.XXXXXX")" && pwd -P)"
KIT="$TMP/kit"
SANDBOX="$TMP/home"
LOG="$TMP/log"
mkdir -p "$SANDBOX" "$LOG"

# Real Go caches, shared with every other build (never a fresh per-run cache).
if command -v go >/dev/null 2>&1; then
  export GOCACHE="$(go env GOCACHE)" GOMODCACHE="$(go env GOMODCACHE)" GOPATH="$(go env GOPATH)"
  GODIR="$(dirname "$(command -v go)")"
else
  GODIR=""
fi
REAL_HOME="$HOME"

PASS=0; FAIL=0; SKIP=0; FAILED=()
green() { printf '\033[32m%s\033[0m' "$*"; }
red() { printf '\033[31m%s\033[0m' "$*"; }
section() { printf '\n\033[1m== %s\033[0m\n' "$*"; }
ok() { PASS=$((PASS + 1)); printf '  %s %s\n' "$(green PASS)" "$1"; }
bad() {
  FAIL=$((FAIL + 1)); FAILED+=("$1"); printf '  %s %s\n' "$(red FAIL)" "$1"
  [ -n "${2:-}" ] && [ -f "$2" ] && tail -15 "$2" | sed 's/^/         | /'
}
skip() { SKIP=$((SKIP + 1)); printf '  skip %s\n' "$1"; }

# check "name" command...    passes when the command succeeds
check() {
  local name="$1"; shift
  local out="$LOG/$(echo "$name" | tr -c 'a-zA-Z0-9' '_').log"
  if "$@" >"$out" 2>&1; then ok "$name"; else bad "$name" "$out"; fi
}
# expect "name" "text" command...    passes when output contains text (exit code ignored)
expect() {
  local name="$1" text="$2"; shift 2
  local out="$LOG/$(echo "$name" | tr -c 'a-zA-Z0-9' '_').log"
  "$@" >"$out" 2>&1
  if grep -qF -- "$text" "$out"; then ok "$name"; else bad "$name (expected: $text)" "$out"; fi
}
# fails "name" command...    passes when the command fails
fails() {
  local name="$1"; shift
  local out="$LOG/$(echo "$name" | tr -c 'a-zA-Z0-9' '_').log"
  if "$@" >"$out" 2>&1; then bad "$name (should have failed)" "$out"; else ok "$name"; fi
}

cleanup() {
  [ -n "${SERVE_PID:-}" ] && kill "$SERVE_PID" 2>/dev/null
  rm -rf "$TMP/live" 2>/dev/null   # never leave a sign-in token behind
  if [ "$KEEP" = 1 ]; then echo "kept $TMP"; else chmod -R u+w "$TMP" 2>/dev/null; rm -rf "$TMP"; fi
}
trap cleanup EXIT

# Run the kit's own fhk as a user would after installing: sandboxed home, minimal PATH.
sandbox() {
  env -i HOME="$SANDBOX" SHELL=/bin/zsh USER="${USER:-user}" TERM=dumb LANG=en_US.UTF-8 \
    PATH="$SANDBOX/.local/bin:${GODIR:+$GODIR:}/usr/bin:/bin:/usr/sbin:/sbin" \
    ${GOCACHE:+GOCACHE=$GOCACHE GOMODCACHE=$GOMODCACHE GOPATH=$GOPATH} \
    FAMILYSEARCH_TOKEN="${FAKE_ENV_TOKEN:-}" "$@"
}

# The same, as a person who has not installed anything yet: ~/.local/bin not on PATH.
sandbox_fresh() {
  env -i HOME="$SANDBOX" SHELL=/bin/zsh USER="${USER:-user}" TERM=dumb LANG=en_US.UTF-8 \
    PATH="${GODIR:+$GODIR:}/usr/bin:/bin:/usr/sbin:/sbin" \
    ${GOCACHE:+GOCACHE=$GOCACHE GOMODCACHE=$GOMODCACHE GOPATH=$GOPATH} "$@"
}

echo "Family History Kit end-to-end test"
echo "  kit under test  $SRC"
echo "  working in      $TMP"

# ---------------------------------------------------------------------------
section "1. The repository"
(cd "$SRC" && git ls-files -z | tar --null -T - -cf -) | (mkdir -p "$KIT" && cd "$KIT" && tar -xf -)
check "kit copied from the working tree" test -x "$KIT/fhk" -a -f "$KIT/install.sh"
check "shell scripts parse" bash -n "$KIT/fhk" "$KIT/install.sh" "$KIT/tests/e2e.sh"
check "Python compiles (3.9 syntax)" /usr/bin/python3 -m compileall -q "$KIT/kit" "$KIT/tests"
check "JSON files parse" python3 -c '
import json, sys
for f in sys.argv[1:]: json.load(open(f))' "$KIT/.claude/settings.json" "$KIT/kit/template/claude-settings.json"
check "TOML defaults parse" python3 -c '
import sys; sys.path.insert(0, sys.argv[1])
from kit.config import tomllib; tomllib.load(open(sys.argv[1] + "/kit/defaults.toml", "rb"))' "$KIT"
check "relative links in docs point at real files" python3 - "$KIT" <<'PY'
import os, re, sys
root = sys.argv[1]; bad = []
for dirpath, _, files in os.walk(root):
    if "/cli" in dirpath or "/.git" in dirpath:
        continue
    for f in files:
        if not f.endswith(".md"):
            continue
        p = os.path.join(dirpath, f)
        for link in re.findall(r"\]\(([^)#\s]+)", open(p, encoding="utf-8").read()):
            if "://" in link or link.startswith("mailto:"):
                continue
            if not os.path.exists(os.path.normpath(os.path.join(dirpath, link))):
                bad.append(f"{os.path.relpath(p, root)} -> {link}")
print("\n".join(bad)); sys.exit(1 if bad else 0)
PY
check "no secrets, personal paths or databases tracked" python3 - "$KIT" <<'PY'
import os, re, sys
root = sys.argv[1]; hits = []
pat = re.compile(r"p0-[A-Za-z0-9]{20,}|/Users/[a-z]+/|/home/[a-z]+/|ghp_[A-Za-z0-9]{20}|sk-ant-|AKIA[0-9A-Z]{16}|BEGIN (RSA|OPENSSH) PRIVATE")
for dirpath, _, files in os.walk(root):
    for f in files:
        p = os.path.join(dirpath, f)
        if f.endswith((".db", ".sqlite")) or f == "credentials.toml":
            hits.append(f"tracked data file: {os.path.relpath(p, root)}"); continue
        if p.endswith("tests/e2e.sh"):
            continue
        try:
            text = open(p, encoding="utf-8").read()
        except (UnicodeDecodeError, OSError):
            continue
        for m in pat.finditer(text):
            hits.append(f"{os.path.relpath(p, root)}: {m.group(0)[:30]}")
print("\n".join(hits)); sys.exit(1 if hits else 0)
PY

# ---------------------------------------------------------------------------
section "2. Python test suite on every Python found"
seen=""
for py in /usr/bin/python3 python3.9 python3.10 python3.11 python3.12 python3.13 python3.14 python3; do
  p="$(command -v "$py" 2>/dev/null)" || continue
  v="$("$p" -c 'import sys; print("%d.%d" % sys.version_info[:2])' 2>/dev/null)" || continue
  "$p" -c 'import sys; sys.exit(sys.version_info < (3, 9))' 2>/dev/null || continue
  case " $seen " in *" $v "*) continue ;; esac
  seen="$seen $v"
  check "unit and end-to-end tests on Python $v" bash -c "cd '$KIT' && '$p' -m unittest discover tests 2>&1 | tail -3 | grep -q '^OK'"
done

# ---------------------------------------------------------------------------
section "3. The FamilySearch exporter (Go)"
if [ -n "$GODIR" ]; then
  check "exporter builds" bash -c "cd '$KIT/cli' && GOTOOLCHAIN=auto go build -o '$TMP/fs-cli' ./cmd/familysearch-pp-cli"
  check "exporter's own Go tests pass" bash -c "cd '$KIT/cli' && GOTOOLCHAIN=auto go test ./..."
else
  skip "Go is not installed here (use --full to test the download path)"
fi

# ---------------------------------------------------------------------------
section "4. Installing"
fails "installer is not run from the wrong folder" bash -c "cd '$TMP' && bash ./install.sh"
if [ -n "$GODIR" ]; then
  # A skill left by an older version of the kit, which the installer should replace.
  mkdir -p "$SANDBOX/.claude/skills/familyhistory-kit"
  echo "old skill mentioning fhk" > "$SANDBOX/.claude/skills/familyhistory-kit/SKILL.md"
  check "install.sh completes" sandbox_fresh bash -c "cd '$KIT' && bash ./install.sh"
  check "fhk is linked into ~/.local/bin" test -L "$SANDBOX/.local/bin/fhk"
  check "PATH line added to the shell profile" grep -q 'family-history-kit: fhk' "$SANDBOX/.zshrc"
  check "Claude Code skill installed, pointing at the kit" grep -qF "$KIT/AGENTS.md" "$SANDBOX/.claude/skills/family-history-kit/SKILL.md"
  fails "old skill removed" test -e "$SANDBOX/.claude/skills/familyhistory-kit"
  check "exporter binary built" test -x "$KIT/bin/familysearch-pp-cli"
  check "running install.sh again works" sandbox_fresh bash -c "cd '$KIT' && bash ./install.sh"
  check "and adds no second PATH line" test "$(grep -c 'family-history-kit: fhk' "$SANDBOX/.zshrc")" = 1
else
  skip "installer with Go present (Go not installed)"
fi

if [ "$FULL" = 1 ]; then
  KIT2="$TMP/kit-nogo"; cp -R "$KIT" "$KIT2"; rm -rf "$KIT2/bin" "$KIT2/.tools"
  mkdir -p "$TMP/home2"
  check "install.sh without Go downloads Go, checks it and builds" \
    env -i HOME="$TMP/home2" SHELL=/bin/zsh PATH=/usr/bin:/bin:/usr/sbin:/sbin \
    ${GOCACHE:+GOCACHE=$GOCACHE GOMODCACHE=$GOMODCACHE GOPATH=$GOPATH} \
    bash -c "cd '$KIT2' && bash ./install.sh"
  check "downloaded Go is kept inside the kit" test -x "$KIT2/.tools/go/bin/go"
  check "exporter built with it" test -x "$KIT2/bin/familysearch-pp-cli"
else
  check "installer can find the right Go download (dry run)" \
    env -i HOME="$TMP" SHELL=/bin/zsh PATH=/usr/bin:/bin FHK_INSTALL_DRY_RUN=1 \
    bash -c "cd '$KIT' && bash ./install.sh | grep -q 'would download https://go.dev/dl/go'"
fi

# From here on, fhk is the installed command in the sandbox.
FHK="$SANDBOX/.local/bin/fhk"
[ -x "$FHK" ] || FHK="$KIT/fhk"

# ---------------------------------------------------------------------------
section "5. Starting out"
mkdir -p "$TMP/empty" "$TMP/busy" && touch "$TMP/busy/notes.txt"
expect "status outside a project says so" "not in a project folder" sandbox bash -c "cd '$TMP/busy' && '$FHK' status"
expect "status in an empty folder offers 'fhk init .'" "fhk init ." sandbox bash -c "cd '$TMP/empty' && '$FHK' status"
check "fhk init . makes the empty folder a project" sandbox bash -c "cd '$TMP/empty' && '$FHK' init . --title 'The Smith Family History'"
for f in family.toml AGENTS.md CLAUDE.md .claude/settings.json .gitignore site/index.html site/assets/site.css research; do
  check "new project has $f" test -e "$TMP/empty/$f"
done
check "CLAUDE.md points at AGENTS.md" grep -qx '@AGENTS.md' "$TMP/empty/CLAUDE.md"
check ".gitignore keeps data/ out" grep -qx 'data/' "$TMP/empty/.gitignore"
check "assistant may not read data/" grep -q '"Read(/data/\*\*)"' "$TMP/empty/.claude/settings.json"
expect "title written into the page" "The Smith Family History" cat "$TMP/empty/site/index.html"
fails "init refuses a folder that is already a project" sandbox bash -c "cd '$TMP/empty' && '$FHK' init ."
expect "new project's next step is fhk login" "fhk login" sandbox bash -c "cd '$TMP/empty' && '$FHK' status"
expect "sync refuses before login" "fhk login" sandbox bash -c "cd '$TMP/empty' && '$FHK' sync"
expect "login finds no browser session in an empty home" "fhk login --paste" sandbox bash -c "cd '$TMP/empty' && '$FHK' login </dev/null"

check "interactive fhk init asks for the family name and folder" python3 - "$FHK" "$TMP/asked" "$SANDBOX" "$GODIR" <<'PY'
import os, pty, select, sys, time
fhk, target, home, godir = sys.argv[1:5]
env = {"HOME": home, "PATH": f"{home}/.local/bin:{godir + ':' if godir else ''}/usr/bin:/bin", "TERM": "dumb"}
answers = [b"Jones\n", target.encode() + b"\n"]
pid, fd = pty.fork()
if pid == 0:
    os.execve(fhk, [fhk, "init"], env)
out, deadline = b"", time.time() + 60
while time.time() < deadline:
    r, _, _ = select.select([fd], [], [], 0.5)
    if r:
        try:
            chunk = os.read(fd, 1024)
        except OSError:
            break
        if not chunk:
            break
        out += chunk
        if out.rstrip().endswith((b":", b"]:")) and answers:
            os.write(fd, answers.pop(0))
    elif os.waitpid(pid, os.WNOHANG) != (0, 0):
        break
print(out.decode(errors="replace"))
ok = os.path.exists(os.path.join(target, "family.toml")) and \
     "The Jones Family History" in open(os.path.join(target, "site", "index.html")).read()
sys.exit(0 if ok else 1)
PY

# ---------------------------------------------------------------------------
section "6. A whole project, on the invented sample family"
P="$TMP/sample"
check "make a project" sandbox "$FHK" init "$P" --title "The Lockridge Family History"
check "load the sample tree" python3 "$KIT/tests/sample_tree.py" "$P/data/data.db"
run() { sandbox bash -c "cd '$P' && $*"; }
check "research tables" run "'$FHK' research init"
expect "doctor reads the tree" "ancestors of the root" run "'$FHK' doctor"
expect "build draws the figures" "figures" run "'$FHK' build"
check "build is deterministic (--check right after build)" run "'$FHK' build --check"
expect "check passes" "all checks pass" run "'$FHK' check"
fails "check --strict fails while placeholders remain" run "'$FHK' check --strict"
expect "status: next step is naming the crossings" "prompts/08-crossings.md" run "'$FHK' status"
expect "candidates written" "wrote research/candidates.md" run "'$FHK' candidates"
check "candidates list no living person" bash -c "! grep -qE 'Rowan|Avery|Quinn' '$P/research/candidates.md'"
ANC="$(sqlite3 "$P/data/data.db" "SELECT pid FROM fs_persons WHERE living=0 AND generation=4 LIMIT 1")"
ROOT="$(sqlite3 "$P/data/data.db" "SELECT pid FROM fs_persons WHERE generation=0")"
expect "person dossier for an ancestor" "Line to the present" run "'$FHK' person $ANC"
fails "person dossier refused for a living person" run "'$FHK' person $ROOT"
check "record a source" run "'$FHK' source add --title 'Test Register' --kind archive --reliability primary"
check "record a refuted finding" run "'$FHK' finding add --pid $ANC --claim 'Was a sea captain' --verdict refuted --reasoning 'Inland farmer in every record' --section legends --source test-register:refutes:p.1"
fails "a finding citing an unknown source is refused" run "'$FHK' finding add --claim x --verdict refuted --reasoning y --source nope"
check "rebuild after the finding" run "'$FHK' build"
expect "finding appears on ruled-out.html" "Was a sea captain" cat "$P/site/ruled-out.html"
LIVING="$(sqlite3 "$P/data/data.db" "SELECT name FROM fs_persons WHERE living=1 LIMIT 1")"
cp "$P/site/index.html" "$TMP/index.bak"
sed -i.tmp "s|</main>|<p>$LIVING</p></main>|" "$P/site/index.html" && rm -f "$P/site/index.html.tmp"
expect "a living person's name on the page fails the check" "LIVING PERSON NAMED" run "'$FHK' check"
cp "$TMP/index.bak" "$P/site/index.html"

PORT=$((20000 + RANDOM % 20000))
sandbox bash -c "cd '$P' && exec '$FHK' serve --port $PORT" >"$LOG/serve.log" 2>&1 &
SERVE_PID=$!
for _ in $(seq 1 30); do curl -fs "http://127.0.0.1:$PORT/" >/dev/null 2>&1 && break; sleep 0.3; done
expect "serve: the page loads" "The Lockridge Family History" curl -fs "http://127.0.0.1:$PORT/"
expect "serve: ruled-out page loads" "Ruled out" curl -fs "http://127.0.0.1:$PORT/ruled-out.html"
expect "serve: stylesheet loads" "--color" curl -fs "http://127.0.0.1:$PORT/assets/site.css"
kill "$SERVE_PID" 2>/dev/null; SERVE_PID=""

# ---------------------------------------------------------------------------
section "7. The exporter through fhk (no network)"
if [ -x "$KIT/bin/familysearch-pp-cli" ]; then
  expect "fhk fs runs the exporter" "familysearch-pp-cli" run "'$FHK' fs version"
  expect "fhk fs sql reads the project's database" "Lockridge" run "'$FHK' fs sql \"SELECT name FROM fs_persons WHERE generation=2\""
  expect "fhk fs refuses outside a project" "inside a project folder" sandbox bash -c "cd '$TMP/busy' && '$FHK' fs version"
  run "'$FHK' fs auth set-token p0-FAKE-SAVED-TOKEN-for-e2e" >/dev/null 2>&1
  FAKE_ENV_TOKEN=p0-FAKE-ENV-TOKEN expect "a leftover FAMILYSEARCH_TOKEN is ignored for the project's own" \
    "ignoring FAMILYSEARCH_TOKEN" run "'$FHK' fs doctor"
  FAKE_ENV_TOKEN=p0-FAKE-ENV-TOKEN check "doctor then reports the saved credentials" \
    bash -c "cd '$P' && env -i HOME='$SANDBOX' PATH=/usr/bin:/bin FAMILYSEARCH_TOKEN=p0-FAKE-ENV-TOKEN '$FHK' fs doctor 2>&1 | grep -q 'credentials_location: .*credentials'"
  rm -f "$P/data/credentials.toml"
else
  skip "exporter not built"
fi

# ---------------------------------------------------------------------------
section "8. FamilySearch, for real (--live)"
if [ "$LIVE" = 1 ]; then
  L="$TMP/live"
  echo "  Sign in at familysearch.org in your browser first. macOS may ask to let fhk read"
  echo "  your browser's Safe Storage key: click Allow."
  env HOME="$REAL_HOME" "$FHK" init "$L" --title "Live Test" >/dev/null 2>&1
  if (cd "$L" && env -u FAMILYSEARCH_TOKEN HOME="$REAL_HOME" "$FHK" login </dev/null); then
    ok "fhk login found your browser session and FamilySearch accepted it"
    check "the token was saved in the project only" test -f "$L/data/credentials.toml"
    check "signed-in request works" bash -c "cd '$L' && '$FHK' fs users >/dev/null"
    expect "a capped sync walks, fetches and builds" "done." bash -c "cd '$L' && '$FHK' sync --max-requests 3 --generations 1"
    expect "status after sync" "tree exported" bash -c "cd '$L' && '$FHK' status"
  else
    bad "fhk login (were you signed in at familysearch.org? did you click Allow?)"
  fi
  rm -rf "$L"
  check "the test's token copy is deleted" test ! -e "$L"
else
  skip "live FamilySearch tests (run with --live)"
fi

# ---------------------------------------------------------------------------
printf '\n\033[1m%s passed, %s failed, %s skipped\033[0m\n' "$PASS" "$FAIL" "$SKIP"
if [ "$FAIL" -gt 0 ]; then
  printf '  %s\n' "${FAILED[@]}"
  echo "  (logs: run again with --keep to keep $TMP)"
  exit 1
fi
