# 06 · Pictures: find them, then doubt them

> Find pictures for **{{SUBJECT}}** and decide which can be used.
>
> **Where to look:** the person's Memories in FamilySearch (and their spouse's and
> children's), Find a Grave and BillionGraves photographs, the county or town
> history (engraved portraits and views), Wikimedia Commons, the Library of
> Congress, state and local historical societies and museums, and documents that
> are themselves worth showing: a signature, a deed, a patent drawing, a page of
> a register, a passenger list.
>
> **Then try to rule each one out.** A picture is a claim that this is them.
> Check:
>
> 1. **Date the picture.** Photographic process (daguerreotype 1839–60s,
>    ambrotype 1850s–60s, tintype 1856–1900s, carte de visite 1860s–1880s,
>    cabinet card 1870s–1900s), card mount and studio stamp; costume, hair and
>    collar; for paintings and engravings, the wig, the ruff, the cut of the coat.
>    Does that date fit the person's life and age in the picture?
> 2. **Class.** Before about 1840 only the well-off sat for portraits. A painted
>    portrait of a farmer or a servant is very unlikely; it is probably a
>    namesake, a later "artist's impression" or someone else entirely.
> 3. **Reuse.** Reverse-image-search it. The same image attached to several
>    different people, or a society emblem or coat of arms used as a face, is not
>    a portrait of any of them.
> 4. **Provenance.** Who uploaded it, from what original, with what caption? A
>    picture with no chain back to the family or an institution is a tradition at
>    best.
> 5. **Rights.** Public domain (generally anything published before 1929 in the
>    US, or a photographer dead more than 70 years elsewhere), your own family's
>    original, or permission. Note the source for the caption.
>
> **For each picture**, report: what it is, its date and how you dated it, the
> verdict (*use*, *use with caveat*, *reject*), the reasoning, and the credit
> line. Save usable ones to `site/assets/img/` with a short lowercase name,
> sized sensibly (never upscale; a FamilySearch portrait is 200 px and stays
> 200 px). Write alt text that describes what is visible, and a caption that says
> what it is, whose it is and how we know.
>
> For every rejected picture that circulates as the person, record it:
> `fhk finding add --pid <ID> --kind image --claim "This picture shows …" --verdict refuted --reasoning "…" --section faces --provenance "attached to the person in …"`,
> and, if the image is worth showing as a warning, add it to
> `[[ruled_out.face_plates]]` in family.toml.
>
> If no likeness survives, the section should say so. That is a fact about the
> record, and an honest one.
