"""Small helpers shared by the figures. No chart library: every figure is SVG
assembled as text, with colours from the design tokens rather than hex."""
import html

SIDE_COLOR = {"father": "var(--color-accent-700)",
              "both": "var(--color-accent-400)",
              "mother": "var(--color-neutral-900)",
              None: "var(--color-neutral-500)"}
SIDE_WORD = {"father": "father's side", "both": "both sides", "mother": "mother's side"}


def e(s):
    return html.escape(str(s) if s is not None else "", quote=True)


def smooth(points):
    """A path through points with horizontal-tangent cubic segments."""
    d = [f"M {points[0][0]:.1f} {points[0][1]:.1f}"]
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        cx = (x0 + x1) / 2
        d.append(f"C {cx:.1f} {y0:.1f} {cx:.1f} {y1:.1f} {x1:.1f} {y1:.1f}")
    return " ".join(d)


def side_legend(x, y, keys=("father", "both", "mother")):
    out, cx = [], x
    for k in keys:
        out.append(f'<circle cx="{cx:.0f}" cy="{y - 4:.0f}" r="4" fill="{SIDE_COLOR[k]}"/>')
        out.append(f'<text x="{cx + 9:.0f}" y="{y:.0f}" class="lg-t">{SIDE_WORD[k]}</text>')
        cx += 24 + len(SIDE_WORD[k]) * 6.0
    return "".join(out)


def swatches(items):
    """An HTML legend: [(label, colour)]."""
    return " ".join(f'<span><i style="background:{c}"></i>{e(n)}</span>' for n, c in items)


def wrap(text, width):
    words, lines, cur = text.split(), [], ""
    for w in words:
        if cur and len(cur) + len(w) + 1 > width:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    if cur:
        lines.append(cur)
    return lines


def ordinal(n):
    suf = {1: "st", 2: "nd", 3: "rd"}.get(n % 10 if n % 100 not in (11, 12, 13) else 0, "th")
    return f"{n}{suf}"


def figure(svg_open, body, caption, legend_html=""):
    leg = f'\n    <div class="drift-legend">{legend_html}</div>' if legend_html else ""
    return (f'  <figure class="chart-fig">{leg}\n    {svg_open}\n      {body}\n    </svg>\n'
            f'    <figcaption>{caption}</figcaption>\n  </figure>')


class Skip(Exception):
    """Raised by a figure the data cannot support. The build leaves a comment
    in place of the figure and keeps the marker, so the figure reappears by
    itself once the data arrives."""
