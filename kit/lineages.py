"""The lineage appendix, the pedigree-collapse table, and name links.

Every person the page names gets one entry showing how the line runs from them
to the present. The entry is real HTML in an appendix, so it works with
JavaScript off and is reachable by anchor; site.js reads the same markup into a
dialog when a name is clicked.

Two rules are enforced here because both are easy to get wrong by hand:

  * No living person is named. Chains stop at the last person who is not
    living and record only how many generations follow.
  * Collateral relatives do not get a fake descent. Someone who married in is
    labelled as such and pointed at the person who carries the line.
"""
import collections
import re

from .svg import e, ordinal
from .tree import is_living

BEGIN, END = "<!-- LINEAGES:begin -->", "<!-- LINEAGES:end -->"
CBEGIN, CEND = "<!-- COLLAPSE:begin -->", "<!-- COLLAPSE:end -->"
TITLES = (r"Capt\.?|Captain Lieutenant|Captain|Rev\.?|Dr\.?|Lt\.?|Lieut\.?|Lieutenant|Deacon|"
          r"Hon\.?|Sgt\.?|Sergeant|Col\.?|Colonel|Sir|Elder|Ensign|Governor|Gov\.?|Brig\.?|"
          r"General|Major|Maj\.?|Private|Pvt\.?|Corporal|Cpl\.?")
FS_PERSON = "https://www.familysearch.org/tree/person/details/"
HEADINGS = ("h1", "h2", "h3", "h4", "title")


def rel_label(steps):
    if steps <= 0:
        return ""
    if steps == 1:
        return "parent"
    if steps == 2:
        return "grandparent"
    if steps == 3:
        return "great-grandparent"
    return f"{ordinal(steps - 2)} great-grandparent"


def person_line(p, link_id=True):
    """Name, dates and the FamilySearch ID the record was read from. The ID is
    what lets a reader check the claim, so it is on every line."""
    out = e(p["name"])
    if p.get("lifespan"):
        out += f' <span class="ln-yr">{e(p["lifespan"])}</span>'
    pid = p.get("pid") or ""
    if pid:
        out += (f' <a class="ln-pid" href="{FS_PERSON}{e(pid)}" rel="noopener" target="_blank">{e(pid)}</a>'
                if link_id else f' <span class="ln-pid">{e(pid)}</span>')
    return out


