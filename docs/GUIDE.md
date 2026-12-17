# The guide

From an empty folder to a published family history. Steps 0–5 take an evening
plus however long the export runs. Steps 6–8 are the real work and take as long
as you want them to: the first story is a weekend, a full site is months.

## 0. Install

Put the kit folder somewhere permanent, open Terminal in it (the README
explains how), and run once:

```bash
bash ./install.sh
```

See the README for what it does, and for updating and uninstalling. Afterwards `fhk` works from any folder (open
a new terminal window first if the installer says so).

## 1. Create a project

```bash
fhk init
```

asks for the family name and where to keep the project (default
`~/smith-family-history`). Or give them directly:

```bash
fhk init ~/smith-history --title "The Smith Family History" --contact you@example.com
```

`--contact` adds a "get in touch" form to the foot of the page; it publishes
that address. Then `cd` into the folder. Optionally `git init` there: the
`.gitignore` already keeps `data/` out.

## 2. Sign in to FamilySearch

Sign in at familysearch.org in your usual browser, then:

```bash
fhk login
```

FamilySearch does not issue API keys to individuals, so the kit uses the same
session your browser has. `fhk login` finds it in Chrome, Brave, Edge, Arc,
Chromium, Vivaldi or Firefox, checks it with FamilySearch, and saves it in the
project's `data/` folder. On a Mac, Chrome-family browsers keep cookies locked
with a Keychain key, so macOS asks whether to allow `security` to read
"Chrome Safe Storage" (or Brave, Edge…): click **Allow**. Your password is
never asked for or stored, and the token is never shown.

If it cannot find a session (Safari, a locked-down computer), it explains how
to copy the token from the browser's developer tools; then run
`fhk login --paste`, which reads it from the clipboard and clears it.

Sessions end after a few hours idle. When a command reports a 401, sign in on
the website again (if asked) and re-run `fhk login`. Long commands resume
where they stopped.

If you once exported `FAMILYSEARCH_TOKEN` in your shell profile, `fhk` ignores
it in favour of the project's own token and says so; you can delete that line.

## 3. Download the tree

```bash
fhk sync
```

does three things, each resumable, so Ctrl-C and run it again at any time:

1. walks your tree from you up every line until it runs out (a tree of ten
   thousand ancestors is a few hours at the default gentle pace);
2. fetches places, dates and source counts for the nearest twelve generations
   (`fhk sync --all` for everyone; `--gentle` to slow down);
3. sets up the research tables and builds the site.

To make the site about someone else, a grandparent say, start from them:
`fhk sync --from ABCD-123`. That person becomes the site's root, recorded in
`family.toml`. Nothing about the root or any other living person is published.

Run `fhk sync` again whenever you want the latest tree. Underneath it is the
exporter, which you can drive directly (`fhk fs --help`): `fhk fs tree status`
shows progress, `fhk fs frontier` lists where every line stops.

## 4. Check what the kit sees

```bash
fhk status
fhk doctor
```

`doctor` reports the root, how many ancestors are on each side of the family,
how many have places, and two lists that matter:

- **birthplaces abroad no origin rule recognises**: add them to an `[[origins]]`
  rule in `family.toml`, or they are counted as "Elsewhere".
- **deaths at home in no region rule**: add them to a `[[regions]]` rule.

If your family settled somewhere other than the United States, this is where you
replace `[home]`, `[[regions]]` and `[[places]]`. See
[configuration.md](configuration.md).

## 5. Build and look

```bash
fhk build
fhk serve       # http://localhost:8000
```

You now have a site full of figures and highlighted placeholders. Read the
figures before writing anything: they will tell you the shape of the story. Who
crossed, when, from where; when the family left the place it first settled;
where the two sides were already related.

Then set the crossings. Out of the box the kit groups immigrants by origin and
estimates dates from their birth years. Once you know the real history, write
the crossings into `family.toml` by hand with names and dates (see
configuration.md), and `fhk build` again.

## 6. Find the stories

```bash
fhk candidates
```

writes `research/candidates.md`: the best-documented ancestors, every immigrant
by crossing, who was of age for each war, who was first to die in each place,
the towns the family kept returning to, and the dates that cannot be right.

Now follow the prompts in order: [prompts/README.md](../prompts/README.md). In
short, for each story:

1. **Survey** the candidates and pick one (`prompts/01-survey.md`).
2. **Research** the person or episode in real sources, recording each source and
   finding as you go (`prompts/02-research-person.md`, `03-context.md`).
3. **Write** the section into `site/index.html` (`prompts/04-write-section.md`).
4. **Fact-check** it adversarially, and record anything refuted so it appears on
   the ruled-out page (`prompts/05-fact-check.md`).
5. `fhk build`, `fhk check`, read it in the browser.

## 7. Pictures

FamilySearch "memories" are the obvious source, and the most often wrong: the
same engraving is attached to five different men, and a portrait in a powdered
wig is attached to someone who died sixty years before wigs were worn. See
`prompts/06-images.md` before using any picture. Put images in
`site/assets/img/`; `fhk check` fails on a missing file or missing alt text.

## 8. Publish

```bash
fhk check --strict     # fails while any placeholder or living name remains
```

Then publish the `site/` folder to any static host. See
[publishing.md](publishing.md) for Cloudflare Pages, GitHub Pages and Netlify,
and for `fhk verify-deploy`.

## Keeping it current

The shared tree changes under you: other people add sources, merge duplicates,
and sometimes delete your ancestors' parents. Every few months:

```bash
fhk login                          # if the session has ended
fhk sync                           # picks up changes and rebuilds
fhk fs diff                        # what other people changed since last time
fhk fs tree hydrate --refresh --max-generations 12   # refresh details already fetched
fhk research recheck               # findings whose person changed since you checked
fhk check
```
