# 08 · Name and date the crossings

> The site is organised around the migrations that brought the family to
> {{HOME}}. Until they are configured, `fhk build` derives one crossing per origin
> with estimated dates. Replace that with the real history.
>
> 1. Run `fhk build` and read its "immigrants" line, the crossings figure and the
>    crossings table under `#records`. Then list every immigrant with
>    `fhk candidates` (section 2), and query details with `fhk fs sql`.
> 2. **Group the immigrants into historical migrations**, not just countries. Two
>    people from England a century apart belong to different migrations; a
>    Dutch-born child of English exiles belongs with the English. Look for
>    clusters in origin, date and landing place, and match each cluster to a
>    known migration (with sources): for the US, for example, the Great
>    Migration to New England (1620–1640), New Netherland (1624–1664), the
>    Palatine migration (1709–1760s), the Ulster Scots (1718–1775), the Famine
>    Irish (1845–1855), the German '48ers and after, Scandinavian homesteaders,
>    southern and eastern Europeans (1880–1924).
> 3. **Date each crossing** from the history and the family's own evidence (first
>    record in the new country), not from the estimate.
> 4. Propose the `[[crossings]]` entries for family.toml: `num`, `name`, `start`,
>    `end`, `origins`, and `born_from` where a whole later era should be one
>    crossing regardless of origin. Every immigrant must fall in exactly one; the
>    build refuses otherwise and names the stragglers.
> 5. Note any immigrant who looks wrong (born abroad by a place-name error, an
>    impossible date) and record a finding rather than forcing them into a
>    crossing.
>
> Show me the proposal with the evidence for each crossing before editing
> family.toml. After I approve: edit, `fhk build`, and update the nav's
> "Crossings" group and one era opener per crossing in `site/index.html` (copy the
> `era-1` pattern), leaving their body text as `todo` placeholders for
> prompts/03 and 04.
