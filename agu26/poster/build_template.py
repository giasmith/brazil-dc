"""Build GC33D-0415_template_44x36.pptx in the style of the IGARSS CRB poster.

44 in wide x 36 in tall (landscape), inside AGU26's 44 x 44 in maximum.
The look follows the IGARSS poster: a navy title band, all-caps section heads
with thin orange rules, dark-red subheads, tables with peach highlights, a
grey-blue Data Sources box under the centre figures, and logos at bottom
right. Type is at AGU's minimum sizes (the IGARSS poster used 20 pt body text
and 10 pt references).

Every placeholder contains "TODO", so poster_preflight.py fails until each one
has been replaced or deleted.

    python build_template.py
"""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_LINE
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

HERE = Path(__file__).parent

# ---- geometry (inches); column widths must match poster_tools.WIDTHS -------
W, H = 44.0, 36.0                 # landscape; AGU26 maximum is 44 x 44
OUT = HERE / f"GC33D-0415_template_{W:g}x{H:g}.pptx"
M = 1.0                           # safe margin
GUT = 0.75
SIDE, CENTER = 10.5, 19.5         # 10.5 + .75 + 19.5 + .75 + 10.5 = 42
XL, XC, XR = M, M + SIDE + GUT, M + SIDE + GUT + CENTER + GUT      # 1.0, 12.25, 32.5
BAND_H = 5.45                     # navy title band
BODY_TOP, BODY_BOTTOM = BAND_H + 0.55, H - M - 0.2                  # 6.0 .. 34.8

# ---- palette and type (taken from the IGARSS file) --------------------------
NAVY = RGBColor(0x23, 0x2D, 0x4B)       # band, section heads, footer bar
ORANGE = RGBColor(0xE5, 0x72, 0x00)     # rules, data-source names, paper number
BRICK = RGBColor(0x84, 0x1A, 0x0C)      # coloured subheads
PEACH, PINK = RGBColor(0xFA, 0xE8, 0xD4), RGBColor(0xEC, 0xD4, 0xCE)  # table highlights
MIST = RGBColor(0xDE, 0xE2, 0xEA)       # Data Sources box
INK, GREY, SLOT = RGBColor(0x1F, 0x1F, 0x1F), RGBColor(0x5F, 0x5F, 0x5F), RGBColor(0xF2, 0xF2, 0xF2)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
DEMI, BOOK = "Franklin Gothic Demi", "Franklin Gothic Book"
PT = dict(title=80, author=42, affil=30, h1=46, h2=34, h3=30, body=26, cap=24, table=24, ref=24, src_name=26, src=24)
LEAD = 1.08

# ---- content -----------------------------------------------------------------
TITLE = "Mapping the Water and Territorial Feasibility of Data-Center Expansion in Brazil"
PAPER = "GC33D-0415"
AUTHORS = [("Gia Smith", "1"), ("Kathryn A. Geoffroy", "1"), ("J. Reia", "2"),
           ("Peter A. Beling, PhD", "1"), ("Venkataraman Lakshmi, PhD", "3")]
AFFILS = [("1", "University of Virginia, School of Data Science"),
          ("2", "TODO: J. Reia's affiliation"),
          ("3", "Johns Hopkins University, School of Environmental Health and Engineering")]
DATA_SOURCES = [
    ("IBGE / geobr (2025)", "States, municipalities and conservation units, harmonized by IPEA's geobr"),
    ("FUNAI Indigenous Lands", "Indigenous territories (geobr 2025 release), treated as hard exclusions"),
    ("MapBiomas", "2024 land use / land cover and water surface at 30 m"),
    ("Sentinel-1 / Sentinel-2", "SAR (VV, VH) and optical (NDVI, NDWI) composites at 10 m, 2021–2026"),
    ("ONS", "Official grid topology, generation and renewable-curtailment records"),
    ("Global Energy Monitor", "Current and proposed generation assets, used as a cross-check"),
    ("PeeringDB + OpenStreetMap", "Public data-center and interconnection facility locations"),
    ("ReData Policy Corpus", "Government, land-rights and peer-reviewed documents behind the policy classifier"),
]
CONSTRAINTS = [("Gate", "Constraint", "Threshold"),
               ("1", "Indigenous land, conservation unit, water", "Excluded"),
               ("2", "Land-change risk  P_deg(x)", "≤ 0.62"),
               ("3", "Policy class", "Not Critical"),
               ("4", "Distance to high-voltage ONS bus", "≤ 25 km"),
               ("4", "Distance to ONS transmission line", "≤ 15 km"),
               ("4", "Distance to IDC / fiber anchor", "≤ 50 km")]
