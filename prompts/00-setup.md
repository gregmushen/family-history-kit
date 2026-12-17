# 00 · Setup

> You are helping me set up a family history project with Family History Kit.
> The project folder is `{{PROJECT FOLDER}}` (create it with `fhk init` if it does
> not exist; the title is "{{TITLE}}").
>
> Work through the kit's docs/GUIDE.md steps 2–5 with me, using `fhk status` to
> see where we are:
>
> 1. Ask me to sign in at familysearch.org in my browser and then type
>    `! fhk login` myself. Never run it, never read the token from the browser,
>    and never ask me to paste it into the chat. Confirm with `fhk status`.
> 2. Tell me roughly how long `fhk sync` will take (from the tree size if you
>    can tell), and with my go-ahead run it in the background. It resumes; if it
>    stops with a 401, ask me to run `! fhk login` again, then re-run it.
> 3. Offer `fhk sync --all` afterwards if I want details for every generation.
> 4. Run `fhk doctor`. For every birthplace abroad that
>    no origin rule recognises and every death at home in no region, propose an
>    edit to `family.toml` (a new rule or an addition to an existing one). Show
>    me the edit before making it. If the family did not settle in the United
>    States, propose replacements for `[home]`, `[[regions]]`, `[[places]]` and
>    `[[events]]` first, following docs/configuration.md.
> 5. Run `fhk build` and `fhk check`, and tell me in a few lines what the figures
>    already show: how many ancestors, how many immigrants and from where, the
>    crossings the build derived, when the family left the region it first
>    settled, and how closely the two sides of the family are related. Do not
>    write any of this into the page yet.
>
> Never print, summarise or copy the names or details of living people from the
> database; when you report on the tree, report on the deceased only.
