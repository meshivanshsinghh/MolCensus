"""Build the public report, docs/index.html, from scripts/report/report_data.json.

    python scripts/report/collect.py      # once, on the machine with the private local results
    python scripts/report/build_site.py   # anywhere: needs only report_data.json

INCLUDE_COURSE (environment variable, default "true") controls the course-paper results. Course content
is per-paper totals only: no SMILES, crops, page images, compound names or ground truth. With
INCLUDE_COURSE=false the page keeps only the public-data results.

The page is set like a LaTeX article: Latin Modern type, numbered sections, captioned figures and tables,
author-year references. It is one HTML file with inline CSS and inline SVG figures, so GitHub Pages serves it
as is. number() numbers sections, figures and tables in reading order and resolves [[sec-x]], [[fig-x]] and
[[tab-x]] references, so the version without course results numbers itself.
"""

from __future__ import annotations

import html
import json
import math
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "scripts" / "report" / "report_data.json"
OUT = ROOT / "docs" / "index.html"
INCLUDE_COURSE = os.environ.get("INCLUDE_COURSE", "true").strip().lower() == "true"
REPO = "https://github.com/meshivanshsinghh/MolCensus"
REPORT_DATE = "5 November 2026"
FONTS = "https://cdn.jsdelivr.net/npm/latex.css@1.12.0/fonts"  # Latin Modern, the default TeX typeface

# Teammates' numbers, from the group report (Syeda and Obaidullah, 2026) and the reports it cites.
OBAIDULLAH_READERS = {  # Table 3: exact-match accuracy (%) on cropped images; his crop counts in brackets
    "datasets": ["USPTO (5,704)", "UOB (5,740)", "JPO (449)", "CLEF (977)", "Wild (2,371)"],
    "MolScribe": [92.1, 87.3, 59.5, 80.8, 60.1], "MolNexTR": [86.0, 85.9, 51.2, 76.9, 54.5],
    "DECIMER": [56.9, 86.4, 39.4, 72.2, 37.8], "MolVec": [88.3, 80.2, 66.6, 84.7, 35.6],
    "MolGlyph": [72.5, 87.0, 57.5, 72.1, 63.2], "OCSRGlyph": [94.0, 86.8, 51.9, 90.7, 42.7],
}
OBAIDULLAH_BIOMINER = {"course": {"precision": 72.4, "recall": 34.5, "f1": 46.8},
                       "biovista": {"precision": 62.7, "recall": 58.7, "f1": 60.6, "papers": 145, "molecules": 2304},
                       "biovista_full_vs_table": [74, 40]}
SYEDA_BIOVISTA = {"MolGlyph": 67, "MolNexTR": 53, "MolScribe": 48, "n": 100}  # Table 1, strict canonical isomeric SMILES

# Published accuracies (fractions): MolScribe from Qian et al. (2023), Table 2; MolSight-base from its README;
# MolScribe and MolGlyph on BioVista from BioMiner's README at commit 17c6161 (BioMiner's matching rule).
PUBLISHED = {("uspto", "molscribe"): 0.926, ("uob", "molscribe"): 0.879, ("clef", "molscribe"): 0.889,
             ("acs", "molscribe"): 0.719, ("uspto", "molsight"): 0.912,
             ("biovista", "molscribe"): 0.455, ("biovista", "molglyph"): 0.764}

# AWS spend, checked in Cost Explorer on 2026-11-05. The account's usage is recorded at $0.00, so these rows give the
# same usage at us-east-2 on-demand list prices: Cost Explorer's g5.2xlarge hours for 3 and 4 November (3.14 and 8.33),
# and the g6.2xlarge run of 5 November from its start (03:00:49 UTC) to its stop after the upload (about 05:48 UTC).
COSTS = [  # (item, basis, US dollars at list price)
    ("Gemini for BioMiner", "1,059,125 input, 86,175 output and 457,281 thinking tokens", 6.48),
    ("Gemini for the recall-ceiling judge", "25 calls; thinking tokens were not recorded, so the real cost is higher", 0.80),
    ("AWS GPU instances", "11.5 hours of g5.2xlarge at $1.212 and about 2.8 hours of g6.2xlarge at $0.9776", 16.64),
    ("AWS disks, snapshots, IP and S3", "a 150 GB disk for about 2.4 days, snapshot storage, public IPv4 hours (approximate)", 1.20),
]

REFS = {  # key: (name in the text, year, entry in the reference list)
    "gulluoglu2026": ("Gulluoglu et al.", "2026", "Gulluoglu, H. S. A., et al. (2026). Practical use of advanced AI "
                      "frameworks on real-life scientific problems: Three case studies. <i>bioRxiv</i>. "
                      '<a href="https://doi.org/10.64898/2026.06.23.734132">doi:10.64898/2026.06.23.734132</a>'),
    "guan2026": ("Guan et al.", "2026", "Guan, Y., et al. (2026). VERDICT: Agreement beats pixel-space verification in "
                 "real-document OCSR. <i>arXiv</i> preprint."),
    "heller2015": ("Heller et al.", "2015", "Heller, S. R., McNaught, A., Pletnev, I., Stein, S., and Tchekhovskoi, D. "
                   "(2015). InChI, the IUPAC International Chemical Identifier. <i>Journal of Cheminformatics</i>, 7, 23. "
                   '<a href="https://doi.org/10.1186/s13321-015-0068-4">doi:10.1186/s13321-015-0068-4</a>'),
    "obaidullah2026": ("Obaidullah", "2026", "Obaidullah, M. (2026). Benchmarking existing tools for extracting SMILES "
                       "from paper PDFs. Unpublished course report, Northeastern University."),
    "qian2023": ("Qian et al.", "2023", "Qian, Y., Guo, J., Tu, Z., Li, Z., Coley, C. W., and Barzilay, R. (2023). "
                 "MolScribe: Robust molecular structure recognition with image-to-graph generation. <i>Journal of "
                 "Chemical Information and Modeling</i>, 63(7), 1925-1934. "
                 '<a href="https://doi.org/10.1021/acs.jcim.2c01480">doi:10.1021/acs.jcim.2c01480</a>'),
    "syeda2026": ("Syeda", "2026", "Syeda, M. F. (2026). Benchmarking optical chemical structure recognition models on "
                  "the BioVista dataset. Unpublished course report, Northeastern University."),
    "syeda_obaidullah2026": ("Syeda and Obaidullah", "2026", "Syeda, M. F., and Obaidullah, M. (2026). Benchmarking "
                             "molecular structure extraction from scientific PDFs: Group findings and Phase 2 plan. "
                             "Course report, Northeastern University."),
    "yan2026": ("Yan et al.", "2026", "Yan, J., et al. (2026). BioMiner: A multi-modal system for automated mining of "
                "protein-ligand bioactivity data from literature. <i>arXiv</i>. "
                '<a href="https://arxiv.org/abs/2604.21508">arXiv:2604.21508</a>'),
}

READER_NAMES = {"molscribe": "MolScribe", "molsight": "MolSight", "molglyph": "MolGlyph"}
PAPERS = ["1", "2", "4", "6", "16", "19"]
MINUS = "−"
SEGMENTS = [("found", "s1", "Found by a reader"), ("table", "s2", "Only in an R-group table"),
            ("reading", "s3", "Drawn in full, misread"), ("unresolved", "s4", "Unresolved")]


# ---------- formatting ----------

def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def pc(x: float | None, digits: int = 1) -> str:
    return "n/a" if x is None else f"{100 * x:.{digits}f}%"


def with_ci(r: dict) -> str:
    return f"{pc(r['value'])} <span class=ci>[{100 * r['low']:.1f}, {100 * r['high']:.1f}]</span>"


def signed(x: float) -> str:
    return ("+" if x >= 0 else MINUS) + f"{abs(100 * x):.1f}"


def esc(text: str) -> str:
    return html.escape(str(text), quote=True)


def cite(key: str, narrative: bool = False) -> str:
    """(Qian et al., 2023), or with narrative=True: Qian et al. (2023)."""
    name, year, _ = REFS[key]
    if narrative:
        return f'<a href="#ref-{key}">{name}</a> ({year})'
    return f'(<a href="#ref-{key}">{name}, {year}</a>)'


def table(name: str, caption: str, headers: list[str], rows: list[list], note: str = "", numeric_from: int = 1,
          total: bool = False) -> str:
    """A booktabs-style table with its caption above. total=True rules off the last row."""
    def cells(row: list, tag: str) -> str:
        return "".join(f"<{tag}{' class=num' if i >= numeric_from else ''}>{c}</{tag}>" for i, c in enumerate(row))

    body = "".join(f"<tr{' class=total' if total and i == len(rows) - 1 else ''}>{cells(r, 'td')}</tr>"
                   for i, r in enumerate(rows))
    note_html = f"<p class=note>{note}</p>" if note else ""
    return (f'<div class=tbl id="tab-{name}"><p class=caption>[[!tab-{name}]]: {caption}</p><div class=scroll><table>'
            f"<thead><tr>{cells(headers, 'th')}</tr></thead><tbody>{body}</tbody></table></div>{note_html}</div>")


def figure(name: str, inner: str, caption: str) -> str:
    return f'<figure id="fig-{name}">{inner}<figcaption>[[!fig-{name}]]: {caption}</figcaption></figure>'


def legend(items: list[tuple[str, str]]) -> str:
    """An HTML legend: a swatch per series, so identity never rests on color alone in the chart."""
    return "<div class=legend>" + "".join(f"<span><i class='sw {cls}'></i>{esc(name)}</span>" for cls, name in items) + "</div>"


def svg(width: int, height: float, body: str, label: str, variant: str = "") -> str:
    return (f'<svg class="chart {variant}" viewBox="0 0 {width} {height:.0f}" role="img" aria-label="{esc(label)}" '
            f'xmlns="http://www.w3.org/2000/svg">{body}</svg>')


def both(make, wide: int = 760) -> str:
    """The same figure for a wide and a narrow screen (CSS shows one)."""
    return make(wide, "wide") + make(360, "narrow")


def number(doc: str) -> str:
    """Number sections, figures and tables in reading order, then resolve the references to them.
    [[fig-x]] becomes a link reading "Figure 3"; [[!fig-x]] is the bare label, for captions."""
    labels, counts, main, appendix, top, sub = {}, {"fig": 0, "tab": 0}, 0, 0, "", 0
    for m in re.finditer(r'<(h2|h3|figure|div)([^>]*?) id="((sec|fig|tab)-[\w-]+)"', doc):
        tag, attrs, ref, kind = m.groups()
        if kind in counts:
            counts[kind] += 1
            labels[ref] = f'{"Figure" if kind == "fig" else "Table"} {counts[kind]}'
        elif tag == "h2":
            if "appendix" in attrs:
                appendix += 1
                top = chr(64 + appendix)
                labels[ref] = f"Appendix {top}"
            else:
                main += 1
                top = str(main)
                labels[ref] = f"Section {top}"
            sub = 0
        else:
            sub += 1
            labels[ref] = f"{'Appendix' if top.isalpha() else 'Section'} {top}.{sub}"
    doc = re.sub(r'(<h[23][^>]*? id="(sec-[\w-]+)">)',
                 lambda m: f'{m.group(1)}<span class=secnum>{labels[m.group(2)].split()[-1]}</span>', doc)
    return re.sub(r"\[\[(!?)((?:sec|fig|tab)-[\w-]+)\]\]",
                  lambda m: labels[m.group(2)] if m.group(1) else f'<a href="#{m.group(2)}">{labels[m.group(2)]}</a>', doc)