# README of 21 Sep 2026, post zero-distance fix. Verify before printing.
FUNNEL = [("Stage (Ceará case study)", "H3 cells", None),
          ("Study area (50 × 50 km, res 8)", "2,808", None),
          ("Phase 1 hard exclusions", "1,686", None),
          ("Phase 3 policy exclusions", "1,737", None),
          ("Feasible after all gates", "966", PEACH),
          ("Pareto frontier", "505", None),
          ("Recommended shortlist", "25", PEACH),
          ("… needing human review", "12", PINK)]


class Stack:
    """Places blocks top-down in one column and refuses to overflow it."""

    def __init__(self, slide, x, w, name, top=BODY_TOP, bottom=BODY_BOTTOM):
        self.s, self.x, self.w, self.y, self.bottom, self.name = slide, x, w, top, bottom, name

    def room(self):
        return self.bottom - self.y

    def take(self, h, gap=0.0):
        y = self.y
        if y + h > self.bottom + 1e-6:
            raise RuntimeError(f"{self.name} column overflows by {y + h - self.bottom:.2f} in")
        self.y += h + gap
        return y


def est_lines(text, width_in, pt, char_em=0.5):
    cpl = max(1, int(width_in * 72 / (pt * char_em)))
    return sum(max(1, math.ceil(len(p) / cpl)) for p in text.split("\n"))


def text_h(text, width_in, pt, pad=0.1, space_after=0.3):
    """Height for wrapped text, including the space after each paragraph."""
    n_par = len(text.split("\n"))
    return (est_lines(text, width_in, pt) * pt * LEAD * 1.2 + (n_par - 1) * pt * space_after) / 72 + pad


def no_theme_style(sh):
    """Drop python-pptx's default <p:style>: its effect reference draws a soft
    shadow in some renderers, which then exports as a low-res image."""
    st = sh._element.find(qn("p:style"))
    if st is not None:
        sh._element.remove(st)
    sh.shadow.inherit = False


def add_box(slide, x, y, w, h, fill=None, line=None, dash=False):
    sh = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill is None:
        sh.fill.background()
    else:
        sh.fill.solid()
        sh.fill.fore_color.rgb = fill
    if line is None:
        sh.line.fill.background()
    else:
        sh.line.color.rgb = line
        sh.line.width = Pt(2.5)
        if dash:
            sh.line.dash_style = MSO_LINE.DASH
    no_theme_style(sh)
    return sh


def add_rule(slide, x, y, w, color=ORANGE, weight=2.5):
    ln = slide.shapes.add_connector(1, Inches(x), Inches(y), Inches(x + w), Inches(y))
    ln.line.color.rgb = color
    ln.line.width = Pt(weight)
    no_theme_style(ln)


