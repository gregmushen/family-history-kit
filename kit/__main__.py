"""fhk: the Family History Kit command line. Run through the `fhk` wrapper at the
root of the kit, which also handles `fhk fs ...` (the FamilySearch CLI)."""
import argparse
import collections
import functools
import hashlib
import http.server
import os
import sys
import time
import urllib.request

from . import build, candidates, checks, init, login, research, status, sync
from .config import load as load_config


def cmd_serve(a):
    cfg = load_config()
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=cfg.site_dir)
    with http.server.ThreadingHTTPServer(("127.0.0.1", a.port), handler) as srv:
        print(f"  serving {cfg.site_dir} at http://localhost:{a.port}  (Ctrl-C to stop)")
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            pass


def cmd_init(a):
    """Ask for what is missing when a person is at the keyboard; never block an agent."""
    folder, title = a.folder, a.title
    if (not folder or not title) and sys.stdin.isatty():
        try:
            if not title:
                surname = input("  Family name (e.g. Smith): ").strip()
                title = f"The {surname} Family History" if surname else None
            if not folder:
                default = "~/" + (title or "family history").lower().replace("the ", "", 1).replace(" ", "-")
                folder = input(f"  Where to keep it [{default}]: ").strip() or default
        except (KeyboardInterrupt, EOFError):
            print()
            return 1
    if not folder:
        raise SystemExit('usage: fhk init <folder> --title "The Smith Family History"')
    return init.run(folder, title, a.root, a.contact)


def cmd_doctor(_a):
    from .places import Places
    from .tree import load as load_tree
    cfg = load_config()
    print(f"  project   {cfg.project}")
    print(f"  database  {cfg.db_path}  ({'present' if os.path.exists(cfg.db_path) else 'MISSING'})")
    if not os.path.exists(cfg.db_path):
        print("  next: fhk fs tree export --deep")
        return 1
    t = load_tree(cfg)
    pl = Places(cfg)
    hydrated = sum(1 for p in t.ancestor_rows() if p.get("birth_place") or p.get("death_place"))
    print(f"  root      {t.root_pid} (couple {t.root_couple})")
    print(f"  tree      {len(t.people):,} people stored · {len(t.ancestors):,} ancestors of the root")
    print(f"            father's side {len(t.father_side):,} · mother's side {len(t.mother_side):,} · "
          f"both {len(t.father_side & t.mother_side):,}")
    print(f"  places    {hydrated:,} of {len(t.ancestors):,} ancestors have a birth or death place"
          + ("" if hydrated > len(t.ancestors) * 0.5 else "  <- run: fhk fs tree hydrate --all"))
    print(f"  research  {'tables present' if t.has_findings else 'not set up  <- run: fhk research init'}")
    unplaced = collections.Counter()
    unregioned = collections.Counter()
    for p in t.ancestor_rows():
        bp, dp = p.get("birth_place"), p.get("death_place")
        if bp and not pl.in_home(bp) and pl.origin_of(bp) == "Elsewhere":
            unplaced[bp.split(",")[-1].strip()] += 1
        if dp and pl.in_home(dp) and not pl.region_of(dp):
            unregioned[", ".join(dp.split(",")[-2:]).strip()] += 1
    if unplaced:
        print("  birthplaces abroad no [[origins]] rule recognises (by last part):")
        for k, n in unplaced.most_common(8):
            print(f"            {n:>5}  {k}")
    if unregioned:
        print(f"  deaths at home in no [[regions]] rule:")
        for k, n in unregioned.most_common(8):
            print(f"            {n:>5}  {k}")
    return 0


def cmd_verify_deploy(a):
    """Compare a hash of the live page with the local file. Size is not enough:
    a change of digits leaves the length unchanged, and an edge cache can serve
    the old page for minutes after a deploy."""
    cfg = load_config()
    url = a.url or cfg["site"].get("url")
    if not url:
        raise SystemExit("no url: pass one or set [site] url in family.toml")
    local = hashlib.sha256(open(cfg.page, "rb").read()).hexdigest()
    sep = "&" if "?" in url else "?"
    req = urllib.request.Request(f"{url}{sep}b={int(time.time())}", headers={"Cache-Control": "no-cache",
                                                                             "User-Agent": "family-history-kit"})
    live = hashlib.sha256(urllib.request.urlopen(req, timeout=30).read()).hexdigest()
    print(f"  local {local[:16]}  live {live[:16]}  {'MATCH' if live == local else 'DIFFERENT (cache, or not deployed yet)'}")
    return 0 if live == local else 1


