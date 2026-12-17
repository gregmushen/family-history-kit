"""A small, entirely fictional family tree in the exporter's schema.

    python3 tests/sample_tree.py path/to/data.db

Eight generations of invented people: a living subject and parents, a line
that crosses from England in the 1630s, one from the Rhineland in the 1730s,
one from Ireland in the 1850s, a westward drift, and one couple who appear on
both sides of the family. Enough to exercise every figure without a
FamilySearch account. Any resemblance to real people is coincidence.
"""
import random
import sqlite3
import sys

SCHEMA = """
-- The exporter's own layout (cli/internal/store/familysearch_migrations.go),
-- plus the place columns hydrate adds, so `fhk fs` commands work on the sample.
CREATE TABLE fs_persons (pid TEXT PRIMARY KEY, name TEXT, gender TEXT, lifespan TEXT,
  living INTEGER DEFAULT 0, skeleton INTEGER DEFAULT 0, deleted INTEGER DEFAULT 0,
  read_only INTEGER DEFAULT 0, source_count INTEGER DEFAULT 0, memory_count INTEGER DEFAULT 0,
  note_count INTEGER DEFAULT 0, discussion_count INTEGER DEFAULT 0,
  collaborate_count INTEGER DEFAULT 0, has_record_hints INTEGER DEFAULT 0,
  portrait_url TEXT, tree_type TEXT, generation INTEGER, first_seen TEXT, last_seen TEXT,
  data TEXT,
  birth_date TEXT, birth_place TEXT, birth_lat REAL, birth_lon REAL,
  death_date TEXT, death_place TEXT, death_lat REAL, death_lon REAL);
CREATE TABLE fs_couples (couple_id TEXT PRIMARY KEY, parent1_pid TEXT, parent2_pid TEXT,
  generation INTEGER, first_seen TEXT);
CREATE TABLE fs_edges (child_couple_id TEXT NOT NULL, parent_couple_id TEXT NOT NULL,
  via TEXT NOT NULL, PRIMARY KEY (child_couple_id, parent_couple_id, via));
"""

PLACES = {
    "essex_eng": ("Braintree, Essex, England", 51.88, 0.55),
    "suffolk_eng": ("Groton, Suffolk, England", 52.03, 0.86),
    "pfalz": ("Mutterstadt, Pfalz, Germany", 49.44, 8.36),
    "cork": ("Skibbereen, Cork, Ireland", 51.55, -9.27),
    "ma": ("Dedham, Norfolk, Massachusetts, United States", 42.24, -71.17),
    "ma2": ("Ipswich, Essex, Massachusetts, United States", 42.68, -70.84),
    "ct": ("Hartford, Hartford, Connecticut, United States", 41.76, -72.69),
    "ny": ("Schoharie, Schoharie, New York, United States", 42.66, -74.31),
    "pa": ("Lancaster, Lancaster, Pennsylvania, United States", 40.04, -76.31),
    "oh": ("Marietta, Washington, Ohio, United States", 39.42, -81.45),
    "il": ("Galesburg, Knox, Illinois, United States", 40.95, -90.37),
    "ia": ("Iowa City, Johnson, Iowa, United States", 41.66, -91.53),
    "or": ("Salem, Marion, Oregon, United States", 44.94, -123.03),
    "ca": ("Sacramento, Sacramento, California, United States", 38.58, -121.49),
}
GIVEN_M = ["John", "Samuel", "Thomas", "Josiah", "Ebenezer", "Nathaniel", "Elijah", "Henry",
           "Johann", "Peter", "Michael", "Patrick", "James", "William", "Amos", "Reuben"]
GIVEN_F = ["Mary", "Sarah", "Hannah", "Abigail", "Mercy", "Lydia", "Rebecca", "Ruth",
           "Anna", "Catharina", "Bridget", "Margaret", "Elizabeth", "Eunice", "Lucy", "Clara"]
SURN = ["Ashdown", "Brewerton", "Calloway", "Dunmore", "Eastbrook", "Fennimore", "Gaskell",
        "Holloway", "Ingersby", "Jessop", "Kettering", "Lockridge", "Merriweather", "Northcott",
        "Oakhurst", "Pellingham", "Quarrington", "Rothwell", "Stansby", "Thornbury", "Upworth",
        "Vexley", "Wetherell", "Yardley", "Zellner", "Haupt", "Ritterbach", "Kessler",
        "O'Hanlon", "Dorsey", "Byrne", "Callan"]

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]


def date(rng, year):
    return f"{rng.randint(1, 28)} {rng.choice(MONTHS)} {year}"


