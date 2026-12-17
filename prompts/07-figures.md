# 07 · Read the figures, then write around them

> The figures in `site/index.html` are generated from the database by
> `fhk build`. Their captions are deliberately plain: they state what is drawn
> and a number or two. The interpretation belongs in the hand-written prose
> around them. Write that prose.
>
> For each figure (the `CHART:`, `ATLAS:` and `FIGURE:` blocks):
>
> 1. **Read it properly.** Open the page with `fhk serve`, and read the SVG's
>    numbers and the caption. Where you need more, query the database:
>    `fhk fs sql "…"` (tables `fs_persons`, `fs_couples`, `fs_edges`).
> 2. **Say what it shows** in one or two sentences, with the specific number or
>    turning point: the generation in which the family left its first region,
>    the crossing that arrived on only one side of the family, the route most
>    travelled, how many were alive at a war.
> 3. **Say what it does not show.** Small cohorts (the n printed above each
>    column), estimated crossing dates (marked "c."), the thinning toward the
>    present that is the record's and not the family's, dates beyond
>    `reliable_generation`.
> 4. **Connect it to the stories** already on the page, with links to their
>    sections (`<a href="#id">`).
>
> Write this as a short `<p>` before or after the figure, outside the markers
> (anything between `<!-- X:name -->` and `<!-- /X:name -->` is overwritten on
> every build). Keep each to two to five sentences. Also write the `#migration`
> and `#lives` section leads, replacing their `todo` placeholders.
>
> Prefer pointing at the figure to retyping its numbers. When you do type a
> number, note it in your summary so it can be re-checked after the next
> export.
>
> If a figure is misleading for this family (a region scheme that lumps the
> wrong states together, a crossing that should be split), say so and propose
> the `family.toml` change rather than writing around it.
