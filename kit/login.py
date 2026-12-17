"""fhk login: sign this project in to FamilySearch.

FamilySearch issues no API keys to individuals; the exporter uses the same
session token the website uses in your browser (the `fssessionid` cookie,
sent by the site as `Authorization: Bearer p0-...`). This finds that token
for you:

1. In your browsers' cookie stores: Chrome, Brave, Edge, Arc, Chromium,
   Vivaldi and Firefox. On a Mac, Chromium browsers keep cookies encrypted
   with a key in the login Keychain, so macOS asks whether to allow access:
   click "Allow" (or "Always Allow").
2. Failing that, from the clipboard, after you copy it from the browser's
   developer tools (`fhk login --paste`).

Each candidate is tried against FamilySearch before anything is saved, and
the token is never printed. It is stored in this project's data/ folder.
"""
import glob
import hashlib
import os
import platform
import shutil
import sqlite3
import subprocess
import sys
import tempfile

from .config import KIT, load as load_config

FHK = os.path.join(os.path.dirname(KIT), "fhk")
MAC = platform.system() == "Darwin"
HOME = os.path.expanduser("~")

# name, macOS profile root, macOS Keychain service, Linux profile root
CHROMIUM = [
    ("Chrome", "Google/Chrome", "Chrome Safe Storage", ".config/google-chrome"),
    ("Brave", "BraveSoftware/Brave-Browser", "Brave Safe Storage", ".config/BraveSoftware/Brave-Browser"),
    ("Edge", "Microsoft Edge", "Microsoft Edge Safe Storage", ".config/microsoft-edge"),
    ("Arc", "Arc/User Data", "Arc Safe Storage", None),
    ("Chromium", "Chromium", "Chromium Safe Storage", ".config/chromium"),
    ("Vivaldi", "Vivaldi", "Vivaldi Safe Storage", ".config/vivaldi"),
]

DEVTOOLS_STEPS = """\
  To copy the token by hand:
    1. In your browser, sign in at familysearch.org and open your tree.
    2. Open developer tools: Cmd+Option+I on a Mac, F12 elsewhere.
    3. Go to Application (Storage in Firefox) > Cookies > https://www.familysearch.org
    4. Click the row named fssessionid and copy its Value (it starts with p0-).
       (Or: Network tab, reload, click a request to /platform/, and copy the
       Authorization header; the word "Bearer" is fine, it is removed.)
    5. Run:  fhk login --paste
"""


def _copy_db(path):
    """Copy a cookie database (and its WAL) so a running browser's lock does not matter."""
    tmp = tempfile.mkdtemp(prefix="fhk-")
    dst = os.path.join(tmp, "cookies.db")
    shutil.copy2(path, dst)
    for ext in ("-wal", "-journal"):
        if os.path.exists(path + ext):
            shutil.copy2(path + ext, dst + ext)
    return tmp, dst


def _query(path, sql):
    tmp, dst = _copy_db(path)
    try:
        con = sqlite3.connect(dst)
        try:
            return con.execute(sql).fetchall(), _meta_version(con)
        finally:
            con.close()
    except sqlite3.Error:
        return [], 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _meta_version(con):
    try:
        return int(con.execute("SELECT value FROM meta WHERE key='version'").fetchone()[0])
    except (sqlite3.Error, TypeError, ValueError):
        return 0


def _aes_cbc_decrypt(key, data):
    """AES-128-CBC with Chromium's fixed IV, via the system openssl (no Python dependency)."""
    r = subprocess.run(["openssl", "enc", "-d", "-aes-128-cbc", "-K", key.hex(), "-iv", "20" * 16],
                       input=data, capture_output=True)
    return r.stdout if r.returncode == 0 else None


def chromium_decrypt(encrypted, password, iterations, meta_version):
    """Decrypt a Chromium 'v10' cookie value. Newer databases (meta version 24+)
    prefix the plaintext with a 32-byte hash of the cookie's domain."""
    if not encrypted.startswith(b"v10"):
        return None
    key = hashlib.pbkdf2_hmac("sha1", password, b"saltysalt", iterations, 16)
    plain = _aes_cbc_decrypt(key, encrypted[3:])
    if plain is None:
        return None
    if meta_version >= 24:
        plain = plain[32:]
    try:
        return plain.decode("utf-8")
    except UnicodeDecodeError:
        return None


def _keychain_password(service):
    r = subprocess.run(["security", "find-generic-password", "-w", "-s", service],
                       capture_output=True, text=True)
    return r.stdout.strip().encode() if r.returncode == 0 and r.stdout.strip() else None


def chromium_candidates(only=None):
    for name, mac_root, service, linux_root in CHROMIUM:
        if only and only.lower() != name.lower():
            continue
        root = (os.path.join(HOME, "Library/Application Support", mac_root) if MAC
                else os.path.join(HOME, linux_root) if linux_root else None)
        if not root or not os.path.isdir(root):
            continue
        dbs = [p for pat in ("*/Cookies", "*/Network/Cookies") for p in glob.glob(os.path.join(root, pat))]
        rows = []
        for db in dbs:
            found, version = _query(db, "SELECT encrypted_value, value, last_access_utc FROM cookies "
                                        "WHERE name='fssessionid' AND host_key LIKE '%familysearch.org'")
            rows += [(enc, val, last, version, db) for enc, val, last in found]
        if not rows:
            continue
        password = iterations = None
        for enc, val, last, version, db in sorted(rows, key=lambda r: -(r[2] or 0)):
            if val:
                yield f"{name} ({_profile(db)})", val
                continue
            if password is None:
                if MAC:
                    print(f"  {name} has a FamilySearch session. macOS will ask to let fhk read "
                          f"\"{service}\": click Allow.")
                    password, iterations = _keychain_password(service), 1003
                else:
                    password, iterations = b"peanuts", 1
                if not password:
                    print(f"  {name}: access to the Keychain was not allowed; skipping.")
                    break
            token = chromium_decrypt(bytes(enc), password, iterations, version)
            if token:
                yield f"{name} ({_profile(db)})", token


