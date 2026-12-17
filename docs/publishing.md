# Publishing

The site is the `site/` folder of your project: static HTML, CSS, a little
JavaScript and images. It reads nothing from `data/` at runtime, so any static
host works.

Before every publish:

```bash
fhk build
fhk check --strict
```

`--strict` fails while any placeholder remains. Drop it for a work-in-progress
preview, never for the public site.

## Cloudflare Pages

Connect the project's git repository, then:

| Setting | Value |
| --- | --- |
| Production branch | `main` |
| Framework preset | None |
| Build command | *(none)* |
| Build output directory | `site` |

Or without git: `npx wrangler pages deploy site --project-name smith-history`.

To keep a draft private while you work, put the site behind Cloudflare Access
(free for small teams) and invite relatives by email.

## GitHub Pages

Commit the project (`data/` is already ignored), then in the repository's
Settings → Pages, deploy from a branch and choose the `/site` folder. If Pages
only offers `/` and `/docs`, rename `site/` to `docs/` and set nothing else:
the kit finds `site/` by name, so keep a symlink `ln -s docs site`.

## Netlify

Drag the `site/` folder onto app.netlify.com/drop, or connect the repository
with the publish directory `site` and no build command.

## Checking the deploy

Set `[site] url` in `family.toml`, then:

```bash
fhk verify-deploy
```

It hashes the live page (bypassing caches) and compares it with the local file.
Edge caches can serve the previous version for a few minutes after a deploy;
run it again if it says DIFFERENT straight away.

## What never to publish

- `data/`: the database has every living relative FamilySearch showed you, and
  `data/` holds your sign-in token.
- `research/`: dossiers and candidate lists are working notes; they print
  person IDs and family details freely and are not checked for the living.
- GEDCOM exports from `fhk fs tree gedcom`: they contain the living.
