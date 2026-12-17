"""ruled-out.html: everything the record considered and threw out.

Family histories publish what survived. This page is the other half, generated
from fs_findings and fs_sources so its counts can never drift from the
research. Only the editorial framing below is written here.
"""
from .svg import e
from .tree import connect

SECTIONS = [
    ("people", "Rejected", "People who are not ancestors",
     "Names that attach themselves to a tree because they are famous, or because the spelling matched."),
    ("dates", "Rejected", "Impossible dates",
     "Events recorded in places or years that cannot be true. Excluded from the figures on the main page."),
    ("faces", "Doubtful", "Faces that cannot be theirs",
     "Costume, photographic process and the age of the sitter date a picture. These do not match the person."),
    ("legends", "Doubtful", "Legends", "Stories the family tells that the records do not bear out."),
    ("conflicts", "Unsettled", "Records that disagree",
     "Neither source is obviously the weaker. The main page carries both."),
    ("unproven", "Unsettled", "Claimed, not shown",
     "Longstanding and specific, and still without the document that would settle them."),
]
GROUPS = [("Rejected", ["people", "dates"]), ("Doubtful", ["faces", "legends"]),
          ("Unsettled", ["conflicts", "unproven"])]
CHIP = {("refuted", "people"): ("v-out", "Rejected"), ("refuted", "dates"): ("v-out", "Excluded"),
        ("refuted", "faces"): ("v-out", "Not them"), ("refuted", "legends"): ("v-legend", "Legend"),
        ("tradition", "legends"): ("v-legend", "Legend"),
        ("unproven", "people"): ("v-open", "Not published"), ("unproven", "unproven"): ("v-open", "Unproven"),
        ("unresolved", "conflicts"): ("v-conflict", "Unresolved"),
        ("supported", "unproven"): ("v-open", "Single source")}
ROLE_WORD = {"supports": "Supported by", "refutes": "Ruled out by", "conflicts": "In conflict", "context": "Context"}
VERDICT_LABEL = {"refuted": "How it was ruled out", "unresolved": "The gap", "unproven": "What is missing",
                 "supported": "What is missing", "tradition": "What is missing", "documented": "The evidence"}


def load(cfg, tree):
    if not tree.has_findings:
        return {}, {}
    db = connect(cfg.db_path)
    cols = {r["name"] for r in db.execute("PRAGMA table_info(fs_findings)")}
    if "section" not in cols:
        db.close()
        raise SystemExit("fs_findings predates the presentation columns; run:  fhk research init")
    findings = {}
    for r in db.execute(
            "SELECT finding_id, section, pid, subject_label, claim, verdict, reasoning, provenance, "
            "title, note_label, note FROM fs_findings WHERE section IS NOT NULL AND superseded_by IS NULL "
            "ORDER BY section, finding_id"):
        findings.setdefault(r["section"], []).append(dict(r))
    # A finding filed under an unknown section would load and then never be
    # drawn. Fail loudly instead.
    unknown = set(findings) - {s[0] for s in SECTIONS}
    if unknown:
        db.close()
        raise SystemExit("unknown section(s) in fs_findings: " + ", ".join(sorted(unknown))
                         + "\nsection must be one of: " + ", ".join(s[0] for s in SECTIONS)
                         + " (or NULL for a finding that does not belong on ruled-out)")
    srcs = {}
    for r in db.execute(
            "SELECT fs.finding_id, s.title, s.creator, s.year, s.url, fs.role, fs.locator "
            "FROM fs_finding_sources fs JOIN fs_sources s USING (source_id) "
            "ORDER BY CASE fs.role WHEN 'refutes' THEN 0 WHEN 'conflicts' THEN 1 "
            "WHEN 'supports' THEN 2 ELSE 3 END, s.title"):
        srcs.setdefault(r["finding_id"], []).append(dict(r))
    db.close()
    return findings, srcs


def render_sources(rows):
    out = []
    for r in rows:
        cite = (f'<a href="{e(r["url"])}" rel="noopener">{e(r["title"])}</a>' if r["url"]
                else f'<b>{e(r["title"])}</b>')
        bits = [cite] + [e(r[k]) for k in ("creator", "year", "locator") if r[k]]
        out.append(f'<dd><em>{ROLE_WORD.get(r["role"], r["role"])}:</em> ' + " · ".join(bits) + "</dd>")
    return ("<dt>Sources</dt>\n      " + "\n      ".join(out)) if out else ""