class Lineages:
    def __init__(self, cfg, tree):
        self.tree = tree
        lc = cfg.get("lineages", {})
        self.aliases = dict(lc.get("aliases", {}) or {})
        self.junk = re.compile(lc.get("junk") or r"^$")
        self.warnings = []

    # ── which names does the page use? ─────────────────────────────────────
    def entries(self, page_text, force=()):
        t = self.tree
        by_name = collections.defaultdict(list)
        for pid, p in t.people.items():
            if p.get("name"):
                by_name[p["name"]].append(pid)
        # Collect every candidate for a core name before choosing, because two
        # records can reduce to the same core ("Captain John Smith" and a plain
        # namesake) and source counts say nothing about which one the page means.
        by_core = collections.defaultdict(set)
        for name, pids in by_name.items():
            if len(name) < 8 or name.startswith("*") or self.junk.search(name):
                continue
            core = re.sub(rf"^({TITLES})\s+", "", name).strip()
            if len(core) < 8 or core not in page_text or core[0].islower() or len(core.split()) < 2:
                continue
            by_core[core].update(pids)

        entries, ambiguous = {}, []
        for core, pids in by_core.items():
            if core in self.aliases:
                continue                      # a human already said which one
            direct = [(t.descent(pid), pid) for pid in pids if not is_living(t.people[pid])]
            direct = [d for d in direct if d[0]]
            # Only ancestors are matched by name. Most of a mirror is people
            # with no traced relationship to the family, and matching page text
            # against them links a namesake from the wrong century. Anyone else
            # reaches the page only through an alias.
            if not direct:
                continue
            if len(direct) > 1:
                ambiguous.append((core, sorted(q for _, q in direct)))
                continue
            chain, pid = direct[0]
            entries[core] = {"pid": pid, "person": t.people[pid], "chain": chain, "note": None}

        # People named only inside a generated block are not discovered from
        # it -- the output would then depend on its own previous output.
        for pid in force:
            p = t.people.get(pid)
            if p and not is_living(p) and p["name"] not in entries:
                entries[p["name"]] = {"pid": pid, "person": p, "note": None, "chain": t.descent(pid)}

        for core, pids in sorted(ambiguous):
            self.warnings.append(f"ambiguous name, not linked: {core} -> " + ", ".join(
                f"{q} ({t.people[q].get('lifespan') or '?'})" for q in pids)
                + "   [add it to [lineages.aliases] in family.toml]")

        for alias, pid in self.aliases.items():
            if alias not in page_text:
                continue
            if pid not in t.people:
                self.warnings.append(f"alias {alias!r} points at {pid}, which is not in the database")
                continue
            if is_living(t.people[pid]):
                self.warnings.append(f"alias {alias!r} points at a living person; not linked")
                continue
            chain = t.descent(pid)
            note = None if chain else self.collateral_note(pid)
            entries[alias] = {"pid": pid, "person": t.people[pid], "chain": chain, "note": note}

        # A truncated record ("Anna Barbara") matches inside a fuller one and
        # would steal its link. Drop prefixes, but never an explicit alias.
        for core in list(entries):
            if core not in self.aliases and any(o != core and o.startswith(core + " ") for o in entries):
                del entries[core]

        # One article per person. Keep the spelling the page uses first, and
        # remember the others: the dropped variant is often the only one that
        # appears in linkable prose.
        seen = {}
        for core in sorted(entries, key=lambda k: page_text.find(k)):
            pid = entries[core]["pid"]
            if pid in seen:
                entries[seen[pid]].setdefault("also", []).append(core)
                del entries[core]
            else:
                seen[pid] = core
        return entries

    def collateral_note(self, pid):
        t = self.tree
        for cid in t.member_of.get(pid, []):
            c = t.couples[cid]
            spouse = c["parent2_pid"] if c["parent1_pid"] == pid else c["parent1_pid"]
            if spouse and t.descent(spouse):
                return f"married into the line, through {t.people[spouse]['name']}"
        return None

    # ── pedigree collapse ──────────────────────────────────────────────────
    def collapse(self):
        t = self.tree
        dad_starts, mom_starts = t.parent_starts()
        dp, dc = t._climb(dad_starts)
        mp, mc = t._climb(mom_starts)
        shared = sorted(set(dc) & set(mc), key=lambda c: (dc[c] + mc[c], dc[c], c))
        return {"people": len(set(dp) & set(mp)), "couples": len(shared),
                "paternal": len(dp), "maternal": len(mp),
                "closest": [(c, dc[c], mc[c]) for c in shared[:5]]}

    def render_collapse(self, data):
        t = self.tree
        if not data["closest"]:
            return "\n".join([CBEGIN, f'  <p class="lead">Walking up each side of the family separately '
                              f'finds no ancestor common to both: the paternal side traces '
                              f'{data["paternal"]} ancestors and the maternal side {data["maternal"]}, '
                              f'and none of them are the same person.</p>', CEND])
        rows = []
        for cid, d, m in data["closest"]:
            c = t.couples[cid]
            a, b = t.people.get(c["parent1_pid"], {}), t.people.get(c["parent2_pid"], {})
            pair = " + ".join(f'{e(x.get("name"))} <span class="ln-yr">{e(x.get("lifespan"))}</span>'
                              for x in (a, b) if x)
            where = ", ".join(s.strip() for s in (a.get("birth_place") or b.get("birth_place") or "").split(",")[:2])
            rows.append(f'        <tr><td>{pair}</td><td>{e(where)}</td><td class="num">{d}</td><td class="num">{m}</td></tr>')
        d0, m0 = data["closest"][0][1], data["closest"][0][2]
        # Depth 1 is a parent's own parents. A couple shared at depth d up the
        # father's side and m up the mother's makes the two parents
        # (min(d, m) - 1)th cousins, |d - m| times removed; at 1 and 1, siblings.
        cousin, gap = min(d0, m0) - 1, abs(d0 - m0)
        removed = {0: "", 1: ", once removed", 2: ", twice removed"}.get(gap, f", {gap} times removed")
        rel = "siblings" if cousin == 0 else f"{ordinal(cousin)} cousins{removed}"
        return "\n".join([
            CBEGIN,
            f'  <p class="lead">Walking up from each side separately and intersecting the result gives '
            f'<b>{data["people"]} people who are ancestors on both sides</b>, in <b>{data["couples"]} shared '
            f'couples</b>. The paternal side traces {data["paternal"]} ancestors and the maternal side '
            f'{data["maternal"]}.</p>',
            '  <div class="table-wrap">', '    <table class="table">',
            '      <caption>Where the two lines were already one · nearest first</caption>',
            '      <thead><tr><th scope="col">Couple</th><th scope="col">From</th>'
            '<th scope="col">Gens up the paternal line</th><th scope="col">Gens up the maternal line</th></tr></thead>',
            "      <tbody>", "\n".join(rows), "      </tbody>", "    </table>", "  </div>",
            f'  <p class="grade">Nearest convergence: the parents are {rel}. Counted from the tree as it '
            f'stands, so the figures move when the tree does.</p>',
            CEND])

    # ── rendering ──────────────────────────────────────────────────────────
    def render_entry(self, ent):
        p, chain = ent["person"], ent["chain"]
        out = [f'  <article class="lineage" id="lin-{e(ent["pid"])}">', f"    <h3>{person_line(p)}</h3>"]
        bits = [f"b. {e(p['birth_place'])}"] if p.get("birth_place") else []
        bits += [f"d. {e(p['death_place'])}"] if p.get("death_place") else []
        if bits:
            out.append(f'    <p class="ln-place">{" · ".join(bits)}</p>')
        if not chain:
            why = ent.get("note") or "not on a traced descent line in this record; a relative rather than an ancestor"
            out += [f'    <p class="ln-rel ln-collateral">Not a direct ancestor: {e(why)}.</p>', "  </article>"]
            return "\n".join(out)
        named = [q for q in chain if not is_living(q)]
        hidden = len(chain) - len(named)
        out.append(f'    <p class="ln-rel">{rel_label(len(chain))} <span class="ln-steps">· {len(chain)} generations</span></p>')
        out.append('    <ol class="ln-chain">')
        out.append(f'      <li class="ln-head">{person_line(p)}</li>')
        out += [f"      <li>{person_line(q)}</li>" for q in named]
        if hidden:
            out.append(f'      <li class="ln-living">then {hidden} living {"generation" if hidden == 1 else "generations"}, not named here</li>')
        out += ["    </ol>", "  </article>"]
        return "\n".join(out)

    def render_appendix(self, entries):
        lin = sum(1 for v in entries.values() if v["chain"])
        body = [BEGIN, '<section data-anchor id="lineages">',
                '  <p class="kicker">Appendix · every name on this page</p>',
                "  <h2>How each person connects</h2>",
                f'  <p class="lead">Every person this page names, and the line that runs from them to the '
                f'present. {lin} carry the descent; {len(entries) - lin} are relatives who do not, and say so. '
                f'Click a name in the text above to open its line, or read them here.</p>',
                '  <p class="note">Chains stop at the last person who has died. No living individual is '
                'named, dated or placed anywhere on this page.</p>',
                '  <div class="ln-grid">']
        for core in sorted(entries, key=lambda k: (entries[k]["chain"] is None, k.split()[-1], k)):
            body.append(self.render_entry(entries[core]))
        body += ["  </div>", "</section>", END]
        return "\n".join(body)


