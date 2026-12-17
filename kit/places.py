"""Place classification, driven entirely by the project's configuration.

FamilySearch standardises places as comma-separated parts, most specific
first: "Newbury, Essex, Massachusetts, United States". Matching is done on
those parts rather than on substrings, because substrings lie: "Down" is in
"Downham, Norfolk", "Kansas" is in "Arkansas", and "Washington" is a county in
thirty states.
"""
import collections
import statistics

from .tree import lifespan

PALETTE = ["var(--color-neutral-800)", "var(--color-accent-600)", "var(--color-neutral-500)",
           "var(--color-accent-300)", "var(--color-accent-800)", "var(--color-neutral-400)",
           "var(--color-accent-400)", "var(--color-neutral-600)", "var(--color-accent-200)"]


def parts(place):
    return [p.strip().lower() for p in (place or "").split(",") if p.strip()]


def _part_match(part, key):
    return part == key or part.startswith(key + " ")


class Places:
    def __init__(self, cfg):
        home = cfg["home"]
        self.home_name = home.get("name", "home")
        self.home_keys = [k.lower() for k in home.get("places", [])]
        self.bbox = home.get("bbox") or [-90, 90, -180, 180]
        self.earliest = int(home.get("earliest_year", 0) or 0)
        self.born_after = int(home.get("immigrant_born_after", 0) or 0)

        self.origins = [{"name": o["name"],
                         "match": [m.lower() for m in o.get("match", [])],
                         "contains": [c.lower() for c in o.get("contains", [])],
                         "within": [w.lower() for w in o.get("within", [])]}
                        for o in cfg.get("origins", [])]
        groups = cfg.get("origin_groups", {}) or {}
        self.group_of = {o: g for g, members in groups.items() for o in members}

        self.regions = [(r["name"], [p.lower() for p in r.get("places", [])],
                         r.get("color") or PALETTE[i % len(PALETTE)])
                        for i, r in enumerate(cfg.get("regions", []))]
        self.place_rows = [(p["name"], [m.lower() for m in p.get("match", [])])
                           for p in cfg.get("places", [])]
        self.gap_rules = cfg.get("gap_rules", []) or []
        self._crossing_cfg = cfg.get("crossings", []) or []
        self.crossings = None       # resolved by resolve_crossings()

    # ── home ───────────────────────────────────────────────────────────────
    def in_home(self, place):
        return any(_part_match(p, k) for p in parts(place) for k in self.home_keys)

    def in_home_coords(self, lat, lon):
        if lat is None or lon is None:
            return False
        a, b, c, d = self.bbox
        return a < lat < b and c < lon < d

    # ── origins ────────────────────────────────────────────────────────────
    def origin_of(self, place):
        """The origin rule a birthplace abroad matches, or "Elsewhere"."""
        if not place:
            return None
        ps = parts(place)
        low = place.lower()
        for o in self.origins:
            if o["within"] and not any(_part_match(p, w) for p in ps for w in o["within"]):
                continue
            if any(_part_match(p, m) for p in ps for m in o["match"]):
                return o["name"]
            if any(c in low for c in o["contains"]):
                return o["name"]
        return "Elsewhere"

    def group(self, origin):
        return self.group_of.get(origin, origin)

    # ── home regions ───────────────────────────────────────────────────────
    def _scan(self, place, rules):
        """First rule matching a part, reading from the general end of the place."""
        for p in reversed(parts(place)):
            for rule in rules:
                if any(_part_match(p, k) for k in rule[1]):
                    return rule[0]
        return None

    def region_of(self, place):
        return self._scan(place, self.regions)

    def place_row(self, place):
        return self._scan(place, self.place_rows)

    # ── immigrants ─────────────────────────────────────────────────────────
    def is_immigrant(self, p):
        """Born abroad, died at home, at a date that can be true."""
        bp, dp = p.get("birth_place"), p.get("death_place")
        if not bp or self.in_home(bp) or not dp or not self.in_home(dp):
            return False
        born, died = lifespan(p)
        if died and died < self.earliest:
            return False
        if born and born < self.born_after:
            return False
        return True

    def resolve_crossings(self, immigrants):
        """The configured crossings, or one per origin group derived from the data.

        A derived crossing is dated from its own immigrants: an arrival is
        estimated as age twenty, or the death year if that comes first, and the
        span is the 10th to 90th percentile of those estimates. That is labelled
        an estimate wherever it is printed.
        """
        if self._crossing_cfg:
            out = []
            for i, c in enumerate(self._crossing_cfg):
                out.append({"key": c.get("key") or c["name"], "num": c.get("num") or roman(i + 1),
                            "name": c["name"], "start": c.get("start"), "end": c.get("end"),
                            "origins": c.get("origins", []), "born_from": c.get("born_from"),
                            "estimated": False})
        else:
            by = collections.defaultdict(list)
            for p in immigrants:
                by[self.group(self.origin_of(p["birth_place"]))].append(p)
            # Groups too small to be a migration of their own are folded into
            # one, or a single Swiss ancestor becomes a "crossing".
            floor = max(3, len(immigrants) * 0.01)
            small = sorted(g for g in by if len(by[g]) < floor)
            big = [g for g in by if g not in small]
            ordered = sorted(big, key=lambda g: (statistics.median(arrival(p) or 9999 for p in by[g]), g))
            out = []
            for i, g in enumerate(ordered):
                out.append({"key": g, "num": roman(i + 1), "name": g, "origins": [g],
                            "born_from": None, "estimated": True,
                            "start": None, "end": None})
            if small:
                out.append({"key": "Other origins", "num": roman(len(out) + 1),
                            "name": "Other origins", "origins": small, "born_from": None,
                            "estimated": True, "start": None, "end": None})
        self.crossings = out
        for c in out:
            if c["start"] is None or c["end"] is None:
                arr = sorted(a for a in (arrival(p) for p in immigrants
                                         if self.crossing_of(p) == c["key"]) if a)
                if arr:
                    c["start"] = c["start"] or (arr[int(len(arr) * 0.1)] // 5 * 5)
                    c["end"] = c["end"] or (-(-arr[min(int(len(arr) * 0.9), len(arr) - 1)] // 5) * 5)
                    if c["end"] <= c["start"]:
                        c["end"] = c["start"] + 5
                    c["estimated"] = True
        return out

    def crossing_of(self, p):
        if self.crossings is None:
            raise RuntimeError("resolve_crossings() first")
        born, _ = lifespan(p)
        origin = self.origin_of(p.get("birth_place"))
        grp = self.group(origin)
        for c in self.crossings:
            if c["born_from"] and born and born >= c["born_from"]:
                return c["key"]
        for c in self.crossings:
            if c["born_from"]:
                continue
            if origin in c["origins"] or grp in c["origins"]:
                return c["key"]
        return None

    # ── inference for lines that stop at home ──────────────────────────────
    def classify_gap(self, p):
        blob_parts = parts(p.get("birth_place")) + parts(p.get("death_place"))
        surname = (p.get("name") or "").split()[-1] if p.get("name") else ""
        born, _ = lifespan(p)
        for r in self.gap_rules:
            keys = [k.lower() for k in r.get("places", [])]
            if keys and not any(_part_match(bp, k) for bp in blob_parts for k in keys):
                continue
            if r.get("born_before") and not (born and born < r["born_before"]):
                continue
            if r.get("surnames") and surname not in r["surnames"]:
                continue
            return r["origin"], r.get("label", r["origin"])
        if not blob_parts:
            return None, "no place recorded at all"
        return None, "origin unclear"


def arrival(p):
    born, died = lifespan(p)
    if born and died:
        return min(born + 20, died)
    return died or (born + 20 if born else None)


def roman(n):
    vals = [(10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
    out = ""
    for v, s in vals:
        while n >= v:
            out += s
            n -= v
    return out
