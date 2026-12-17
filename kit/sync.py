"""fhk sync: bring the project up to date with FamilySearch in one command.

    export the tree (resumes; picks up changes) -> fetch places and sources ->
    research tables -> build the site

Safe to stop with Ctrl-C and run again: every step resumes or is idempotent.
"""
import os
import re
import shutil
import subprocess
import sys

from . import build, research
from .config import load as load_config
from .login import FHK


def _fs(args, label):
    print(f"\n  == {label} ==", flush=True)
    tail = []
    p = subprocess.Popen([FHK, "fs", *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    for line in p.stdout:
        sys.stdout.write("  " + line)
        sys.stdout.flush()
        tail = (tail + [line])[-40:]
    p.wait()
    if p.returncode:
        text = "".join(tail)
        if "401" in text or "Unauthorized" in text:
            raise SystemExit("\n  FamilySearch ended the session. Sign in at familysearch.org if asked, run "
                             "`fhk login`, then `fhk sync` again: it carries on where it stopped.")
        if "429" in text:
            raise SystemExit("\n  FamilySearch asked us to slow down. Wait a while, then run "
                             "`fhk sync --gentle`: it carries on where it stopped.")
        raise SystemExit(f"\n  {label} stopped (exit {p.returncode}). Run `fhk sync` again to resume; "
                         "if it keeps failing, run `fhk fs doctor`.")


def _set_root(cfg, pid):
    """Starting from someone else makes them the site's subject: say so in family.toml,
    because the walk anchors on their couple and generation 0 is then two people."""
    path = os.path.join(cfg.project, "family.toml")
    text = open(path, encoding="utf-8").read()
    new = re.sub(r'(?m)^root = "[^"]*"', f'root = "{pid}"', text, count=1)
    if new != text:
        open(path, "w", encoding="utf-8").write(new)
        print(f"  family.toml: [tree] root = \"{pid}\" (the person the site is about)")


def _stay_awake():
    """On a Mac, stop idle sleep for as long as this process runs (a first sync takes hours)."""
    if sys.platform == "darwin" and shutil.which("caffeinate"):
        subprocess.Popen(["caffeinate", "-i", "-w", str(os.getpid())],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def run(a):
    cfg = load_config()
    _stay_awake()
    data = os.path.dirname(cfg.db_path)
    if not os.path.exists(os.path.join(data, "credentials.toml")):
        print("  not signed in yet. Run `fhk login` first.")
        return 1

    export = ["tree", "export", "--deep"]
    if a.start:
        export += ["--from", a.start]
        _set_root(cfg, a.start)
    if a.max_requests:
        export += ["--max-requests", str(a.max_requests)]
    _fs(export, "1/3 · walking the tree (resumes if interrupted)")

    hydrate = ["tree", "hydrate"] + (["--all"] if a.all else ["--max-generations", str(a.generations)])
    if a.gentle:
        hydrate += ["--delay", "3"]
    _fs(hydrate, "2/3 · fetching places, dates and sources"
                 + ("" if a.all else f" (nearest {a.generations} generations; --all for everyone)"))

    print("\n  == 3/3 · building the site ==", flush=True)
    research.init()
    try:
        rc = build.run()
    except SystemExit as e:
        print(f"  the build stopped: {e.code}")
        print("  The tree is downloaded; fix the above (usually in family.toml), then run `fhk build`.")
        return 1
    if rc:
        return rc
    print("\n  done. `fhk serve` to look at it; `fhk status` for the next step.")
    return 0
