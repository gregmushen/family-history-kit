"""Regenerate every data-driven block of the site from the database.

Each figure lives between a pair of markers in site/index.html, so the prose
around it stays hand-written and the numbers inside it cannot drift:

    <!-- CHART:stream -->  ...generated...  <!-- /CHART:stream -->

CHART:, ATLAS: and FIGURE: prefixes are interchangeable. A marker for a figure
the data cannot support yet is kept, with a comment saying why, so the figure
appears by itself once the data arrives.
"""
import os
import re

from . import atlas, lineages, migration, ruled_out
from .config import load as load_config
from .places import Places
from .svg import Skip, e
from .tree import load as load_tree

MARKER = re.compile(r"<!-- (CHART|ATLAS|FIGURE):([a-z_]+) -->(.*?)<!-- /\1:\2 -->", re.S)
STATS = re.compile(r"<!-- STATS -->.*?<!-- /STATS -->", re.S)


def stats_block(tree, mig):
    gens = [p.get("generation") for p in tree.ancestor_rows() if p.get("generation") is not None]
    s = mig.stats()
    cells = []
    if s["first_arrival"]:
        estimated = any(c.get("estimated") for c in mig.crossings)
        cells.append(("stat stat--accent", s["first_arrival"],
                      "First crossing, estimated" if estimated else "First crossing"))
    cells.append(("stat" if cells else "stat stat--accent", f"{len(tree.ancestors):,}", "Ancestors traced"))
    cells.append(("stat", s["immigrants"], "Crossed an ocean"))
    cells.append(("stat", max(gens) if gens else 0, "Generations"))
    inner = "\n".join(f'  <div class="{c}"><b>{v}</b><span>{e(l)}</span></div>' for c, v, l in cells)
    return f"<!-- STATS -->\n{inner}\n<!-- /STATS -->"


def render_page(cfg, page, log):
    tree = load_tree(cfg)
    places = Places(cfg)
    mig, figs = migration.build(cfg, tree, places)
    _a, more = atlas.build(cfg, tree, places, mig)
    figs.update(more)
    done, skipped = [], []

    def sub(m):
        kind, name = m.group(1), m.group(2)
        begin, end = f"<!-- {kind}:{name} -->", f"<!-- /{kind}:{name} -->"
        fn = figs.get(name)
        if not fn:
            log.append(f"unknown figure marker {kind}:{name}; known: {', '.join(sorted(figs))}")
            return m.group(0)
        try:
            block = fn()
            done.append(name)
        except Skip as why:
            skipped.append(f"{name} ({why})")
            block = f"  <!-- figure skipped: {why} -->"
        return f"{begin}\n{block}\n{end}"

    page = MARKER.sub(sub, page)
    page = STATS.sub(lambda _: stats_block(tree, mig), page)
    page, report, warns = lineages.apply(cfg, tree, page)
    log.append(f"figures · {len(done)} written" + (f", {len(skipped)} skipped: " + "; ".join(skipped) if skipped else ""))
    log.append(f"immigrants · {len(mig.immigrants)} in {sum(1 for c in mig.crossings if mig.counts.get(c['key']))} "
               "crossings: " + ", ".join(f'{c["num"]} {c["name"]} {mig.counts.get(c["key"], 0)}'
                                         for c in mig.crossings if mig.counts.get(c["key"])))
    log.append(report)
    log.extend("! " + w for w in warns)
    return page, tree


def run(check=False, start=None):
    cfg = load_config(start)
    if not os.path.exists(cfg.page):
        raise SystemExit(f"no {cfg.page}; create the project with `fhk init`")
    log = []
    with open(cfg.page, encoding="utf-8") as f:
        current = f.read()
    page, tree = render_page(cfg, current, log)
    ro = ruled_out.render(cfg, tree)
    ro_cur = open(cfg.ruled_out_page, encoding="utf-8").read() if os.path.exists(cfg.ruled_out_page) else ""

    if check:
        stale = [os.path.basename(p) for p, new, cur in
                 ((cfg.page, page, current), (cfg.ruled_out_page, ro, ro_cur)) if new != cur]
        if stale:
            print("stale: " + ", ".join(stale) + " — run `fhk build`")
            return 1
        print("generated blocks are current")
        return 0
    with open(cfg.page, "w", encoding="utf-8") as f:
        f.write(page)
    with open(cfg.ruled_out_page, "w", encoding="utf-8") as f:
        f.write(ro)
    for line in log:
        print("  " + line)
    print(f"  wrote {os.path.relpath(cfg.page, cfg.project)} and {os.path.relpath(cfg.ruled_out_page, cfg.project)}")
    return 0
