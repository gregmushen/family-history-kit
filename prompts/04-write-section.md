# 04 · Write a section

> Write the section on **{{STORY}}** into `site/index.html`, from the research in
> {{research/people/…md, research/context/…md}}. Follow the kit's
> docs/editorial-rules.md exactly.
>
> **Choose the form.**
> - a story section (`<section data-anchor id="…">` with kicker, h2, lead, body,
>   and a `.note` for what the record cannot tell us) for an episode or a place;
> - a portrait spread (`class="spread"`) for one person with a picture;
> - an era opener (`data-colophon` + `data-era`) for a crossing.
> Copy the pattern from the template sections already in the page; do not invent
> new classes. Give it a short, stable id and add a link to the index in the
> `<nav>` (with a `.sub` of place or year).
>
> **Write it.**
> - The headline says what happened. The lead says it again in two sentences with
>   a date and a place.
> - Build from documents: what the records place them doing, then the context
>   that explains it. Every factual sentence must trace to the dossier or context
>   brief. If it does not, leave it out or go back to research.
> - Mark strength in the prose: say "the register records", "a county history of
>   1882 says", "family tradition holds". Single-source claims say so.
> - Quote documents exactly, spelling and all, with the source named in the text
>   or in a `<cite>`.
> - Name people exactly as the tree does (or as an alias in family.toml), so the
>   build links them to the appendix. Give a person's dates the first time they
>   appear.
> - No invented thoughts, feelings, dialogue or weather. No "must have", "would
>   have", "surely". If the record is silent, the page says it is silent.
> - Roughly 300–900 words for a story section; longer only if the material
>   earns it. Prose, not bullet points.
> - No living person, in any form.
>
> **Then:**
> 1. Remove the `todo` class from anything you replaced. Delete template
>    placeholder sections you are not using.
> 2. `fhk build`: read its report. If it says a name you used is ambiguous, add
>    an alias to `[lineages.aliases]` in family.toml and build again.
> 3. `fhk check`. Fix everything it reports.
> 4. Give me a summary: what the section claims, each claim's strength, anything
>    you left out because it could not be supported, and anything that should go
>    through prompts/05-fact-check.md with particular care.