def _linkable(page, start):
    before = page[:start]
    if before.rfind("<") > before.rfind(">"):
        return False                                    # inside a tag
    if before.rfind("<a ") > before.rfind("</a>"):
        return False                                    # already a link
    return not any(before.rfind(f"<{t}") > before.rfind(f"</{t}>") for t in HEADINGS)


def _link_section(page, entries):
    """Link the first mention of each person within one section. Longest names
    first, so "Anna Barbara Smith" claims its text before "Anna Barbara" can.
    Whitespace between words is flexible because prose is hard-wrapped."""
    names = sorted(entries, key=len, reverse=True)
    done = set()
    for core in names:
        pid = entries[core]["pid"]
        if pid in done:
            continue
        longer = [n for n in names if n != core and n.startswith(core + " ")]
        for variant in [core] + sorted(entries[core].get("also", []), key=len, reverse=True):
            if pid in done:
                break
            pat = re.compile(r"(?<![\w-])" + r"\s+".join(map(re.escape, variant.split())) + r"(?![\w-])")
            for m in pat.finditer(page):
                if not _linkable(page, m.start()):
                    continue
                if any(page[m.start():].replace("\n", " ").startswith(x) for x in longer):
                    continue
                page = (page[:m.start()] + f'<a class="lin" href="#lin-{pid}" data-lin="{pid}">{m.group(0)}</a>'
                        + page[m.end():])
                done.add(pid)
                break
    return page, done