def main(argv=None):
    ap = argparse.ArgumentParser(prog="fhk", description="Build a family history site from a FamilySearch tree.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("init", help="create a new family project folder")
    p.add_argument("folder", nargs="?", help="where to create it (asked for if left out)")
    p.add_argument("--title", help='e.g. "The Smith Family History" (asked for if left out)')
    p.add_argument("--root", default="", help="FamilySearch ID of the subject (default: generation 0)")
    p.add_argument("--contact", default="", help="email address for the contribute form")
    p.set_defaults(fn=cmd_init)

    p = sub.add_parser("build", help="regenerate figures, appendix and ruled-out.html")
    p.add_argument("--check", action="store_true", help="exit 1 if anything is stale; write nothing")
    p.set_defaults(fn=lambda a: build.run(check=a.check))

    p = sub.add_parser("check", help="the gate before publishing")
    p.add_argument("--strict", action="store_true", help="also fail while placeholders remain")
    p.set_defaults(fn=lambda a: checks.run(strict=a.strict))

    p = sub.add_parser("login", help="sign this project in to FamilySearch, from your browser's session")
    p.add_argument("--paste", action="store_true", help="use a token you copied from the browser's developer tools")
    p.add_argument("--browser", help="only look in this browser: chrome, brave, edge, arc, chromium, vivaldi, firefox")
    p.set_defaults(fn=login.run)

    p = sub.add_parser("sync", help="export the tree, fetch details, and build the site (resumable)")
    p.add_argument("--all", action="store_true", help="fetch details for everyone, not just the nearest generations")
    p.add_argument("--generations", type=int, default=12, help="how many generations to fetch details for (default 12)")
    p.add_argument("--from", dest="start", metavar="ID", help="start the tree from this person instead of you")
    p.add_argument("--gentle", action="store_true", help="wait 3 seconds between requests")
    p.add_argument("--max-requests", type=int, help=argparse.SUPPRESS)
    p.set_defaults(fn=sync.run)

    p = sub.add_parser("status", help="where this project stands, and the next step")
    p.set_defaults(fn=status.run)

    p = sub.add_parser("doctor", help="what the kit can see, and what to fix in family.toml")
    p.set_defaults(fn=cmd_doctor)

    p = sub.add_parser("candidates", help="write research/candidates.md: where the stories probably are")
    p.add_argument("--out")
    p.add_argument("--limit", type=int, default=25)
    p.set_defaults(fn=lambda a: candidates.run(a.out, a.limit))

    p = sub.add_parser("person", help="print a dossier for one person")
    p.add_argument("pid")
    p.add_argument("--allow-living", action="store_true", help=argparse.SUPPRESS)
    p.set_defaults(fn=research.person)

    p = sub.add_parser("research", help="set up or audit the research tables")
    rs = p.add_subparsers(dest="sub", required=True)
    rs.add_parser("init", help="create the findings tables (safe to repeat)").set_defaults(fn=lambda a: research.init())
    rs.add_parser("recheck", help="findings whose person changed in the tree since").set_defaults(fn=research.recheck)

    p = sub.add_parser("source", help="record a source you consulted")
    ss = p.add_subparsers(dest="sub", required=True)
    s = ss.add_parser("add")
    s.add_argument("--title", required=True)
    s.add_argument("--kind", required=True, choices=research.KINDS)
    s.add_argument("--reliability", choices=research.RELIABILITY,
                   help="primary: made at the time by a witness; derivative: a copy or index; "
                        "authored: a later history; user-contributed: a tree or memorial page")
    s.add_argument("--slug", help="short id to cite it by (default: from the title)")
    s.add_argument("--creator")
    s.add_argument("--year")
    s.add_argument("--url")
    s.add_argument("--repository")
    s.set_defaults(fn=research.add_source)

    p = sub.add_parser("finding", help="record or list what the research established")
    fs = p.add_subparsers(dest="sub", required=True)
    f = fs.add_parser("add")
    f.add_argument("--pid", help="the person the claim is about")
    f.add_argument("--pid2", help="a second person, for a relationship")
    f.add_argument("--kind", default="person", choices=("person", "relationship", "image", "graph"))
    f.add_argument("--label", help="subject label when there is no pid")
    f.add_argument("--claim", required=True)
    f.add_argument("--verdict", required=True, choices=research.VERDICTS)
    f.add_argument("--reasoning", required=True)
    f.add_argument("--source", action="append", metavar="SLUG[:ROLE[:LOCATOR]]",
                   help="repeatable; ROLE is supports|refutes|conflicts|context")
    f.add_argument("--section", choices=research.SECTIONS, help="show on ruled-out.html in this section")
    f.add_argument("--title", help="heading on ruled-out.html")
    f.add_argument("--provenance", help="where the claim came from")
    f.add_argument("--field", help="the tree field you diverge on, e.g. birth_date")
    f.add_argument("--tree-value")
    f.add_argument("--our-value")
    f.add_argument("--note-label")
    f.add_argument("--note")
    f.add_argument("--supersedes", type=int, help="finding id this replaces")
    f.set_defaults(fn=research.add_finding)
    f = fs.add_parser("list")
    f.add_argument("--pid")
    f.set_defaults(fn=research.list_findings)

    p = sub.add_parser("serve", help="preview the site locally")
    p.add_argument("--port", type=int, default=8000)
    p.set_defaults(fn=cmd_serve)

    p = sub.add_parser("verify-deploy", help="compare the live page's hash with the local file")
    p.add_argument("url", nargs="?")
    p.set_defaults(fn=cmd_verify_deploy)

    a = ap.parse_args(argv)
    rc = a.fn(a)
    sys.exit(rc or 0)


if __name__ == "__main__":
    main()
