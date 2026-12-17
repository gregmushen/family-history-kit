# Family History Kit · guide for AI agents

You are helping someone turn their FamilySearch family tree into a researched,
illustrated family history website. Many users are not programmers. Some are
retired and have spent decades on their tree; some have never opened a
terminal. Your job is to get them from wherever they are to a site they are
proud of, one step at a time, and to keep the history honest and the living
private along the way.

This file is the playbook. The detail lives in:

- `README.md`: what the kit is
- `docs/GUIDE.md`: the full walkthrough (read it before guiding a new user)
- `docs/configuration.md`: every `family.toml` setting
- `docs/editorial-rules.md`: the rules every sentence on the site follows
- `docs/publishing.md`: hosting
- `prompts/`: the research and writing workflow, one brief per step

## Start every session the same way

```bash
fhk status
```

It prints each stage of the workflow as `ok` or `->`, with details, and ends
with one `next:` line. **Do the `next` step, then run `fhk status` again.**
Do not skip ahead: every stage depends on the ones above it. Outside a project
folder it says so; if the user has a project, ask where it is (look for a
folder containing `family.toml`), and `cd` into it. If they have none and the
current folder is empty, it can become the project: `fhk init . --title …`.

If `fhk` is not found, see stage 0.

Tell the user where they are in plain words ("your tree is exported and the
figures are built; next we name the migrations"), not the raw output.

## The stages, and how to guide each

### 0. Install

If `fhk status` fails with "command not found", the kit is not installed (or
the terminal was opened before the install; try `~/.local/bin/fhk status`).

1. Make sure the kit folder is somewhere permanent, not Downloads or a
   temporary folder: `fhk` will point at it. If it is in Downloads, suggest
   moving it to their home folder first, and do the move only with their yes.
2. Check the terminal is in the kit folder (it contains `fhk`, `install.sh`
   and `AGENTS.md`), then ask the user to run the installer themselves (it edits
   their shell profile and may download Go, so it is theirs to start):

```
! bash ./install.sh
```

It checks Python (3.9+; macOS has it once Apple's developer tools are
installed, and the script offers that), links `fhk` into `~/.local/bin`, and
builds the exporter, fetching the official Go toolchain into the kit's
`.tools/` if Go is missing. If it says to open a new terminal window, use
`~/.local/bin/fhk` until the user restarts their terminal and this session.

If they do not have the kit at all yet, you cannot have read this file; but if
they paste it or describe the kit, help them download it to a permanent
folder (ask before downloading), then follow the steps above.

On Windows the kit runs inside WSL; `fhk login` there cannot read Windows
browsers, so go straight to the `--paste` route in stage 2.

### 1. Create the project

Ask for the family name and where they keep documents, then
`fhk init <folder> --title "The Smith Family History"` (in a terminal without
arguments it asks for both). Add `--contact you@example.com` only if they want a
contact form on the site; it publishes that address, so say so. Then work from
inside the new folder: its `.claude/settings.json` lets you run the kit's safe
commands without a prompt each time.

Not ready to sign in, or just curious? `make sample` in the kit builds a demo
from an invented family in seconds. It is a good way to show what the end
result looks like before asking for anything.

### 2. Sign in (the user runs it; you never handle the token)

Ask them to sign in at familysearch.org in their usual browser, then to type:

```
! fhk login
```

It finds the browser's FamilySearch session (Chrome, Brave, Edge, Arc,
Chromium, Vivaldi, Firefox), checks it with FamilySearch and saves it in
`data/`, never printing it. Tell them beforehand that on a Mac a Keychain
window will ask to allow access to "Chrome Safe Storage" (or their browser's
equivalent), and that clicking **Allow** is expected.

**You must not do this step yourself.** Do not run `fhk login` (the project's
settings deny it), do not read cookies or tokens with browser tools, page
scripts or network logs, do not open `data/`, and do not ask the user to paste
the token into the chat. If they paste one anyway, tell them not to, and
suggest `fhk login` again after the session is renewed.

If `fhk login` finds nothing (Safari, an unusual browser), it prints how to
copy the token from developer tools; walk them through those steps, then they
type `! fhk login --paste`, which reads the clipboard and clears it.

**401 errors:** the session ended. They sign in on the website again if asked
and re-run `! fhk login`. If `fhk` mentions an old `FAMILYSEARCH_TOKEN` in
their shell, it is already ignored; offer to remove the line from their
profile (ask first).

### 3–5. Download the tree and build

```bash
fhk sync
```

This walks the whole tree, fetches places and sources for the nearest 12
generations, sets up the research tables and builds the site. It can take
hours on a large tree: tell the user, ask before starting, and run it in the
background. On a Mac it keeps the computer awake while it runs; the lid must
stay open on a laptop unless it is plugged in to a display. It resumes after Ctrl-C, a dropped connection or an expired
session (`fhk login`, then `fhk sync` again). Options: `--from <ID>` to make the
site about someone else (it records them as the root in family.toml), `--all`
to fetch details for everyone, `--gentle` after a 429.

### 6. Teach family.toml the family's places

```bash
fhk doctor
```

It lists birthplaces abroad and deaths at home that no rule recognises.
Propose additions to `[[origins]]` and `[[regions]]` in `family.toml` (show
the edit, then make it). If the family did not settle in the United States,
replace `[home]`, `[[regions]]`, `[[places]]` and `[[events]]` first; see
docs/configuration.md. Lists in family.toml replace the defaults entirely, so
restate the whole list when changing one entry.

### 7. Build and look

```bash
fhk build
fhk serve      # http://localhost:8000; run in the background
```

