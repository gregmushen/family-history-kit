"""fhk status: where a project stands, and the one thing to do next.

Meant for people and for AI agents alike: an agent runs it at the start of a
session and after each step, and follows the `next` line. Each stage is a
condition on files the kit already writes, so there is no state to drift.
"""
import contextlib
import io
import os
import re
import sqlite3

from . import build, checks
from .config import ConfigError, load as load_config
from .tree import connect

DONE, TODO, INFO = "  ok  ", "  ->  ", "      "


def _count(con, sql):
    if con is None:
        return None
    try:
        return con.execute(sql).fetchone()[0]
    except sqlite3.Error:
        return None


def _quiet(fn, *args, **kw):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        try:
            rc = fn(*args, **kw)
        except SystemExit as e:
            rc = e.code if isinstance(e.code, int) else 1
    return rc or 0, buf.getvalue()


def stages(cfg):
    """Yield (done, label, next_step, detail) in workflow order."""
    data = os.path.dirname(cfg.db_path)
    creds = os.path.exists(os.path.join(data, "credentials.toml"))
    has_db = os.path.exists(cfg.db_path)
    con = connect(cfg.db_path) if has_db else None

    people = _count(con, "SELECT count(*) FROM fs_persons") if con else None
    yield (creds or bool(people), "signed in to FamilySearch",
           "sign in at familysearch.org in your browser, then: fhk login", "")

    pending = _count(con, "SELECT count(*) FROM fs_walk_state WHERE status='pending'") if con else None
    if not people:
        yield False, "tree exported", "fhk sync", ""
    else:
        yield (not pending, "tree exported",
               "fhk sync   (resumes; the last walk stopped part-way)",
               f"{people:,} people stored" + (f", {pending:,} still pending" if pending else ""))

    total = _count(con, "SELECT count(*) FROM fs_persons WHERE living=0 AND generation>0") or 0
    placed = _count(con, "SELECT count(*) FROM fs_persons WHERE living=0 AND generation>0 AND "
                         "(birth_place IS NOT NULL OR death_place IS NOT NULL)") or 0
    yield (total > 0 and placed >= total * 0.5, "places and sources fetched",
           "fhk sync",
           f"{placed:,} of {total:,} people have a place" if total else "")

    has_findings = _count(con, "SELECT count(*) FROM fs_findings") is not None if con else False
    yield has_findings, "research tables ready", "fhk sync", ""
    if con:
        con.close()

    rc, out = _quiet(_doctor_gaps, cfg)
    yield (rc == 0, "places recognised by family.toml",
           "fhk doctor, then add the places it lists to [[origins]] / [[regions]] in family.toml",
           out.strip())

    rc, out = _quiet(build.run, check=True, start=cfg.project)
    yield rc == 0, "site built from the current data", "fhk build", "" if rc == 0 else out.strip()

    crossings = bool(cfg.data.get("crossings"))
    yield (crossings, "crossings named and dated",
           "follow prompts/08-crossings.md (the build is using estimated crossings until then)", "")

    cand = os.path.join(cfg.project, "research", "candidates.md")
    leads = os.path.join(cfg.project, "research", "leads.md")
    yield (os.path.exists(leads), "story leads chosen",
           "fhk candidates, then follow prompts/01-survey.md" if not os.path.exists(cand)
           else "follow prompts/01-survey.md (research/candidates.md is ready)", "")

    html = open(cfg.page, encoding="utf-8").read() if os.path.exists(cfg.page) else ""
    todo = len(re.findall(r'class="[^"]*\btodo\b[^"]*"', re.sub(r"<!--.*?-->", "", html, flags=re.S)))
    dossiers = len([f for f in os.listdir(os.path.join(cfg.project, "research", "people"))
                    if f.endswith(".md")]) if os.path.isdir(os.path.join(cfg.project, "research", "people")) else 0
    yield (todo == 0, "every placeholder written",
           "research a lead (prompts/02, 03), write it (04), fact-check it (05)",
           f"{todo} placeholder(s) left · {dossiers} person dossier(s) in research/people")

    rc, out = _quiet(checks.run, strict=True, start=cfg.project)
    fails = [l.strip() for l in out.splitlines() if "FAIL" in l]
    yield (rc == 0, "publish check passes (fhk check --strict)",
           "fhk check --strict, and fix what it reports",
           "\n".join(fails[:5]))

    url = cfg["site"].get("url")
    yield (bool(url), "published",
           "publish site/ (docs/publishing.md), set [site] url in family.toml, then fhk verify-deploy",
           url or "")


def _doctor_gaps(cfg):
    """Return 1 when birthplaces or deaths fall outside every rule."""
    from .places import Places
    from .tree import load as load_tree
    if not os.path.exists(cfg.db_path):
        return 1
    t, pl = load_tree(cfg), Places(cfg)
    gaps = 0
    for p in t.ancestor_rows():
        bp, dp = p.get("birth_place"), p.get("death_place")
        if bp and not pl.in_home(bp) and pl.origin_of(bp) == "Elsewhere":
            gaps += 1
        if dp and pl.in_home(dp) and not pl.region_of(dp):
            gaps += 1
    if gaps:
        print(f"{gaps} place(s) fall outside every rule")
    return 1 if gaps > max(5, len(t.ancestors) * 0.01) else 0


def run(_a=None):
    try:
        cfg = load_config()
    except ConfigError:
        print("  not in a project folder.")
        empty = not [f for f in os.listdir(".") if not f.startswith(".")]
        if empty:
            print("  this folder is empty, so it can become the project:")
            print("  next: fhk init . --title \"The … Family History\"")
        else:
            print("  next: fhk init   (asks for the family name and where to keep it), then cd into that folder")
        return 1
    print(f"  project  {cfg.project}")
    if os.environ.get("FAMILYSEARCH_TOKEN"):
        print("  note     FAMILYSEARCH_TOKEN is set in this shell; fhk fs ignores it once the project "
              "has its own saved token")
    nxt = None
    for done, label, step, detail in stages(cfg):
        print(f"{DONE if done else TODO}{label}")
        for line in (detail.splitlines() if detail else []):
            print(f"{INFO}  {line}")
        if not done and nxt is None:
            nxt = step
    print()
    print(f"  next: {nxt}" if nxt else "  next: nothing outstanding. Keep it current: see docs/GUIDE.md, 'Keeping it current'.")
    return 0
