# family.toml

Every project has a `family.toml`. Anything it does not set comes from the
kit's [`kit/defaults.toml`](../kit/defaults.toml), which is the complete,
commented reference. Tables merge key by key; **lists replace the default list
outright**, so to change one region you restate all of them.

Run `fhk doctor` after any change to see what the kit now recognises, and
`fhk build` to redraw.

## [site]

```toml
[site]
title = "The Smith Family History"
subtitle = "A family record"       # under the wordmark in the index
wordmark = "Smith"                 # top of the index
description = "…"                  # the page's meta description
compiled = "2027"                  # shown in the footer; blank = this year
asset_version = "2"                # bump after editing CSS/JS so browsers reload
url = "https://smith.example.com"  # for `fhk verify-deploy`
```

`title` is also written into `site/index.html` once, by `fhk init`. Change it
there by hand afterwards; the build does not rewrite your prose.

## [tree]

```toml
[tree]
database = "data/data.db"
root = ""                 # FamilySearch ID; blank = the person at generation 0
max_generation = 14       # deepest generation the migration figures draw
reliable_generation = 12  # past this, ages are not used: the dates stop being records
```

Set `root` when the history is about someone other than the person the export
started from, for example a grandparent: the figures, sides and appendix are all
measured from the root.

## [home]

Where the family settled, which decides who counts as an immigrant.

```toml
[home]
name = "America"
places = ["United States", "Colonial America", "British Colonial America", …]
bbox = [15.0, 72.0, -170.0, -50.0]  # lat_min, lat_max, lon_min, lon_max, for the maps
earliest_year = 1607                # deaths at home before this are placename artifacts
immigrant_born_after = 1500
```

A place is "home" when any comma-separated part of it matches one of `places`.
FamilySearch writes places most specific first, "Newbury, Essex, Massachusetts,
United States", so the country or colony is usually the last part.

A family that settled in Australia:

```toml
[home]
name = "Australia"
places = ["Australia", "New South Wales", "Victoria", "Queensland", "Van Diemen's Land", "Tasmania"]
bbox = [-44.0, -10.0, 112.0, 154.0]
earliest_year = 1788
```

…and then `[[regions]]` and `[[places]]` for its states, and `[[events]]` for the
wars and gold rushes your family lived through.

## [[origins]]

How a birthplace abroad is named. Tried in order; first match wins, so a
specific rule must come before a general one (Ulster before Ireland).

```toml
[[origins]]
name = "Ulster"
match = ["Antrim", "Down", "Londonderry", …]   # a part of the place equals one of these
within = ["Ireland", "Northern Ireland"]       # optional: only inside these
contains = []                                  # optional: substrings, case-insensitive
```

`[origin_groups]` merges origins into one band for the DNA-share figures:

```toml
[origin_groups]
"British Isles" = ["England", "Wales", "Scotland"]
```

## [[crossings]]

The migrations the site is organised around. Leave them out and the build makes
one per origin group, with dates estimated from the immigrants (arrival taken as
age twenty, the span as the 10th–90th percentile), and labels those dates "c.".
Write them yourself once the research says what really happened:

```toml
[[crossings]]
num = "I"
name = "The Great Migration"
start = 1620
end = 1640
origins = ["England", "Wales", "Scotland"]   # origin names or group names

[[crossings]]
num = "V"
name = "The Industrial Crossing"
start = 1840
end = 1870
born_from = 1800       # anyone born from this year joins this crossing, whatever their origin
```

Every immigrant must land in exactly one crossing. If one does not, the build
stops and names the origins that need a home. That check is deliberate: a page
whose crossings do not add up to its own immigrant total has two answers to one
question.

## [[regions]] and [[places]]

Regions colour the "where each generation died" figures; places are the finer
rows of the occupancy grid, the nodes of the flow map, and the landing places in
the origin figure. Both match a place's parts **from the general end**, so
"Washington, Washington, Pennsylvania, United States" is Pennsylvania, not the
state of Washington.

```toml
[[regions]]
name = "New England"
places = ["Massachusetts", "Connecticut", …]
color = "var(--color-neutral-800)"    # optional; a design token

[[places]]
name = "Massachusetts"
match = ["Massachusetts", "Plymouth Colony", "Massachusetts Bay Colony"]
```

## [[events]]

Rules drawn across the time figures, and the "of age when history happened"
section of `fhk candidates`.

```toml
[[events]]
year = 1692
label = "Salem"
kind = "point"

[[events]]
year = 1861
end = 1865
label = "the Civil War"
kind = "band"
```

## [[gap_rules]]

Many lines stop at home before reaching an immigrant. The coverage figure can
label those with a *probable* origin from place, date and surname. This is
inference, and the figure says so.

```toml
[[gap_rules]]
origin = "British Isles"
label = "colonial New England"
places = ["Massachusetts", "Connecticut", "Rhode Island", "New Hampshire", "Maine", "Vermont"]
born_before = 1800

[[gap_rules]]
origin = "Ireland & Ulster"
label = "Pennsylvania, Ulster surname"
places = ["Pennsylvania"]
surnames = ["Campbell", "Boyd", "Craig"]
```

## [lineages]

```toml
[lineages.aliases]
"Rebecca Nurse" = "XXXX-XXX"        # the page uses her married name; the tree, her maiden name
"Thomas Hale the glover" = "XXXX-XXX"   # four Thomas Hales: pin the one you mean by a phrase
```

The build links a name automatically only when exactly one **ancestor** has it.
When two do, it reports the name as ambiguous and links neither; an alias
settles it. Relatives who are not ancestors (a sister, a famous in-law) are
linked only through an alias.

`junk` is a regular expression for tree "names" that are really fragments and
must never be linked.

## [ruled_out]

```toml
[[ruled_out.face_plates]]
file = "wrong-portrait.jpg"                  # in site/assets/img/
alt = "Engraved bust of a man in a periwig."
caption = "Circulated as John Smith, d. 1653."
```

## [checks]

```toml
[checks]
forbidden = ["colour", "centre\\b"]   # regular expressions the site must not contain
extra_living = ["Jane Smith"]         # living relatives not in the database
allow = []                            # living names also borne by an ancestor you name
```

Living names can also go in `data/living.txt`, one per line, which is never
committed.