# ---------- figures ----------

def pipeline(width: int, variant: str) -> str:
    """The two pipelines as rows of boxes: (a) crop readers, (b) BioMiner."""
    lanes = [
        ("(a) Crop readers", [("Render pages", "PyMuPDF, 300 dpi", "104 pages"),
                              ("Detect drawings", "MolDetV2", "237 crops"),
                              ("Read each crop", "MolScribe, MolSight|or MolGlyph", "one SMILES per crop"),
                              ("Score each paper", "RDKit, against|the answer key", "recall, precision")]),
        ("(b) BioMiner", [("Page layout", "MinerU", "text, figures, tables"),
                          ("Detect drawings", "MolDetV2", "with page context"),
                          ("Read each crop", "MolGlyph", "one SMILES per crop"),
                          ("Link and fill tables", "Gemini 3.5 Flash", "labelled structures")]),
    ]
    narrow = width < 480
    parts, y = [], 4
    for lane, steps in lanes:
        parts.append(f'<text x="8" y="{y + 14}" class="t1">{lane}</text>')
        y += 26
        if narrow:
            for i, (title, tool, _) in enumerate(steps):
                cx = width / 2
                parts.append(f'<rect x="8" y="{y}" width="{width - 16}" height="46" class=box />'
                             f'<text x="{cx}" y="{y + 20}" class="t1 strong" text-anchor="middle">{title}</text>'
                             f'<text x="{cx}" y="{y + 37}" class="t2 small italic" text-anchor="middle">{tool.replace("|", " ")}</text>')
                y += 46
                if i < len(steps) - 1:
                    parts.append(f'<path d="M{cx},{y + 2}v11" class=arrow /><path d="M{cx - 4},{y + 9}l4,4l4,-4" class=arrow />')
                    y += 16
            y += 22
        else:
            gap, box_h = 26, 70
            box_w = (width - 16 - 3 * gap) / 4
            for i, (title, tool, out) in enumerate(steps):
                x = 8 + i * (box_w + gap)
                cx = x + box_w / 2
                tools = "".join(f'<text x="{cx:.1f}" y="{y + 44 + 15 * k}" class="t2 small italic" text-anchor="middle">{t}</text>'
                                for k, t in enumerate(tool.split("|")))
                parts.append(f'<rect x="{x:.1f}" y="{y}" width="{box_w:.1f}" height="{box_h}" class=box />'
                             f'<text x="{cx:.1f}" y="{y + 24}" class="t1 strong" text-anchor="middle">{title}</text>{tools}'
                             f'<text x="{cx:.1f}" y="{y + box_h + 18}" class="t3 small" text-anchor="middle">{out}</text>')
                if i < len(steps) - 1:
                    ax, ay = x + box_w + 3, y + box_h / 2
                    parts.append(f'<path d="M{ax:.1f},{ay}h{gap - 6}" class=arrow /><path d="M{ax + gap - 10:.1f},{ay - 4}l4,4l-4,4" class=arrow />')
            y += box_h + 40
    return svg(width, y - 10, "".join(parts), "The two pipelines MolCensus runs", variant)


def explainer(width: int, variant: str) -> str:
    """Why R-group tables defeat a crop reader: a made-up core with two open positions and a three-row table."""
    narrow = width < 480
    rows = [("a", "H", "CH₃"), ("b", "F", "OCH₃"), ("c", "Cl", "CF₃")]

    def core(cx: float, cy: float, r: float = 26) -> str:
        pts = [(cx + r * math.cos(math.radians(90 + 60 * k)), cy - r * math.sin(math.radians(90 + 60 * k))) for k in range(6)]
        a, b = pts[1], pts[5]
        return (f'<path d="M{" L".join(f"{x:.1f},{y:.1f}" for x, y in pts)}Z" class=bond />'
                f'<circle cx="{cx}" cy="{cy}" r="{0.55 * r:.1f}" class=bond-thin />'
                f'<path d="M{a[0]:.1f},{a[1]:.1f} l-22,-12" class=bond /><path d="M{b[0]:.1f},{b[1]:.1f} l22,-12" class=bond />'
                f'<text x="{a[0] - 26:.1f}" y="{a[1] - 14:.1f}" class="t1 atom" text-anchor="end">R¹</text>'
                f'<text x="{b[0] + 26:.1f}" y="{b[1] - 14:.1f}" class="t1 atom">R²</text>')

    def rtable(x: float, y: float) -> str:
        cols, w = [x, x + 44, x + 92], 150
        parts = [f'<path d="M{x - 8},{y}h{w}" class=rule />', f'<path d="M{x - 8},{y + 26}h{w}" class=rule-thin />',
                 f'<path d="M{x - 8},{y + 99}h{w}" class=rule />']
        parts += [f'<text x="{c}" y="{y + 18}" class="t1">{h}</text>' for c, h in zip(cols, ["Cmpd", "R¹", "R²"])]
        for i, row in enumerate(rows):
            parts += [f'<text x="{c}" y="{y + 46 + 21 * i}" class="t1">{v}</text>' for c, v in zip(cols, row)]
        return "".join(parts)

    def outcomes(x: float, y: float) -> str:
        blocks = [("Crop reader", ["reads the core with R¹ and R² left open,", "so none of the three compounds is found"]),
                  ("Table reader, such as BioMiner", ["combines the core with each row of the table",
                                                      "and returns compounds a, b and c"])]
        parts = []
        for k, (title, lines) in enumerate(blocks):
            top = y + 70 * k
            parts.append(f'<text x="{x}" y="{top}" class="t1 strong">{title}</text>')
            parts += [f'<text x="{x}" y="{top + 20 + 18 * m}" class="t2">{t}</text>' for m, t in enumerate(lines)]
        return "".join(parts)

    if narrow:
        body = (f'<text x="8" y="18" class="t1">(a) What the paper prints</text>' + core(80, 112) + rtable(178, 52)
                + f'<text x="8" y="190" class="t1">(b) What each kind of tool returns</text>' + outcomes(8, 218))
        return svg(width, 336, body, "Why R-group tables defeat a crop reader", variant)
    body = (f'<text x="8" y="18" class="t1">(a) What the paper prints</text>' + core(100, 122) + rtable(218, 52)
            + f'<text x="192" y="190" class="t3 small" text-anchor="middle">one drawing, three compounds</text>'
            + f'<path d="M396,110h26" class=arrow /><path d="M418,106l4,4l-4,4" class=arrow />'
            + f'<text x="440" y="18" class="t1">(b) What each kind of tool returns</text>' + outcomes(440, 70))
    return svg(width, 200, body, "Why R-group tables defeat a crop reader", variant)


def stacked(rows: list[dict], width: int, variant: str) -> str:
    """Horizontal stacked bars of molecule counts per paper, with a count axis."""
    narrow = width < 480
    left, right = (12, width - 40) if narrow else (84, width - 50)
    top_n = max(r["n"] for r in rows)
    scale = (right - left) / top_n
    parts, y, bar_h = [], 4, 16
    for row in rows:
        if narrow:
            parts.append(f'<text x="{left}" y="{y + 11}" class="t2 small">{esc(row["label"])}</text>')
            y += 16
        else:
            parts.append(f'<text x="{left - 10}" y="{y + 12}" class="t1" text-anchor="end">{esc(row["label"])}</text>')
        x = left
        for key, cls, name in SEGMENTS:
            if row[key]:
                w = row[key] * scale
                parts.append(f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="{bar_h}" class="{cls} seg">'
                             f'<title>{esc(row["label"])}: {name}, {row[key]}</title></rect>')
                x += w
        parts.append(f'<text x="{x + 6:.1f}" y="{y + 12}" class="t1 num small">{row["n"]}</text>')
        y += bar_h + (12 if narrow else 9)
    y += 4
    parts.append(f'<path d="M{left},{y}H{right}" class=axis-line />')
    for t in range(0, top_n + 1, 20):
        parts.append(f'<path d="M{left + t * scale:.1f},{y}v5" class=axis-line />'
                     f'<text x="{left + t * scale:.1f}" y="{y + 19}" class="t2 tiny num" text-anchor="middle">{t}</text>')
    parts.append(f'<text x="{(left + right) / 2:.1f}" y="{y + 38}" class="t2 small" text-anchor="middle">molecules</text>')
    return svg(width, y + 44, "".join(parts), "Course molecules per paper by what happened to them", variant)