def firefox_candidates(only=None):
    if only and only.lower() != "firefox":
        return
    root = os.path.join(HOME, "Library/Application Support/Firefox/Profiles") if MAC \
        else os.path.join(HOME, ".mozilla/firefox")
    for db in glob.glob(os.path.join(root, "*", "cookies.sqlite")):
        rows, _ = _query(db, "SELECT value, lastAccessed FROM moz_cookies "
                             "WHERE name='fssessionid' AND host LIKE '%familysearch.org' "
                             "ORDER BY lastAccessed DESC")
        for value, _last in rows:
            yield f"Firefox ({os.path.basename(os.path.dirname(db))})", value


def _profile(db):
    parts = db.split(os.sep)
    return parts[-3] if parts[-2] == "Network" else parts[-2]


def clean(text):
    """Accept a bare token, a 'Bearer …' header value, or an 'Authorization: Bearer …' line."""
    t = (text or "").strip()
    for prefix in ("authorization:", "bearer"):
        if t.lower().startswith(prefix):
            t = t[len(prefix):].strip()
    return "".join(t.split()).strip("\"'")


def looks_like_token(t):
    return t.startswith("p0-") and 15 <= len(t) <= 200


def clipboard():
    for cmd in (["pbpaste"], ["wl-paste", "-n"], ["xclip", "-o", "-selection", "clipboard"],
                ["xsel", "-ob"], ["powershell.exe", "-NoProfile", "-Command", "Get-Clipboard"]):
        if shutil.which(cmd[0]):
            r = subprocess.run(cmd, capture_output=True, text=True)
            if r.returncode == 0:
                return r.stdout
    return None


def clear_clipboard():
    if shutil.which("pbcopy"):
        subprocess.run(["pbcopy"], input="", text=True)


def works(token):
    """Ask FamilySearch who this token belongs to, through the exporter."""
    env = dict(os.environ, FAMILYSEARCH_TOKEN=token, FHK_USE_ENV_TOKEN="1")
    r = subprocess.run([FHK, "fs", "users"], env=env, capture_output=True, text=True)
    return r.returncode == 0


def save(token):
    env = {k: v for k, v in os.environ.items() if k != "FAMILYSEARCH_TOKEN"}
    r = subprocess.run([FHK, "fs", "auth", "set-token", token], env=env, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit("  could not save the token:\n" + r.stderr.replace(token, "<token>"))


def run(a):
    cfg = load_config()
    print(f"  signing in {os.path.basename(cfg.project)} to FamilySearch")
    tried = 0
    if not a.paste:
        sources = [chromium_candidates(a.browser), firefox_candidates(a.browser)]
        seen = set()
        for gen in sources:
            for where, token in gen:
                token = clean(token)
                if token in seen or not looks_like_token(token):
                    continue
                seen.add(token)
                tried += 1
                if works(token):
                    save(token)
                    return _done(f"using your FamilySearch session from {where}")
                print(f"  {where}: that session has expired")
        if tried:
            print("  Found FamilySearch sessions, but none still works. Open familysearch.org in your "
                  "browser, sign in again, then run fhk login again.")
        else:
            print("  No signed-in FamilySearch session found in Chrome, Brave, Edge, Arc, Chromium, "
                  "Vivaldi or Firefox.")
            print("  Sign in at https://www.familysearch.org in one of them and run fhk login again.")
        print("  (Safari keeps its cookies where other programs cannot read them.)\n")
        print(DEVTOOLS_STEPS)
        if not sys.stdin.isatty():
            return 1
        try:
            input("  Or copy the token now and press Enter here (Ctrl-C to stop) ")
        except (KeyboardInterrupt, EOFError):
            print()
            return 1

    token = clean(clipboard())
    if not looks_like_token(token):
        print("  The clipboard does not hold a FamilySearch token (it should start with p0-).\n")
        print(DEVTOOLS_STEPS)
        return 1
    if not works(token):
        print("  FamilySearch did not accept that token: the session may have ended. Reload "
              "familysearch.org, sign in if asked, and copy it again.")
        return 1
    save(token)
    clear_clipboard()
    return _done("from the clipboard (now cleared)")


def _done(how):
    print(f"  signed in, {how}.")
    print("  The token is saved in data/, never in the site. FamilySearch ends sessions after a few")
    print("  hours idle; when a command says 401, sign in on the website and run fhk login again.")
    if os.environ.get("FAMILYSEARCH_TOKEN"):
        print("  note: FAMILYSEARCH_TOKEN is also set in your shell (probably your shell profile); fhk")
        print("  ignores it in favour of this project's token. You can remove that line.")
    print("  next: fhk sync")
    return 0