def link_names(page, entries):
    """First mention of each person in each section, so a reader who lands mid-page
    still meets a link, without turning a paragraph into a row of blue."""
    head, sep, tail = page.partition(BEGIN)
    linked, out = set(), []
    for part in re.split(r"(?=<section\b)", head):
        part, used = _link_section(part, entries)
        linked |= used
        out.append(part)
    return "".join(out) + sep + tail, len(linked)


def apply(cfg, tree, page):
    """Rebuild the collapse table, the appendix and the links. Returns (page, report)."""
    lin = Lineages(cfg, tree)
    stripped = re.sub(r"<svg.*?</svg>", "", page, flags=re.S)
    if BEGIN in stripped:
        stripped = stripped[:stripped.index(BEGIN)]
    stripped = re.sub(re.escape(CBEGIN) + r".*?" + re.escape(CEND), "", stripped, flags=re.S)
    stripped = re.sub(r"<!--.*?-->", "", stripped, flags=re.S)
    page_text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", stripped))

    coll = lin.collapse()
    forced = [pid for cid, _, _ in coll["closest"]
              for pid in (tree.couples[cid]["parent1_pid"], tree.couples[cid]["parent2_pid"]) if pid]
    entries = lin.entries(page_text, forced if CBEGIN in page else ())

    page = re.sub(r'<a class="lin" href="#lin-[^"]+" data-lin="[^"]+">(.*?)</a>', r"\1", page, flags=re.S)
    if CBEGIN in page:
        block = lin.render_collapse(coll)
        page = re.sub(re.escape(CBEGIN) + r".*?" + re.escape(CEND), lambda _: block, page, flags=re.S)
    appendix = lin.render_appendix(entries)
    if BEGIN in page:
        page = re.sub(re.escape(BEGIN) + r".*?" + re.escape(END), lambda _: appendix, page, flags=re.S)
    else:
        lin.warnings.append("no <!-- LINEAGES:begin --> marker; appendix not written")
    page, linked = link_names(page, entries)
    n_lin = sum(1 for v in entries.values() if v["chain"])
    report = (f"lineages · {len(entries)} people ({n_lin} with a descent, {len(entries) - n_lin} collateral) "
              f"· {linked} linked in text · collapse: {coll['people']} shared ancestors")
    return page, report, lin.warnings
