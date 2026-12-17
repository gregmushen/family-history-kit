# Family History Kit

Turn a FamilySearch family tree into a researched, illustrated family history
website: one long page of stories about the people, with figures drawn from the
whole tree, an appendix showing how every named person connects to you, and a
companion page listing everything the research ruled out.

It is a kit, not a button. The kit does the parts a computer is good at:

- **Exports your tree** from FamilySearch into a local database, resumably, using
  your own browser sign-in (no developer key, no password stored).
- **Draws seventeen figures** from that database: where each generation died, who
  crossed an ocean and when, a flow map of how the family moved, who was alive
  at each war, expected DNA share by origin, age at death, how surnames entered
  and left, and where the two sides of your family were already related.
- **Builds the lineage appendix**: every person the page names gets an entry
  showing their line of descent to the present, and every mention of them in
  the text is linked to it.
- **Keeps the research honest**: a table of sources and findings, where a claim
  can be documented, supported, tradition, unproven, unresolved or refuted, and
  every refuted claim is published on a "ruled out" page instead of quietly
  dropped.
- **Guards the living**: no living person is named, dated or placed anywhere on
  the site, and the publish check fails if one is.

The stories are yours to find and write. That is what `prompts/` is for: a
step-by-step research workflow designed to be run with an AI assistant such as
Claude Code, from surveying the tree for leads, through researching one person
in real archives, to drafting a section and fact-checking it.

## What it looks like

A single long page in a classical typographic style: a sticky index on the left,
the record on the right, divided into the migrations ("crossings") that brought
the family over, with story sections, portrait spreads and figures between them.
Plain static HTML and CSS, no JavaScript framework, no build step to deploy.

## Install

