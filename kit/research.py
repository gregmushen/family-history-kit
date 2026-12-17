"""The research layer: sources, findings, and a dossier per person.

The tree is what other people have entered. The research layer is what you
have established: a claim, a verdict, the reasoning, and the sources actually
consulted -- including the ones that refute it. Each finding stores the
person's fingerprint when it was made, so `fhk research recheck` surfaces it
again when someone changes that person in the shared tree.
"""
import collections
import datetime
import os
import sqlite3

from .config import KIT, load as load_config
from .tree import is_living, lifespan, load as load_tree

VERDICTS = ("documented", "supported", "tradition", "unproven", "unresolved", "refuted")
KINDS = ("book", "newspaper", "archive", "plaque", "photograph", "deed", "memorial",
         "database", "website", "manuscript")
RELIABILITY = ("primary", "derivative", "authored", "user-contributed")
ROLES = ("supports", "refutes", "conflicts", "context")
SECTIONS = ("people", "dates", "faces", "legends", "conflicts", "unproven")
EXTRA_COLS = ["provenance", "section", "title", "note_label", "note"]


def _rw(cfg):
    if not os.path.exists(cfg.db_path):
        raise SystemExit(f"no database at {cfg.db_path}; export the tree first")
    con = sqlite3.connect(cfg.db_path)
    con.row_factory = sqlite3.Row
    return con


def init(start=None):
    cfg = load_config(start)
    con = _rw(cfg)
    with open(os.path.join(KIT, "findings-schema.sql"), encoding="utf-8") as f:
        con.executescript(f.read())
    have = {r["name"] for r in con.execute("PRAGMA table_info(fs_findings)")}
    for col in EXTRA_COLS:
        if col not in have:
            con.execute(f"ALTER TABLE fs_findings ADD COLUMN {col} TEXT")
    con.commit()
    n = con.execute("SELECT COUNT(*) FROM fs_findings").fetchone()[0]
    s = con.execute("SELECT COUNT(*) FROM fs_sources").fetchone()[0]
    con.close()
    print(f"  research tables ready · {n} findings, {s} sources")


def fingerprint(con, pid):
    r = con.execute("SELECT name, lifespan, source_count, memory_count FROM fs_persons WHERE pid=?",
                    (pid,)).fetchone()
    if not r:
        return None
    return f"{r['name']}|{r['lifespan'] or ''}|{r['source_count'] or 0}|{r['memory_count'] or 0}"


def add_source(a):
    cfg = load_config()
    con = _rw(cfg)
    slug = a.slug or "-".join("".join(ch if ch.isalnum() else " " for ch in a.title.lower()).split())[:60]
    con.execute("INSERT INTO fs_sources (slug, title, creator, year, kind, reliability, url, repository, "
                "retrieved_at) VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(slug) DO UPDATE SET title=excluded.title, "
                "creator=excluded.creator, year=excluded.year, kind=excluded.kind, "
                "reliability=excluded.reliability, url=excluded.url, repository=excluded.repository",
                (slug, a.title, a.creator, a.year, a.kind, a.reliability, a.url, a.repository,
                 datetime.date.today().isoformat()))
    con.commit()
    sid = con.execute("SELECT source_id FROM fs_sources WHERE slug=?", (slug,)).fetchone()[0]
    con.close()
    print(f"  source {sid} · {slug}")


def add_finding(a):
    cfg = load_config()
    con = _rw(cfg)
    fp = fingerprint(con, a.pid) if a.pid else None
    if a.pid and fp is None:
        raise SystemExit(f"{a.pid} is not in the database")
    cur = con.execute(
        "INSERT INTO fs_findings (subject_kind, pid, pid2, subject_label, claim, verdict, reasoning, field, "
        "tree_value, our_value, fingerprint, established_at, provenance, section, title, note_label, note) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (a.kind, a.pid, a.pid2, a.label, a.claim, a.verdict, a.reasoning, a.field, a.tree_value,
         a.our_value, fp, datetime.date.today().isoformat(), a.provenance, a.section, a.title,
         a.note_label, a.note))
    fid = cur.lastrowid
    for spec in a.source or []:
        slug, _, rest = spec.partition(":")
        role, _, locator = rest.partition(":")
        row = con.execute("SELECT source_id FROM fs_sources WHERE slug=?", (slug,)).fetchone()
        if not row:
            con.rollback()
            raise SystemExit(f"no source with slug {slug!r}; add it first with `fhk source add`")
        con.execute("INSERT INTO fs_finding_sources (finding_id, source_id, role, locator) VALUES (?,?,?,?)",
                    (fid, row[0], role or "supports", locator or None))
    if a.supersedes:
        con.execute("UPDATE fs_findings SET superseded_by=? WHERE finding_id=?", (fid, a.supersedes))
    con.commit()
    con.close()
    print(f"  finding {fid} · {a.verdict}" + (f" · ruled-out/{a.section}" if a.section else ""))


