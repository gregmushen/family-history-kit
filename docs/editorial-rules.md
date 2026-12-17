# Editorial rules

The rules this kit was built around. The tooling enforces the first one; the
rest are on you and on whoever, human or AI, writes with you. Give this file to
your assistant along with the prompts.

## The living

1. **No living person is named, dated or placed.** Not in the text, not in a
   caption, not in the alt text of an image, not in a figure. The lineage
   appendix stops each chain at the last person who has died and says only how
   many generations follow. `fhk check` fails if a living name from the
   database, `[checks] extra_living` or `data/living.txt` appears anywhere.
2. This includes you. The root of the tree is a living person in most projects;
   the site is about your ancestors, written by someone who is not named on it.
3. Recently dead people have living children who may not want their parent's
   divorce on the internet. Use judgement past about 1950.

## Evidence

4. **Every claim says how strong it is.** Use the same words throughout:
   - *documented*: carried by two or more **independent** records (a baptism and
     a will, not two indexes of the same baptism);
   - *supported*: one good record, or several that may share a source;
   - *tradition*: the family says so, or a printed genealogy does, without
     citing anything checkable;
   - *unproven*, *unresolved* (sources disagree), *refuted*.
5. **A tree is not a source.** FamilySearch, Ancestry, WikiTree, Geni and
   Find a Grave are other people's conclusions. Follow them to the record they
   cite, and cite the record.
6. **Write down what you threw out.** Every refuted claim, impossible date and
   wrong portrait becomes a finding with its reasoning, and appears on
   `ruled-out.html`. A family history that hides its corrections will have the
   same errors put back by the next relative who finds the old tree.
7. **Be suspicious in proportion to fame.** Royal descents, Mayflower
   passengers, Revolutionary officers, Native "princesses", coats of arms and
   "three brothers who came over" attach themselves to trees because they are
   attractive. They need the most proof, not the least.
8. **Dates before about 1750, and deep generations generally, are mostly
   guesses.** The kit stops trusting ages past `reliable_generation` (12) for
   this reason. Check `fhk fs evidence` for where your own tree degrades.

## Writing

9. **Spellings as the clerk wrote them.** Quote a document exactly, including
   its spelling and capitals. Use modern spelling in your own sentences.
10. **No invented interiority.** We do not know what anyone felt on the ship.
    We can know the ship, the weather, the passenger list, what the voyage
    usually did to people, and what happened next. Write that. The thesis of
    the template says it best: we cannot recover their inner lives, but we can
    recover the world they inhabited.
11. **Name the person the way the tree does**, so the build can link it to the
    appendix, or add an alias. Titles are fine ("Rev. John Smith").
12. **Lead with the concrete.** The headline of a section says what happened.
    The first paragraph says it again with a date and a place.
13. **Figures first, prose second.** Write the prose around a figure after you
    have read the figure. If the prose and a figure disagree, the figure is
    drawn from the data; check the prose.
14. **Numbers in prose drift; numbers in figures do not.** Prefer pointing at a
    figure to retyping its numbers. When you must type one, re-check it after
    every export.

## Images

15. **A picture is a claim.** Date it by costume, photographic process, or
    engraving style before attaching it to anyone. Portraits before about 1840
    are paintings or engravings, which ordinary people rarely sat for. See
    `prompts/06-images.md`.
16. **Never upscale a thumbnail.** FamilySearch portraits are 200 px; show them
    at 200 px.
17. **Credit and rights.** Use public-domain material, material you own, or
    material you have permission for, and say where each image came from.

## Housekeeping learned the hard way

18. **Generated blocks are never edited by hand.** Change the data or
    `family.toml` and rebuild.
19. **`<b>` is structural in four places**: stat figures, the name in a
    `.person .who`, the year column in `.ladder` and `.waypoints`. If you or an
    assistant "remove bold", restrict it to body paragraphs and never touch a
    number.
20. **Verify a deploy by hash, not by size.** Changing 544 to 560 does not change
    a file's length. `fhk verify-deploy` compares hashes.