def build(path, seed=7):
    rng = random.Random(seed)
    con = sqlite3.connect(path)
    con.executescript(SCHEMA)
    n = [0]

    def pid():
        n[0] += 1
        return f"ZZ{n[0]:02d}-{rng.randint(100, 999)}"

    def place_for(gen, side_hint):
        # Deep generations in New England / Pennsylvania; recent ones west.
        if gen >= 6:
            return rng.choice(["ma", "ma2", "ct"] if side_hint != "g" else ["pa", "ny"])
        if gen == 5:
            return rng.choice(["ct", "ma", "ny", "pa"])
        if gen == 4:
            return rng.choice(["oh", "ny", "pa"])
        if gen == 3:
            return rng.choice(["il", "oh", "ia"])
        return rng.choice(["or", "ca", "ia"])

    def add(gen, gender, surname, born, died, bkey, dkey, living=False, src=None):
        p = pid()
        given = rng.choice(GIVEN_M if gender == "MALE" else GIVEN_F)
        if living:  # names no ancestor can have, so the living check stays quiet
            given = rng.choice(["Rowan", "Avery", "Quinn"])
        bp, blat, blon = PLACES[bkey]
        if living:
            con.execute("INSERT INTO fs_persons (pid, name, gender, lifespan, living, generation) "
                        "VALUES (?,?,?,?,1,?)", (p, f"{given} {surname}", gender, f"{born}–Living", gen))
            return p
        dp, dlat, dlon = PLACES[dkey]
        con.execute(
            "INSERT INTO fs_persons (pid, name, gender, lifespan, generation, source_count, memory_count, "
            "birth_date, birth_place, birth_lat, birth_lon, death_date, death_place, death_lat, death_lon) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (p, f"{given} {surname}", gender, f"{born}–{died}", gen,
             src if src is not None else rng.randint(0, 25), rng.randint(0, 6),
             date(rng, born), bp, blat, blon, date(rng, died), dp, dlat, dlon))
        return p

    root = add(0, "MALE", "Lockridge", 1980, None, "or", None, living=True)
    con.execute("INSERT INTO fs_couples VALUES (?,?,?,0,'2026')", (f"{root}_", root, None))
    dad = add(1, "MALE", "Lockridge", 1950, None, "ca", None, living=True)
    mom = add(1, "FEMALE", "Haupt", 1952, None, "or", None, living=True)
    parents = f"{dad}_{mom}"
    con.execute("INSERT INTO fs_couples VALUES (?,?,?,1,'2026')", (parents, dad, mom))
    con.execute("INSERT INTO fs_edges VALUES (?,?,?)", (f"{root}_", parents, "parent1"))

    shared = {}

    def climb(child_couple, child_pid, via, gen, child_born, surname, lineage, abroad=None, side="f"):
        """Add the parents of child_pid at generation gen.

        lineage decides where the line crosses; once a couple is born abroad,
        their own ancestors are born and die there (they are not immigrants)."""
        if gen > 8:
            return
        f_born = child_born - rng.randint(24, 36)
        m_born = f_born + rng.randint(-2, 6)
        crossing = {("eng", 7): ("essex_eng", "suffolk_eng"), ("ger", 5): ("pfalz", "pfalz"),
                    ("irl", 3): ("cork", "cork")}.get((lineage, gen))
        if gen == 6 and lineage == "eng" and side == "m" and "pc" in shared and not shared.get("used"):
            parent_couple = shared["pc"]          # reached again: pedigree collapse
            shared["used"] = True
        else:
            hint = "g" if lineage == "ger" else "e"
            if abroad:
                bkey_f = bkey_m = dkey_f = dkey_m = abroad
            elif crossing:
                bkey_f, bkey_m = crossing
                dkey_f = dkey_m = place_for(gen - 1, hint)
            else:
                bkey_f, bkey_m = place_for(gen + 1, hint), place_for(gen + 1, hint)
                dkey_f = dkey_m = place_for(gen, hint)
            pool = {"ger": ["Haupt", "Ritterbach", "Kessler", "Zellner"],
                    "irl": ["O'Hanlon", "Dorsey", "Byrne", "Callan"]}.get(lineage, SURN[:25])
            m_surname = rng.choice(pool)
            f = add(gen, "MALE", surname, f_born, f_born + rng.randint(45, 85), bkey_f, dkey_f)
            m = add(gen, "FEMALE", m_surname, m_born, m_born + rng.randint(40, 88), bkey_m, dkey_m)
            parent_couple = f"{f}_{m}"
            con.execute("INSERT INTO fs_couples VALUES (?,?,?,?,'2026')", (parent_couple, f, m, gen))
            if gen == 6 and lineage == "eng" and side == "f":
                shared.setdefault("pc", parent_couple)
            up = abroad or (crossing[0] if crossing else None)
            climb(parent_couple, f, "parent1", gen + 1, f_born, surname, lineage, up, side)
            climb(parent_couple, m, "parent2", gen + 1, m_born, m_surname,
                  lineage if (abroad or crossing or rng.random() < 0.6) else "eng", up, side)
        con.execute("INSERT OR IGNORE INTO fs_edges VALUES (?,?,?)", (child_couple, parent_couple, via))

    # Father's side: English, with an Irish line through his mother.
    # Mother's side: German, with English lines mixed in (and the shared couple).
    f2 = add(2, "MALE", "Lockridge", 1922, 1990, "ia", "ca")
    m2 = add(2, "FEMALE", "Byrne", 1925, 2001, "il", "ca")
    pc = f"{f2}_{m2}"
    con.execute("INSERT INTO fs_couples VALUES (?,?,?,2,'2026')", (pc, f2, m2))
    con.execute("INSERT INTO fs_edges VALUES (?,?,?)", (parents, pc, "parent1"))
    climb(pc, f2, "parent1", 3, 1922, "Lockridge", "eng")
    climb(pc, m2, "parent2", 3, 1925, "Byrne", "irl")
    climb(parents, mom, "parent2", 2, 1952, "Haupt", "ger", side="m")
    con.commit()
    con.close()


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else "data/data.db")
