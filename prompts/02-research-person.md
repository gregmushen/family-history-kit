# 02 · Research one person

> Research **{{NAME}}** (FamilySearch ID **{{ID}}**) for the family history, following
> the kit's docs/editorial-rules.md.
>
> **Start from what we have.** Run `fhk person {{ID}}` for the dossier, line of
> descent and any findings already recorded. Run
> `fhk fs sql "SELECT * FROM fs_persons WHERE pid='{{ID}}'"` for every stored field,
> and read the person's page at
> https://www.familysearch.org/tree/person/details/{{ID}}: the Sources and Memories
> tabs, and the record images behind each source where they can be viewed.
>
> **Then go to the records.** Search, in roughly this order, and keep going until
> new sources stop adding facts:
>
> 1. vital records: baptism/birth, marriage, burial/death, in the parish or town
>    register, or the published transcription of it;
> 2. census and tax lists, for where they lived and with whom;
> 3. land, probate and court: deeds, wills, inventories, guardianships, suits;
> 4. military: muster rolls, service records, pension and bounty-land files;
> 5. church: membership, admission, discipline, office-holding;
> 6. newspapers: notices, obituaries, local news;
> 7. published histories: the county or town history, a family genealogy, a
>    regimental history; and scholarly work if the person or place has any;
> 8. gravestone: the stone itself, from a photograph.
>
> For each source you actually consult, record it:
> `fhk source add --title "…" --kind {book|newspaper|archive|deed|…} --reliability {primary|derivative|authored|user-contributed} --creator "…" --year … --url …`.
> A family tree, Find a Grave summary or online genealogy is
> `user-contributed`: follow it to what it cites.
>
> **Record what you establish**, one claim at a time, as you go:
> `fhk finding add --pid {{ID}} --claim "…" --verdict {documented|supported|tradition|unproven|unresolved|refuted} --reasoning "…" --source <slug>:<supports|refutes|conflicts|context>:<page or entry>`.
> *Documented* needs two independent records. Where the tree says one thing and
> the record another, add `--field birth_date --tree-value "…" --our-value "…"`.
> If a claim is refuted or unresolved and a reader might meet it elsewhere (a
> wrong parent, an impossible date, a famous connection that fails), also add
> `--section people|dates|legends|conflicts|unproven` and `--provenance "where
> the claim circulates"` so it appears on the ruled-out page.
>
> **Write the dossier** to `research/people/{{ID}}.md`:
>
> - vitals, each with its source and verdict;
> - a dated timeline of everything the records place them doing;
> - the people around them (spouse, children, parents, neighbours, minister,
>   commanding officer) who recur in the records;
> - direct quotations from documents worth quoting, spelled as written, with the
>   exact citation;
> - what is claimed about them that you could not confirm, and what you
>   rejected and why;
> - open questions, and which record would settle each;
> - pictures found, with where each came from (do not judge them here; that is
>   prompts/06-images.md).
>
> Finish with three sentences: what is actually known, what the most
> interesting thing is, and whether there is a section here.
>
> Never invent a source, a quotation or a page number. If you cannot open a
> record, say so and cite what you could see. Never record or repeat details of
> living people.
