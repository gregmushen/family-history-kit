"""Figures that need geography, a time axis, or the two sides of the family.

    <!-- ATLAS:lives -->           one hairline per ancestor, birth to death
    <!-- ATLAS:atlas -->           one small map per generation
    <!-- ATLAS:flow -->            moves from birthplace to place of death
    <!-- ATLAS:occupancy -->       where they died, by place and half-century
    <!-- ATLAS:surnames -->        when each family name entered and left
    <!-- ATLAS:crossings_side -->  which side of the family each crossing arrived on
    <!-- ATLAS:ancestry -->        expected share of DNA by origin (Pareto)
    <!-- ATLAS:coverage -->        how much of the pedigree reaches an origin
    <!-- ATLAS:composition -->     the placeable ancestry as a donut
    <!-- ATLAS:lifespan -->        age at death by side and sex
    <!-- ATLAS:century -->         age at death by century of birth
"""
import collections
import math
import re
import statistics

from .svg import SIDE_COLOR, SIDE_WORD, Skip, e, side_legend, wrap
from .tree import is_living, lifespan

W = 1000

TITLE_RE = (r"(?:Capt|Captain|Rev|Dr|Lt|Lieut|Deacon|Hon|Sgt|Col|Sir|Lady|Elder|Ensign|"
            r"Gov|Governor|King|Queen|Brig|Gen|General|Maj|Major|Mrs|Mr|Miss|Baroness|"
            r"Baron|Earl|Duke|Duchess|Countess|Count|Lord|Prince|Princess)")
SUFFIX_RE = r"(?:Sr|Jr|Snr|Jnr|Esq|II|III|IV|V|VI|VII|VIII|IX|X|\d+(?:st|nd|rd|th))"
PARTICLES = {"de", "del", "della", "di", "da", "van", "von", "der", "den", "ter", "le", "la",
             "du", "des", "of", "mac", "mc", "o", "fitz", "st", "y", "dos", "das"}
# "Surnames" the parser produces only from broken records, where a given name
# sits last because the family name was never entered.
GIVEN_NAME_ARTIFACTS = {"William", "John", "Thomas", "Robert", "Richard", "Henry", "Elizabeth",
                        "Margaret", "Mary", "Anne", "Ann", "James", "Johann", "Maria", "Anna"}

FULL_DATE = re.compile(r"^\s*\d{1,2}\s+[A-Z][a-z]+\s+\d{3,4}\s*$")
VAGUE_DATE = re.compile(r"\b(about|abt|circa|c\.|bef|aft|before|after|estimated|calculated)\b", re.I)


def surname(name):
    """The family name, with titles, suffixes and parentheticals removed.
    Particles stay attached ("de la Vigne"). None rather than a guess when a
    record holds only one name."""
    if not name:
        return None
    n = re.sub(r"\(.*?\)", "", re.sub(r"\*+", "", name))
    n = re.sub(r"\b" + TITLE_RE + r"\.?\s+", "", n)
    n = re.sub(r"\s+of\s+[A-Z].*$", "", n)
    for _ in range(3):
        n = re.sub(r"[\s,]+" + SUFFIX_RE + r"\.?\s*$", "", n).strip()
    tokens = re.sub(r"\s+", " ", n).strip(" ,.").split()
    if len(tokens) < 2:
        return None
    i = len(tokens) - 1
    while i > 0 and tokens[i - 1].lower().strip(".") in PARTICLES:
        i -= 1
    out = " ".join(tokens[i:])
    return out if len(out) > 1 and out[0].isupper() else None