def list_findings(a):
    cfg = load_config()
    con = _rw(cfg)
    q = ("SELECT f.finding_id, f.verdict, f.section, COALESCE(f.title, f.subject_label, p.name) AS who, f.claim "
         "FROM fs_findings f LEFT JOIN fs_persons p USING (pid) WHERE f.superseded_by IS NULL")
    args = []
    if a.pid:
        q += " AND (f.pid=? OR f.pid2=?)"
        args += [a.pid, a.pid]
    for r in con.execute(q + " ORDER BY f.finding_id", args):
        print(f"  {r['finding_id']:>4}  {r['verdict']:<10} {(r['section'] or '-'):<9} {r['who'] or ''}: {r['claim']}")
    con.close()


def recheck(_a=None):
    cfg = load_config()
    con = _rw(cfg)
    rows = con.execute("SELECT * FROM fs_needs_recheck").fetchall()
    if not rows:
        print("  no finding's subject has changed in the tree since it was checked")
    for r in rows:
        print(f"  {r['finding_id']:>4} {r['pid']} {r['verdict']}: {r['claim']}\n"
              f"       was {r['checked_against']}\n       now {r['current_fingerprint']}")
    con.close()


# ── a dossier for one person ──────────────────────────────────────────────
def person(a):
    cfg = load_config()
    t = load_tree(cfg)
    p = t.people.get(a.pid)
    if not p:
        raise SystemExit(f"{a.pid} is not in the database")
    if is_living(p) and not a.allow_living:
        raise SystemExit(f"{a.pid} is a living person; the kit does not produce dossiers for the living")
    down = collections.defaultdict(list)
    for child, ups in t.up.items():
        for parent, via in ups:
            down[parent].append((child, via))

    def name(pid):
        q = t.people.get(pid)
        if not q:
            return pid or "?"
        if is_living(q):
            return "(living)"
        return f"{q['name']} ({q.get('lifespan') or '?'}) {pid}"

    out = [f"# {p['name']}  ({p.get('lifespan') or '?'})", "",
           f"- FamilySearch: https://www.familysearch.org/tree/person/details/{a.pid}",
           f"- Born: {p.get('birth_date') or '?'} · {p.get('birth_place') or '?'}",
           f"- Died: {p.get('death_date') or '?'} · {p.get('death_place') or '?'}",
           f"- Generation {p.get('generation')}, {t.side_of(a.pid) or 'not on either side'} · "
           f"{p.get('source_count') or 0} sources, {p.get('memory_count') or 0} memories attached in the tree"]
    for cid in t.member_of.get(a.pid, []):
        c = t.couples[cid]
        spouse = c["parent2_pid"] if c["parent1_pid"] == a.pid else c["parent1_pid"]
        out.append(f"- Spouse: {name(spouse) if spouse else 'none recorded'}")
        for child_couple, via in down.get(cid, []):
            cc = t.couples.get(child_couple, {})
            kid = cc.get("parent1_pid") if via == "parent1" else cc.get("parent2_pid")
            out.append(f"  - child: {name(kid)}")
    parents = []
    for cid in t.member_of.get(a.pid, []):
        c = t.couples[cid]
        via = "parent1" if c["parent1_pid"] == a.pid else "parent2"
        parents += [pc for pc, v in t.up.get(cid, []) if v == via]
    for pc in dict.fromkeys(parents):
        c = t.couples.get(pc, {})
        out.append(f"- Parents: {name(c.get('parent1_pid'))} & {name(c.get('parent2_pid'))}")
    chain = t.descent(a.pid)
    if chain:
        named = [q for q in chain if not is_living(q)]
        out += ["", f"## Line to the present ({len(chain)} generations)", ""]
        out += [f"{i + 1}. {q['name']} ({q.get('lifespan') or '?'}) {q['pid']}" for i, q in enumerate(named)]
        if len(chain) > len(named):
            out.append(f"{len(named) + 1}. …then {len(chain) - len(named)} living generation(s), not named")
    else:
        out += ["", "Not on a traced line of descent to the subject: a relative, not an ancestor."]
    if t.has_findings:
        con = _rw(cfg)
        rows = con.execute("SELECT finding_id, verdict, claim, reasoning FROM fs_findings "
                           "WHERE (pid=? OR pid2=?) AND superseded_by IS NULL", (a.pid, a.pid)).fetchall()
        con.close()
        if rows:
            out += ["", "## Findings already recorded", ""]
            out += [f"- [{r['finding_id']}] **{r['verdict']}**: {r['claim']} — {r['reasoning']}" for r in rows]
    print("\n".join(out))