def add_text(slide, x, y, w, h, runs, pt, font=BOOK, color=INK, align=PP_ALIGN.LEFT,
             anchor=MSO_ANCHOR.TOP, name=None, space_after=0.3):
    """``runs``: str (one paragraph per line) or list of paragraphs, each a list of
    (text, {font/color/italic/super/pt}) tuples."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        tb.name = name
    tf = tb.text_frame
    tf.word_wrap = True
    tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.vertical_anchor = anchor
    for side in ("margin_left", "margin_right", "margin_top", "margin_bottom"):
        setattr(tf, side, Inches(0.02))
    paras = [[(line, {})] for line in runs.split("\n")] if isinstance(runs, str) else runs
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = LEAD
        p.space_after = Pt(pt * space_after)
        for txt, st in para:
            r = p.add_run()
            r.text = txt
            f = r.font
            f.name = st.get("font", font)
            f.size = Pt(st.get("pt", pt))
            f.bold = False
            f.italic = st.get("italic", False)
            f.color.rgb = st.get("color", color)
            if st.get("super"):
                r._r.get_or_add_rPr().set("baseline", "30000")
    return tb


def todo(hint):
    return [("TODO: ", {"font": DEMI, "color": ORANGE}), (hint, {"color": GREY, "italic": True})]


def plain(paras):
    return "\n".join(p if isinstance(p, str) else "".join(t for t, _ in p) for p in paras)


# ---- column building blocks -------------------------------------------------------
def h1(st, text, rule=True):
    if rule:
        y = st.take(0.3)
        add_rule(st.s, st.x, y + 0.08, st.w)
    y = st.take(0.82)
    add_text(st.s, st.x, y, st.w, 0.82, text.upper(), PT["h1"], DEMI, NAVY)


def h2(st, text):
    """Numbered subhead, black (e.g. '1. Data Harmonization')."""
    y = st.take(0.62)
    add_text(st.s, st.x + 0.15, y, st.w - 0.15, 0.62, text, PT["h2"], DEMI, INK)


def h3(st, text):
    """Coloured subhead (e.g. 'The Challenge')."""
    y = st.take(0.52)
    add_text(st.s, st.x + 0.15, y, st.w - 0.15, 0.52, text, PT["h3"], DEMI, BRICK)


def body(st, paras, pt=None, gap=0.12, indent=0.15):
    pt = pt or PT["body"]
    h = text_h(plain(paras), st.w - indent, pt)
    y = st.take(h, gap)
    add_text(st.s, st.x + indent, y, st.w - indent, h,
             [[(p, {})] if isinstance(p, str) else p for p in paras], pt)


def slot(st, label, h_in, suggestion, gap=0.12, w=None):
    w = w or st.w
    y = st.take(h_in, gap)
    add_box(st.s, st.x, y, w, h_in, fill=SLOT, line=GREY, dash=True)
    add_text(st.s, st.x + 0.3, y, w - 0.6, h_in,
             [[(f"{label} · {w:g} × {h_in:g} in", {"font": DEMI, "color": GREY})],
              [("Suggested: ", {"color": GREY}), (suggestion, {"color": GREY, "italic": True})],
              todo("place at 100 % of this width, then delete this box")],
             PT["cap"], color=GREY, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)


def caption(st, label, hint, gap=0.3):
    paras = [[(label + " ", {"font": DEMI, "color": NAVY})] + todo(hint)]
    h = text_h(plain(paras), st.w, PT["cap"])
    y = st.take(h, gap)
    add_text(st.s, st.x, y, st.w, h, paras, PT["cap"], align=PP_ALIGN.CENTER)


def set_cell_border(cell, sides, color="232D4B", width_pt=1.25):
    """Add borders (any of 'T', 'B') to a table cell, in schema order before the fill."""
    tcPr = cell._tc.get_or_add_tcPr()
    for side in reversed(sides):
        ln = tcPr.makeelement(qn(f"a:ln{side}"), {"w": str(int(width_pt * 12700)), "cap": "flat", "cmpd": "sng"})
        fill = ln.makeelement(qn("a:solidFill"), {})
        clr = fill.makeelement(qn("a:srgbClr"), {"val": color})
        fill.append(clr)
        ln.append(fill)
        tcPr.insert(0, ln)


def table(st, rows, col_w, highlight=None, gap=0.2, row_h=0.54, align=None):
    """IGARSS-style table: bold header, thin navy rules, optional per-row fill."""
    n_r, n_c = len(rows), len(rows[0])
    h = n_r * row_h
    y = st.take(h, gap)
    gs = st.s.shapes.add_table(n_r, n_c, Inches(st.x + 0.15), Inches(y), Inches(sum(col_w)), Inches(h))
    tbl = gs.table
    # "No Style, No Grid": every line below is drawn explicitly.
    tbl._tbl.tblPr.find(qn("a:tableStyleId")).text = "{2D5ABB26-0587-4C30-8999-92F81FD0307C}"
    tbl.first_row = True
    tbl.horz_banding = False
    for j, w in enumerate(col_w):
        tbl.columns[j].width = Inches(w)
    for i in range(n_r):
        tbl.rows[i].height = Inches(row_h)
        fill = (highlight or {}).get(i)
        for j in range(n_c):
            c = tbl.cell(i, j)
            c.margin_left = c.margin_right = Inches(0.06)
            c.margin_top = c.margin_bottom = Inches(0.02)
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            if fill is not None and j > 0:
                c.fill.solid()
                c.fill.fore_color.rgb = fill
            else:
                c.fill.background()
            tf = c.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            p.alignment = (align or [PP_ALIGN.LEFT] * n_c)[j]
            r = p.add_run()
            r.text = str(rows[i][j])
            r.font.size = Pt(PT["table"])
            r.font.name = DEMI if i == 0 else BOOK
            r.font.bold = False
            r.font.color.rgb = INK
            set_cell_border(c, "TB" if i == 0 else ("B" if i == n_r - 1 else ""), width_pt=2 if i in (0, n_r - 1) else 1)
    return gs


def picture(slide, path, x, y, w=None, h=None, min_ppi=300):
    im = Image.open(path)
    aspect = im.height / im.width
    if w is None:
        w = h / aspect
    h = w * aspect
    pic = slide.shapes.add_picture(str(path), Inches(x), Inches(y), Inches(w), Inches(h))
    if im.width / w < min_ppi:
        raise RuntimeError(f"{path.name} would print at {im.width / w:.0f} ppi; make it smaller")
    return pic, w, h


# ---- the poster -------------------------------------------------------------------
def build(out=OUT):
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(W), Inches(H)
    s = prs.slides.add_slide(prs.slide_layouts[6])

    # Title band: white AGU26 logo left, paper number right, title/authors centred.
    add_box(s, 0, 0, W, BAND_H, fill=NAVY)
    picture(s, HERE / "assets" / "agu26_logo_white.png", M, 1.0, w=4.6)                 # 343 ppi
    add_text(s, W - M - 5.2, 1.0, 5.2, 1.75,
             [[(PAPER, {"font": DEMI, "color": ORANGE, "pt": 44})],
              [("Board 0415 · Wed 9 Dec 2026", {})], [("14:15–17:45 PST · Halls ABC", {})]],
             24, color=WHITE, align=PP_ALIGN.RIGHT, space_after=0.05)
    tw = 2 * (W / 2 - (M + 4.6 + 0.6))                                                  # centred, clear of both
    add_text(s, (W - tw) / 2, 1.0, tw, 2.5, TITLE, PT["title"], DEMI, WHITE, PP_ALIGN.CENTER,
             MSO_ANCHOR.MIDDLE, name="Title", space_after=0)
    auth = []
    for i, (n, mark) in enumerate(AUTHORS):
        auth += [(n, {}), (mark, {"super": True})]
        if i < len(AUTHORS) - 1:
            auth.append(("        ", {}))
    add_text(s, M, 3.55, W - 2 * M, 0.78, [auth], PT["author"], BOOK, WHITE, PP_ALIGN.CENTER, space_after=0)
    aff = []
    for i, (mark, a) in enumerate(AFFILS):
        # full-size mark: a superscript at 30 pt would print below 24 pt
        aff += [(mark + " ", {"font": DEMI, "color": ORANGE}), (a, {"color": ORANGE} if a.startswith("TODO") else {})]
        if i < len(AFFILS) - 1:
            aff.append(("        ", {}))
    add_text(s, M, 4.38, W - 2 * M, 0.6, [aff], PT["affil"], BOOK, WHITE, PP_ALIGN.CENTER, space_after=0)
    add_box(s, 0, BAND_H, W, 0.1, fill=ORANGE)
    add_box(s, 0, H - 0.55, W, 0.55, fill=NAVY)                                         # footer bar, no content

    # ---- left: Abstract, Methodology, Case study, Hard constraints ----------
    L = Stack(s, XL, SIDE, "Left")
    h1(L, "Abstract", rule=False)
    h3(L, "The Context")
    body(L, [todo("data-center growth in Brazil and the ReData incentive regime, in 2 sentences.")])
    h3(L, "The Challenge")
    body(L, [todo("why water stress, protected areas and Indigenous territories make siting a "
                  "multisector problem for local decision-makers.")])
    h3(L, "The Objective")
    body(L, [todo("draft from your README — test where hyperscale data centers can be sited "
                  "without violating grid, water, land-cover, protected-land or "
                  "Indigenous-territory constraints.")])
    h1(L, "Methodology")
    h2(L, "1. Data Harmonization")
    body(L, ["Territorial, water, land-cover, grid, facility and policy layers joined on one H3 grid (resolution 8)."])
    slot(L, "METHOD FIGURE", 4.4, "docs/figures/fig_framework_cycle.pdf")
    h2(L, "2. Four-Gate Screening")
    gates = [("Gate 1", "legal and physical exclusions"),
             ("Gate 2", "land-change risk from Sentinel-1/2"),
             ("Gate 3", "bounded policy classifier"),
             ("Gate 4", "constrained Pareto screening of grid, latency, water–land risk, policy, renewables")]
    body(L, [[(g + "  ", {"font": DEMI, "color": BRICK}), (t, {})] for g, t in gates])
    h1(L, "Hard Constraints")
    table(L, CONSTRAINTS, [1.1, 6.35, 2.9], highlight={2: PEACH},
          align=[PP_ALIGN.CENTER, PP_ALIGN.LEFT, PP_ALIGN.CENTER], row_h=0.54)
    body(L, [todo("confirm thresholds against revision_2026-10-23.")], pt=PT["cap"], indent=0.15)

    # ---- centre: Figure 1, Figure 2, Data Sources ----------------------------
    C = Stack(s, XC, CENTER, "Centre")
    slot(C, "FIGURE 1", 8.95, "docs/figures/fig1_jem_v4.pdf (vector) at 300 % — 8 pt labels print at 24 pt", gap=0.08)
    caption(C, "Figure 1.", "what passes and fails each gate in Ceará, and why.")
    slot(C, "FIGURE 2", 9.3, "policy_figures_2026-11-02/figure3_candidate_geography.pdf "
                             "or pilot_geography_2026-11-02/figure_pilot_geography_PA_SP.pdf", gap=0.08)
    caption(C, "Figure 2.", "caption.", gap=0.35)
    y0, hbox = C.y, C.room()
    add_box(s, XC, y0, CENTER, hbox, fill=MIST)
    inner = Stack(s, XC + 0.45, CENTER - 0.9, "Data Sources box", top=y0 + 0.3, bottom=y0 + hbox - 0.2)
    y = inner.take(0.82, 0.05)
    add_text(s, inner.x, y, inner.w, 0.82, "DATA SOURCES", PT["h1"], DEMI, NAVY)
    colw = (inner.w - 0.6) / 2
    half = math.ceil(len(DATA_SOURCES) / 2)
    ys = [inner.y, inner.y]
    for k, (name, desc) in enumerate(DATA_SOURCES):
        col = 0 if k < half else 1
        x = inner.x + col * (colw + 0.6)
        h = text_h(name, colw, PT["src_name"]) + text_h(desc, colw, PT["src"]) - 0.1
        add_text(s, x, ys[col], colw, h, [[(name, {"font": DEMI, "color": ORANGE, "pt": PT["src_name"]})],
                                          [(desc, {"pt": PT["src"]})]], PT["src"], space_after=0.05)
        ys[col] += h + 0.12
    if max(ys) > inner.bottom + 1e-6:
        raise RuntimeError(f"Data Sources box overflows by {max(ys) - inner.bottom:.2f} in")
    C.take(hbox)

    # ---- right: Results, Conclusion, References, logos ---------------------
    foot_h = 1.15 + 0.3 + 2.7
    R = Stack(s, XR, SIDE, "Right", bottom=BODY_BOTTOM - foot_h - 0.3)
    h1(R, "Results", rule=False)
    h2(R, "1. Screening Funnel")
    body(R, [todo("one sentence: how much of the case-study area survives each gate.")])
    table(R, [r[:2] for r in FUNNEL], [7.25, 3.1], highlight={i: f for i, (_, _, f) in enumerate(FUNNEL) if f},
          align=[PP_ALIGN.LEFT, PP_ALIGN.CENTER], row_h=0.54)
    body(R, [todo("verify every count against the latest run (these are the README values of 21 Sep 2026).")],
         pt=PT["cap"])
    h2(R, "2. Trade-offs Among Feasible Sites")
    slot(R, "FIGURE 3", 4.8, "frontier_tradeoffs_2026-11-02/figure_frontier_tradeoffs_compact.pdf — re-render for 24 pt labels")
    h1(R, "Conclusion")
    h3(R, "Siting")
    body(R, [[("1.  ", {"font": DEMI, "color": BRICK})] + todo("main finding.")])
    h3(R, "For Local Decision-Makers")
    body(R, [[("2.  ", {"font": DEMI, "color": BRICK})] + todo("what a municipality or water agency should check first.")])
    h1(R, "References")
    body(R, [todo("3–5 key references at 24 pt.")], pt=PT["ref"])

    # logos + QR + contact, pinned to the bottom of the right column
    fy = BODY_BOTTOM - foot_h
    _, lw, lh = picture(s, HERE / "assets" / "uva_sds_lockup.png", XR, fy, h=1.15)      # ~550 ppi
    add_box(s, XR + lw + 0.3, fy, SIDE - lw - 0.3, 1.15, fill=SLOT, line=GREY, dash=True)
    add_text(s, XR + lw + 0.35, fy, SIDE - lw - 0.4, 1.15, [todo("JHU logo ≥300 ppi, or delete")], 24,
             align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    qy = fy + 1.15 + 0.3
    add_box(s, XR, qy, 2.7, 2.7, fill=SLOT, line=GREY, dash=True)
    add_text(s, XR + 0.05, qy, 2.6, 2.7, [[("QR", {"font": DEMI})], todo("make_qr()")], 24,
             color=GREY, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    add_text(s, XR + 3.0, qy, SIDE - 3.0, 2.7,
             [[("Gia Smith", {"font": DEMI, "color": NAVY, "pt": 28})], todo("email"),
              [("Also today: talk GC31C-05, 09:10, Room 2007 West", {})]],
             24, anchor=MSO_ANCHOR.MIDDLE, space_after=0.15)

    s.notes_slide.notes_text_frame.text = (
        f"LAYOUT: page {W:g} x {H:g} in (AGU26 maximum 44 x 44). Keep text, images and logos >= 1 in from every edge. "
        f"Columns x = {XL}, {XC}, {XR} in; widths {SIDE} / {CENTER} / {SIDE} in; gutters {GUT} in. "
        "Figures: poster_tools.poster_figure('side' | 'center'), or a 6.5 in journal figure at 300 % in the centre. "
        "TYPE: title 80, authors 42, section heads 46, subheads 34/30, body 26, captions/tables/references 24 (AGU minimum 24). "
        "NUMBERS: the funnel table holds README values of 21 Sep 2026 (post zero-distance fix); check revision_2026-10-23 "
        "and the November paper before printing. The README called the LULC raster a .crdownload candidate: confirm the "
        "final MapBiomas file was used. Every TODO makes poster_preflight.py fail on purpose."
    )
    prs.save(out)
    return {"left_free_in": round(L.room(), 2), "right_free_in": round(R.room(), 2)}


if __name__ == "__main__":
    print(build(), "->", OUT.name)
