"""Migration figures: where each generation died, who crossed and when.

    <!-- CHART:stream -->     where each generation died, as a streamgraph
    <!-- CHART:bars -->       the same, generation by generation, with numbers
    <!-- CHART:sankey -->     origin abroad -> place of death at home
    <!-- CHART:alluvial -->   ancestral lines converging, coloured by crossing
    <!-- CHART:crossings -->  the crossings on a year axis, and their shares
"""
import collections
import statistics

from .svg import Skip, e, figure, ordinal, smooth, swatches
from .tree import lifespan

# Crossing colours never reuse the two greys that mean "born at home" and "several".
CROSSING_PALETTE = ["var(--color-accent-600)", "var(--color-accent-300)", "var(--color-neutral-400)",
                    "var(--color-accent-800)", "var(--color-accent-400)", "var(--color-accent-200)",
                    "var(--color-neutral-300)", "var(--color-accent-500)", "var(--color-accent-900)"]


class Migration:
    def __init__(self, cfg, tree, places):
        self.cfg, self.tree, self.pl = cfg, tree, places
        self.max_gen = int(cfg["tree"].get("max_generation", 14))
        rows = tree.ancestor_rows()

        self.stream = collections.defaultdict(collections.Counter)
        for r in rows:
            g = places.region_of(r.get("death_place"))
            if g and r.get("generation") is not None:
                self.stream[r["generation"]][g] += 1

        self.immigrants = [r for r in rows if places.is_immigrant(r)]
        places.resolve_crossings(self.immigrants)
        self.crossings = places.crossings
        self.counts = collections.Counter(places.crossing_of(r) for r in self.immigrants)
        stray = self.counts.pop(None, 0)
        if stray:
            missing = collections.Counter(
                places.origin_of(r["birth_place"]) for r in self.immigrants
                if places.crossing_of(r) is None)
            raise SystemExit(
                f"{stray} immigrants belong to no crossing. Add these origins to a "
                "crossing in family.toml:\n  "
                + "\n  ".join(f"{o}: {n}" for o, n in missing.most_common()))
        assert sum(self.counts.values()) == len(self.immigrants)

        # Median birth year per generation, to place event markers.
        births = collections.defaultdict(list)
        for r in rows:
            b, _ = lifespan(r)
            if b and r.get("generation") is not None:
                births[r["generation"]].append(b)
        self.gen_birth = {g: statistics.median(v) for g, v in births.items() if len(v) >= 2}

    # ── helpers ────────────────────────────────────────────────────────────
    def stream_gens(self):
        return [g for g in sorted(self.stream, reverse=True)
                if 2 <= g <= self.max_gen and sum(self.stream[g].values()) >= 3]

    def event_generation(self, year):
        """The generation of age to live an event as adults: median birth
        closest to twenty-five years before it."""
        best = None
        for g, b in self.gen_birth.items():
            d = abs(b - (year - 25))
            if d <= 20 and (best is None or d < best[0]):
                best = (d, g)
        return best[1] if best else None

    def marks(self, gens):
        """Events placed on generation boundaries. A label is about two columns
        wide, so an event whose column is within two of one already placed is
        dropped rather than printed on top of it (the bars figure keeps all)."""
        out, used = [], []
        for ev in self.cfg.get("events", []):
            g = self.event_generation(ev["year"])
            if g in gens and gens.index(g) > 0 and all(abs(gens.index(g) - gens.index(u)) > 2 for u in used):
                used.append(g)
                out.append((g, ev["label"]))
        return out

    def all_marks(self, gens):
        out = {}
        for ev in self.cfg.get("events", []):
            g = self.event_generation(ev["year"])
            if g in gens and g not in out:
                out[g] = ev["label"]
        return out

    # ── figures ────────────────────────────────────────────────────────────
    def streamgraph(self):
        """Composition by generation. Each generation is normalised to its own
        total, because absolute widths make the recent generations -- where a
        family's movement usually shows -- invisible. Cohort size is printed
        above each column instead."""
        gens = self.stream_gens()
        if len(gens) < 3:
            raise Skip("fewer than three generations with placed deaths at home")
        W, H, PAD_L, PAD_R, PAD_T, PAD_B = 1000, 314, 40, 40, 46, 34
        inner_h = H - PAD_T - PAD_B
        xs = [PAD_L + (W - PAD_L - PAD_R) * i / (len(gens) - 1) for i in range(len(gens))]
        lower = [PAD_T + inner_h] * len(gens)
        parts = []
        for name, _keys, color in self.pl.regions:
            upper = []
            for i, g in enumerate(gens):
                tot = sum(self.stream[g].values())
                upper.append(lower[i] - (self.stream[g][name] / tot if tot else 0) * inner_h)
            fwd = smooth(list(zip(xs, upper)))
            back = smooth(list(zip(reversed(xs), reversed(lower)))).replace("M", "L", 1)
            parts.append(f'<path d="{fwd} {back} Z" fill="{color}"/>')
            lower = upper[:]
        labels = "".join(f'<text x="{x:.1f}" y="{H - PAD_B + 15}" text-anchor="middle" '
                         f'class="ax">{g}</text>' for x, g in zip(xs, gens))
        ticks = "".join(f'<text x="{x:.1f}" y="{PAD_T - 8}" text-anchor="middle" class="ax-n">'
                        f'{sum(self.stream[g].values())}</text>' for x, g in zip(xs, gens))
        rule = ""
        for g, label in self.marks(gens):
            i = gens.index(g)
            bx = (xs[i] + xs[i - 1]) / 2
            rule += (f'<line x1="{bx:.1f}" y1="{PAD_T}" x2="{bx:.1f}" y2="{H - PAD_B}" '
                     f'stroke="var(--color-bg)" stroke-width="2"/>'
                     f'<line x1="{bx:.1f}" y1="{PAD_T}" x2="{bx:.1f}" y2="{H - PAD_B}" '
                     f'stroke="var(--color-accent)" stroke-width="1" stroke-dasharray="3 3"/>'
                     f'<text x="{bx:.1f}" y="14" text-anchor="middle" class="ax-mark">{e(label)}</text>'
                     f'<line x1="{bx:.1f}" y1="19" x2="{bx:.1f}" y2="{PAD_T - 16}" '
                     f'stroke="var(--color-accent)" stroke-width="1"/>')
        first, last = gens[0], gens[-1]
        lead = lambda g: self.stream[g].most_common(1)[0]
        f_name, f_n = lead(first)
        l_name, l_n = lead(last)
        f_pc = 100 * f_n / sum(self.stream[first].values())
        l_pc = 100 * l_n / sum(self.stream[last].values())
        svg = (f'<svg viewBox="0 0 {W} {H}" role="img" preserveAspectRatio="none" '
               f'aria-label="Where each generation died, by region, from generation {first} '
               f'to generation {last}. {e(f_name)} holds {f_pc:.0f} per cent of generation '
               f'{first}; {e(l_name)} holds {l_pc:.0f} per cent of generation {last}.">')
        body = (f"{''.join(parts)}\n      {rule}\n      {ticks}\n      {labels}\n"
                f'      <text x="{PAD_L}" y="{H - 4}" class="ax-t">deepest generation</text>\n'
                f'      <text x="{W - PAD_R}" y="{H - 4}" text-anchor="end" class="ax-t">most recent</text>')
        cap = (f"Where each generation died, as a share of that generation. The figure above "
               f"each column is how many ancestors it rests on, so the right-hand end is "
               f"thinner evidence, not a thinner family. {e(f_name)} is {f_pc:.0f}% of "
               f"generation {first}; by generation {last} the largest region is "
               f"{e(l_name)}, at {l_pc:.0f}%."
               + (" Dashed rules mark the generation of age for each event." if rule else ""))
        legend = swatches([(n, c) for n, _k, c in self.pl.regions])
        return figure(svg, body, cap, legend)

    def bars(self):
        """The streamgraph's data with exact percentages. The stream shows the
        shape; this shows the numbers."""
        gens = self.stream_gens()
        if not gens:
            raise Skip("no generation has placed deaths at home")
        marks = self.all_marks(gens)
        rows = []
        for g in gens:
            tot = sum(self.stream[g].values())
            if g in marks:
                rows.append('    <div class="drift-break"><span></span>'
                            f'<span><em>{e(marks[g])}</em></span><span></span></div>')
            segs = "".join(
                f'<span style="width:{100 * self.stream[g][n] / tot:.1f}%;background:{c}" '
                f'title="{e(n)} {100 * self.stream[g][n] / tot:.0f}%"></span>'
                for n, _k, c in self.pl.regions if self.stream[g][n])
            rows.append(f'    <div class="drift-row"><span class="drift-gen">{g}</span>'
                        f'<span class="drift-track">{segs}</span>'
                        f'<span class="drift-n">{tot}</span></div>')
        legend = swatches([(n, c) for n, _k, c in self.pl.regions])
        return ('  <div class="drift">\n'
                f'    <div class="drift-legend">{legend}</div>\n' + "\n".join(rows) + "\n  </div>")

    def sankey(self):
        """Origin against place of death, everyone included. Gaps are fixed in
        pixels rather than proportional, so a three-person origin is still a
        labelled node."""
        if len(self.immigrants) < 3:
            raise Skip("fewer than three immigrant ancestors")
        org = collections.Counter(self.pl.origin_of(r["birth_place"]) for r in self.immigrants)
        top_o = [o for o, _ in org.most_common(6)]
        dst = collections.Counter(self.pl.place_row(r["death_place"]) or "Elsewhere"
                                  for r in self.immigrants)
        top_d = [d for d, _ in dst.most_common() if d != "Elsewhere"][:6]
        flows = collections.Counter()
        for r in self.immigrants:
            o = self.pl.origin_of(r["birth_place"])
            o = o if o in top_o else "Other"
            d = self.pl.place_row(r["death_place"]) or "Elsewhere"
            d = d if d in top_d else "Elsewhere"
            flows[(o, d)] += 1
        from .places import PALETTE
        src = [(o, PALETTE[i % len(PALETTE)]) for i, o in enumerate(top_o)]
        if any(o == "Other" for o, _ in flows):
            src.append(("Other", "var(--color-neutral-400)"))
        dests = top_d + (["Elsewhere"] if any(d == "Elsewhere" for _, d in flows) else [])

        W, TOP, BOT, NODE_W, GAP = 1000, 42, 34, 12, 30
        LX, RX = 196, W - 236
        total = sum(flows.values())
        src_tot = {o: sum(n for (a, _), n in flows.items() if a == o) for o, _ in src}
        dst_tot = {d: sum(n for (_, b), n in flows.items() if b == d) for d in dests}
        usable = 560.0
        H = int(usable + TOP + BOT + GAP * (max(len(src), len(dests)) - 1))

        def stack(keys, totals):
            y, out = TOP, {}
            for k in keys:
                h = usable * totals[k] / total
                out[k] = [y, h, y]
                y += h + GAP
            return out

        L = stack([o for o, _ in src], src_tot)
        R = stack(dests, dst_tot)
        ribbons, nodes = [], []
        cx = (LX + NODE_W + RX) / 2
        for name, color in src:
            for d in dests:
                n = flows.get((name, d), 0)
                if not n:
                    continue
                h = usable * n / total
                y0, y1 = L[name][2], R[d][2]
                L[name][2] += h
                R[d][2] += h
                ribbons.append(
                    f'<path d="M {LX + NODE_W} {y0:.1f} C {cx} {y0:.1f} {cx} {y1:.1f} {RX} {y1:.1f} '
                    f'L {RX} {y1 + h:.1f} C {cx} {y1 + h:.1f} {cx} {y0 + h:.1f} {LX + NODE_W} '
                    f'{y0 + h:.1f} Z" fill="{color}" opacity="0.44"/>')
        for name, color in src:
            y, h, _ = L[name]
            ty = y + h / 2
            nodes.append(f'<rect x="{LX}" y="{y:.1f}" width="{NODE_W}" height="{max(h, 2):.1f}" fill="{color}"/>'
                         f'<text x="{LX - 12}" y="{ty:.1f}" text-anchor="end" class="sk-lab">{e(name)}</text>'
                         f'<text x="{LX - 12}" y="{ty + 14:.1f}" text-anchor="end" class="sk-n">'
                         f'{src_tot[name]} · {100 * src_tot[name] / total:.0f}%</text>')
        for d in dests:
            y, h, _ = R[d]
            ty = y + h / 2
            nodes.append(f'<rect x="{RX}" y="{y:.1f}" width="{NODE_W}" height="{max(h, 2):.1f}" '
                         f'fill="var(--color-neutral-700)"/>'
                         f'<text x="{RX + NODE_W + 12}" y="{ty:.1f}" class="sk-lab">{e(d)}</text>'
                         f'<text x="{RX + NODE_W + 12}" y="{ty + 14:.1f}" class="sk-n">{dst_tot[d]}</text>')
        big_o, big_n = org.most_common(1)[0]
        big_d = max(dests, key=lambda d: dst_tot[d])
        svg = (f'<svg viewBox="0 0 {W} {H}" role="img" preserveAspectRatio="xMidYMid meet" '
               f'aria-label="Flow of all {total} immigrant ancestors from country of birth to the '
               f'place they died. The largest origin is {e(big_o)}, {big_n} people; the commonest '
               f'place of death is {e(big_d)}.">')
        body = (f'<text x="{LX + NODE_W}" y="20" text-anchor="end" class="ax-t">born</text>'
                f'<text x="{RX}" y="20" class="ax-t">died</text>'
                + "".join(ribbons) + "".join(nodes))
        cap = (f"All {total} ancestors who were born abroad and died in {e(self.pl.home_name)}, "
               f"from the country they were born in to the place they died. "
               f"{e(big_o)} is {100 * big_n / total:.0f}% of them.")
        return figure(svg, body, cap)

    def alluvial(self):
        """Ancestral lines converging. Each generation forward roughly halves as
        marriages merge two lines into one, and the coloured bands -- lines at
        or above an immigrant, so still belonging to one crossing -- dissolve
        into a single home-born stream."""
        tree, pl = self.tree, self.pl
        tag_of = {r["pid"]: pl.crossing_of(r) for r in self.immigrants}
        tags = collections.defaultdict(set)
        for c in tree.order:
            for key in ("parent1_pid", "parent2_pid"):
                pid = tree.couples[c].get(key)
                if pid in tag_of:
                    tags[c].add(tag_of[pid])
        for c in tree.order:                  # child -> parent, so ancestors inherit
            for p, _ in tree.up.get(c, []):
                tags[p] |= tags[c]
        lines = collections.defaultdict(collections.Counter)
        placed = set()
        for c in tree.order:
            for key in ("parent1_pid", "parent2_pid"):
                pid = tree.couples[c].get(key)
                if not pid or pid in placed:
                    continue
                placed.add(pid)
                g = tree.people.get(pid, {}).get("generation")
                if g is None or g > self.max_gen:
                    continue
                t = tags[c]
                lines[g]["several" if len(t) > 1 else (next(iter(t)) if t else "home")] += 1
        gens = [g for g in sorted(lines, reverse=True) if 0 <= g <= self.max_gen]
        if len(gens) < 3 or not self.immigrants:
            raise Skip("needs three generations and at least one immigrant")
        bands = [("home", "var(--color-neutral-800)"), ("several", "var(--color-neutral-600)")]
        bands += [(c["key"], CROSSING_PALETTE[i % len(CROSSING_PALETTE)]) for i, c in enumerate(self.crossings)]
        label = {"home": f"born in {self.pl.home_name}", "several": "several crossings"}
        label.update({c["key"]: f'{c["num"]} · {c["name"]}' for c in self.crossings})
        W, H, PAD_L, PAD_R, PAD_T, PAD_B = 1000, 380, 44, 44, 44, 40
        inner = H - PAD_T - PAD_B
        xs = [PAD_L + (W - PAD_L - PAD_R) * i / (len(gens) - 1) for i in range(len(gens))]
        totals = [sum(lines[g].values()) for g in gens]
        lower = [PAD_T + inner] * len(gens)
        parts = []
        for name, color in bands:
            upper = [lower[i] - inner * lines[g].get(name, 0) / totals[i] for i, g in enumerate(gens)]
            fwd = smooth(list(zip(xs, upper)))
            back = smooth(list(zip(reversed(xs), reversed(lower)))).replace("M", "L", 1)
            parts.append(f'<path d="{fwd} {back} Z" fill="{color}" opacity="0.92"/>')
            lower = upper[:]
        counts = "".join(f'<text x="{x:.1f}" y="{PAD_T - 10}" text-anchor="middle" class="ax-n">'
                         f'{t}</text>' for x, t in zip(xs, totals))
        axis = "".join(f'<text x="{x:.1f}" y="{H - PAD_B + 16}" text-anchor="middle" class="ax">'
                       f'{g}</text>' for x, g in zip(xs, gens))
        svg = (f'<svg viewBox="0 0 {W} {H}" role="img" preserveAspectRatio="none" '
               f'aria-label="Ancestral lines converging from {max(totals)} at generation '
               f'{gens[0]} to one, coloured by the crossing each line belongs to.">')
        body = ("".join(parts) + counts + axis
                + f'<text x="{PAD_L}" y="{H - 6}" class="ax-t">{max(totals)} separate lines</text>'
                + f'<text x="{W - PAD_R}" y="{H - 6}" text-anchor="end" class="ax-t">one person</text>')
        cap = (f"Every ancestral line the record can reach, as a share of its generation. "
               f"The figures along the top count the separate lines: <b>{max(totals)} at "
               f"generation {gens[0]}</b>, because every marriage turns two lines into one. "
               f"Colours are lines that still belong to a single crossing, meaning people at "
               f"or above an immigrant; <em>several</em> is a line that feeds more than one.")
        legend = swatches([(label[n], c) for n, c in bands if any(lines[g].get(n) for g in gens)])
        return figure(svg, body, cap, legend)

    def crossings_chart(self):
        """When each crossing happened, and how big it was, kept apart."""
        cs = [c for c in self.crossings if self.counts.get(c["key"])]
        if not cs:
            raise Skip("no immigrant ancestors")
        W, PAD_L, PAD_R, ROW = 1000, 26, 26, 50
        lo = (min(c["start"] for c in cs) - 20) // 50 * 50
        hi = -(-(max(c["end"] for c in cs) + 20) // 50) * 50
        span = W - PAD_L - PAD_R
        x = lambda yr: PAD_L + span * (yr - lo) / (hi - lo)
        total = sum(self.counts[c["key"]] for c in cs)
        rows, y = [], 18
        for c in cs:
            n = self.counts[c["key"]]
            x1, x2 = x(c["start"]), x(c["end"])
            yrs = f'{"c. " if c["estimated"] else ""}{c["start"]}–{c["end"]}'
            if x1 > PAD_L + span * 0.62:
                lab = (f'<text x="{x2:.1f}" y="0" text-anchor="end" class="cx-lab">'
                       f'{e(c["num"])} · {e(c["name"])}<tspan class="cx-yr" dx="10">{yrs}</tspan></text>')
                cnt = f'<text x="{x1 - 9:.1f}" y="19" text-anchor="end" class="cx-num">{n}</text>'
            else:
                lab = (f'<text x="{x1:.1f}" y="0" class="cx-lab">{e(c["num"])} · {e(c["name"])}'
                       f'<tspan class="cx-yr" dx="10">{yrs}</tspan></text>')
                cnt = f'<text x="{x2 + 9:.1f}" y="19" class="cx-num">{n}</text>'
            rows.append(f'<g transform="translate(0,{y})">{lab}<rect x="{x1:.1f}" y="8" '
                        f'width="{max(x2 - x1, 3):.1f}" height="14" rx="1" '
                        f'fill="var(--color-accent-600)"/>{cnt}</g>')
            y += ROW
        axis_y = y + 2
        axis = "".join(f'<text x="{x(t):.1f}" y="{axis_y + 14}" text-anchor="middle" class="ax">{t}</text>'
                       for t in range(lo, hi + 1, 50))
        bar_y, sx, seg = axis_y + 44, PAD_L, []
        biggest = max(cs, key=lambda c: self.counts[c["key"]])
        for c in cs:
            w = span * self.counts[c["key"]] / total
            shade = "var(--color-neutral-800)" if c is biggest else "var(--color-accent-600)"
            seg.append(f'<rect x="{sx:.2f}" y="{bar_y}" width="{max(w, 1.0):.2f}" height="17" fill="{shade}"/>')
            if w > 90:
                seg.append(f'<text x="{sx + 10:.1f}" y="{bar_y + 12}" class="cx-in">'
                           f'{e(c["num"])} · {100 * self.counts[c["key"]] / total:.0f}%</text>')
            sx += w
        H = bar_y + 26
        svg = (f'<svg viewBox="0 0 {W} {H}" role="img" preserveAspectRatio="xMidYMid meet" '
               f'aria-label="The {len(cs)} crossings on a year axis from {lo} to {hi}, with a '
               f'stacked bar showing each one\'s share of all {total} immigrant ancestors.">')
        body = ("".join(rows)
                + f'<line x1="{PAD_L}" y1="{axis_y}" x2="{W - PAD_R}" y2="{axis_y}" '
                  f'stroke="var(--color-divider)" stroke-width="1"/>' + axis
                + f'<text x="{PAD_L}" y="{bar_y - 9}" class="ax-t">share of all {total} crossings</text>'
                + "".join(seg))
        est = any(c["estimated"] for c in cs)
        cap = (f"Above, when each crossing happened. Below, the same {len(cs)} as a share of all "
               f"{total} people who made one. "
               + ("Spans marked c. are estimated from the immigrants themselves (arrival "
                  "taken as age twenty) and should be replaced by dates the research "
                  "establishes." if est else ""))
        return figure(svg, body, cap)

    def crossings_table(self):
        """The crossings as a table: the numbers behind the figures, for readers
        and for print."""
        cs = [c for c in self.crossings if self.counts.get(c["key"])]
        if not cs:
            raise Skip("no immigrant ancestors")
        rows = []
        for c in cs:
            people = [r for r in self.immigrants if self.pl.crossing_of(r) == c["key"]]
            origins = collections.Counter(self.pl.origin_of(r["birth_place"]) for r in people)
            landed = collections.Counter(self.pl.place_row(r["death_place"]) for r in people)
            landed.pop(None, None)
            yrs = f'{"c. " if c["estimated"] else ""}{c["start"]}–{c["end"]}'
            rows.append(f'        <tr><td>{e(c["num"])}</td><td>{e(c["name"])}</td><td>{yrs}</td>'
                        f'<td>{e(", ".join(o for o, _ in origins.most_common(3)))}</td>'
                        f'<td class="num">{len(people)}</td>'
                        f'<td>{e(" · ".join(d for d, _ in landed.most_common(2)))}</td></tr>')
        return "\n".join([
            '  <div class="table-wrap">', '    <table class="table">',
            f'      <caption>Ancestors born abroad who died in {e(self.pl.home_name)}, by crossing</caption>',
            '      <thead><tr><th scope="col">№</th><th scope="col">Crossing</th><th scope="col">Years</th>'
            '<th scope="col">Origin</th><th scope="col">People</th><th scope="col">Died mostly in</th></tr></thead>',
            "      <tbody>", *rows, "      </tbody>", "    </table>", "  </div>"])

    def stats(self):
        """Headline figures for the stats strip."""
        first = min((c["start"] for c in self.crossings if self.counts.get(c["key"])), default=None)
        return {"immigrants": len(self.immigrants), "first_arrival": first,
                "crossings": sum(1 for c in self.crossings if self.counts.get(c["key"]))}


def build(cfg, tree, places):
    m = Migration(cfg, tree, places)
    return m, {"stream": m.streamgraph, "bars": m.bars, "sankey": m.sankey,
               "alluvial": m.alluvial, "crossings": m.crossings_chart,
               "crossings_table": m.crossings_table}
