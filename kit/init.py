"""`fhk init <folder>`: create a new family project.

A project is separate from the kit, so the kit can be updated without
touching anybody's family, and a family's content can be versioned and
published without the kit:

    my-family/
      family.toml       settings: title, root person, regions, crossings, aliases
      site/             the website; index.html is yours to write
      data/             the database and credentials -- never committed
      research/         notes, dossiers, candidates.md
      AGENTS.md         instructions for an AI assistant (CLAUDE.md points to it)
      .claude/          what an assistant may do without asking
"""
import datetime
import os
import re
import shutil

from .config import KIT

FAMILY_TOML = '''# {title} -- project settings.
# Every key not set here falls back to the kit's defaults.toml; see
# docs/configuration.md in the kit for the full reference.

[site]
title = "{title}"
subtitle = "A family record"
wordmark = "{wordmark}"
description = "{description}"
compiled = "{year}"
asset_version = "1"
url = ""                 # the deployed address, once there is one

[tree]
database = "data/data.db"
root = "{root}"          # blank = the person at generation 0 in the database

# Where the family settled. The defaults assume the United States; a family
# that settled elsewhere replaces [home], [[regions]] and [[places]].
# [home]
# name = "America"

# The crossings the site is organised around. Leave them out at first and
# `fhk build` derives one per origin from the data; write them by hand once
# the research says what the waves really were.
# [[crossings]]
# num = "I"
# name = "The Great Migration"
# start = 1620
# end = 1640
# origins = ["England", "Wales", "Scotland"]

[lineages.aliases]
# "Name as the page writes it" = "FamilySearch ID"
# "Rebecca Nurse" = "XXXX-XXX"

[checks]
# forbidden = ["colour", "centre\\\\b"]     # a house style, as regular expressions
# extra_living = ["First Last"]            # living relatives not in the database
'''

GITIGNORE = """# The database holds living people's details and your FamilySearch token.
data/
.DS_Store
__pycache__/
.claude/settings.local.json
"""

AGENTS_MD = """# {title} · guide for AI agents

A family history site built with Family History Kit. The kit is at
`{kit}`; its `AGENTS.md` is the full playbook. Read it first.

**Start every session with `fhk status`**, do the step on its `next:` line,
and run it again. Explain progress to the user in plain words.

## This folder

- `family.toml`: this family's settings (places, crossings, aliases). Ask
  before editing; lists replace the kit defaults entirely.
- `site/index.html`: the page. Text between `<!-- X:name -->` and
  `<!-- /X:name -->`, and the STATS, COLLAPSE and LINEAGES blocks, is
  generated: never edit it by hand. Change the data or family.toml and run
  `fhk build`. Everything else on the page is ours to write.
- `site/ruled-out.html`: generated entirely from the research tables.
- `data/`: the database (a mirror of the FamilySearch tree plus our research)
  and the sign-in token. Never commit, publish, or copy living people's details
  out of it. Never delete its files.
- `research/`: candidates.md, leads.md, people/<ID>.md dossiers, context/
  briefs. Working notes, never published.

## Rules (in full: {kit}/docs/editorial-rules.md)

1. No living person on the site, in any form. That includes the user.
2. The user signs in by typing `! fhk login` themselves. Never run it, never
   extract, print or paste the token, never open data/ directly (use
   `fhk fs sql`).
3. Never invent a source, quotation, date or relationship. Mark every claim's
   strength; a family tree is not a source.
4. Record every rejected claim with `fhk finding add`, so it appears on the
   ruled-out page.
5. Ask before publishing, before `fhk sync` or other long FamilySearch runs,
   and before editing family.toml.

## Commands (run from this folder)

    fhk status                where things stand, and the next step
    fhk login                 (the user runs it) sign in from the browser's session
    fhk sync                  download or update the tree, then build (long; ask first)
    fhk fs <args>             the FamilySearch exporter, pointed at data/
    fhk doctor                places family.toml does not recognise yet
    fhk build                 regenerate figures, appendix and ruled-out.html
    fhk check [--strict]      the gate before publishing
    fhk candidates            write research/candidates.md
    fhk person <ID>           a dossier for one ancestor
    fhk source add / finding add / finding list / research recheck
    fhk serve                 preview at http://localhost:8000

Prompts for each step of research and writing: {kit}/prompts/.
"""

CLAUDE_MD = """@AGENTS.md
"""

README = """# {title}

A family history site. Built with Family History Kit.

    fhk build    # regenerate the data-driven parts of the site
    fhk check    # before publishing
    fhk serve    # preview

The site is static: publish the `site/` folder to any static host.
"""


def run(folder, title=None, root="", contact=""):
    folder = os.path.abspath(os.path.expanduser(folder))
    if os.path.exists(os.path.join(folder, "family.toml")):
        raise SystemExit(f"{folder} already has a family.toml")
    if os.path.isdir(folder) and os.listdir(folder):
        if os.path.exists(os.path.join(folder, "site")):
            raise SystemExit(f"{folder}/site already exists; choose an empty folder")
    os.makedirs(folder, exist_ok=True)
    title = title or "A Family History"
    m = re.match(r"(?:The\s+)?(\S+)", title)
    wordmark = m.group(1) if m else "Family"
    year = str(datetime.date.today().year)
    description = f"{title}: a family history drawn from the FamilySearch tree."

    shutil.copytree(os.path.join(KIT, "template", "site"), os.path.join(folder, "site"))
    page = os.path.join(folder, "site", "index.html")
    html = open(page, encoding="utf-8").read()
    for k, v in {"TITLE": title, "WORDMARK": wordmark, "SUBTITLE": "A family record",
                 "DESCRIPTION": description, "COMPILED": year, "V": "1",
                 "CONTACT_EMAIL": contact}.items():
        html = html.replace("{{" + k + "}}", v.replace("&", "&amp;").replace('"', "&quot;"))
    if not contact:
        html = re.sub(r"<!-- CONTACT:begin -->.*?<!-- CONTACT:end -->",
                      "<!-- CONTACT:begin -->\n  <!-- Add a contact form or an address here. -->\n<!-- CONTACT:end -->",
                      html, flags=re.S)
    open(page, "w", encoding="utf-8").write(html)

    def write(name, text):
        with open(os.path.join(folder, name), "w", encoding="utf-8") as f:
            f.write(text)

    write("family.toml", FAMILY_TOML.format(title=title.replace('"', '\\"'), wordmark=wordmark,
                                            description=description.replace('"', '\\"'), year=year, root=root))
    write(".gitignore", GITIGNORE)
    write("AGENTS.md", AGENTS_MD.format(title=title, kit=os.path.dirname(KIT)))
    write("CLAUDE.md", CLAUDE_MD)
    os.makedirs(os.path.join(folder, ".claude"), exist_ok=True)
    shutil.copy(os.path.join(KIT, "template", "claude-settings.json"), os.path.join(folder, ".claude", "settings.json"))
    write("README.md", README.format(title=title))
    for d in ("data", "research", "research/people"):
        os.makedirs(os.path.join(folder, d), exist_ok=True)
    print(f"  created {folder}")
    here = os.path.abspath(os.getcwd()) == folder
    print("  next:  " + ("" if here else f"cd {folder}\n         ") + "fhk login     (after signing in at familysearch.org in your browser)")
    print("         fhk sync")