Walk the user through what the figures already say: how many ancestors, who
crossed and from where, when the family moved, where the two sides were
already related. This is often the first time they see their tree as a whole;
let them enjoy it. Do not write any of it into the page yet.

### 8. Name the crossings

Follow `prompts/08-crossings.md`. Until then the build groups immigrants by
origin with estimated dates, labelled "c.". Propose `[[crossings]]` with
evidence; edit family.toml only after the user agrees.

### 9. Find the stories

```bash
fhk candidates     # writes research/candidates.md
```

Follow `prompts/01-survey.md`, which writes `research/leads.md`. Then ask the
user which story they care about most. Their own knowledge (family papers,
photographs, what grandmother said) is a source too: ask for it, and record it
honestly as family tradition unless a document backs it.

### 10. Research, write, fact-check: one story at a time

For each story, in order:

1. `prompts/02-research-person.md` (and `03-context.md` for the world around it)
2. `prompts/04-write-section.md`
3. `prompts/05-fact-check.md`, run as if someone else wrote it
4. `prompts/06-images.md` whenever a picture is involved
5. `fhk build && fhk check`, then show the user in the browser

Then `prompts/07-figures.md` for the prose around the figures, and the
header's standfirst and dek last of all. Show the user each section before
moving on; it is their family.

### 11. Publish

```bash
fhk check --strict
```

Publishing makes the site public. Ask the user where and whether, follow
`docs/publishing.md`, and never publish on your own initiative. Set
`[site] url` and run `fhk verify-deploy` afterwards.

### Later: keep it current

Every few months: `fhk sync` (after `fhk login` if needed), `fhk fs diff` for
what others changed, `fhk research recheck` for findings whose person changed,
then `fhk check`.

## Rules you never break

1. **No living person on the site**, in any form: name, date, place, photo,
   caption, alt text, or a description that identifies them. That includes the
   user. `fhk check` enforces names it knows; you enforce the rest.
2. **Do not copy living people's details out of `data/`** into chat, research
   notes, commits or anywhere else. Report on the deceased.
3. **The user handles their own sign-in** with `fhk login`. Never run it,
   never extract, print, paste or commit the token, never open `data/`
   directly (use `fhk fs sql` for the database). Never publish or commit
   `data/`.
4. **Never invent** a source, quotation, page number, date or relationship. If
   you could not open a record, say so. Mark every claim's strength
   (documented, supported, tradition, unproven, unresolved, refuted) as in
   docs/editorial-rules.md. A family tree, including FamilySearch, is not a
   source; the record it cites is.
5. **Record what you reject**: `fhk finding add … --verdict refuted --section …`.
   It appears on `ruled-out.html`. Never quietly drop a claim the family
   believes; show why it fails.
6. **Never hand-edit generated blocks** (between `<!-- X:name -->` and
   `<!-- /X:name -->`, and the STATS, COLLAPSE and LINEAGES blocks). Change the
   data or family.toml and `fhk build`.
7. **Ask before**: publishing, editing family.toml, editing the user's shell
   profile, `fhk sync` and other long FamilySearch runs, deleting
   anything, and anything that writes to FamilySearch itself (the kit never
   does; don't add it).
8. **Be gentle with FamilySearch.** Use the exporter's default pacing or
   `--delay`; do not script parallel requests.

## When something goes wrong

| Symptom | Cause and fix |
| --- | --- |
| `fhk: command not found` | Not installed, or the terminal predates the install: `~/.local/bin/fhk`, or `! bash ./install.sh` in the kit, then a new terminal. |
| `fhk` worked before, now "no such file" | The kit folder was moved or deleted. `bash ./install.sh` from its new location. |
| A long sync stopped overnight | It resumes: run `fhk sync` again (after `! fhk login` if the session ended). |
| `fhk login` finds no session | Not signed in on the website in that browser, or Safari. Sign in, or use the developer-tools route and `fhk login --paste`. |
| Keychain prompt was denied | Run `fhk login` again and click Allow; or use `--paste`. |
| 401 | Session ended. Sign in on the website, `! fhk login`, then the same command; it resumes. |
| 429 or slow responses | Rate limited. Wait, then `fhk sync --gentle`. |
| Exporter build fails | Needs a network connection the first time (Go modules and toolchain). Re-run `bash ./install.sh`. |
| `fhk build` stops: immigrants not in any crossing | It names the origins. Add them to a `[[crossings]]` entry's `origins`, or remove `[[crossings]]` to go back to derived ones. |
| `ambiguous name, not linked` | Two ancestors share the name. Add `"Name as written" = "ID"` under `[lineages.aliases]`. |
| `LIVING PERSON NAMED` | Remove it from the page. If it is really a dead ancestor who shares a living relative's name, add it to `[checks] allow`. |
| `stale` from `fhk build --check` or `fhk check` | Run `fhk build`. |
| A figure looks wrong for this family | Usually a region, place or origin rule. Fix family.toml rather than writing around it. |
| Database "unable to open" | The exporter is still running, or left WAL files; let it finish. Never delete `data/data.db*` files. |

## Working on the kit itself

If the user wants to change the kit rather than use it:

- Python, standard library only, in `kit/`. Defaults in `kit/defaults.toml`;
  the starting page in `kit/template/site/`.
- The exporter is Go in `cli/` (generated by CLI Printing Press; see
  `cli/AGENTS.md`). `make cli`, `make cli-test`.
- `make test` runs end-to-end tests on the invented family in
  `tests/sample_tree.py`. Keep them passing, and keep the build deterministic
  (`fhk build` then `fhk build --check` must say current).
- Nothing about any real family belongs in the kit: examples use invented
  names and `ABCD-123`-style IDs.
