# Prompts

A research and writing workflow, written as prompts for an AI assistant that
can run commands and search the web, such as Claude Code. Run it from inside
your project folder, so the assistant can use `fhk` and edit `site/index.html`.

Each prompt is a complete brief. Paste it in, fill the `{{…}}` blanks, and let
it work; or tell the assistant "follow prompts/02-research-person.md for John
Smith, ABCD-123". They also work by hand, as checklists for doing the
research yourself.

| # | Prompt | Use it to | Produces |
| --- | --- | --- | --- |
| 00 | [setup](00-setup.md) | get from a fresh project to a built site | a working project, configured |
| 01 | [survey](01-survey.md) | find where the stories are | a ranked list of story leads |
| 02 | [research a person](02-research-person.md) | build the evidence for one ancestor | a dossier, sources, findings |
| 03 | [context](03-context.md) | recover the world around a person, place or event | a context brief with citations |
| 04 | [write a section](04-write-section.md) | turn research into a section of the page | HTML in `site/index.html` |
| 05 | [fact-check](05-fact-check.md) | attack a draft before a reader does | corrections, and ruled-out entries |
| 06 | [images](06-images.md) | find and vet pictures | images, captions, rejected faces |
| 07 | [the figures](07-figures.md) | read the generated figures and write around them | the prose around each figure |
| 08 | [crossings](08-crossings.md) | name and date the migrations properly | `[[crossings]]` in family.toml |

A good order for a new project: 00, 01, 07, 08, then 02 → 03 → 04 → 05 for each
story, with 06 whenever a picture is involved. Write the header's standfirst
and dek last.

## What every prompt assumes

Give the assistant these with any prompt (the project's `AGENTS.md` already
points at them):

- the kit's [docs/editorial-rules.md](../docs/editorial-rules.md): no living
  person named, evidence labels, sources not trees, spellings as written;
- `research/candidates.md` (from `fhk candidates`);
- the command list: `fhk person <ID>`, `fhk source add`, `fhk finding add`,
  `fhk build`, `fhk check`, and `fhk fs sql "<query>"` for anything else in the
  database.

## Where to look: sources that are usually free

- **FamilySearch** itself: the person's Sources and Memories tabs, and the
  record collections search (often images of the original register).
- **Find a Grave / BillionGraves**: gravestone photographs (the stone, not the
  transcriber's summary).
- **Internet Archive** (archive.org) and **HathiTrust**: county histories, town
  histories, published vital records, genealogies, regimental histories, almost
  all pre-1929 and full text.
- **Chronicling America** (Library of Congress) and state newspaper archives:
  obituaries, notices, local news to 1963.
- **National archives**: US NARA (census, military service and pension files,
  passenger lists, land entries via BLM GLO), The National Archives (UK),
  Ireland's census 1901/1911 and civil records, and their equivalents.
- **State, county and town archives**: deeds, probate, court records; many have
  digitised indexes.
- **Wikipedia and Wikisource** for context, never for genealogy; follow their
  citations.

Paid sources (Ancestry, Newspapers.com, Fold3, FindMyPast) are fine to use if
you have them; cite the underlying record, not the site.