def render(cfg, tree):
    findings, srcs = load(cfg, tree)
    site = cfg["site"]
    total = sum(len(v) for v in findings.values())
    counts = {k: len(v) for k, v in findings.items()}
    verdicts = {}
    for rows in findings.values():
        for f in rows:
            verdicts[f["verdict"]] = verdicts.get(f["verdict"], 0) + 1

    nav = []
    for group, sects in GROUPS:
        items = [f'<li><a data-navlink href="#{sid}">{e(title)}<span class="sub">{counts[sid]} '
                 f'{"entry" if counts[sid] == 1 else "entries"}</span></a></li>'
                 for sid, _, title, _ in SECTIONS if sid in sects and counts.get(sid)]
        if items:
            nav.append('    <div class="index-group">\n'
                       f'      <p class="index-label">{group}</p>\n'
                       '      <ul>\n        ' + "\n        ".join(items) + "\n      </ul>\n    </div>")

    body = []
    plates = cfg.get("ruled_out", {}).get("face_plates", []) or []
    for sid, kicker, title, lead in SECTIONS:
        rows = findings.get(sid)
        if not rows:
            continue
        body += [f'<section data-anchor id="{sid}">', f'  <p class="kicker">{kicker}</p>', f"  <h2>{e(title)}</h2>",
                 f'  <p class="lead">{e(lead)}</p>']
        if sid == "faces" and plates:
            body.append('  <div class="trio">')
            body += [f'    <figure><img class="plate" width="200" height="200" src="assets/img/{e(p["file"])}" '
                     f'alt="{e(p.get("alt", ""))}"><figcaption>{e(p.get("caption", ""))}</figcaption></figure>'
                     for p in plates]
            body.append("  </div>")
        for f in rows:
            cls, label = CHIP.get((f["verdict"], sid), ("v-open", f["verdict"].title()))
            name = f["title"] or f["subject_label"] or tree.people.get(f["pid"] or "", {}).get("name") or "Unattributed"
            body += ['  <article class="claim">',
                     f'    <div class="claim-head"><h3>{e(name)}</h3><span class="verdict {cls}">{label}</span></div>',
                     "    <dl>", f"      <dt>The claim</dt>\n      <dd>{e(f['claim'])}</dd>"]
            if f["provenance"]:
                body.append(f"      <dt>Where it came from</dt>\n      <dd>{e(f['provenance'])}</dd>")
            body.append(f"      <dt>{VERDICT_LABEL.get(f['verdict'], 'Assessment')}</dt>\n      <dd>{e(f['reasoning'])}</dd>")
            if f["note"]:
                body.append(f"      <dt>{e(f['note_label'] or 'Note')}</dt>\n      <dd>{e(f['note'])}</dd>")
            s = render_sources(srcs.get(f["finding_id"], []))
            if s:
                body.append("      " + s)
            body += ["    </dl>", "  </article>"]
        body.append("</section>\n")
    if not body:
        body = ['<section data-anchor id="empty">', '  <p class="lead">Nothing has been ruled out yet. '
                'Record a refuted or unsettled claim with <code>fhk finding add</code> and it appears here.</p>',
                "</section>"]

    v = e(site.get("asset_version", "1"))
    still_open = verdicts.get("unproven", 0) + verdicts.get("unresolved", 0)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Ruled out — {e(site["title"])}</title>
<meta name="description" content="Everything this family record considered and rejected: false ancestors, impossible dates, portraits that cannot be their subjects, legends, unresolved conflicts, and claims still unproven.">
<meta name="color-scheme" content="light">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="assets/classical.css?v={v}">
<link rel="stylesheet" href="assets/site.css?v={v}">
<script>
  if (!matchMedia('(prefers-reduced-motion: reduce)').matches
      && 'IntersectionObserver' in window) {{
    document.documentElement.classList.add('reveal-enabled');
  }}
</script>
</head>
<body>

<!-- Generated by `fhk build` from fs_findings. Do not edit by hand. -->

<a class="skip-link" href="#top">Skip to the list</a>

<aside data-rail aria-label="Index">
  <div class="rail-head">
    <a class="wordmark" href="./">{e(site["wordmark"])}</a>
    <p class="rail-sub">Ruled out</p>
  </div>

  <nav data-index aria-label="Sections">
{chr(10).join(nav)}
    <div class="index-group">
      <p class="index-label">Elsewhere</p>
      <ul>
        <li><a data-navlink href="./">← The record itself</a></li>
      </ul>
    </div>
  </nav>
</aside>

<main data-main>

<header id="top">
  <p class="kicker">A companion to the record · compiled {e(cfg.compiled)}</p>
  <h1 class="display">Ruled out.</h1>
  <p class="dek">Family histories publish what survived. This is the other half: every claim this
  record considered and threw out, every portrait that turned out to be somebody else, and every
  question still open. {total} {"entry" if total == 1 else "entries"}, each with where it came from and
  how it fell.</p>
  <p class="hint">Nothing on this page is on the main record</p>
</header>

<section class="stats" aria-label="Summary">
  <div class="stat stat--accent"><b>{total}</b><span>Entries</span></div>
  <div class="stat"><b>{verdicts.get("refuted", 0)}</b><span>Rejected outright</span></div>
  <div class="stat"><b>{counts.get("faces", 0)}</b><span>Wrong faces</span></div>
  <div class="stat"><b>{still_open}</b><span>Still open</span></div>
</section>

{chr(10).join(body)}
<section>
  <p class="grade" style="max-width:64ch">Anything on this page can move to the main record the
  moment a document turns up. That is the point of writing it down.</p>
  <a class="backlink" href="./">← Back to the record</a>

  <footer class="site-foot">
    {e(site["title"])} · compiled {e(cfg.compiled)} · deceased ancestors only
  </footer>
</section>

</main>

<script src="assets/site.js?v={v}"></script>
</body>
</html>
"""
