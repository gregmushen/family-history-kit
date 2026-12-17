"""The FamilySearch mirror, read once and shared by every generator.

The CLI stores the tree as couples joined by edges:

  fs_persons   one row per person
  fs_couples   couple_id "P1_P2" (or "P1_" for a person with no recorded spouse)
  fs_edges     child_couple_id -> parent_couple_id, via parent1 | parent2

`via` says which member of the child couple the parents belong to. The root
couple is the subject alone, "PID_"; its parents' couple is where the two sides
of the family meet.
"""
import collections
import re
import sqlite3

YEAR_RE = re.compile(r"\b(1[0-9]\d\d|20\d\d)\b")


def connect(path):
    """Read-only if possible, plain read-write if not.

    A WAL database needs a -shm file, and SQLite cannot create one through a
    mode=ro handle. After the CLI exits cleanly it checkpoints and removes -shm,
    so mode=ro then fails with "unable to open database file" even though the
    file is readable. Fall back rather than die; nothing here writes.
    """
    try:
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        con.execute("SELECT 1 FROM sqlite_master LIMIT 1")
    except sqlite3.OperationalError:
        con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    return con


def first_year(*values):
    for v in values:
        m = YEAR_RE.findall(v or "")
        if m:
            return int(m[0])
    return None


def lifespan(p):
    """(born, died) as years.

    The lifespan string is positional -- "1687-1687", "-1600", "1840-Deceased"
    -- so it is split on the dash rather than scanned. Reading the first year
    found as the birth year turns every record that carries only a death year
    into somebody who died aged zero.
    """
    text = p.get("lifespan") or ""
    left, sep, right = text.partition("–")
    if not sep:
        left, _, right = text.partition("-")
    born = first_year(p.get("birth_date")) or first_year(left)
    died = first_year(p.get("death_date")) or first_year(right)
    return born, died


def is_living(p):
    return bool(p.get("living")) or "Living" in (p.get("lifespan") or "")