def pr_map(points: list[dict], width: int, variant: str) -> str:
    """Precision against recall for every tool, with 95% intervals and dotted curves of equal F1."""
    narrow = width < 480
    left, top = 62, 14
    plot_w, plot_h = width - left - (16 if narrow else 150), (260 if narrow else 330)
    x_max = 0.5

    def X(r: float) -> float:
        return left + r / x_max * plot_w

    def Y(p: float) -> float:
        return top + (1 - p) * plot_h

    parts = []
    for t in [0, 0.1, 0.2, 0.3, 0.4, 0.5]:
        parts.append(f'<path d="M{X(t):.1f},{top}V{top + plot_h}" class=grid /><text x="{X(t):.1f}" y="{top + plot_h + 18}" class="t2 small num" text-anchor="middle">{int(t * 100)}%</text>')
    for t in [0, 0.25, 0.5, 0.75, 1.0]:
        parts.append(f'<path d="M{left},{Y(t):.1f}H{left + plot_w}" class=grid /><text x="{left - 8}" y="{Y(t) + 4:.1f}" class="t2 small num" text-anchor="end">{int(t * 100)}%</text>')
    for f in (0.3, 0.4, 0.5):
        pts = [(r, f * r / (2 * r - f)) for r in [f / 2 + 0.005 * k for k in range(1, 200)] if 0 < f * r / (2 * r - f) <= 1 and r <= x_max]
        d = "M" + " L".join(f"{X(r):.1f},{Y(p):.1f}" for r, p in pts)
        lx, ly = pts[-1]
        parts.append(f'<path d="{d}" class=iso /><text x="{X(lx) - 4:.1f}" y="{Y(ly) - 6:.1f}" class="t3 tiny" text-anchor="end">F1 = {f:.1f}</text>')
    parts.append(f'<rect x="{left}" y="{top}" width="{plot_w}" height="{plot_h}" class=frame />'
                 f'<text x="{left + plot_w / 2:.1f}" y="{top + plot_h + 38}" class="t1 small" text-anchor="middle">Recall</text>'
                 f'<text x="10" y="{top + plot_h / 2:.1f}" class="t1 small" text-anchor="middle" dominant-baseline="hanging" transform="rotate(-90 10 {top + plot_h / 2:.1f})">Precision</text>')
    for p in points:
        cx, cy = X(p["r"]), Y(p["p"])
        tip = esc(f'{p["name"]}: recall {pc(p["r"])}, precision {pc(p["p"])}')
        whisk = ""
        if p.get("rl") is not None:
            whisk = f'<path d="M{X(p["rl"]):.1f},{cy:.1f}H{X(p["rh"]):.1f}M{cx:.1f},{Y(p["pl"]):.1f}V{Y(p["ph"]):.1f}" class="ci-line {p["cls"]}-stroke"/>'
        mark = (f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="6" class="{p["cls"]} ring"/>' if not p.get("hollow")
                else f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="5.5" class="hollow {p["cls"]}-stroke"/>')
        dx, dy, anchor = p.get("label_narrow", p.get("label_at", (10, 4, "start"))) if narrow else p.get("label_at", (10, 4, "start"))
        label = "" if narrow and p.get("narrow_hide") else f'<text x="{cx + dx:.1f}" y="{cy + dy:.1f}" class="t1 small" text-anchor="{anchor}">{esc(p["short"] if narrow else p["name"])}</text>'
        parts.append(f'<g><title>{tip}</title>{whisk}{mark}{label}</g>')
    return svg(width, top + plot_h + 48, "".join(parts), "Precision against recall for each tool on the course papers", variant)


def dumbbell(rows: list[dict], width: int, variant: str) -> str:
    """Per structure type: linked recall, then all-extracted recall, with the published value as a diamond."""
    narrow = width < 480
    left = 14 if narrow else 150
    right = width - 30
    x_max = 0.7

    def X(v: float) -> float:
        return left + v / x_max * (right - left)

    parts, y = [], 8
    for t in [0, 0.2, 0.4, 0.6]:
        parts.append(f'<path d="M{X(t):.1f},4V{(len(rows)) * (72 if narrow else 58) + 8}" class=grid />')
    for row in rows:
        if narrow:
            parts.append(f'<text x="{left}" y="{y + 12}" class="t1 small">{esc(row["name"])}</text>')
            y += 22
        else:
            parts.append(f'<text x="{left - 14}" y="{y + 18}" class="t1" text-anchor="end">{esc(row["name"])}</text>')
        cy = y + 14
        a, b, pub = X(row["linked"]), X(row["all"]), X(row["published"])
        parts.append(f'<g><title>{esc(row["name"])}: linked {pc(row["linked"])}, all extracted {pc(row["all"])}, published {pc(row["published"])}</title>'
                     f'<path d="M{a:.1f},{cy}H{b:.1f}" class=gap-line />'
                     f'<circle cx="{a:.1f}" cy="{cy}" r="6" class="s1 ring"/><circle cx="{b:.1f}" cy="{cy}" r="6" class="s2 ring"/>'
                     f'<path d="M{pub:.1f},{cy - 7}l7,7l-7,7l-7,-7z" class="s3 ring"/></g>')
        lo, hi = sorted([(a, pc(row["linked"], 0)), (b, pc(row["all"], 0))])
        if hi[0] - lo[0] < 34:  # too close for two labels
            parts.append(f'<text x="{(lo[0] + hi[0]) / 2:.1f}" y="{cy + 24}" class="t2 tiny num" text-anchor="middle">{lo[1]} and {hi[1]}</text>')
        else:
            parts.append(f'<text x="{lo[0]:.1f}" y="{cy + 24}" class="t2 tiny num" text-anchor="middle">{lo[1]}</text>'
                         f'<text x="{hi[0]:.1f}" y="{cy + 24}" class="t2 tiny num" text-anchor="middle">{hi[1]}</text>')
        parts.append(f'<text x="{pub:.1f}" y="{cy - 12}" class="t3 tiny num" text-anchor="middle">{pc(row["published"], 0)}</text>')
        y += 72 if narrow else 58
    parts.append(f'<path d="M{left},{y}H{right}" class=axis-line />')
    for t in [0, 0.2, 0.4, 0.6]:
        parts.append(f'<path d="M{X(t):.1f},{y}v5" class=axis-line /><text x="{X(t):.1f}" y="{y + 18}" class="t2 tiny num" text-anchor="middle">{int(t * 100)}%</text>')
    parts.append(f'<text x="{(left + right) / 2:.1f}" y="{y + 36}" class="t1 small" text-anchor="middle">mean recall per paper</text>')
    return svg(width, y + 42, "".join(parts), "BioVista recall by structure type", variant)


def forest(rows: list[dict], width: int, variant: str) -> str:
    """Differences in precision with their paper-bootstrap 95% intervals, against a zero line."""
    narrow = width < 480
    left, right = (14, width - 20) if narrow else (230, width - 30)
    lo_v, hi_v = -0.15, 0.25

    def X(v: float) -> float:
        return left + (v - lo_v) / (hi_v - lo_v) * (right - left)

    parts, y = [], 10
    zero_bottom = 10 + len(rows) * (46 if narrow else 44)
    parts.append(f'<path d="M{X(0):.1f},4V{zero_bottom}" class=zero />')
    for row in rows:
        if narrow:
            parts.append(f'<text x="{left}" y="{y + 10}" class="t1 small">{esc(row["name"])}</text>')
            y += 18
        else:
            parts.append(f'<text x="{left - 14}" y="{y + 18}" class="t1 small" text-anchor="end">{esc(row["name"])}</text>')
        cy = y + 14
        lo, hi = X(row["low"]), X(row["high"])
        parts.append(f'<g><title>{esc(row["name"])}: {row["label"]}</title>'
                     f'<path d="M{lo:.1f},{cy}H{hi:.1f}M{lo:.1f},{cy - 5}v10M{hi:.1f},{cy - 5}v10" class="ci-line s1-stroke"/>'
                     f'<circle cx="{X(row["est"]):.1f}" cy="{cy}" r="5.5" class="s1 ring"/></g>'
                     f'<text x="{X(row["est"]):.1f}" y="{cy - 11}" class="t1 tiny num" text-anchor="middle">{row["est_label"]}</text>')
        y += 46 if narrow else 44
    parts.append(f'<path d="M{left},{y}H{right}" class=axis-line />')
    for t in [-0.1, 0, 0.1, 0.2]:
        lab = ("+" if t > 0 else MINUS if t < 0 else "") + f"{abs(round(t * 100))}"
        parts.append(f'<path d="M{X(t):.1f},{y}v5" class=axis-line /><text x="{X(t):.1f}" y="{y + 18}" class="t2 tiny num" text-anchor="middle">{lab}</text>')
    parts.append(f'<text x="{(left + right) / 2:.1f}" y="{y + 36}" class="t1 small" text-anchor="middle">difference in precision (points)</text>')
    return svg(width, y + 42, "".join(parts), "Precision gap between reader agreement and MolScribe's confidence", variant)


def slope(left_vals: dict, right_vals: dict, width: int, variant: str) -> str:
    """Rank of each reader on USPTO patent images and on the course papers."""
    narrow = width < 480
    xl, xr = (90, width - 90) if narrow else (round(width * 0.31), round(width * 0.69))
    colors = {"molscribe": "s1", "molsight": "s2", "molglyph": "s3"}
    rank_l = {t: i for i, t in enumerate(sorted(left_vals, key=lambda t: -left_vals[t]))}
    rank_r = {t: i for i, t in enumerate(sorted(right_vals, key=lambda t: -right_vals[t]))}

    def Y(rank: int) -> float:
        return 56 + rank * 54

    parts = [f'<text x="{xl}" y="20" class="t1 small" text-anchor="middle">USPTO patents</text>',
             f'<text x="{xr}" y="20" class="t1 small" text-anchor="middle">Course papers</text>',
             f'<text x="{xl}" y="36" class="t2 tiny italic" text-anchor="middle">accuracy per image</text>',
             f'<text x="{xr}" y="36" class="t2 tiny italic" text-anchor="middle">recall per molecule</text>']
    for t in colors:
        yl, yr = Y(rank_l[t]), Y(rank_r[t])
        parts.append(f'<g><title>{READER_NAMES[t]}: {pc(left_vals[t])} on USPTO, {pc(right_vals[t])} on the course papers</title>'
                     f'<path d="M{xl},{yl}L{xr},{yr}" class="slope-line {colors[t]}-stroke"/>'
                     f'<circle cx="{xl}" cy="{yl}" r="6" class="{colors[t]} ring"/><circle cx="{xr}" cy="{yr}" r="6" class="{colors[t]} ring"/></g>'
                     f'<text x="{xl - 14}" y="{yl + 4}" class="t1 small" text-anchor="end">{"" if narrow else READER_NAMES[t] + "  "}{pc(left_vals[t])}</text>'
                     f'<text x="{xr + 14}" y="{yr + 4}" class="t1 small">{pc(right_vals[t])}{"" if narrow else "  " + READER_NAMES[t]}</text>')
    return svg(width, Y(2) + 26, "".join(parts), "Reader ranking on patents and on real papers", variant)


def number_line(marks: list[dict], band: tuple[float, float], width: int, variant: str) -> str:
    """Values on a shared 80 to 100% scale, with the canonical-SMILES interval as a band."""
    left, right = 20, width - 20
    lo_v, hi_v = 0.80, 1.00

    def X(v: float) -> float:
        return left + (v - lo_v) / (hi_v - lo_v) * (right - left)

    parts = [f'<rect x="{X(band[0]):.1f}" y="62" width="{X(band[1]) - X(band[0]):.1f}" height="16" class="s1 band"/>',
             f'<path d="M{left},70H{right}" class=axis-line />']
    for t in [0.80, 0.85, 0.90, 0.95, 1.00]:
        parts.append(f'<path d="M{X(t):.1f},66V74" class=axis-line /><text x="{X(t):.1f}" y="92" class="t2 tiny num" text-anchor="middle">{int(t * 100)}%</text>')
    narrow = width < 480
    for m in marks:
        x = X(m["v"])
        up = m.get("up", True)
        ty = 40 if up else 114
        parts.append(f'<g><title>{esc(m["name"])}: {pc(m["v"])}</title><circle cx="{x:.1f}" cy="70" r="6" class="{m["cls"]} ring"/>'
                     f'<path d="M{x:.1f},{62 if up else 78}V{ty + (6 if up else -14)}" class=leader /></g>'
                     f'<text x="{x:.1f}" y="{ty - (14 if up else 0)}" class="t1 small" text-anchor="middle">{pc(m["v"])}</text>'
                     f'<text x="{x:.1f}" y="{ty + (0 if up else 14)}" class="t2 tiny" text-anchor="middle">{esc(m["short"] if narrow else m["name"])}</text>')
    return svg(width, 134, "".join(parts), "MolScribe on the UOB images under two matching rules", variant)


# ---------- data for the text and figures ----------

def loss_rows(d: dict) -> tuple[list[dict], dict]:
    """Per paper: course molecules found by any crop reader, and the cause of each miss."""
    rc, found = d["recall_ceiling"], d["readers_found_inchikey"]["by_paper"]
    rows = []
    for p in PAPERS:
        b = rc["by_paper"].get(p, {})
        rows.append({"label": f"Paper {p}", "paper": p, "n": found[p]["n"], "found": found[p]["found"],
                     "table": b.get("3", 0), "reading": b.get("1", 0), "unresolved": b.get("5", 0)})
    total = {k: sum(r[k] for r in rows) for k in ("n", "found", "table", "reading", "unresolved")}
    assert total["found"] + total["table"] + total["reading"] + total["unresolved"] == total["n"]
    return rows, total


def course_points(d: dict) -> list[dict]:
    """The precision-recall map's points: BioMiner's three rules, the readers and Obaidullah's run."""
    s = d["biominer_course"]["scores"]

    def pt(key: str, name: str, short: str, cls: str, at=(10, 4, "start"), hide=False) -> dict:
        r, p = s[key]["ALL"]["recall"], s[key]["ALL"]["precision"]
        return {"name": name, "short": short, "cls": cls, "r": r["value"], "p": p["value"], "rl": r["low"], "rh": r["high"],
                "pl": p["low"], "ph": p["high"], "label_at": at, "narrow_hide": hide}

    ob = OBAIDULLAH_BIOMINER["course"]
    return [pt("no_star", "BioMiner, every whole structure", "BioMiner, all", "s1", (12, -10, "start")),
            pt("linked", "BioMiner, linked only", "linked", "s1", (-12, -10, "end")),
            pt("all_extracted", "BioMiner, with table pieces", "with pieces", "s1", (12, 18, "start")),
            {**pt("molglyph", "MolGlyph", "MolGlyph", "s2", (12, -6, "start")), "label_narrow": (-12, -8, "end")},
            pt("molsight", "MolSight", "MolSight", "s2", (10, 18, "start"), hide=True),
            pt("molscribe", "MolScribe", "MolScribe", "s2", (-12, 12, "end")),
            {"name": "Obaidullah's run, BioMiner-Instruct, linked only", "short": "Obaidullah", "cls": "s3", "r": ob["recall"] / 100, "p": ob["precision"] / 100,
             "hollow": True, "label_at": (12, 4, "start")}]


# ---------- the article ----------

MATH_SCORES = """<div class=eq><math display=block>
<mi>R</mi><mo>=</mo><mfrac><mrow><munder><mo>∑</mo><mi>p</mi></munder><mo stretchy="false">|</mo><msub><mover><mi>M</mi><mo>^</mo></mover><mi>p</mi></msub><mo>∩</mo><msub><mi>M</mi><mi>p</mi></msub><mo stretchy="false">|</mo></mrow><mrow><munder><mo>∑</mo><mi>p</mi></munder><mo stretchy="false">|</mo><msub><mi>M</mi><mi>p</mi></msub><mo stretchy="false">|</mo></mrow></mfrac><mo>,</mo><mspace width="1.2em"/>
<mi>P</mi><mo>=</mo><mfrac><mrow><munder><mo>∑</mo><mi>p</mi></munder><mo stretchy="false">|</mo><msub><mover><mi>M</mi><mo>^</mo></mover><mi>p</mi></msub><mo>∩</mo><msub><mi>M</mi><mi>p</mi></msub><mo stretchy="false">|</mo></mrow><mrow><munder><mo>∑</mo><mi>p</mi></munder><mo stretchy="false">|</mo><msub><mover><mi>M</mi><mo>^</mo></mover><mi>p</mi></msub><mo stretchy="false">|</mo></mrow></mfrac><mo>,</mo><mspace width="1.2em"/>
<msub><mi>F</mi><mn>1</mn></msub><mo>=</mo><mfrac><mrow><mn>2</mn><mi>P</mi><mi>R</mi></mrow><mrow><mi>P</mi><mo>+</mo><mi>R</mi></mrow></mfrac>
</math><span>(1)</span></div>"""
M_HAT = "<math><msub><mover><mi>M</mi><mo>^</mo></mover><mi>p</mi></msub></math>"
M_REF = "<math><msub><mi>M</mi><mi>p</mi></msub></math>"


def abstract(d: dict) -> str:
    uob = d["public"]["uob"]["molscribe"]
    if not INCLUDE_COURSE:
        text = f"""Optical chemical structure recognition (OCSR) tools turn drawings of molecules into SMILES strings. We
score three of them, MolScribe, MolSight and MolGlyph, on public sets of cropped images (USPTO, UOB, CLEF, ACS and
BioVista), and we run BioMiner, a whole-document system, on 12 BioVista papers. For fully drawn structures, most of
BioMiner's shortfall against its published recall comes from linking structures to compound labels rather than from
reading them. The rule used to match molecules also matters: on UOB, MolScribe scores
{pc(uob['inchikey']['value'])} by InChIKey and {pc(uob['smiles']['value'])} by canonical SMILES, and most of the
difference is tautomers."""
        return f"<section class=abstract><h2>Abstract</h2><p>{text}</p></section>"
    rows, total = loss_rows(d)
    head = d["biominer_course"]["scores"]["no_star"]["ALL"]
    only = sum(d["biominer_course"]["only_biominer"].values())
    text = f"""Optical chemical structure recognition (OCSR) tools turn drawings of molecules into SMILES strings. They are
usually tested on single drawings already cut out of patents, where the best tools are right more than nine times in
ten. We test them instead on six complete medicinal chemistry papers whose answer key lists 220 distinct molecules.
Three crop readers, MolScribe, MolSight and MolGlyph, read the 237 drawings found by the MolDetV2 detector and between
them recover {total['found']} of {total['n']} molecules matched by InChIKey. We traced each of the
{d['recall_ceiling']['missed']} misses to a cause, using automatic tests and two AI judges that were first checked
against known answers. Of the misses, {total['table']} are never drawn as a complete structure; they exist only as rows
of R-group tables. A reader that works on one drawing at a time is therefore limited to between 34% and 37% recall on
these papers, and better reading could add at most {total['reading'] + total['unresolved']} molecules. BioMiner, which
fills in R-group tables with a language model, reaches {pc(head['recall']['value'])} recall at
{pc(head['precision']['value'])} precision when every whole structure it reads is counted, and it finds {only}
molecules that no crop reader found. On 12 BioVista papers, most of its shortfall for fully drawn structures comes from
linking structures to compound labels, not from reading them. Public image sets rank the three readers in a different
order from the course papers, and the choice between InChIKey and canonical SMILES moves one public score by nine
points."""
    return f"<section class=abstract><h2>Abstract</h2><p>{text}</p></section>"


def introduction(d: dict) -> str:
    items = []
    if INCLUDE_COURSE:
        rows, total = loss_rows(d)
        items += [f"On the six course papers, three crop readers together find {total['found']} of {total['n']} "
                  "molecules. Nearly all of the others exist only as rows of R-group tables, which caps the recall of "
                  "any crop reader at 34% to 37% ([[sec-losses]]).",
                  "BioMiner, run with Gemini 3.5 Flash, recovers some of those table compounds. On BioVista, its "
                  "shortfall is mostly in linking structures to labels, not in reading them ([[sec-biominer]] and "
                  "[[sec-biovista]]).",
                  "When all three readers agree on a drawing, the reading is right more often than MolScribe's most "
                  "confident readings, but six papers are too few to show that the difference is real ([[sec-agreement]]).",
                  "Public benchmarks rank the readers differently from the course papers, and the rule for matching "
                  "molecules moves one public score by nine points ([[sec-public]])."]
    else:
        items += ["On BioVista, BioMiner's shortfall for fully drawn structures is mostly in linking structures to "
                  "labels, not in reading them ([[sec-biovista]]).",
                  "The rule for matching molecules moves one public score by nine points ([[sec-public]])."]
    bullets = "".join(f"<li>{t}</li>" for t in items)
    course = """<p>This report measures how much of each paper the tools recover, using six papers with a complete answer
key, and asks where the missing molecules go. The main results are:</p>""" if INCLUDE_COURSE else """<p>This report
scores three crop readers on public image sets and BioMiner on whole BioVista papers. The main results are:</p>"""
    privacy = ("""<p>The six course papers are copyrighted journal articles and their answer key is private sponsor data.
This report therefore gives totals per paper and shows no molecule, drawing or compound name from them; the structure in
[[fig-explainer]] is invented.</p>""" if INCLUDE_COURSE else "")
    return f"""
<h2 id="sec-intro">Introduction</h2>
<p>An OCSR tool takes an image of a chemical structure and returns a machine-readable description of the molecule,
usually a SMILES string, a line of text that lists its atoms, bonds and rings. These tools are normally scored on
drawings that have already been cut out of a document, one molecule per image. On USPTO patent images, for example,
MolScribe reads 92.6% of molecules correctly {cite('qian2023')}.</p>
<p>A medicinal chemistry paper is a harder input. Its molecules sit inside reaction schemes and figures, next to compound
numbers, and a series of related compounds is often printed only once: a shared core with open positions, followed by a
table of substituents ([[fig-explainer]]). A tool that reads one cropped drawing at a time sees the core and nothing
else. Whole-document systems such as BioMiner {cite('yan2026')} add page layout analysis and a language model that links
structures to compound labels and fills in such tables.</p>
{figure("explainer", both(explainer), "A made-up R-group table. The paper prints one core with two open positions, "
        "R¹ and R², and a table of substituents in which each row defines a compound. A crop reader sees only the core; "
        "a table reader can build compounds a, b and c.")}
{course}
<ul>{bullets}</ul>
<p>Four faults during the project ran to completion without an error message. [[sec-failures]] describes them and the
checks that caught them.</p>
{privacy}"""


def data_section(d: dict) -> str:
    pub = d["public"]
    bv = d["biominer_biovista"]
    rows = []
    if INCLUDE_COURSE:
        _, total = loss_rows(d)
        rows.append(["Course papers", "6 whole papers, private", f"{total['n']} molecules"])
    rows += [["USPTO", "cropped patent images", f"{pub['uspto']['molscribe']['n']:,} images"],
             ["UOB", "cropped images", f"{pub['uob']['molscribe']['n']:,} images"],
             ["CLEF", "cropped images", f"{pub['clef']['molscribe']['n']:,} images"],
             ["ACS", "cropped journal images", f"{pub['acs']['molscribe']['n']:,} images"],
             ["BioVista crops", "cropped journal images", f"{pub['biovista']['molscribe']['n']:,} images"],
             ["BioVista papers", "whole papers", f"{bv['papers']} papers, {bv['by_type']['all']['linked']['recall']['n']} structures"]]
    course = ""
    if INCLUDE_COURSE:
        rows_, total = loss_rows(d)
        n = {r["paper"]: r["n"] for r in rows_}
        course = f"""
<p><i>Course papers.</i> Six medicinal chemistry articles used in AAI 6630 at Northeastern University (fall 2026), with an
answer key that lists every molecule each paper reports: 222 rows, 220 distinct molecules by canonical SMILES and
{total['n']} by InChIKey. Two papers dominate. Paper 19 has {n['19']} molecules and paper 4 has {n['4']}; papers 2, 1, 16
and 6 have {n['2']}, {n['1']}, {n['16']} and {n['6']}. Papers 4 and 19 define many compounds through R-group tables,
letter placeholders and linker boxes. The 17 molecules of paper 1 are named drugs drawn in full, and the four of paper
16 are macrocycles drawn under a colored heatmap of atom importance. The key gives each molecule's compound label but
not the page, figure or table where it appears.</p>"""
    return f"""
<h2 id="sec-data">Data</h2>{course}
<p><i>Public images.</i> Cropped single-molecule images come from MolScribe's evaluation archive {cite('qian2023')}: USPTO
patent drawings and the UOB, CLEF and ACS sets. BioVista {cite('yan2026')} adds labelled crops from journal papers and,
for whole-document tests, papers in which every structure is labelled; we use 12 of them. [[tab-data]] lists the
sizes.</p>
{table("data", "Data sets.", ["Set", "Kind", "Size"], rows,
       "Image counts are the images whose reference SMILES RDKit can read; ACS, for example, has 331 images, of which 277 are used.",
       numeric_from=2)}"""


def methods_section(d: dict) -> str:
    tracing = ""
    if INCLUDE_COURSE:
        tracing = f"""
<h3 id="sec-tracing">Tracing missed molecules</h3>
<p>Every course molecule that no crop reader found was assigned to one of five causes: drawn in full and cropped but
misread (reading loss); drawn in full but never cropped (detection loss); present only through an R-group table,
placeholder or linker box (table loss); absent from the paper's figures; or unresolved. A molecule stays unresolved
unless the evidence supports one of the other four.</p>
<p>The evidence comes in three layers. The answer key records only compound labels, which helped locate pages in the PDF
text but did not decide any cause. Three automatic tests come next. A second MolDetV2 pass at a confidence threshold of
0.05 (the pipeline uses 0.4), read with MolScribe, tests for detection loss. An exact substructure match of a reader's
output with open positions inside the missed molecule tests for table loss; the core must have at least eight atoms, and
the molecule may branch only at the open positions. A reading from the same paper with Tanimoto similarity of at least
0.8, whose closest reference molecule is the missed one, tests for reading loss.</p>
<p>The molecules left over went to two AI judges, Claude and Gemini 3.5 Flash. Both saw the same page images with the
crop boxes drawn in, and both answered blind. They were first tested on 213 molecules with known answers: the 73 found
molecules and every positive from the automatic tests. A judge label counted only if both judges gave it and both had
scored at least 90% on the known cases. When both judges contradicted an automatic label, that label was withdrawn and
the molecule marked unresolved. The full procedure is in
<a href="{REPO}/blob/main/docs/recall_ceiling.md"><code>docs/recall_ceiling.md</code></a>.</p>"""
    agreement = (" Paired comparisons of two selections of crops use 10,000 bootstrap draws shared by both selections, and "
                 "paired per-molecule outcomes use an exact McNemar test." if INCLUDE_COURSE else "")
    return f"""
<h2 id="sec-methods">Methods</h2>
<h3 id="sec-pipelines">Pipelines</h3>
<p>Both pipelines start from the same PDFs ([[fig-pipeline]]). In the crop-reader pipeline, PyMuPDF renders each page at
300 dpi, the <a href="https://huggingface.co/UniParser/MolDetv2">MolDetV2</a> detector cuts out every molecule drawing it
finds, and each reader converts each crop into one SMILES string. The three readers,
<a href="https://github.com/thomas0809/MolScribe">MolScribe</a> {cite('qian2023')},
<a href="https://github.com/hustvl/MolSight">MolSight</a> and MolGlyph {cite('yan2026')}, share the same 237 crops from
104 pages, so differences between them come from reading alone. MolScribe ran on a laptop CPU and on a GPU; MolSight and
MolGlyph ran in their own environments on an AWS GPU instance.</p>
<p>BioMiner {cite('yan2026')} works on the whole document. MinerU extracts the page layout, MolDetV2 finds the drawings,
MolGlyph reads them, and a language model links each structure to its compound label and fills in R-group tables. We ran
it with Gemini 3.5 Flash on Google Cloud Vertex AI in place of the authors' fine-tuned model, BioMiner-Instruct.</p>
{figure("pipeline", both(pipeline), "The two pipelines. Both start from the same PDFs, and the three crop readers share "
        "one set of 237 crops.")}
<h3 id="sec-scoring">Matching and scoring</h3>
<p>Crops do not line up one to one with answer-key entries. A drawing can be split across crops, and one crop can hold
several molecules. For each paper <i>p</i> we therefore compare the set of distinct predicted molecules, {M_HAT}, with the
set of distinct reference molecules, {M_REF}, as in the anchor study {cite('gulluoglu2026')}. Pooled over papers,
recall, precision and F1 are</p>
{MATH_SCORES}
<p>Two molecules match when their InChIKeys are equal {cite('heller2015')}. The InChIKey is a fixed-length hash of the
standard InChI, so different SMILES spellings of one molecule give the same key. It also treats tautomers, forms of a
molecule that differ only in where a hydrogen atom sits, as the same molecule. Canonical SMILES from RDKit is stricter
and tells tautomers apart. Results use InChIKey unless stated otherwise; the BioMiner comparisons use canonical SMILES
for every tool. Precision counts distinct valid predictions, so a molecule drawn twice counts once, and outputs RDKit
cannot parse are left out.</p>
<h3 id="sec-uncertainty">Uncertainty</h3>
<p>Each rate has a 95% Wilson score interval, which treats molecules as independent. Molecules from the same paper tend
to succeed or fail together, so pooled course rates also get a paper bootstrap: the six papers are resampled with
replacement 2,000 times and the pooled rate is recomputed. The bootstrap interval is the wider and more honest of the
two.{agreement}</p>
{tracing}"""


def results_losses(d: dict) -> str:
    rows, total = loss_rows(d)
    rc = d["recall_ceiling"]
    readers = d["course_readers_inchikey"]
    j, strict = rc["judges"], rc["strict"]
    lo, hi = total["found"] + total["reading"], total["found"] + total["reading"] + total["unresolved"]
    withdrawn = (strict.get("3", 0) - total["table"]) + (strict.get("1", 0) - total["reading"])
    t_rows = [[r["label"], r["n"], r["found"], r["table"], r["reading"], r["unresolved"]] for r in rows]
    t_rows.append(["Total", total["n"], total["found"], total["table"], total["reading"], total["unresolved"]])
    return f"""
<h3 id="sec-losses">Where crop readers lose molecules</h3>
<p>Between them, the three crop readers found {total['found']} of the {total['n']} course molecules ([[tab-losses]]).
MolGlyph found the most on its own, {readers['molglyph']['recall']['k']}, against {readers['molsight']['recall']['k']}
for MolSight and {readers['molscribe']['recall']['k']} for MolScribe. Of the {rc['missed']} molecules that none of them
found, {total['table']} are table losses, {total['reading']} are reading losses and {total['unresolved']} are
unresolved. No miss was a complete drawing that the detector skipped: the low-threshold pass found 38 new boxes, and
none of them read as a missed molecule. No missed molecule was absent from the figures either.</p>
<p>The two reading losses are the macrocycles of paper 16 drawn under the heatmap. Counting the found molecules, the
reading losses and at most the unresolved ones, between {lo} and {hi} of the {total['n']} molecules are drawn in full
somewhere in the papers ({pc(lo / total['n'])} to {pc(hi / total['n'])}). That range is the recall ceiling for a reader
that works on one drawing at a time, and the readers already reach {total['found']}
({pc(total['found'] / total['n'])}). Better reading could add between {total['reading']} and
{total['reading'] + total['unresolved']} molecules; the rest can only be reached by reading tables.</p>
{figure("losses", legend([(cls, name) for _, cls, name in SEGMENTS]) + both(lambda w, v: stacked(rows, w, v)),
        f"Course molecules by paper and by what happened to them (InChIKey). Papers 4 and 19 hold "
        f"{rows[PAPERS.index('4')]['n'] + rows[PAPERS.index('19')]['n']} of the {total['n']}.")}
{table("losses", "Course molecules found by any crop reader, and the cause of each miss.",
       ["Paper", "Molecules", "Found", "Table loss", "Reading loss", "Unresolved"], t_rows,
       "No miss was a detection loss or absent from the figures, so those two causes have no column.", total=True)}
<p>Both judges passed the blind test. Claude answered {j['claude'][0]} of the {j['claude'][1]} known cases correctly
({pc(j['claude'][0] / j['claude'][1])}) and Gemini {j['gemini'][0]} ({pc(j['gemini'][0] / j['gemini'][1])}), and their
agreement over all {total['n']} molecules was Cohen's κ = {rc['kappa_all']:.3f}. The withdrawal rule changed {withdrawn}
labels. Without it, the counts of table losses, reading losses and unresolved molecules would be
{strict.get('3', 0)}, {strict.get('1', 0)} and {strict.get('5', 0)}.</p>"""


def results_biominer_course(d: dict) -> str:
    c = d["biominer_course"]
    s, only, counts = c["scores"], c["only_biominer"], c["counts"]
    ob = OBAIDULLAH_BIOMINER["course"]
    head, linked, pieces = s["no_star"]["ALL"], s["linked"]["ALL"], s["all_extracted"]["ALL"]
    best_f1 = max(s, key=lambda k: s[k]["ALL"]["f1"])
    assert best_f1 == "no_star" and head["f1"] > ob["f1"] / 100  # the text below says so
    names = [("no_star", "BioMiner, every whole structure"), ("linked", "BioMiner, linked only"),
             ("all_extracted", "BioMiner, with table pieces"), ("molglyph", "MolGlyph"), ("molsight", "MolSight"),
             ("molscribe", "MolScribe")]
    t_rows = [[name, with_ci(s[k]["ALL"]["recall"]), with_ci(s[k]["ALL"]["precision"]), f"{s[k]['ALL']['f1']:.3f}",
               s[k]["ALL"]["precision"]["n"]] for k, name in names]
    t_rows.append([f"Obaidullah's run, BioMiner-Instruct, linked only {cite('obaidullah2026')}", f"{ob['recall']}%", f"{ob['precision']}%",
                   f"{ob['f1'] / 100:.3f}", "about 105"])
    return f"""
<h3 id="sec-biominer">BioMiner on the course papers</h3>
<p>What counts as a BioMiner prediction turns out to matter. BioMiner itself keeps only the {counts['pipeline_rows']}
structures it linked to a compound label. Its reader found {counts['unlinked']} more, and {counts['unlinked_star']} of
those are table scaffolds and substituent fragments with open positions rather than molecules. We therefore score three
rules: linked structures only, every whole structure whether linked or not, and every structure including the
fragments ([[tab-biominer]]).</p>
<p>Counting every whole structure gives {pc(head['recall']['value'])} recall at {pc(head['precision']['value'])}
precision ([[fig-pr]]), the highest F1 in the table ({head['f1']:.3f}). Of these molecules, {sum(only.values())} were
found by no crop reader, {only['4']} in paper 4 and {only['19']} in paper 19, and all of them came from filling in R-group
tables. Linked structures alone are slightly more precise but find far fewer molecules
({pc(linked['recall']['value'])} recall at {pc(linked['precision']['value'])} precision). Adding the fragments finds
two more correct molecules in paper 19, whose answer key itself writes a generic group as an open position, and lowers
precision to {pc(pieces['precision']['value'])}. Obaidullah's independent BioMiner run on the same papers used the
authors' fine-tuned model, BioMiner-Instruct, and counted only linked structures {cite('obaidullah2026')}. Under that
same linked rule it reached {ob['recall']}% recall at {ob['precision']}% precision, against our
{pc(linked['recall']['value'])} and {pc(linked['precision']['value'])} with Gemini, so the two runs differ in the
linking model, not in what they count.</p>
{figure("pr", legend([("s1", "BioMiner"), ("s2", "Crop readers"), ("s3", "Obaidullah, BioMiner-Instruct")]) + both(lambda w, v: pr_map(course_points(d), w, v)),
        "Precision against recall on the six course papers (canonical SMILES, 220 molecules), with 95% Wilson "
        "intervals. Dotted curves mark equal F1. The hollow marker is Obaidullah's run with BioMiner-Instruct, linked "
        "structures only, which has no intervals; compare it with our linked point.")}
{table("biominer", "Pooled results on the course papers under the canonical SMILES rule, with 95% Wilson intervals in brackets.",
       ["Prediction rule", "Recall", "Precision", "F1", "Predictions"], t_rows,
       "Predictions is the number of distinct valid molecules each rule puts forward, the denominator of precision.")}"""


def results_biovista(d: dict) -> str:
    bv = d["biominer_biovista"]["by_type"]
    order = [("full", "Full structures"), ("chiral", "Chiral structures"), ("R-group", "R-group tables"), ("all", "All structures")]
    db_rows = [{"name": name, "linked": bv[k]["linked"]["mean_recall"], "all": bv[k]["no_star"]["mean_recall"],
                "published": bv[k]["published_recall"]} for k, name in order]
    t_rows = []
    for k, name in order:
        e = bv[k]
        gap = e["published_recall"] - e["linked"]["mean_recall"]
        t_rows.append([name, e["linked"]["recall"]["n"], pc(e["linked"]["mean_recall"]), pc(e["no_star"]["mean_recall"]),
                       pc(e["published_recall"]), pc((e["no_star"]["mean_recall"] - e["linked"]["mean_recall"]) / gap, 0)])
    full, rg = bv["full"], bv["R-group"]
    ob = OBAIDULLAH_BIOMINER["biovista"]
    return f"""
<h3 id="sec-biovista">BioMiner on BioVista</h3>
<p>BioVista {cite('yan2026')} is BioMiner's own benchmark, with every structure in each paper labelled by type. On 12 of
its papers we scored BioMiner twice: once as it links structures to compound labels, and once counting every whole
structure its reader found ([[fig-biovista]] and [[tab-biovista]]). For fully drawn structures, counting what MolGlyph
read but Gemini did not link raises mean recall from {pc(full['linked']['mean_recall'])} to
{pc(full['no_star']['mean_recall'])}, against {pc(full['published_recall'])} published for BioMiner-Instruct. Every
linked full structure is one of these readings, so with the same detector and reader no linking step could do better
than {pc(full['no_star']['mean_recall'])}. For R-group tables almost nothing changes
({pc(rg['linked']['mean_recall'])} and {pc(rg['no_star']['mean_recall'])}), because those compounds exist only after
the language model fills in the table.</p>
<p>On {ob['papers']} BioVista papers, Obaidullah's run with BioMiner-Instruct, counting only linked structures,
reached {ob['recall']}% recall at {ob['precision']}% precision {cite('obaidullah2026')}, close to the published
{pc(bv['all']['published_recall'])}. Under the same linked rule, our run with Gemini found
{pc(bv['all']['linked']['recall']['value'])} of the labelled structures at {pc(bv['all']['linked']['precision']['value'])}
precision on its 12 papers. That is consistent with the reading above: in our run, most of the shortfall on BioVista
lies in the linking step.</p>
{figure("biovista", legend([("s1", "Linked to a label"), ("s2", "Every whole structure read"), ("s3", "Published, BioMiner-Instruct")]) +
        both(lambda w, v: dumbbell(db_rows, w, v)),
        "Mean recall per paper over 12 BioVista papers, by structure type. Published values average 450 papers.")}
{table("biovista", "BioMiner on 12 BioVista papers: mean recall per paper by structure type.",
       ["Structure type", "Labels", "Linked", "Every whole structure", "Published", "Gap closed"], t_rows,
       "Gap closed is the share of the distance from linked to published recall that is covered by counting every whole "
       "structure. Structure types overlap, so the label counts do not add up to the total.")}"""


def results_agreement(d: dict) -> str:
    sel, diff = d["agreement"]["selections"], d["agreement"]["differences"]
    rows = []
    for key, name in [("a_minus_c", f"All three agree vs. top {sel['all_three']['crops']}"),
                      ("b_minus_c", f"Two agree vs. top {sel['two_agree']['crops']}")]:
        e = diff[key]
        rows.append({"name": name, "est": e["estimate"], "low": e["low"], "high": e["high"], "est_label": signed(e["estimate"]),
                     "label": f"{signed(e['estimate'])} points, 95% interval {signed(e['low'])} to {signed(e['high'])}"})
    t_rows = [[name, sel[k]["crops"], with_ci(sel[k]["precision"]), f"{sel[k]['precision']['k']} of {sel[k]['precision']['n']}"]
              for name, k in [("All three readers agree", "all_three"),
                              (f"MolScribe's top {sel['top_conf_a']['crops']} by confidence", "top_conf_a"),
                              ("At least two readers agree", "two_agree"),
                              (f"MolScribe's top {sel['top_conf_b']['crops']} by confidence", "top_conf_b")]]
    a, b = sel["all_three"]["per_paper"], sel["top_conf_a"]["per_paper"]
    both_n = sum(1 for p in PAPERS if a[p][1] and b[p][1])
    ahead = sum(1 for p in PAPERS if a[p][1] and b[p][1] and a[p][0] / a[p][1] > b[p][0] / b[p][1])
    ac, bc = diff["a_minus_c"], diff["b_minus_c"]
    return f"""
<h3 id="sec-agreement">Reader agreement versus confidence</h3>
<p>We asked whether agreement between readers picks out correct readings better than a reader's own confidence. Of the
three readers, only MolScribe reports a confidence. All three wrote the same molecule for {sel['all_three']['crops']} of
the 237 crops, and {pc(sel['all_three']['precision']['value'])} of those molecules were correct; MolScribe's
{sel['top_conf_a']['crops']} most confident crops gave {pc(sel['top_conf_a']['precision']['value'])}
([[tab-agreement]]). With at least two readers agreeing ({sel['two_agree']['crops']} crops), the figures are
{pc(sel['two_agree']['precision']['value'])} and {pc(sel['top_conf_b']['precision']['value'])}.</p>
<p>The bootstrap resamples whole papers, with the same 10,000 draws for both selections. Agreement leads by
{signed(ac['estimate'])} and {signed(bc['estimate'])} points and is ahead in {ahead} of the {both_n} papers where both
selections have predictions, but both 95% intervals include zero ([[fig-agreement]]). There is a reason to expect the
effect to hold up. In Obaidullah's benchmark of six readers on five public image sets {cite('obaidullah2026')}, the best
reader changes with the source of the images: OCSRGlyph led on USPTO patents and CLEF but came fourth of six on
MolRecBench-Wild journal images, where MolGlyph led ([[tab-obaidullah]]). Readers that fail on different images are what
an agreement filter needs, and the VERDICT preprint reports the same direction on real documents {cite('guan2026')}.</p>
{figure("agreement", both(lambda w, v: forest(rows, w, v)),
        "Difference in precision, agreement minus MolScribe's confidence at an equal number of crops, with 95% "
        "paper-bootstrap intervals (InChIKey rule).")}
{table("agreement", "Precision of crops selected by reader agreement and by MolScribe's confidence, with 95% Wilson intervals.",
       ["Selection", "Crops", "Precision", "Correct"], t_rows)}"""


def results_public(d: dict) -> str:
    pub, t = d["public"], d["tautomers_uob_molscribe"]
    uob = pub["uob"]
    mg, ms = pub["biovista"]["molglyph"]["smiles"], pub["biovista"]["molscribe"]["smiles"]
    s_mg, s_ms = wilson(SYEDA_BIOVISTA["MolGlyph"], 100), wilson(SYEDA_BIOVISTA["MolScribe"], 100)
    ms_band = (uob["molscribe"]["smiles"]["low"], uob["molscribe"]["smiles"]["high"])
    marks = [{"name": "InChIKey rule", "short": "InChIKey", "v": uob["molscribe"]["inchikey"]["value"], "cls": "s2", "up": True},
             {"name": "canonical SMILES rule", "short": "SMILES", "v": uob["molscribe"]["smiles"]["value"], "cls": "s1", "up": True},
             {"name": "published (Qian et al., 2023)", "short": "published", "v": PUBLISHED[("uob", "molscribe")], "cls": "s3", "up": False}]
    rank = ""
    if INCLUDE_COURSE:
        readers = d["course_readers_inchikey"]
        g, s_, p = d["readers_found_inchikey"]["molglyph_vs_molscribe"]
        left_vals = {k: pub["uspto"][k]["inchikey"]["value"] for k in READER_NAMES}
        right_vals = {k: readers[k]["recall"]["value"] for k in READER_NAMES}
        rank = f"""
<p>On USPTO patent images MolScribe is the most accurate of the three readers ({pc(left_vals['molscribe'])}) and
MolGlyph the least ({pc(left_vals['molglyph'])}). On the course papers the order reverses: MolGlyph has the highest
recall ({pc(right_vals['molglyph'])}) and MolScribe the lowest ({pc(right_vals['molscribe'])}) ([[fig-rank]]). Paired
molecule by molecule, MolGlyph found {g} molecules that MolScribe missed and MolScribe found {s_} that MolGlyph missed
(exact McNemar test, <i>p</i> = {p:.4f}). Obaidullah's six-reader table shows the same pattern, with MolGlyph behind on
USPTO and ahead on journal images.</p>
{figure("rank", legend([("s1", "MolScribe"), ("s2", "MolSight"), ("s3", "MolGlyph")]) + both(lambda w, v: slope(left_vals, right_vals, w, v)),
        "Rank of each reader on USPTO patent images (accuracy per image) and on the course papers (recall per "
        "molecule), best at the top.")}"""
    return f"""
<h3 id="sec-public">Public benchmarks</h3>{rank}
<p>The rule used to match molecules matters as well. On UOB, MolScribe scores {pc(uob['molscribe']['inchikey']['value'])}
by InChIKey and {pc(uob['molscribe']['smiles']['value'])} by canonical SMILES ([[fig-tautomer]]). Of the {t['n']} images
that match only by InChIKey, {t['tautomer']} differ only by tautomer, so the drawings and their labels probably show
different tautomeric forms. Under canonical SMILES the published 87.9% {cite('qian2023')} falls inside our interval.</p>
{figure("tautomer", legend([("s2", "InChIKey"), ("s1", "Canonical SMILES, with its 95% interval"), ("s3", "Published")]) +
        both(lambda w, v: number_line(marks, ms_band, w, v)),
        f"MolScribe on the {uob['molscribe']['n']:,} UOB images under the two matching rules. The shaded band is the 95% "
        "Wilson interval for canonical SMILES.")}
<p>Where the images are the same, our numbers agree with the team's. On the 5,740 UOB images, Obaidullah measured 87.3%
for MolScribe and 87.0% for MolGlyph {cite('obaidullah2026')}; we measure {pc(uob['molscribe']['smiles']['value'])} and
{pc(uob['molglyph']['smiles']['value'])}. On USPTO and CLEF his image sets are larger than ours, and the numbers differ
by up to seven points. On BioVista, Syeda's 100-image sample gave MolScribe {SYEDA_BIOVISTA['MolScribe']}% and MolGlyph
{SYEDA_BIOVISTA['MolGlyph']}% {cite('syeda2026')}. Our MolScribe score on all {ms['n']:,} images, {pc(ms['value'])},
falls inside her interval ({100 * s_ms[0]:.1f}% to {100 * s_ms[1]:.1f}%). Our MolGlyph score, {pc(mg['value'])}, is
above hers ({100 * s_mg[0]:.1f}% to {100 * s_mg[1]:.1f}%), and we do not yet know why. [[tab-public]] lists every set
and reader.</p>"""


def failures(d: dict) -> str:
    c = d["biominer_run"]["calls"]
    rows = [
        ["19 Oct, laptop", "MolScribe at 34.8% on ACS images, against 71.9% published",
         "No molecule came back for any drawing with an abbreviation such as Me or Ph. The expansion step read bond "
         "orders from bonds it had already deleted, which fails on macOS, and MolScribe hid the error.",
         "A three-line patch; ACS accuracy rose to 73.1%."],
        ["3 Nov, AWS GPU", "MolScribe and MolSight at 0.0% on every public set",
         "The machine image put its own cuDNN on the library path, so PyTorch mixed two versions and every convolution "
         "failed. The usual GPU check still passed.",
         "Setup runs one real convolution in each environment; USPTO went back to 92.9% and 91.4%."],
        ["3 Nov, AWS GPU", "MinerU, BioMiner's layout tool, exited with status 0 after a crash",
         "A model file was missing from the current download.", "Setup looks for MinerU's text output instead of its exit code."],
        ["4 Nov, AWS GPU", "21 Gemini calls refused for quota in BioMiner's smoke test",
         "A key meant to be paid was held to free-tier limits of 20 requests a day, and BioMiner carries on with an "
         "empty answer when a call fails.",
         f"The wrapper counts failed calls and the smoke test stops the run. On Vertex AI, {c['answered']} calls were "
         f"answered and {c['lost'] or 'none'} lost."],
    ]
    return f"""
<h2 id="sec-failures">Failures that produced no error</h2>
<p>Four faults during the project ran to completion and produced plausible-looking output without an error message
([[tab-failures]]). Each was found only because a check compared the output with an answer known in advance, and each
check now runs as part of setup or of the run itself. The checks cover the faults we met. A fault that still produced
believable public scores would pass them.</p>
{table("failures", "Faults that ran to completion without an error, and the checks added for them.",
       ["When", "Symptom", "Cause", "Check added"], rows, numeric_from=9)}"""


def limitations() -> str:
    if not INCLUDE_COURSE:
        return """
<h2 id="sec-limits">Limitations</h2>
<p>BioMiner ran with Gemini 3.5 Flash instead of BioMiner-Instruct, on 12 BioVista papers instead of 450, and those
papers were not chosen to match BioVista's test set. Every stage ran once. Public crops are clean single drawings, so
they test reading, not finding or table work, and our image sets are not identical to the published ones or to our
teammates'.</p>"""
    return """
<h2 id="sec-limits">Limitations</h2>
<p>The sample is small. There are six papers, two of them with one and four molecules, and papers 4 and 19 hold 164 of
the 219 molecules, so they dominate every pooled number. The answer key lists each paper's molecules without saying
where they appear, it was not audited for this project, and five of its entries are themselves written with open
positions.</p>
<p>BioMiner ran with Gemini 3.5 Flash instead of BioMiner-Instruct, on 12 BioVista papers instead of 450, and those papers
were not chosen to match BioVista's test set. A BioMiner-Instruct run on the same papers would separate the model's
share of the gap from the sample's.</p>
<p>The recall-ceiling labels rest on automatic tests and two AI judges; no label was set by hand. The automatic table test
treats any symbol a reader could not expand as an open position, so an unusual abbreviation can pass for a table
compound, and the judges caught four such cases. The judges are also not fully independent of the analysis, because the
evidence code was written with the help of the same model that served as the first judge.</p>
<p>Every stage ran once. The only repeat, MolScribe on the laptop and on the GPU, gave identical SMILES. Detection has no
ground-truth boxes, and public crops are clean single drawings that test reading, not finding or table work.</p>"""


def conclusion() -> str:
    if not INCLUDE_COURSE:
        return """
<h2 id="sec-conclusion">Conclusion</h2>
<p>On BioVista, BioMiner's reader finds more fully drawn structures than its linking step keeps, so a better linker would
recover much of the gap to the published recall. Scores on public crops also depend on the matching rule, and comparisons
between tools should state which rule they use.</p>"""
    return """
<h2 id="sec-conclusion">Conclusion</h2>
<p>On these six papers, the recall of crop readers is limited by how the papers print their compounds rather than by how
well the drawings are read: the readers already find 73 of the 75 to 81 molecules that are drawn in full. The remaining
molecules can only be reached by reading R-group tables, which BioMiner does with partial success. On BioVista,
BioMiner's reader finds more fully drawn structures than its linking step keeps. Two experiments would settle the open
questions: a BioMiner-Instruct run on the same papers, and an agreement test on more papers and more readers, such as
the six in Obaidullah's benchmark.</p>"""


def back_matter() -> str:
    refs = "".join(f'<li id="ref-{k}">{entry}</li>' for k, (_, _, entry) in REFS.items())
    return f"""
<h2 id="ack">Acknowledgements</h2>
<p>This work was done for AAI 6630, Applied Computer Vision, at Northeastern University in fall 2026. Muhammad
Obaidullah benchmarked six readers on five public image sets and three whole-PDF systems, including BioMiner on 145
BioVista papers. Maljha Fatima Syeda ran the matched BioVista recognition study on 100 images and the error analysis of
valid but wrong readings. Their results, summarized in the group report {cite('syeda_obaidullah2026')}, are used here for
comparison and credited wherever they appear.</p>
<h2 id="refs">References</h2>
<ul class=refs>{refs}</ul>"""


def appendix_compute(d: dict) -> str:
    run = d["biominer_run"]
    c = run["calls"]
    total = sum(v for *_, v in COSTS)
    cost_rows = [[name, basis, f"{v:.2f}"] for name, basis, v in COSTS] + [["Total", "", f"{total:.2f}"]]
    events = [
        ["19 Oct", "First full run on a laptop CPU. The public check caught the MolScribe bug on macOS, and a patch fixed it the same night."],
        ["20 Oct", "First course results: MolScribe found 51 of 219 molecules."],
        ["29 Oct", "MolSight and MolGlyph added in their own environments; BioVista labels and the AWS setup scripts added."],
        ["3 Nov", "At least 98 attempts to start a GPU instance in us-east-2 refused for lack of capacity before a g5.2xlarge "
                  "came up. Its first run scored two readers at zero, and the cuDNN fix followed."],
        ["4 Nov", "Overnight run: three readers on 21,643 public images in 373 minutes. BioMiner stopped by the free-tier "
                  "Gemini quota. Gemini moved to Vertex AI, reached through workload identity federation, so no key is "
                  "stored on the instance."],
        ["5 Nov", f"BioMiner end to end on one L4 GPU: six course papers in {run['course_minutes']:.0f} minutes and 12 "
                  f"BioVista papers in {run['biovista_minutes']:.0f} minutes, {c['answered']} Gemini calls, none lost. "
                  "Missed molecules traced; code and report published; all cloud resources deleted."],
    ]
    return f"""
<h2 class=appendix id="sec-compute">Compute, cost and timeline</h2>
<p>Both GPU runs used a single AWS instance in us-east-2 ([[tab-runs]]). AWS Cost Explorer records this account's usage
at $0.00, because it is a member account of an AWS organization, so [[tab-cost]] prices the same usage at us-east-2
on-demand rates. Gemini was billed to a Google Cloud free-trial credit at $1.50 per million input tokens and $9.00 per
million output and thinking tokens. [[tab-timeline]] gives the order of events.</p>
{table("runs", "The two GPU runs.", ["Date", "Instance", "GPU", "Work"],
       [["4 Nov", "g5.2xlarge", "NVIDIA A10G", "Three readers on 21,643 public images"],
        ["5 Nov", "g6.2xlarge", "NVIDIA L4", f"BioMiner on 18 papers, {c['answered']} Gemini calls"]], numeric_from=9)}
{table("cost", "Cloud cost at list price, in US dollars.", ["Item", "Basis", "Cost"], cost_rows, numeric_from=2, total=True)}
{table("timeline", "Timeline of the project in 2026.", ["Date", "Event"], events, numeric_from=9)}"""


def appendix_tables(d: dict) -> str:
    pub = d["public"]
    rows = []
    for key, name in [("uspto", "USPTO"), ("uob", "UOB"), ("clef", "CLEF"), ("acs", "ACS"), ("biovista", "BioVista")]:
        for i, tool in enumerate(READER_NAMES):
            v = pub[key][tool]
            published = PUBLISHED.get((key, tool))
            mate = ""
            if key in ("uspto", "uob", "clef") and tool != "molsight":
                mate = f"{OBAIDULLAH_READERS[READER_NAMES[tool]][['uspto', 'uob', 'jpo', 'clef'].index(key)]:.1f}%"
            if key == "biovista" and READER_NAMES[tool] in SYEDA_BIOVISTA:
                mate = f"{SYEDA_BIOVISTA[READER_NAMES[tool]]}%"
            rows.append([f"{name} ({v['n']:,})" if i == 0 else "", READER_NAMES[tool], pc(v["inchikey"]["value"]),
                         with_ci(v["smiles"]), pc(published) if published else "", mate])
    ob = OBAIDULLAH_READERS
    ob_rows = [[r] + [f"{v:.1f}" for v in ob[r]] for r in ["MolScribe", "MolNexTR", "DECIMER", "MolVec", "MolGlyph", "OCSRGlyph"]]
    return f"""
<h2 class=appendix id="sec-tables">Additional tables</h2>
{table("public", "Accuracy per image on the public sets, with the number of images in brackets.",
       ["Image set", "Reader", "InChIKey", "Canonical SMILES", "Published", "Teammates"], rows,
       "Canonical SMILES with its 95% Wilson interval. Published: MolScribe from Qian et al. (2023), MolSight from its "
       "README, BioVista from BioMiner's README (BioMiner's own matching rule). Teammates: Obaidullah (2026) on USPTO, UOB "
       "and CLEF with his own crop sets; Syeda (2026) on a 100-image BioVista sample.", numeric_from=2)}
{table("obaidullah", f"Exact-match accuracy (%) of six readers on cropped public images, from {cite('obaidullah2026', True)}, "
       "with his crop counts in brackets.", ["Reader"] + ob["datasets"], ob_rows)}"""


CSS = """
@font-face{font-family:"Latin Modern";font-style:normal;font-weight:400;font-display:swap;src:url(FONTS/LM-regular.woff2) format("woff2"),url(FONTS/LM-regular.woff) format("woff")}
@font-face{font-family:"Latin Modern";font-style:italic;font-weight:400;font-display:swap;src:url(FONTS/LM-italic.woff2) format("woff2"),url(FONTS/LM-italic.woff) format("woff")}
@font-face{font-family:"Latin Modern";font-style:normal;font-weight:700;font-display:swap;src:url(FONTS/LM-bold.woff2) format("woff2"),url(FONTS/LM-bold.woff) format("woff")}
@font-face{font-family:"Latin Modern";font-style:italic;font-weight:700;font-display:swap;src:url(FONTS/LM-bold-italic.woff2) format("woff2"),url(FONTS/LM-bold-italic.woff) format("woff")}
:root{color-scheme:light;--ink:#111;--muted:#444;--faint:#6b6b6b;--grid:#e3e3e3;--link:#1c3f94;
--c1:#1f77b4;--c2:#ff7f0e;--c3:#2ca02c;--c4:#9a9a9a}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:#fff;color:var(--ink);font:18px/1.5 "Latin Modern",Georgia,"Times New Roman",serif;
font-kerning:normal;text-rendering:optimizeLegibility}
main{max-width:800px;margin:0 auto;padding:56px 16px 48px}
a{color:var(--link);text-decoration:none}a:hover{text-decoration:underline}
header{text-align:center;margin-bottom:34px}
h1{font-size:1.65rem;line-height:1.3;font-weight:700;margin:0 auto 22px;max-width:32em}
.author{font-size:1.1rem}.affil{margin-top:4px}.date{margin-top:12px}.links{margin-top:10px;font-size:.95rem}
.abstract{margin:0 44px 34px;font-size:.93rem}
.abstract h2{text-align:center;font-size:1rem;margin:0 0 6px}
@media (max-width:600px){.abstract{margin:0 0 28px}main{padding-top:36px}p,li,figcaption,.caption{text-align:left}}
h2{font-size:1.3rem;line-height:1.3;margin:38px 0 12px}
h3{font-size:1.08rem;line-height:1.3;margin:26px 0 8px}
.secnum{margin-right:.9em}
p{margin:0;text-align:justify;hyphens:auto;-webkit-hyphens:auto}
p+p{text-indent:1.5em}
ul{margin:8px 0;padding-left:1.6em}li{margin:4px 0;text-align:justify;hyphens:auto;-webkit-hyphens:auto}
figure{margin:24px 0}
figcaption,.caption{font-size:.9rem;line-height:1.4;text-align:justify}
figcaption{margin-top:8px}
.caption{margin:0 0 6px;text-indent:0}
.chart{display:block;width:100%;height:auto}
.chart.narrow{display:none}
@media (max-width:560px){.chart.wide{display:none}.chart.narrow{display:block}}
.legend{display:flex;justify-content:center;flex-wrap:wrap;gap:2px 18px;font-size:.88rem;margin:0 0 8px}
.legend span{display:inline-flex;align-items:center;gap:6px}
.sw{display:inline-block;width:11px;height:11px}
.tbl{width:fit-content;max-width:100%;margin:24px auto}
.scroll{overflow-x:auto;-webkit-overflow-scrolling:touch}
table{border-collapse:collapse;margin:0 auto;font-size:.88rem;line-height:1.35;font-variant-numeric:tabular-nums;
border-top:1.5px solid var(--ink);border-bottom:1.5px solid var(--ink)}
thead th{border-bottom:.8px solid var(--ink);font-weight:400;white-space:nowrap}
th,td{padding:3px 10px;text-align:left;vertical-align:top}
td.num,th.num{text-align:right}
tr.total td{border-top:.8px solid var(--ink)}
.ci{color:var(--faint);font-size:.88em;white-space:nowrap}
.note{font-size:.84rem;color:var(--muted);margin-top:6px;text-indent:0}
.eq{display:flex;align-items:center;gap:12px;margin:14px 0;overflow-x:auto}
.eq math{flex:1;font-size:1.05rem}.eq span{flex:none}
.refs{list-style:none;padding:0;font-size:.92rem}
.refs li{padding-left:1.6em;text-indent:-1.6em;margin:0 0 6px;text-align:left}
code{font-family:ui-monospace,Menlo,Consolas,monospace;font-size:.8em}
footer{margin-top:44px;font-size:.84rem;color:var(--muted);text-align:center}
.chart text{font-family:"Latin Modern",Georgia,serif;font-size:14px}
.chart.narrow text{font-size:15px}
.chart .small{font-size:13px}.chart .tiny{font-size:12px}.chart.narrow .small{font-size:14px}.chart.narrow .tiny{font-size:13px}
.chart .atom{font-size:18px}
.t1{fill:var(--ink)}.t2{fill:var(--muted)}.t3{fill:var(--faint)}.strong{font-weight:700}.italic{font-style:italic}
.num{font-variant-numeric:tabular-nums}
.s1{fill:var(--c1);background:var(--c1)}.s2{fill:var(--c2);background:var(--c2)}.s3{fill:var(--c3);background:var(--c3)}
.s4{fill:var(--c4);background:var(--c4)}
.s1-stroke{stroke:var(--c1)}.s2-stroke{stroke:var(--c2)}.s3-stroke{stroke:var(--c3)}
.box{fill:#fff;stroke:var(--ink);stroke-width:1}
.seg{stroke:#fff;stroke-width:1}
.arrow{fill:none;stroke:var(--ink);stroke-width:1.2;stroke-linecap:round;stroke-linejoin:round}
.bond{fill:none;stroke:var(--ink);stroke-width:1.8;stroke-linejoin:round;stroke-linecap:round}
.bond-thin{fill:none;stroke:var(--ink);stroke-width:1.4}
.rule{stroke:var(--ink);stroke-width:1.2}.rule-thin{stroke:var(--ink);stroke-width:.7}
.grid{stroke:var(--grid);stroke-width:1;fill:none}
.frame{fill:none;stroke:var(--ink);stroke-width:1}
.iso{fill:none;stroke:#a8a8a8;stroke-width:1;stroke-dasharray:2 3}
.ring{stroke:#fff;stroke-width:1.5}
.hollow{fill:#fff;stroke-width:2}
.ci-line{stroke-width:1.3;fill:none;opacity:.5}
.gap-line{stroke:#bdbdbd;stroke-width:2}
.zero{stroke:var(--ink);stroke-width:1;stroke-dasharray:4 3}
.slope-line{stroke-width:2;fill:none}
.axis-line{stroke:var(--ink);stroke-width:1}
.leader{stroke:#bdbdbd;stroke-width:1}
.band{opacity:.22}
""".replace("FONTS", FONTS)


def page(d: dict) -> str:
    results = [results_losses(d), results_biominer_course(d)] if INCLUDE_COURSE else []
    results.append(results_biovista(d))
    if INCLUDE_COURSE:
        results.append(results_agreement(d))
    results.append(results_public(d))
    title = ("MolCensus: Benchmarking Chemical Structure Recognition on Whole Medicinal Chemistry Papers" if INCLUDE_COURSE
             else "MolCensus: Benchmarking Chemical Structure Recognition on Public Images and Whole Papers")
    doc = f"""<!doctype html>
<html lang=en>
<head>
<meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>MolCensus</title>
<meta name=description content="A benchmark of optical chemical structure recognition on whole medicinal chemistry papers: three crop readers and BioMiner, and where the missed molecules go.">
<style>{CSS}</style>
</head>
<body>
<main>
<header>
<h1>{title}</h1>
<div class=author>Shivansh Singh</div>
<div class=affil>Northeastern University</div>
<div class=affil>AAI 6630 Applied Computer Vision, Fall 2026</div>
<div class=date>{REPORT_DATE}</div>
<div class=links><a href="{REPO}">Code</a> · <a href="{REPO}/blob/main/docs/methods.md">Methods notes</a> ·
<a href="{REPO}/blob/main/docs/usage.md">Usage</a></div>
</header>
{abstract(d)}
<article>
{introduction(d)}
{data_section(d)}
{methods_section(d)}
<h2 id="sec-results">Results</h2>
{''.join(results)}
{failures(d)}
{limitations()}
{conclusion()}
{back_matter()}
{appendix_compute(d)}
{appendix_tables(d)}
</article>
<footer>Results as of {REPORT_DATE}. Generated by <code>scripts/report/build_site.py</code> from
<code>scripts/report/report_data.json</code>. MIT license.</footer>
</main>
</body>
</html>
"""
    return number(doc)


SVG_STYLE = """<style>
text{font-family:"Latin Modern Roman","CMU Serif","Times New Roman",Times,serif;font-size:14px}
.small{font-size:13px}.tiny{font-size:12px}.atom{font-size:18px}.strong{font-weight:700}.italic{font-style:italic}
.t1{fill:#111}.t2{fill:#444}.t3{fill:#6b6b6b}
.s1{fill:#1f77b4}.s2{fill:#ff7f0e}.s3{fill:#2ca02c}.s4{fill:#9a9a9a}
.s1-stroke{stroke:#1f77b4}.s2-stroke{stroke:#ff7f0e}.s3-stroke{stroke:#2ca02c}
.box{fill:#fff;stroke:#111}.seg{stroke:#fff}.arrow{fill:none;stroke:#111;stroke-width:1.2;stroke-linecap:round;stroke-linejoin:round}
.grid{stroke:#e3e3e3;fill:none}.frame{fill:none;stroke:#111}.axis-line{stroke:#111}
.iso{fill:none;stroke:#a8a8a8;stroke-dasharray:2 3}.ring{stroke:#fff;stroke-width:1.5}
.hollow{fill:#fff;stroke-width:2}.ci-line{stroke-width:1.3;fill:none;opacity:.5}
</style><rect width="100%" height="100%" fill="#ffffff"/>"""


def standalone(markup: str, legend_items: list[tuple[str, str]] | None = None) -> str:
    """One page figure as a standalone SVG file, with its styles inlined, for the README. A legend, if given, goes on top."""
    head, body = markup.split(">", 1)
    view = head.split('viewBox="')[1].split('"')[0].split()
    width, height = int(float(view[2])), int(float(view[3]))
    body = re.sub(r'class=([A-Za-z0-9_-]+)', r'class="\1"', body.rsplit("</svg>", 1)[0])  # XML needs quoted attributes
    top = ""
    if legend_items:
        x, cells = 12, []
        for cls, name in legend_items:
            cells.append(f'<rect x="{x}" y="9" width="11" height="11" class="{cls}"/><text x="{x + 17}" y="19" class="t1 small">{esc(name)}</text>')
            x += 17 + 7 * len(name) + 22
        top, body, height = "".join(cells), f'<g transform="translate(0,32)">{body}</g>', height + 32
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}">{SVG_STYLE}{top}{body}</svg>\n'


def readme_figures(d: dict) -> None:
    images = ROOT / "docs" / "images"
    (images / "pipeline.svg").write_text(standalone(pipeline(760, "")))
    if not INCLUDE_COURSE:
        return
    rows, _ = loss_rows(d)
    (images / "where_molecules_are_lost.svg").write_text(standalone(stacked(rows, 760, ""), [(c, n) for _, c, n in SEGMENTS]))
    (images / "precision_recall.svg").write_text(standalone(pr_map(course_points(d), 760, ""),
                                                            [("s1", "BioMiner"), ("s2", "Crop readers"), ("s3", "Obaidullah, BioMiner-Instruct")]))


def main() -> None:
    data = json.loads(DATA.read_text())
    OUT.write_text(page(data))
    readme_figures(data)
    print(f"wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size:,} bytes, course results {'included' if INCLUDE_COURSE else 'left out'})")


if __name__ == "__main__":
    main()
