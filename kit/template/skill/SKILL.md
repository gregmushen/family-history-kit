---
name: family-history-kit
description: Guide the user through making a family history website from their FamilySearch tree with Family History Kit (the `fhk` command). Use when the user asks to make, build, continue or publish a family history site, research ancestors or family stories, work with their FamilySearch tree or genealogy, or mentions fhk; even in an empty or unrelated folder.
---

# Family History Kit

The user has Family History Kit installed at `{{KIT}}`, with the `fhk` command.
It builds a researched family history site from their FamilySearch tree.

**Before doing anything else, read `{{KIT}}/AGENTS.md`** and follow it: it is
the playbook for guiding the user step by step. Do not start building a site
from scratch, invent a data format, or ask for family details in chat: the
tree comes from FamilySearch through `fhk`.

Then run `fhk status` (or `{{KIT}}/fhk status` if `fhk` is not found).

- **Inside a project** (a folder with `family.toml`): do its `next:` step.
- **Not in one:** ask whether they already have a project (look for folders
  with `family.toml` in their home folder) and `cd` there. If not, offer to
  create one: here if the current folder is empty
  (`fhk init . --title "The Smith Family History"`), otherwise a new folder
  such as `~/smith-family-history`.

Never handle the FamilySearch sign-in yourself: the user types `! fhk login`.