class Tree:
    def __init__(self, db_path, root=""):
        self.db_path = db_path
        con = connect(db_path)
        cols = {r["name"] for r in con.execute("PRAGMA table_info(fs_persons)")}
        if not cols:
            raise SystemExit(f"{db_path} has no fs_persons table. Run the export first:\n"
                             "  fhk fs tree export --deep  &&  fhk fs tree hydrate --all")
        want = ["pid", "name", "gender", "lifespan", "living", "generation", "source_count",
                "memory_count", "birth_date", "death_date", "birth_place", "death_place",
                "birth_lat", "birth_lon", "death_lat", "death_lon", "portrait_url"]
        sel = ", ".join(c if c in cols else f"NULL AS {c}" for c in want)
        self.people = {r["pid"]: dict(r) for r in con.execute(
            f"SELECT {sel} FROM fs_persons WHERE COALESCE(deleted, 0) = 0")}
        self.couples = {r["couple_id"]: dict(r) for r in con.execute(
            "SELECT couple_id, parent1_pid, parent2_pid, generation FROM fs_couples")}
        self.up = collections.defaultdict(list)
        for r in con.execute("SELECT child_couple_id, parent_couple_id, via FROM fs_edges"):
            if r["child_couple_id"] in self.couples and r["parent_couple_id"] in self.couples:
                self.up[r["child_couple_id"]].append((r["parent_couple_id"], r["via"]))
        for v in self.up.values():
            v.sort()
        self.has_findings = bool(con.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='fs_findings'").fetchone())
        con.close()

        self.root_pid = root or self._detect_root()
        self.root_couple = self._root_couple()
        parents = self.up.get(self.root_couple, [])
        self.parents_couple = parents[0][0] if parents else None

        self.member_of = collections.defaultdict(list)
        for cid, c in self.couples.items():
            for key in ("parent1_pid", "parent2_pid"):
                if c.get(key):
                    self.member_of[c[key]].append(cid)

        self.prev = self._walk_down_map()
        self.order = list(self.prev)          # couples, nearest the root first
        self.ancestors = set()
        for cid in self.order:
            for key in ("parent1_pid", "parent2_pid"):
                pid = self.couples[cid].get(key)
                if pid:
                    self.ancestors.add(pid)
        self.ancestors.discard(self.root_pid)
        self.father_side, self.mother_side = self._sides()

    # ── the root ───────────────────────────────────────────────────────────
    def _detect_root(self):
        gen0 = [pid for pid, p in self.people.items() if p.get("generation") == 0]
        if len(gen0) == 1:
            return gen0[0]
        if not gen0:
            raise SystemExit("no person at generation 0 in the database; set [tree] root "
                             "in family.toml to the subject's FamilySearch ID")
        raise SystemExit("several people at generation 0 (" + ", ".join(sorted(gen0)[:5])
                         + "); set [tree] root in family.toml")

    def _root_couple(self):
        # The subject alone is "PID_". If the export anchored on a couple
        # instead, use whichever couple holds the root and has parents.
        alone = f"{self.root_pid}_"
        if alone in self.couples:
            return alone
        for cid, c in self.couples.items():
            if self.root_pid in (c.get("parent1_pid"), c.get("parent2_pid")) and self.up.get(cid):
                return cid
        raise SystemExit(f"root {self.root_pid} is in no couple with recorded parents")

    def _walk_down_map(self):
        """Breadth-first up the tree; prev[couple] = (child couple, via)."""
        prev = {self.root_couple: None}
        queue = collections.deque([self.root_couple])
        while queue:
            child = queue.popleft()
            for parent, via in self.up.get(child, []):
                if parent not in prev:
                    prev[parent] = (child, via)
                    queue.append(parent)
        return prev

    def _climb(self, starts):
        seen, queue, people = set(starts), collections.deque(starts), {}
        depth = {c: 1 for c in starts}
        while queue:
            cur = queue.popleft()
            c = self.couples.get(cur, {})
            for key in ("parent1_pid", "parent2_pid"):
                pid = c.get(key)
                if pid and depth[cur] < people.get(pid, 10 ** 6):
                    people[pid] = depth[cur]
            for parent, _ in self.up.get(cur, []):
                if parent not in seen:
                    seen.add(parent)
                    depth[parent] = depth[cur] + 1
                    queue.append(parent)
        return people, {c: depth[c] for c in seen}

    def parent_starts(self):
        """The couples above the father (parent1) and the mother (parent2)."""
        if not self.parents_couple:
            return [], []
        ups = self.up.get(self.parents_couple, [])
        return ([p for p, via in ups if via == "parent1"],
                [p for p, via in ups if via == "parent2"])

    def _sides(self):
        dad_starts, mom_starts = self.parent_starts()
        dad, _ = self._climb(dad_starts)
        mom, _ = self._climb(mom_starts)
        pc = self.couples.get(self.parents_couple or "", {})
        dad = set(dad) | ({pc["parent1_pid"]} if pc.get("parent1_pid") else set())
        mom = set(mom) | ({pc["parent2_pid"]} if pc.get("parent2_pid") else set())
        return dad, mom

    def side_of(self, pid):
        """father / mother / both / None.

        A person can be on both sides -- that is pedigree collapse -- so this
        returns three answers, not two.
        """
        d, m = pid in self.father_side, pid in self.mother_side
        if d and m:
            return "both"
        if d:
            return "father"
        return "mother" if m else None

    # ── descent ────────────────────────────────────────────────────────────
    def descent(self, pid):
        """The line from pid down to the root, as a list of person dicts, or None."""
        reachable = [c for c in self.member_of.get(pid, []) if c in self.prev]
        if not reachable:
            return None
        cur, chain = reachable[0], []
        while self.prev[cur] is not None:
            child_couple, via = self.prev[cur]
            heir = self.couples[child_couple]["parent1_pid" if via == "parent1" else "parent2_pid"]
            if heir and heir in self.people:
                chain.append(self.people[heir])
            cur = child_couple
        return chain

    def ancestor_rows(self):
        """Every ancestor of the root, as person dicts, in a fixed order.

        Sorted, because the ancestors are a set and Python varies set order per
        process: draw from it directly and every build reshuffles the figures,
        so `fhk build --check` never passes."""
        return [self.people[p] for p in sorted(self.ancestors) if p in self.people]

    def living_names(self, direct_only=True):
        """Names of living people, for the check that keeps them off the page."""
        pool = (self.ancestors | {self.root_pid}) if direct_only else set(self.people)
        return sorted({self.people[p]["name"] for p in pool
                       if p in self.people and is_living(self.people[p])
                       and self.people[p].get("name")})


_cache = {}


def load(cfg):
    key = (cfg.db_path, cfg["tree"].get("root") or "")
    if key not in _cache:
        import os
        if not os.path.exists(cfg.db_path):
            raise SystemExit(f"no database at {cfg.db_path}\n"
                             "Export the tree first:  fhk fs tree export --deep")
        _cache[key] = Tree(*key)
    return _cache[key]