class Atlas:
    def __init__(self, cfg, tree, places, migration):
        self.cfg, self.tree, self.pl, self.mig = cfg, tree, places, migration
        self.rows = tree.ancestor_rows()
        self.events = cfg.get("events", [])
        self.reliable = int(cfg["tree"].get("reliable_generation", 12))
        self._weights = None

    def side(self, pid):
        return self.tree.side_of(pid)

    def died_home(self, r):
        _, died = lifespan(r)
        return (died and died >= self.pl.earliest
                and self.pl.in_home_coords(r.get("death_lat"), r.get("death_lon")))

    # ── lives ──────────────────────────────────────────────────────────────
    def lives(self):
        people = []
        for r in self.rows:
            born, died = lifespan(r)
            if not born or not died or died < born or died - born > 110:
                continue
            if not self.died_home(r) or self.side(r["pid"]) is None:
                continue
            people.append((born, died, self.side(r["pid"])))
        if len(people) < 10:
            raise Skip("fewer than ten dated ancestors who died at home")
        people.sort(key=lambda t: t[0])
        lo = max(min(b for b, _, _ in people) // 50 * 50, 1500)
        hi = -(-max(d for _, d, _ in people) // 50) * 50
        pad_l, pad_r, top, row_h = 116, 26, 84, max(0.4, min(3.0, 600 / len(people)))
        span = W - pad_l - pad_r
        x = lambda yr: pad_l + span * (yr - lo) / (hi - lo)
        events = [ev for ev in self.events if lo <= ev["year"] <= hi]
        block = len(people) * row_h
        out = []
        for ev in events:
            if ev.get("kind") == "band" and ev.get("end"):
                x1, x2 = x(ev["year"]), x(ev["end"])
                out.append(f'<rect x="{x1:.1f}" y="{top}" width="{max(x2 - x1, 1.5):.1f}" '
                           f'height="{block:.1f}" fill="var(--color-accent-600)" opacity="0.13"/>')
            else:
                out.append(f'<line x1="{x(ev["year"]):.1f}" y1="{top}" x2="{x(ev["year"]):.1f}" '
                           f'y2="{top + block:.1f}" stroke="var(--color-neutral-500)" '
                           f'stroke-width="1" stroke-dasharray="2 3" opacity="0.5"/>')
        for i, (born, died, side) in enumerate(people):
            y = top + i * row_h
            out.append(f'<line x1="{x(born):.2f}" y1="{y:.2f}" x2="{x(died):.2f}" y2="{y:.2f}" '
                       f'stroke="{SIDE_COLOR[side]}" stroke-width="{max(row_h, 0.62):.2f}" opacity="0.72"/>')
        alive = {ev["year"]: sum(1 for b, d, _ in people if b <= ev["year"] <= d) for ev in events}
        # Labels are measured and dropped into the first row where they do not
        # collide with one already placed; alternating rows is not enough once
        # three events bunch together.
        placed, used = [], []
        for ev in events:
            wdt = max(len(ev["label"]) * 6.0, len(f'{alive[ev["year"]]} alive') * 5.5) + 10
            anchor = "end" if x(ev["year"]) + wdt > W - pad_r else "start"
            x1 = x(ev["year"]) - wdt + 4 if anchor == "end" else x(ev["year"])
            row = 0
            while any(row == r and not (x1 + wdt < a or x1 > b) for r, a, b in placed):
                row += 1
            placed.append((row, x1, x1 + wdt))
            used.append((ev, anchor, -4 if anchor == "end" else 4, row))
        depth = max((r for *_, r in used), default=0) + 1
        top += (depth - 1) * 30
        labels = []
        for ev, anchor, dx, row in used:
            base = top - 14 - (depth - 1 - row) * 30
            xe = x(ev["year"])
            labels.append(f'<line x1="{xe:.1f}" y1="{base + 4:.0f}" x2="{xe:.1f}" y2="{top}" '
                          f'stroke="var(--color-neutral-400)" stroke-width="0.75" opacity="0.6"/>')
            labels.append(f'<text x="{xe + dx:.1f}" y="{base - 14:.0f}" text-anchor="{anchor}" '
                          f'class="lv-ev">{e(ev["label"])}</text>')
            labels.append(f'<text x="{xe + dx:.1f}" y="{base:.0f}" text-anchor="{anchor}" '
                          f'class="lv-n">{alive[ev["year"]]} alive</text>')
        shift = (depth - 1) * 30
        axis_y = top + block + 20
        axis = "".join(f'<text x="{x(t):.1f}" y="{axis_y + 12}" text-anchor="middle" class="ax">{t}</text>'
                       for t in range(lo, hi + 1, 50))
        height = axis_y + 48
        alive_txt = "; ".join(f'<b>{alive[ev["year"]]}</b> were alive at {e(ev["label"])}'
                              for ev in events if alive[ev["year"]])
        return f"""  <figure class="chart-fig">
    <svg viewBox="0 0 {W} {height:.0f}" role="img" preserveAspectRatio="xMidYMid meet"
         aria-label="One line per ancestor who died in {e(self.pl.home_name)}, {len(people)} of them, birth to death, sorted by birth year.">
      {"".join(labels)}
      <g transform="translate(0,{shift})">{"".join(out)}</g>
      {side_legend(pad_l, axis_y + 34)}
      <line x1="{pad_l}" y1="{axis_y}" x2="{W - pad_r}" y2="{axis_y}" stroke="var(--color-divider)" stroke-width="1"/>
      {axis}
    </svg>
    <figcaption>Every ancestor who died in {e(self.pl.home_name)}, one line each, birth to death,
    ordered by year of birth: {len(people)} lives. {alive_txt + "." if alive_txt else ""} The
    right-hand edge thins because the record does, not the family: the generations nearest the
    present are still living or too recent to be here.</figcaption>
  </figure>"""

    # ── occupancy ──────────────────────────────────────────────────────────
    def occupancy(self):
        split = collections.defaultdict(collections.Counter)
        years = []
        for r in self.rows:
            _, died = lifespan(r)
            if not self.died_home(r) or self.side(r["pid"]) is None:
                continue
            name = self.pl.place_row(r.get("death_place"))
            if name:
                years.append(died)
                split[(name, died // 50 * 50)][self.side(r["pid"])] += 1
        if not years:
            raise Skip("no ancestor deaths match a configured [[places]] row")
        lo, hi, step = min(years) // 50 * 50, -(-(max(years) + 1) // 50) * 50, 50
        buckets = list(range(lo, hi, step))
        cell_n = {k: sum(v.values()) for k, v in split.items()}
        used = [n for n, _ in self.pl.place_rows if any(cell_n.get((n, b)) for b in buckets)]
        peak = max(cell_n.values())
        pad_l, top, cell, gap = 178, 42, 46, 3
        ch = cell * 0.62
        width = max(pad_l + len(buckets) * (cell + gap), 620)
        height = top + len(used) * (ch + gap) + 50
        out, labels = [], []
        for i, name in enumerate(used):
            y = top + i * (ch + gap)
            labels.append(f'<text x="{pad_l - 12}" y="{y + 19}" text-anchor="end" class="oc-row">{e(name)}</text>')
            for j, b in enumerate(buckets):
                n = cell_n.get((name, b), 0)
                if not n:
                    continue
                cx = pad_l + j * (cell + gap)
                # Square-root shading: on a straight scale the biggest place is
                # the only cell anyone can see.
                op = 0.12 + 0.78 * math.sqrt(n / peak)
                oy = y
                for key in ("father", "both", "mother"):
                    part = split[(name, b)][key]
                    if part:
                        hh = ch * part / n
                        out.append(f'<rect x="{cx}" y="{oy:.2f}" width="{cell}" height="{hh:.2f}" '
                                   f'fill="{SIDE_COLOR[key]}" opacity="{op:.3f}"/>')
                        oy += hh
                fill = "#fff" if op > 0.62 else "var(--ink-70)"
                out.append(f'<text x="{cx + cell / 2:.0f}" y="{y + 19}" text-anchor="middle" '
                           f'class="oc-n" fill="{fill}">{n}</text>')
        for j, b in enumerate(buckets):
            labels.append(f'<text x="{pad_l + j * (cell + gap) + cell / 2:.0f}" y="{top - 12}" '
                          f'text-anchor="middle" class="ax">{b}s</text>')
        total = sum(cell_n.values())
        return f"""  <figure class="chart-fig">
    <svg viewBox="0 0 {width:.0f} {height:.0f}" role="img" preserveAspectRatio="xMidYMid meet"
         aria-label="Grid of places against fifty-year periods, shaded by how many ancestors died in each, {total} in all.">
      {"".join(labels)}
      {"".join(out)}
      {side_legend(6, height - 6)}
    </svg>
    <figcaption>Where they died, by place and half-century: {total} ancestors placed. Shading is
    the square root of the count, and each cell is banded by side of the family. Reading down a
    column shows the frontier of the family at that moment; reading across a row shows how long
    it stayed.</figcaption>
  </figure>"""

    # ── flow map ───────────────────────────────────────────────────────────
    def flow(self):
        """Minard-style moves, thickness by number. Node positions are the mean
        of the death coordinates recorded in each place, so the map is drawn
        from the data, and there is deliberately no coastline."""
        flows, points, ocean = collections.Counter(), collections.defaultdict(list), 0
        route_side = collections.defaultdict(collections.Counter)
        landing = collections.Counter()
        for r in self.rows:
            if not self.died_home(r) or self.side(r["pid"]) is None:
                continue
            dest = self.pl.place_row(r.get("death_place"))
            if dest:
                points[dest].append((r["death_lat"], r["death_lon"]))
            if not self.pl.in_home_coords(r.get("birth_lat"), r.get("birth_lon")):
                if r.get("birth_lat") is not None:
                    ocean += 1
                    if dest:
                        landing[dest] += 1
                continue
            src = self.pl.place_row(r.get("birth_place"))
            if src and dest and src != dest:
                flows[(src, dest)] += 1
                route_side[(src, dest)][self.side(r["pid"])] += 1
        cent = {k: (sum(p[0] for p in v) / len(v), sum(p[1] for p in v) / len(v))
                for k, v in points.items() if len(v) >= 2}
        flows = collections.Counter({k: v for k, v in flows.items() if k[0] in cent and k[1] in cent})
        if not flows:
            raise Skip("no moves between configured places")
        lats, lons = [c[0] for c in cent.values()], [c[1] for c in cent.values()]
        pad, top, right = 84, 96, 210
        w, h = W - pad - right, 470
        lo_x, hi_x, lo_y, hi_y = min(lons) - 2, max(lons) + 2, min(lats) - 2, max(lats) + 2
        px = lambda lon: pad + w * (lon - lo_x) / (hi_x - lo_x)
        py = lambda lat: top + h * (hi_y - lat) / (hi_y - lo_y)
        arcs = []
        for (a, b), n in sorted(flows.items(), key=lambda kv: -kv[1]):
            x1, y1, x2, y2 = px(cent[a][1]), py(cent[a][0]), px(cent[b][1]), py(cent[b][0])
            dx, dy = x2 - x1, y2 - y1
            dist = math.hypot(dx, dy) or 1
            bow = min(dist * 0.18, 54)
            cx, cy = (x1 + x2) / 2 - dy / dist * bow, (y1 + y2) / 2 + dx / dist * bow
            dom = route_side[(a, b)].most_common(1)[0][0]
            arcs.append(f'<path d="M {x1:.1f} {y1:.1f} Q {cx:.1f} {cy:.1f} {x2:.1f} {y2:.1f}" '
                        f'fill="none" stroke="{SIDE_COLOR[dom]}" stroke-width="{0.7 + 2.6 * math.sqrt(n):.2f}" '
                        f'opacity="0.5" stroke-linecap="round"/>')
        weight = collections.Counter()
        for (a, b), n in flows.items():
            weight[a] += n
            weight[b] += n
        dots, names, wanted = [], [], []
        for k, (lat, lon) in sorted(cent.items(), key=lambda kv: -len(points[kv[0]])):
            rr = 2.6 + math.sqrt(len(points[k])) * 0.62
            dots.append(f'<circle cx="{px(lon):.1f}" cy="{py(lat):.1f}" r="{rr:.1f}" '
                        f'fill="var(--color-accent-800)" opacity="0.9"/>')
            if len(points[k]) >= 4 or weight[k]:
                wanted.append((k, px(lon), py(lat), rr))
        # Dense clusters get one label column to their right with leaders back
        # to each dot; sparse places are labelled beside the dot.
        GAP = 16.0
        right_side = sorted([t for t in wanted if t[1] > W * 0.62], key=lambda t: t[2])
        left_side = sorted([t for t in wanted if t[1] <= W * 0.62], key=lambda t: t[2])
        if right_side:
            col = max(xx + rr for _k, xx, _y, rr in right_side) + 22
            placed, prev = [], None
            for k, xx, yy, rr in right_side:
                ly = yy if prev is None else max(yy, prev + GAP)
                placed.append((k, ly, xx, yy, rr))
                prev = ly
            over = placed[-1][1] - (top + h + 4)
            if over > 0:
                placed = [(k, ly - over, xx, yy, rr) for k, ly, xx, yy, rr in placed]
            for k, ly, xx, yy, rr in placed:
                names.append(f'<path d="M {xx + rr + 3:.1f} {yy:.1f} L {col - 5:.1f} {ly - 4:.1f}" '
                             f'fill="none" stroke="var(--color-neutral-400)" stroke-width="0.7" opacity="0.65"/>')
                names.append(f'<text x="{col:.1f}" y="{ly:.1f}" class="fm-lab">{e(k)} '
                             f'<tspan class="fm-n">{len(points[k])}</tspan></text>')
        prev = None
        for k, xx, yy, rr in left_side:
            ly = yy if prev is None else max(yy, prev + GAP)
            prev = ly
            if abs(ly - yy) > 1.5:
                names.append(f'<path d="M {xx - rr - 3:.1f} {yy:.1f} L {xx - rr - 8:.1f} {ly - 4:.1f}" '
                             f'fill="none" stroke="var(--color-neutral-400)" stroke-width="0.7" opacity="0.65"/>')
            names.append(f'<text x="{xx - rr - 10:.1f}" y="{ly:.1f}" text-anchor="end" class="fm-lab">'
                         f'{e(k)} <tspan class="fm-n">{len(points[k])}</tspan></text>')
        oy = top + h + 40
        ocean_svg = ""
        land = next((k for k, _ in landing.most_common() if k in cent), None)
        if ocean and land:
            # The crossing usually dwarfs every inland route and has to be on
            # the map, or the map implies the family began where it landed.
            ocean_svg = (f'<path d="M {W - 38:.0f} {oy:.0f} Q {W - right + 20:.0f} {oy - 34:.0f} '
                         f'{px(cent[land][1]):.0f} {py(cent[land][0]):.0f}" fill="none" '
                         f'stroke="var(--color-neutral-700)" stroke-width="9" opacity="0.3"/>'
                         f'<text x="{W - 30:.0f}" y="{oy - 14:.0f}" text-anchor="end" class="fm-lab">'
                         f'born abroad <tspan class="fm-n">{ocean}</tspan></text>')
        (ta, tb), tn = flows.most_common(1)[0]
        total = sum(flows.values())
        return f"""  <figure class="chart-fig">
    <svg viewBox="0 0 {W} {oy + 56:.0f}" role="img" preserveAspectRatio="xMidYMid meet"
         aria-label="Flow map of ancestral moves within {e(self.pl.home_name)}: {total} people on {len(flows)} routes. The heaviest route is {e(ta)} to {e(tb)}.">
      {ocean_svg}{"".join(arcs)}{"".join(dots)}{"".join(names)}
      {side_legend(pad, oy + 34)}
    </svg>
    <figcaption>Movement inside {e(self.pl.home_name)}: {total} people whose birthplace and place
    of death are in different places, on {len(flows)} routes, each arc coloured by the side of the
    family that mostly walked it. Dots sit at the mean of the coordinates recorded in each place
    and are sized by how many ancestors died there. The heaviest route is <b>{e(ta)} to
    {e(tb)}</b>, {tn} people.</figcaption>
  </figure>"""

    # ── small multiples ────────────────────────────────────────────────────
    def atlas(self):
        """One map per generation, same extent throughout, so the cloud changes
        shape because the family moved, not because the map did."""
        pts = collections.defaultdict(list)
        for r in self.rows:
            if r.get("generation") is None or not self.died_home(r):
                continue
            side = self.side(r["pid"])
            if side:
                pts[r["generation"]].append((r["death_lat"], r["death_lon"], side))
        gens = sorted([g for g, v in pts.items() if len(v) >= 8], reverse=True)
        if not gens:
            raise Skip("no generation has eight placed deaths")
        allp = [p for g in gens for p in pts[g]]
        lo_y, hi_y = min(p[0] for p in allp) - 1.5, max(p[0] for p in allp) + 1.5
        lo_x, hi_x = min(p[1] for p in allp) - 1.5, max(p[1] for p in allp) + 1.5
        cols, cw, ch, gap, lab = 5, 176, 116, 16, 30
        rows_n = math.ceil(len(gens) / cols)
        width, height = cols * cw + (cols - 1) * gap, rows_n * (ch + lab + gap) + 26
        cells = []
        for i, g in enumerate(gens):
            ox, oy = (i % cols) * (cw + gap), (i // cols) * (ch + lab + gap) + lab
            cells.append(f'<rect x="{ox}" y="{oy}" width="{cw}" height="{ch}" fill="none" '
                         f'stroke="var(--color-divider)" stroke-width="1"/>'
                         f'<text x="{ox}" y="{oy - 14}" class="at-g">generation {g}</text>'
                         f'<text x="{ox + cw}" y="{oy - 14}" text-anchor="end" class="at-n">{len(pts[g])}</text>')
            for lat, lon, side in pts[g]:
                cells.append(f'<circle cx="{ox + cw * (lon - lo_x) / (hi_x - lo_x):.1f}" '
                             f'cy="{oy + ch * (hi_y - lat) / (hi_y - lo_y):.1f}" r="1.9" '
                             f'fill="{SIDE_COLOR[side]}" opacity="0.52"/>')
        cells.append(side_legend(6, height - 6))
        return f"""  <figure class="chart-fig">
    <svg viewBox="0 0 {width} {height}" role="img" preserveAspectRatio="xMidYMid meet"
         aria-label="Small multiple maps, one per generation from {max(gens)} to {min(gens)}, all on the same extent.">
      {"".join(cells)}
    </svg>
    <figcaption>One panel per generation, {min(gens)}–{max(gens)}, every panel on the same map
    extent so they can be compared directly. Each dot is an ancestor who died at that spot. The
    panels empty toward the present because the record does, not because the family
    did.</figcaption>
  </figure>"""

    # ── surnames ───────────────────────────────────────────────────────────
    def surnames(self):
        """When each family name entered the record and left it. A surname
        survives only while sons carry it, so most bars end in a woman."""
        people, tally = collections.defaultdict(list), collections.defaultdict(collections.Counter)
        for r in self.rows:
            if is_living(r):
                continue        # a dot here is a birth year; never for the living
            s, (born, _) = surname(r.get("name")), lifespan(r)
            if not s or not born:
                continue
            people[s].append((born, r.get("gender")))
            side = self.side(r["pid"])
            if side:
                tally[s][side] += 1

        def side_of(name):
            c = tally[name]
            if c["both"] or (c["father"] and c["mother"]):
                return "both"
            return "father" if c["father"] else ("mother" if c["mother"] else None)

        fams = {s: sorted(v, key=lambda t: t[0]) for s, v in people.items()
                if len(v) >= 3 and s not in GIVEN_NAME_ARTIFACTS and side_of(s)}
        if len(fams) < 3:
            raise Skip("fewer than three surnames carried by three or more ancestors")
        groups = []
        for key, heading in (("father", "Down the father's side only"), ("both", "On both sides"),
                             ("mother", "Down the mother's side only")):
            members = sorted([s for s in fams if side_of(s) == key], key=lambda s: (-fams[s][-1][0], s))
            groups.append((key, heading, members[:14], len(members)))
        years = [b for v in fams.values() for b, _ in v]
        lo, hi = max(min(years) // 50 * 50, 1400), -(-max(years) // 50) * 50 + 50
        pad_l, pad_r, top, row_h = 132, 118, 34, 15.5
        span = W - pad_l - pad_r
        slots = sum(len(m) + 2.5 for _, _, m, n in groups if n)
        height = top + slots * row_h + 34
        x = lambda y: pad_l + span * (min(max(y, lo), hi) - lo) / (hi - lo)
        out, ended_f, shown, i = [], 0, 0, 0.0
        for key, heading, members, total in groups:
            if not total:
                continue
            color = SIDE_COLOR[key]
            out.append(f'<text x="4" y="{top + i * row_h + 4:.1f}" class="sn-head">{heading} '
                       f'<tspan class="sn-headn">{total} names</tspan></text>')
            i += 1.6
            for s in members:
                v, y = fams[s], top + i * row_h
                first, last, term = v[0][0], v[-1][0], v[-1][1]
                ended_f += term == "FEMALE"
                shown += 1
                out.append(f'<line x1="{x(first):.1f}" y1="{y:.1f}" x2="{x(last):.1f}" y2="{y:.1f}" '
                           f'stroke="{color}" stroke-width="3.4" opacity="0.32" stroke-linecap="round"/>')
                out += [f'<circle cx="{x(b):.1f}" cy="{y:.1f}" r="1.7" fill="{color}" opacity="0.62"/>'
                        for b, _ in v]
                dot = "var(--color-accent)" if term == "FEMALE" else "var(--color-neutral-800)"
                out.append(f'<circle cx="{x(last):.1f}" cy="{y:.1f}" r="3.5" fill="{dot}"/>'
                           f'<text x="{pad_l - 10}" y="{y + 4:.1f}" text-anchor="end" class="sn-name">{e(s)}</text>'
                           f'<text x="{x(last) + 9:.1f}" y="{y + 4:.1f}" class="sn-end">'
                           f'{"ends in a daughter" if term == "FEMALE" else "record stops"}</text>')
                i += 1
            i += 0.9
        axis_y = top + i * row_h - 4
        axis = "".join(f'<text x="{x(t):.1f}" y="{axis_y + 13:.0f}" text-anchor="middle" class="ax">{t}</text>'
                       for t in range(lo, hi + 1, 50))
        n = {k: t for k, _h, _m, t in groups}
        return f"""  <figure class="chart-fig">
    <svg viewBox="0 0 {W} {axis_y + 24:.0f}" role="img" preserveAspectRatio="xMidYMid meet"
         aria-label="Family names grouped by side of the family, each bar from the earliest ancestor of that name to the latest.">
      {"".join(out)}
      <line x1="{pad_l}" y1="{axis_y:.0f}" x2="{W - pad_r}" y2="{axis_y:.0f}" stroke="var(--color-divider)" stroke-width="1"/>
      {axis}
    </svg>
    <figcaption>Family names by which half of the tree they belong to: <b>{n['father']}</b> only
    on the father's side, <b>{n['mother']}</b> only on the mother's, <b>{n['both']}</b> on both.
    Up to fourteen of each are drawn, earliest birth to latest. Small dots are people, the
    filled dot the last of the name, and {ended_f} of the {shown} names drawn end in a woman:
    a surname stops being an ancestral name the moment the descent passes through a
    daughter.</figcaption>
  </figure>"""

    # ── crossings by side ──────────────────────────────────────────────────
    def crossings_side(self):
        tally = collections.defaultdict(collections.Counter)
        for r in self.mig.immigrants:
            key, side = self.pl.crossing_of(r), self.side(r["pid"])
            if key and side:
                tally[key][side] += 1
        cs = [c for c in self.mig.crossings if sum(tally[c["key"]].values())]
        if not cs:
            raise Skip("no immigrants on either side")
        peak = max(sum(tally[c["key"]].values()) for c in cs)
        unit, mid, top, row_h = 300 / peak, W / 2 + 40, 74, 74
        height = top + len(cs) * row_h + 40
        out = [f'<line x1="{mid}" y1="{top - 26}" x2="{mid}" y2="{height - 46}" stroke="var(--color-divider)" stroke-width="1"/>',
               f'<text x="{mid - 12}" y="{top - 34}" text-anchor="end" class="cs-ax">father&#8217;s side</text>',
               f'<text x="{mid + 12}" y="{top - 34}" class="cs-ax">mother&#8217;s side</text>']
        lopsided = []
        for i, c in enumerate(cs):
            t, y, bh = tally[c["key"]], top + i * row_h, 21
            fw, mw, bw = t["father"] * unit, t["mother"] * unit, t["both"] * unit
            out.append(f'<text x="26" y="{y + 4:.0f}" class="cs-name">{e(c["num"])} · {e(c["name"])}</text>'
                       f'<text x="26" y="{y + 21:.0f}" class="cs-sub">{c["start"]}–{c["end"]}</text>'
                       f'<rect x="{mid - fw - bw / 2:.1f}" y="{y - bh / 2 + 4:.0f}" width="{max(fw, 0.8):.1f}" '
                       f'height="{bh}" fill="{SIDE_COLOR["father"]}" opacity="0.82"/>'
                       f'<rect x="{mid + bw / 2:.1f}" y="{y - bh / 2 + 4:.0f}" width="{max(mw, 0.8):.1f}" '
                       f'height="{bh}" fill="{SIDE_COLOR["mother"]}" opacity="0.82"/>'
                       f'<text x="{mid - fw - bw / 2 - 9:.1f}" y="{y + 9:.0f}" text-anchor="end" class="cs-n">{t["father"]}</text>'
                       f'<text x="{mid + bw / 2 + mw + 9:.1f}" y="{y + 9:.0f}" class="cs-n">{t["mother"]}</text>')
            if t["both"]:
                out.append(f'<rect x="{mid - bw / 2:.1f}" y="{y - bh / 2 + 4:.0f}" width="{bw:.1f}" '
                           f'height="{bh}" fill="{SIDE_COLOR["both"]}" opacity="0.9"/>'
                           f'<text x="{mid:.0f}" y="{y + 34:.0f}" text-anchor="middle" class="cs-both">{t["both"]} on both</text>')
            if (t["father"] == 0) != (t["mother"] == 0) and not t["both"]:
                lopsided.append(f'{c["name"]} ({"mother" if t["mother"] else "father"}\u2019s side only)')
        note = (" Arrived on one side only: " + ", ".join(e(x) for x in lopsided) + ".") if lopsided else ""
        return f"""  <figure class="chart-fig">
    <svg viewBox="0 0 {W} {height:.0f}" role="img" preserveAspectRatio="xMidYMid meet"
         aria-label="Diverging bars: each crossing's immigrants on the father's side to the left and the mother's to the right.">
      {"".join(out)}
      {side_legend(26, height - 12)}
    </svg>
    <figcaption>Each crossing, by the side of the family it arrived on: the father's side to the
    left, the mother's to the right, and ancestors on both sides in the middle.{note}</figcaption>
  </figure>"""

    # ── DNA share ──────────────────────────────────────────────────────────
    def weights(self):
        """Expected share of autosomal DNA by origin, partitioned to add to 100%.

        Each parent contributes half of what their child does, and someone
        reached by several lines gets the sum. A line stops once it leaves home,
        so an immigrant's own ancestors are not counted again; where a couple
        records only one parent, the missing half is booked as a gap.
        """
        if self._weights:
            return self._weights
        tree, pl = self.tree, self.pl
        by = tree.people

        def abroad(pid):
            place = by.get(pid, {}).get("birth_place")
            return bool(place) and not pl.in_home(place)

        seen, order, stack = set(), [], [(tree.root_couple, False)]
        while stack:
            node, done = stack.pop()
            if done:
                order.append(node)
                continue
            if node in seen:
                continue
            seen.add(node)
            stack.append((node, True))
            stack += [(p, False) for p, _ in tree.up.get(node, [])]
        order.reverse()
        weight = collections.defaultdict(float)
        weight[tree.root_pid] = 1.0
        gap, passes = 0.0, set()
        for cid in order:
            c = tree.couples[cid]
            for parent_id, via in tree.up.get(cid, []):
                heir = c["parent1_pid"] if via == "parent1" else c["parent2_pid"]
                if not heir or abroad(heir):
                    continue
                passes.add(heir)
                share, pc, got = weight[heir] / 2.0, tree.couples[parent_id], 0
                for k in ("parent1_pid", "parent2_pid"):
                    if pc.get(k):
                        weight[pc[k]] += share
                        got += 1
                if got == 1:
                    gap += share
        share_by, count_by, probable, unclear = (collections.Counter() for _ in range(4))
        for pid, v in weight.items():
            if v <= 1e-12:
                continue
            p = by.get(pid, {})
            if abroad(pid):
                g = pl.group(pl.origin_of(p.get("birth_place")))
                share_by[g] += v
                count_by[g] += 1
            elif pid not in passes:
                origin, why = pl.classify_gap(p)
                if origin:
                    probable[origin] += v
                else:
                    unclear[why] += v
        if gap:
            unclear["one parent never recorded"] += gap
        self._weights = (share_by, count_by, probable, unclear)
        return self._weights

    def ancestry(self):
        """Pareto: each origin's share as bars, the running total as a line --
        how few origins account for nearly all of the placeable ancestry."""
        raw, count, _p, _u = self.weights()
        traced = sum(raw.values())
        if not traced:
            raise Skip("no line reaches an ancestor born abroad")
        parts = [(k, v / traced, count[k]) for k, v in raw.most_common()][:10]
        pad_l, pad_r, top, h = 66, 74, 74, 330
        span = W - pad_l - pad_r
        slot = span / len(parts)
        bw = min(slot * 0.52, 64)
        y0 = top + h
        bar_max = max(0.5, math.ceil(parts[0][1] * 10) / 10)
        by = lambda v: y0 - h * min(v, bar_max) / bar_max
        cy = lambda v: y0 - h * v
        out = []
        for t in range(0, int(bar_max * 100) + 1, 10):
            y = by(t / 100)
            out.append(f'<line x1="{pad_l}" y1="{y:.1f}" x2="{W - pad_r}" y2="{y:.1f}" stroke="var(--color-divider)" '
                       f'stroke-width="0.75" opacity="0.6"/><text x="{pad_l - 10}" y="{y + 4:.1f}" '
                       f'text-anchor="end" class="pa-ax">{t}%</text>')
        for t in range(0, 101, 25):
            out.append(f'<text x="{W - pad_r + 10}" y="{cy(t / 100) + 4:.1f}" class="pa-ax2">{t}%</text>')
        out.append(f'<text x="{pad_l - 10}" y="{top - 22}" class="pa-hd">share of DNA</text>'
                   f'<text x="{W - pad_r + 10}" y="{top - 22}" class="pa-hd2">cumulative</text>')
        run, pts = 0.0, []
        for i, (name, frac, n) in enumerate(parts):
            xb = pad_l + slot * i + (slot - bw) / 2
            xc = pad_l + slot * i + slot / 2
            out.append(f'<rect x="{xb:.1f}" y="{by(frac):.1f}" width="{bw:.1f}" height="{y0 - by(frac):.1f}" '
                       f'rx="2" fill="var(--color-accent-700)" opacity="0.8"/>'
                       f'<text x="{xb + bw / 2:.1f}" y="{by(frac) - 8:.1f}" text-anchor="middle" class="pa-val">{frac * 100:.1f}%</text>')
            run += frac
            pts.append((xc, cy(run), run))
            ls = wrap(name, 13)[:2]
            for j, ln in enumerate(ls):
                out.append(f'<text x="{xc:.1f}" y="{y0 + 18 + j * 12:.0f}" text-anchor="middle" class="pa-name">{e(ln)}</text>')
            out.append(f'<text x="{xc:.1f}" y="{y0 + 20 + len(ls) * 12:.0f}" text-anchor="middle" class="pa-n">'
                       f'{n} {"person" if n == 1 else "people"}</text>')
        path = " ".join(("M" if i == 0 else "L") + f" {x:.1f} {y:.1f}" for i, (x, y, _r) in enumerate(pts))
        out.append(f'<path d="{path}" fill="none" stroke="var(--color-neutral-800)" stroke-width="1.8" opacity="0.75"/>')
        for i, (x, y, r) in enumerate(pts):
            out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.2" fill="var(--color-neutral-800)"/>')
            if i < 3 or i == len(pts) - 1:
                out.append(f'<text x="{x:.1f}" y="{y - 10:.1f}" text-anchor="middle" class="pa-cum">{r * 100:.0f}%</text>')
        out.append(f'<line x1="{pad_l}" y1="{y0}" x2="{W - pad_r}" y2="{y0}" stroke="var(--color-text)" stroke-width="1"/>')
        top_name, top_frac, top_n = parts[0]
        return f"""  <figure class="chart-fig">
    <svg viewBox="0 0 {W} {y0 + 70:.0f}" role="img" preserveAspectRatio="xMidYMid meet"
         aria-label="Pareto chart of expected DNA share by origin. The largest, {e(top_name)}, is {top_frac * 100:.1f} per cent.">
      {"".join(out)}
    </svg>
    <figcaption>Each origin's expected share of the inherited DNA (bars, left axis) and the
    running total (line, right axis), for the {traced * 100:.0f}% of this pedigree that reaches
    an ancestor born abroad. The largest is <b>{e(top_name)} at {top_frac * 100:.0f}%</b>, from
    {top_n} {"person" if top_n == 1 else "people"}. The counts under the bars are the ancestors
    each share rests on, and they need not run in the same order as the shares: an early
    immigrant at the top of many lines outweighs a crowd of late ones.</figcaption>
  </figure>"""

    def coverage(self):
        """Waterfall from the whole pedigree to the share that reaches an origin.
        The steps are labelled by what the missing ancestry probably was, not by
        the place a paper trail ends, because a place is not an origin."""
        share, _c, probable, unclear = self.weights()
        traced = sum(share.values())
        steps = [(f"probably {k}", v, "prob") for k, v in probable.most_common()]
        steps += [(k, v, "unk") for k, v in unclear.most_common() if v >= 0.001]
        if not steps:
            raise Skip("the whole pedigree reaches a known origin")
        pad_l, pad_r, top, h = 62, 30, 104, 286
        gapx = (W - pad_l - pad_r) / (len(steps) + 2)
        bw, y0 = gapx * 0.6, top + h
        out, x, running = [], pad_l + gapx * 0.2, 1.0

        def bar(x, ytop, ht, fill, op):
            return (f'<rect x="{x:.1f}" y="{ytop:.1f}" width="{bw:.1f}" height="{max(ht, 1.2):.1f}" '
                    f'fill="{fill}" opacity="{op}" rx="1.5"/>')

        def cap(x, y, txt, cls):
            return f'<text x="{x + bw / 2:.1f}" y="{y:.1f}" text-anchor="middle" class="{cls}">{txt}</text>'

        out += [bar(x, y0 - h, h, "var(--color-neutral-700)", "0.5"), cap(x, y0 - h - 10, "100%", "wf-num"),
                cap(x, y0 + 18, "the whole", "wf-lab"), cap(x, y0 + 31, "pedigree", "wf-lab")]
        x += gapx
        for name, v, kind in steps:
            htop = y0 - running * h
            running -= v
            out.append(bar(x, htop, v * h, "var(--color-accent-500)" if kind == "prob" else "var(--color-neutral-500)",
                           "0.55" if kind == "prob" else "0.35"))
            out.append(f'<line x1="{x - gapx + bw:.1f}" y1="{htop:.1f}" x2="{x:.1f}" y2="{htop:.1f}" '
                       f'stroke="var(--color-neutral-400)" stroke-width="0.8" stroke-dasharray="2 2"/>')
            out.append(cap(x, htop - 9, f"&#8722;{v * 100:.1f}%", "wf-num"))
            out += [cap(x, y0 + 18 + i * 13, e(ln), "wf-lab") for i, ln in enumerate(wrap(name, 15)[:3])]
            x += gapx
        out += [bar(x, y0 - running * h, running * h, "var(--color-accent-800)", "0.9"),
                cap(x, y0 - running * h - 10, f"{running * 100:.0f}%", "wf-num"),
                cap(x, y0 + 18, "traced to a", "wf-lab"), cap(x, y0 + 31, "known origin", "wf-lab")]
        grid = []
        for t in range(0, 101, 20):
            gy = y0 - h * t / 100
            grid.append(f'<line x1="{pad_l - 6}" y1="{gy:.1f}" x2="{W - pad_r}" y2="{gy:.1f}" stroke="var(--color-divider)" '
                        f'stroke-width="{1 if t in (0, 100) else 0.6}" opacity="0.7"/>'
                        f'<text x="{pad_l - 12}" y="{gy + 4:.1f}" text-anchor="end" class="ls-sub">{t}%</text>')
        prob_total = sum(probable.values())
        ky = y0 + 60
        legend = (f'<rect x="{pad_l}" y="{ky}" width="26" height="11" rx="2" fill="var(--color-accent-500)" opacity="0.55"/>'
                  f'<text x="{pad_l + 33}" y="{ky + 10}" class="ls-sub">a probable origin, from place and surname &#8212; inference, not evidence</text>'
                  f'<rect x="{pad_l + 392}" y="{ky}" width="26" height="11" rx="2" fill="var(--color-neutral-500)" opacity="0.35"/>'
                  f'<text x="{pad_l + 425}" y="{ky + 10}" class="ls-sub">no usable inference</text>')
        prob_txt = (f" another <b>{prob_total * 100:.0f}% has a probable one</b> from the inference "
                    f"rules in family.toml;" if prob_total else "")
        return f"""  <figure class="chart-fig">
    <svg viewBox="0 0 {W} {y0 + 90:.0f}" role="img" preserveAspectRatio="xMidYMid meet"
         aria-label="Waterfall from the whole pedigree down to the {traced * 100:.0f} per cent traced to a known origin.">
      {"".join(grid + out)}{legend}
    </svg>
    <figcaption>How much of the pedigree can be placed, and what the rest probably was.
    <b>{traced * 100:.0f}% reaches an ancestor born abroad</b>;{prob_txt} the remainder has
    neither. Each step is labelled by likely origin or by why there is none, never by the place
    the trail happens to end.</figcaption>
  </figure>"""

    def composition(self):
        raw, count, _p, _u = self.weights()
        traced = sum(raw.values())
        if not traced:
            raise Skip("no line reaches an ancestor born abroad")
        parts = [(k, v / traced, count[k]) for k, v in raw.most_common()]
        keep = [p for p in parts if p[1] >= 0.02][:5]
        rest = [p for p in parts if p not in keep]
        if rest:
            keep.append(("Everything else" if len(rest) > 1 else rest[0][0],
                         sum(p[1] for p in rest), sum(p[2] for p in rest)))
        cx, cy, r, rin = 300, 250, 165, 92
        cols = ["var(--color-accent-700)", "var(--color-neutral-800)", "var(--color-accent-400)",
                "var(--color-accent-600)", "var(--color-neutral-500)", "var(--color-neutral-400)"]
        out, ang = [], -math.pi / 2
        for i, (name, frac, n) in enumerate(keep):
            sweep = min(frac * 2 * math.pi, 2 * math.pi - 1e-4)
            a2, big = ang + sweep, 1 if sweep > math.pi else 0
            pts = [(cx + r * math.cos(ang), cy + r * math.sin(ang)), (cx + r * math.cos(a2), cy + r * math.sin(a2)),
                   (cx + rin * math.cos(a2), cy + rin * math.sin(a2)), (cx + rin * math.cos(ang), cy + rin * math.sin(ang))]
            out.append(f'<path d="M {pts[0][0]:.1f} {pts[0][1]:.1f} A {r} {r} 0 {big} 1 {pts[1][0]:.1f} {pts[1][1]:.1f} '
                       f'L {pts[2][0]:.1f} {pts[2][1]:.1f} A {rin} {rin} 0 {big} 0 {pts[3][0]:.1f} {pts[3][1]:.1f} Z" '
                       f'fill="{cols[i % len(cols)]}" opacity="0.88"/>')
            ang = a2
        ly = 108
        for i, (name, frac, n) in enumerate(keep):
            out.append(f'<rect x="{cx + 250}" y="{ly - 10}" width="13" height="13" rx="2" fill="{cols[i % len(cols)]}" opacity="0.88"/>'
                       f'<text x="{cx + 271}" y="{ly}" class="pi-lab">{e(name)}</text>'
                       f'<text x="{cx + 271}" y="{ly + 16}" class="pi-sub"><tspan class="pi-pc">{frac * 100:.1f}%</tspan>'
                       f' &#183; {n} {"person" if n == 1 else "people"}</text>')
            ly += 46
        out.append(f'<text x="{cx}" y="{cy - 4}" text-anchor="middle" class="pi-mid">{traced * 100:.0f}%</text>'
                   f'<text x="{cx}" y="{cy + 15}" text-anchor="middle" class="pi-midsub">of the pedigree</text>')
        return f"""  <figure class="chart-fig">
    <svg viewBox="0 0 {W} 500" role="img" preserveAspectRatio="xMidYMid meet"
         aria-label="Donut chart of the placeable ancestry by origin. The largest is {e(keep[0][0])} at {keep[0][1] * 100:.0f} per cent.">
      {"".join(out)}
    </svg>
    <figcaption>Of the {traced * 100:.0f}% of the pedigree that can be placed, where it came
    from. Origins under two per cent are folded together.</figcaption>
  </figure>"""

    # ── age at death ───────────────────────────────────────────────────────
    def clean_age(self, r):
        """Age at death, only where the dates can carry it: both ends a full
        day-month-year with no hedging word, and within the generations where
        the tree is still records rather than other people's trees. Year-only
        dates are where rounding to five lives."""
        gen = r.get("generation")
        if gen is None or gen > self.reliable or is_living(r):
            return None
        b, d = (r.get("birth_date") or "").strip(), (r.get("death_date") or "").strip()
        if VAGUE_DATE.search(b) or VAGUE_DATE.search(d) or not FULL_DATE.match(b) or not FULL_DATE.match(d):
            return None
        born, died = lifespan(r)
        if not born or not died or died < born:
            return None
        return died - born

    def _strips(self, keys, groups, label_fn, colour_fn, small=15):
        lo, hi = 10, 110
        pad_l, pad_r, top, row_h = 190, 120, 96, 74
        span = W - pad_l - pad_r
        x = lambda a: pad_l + span * (min(max(a, lo), hi) - lo) / (hi - lo)
        height = top + len(keys) * row_h + 76
        out = []
        for t in range(10, 111, 10):
            out.append(f'<line x1="{x(t):.1f}" y1="{top - 26}" x2="{x(t):.1f}" y2="{top + len(keys) * row_h - 20:.1f}" '
                       f'stroke="var(--color-divider)" stroke-width="{1 if t % 20 == 0 else 0.5}" opacity="0.7"/>'
                       f'<text x="{x(t):.1f}" y="{top - 34}" text-anchor="middle" class="ax">{t}</text>')
        for i, k in enumerate(keys):
            v, y, colour = groups[k], top + i * row_h, colour_fn(k)
            lab, sub = label_fn(k)
            if len(v) < small:
                for a in sorted(v):
                    out.append(f'<circle cx="{x(a):.1f}" cy="{y + 10:.0f}" r="4" fill="{colour}" opacity="0.55"/>')
                out.append(f'<text x="{W - pad_r + 14}" y="{y + 12:.0f}" class="ls-sub">too few to read</text>')
            else:
                mean, sd, med = statistics.mean(v), statistics.pstdev(v), statistics.median(v)
                out.append(f'<rect x="{x(mean - 2 * sd):.1f}" y="{y:.1f}" width="{x(mean + 2 * sd) - x(mean - 2 * sd):.1f}" '
                           f'height="20" rx="3" fill="{colour}" opacity="0.13"/>'
                           f'<rect x="{x(mean - sd):.1f}" y="{y:.1f}" width="{x(mean + sd) - x(mean - sd):.1f}" '
                           f'height="20" rx="3" fill="{colour}" opacity="0.34"/>'
                           f'<line x1="{x(med):.1f}" y1="{y - 4:.0f}" x2="{x(med):.1f}" y2="{y + 24:.0f}" stroke="{colour}" stroke-width="2.4"/>'
                           f'<circle cx="{x(mean):.1f}" cy="{y + 10:.0f}" r="3.4" fill="none" stroke="{colour}" stroke-width="1.6"/>')
                for val in (min(v), max(v)):
                    out.append(f'<line x1="{x(val):.1f}" y1="{y + 2:.0f}" x2="{x(val):.1f}" y2="{y + 18:.0f}" '
                               f'stroke="{colour}" stroke-width="1.5" opacity="0.9"/>'
                               f'<text x="{x(val):.1f}" y="{y - 6:.0f}" text-anchor="middle" class="ls-x">{val}</text>')
                out.append(f'<text x="{W - pad_r + 14}" y="{y + 4:.0f}" class="ls-sub">median <tspan class="ls-n">{med:.0f}</tspan></text>'
                           f'<text x="{W - pad_r + 14}" y="{y + 18:.0f}" class="ls-sub">SD <tspan class="ls-n">{sd:.1f}</tspan></text>')
            out.append(f'<text x="{pad_l - 16}" y="{y + 8:.0f}" text-anchor="end" class="ls-lab">{lab}</text>'
                       f'<text x="{pad_l - 16}" y="{y + 22:.0f}" text-anchor="end" class="ls-sub">{len(v):,} people</text>')
        ky, c = top + len(keys) * row_h + 6, "var(--color-neutral-800)"
        out.append(f'<rect x="{pad_l}" y="{ky}" width="26" height="11" rx="2" fill="{c}" opacity="0.14"/>'
                   f'<text x="{pad_l + 33}" y="{ky + 10}" class="ls-sub">mean &#177; 2 SD</text>'
                   f'<rect x="{pad_l + 140}" y="{ky}" width="26" height="11" rx="2" fill="{c}" opacity="0.34"/>'
                   f'<text x="{pad_l + 173}" y="{ky + 10}" class="ls-sub">&#177; 1 SD</text>'
                   f'<line x1="{pad_l + 242}" y1="{ky - 2}" x2="{pad_l + 242}" y2="{ky + 13}" stroke="{c}" stroke-width="2.4"/>'
                   f'<text x="{pad_l + 250}" y="{ky + 10}" class="ls-sub">median</text>'
                   f'<circle cx="{pad_l + 320}" cy="{ky + 5}" r="3.4" fill="none" stroke="{c}" stroke-width="1.6"/>'
                   f'<text x="{pad_l + 330}" y="{ky + 10}" class="ls-sub">mean</text>'
                   f'<text x="{W / 2:.0f}" y="{height - 16}" text-anchor="middle" class="ls-sub">age at death, in years</text>')
        return height, "".join(out)

    def lifespan(self):
        """Everyone in a pedigree survived to have children, so the distribution
        has lost its left tail before the chart starts."""
        groups = collections.defaultdict(list)
        for r in self.rows:
            age = self.clean_age(r)
            side = self.side(r["pid"])
            if age is None or side not in ("father", "mother") or r.get("gender") not in ("MALE", "FEMALE"):
                continue
            groups[(side, "men" if r["gender"] == "MALE" else "women")].append(age)
        keys = [(s, g) for s in ("father", "mother") for g in ("men", "women") if len(groups[(s, g)]) >= 20]
        if not keys:
            raise Skip("fewer than twenty fully dated ancestors in any group")
        height, body = self._strips(keys, groups, lambda k: (f"{SIDE_WORD[k[0]]} &#183; {k[1]}", ""),
                                    lambda k: SIDE_COLOR[k[0]])
        allv = [a for k in keys for a in groups[k]]
        heap = 100 * sum(1 for a in allv if a % 5 == 0) / len(allv)
        meds = ", ".join(f"{SIDE_WORD[k[0]]} {k[1]} {statistics.median(groups[k]):.0f}" for k in keys)
        return f"""  <figure class="chart-fig">
    <svg viewBox="0 0 {W} {height:.0f}" role="img" preserveAspectRatio="xMidYMid meet"
         aria-label="Age at death by side of the family and sex. Medians: {meds}.">
      {body}
    </svg>
    <figcaption>Age at death for the {len(allv)} ancestors whose birth and death are both a full
    day, month and year with no hedging word, through generation {self.reliable}. Medians:
    {meds}. {heap:.0f}% of these ages fall on a multiple of five, against 20% by chance; much
    above that and the ages are remembered rather than recorded.</figcaption>
  </figure>"""

    def century(self):
        bins = collections.defaultdict(list)
        for r in self.rows:
            age = self.clean_age(r)
            if age is None or self.side(r["pid"]) is None:
                continue
            born, _ = lifespan(r)
            bins[born // 100 * 100].append(age)
        keys = [c for c in sorted(bins) if len(bins[c]) >= 3]
        big = [c for c in keys if len(bins[c]) >= 15]
        if len(big) < 2:
            raise Skip("fewer than two centuries with fifteen fully dated ancestors")
        height, body = self._strips(keys, bins, lambda c: (f"born in the {c}s", ""),
                                    lambda c: "var(--color-accent-700)")
        a, b = statistics.median(bins[big[0]]), statistics.median(bins[big[-1]])
        return f"""  <figure class="chart-fig">
    <svg viewBox="0 0 {W} {height:.0f}" role="img" preserveAspectRatio="xMidYMid meet"
         aria-label="Age at death by century of birth. The median moves from {a:.0f} for the {big[0]}s to {b:.0f} for the {big[-1]}s.">
      {body}
    </svg>
    <figcaption>The same measure binned by the century of birth, with side and sex pooled. The
    median moves from <b>{a:.0f}</b> for those born in the {big[0]}s to <b>{b:.0f}</b> for the
    {big[-1]}s. How much of any change is longer life and how much is better paperwork is a
    question for the prose, not the chart.</figcaption>
  </figure>"""


def build(cfg, tree, places, migration):
    a = Atlas(cfg, tree, places, migration)
    return a, {"lives": a.lives, "atlas": a.atlas, "flow": a.flow, "occupancy": a.occupancy,
               "surnames": a.surnames, "crossings_side": a.crossings_side,
               "ancestry": a.ancestry, "coverage": a.coverage, "composition": a.composition,
               "lifespan": a.lifespan, "century": a.century}