**You need:** a Mac or a Linux computer (on Windows, use
[WSL](https://learn.microsoft.com/windows/wsl/install)), an internet
connection, and a free [FamilySearch](https://www.familysearch.org) account
with your tree in it. Nothing else: the installer fetches what is missing.

**The quick way**, if you are comfortable pasting one line into Terminal
(Applications → Utilities → Terminal):

```bash
git clone https://github.com/gregmushen/family-history-kit.git ~/family-history-kit && cd ~/family-history-kit && bash ./install.sh
```

(If your Mac offers to install developer tools when you run `git`, click
Install, then paste the line again.) Then skip to step 5 below.

**Step by step:**

1. **Get the kit.** On
   [github.com/gregmushen/family-history-kit](https://github.com/gregmushen/family-history-kit),
   click the green **Code** button, then **Download ZIP**, and unzip it.
2. **Put it somewhere permanent**, such as your home folder or Documents. The
   `fhk` command points at this folder, so if you move or delete it later, run
   the installer again from the new place.
3. **Open Terminal in the folder.** On a Mac: open Finder, right-click the
   kit folder, and choose **New Terminal at Folder** (if it is missing, turn
   it on in System Settings → Keyboard → Keyboard Shortcuts → Services → Files
   and Folders). Or open Terminal from Applications → Utilities, type `cd `
   (with a space), drag the folder onto the window, and press Return.
4. **Run the installer:**

   ```bash
   bash ./install.sh
   ```

   Type it exactly like that, with the `./`, while Terminal is in the kit
   folder: the `./` means "the installer in this folder", so it can never run
   some other program's `install.sh` by mistake.

   It checks for Python (built into macOS; if Apple's developer tools are
   missing it opens their installer: click Install, then run `bash ./install.sh`
   again), puts the `fhk` command on your PATH, and builds the FamilySearch
   exporter, downloading the official Go toolchain into the kit folder if you
   do not have it. It also adds a small Claude Code skill, so an AI assistant
   started in any folder knows about the kit. Nothing is installed
   system-wide and nothing needs your password. It takes a few minutes the
   first time.
5. **Open a new Terminal window** if the installer says so, and check:
   `fhk status` should answer (it will say you are not in a project yet).

**Rather have an AI assistant do it?** Install
[Claude Code](https://docs.claude.com/en/docs/claude-code/setup), then in
Terminal, in the kit folder, type `claude` and say *"install this for me"*.
It reads [AGENTS.md](AGENTS.md) and walks you through the same steps, asking
you to run the installer yourself.

## Use

Sign in at [familysearch.org](https://www.familysearch.org) in your usual
browser (Chrome, Brave, Edge, Arc, Firefox…), then in Terminal:

```bash
fhk init                 # asks for the family name; creates ~/smith-family-history
cd ~/smith-family-history
fhk login                # uses your browser's FamilySearch sign-in (click Allow if your Mac asks)
fhk sync                 # downloads the tree and builds the site
fhk serve                # look at it: open http://localhost:8000 in your browser
```

`fhk sync` takes minutes for a small tree and hours for a large one. It keeps
a Mac awake while it runs, and if it stops for any reason (closed lid, lost
connection, Ctrl-C), run it again: it carries on where it left off. If it says
the session ended, sign in on the FamilySearch website and run `fhk login`
again first.

`fhk status` tells you, at any point, where you are and what to do next.

**With an AI assistant** (recommended for the research and writing): in
Terminal, type `claude` in any folder and say *"help me make my family history
site"*. It finds the kit, runs `fhk status`, and takes you through each step,
from creating the project onwards. (Codex and Cursor read the project's
`AGENTS.md` when opened in a project folder.)
It never handles your FamilySearch sign-in (you type `! fhk login` yourself),
and it asks before downloading from FamilySearch or publishing anything.

**Just curious?** In the kit folder, `make sample` builds a demo from an
invented family in a few seconds, no account needed. Then
`cd sample && fhk serve` and open http://localhost:8000.

**On Windows (WSL)**, `fhk login` cannot see your Windows browsers. It prints
how to copy the sign-in from the browser's developer tools instead; then run
`fhk login --paste`.

Then read **[docs/GUIDE.md](docs/GUIDE.md)** for the full walkthrough, and
**[prompts/README.md](prompts/README.md)** to start finding the stories.

## Testing

`make check` (or `bash tests/e2e.sh`) runs the whole kit end to end on an
invented family: installing into a temporary home folder, every command,
the site, the living-person checks and the exporter, without touching your
own setup. `--live` adds signing in with your browser and a small real
download from FamilySearch; `--full` adds installing on a machine without Go.

## Updating and uninstalling

- **Update the kit:** `git pull` in the kit folder (or download the new ZIP over
  the old folder), then `bash ./install.sh` again. Your projects are separate
  folders and are not touched; `fhk build` in a project picks up the new
  figures.
- **Uninstall:** delete the kit folder, `~/.local/bin/fhk` and
  `~/.claude/skills/family-history-kit`, and the line
  marked `# family-history-kit: fhk` in your shell profile (`~/.zshrc` on a
  Mac). Projects are ordinary folders: keep or delete them as you like.

## Layout

```
fhk                 the command (a small shell wrapper)
kit/                the site builder, in Python
  defaults.toml     every setting, with its default; projects override it
  template/site/    the page and stylesheet a new project starts from
cli/                the FamilySearch exporter (Go), built by install.sh
install.sh          the installer
AGENTS.md           the playbook an AI assistant follows to guide you
prompts/            the research and writing workflow, as prompts
docs/               guide, configuration reference, editorial rules, publishing
```

A **project** is a separate folder made by `fhk init`, so the kit can be updated
without touching anyone's family history:

```
smith-history/
  family.toml       title, root person, regions, crossings, name aliases
  site/             the website: index.html is yours to write
  data/             the database and your sign-in; never committed or published
  research/         candidates.md, per-person dossiers and notes
  AGENTS.md         instructions for an AI assistant (CLAUDE.md points to it)
  .claude/          what an assistant may do there without asking
```

## Commands

| Command | What it does |
| --- | --- |
| `fhk init <folder>` | create a project |
| `fhk status` | where the project stands, and the next step |
| `fhk login` | sign the project in to FamilySearch, from your browser |
| `fhk sync` | download or update the tree and rebuild the site |
| `fhk fs <args>` | the FamilySearch exporter directly, with its data in the project's `data/` |
| `fhk doctor` | what the kit can see; places your config does not recognise |
| `fhk build [--check]` | regenerate every figure, the appendix and ruled-out.html |
| `fhk check [--strict]` | the gate before publishing: stale figures, living names, broken HTML, missing images |
| `fhk candidates` | write `research/candidates.md`: where the stories probably are |
| `fhk person <ID>` | a dossier for one ancestor |
| `fhk source add …` | record a source you consulted |
| `fhk finding add …` | record a claim, a verdict, the reasoning, and its sources |
| `fhk finding list` / `fhk research recheck` | review findings; find ones whose tree record changed |
| `fhk serve` | preview locally |
| `fhk verify-deploy` | confirm the live site is the version you built |

## Privacy

The `data/` folder contains living relatives' names and details, exactly as
FamilySearch shows them to you, plus your sign-in token. The project's
`.gitignore` keeps it out of version control, and the site never reads from it
at runtime: everything published is generated HTML that the living-person check
has passed. Keep it that way.

## Licence

Apache 2.0. The FamilySearch exporter in `cli/` was generated with
[CLI Printing Press](https://github.com/mvanhorn/cli-printing-press); see
`cli/NOTICE`. FamilySearch is a trademark of Intellectual Reserve, Inc.; this
project is not affiliated with or endorsed by FamilySearch. Use the exporter in
line with FamilySearch's terms, at a gentle request rate, for your own tree.
