# 05 · Fact-check a section

> Fact-check the section `#{{SECTION ID}}` of `site/index.html` as a hostile
> reviewer would: a professional genealogist who assumes every family history is
> wrong until shown otherwise. You did not write it; do not defend it.
>
> 1. **List every factual claim** in the section, one per line: names,
>    relationships, dates, places, numbers, quotations, attributions, and every
>    sentence of historical context.
> 2. **Check each one** against its source, not against the dossier's summary of
>    it: open the record, the book page, the newspaper. For each claim, give a
>    verdict: *confirmed* (with the source), *weaker than stated* (the page says
>    documented but it rests on one source, or on a tree), *wrong*, or
>    *unverifiable* (you could not reach the source).
> 3. **Test the relationships.** For every "son of", "married", "ancestor of",
>    check `fhk person <ID>` and the underlying records. Watch for namesakes:
>    fathers and sons with the same name, cousins of the same name in the same
>    town, a man credited with a war he was too old or too young for. Check ages
>    against every event.
> 4. **Test the famous parts hardest**: royal or noble descent, a ship's passenger
>    list, military rank, office, a founding, a "first", a quotation attributed to
>    a person.
> 5. **Check the numbers in prose** against the figures and against
>    `fhk fs sql`. A number typed into prose goes stale after the next export.
> 6. **Check tone against evidence**: any "must have", invented feeling or
>    detail, or a tradition stated as fact.
> 7. **Check the living rule**: no living person named, dated, placed, pictured or
>    identifiable by description.
>
> Then fix the section: correct what is wrong, weaken what is overstated, cut
> what is unverifiable unless it can be marked as such. For every claim that
> turned out to be wrong and that readers may meet elsewhere, record it so it
> appears on the ruled-out page:
> `fhk finding add --pid <ID> --claim "…" --verdict refuted --reasoning "…" --section people|dates|legends --provenance "where it circulates" --source <slug>:refutes:<locator>`.
> Supersede any earlier finding this overturns with `--supersedes <id>`.
>
> Finish with `fhk build && fhk check`, and a table of every claim with its
> verdict and what you changed.
