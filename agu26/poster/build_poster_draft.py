"""First full draft of the GC33D-0415 poster, built on the IGARSS-style template.

Every number is taken from the 2026-10-23 revision package
(revision_2026-10-23/outputs/gate_accounting.json, scenario_summary.csv,
review/final_docx_text.txt) or from the 2026-11-02 frontier trade-off values
(output/pdf/frontier_tradeoffs_2026-11-02/figure_frontier_tradeoffs_values.json).
The README funnel of 21 Sep 2026 (2,808 / 966 / 25 / 12) belongs to the earlier
50 x 50 km grid and is NOT used.

Two placeholders remain on purpose, so poster_preflight.py still fails until
they are filled: the contact email and the JHU logo.

    python build_poster_draft.py
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import build_template as bt  # noqa: E402
from pptx import Presentation  # noqa: E402
from pptx.enum.shapes import MSO_SHAPE  # noqa: E402
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN  # noqa: E402
from pptx.oxml.ns import qn  # noqa: E402
from pptx.util import Inches, Pt  # noqa: E402

from build_template import (BAND_H, BODY_BOTTOM, BOOK, BRICK, CENTER, DEMI, GREY, INK, M,  # noqa: E402
                            MIST, NAVY, ORANGE, PEACH, PT, SIDE, SLOT, WHITE, W, H, XC, XL, XR,
                            Stack, add_box, add_rule, add_text, body, est_lines, h1, h2, h3,
                            no_theme_style, picture, set_cell_border, text_h, todo)

OUT = HERE / "GC33D-0415_poster_draft1_44x36.pptx"
FIGS = HERE / "figs"

# ---- authors (J. Reia: UVA; check against the AGU program) ----
AUTHORS = [("Gia Smith", "1"), ("Kathryn A. Geoffroy", "1"), ("J. Reia", "1"),
           ("Peter A. Beling, PhD", "1"), ("Venkataraman Lakshmi, PhD", "2")]
AFFILS = [("1", "University of Virginia, School of Data Science"),
          ("2", "Johns Hopkins University, School of Environmental Health and Engineering")]

# ---- verified numbers (revision_2026-10-23) ---------------------------------------
N_BOX, N_STATE = 4633, 2420
DROPS = {"g1": 451, "g2": 12, "g3": 0, "g4": 691}
N_FEAS, N_FRONT, N_SHORT, N_SHORT_REVIEW = 1266, 639, 25, 5
assert N_STATE - sum(DROPS.values()) == N_FEAS
BUFFERS = [("1 km", 637, 0, 19), ("2.5 km (baseline)", 639, 5, 25), ("5 km", 655, 11, 18), ("10 km", 666, 21, 11)]
assert BUFFERS[1][1:] == (N_FRONT, N_SHORT_REVIEW, N_SHORT)

DATA_SOURCES = [
    ("IBGE · MMA (CNUC) via geobr", "Boundaries and conservation units (geobr v2.0.0)"),
    ("FUNAI Indigenous lands", "Mapped lands only; claimed territories are absent"),
    ("MapBiomas", "2024 land use / land cover and water, 30 m"),
    ("Copernicus Sentinel-1 / Sentinel-2", "SAR and NDVI/NDWI features for 1,455 in-state cells"),
    ("ONS", "Transmission buses, lines and curtailment records"),
    ("Global Energy Monitor", "Operating, under-construction and proposed plants"),
    ("PeeringDB + OpenStreetMap", "Interconnection facilities and data centers"),
    ("ReData policy corpus", "47 curated documents; classes are hand-coded rules"),
]

GATES = [("Gate", "Fails if the cell…", "Source"),
         ("1", "overlaps Indigenous land, a conservation unit or water", "FUNAI, CNUC, MapBiomas"),
         ("2", "has screening index D > 0.62", "Sentinel-1/2 or fallback"),
         ("3", "has policy class Critical", "Author-coded rules"),
         ("4", "is > 25 km from an ONS bus ≥ 230 kV", "ONS"),
         ("4", "is > 15 km from an ONS line", "ONS"),
         ("4", "is > 50 km from an interconnection facility", "PeeringDB, OSM")]


def table_auto(st, rows, col_w, highlight=None, gap=0.2, align=None, pt=None, min_row=0.54):
    """Template-style table whose rows grow to fit wrapped 24 pt text."""
    pt = pt or PT["table"]
    line_in = pt * 1.3 / 72        # LibreOffice/PowerPoint line height is ~1.3 em
    heights = []
    for row in rows:
        lines = max(est_lines(str(c), w - 0.14, pt) for c, w in zip(row, col_w))
        heights.append(max(min_row, lines * line_in + 0.1))
    y = st.take(sum(heights), gap)
    gs = st.s.shapes.add_table(len(rows), len(col_w), Inches(st.x + 0.15), Inches(y), Inches(sum(col_w)), Inches(sum(heights)))
    tbl = gs.table
    tbl._tbl.tblPr.find(qn("a:tableStyleId")).text = "{2D5ABB26-0587-4C30-8999-92F81FD0307C}"
    tbl.first_row, tbl.horz_banding = True, False
    for j, w in enumerate(col_w):
        tbl.columns[j].width = Inches(w)
    n = len(rows)
    for i, row in enumerate(rows):
        tbl.rows[i].height = Inches(heights[i])
        fill = (highlight or {}).get(i)
        for j, val in enumerate(row):
            c = tbl.cell(i, j)
            c.margin_left = c.margin_right = Inches(0.06)
            c.margin_top = c.margin_bottom = Inches(0.03)
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            if fill is not None:
                c.fill.solid()
                c.fill.fore_color.rgb = fill
            else:
                c.fill.background()
            p = c.text_frame.paragraphs[0]
            c.text_frame.word_wrap = True
            p.alignment = (align or [PP_ALIGN.LEFT] * len(row))[j]
            r = p.add_run()
            r.text = str(val)
            r.font.size = Pt(pt)
            r.font.name = DEMI if i == 0 else BOOK
            r.font.bold = False
            r.font.color.rgb = INK
            set_cell_border(c, "TB" if i == 0 else ("B" if i == n - 1 else ""), width_pt=2 if i in (0, n - 1) else 1)
    return gs


def figure(st, path, w=None, gap=0.08):
    w = w or st.w
    from PIL import Image
    im = Image.open(path)
    h = w * im.height / im.width
    y = st.take(h, gap)
    picture(st.s, path, st.x, y, w=w)
    return h


def caption(st, label, text, gap=0.3):
    paras = [[(label + " ", {"font": DEMI, "color": NAVY}), (text, {})]]
    h = text_h(label + " " + text, st.w, PT["cap"])
    y = st.take(h, gap)
    add_text(st.s, st.x, y, st.w, h, paras, PT["cap"], align=PP_ALIGN.LEFT)


def numbered(st, n, text):
    body(st, [[(f"{n}.  ", {"font": DEMI, "color": BRICK}), (text, {})]])


def funnel(st, steps, highlight):
    """Native funnel strip: big numbers, short labels, arrows between."""
    k = len(steps)
    arrow_w, gap_w = 0.36, 0.08
    item_w = (st.w - (k - 1) * (arrow_w + 2 * gap_w)) / k
    num_h, lab_h = 0.95, 2 * PT["cap"] * 1.2 / 72 + 0.12
    box_h = num_h + lab_h + 0.15
    y = st.take(box_h, 0.25)
    x = st.x
    for i, (num, lab) in enumerate(steps):
        if i in highlight:
            add_box(st.s, x, y, item_w, box_h, fill=PEACH)
        add_text(st.s, x, y + 0.05, item_w, num_h, num, 54, DEMI, NAVY, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE, space_after=0)
        add_text(st.s, x, y + 0.05 + num_h, item_w, lab_h, lab, PT["cap"], BOOK, INK, PP_ALIGN.CENTER, space_after=0)
        x += item_w
        if i < k - 1:
            a = st.s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x + gap_w), Inches(y + num_h / 2 - 0.12),
                                      Inches(arrow_w), Inches(0.42))
            a.fill.solid()
            a.fill.fore_color.rgb = GREY
            a.line.fill.background()
            no_theme_style(a)
            x += arrow_w + 2 * gap_w


def build(out=OUT):
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(W), Inches(H)
    s = prs.slides.add_slide(prs.slide_layouts[6])

    # ---- title band (as in the template) -------------------------------------------
    add_box(s, 0, 0, W, BAND_H, fill=NAVY)
    picture(s, HERE / "assets" / "agu26_logo_white.png", M, 1.0, w=4.6)
    add_text(s, W - M - 5.2, 1.0, 5.2, 1.75,
             [[(bt.PAPER, {"font": DEMI, "color": ORANGE, "pt": 44})],
              [("Board 0415 · Wed 9 Dec 2026", {})], [("14:15–17:45 PST · Halls ABC", {})]],
             24, color=WHITE, align=PP_ALIGN.RIGHT, space_after=0.05)
    tw = 2 * (W / 2 - (M + 4.6 + 0.6))
    add_text(s, (W - tw) / 2, 1.0, tw, 2.5, bt.TITLE, PT["title"], DEMI, WHITE, PP_ALIGN.CENTER,
             MSO_ANCHOR.MIDDLE, name="Title", space_after=0)
    auth = []
    for i, (n, mark) in enumerate(AUTHORS):
        auth += [(n, {}), (mark, {"super": True})]
        if i < len(AUTHORS) - 1:
            auth.append(("        ", {}))
    add_text(s, M, 3.55, W - 2 * M, 0.78, [auth], PT["author"], BOOK, WHITE, PP_ALIGN.CENTER, space_after=0)
    aff = []
    for i, (mark, a) in enumerate(AFFILS):
        aff += [(mark + " ", {"font": DEMI, "color": ORANGE}), (a, {})]
        if i < len(AFFILS) - 1:
            aff.append(("        ", {}))
    add_text(s, M, 4.38, W - 2 * M, 0.6, [aff], PT["affil"], BOOK, WHITE, PP_ALIGN.CENTER, space_after=0)
    add_box(s, 0, BAND_H, W, 0.1, fill=ORANGE)
    add_box(s, 0, H - 0.55, W, 0.55, fill=NAVY)

    # ---- left: Abstract, Methodology, Limits ------------------------------------------
    L = Stack(s, XL, SIDE, "Left")
    h1(L, "Abstract", rule=False)
    h3(L, "The Context")
    body(L, ["Brazil's ReData regime (Law 15.504, Sept 2026) suspends federal taxes on data-center "
             "equipment in exchange for clean-power, water-efficiency, domestic-capacity and research "
             "conditions, with lighter obligations in the North, Northeast and Center-West."])
    h3(L, "The Challenge")
    body(L, ["The Northeast's wind and solar coast is also where conservation units, Indigenous lands "
             "and contested territories lie. A siting screen must not let cheap power outweigh them."])
    h3(L, "The Objective")
    body(L, ["Build an open, auditable screen that applies territorial, environmental, policy and grid "
             "rules on one hexagonal grid before any ranking, and test it on the Ceará coast."])
    h1(L, "Methodology")
    h2(L, "1. One Grid for Every Layer")
    body(L, [f"All layers are joined on H3 resolution-8 cells (≈ 0.9 km² at this latitude). The 75 × 55 km "
             f"study box holds {N_BOX:,} cells; {N_STATE:,} have their representative point inside Ceará."])
    h2(L, "2. Four Hard Gates, in Order")
    table_auto(L, GATES, [0.95, 5.95, 3.45], highlight={2: PEACH},
               align=[PP_ALIGN.CENTER, PP_ALIGN.LEFT, PP_ALIGN.LEFT])
    h2(L, "3. Frontier, Then Shortlist")
    body(L, ["Feasible cells are compared on six objectives: grid-tie cost, distance to interconnection, "
             "energy shortfall, curtailment shortfall, a land/water index and policy burden. Non-dominated "
             f"cells form the Pareto frontier; the {N_SHORT} with the highest preference score form the shortlist.",
             "Review flags (≤ 2.5 km from a mapped constraint, fringe or land-cover triggers, or a plant "
             "≥ 5 MW within 1 km) send a cell to human review without excluding it."])
    h1(L, "What the Screen Cannot See")
    body(L, ["D is an unvalidated index, not a probability; 0.62 is an author-set cutoff. Sentinel features "
             "cover only the earlier 50 × 50 km grid, so 965 in-state cells (40 %) use a land-cover fallback.",
             "Proximity is not connection capacity. Traditional territories under study, water rights and "
             "site water use are not mapped."])

    # ---- centre: funnel, Figure 1, Figure 2, Data Sources ------------------------------
    C = Stack(s, XC, CENTER, "Centre")
    h3(C, "How many of Ceará's 2,420 cells survive each step")
    funnel(C, [(f"{N_STATE:,}", "cells in\nCeará"),
               (f"{N_STATE - DROPS['g1']:,}", f"after Gate 1\n−{DROPS['g1']}"),
               (f"{N_STATE - DROPS['g1'] - DROPS['g2']:,}", f"after Gate 2\n−{DROPS['g2']}"),
               (f"{N_STATE - DROPS['g1'] - DROPS['g2'] - DROPS['g3']:,}", f"after Gate 3\n−{DROPS['g3']}"),
               (f"{N_FEAS:,}", f"feasible\nGate 4: −{DROPS['g4']}"),
               (f"{N_FRONT}", "Pareto\nfrontier"),
               (f"{N_SHORT}", f"shortlist\n{N_SHORT_REVIEW} flagged")],
           highlight={4, 6})
    figure(C, FIGS / "fig1_study_area_index.png")
    caption(C, "Figure 1.", "What the gates read. (a) Teal cells have Sentinel-1/2 features; tan cells, outside "
                            "the original 50 × 50 km grid, use a land-cover fallback. (b) Gate 1 removes 451 "
                            "in-state cells. (c) The unvalidated screening index D.")
    figure(C, FIGS / "fig2_ceara_case_study.png")
    caption(C, "Figure 2.", "What passes. (a) The first gate each cell fails: Gate 4 (grid and interconnection "
                            "reach) removes the most. (b) Of 1,266 feasible cells, 25 are shortlisted, 614 more are "
                            "on the frontier and 627 are dominated. (c) 9 of the 25 shortlisted use the fallback index.",
            gap=0.3)
    # sensitivity row: Table 1 (left) beside its reading (right)
    TL = Stack(s, XC, 10.6, "Centre table", top=C.y)
    TR = Stack(s, XC + 11.1, CENTER - 11.1, "Centre table text", top=C.y)
    h3(TL, "Table 1. Review-buffer reruns (all else fixed)")
    table_auto(TL, [("Review buffer", "Frontier", "Shortlist flagged", "Baseline kept")]
               + [(b, f"{f}", f"{r}", f"{k} / 25") for b, f, r, k in BUFFERS],
               [3.1, 1.75, 2.95, 2.55], highlight={2: PEACH}, gap=0.0,
               align=[PP_ALIGN.LEFT, PP_ALIGN.CENTER, PP_ALIGN.CENTER, PP_ALIGN.CENTER])
    h3(TR, "Stable gates, unstable shortlist")
    body(TR, ["A wider review buffer excludes no extra cell: all 1,266 stay feasible. But it raises the "
              "policy burden near mapped constraints, so the frontier and shortlist shift.",
              "Using only Sentinel-covered cells keeps 16 of the 25."], gap=0.0)
    C.y = max(TL.y, TR.y) + 0.35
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
        hh = text_h(name, colw, PT["src_name"]) + text_h(desc, colw, PT["src"]) - 0.1
        add_text(s, x, ys[col], colw, hh, [[(name, {"font": DEMI, "color": ORANGE, "pt": PT["src_name"]})],
                                           [(desc, {"pt": PT["src"]})]], PT["src"], space_after=0.05)
        ys[col] += hh + 0.12
    if max(ys) > inner.bottom + 1e-6:
        raise RuntimeError(f"Data Sources box overflows by {max(ys) - inner.bottom:.2f} in")
    C.take(hbox)

    # ---- right: Results, Conclusion, References, logos ------------------------------
    foot_h = 1.15 + 0.3 + 2.7
    R = Stack(s, XR, SIDE, "Right", bottom=BODY_BOTTOM - foot_h - 0.3)
    h1(R, "Results", rule=False)
    h2(R, "Every Frontier Group Gives Something Up")
    body(R, ["The 50 cells closest to interconnection facilities (44 in Fortaleza) have about 37 MW of operating "
             "renewables within 25 km, vs. 438 MW across the frontier. The 209 western cells with the lightest "
             "policy burden lie a median 42.6 km from a facility; none is shortlisted."])
    figure(R, FIGS / "fig3_frontier_tradeoffs.png")
    caption(R, "Figure 3.", "Mean position of the four frontier groups on five objectives (0 = best on the "
                            "frontier). Groups are k-means clusters (k = 4), a reading aid that changes no gate "
                            "or score; curtailment is constant in Ceará and left out.")
    h1(R, "Conclusion")
    h3(R, "Siting")
    numbered(R, 1, f"Grid and interconnection reach, not land protection, removes the most cells: Gate 4 drops "
                   f"{DROPS['g4']} and Gate 1 drops {DROPS['g1']}; the index gate drops {DROPS['g2']}.")
    h3(R, "For Local Decision-Makers")
    numbered(R, 2, f"Read the shortlist as places to investigate: {N_SHORT_REVIEW} of its {N_SHORT} cells carry "
                   "review flags, and 21 do with a 10 km buffer (Table 1). Check unmapped territories, water rights and grid "
                   "capacity first.")
    h1(R, "References")
    body(R, ["Brasil (2026). Lei nº 15.504 (Redata). DOU, 15 Sept 2026.",
             "ONS (2026). Restrição por constrained-off, eólicas e fotovoltaicas, 2021–2026.",
             "Pereira & Gonçalves (2019). geobr. IPEA.",
             "Uber (2018). H3 hexagonal geospatial index. h3geo.org",
             "Smith (2026). brazil-dc. github.com/giasmith/brazil-dc"], pt=PT["ref"], gap=0.05)

    fy = BODY_BOTTOM - foot_h
    _, lw, lh = picture(s, HERE / "assets" / "uva_sds_lockup.png", XR, fy, h=1.15)
    add_box(s, XR + lw + 0.3, fy, SIDE - lw - 0.3, 1.15, fill=SLOT, line=GREY, dash=True)
    add_text(s, XR + lw + 0.35, fy, SIDE - lw - 0.4, 1.15, [todo("JHU logo ≥300 ppi, or delete")], 24,
             align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    qy = fy + 1.15 + 0.3
    picture(s, FIGS / "qr_explorer.png", XR, qy, w=2.7)
    add_text(s, XR + 3.0, qy, SIDE - 3.0, 2.7,
             [[("Gia Smith", {"font": DEMI, "color": NAVY, "pt": 28})], todo("email"),
              [("Map explorer: scan the code", {})],
              [("Also today: talk GC31C-05, 09:10, Room 2007 West", {})]],
             24, anchor=MSO_ANCHOR.MIDDLE, space_after=0.15)

    s.notes_slide.notes_text_frame.text = (
        "DRAFT 1 (2026-12-02). Numbers: revision_2026-10-23 (gate_accounting.json, scenario_summary.csv, "
        "review/final_docx_text.txt). Group facts: output/pdf/frontier_tradeoffs_2026-11-02 "
        "(values JSON + subsection text). Figures 1-2: revision_2026-10-23/figures/study_area_index.pdf and "
        "ceara_case_study.pdf, rasterised at 400 ppi of print size; their labels print at about 15-20 pt and "
        "should be re-rendered at poster size. Figure 3: drawn at print size from the values JSON. "
        "QR: https://giasmith.github.io/brazil-dc/map_explorer/ (live build predates the Oct 23 revision). "
        "Remaining TODOs: email, JHU logo."
    )
    prs.save(out)
    return {"left_free_in": round(L.room(), 2), "right_free_in": round(R.room(), 2)}


if __name__ == "__main__":
    print(build(), "->", OUT.name)
