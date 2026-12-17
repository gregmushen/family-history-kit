"""The gate before publishing: `fhk check`.

Fails (exit 1) on anything that must never ship:
  * a generated block that is stale against the database
  * a living relative named anywhere on the site
  * broken HTML structure or duplicate ids
  * an image the page references that does not exist, or has no alt text
  * a word the house style forbids ([checks] forbidden in family.toml)

Warns on work left to do: template placeholders still on the page.
"""
import collections
import os
import re
from html.parser import HTMLParser

from . import build
from .config import load as load_config
from .tree import load as load_tree

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
SVG = {"path", "rect", "line", "text", "tspan", "g", "svg", "circle", "sup", "polyline", "polygon", "ellipse"}


class Structure(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack, self.errors, self.imgs = [], [], []

    def handle_starttag(self, tag, attrs):
        if tag == "img":
            self.imgs.append(dict(attrs))
        if tag not in VOID and tag not in SVG:
            self.stack.append((tag, self.getpos()[0]))

    def handle_endtag(self, tag):
        if tag in VOID or tag in SVG:
            return
        if any(t == tag for t, _ in self.stack):
            t, line = self.stack[-1]
            if t != tag:
                self.errors.append(f"line {self.getpos()[0]}: </{tag}> closes <{t}> from line {line}")
            while self.stack and self.stack.pop()[0] != tag:
                pass
        else:
            self.errors.append(f"line {self.getpos()[0]}: stray </{tag}>")


def living_names(cfg, tree):
    names = set(tree.living_names()) | set(cfg["checks"].get("extra_living", []) or [])
    extra = os.path.join(cfg.project, "data", "living.txt")
    if os.path.exists(extra):
        names |= {ln.strip() for ln in open(extra, encoding="utf-8") if ln.strip() and not ln.startswith("#")}
    # A name of one word ("Mary") would match everywhere and protects nobody.
    # [checks] allow lists names a living relative shares with an ancestor the
    # page legitimately names; check those by hand.
    allow = set(cfg["checks"].get("allow", []) or [])
    return sorted(n for n in names if len(n.split()) >= 2 and n not in allow)


def run(strict=False, start=None):
    cfg = load_config(start)
    bad, warn = [], []
    if build.run(check=True, start=start):
        bad.append("generated blocks are stale (see above)")
    tree = load_tree(cfg)
    living = living_names(cfg, tree)
    forbidden = cfg["checks"].get("forbidden", []) or []

    for path in (cfg.page, cfg.ruled_out_page):
        if not os.path.exists(path):
            continue
        name = os.path.relpath(path, cfg.project)
        html = open(path, encoding="utf-8").read()
        p = Structure()
        p.feed(html)
        if p.stack:
            bad.append(f"{name}: unclosed " + ", ".join(f"<{t}> (line {ln})" for t, ln in p.stack[:5]))
        bad += [f"{name}: {err}" for err in p.errors[:5]]
        dupes = [k for k, v in collections.Counter(re.findall(r'\sid="([^"]+)"', html)).items() if v > 1]
        if dupes:
            bad.append(f"{name}: duplicate ids {dupes[:8]}")
        text = re.sub(r"\s+", " ", html)
        for n in living:
            pat = r"\s+".join(map(re.escape, n.split()))
            if re.search(r"(?<![\w-])" + pat + r"(?![\w-])", text):
                bad.append(f"{name}: LIVING PERSON NAMED: {n}")
        for img in p.imgs:
            src = img.get("src", "")
            if not src.startswith(("http:", "https:", "data:")):
                if not os.path.exists(os.path.join(cfg.site_dir, src.split("?")[0])):
                    bad.append(f"{name}: missing image {src}")
            if not img.get("alt"):
                bad.append(f"{name}: image without alt text: {src}")
        for pat in forbidden:
            hits = re.findall(pat, re.sub(r"<[^>]+>", " ", html), re.I)
            if hits:
                bad.append(f"{name}: {len(hits)} × forbidden /{pat}/")
        todo = len(re.findall(r'class="[^"]*\btodo\b[^"]*"', re.sub(r"<!--.*?-->", "", html, flags=re.S)))
        if todo:
            warn.append(f"{name}: {todo} placeholder(s) still to write (class=\"todo\")")
    for w in warn:
        print("  warning: " + w)
    for b in bad:
        print("  FAIL: " + b)
    if strict and warn:
        bad.append("strict: placeholders remain")
    if bad:
        return 1
    print(f"  all checks pass · {len(living)} living names guarded")
    return 0
