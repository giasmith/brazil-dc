"""Draft 6 of the GC33D-0415 poster (2026-12-03): draft 5 plus the contact email and a QR code to the code and data.
(Draft 5: maps front and centre, with the authors' three affiliations and logos.)

National numbers: analysis/national_hydrology_agu26/ (dc_sites_hydrology.csv, ugrh_hydrology_trends.csv),
made by pull_national_hydrology_qgis.py and national_hydrology_figures.py. Figures 4 and 5 (groundwater time
series, ReData cap) are drawn in the same analysis; see the Methods notes in the speaker notes.

    python build_poster_hydro3.py
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import build_template as bt  # noqa: E402
import build_poster_draft as d1  # noqa: E402
from pptx import Presentation  # noqa: E402
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN  # noqa: E402
from pptx.util import Inches  # noqa: E402

from build_template import (BAND_H, BODY_BOTTOM, BODY_TOP, BOOK, BRICK, DEMI, GREY, M, NAVY, ORANGE, PEACH, PT, SLOT,  # noqa: E402
                            WHITE, W, H, Stack, add_box, add_text, body, h1, h2, h3, picture, text_h, todo)
from build_poster_draft import caption, figure, numbered, table_auto  # noqa: E402

OUT = HERE / "GC33D-0415_poster_draft9_44x36.pptx"
EMAIL = "nqj5zk@virginia.edu"
# QR target (Gia, 2026-12-03): the GitHub repo, whose main branch holds the full AGU analysis. The map explorer
# (figs/qr_explorer.png, giasmith.github.io/brazil-dc/map_explorer/) still shows the 17 Sep inventory (110 sites),
# not the poster's 235: swap these two lines back if the explorer is rebuilt.
QR_IMAGE, QR_LABEL = "qr_repo.png", "Code, data & methods: scan the code"

# Affiliations (Gia, 2026-12-03): Kathryn = Duke CEE, Venkat = JHU Whiting, Jess = UVA SDS.
AUTHORS = [("Gia Smith", "1"), ("Kathryn A. Geoffroy", "2"), ("J. Reia", "1"),
           ("Peter A. Beling, PhD", "1"), ("Venkataraman Lakshmi, PhD", "3")]
AFFILS = [("1", "University of Virginia, School of Data Science"),
          ("2", "Duke University, Civil & Environmental Engineering"),
          ("3", "Johns Hopkins University, Whiting School of Engineering")]
LOGOS = [("uva_sds_lockup.png", 1.05), ("duke_cee_logo_blue.png", 0.7), ("jhu_wse_logo.png", 1.5)]   # file, printed height (in)
LOGO_BAND = 1.6
FIGS = HERE / "figs"
SIDE, CENTRE, GUT = 9.9, 20.7, 0.75
XL, XC, XR = M, M + SIDE + GUT, M + SIDE + GUT + CENTRE + GUT
MAPW = 10.1                       # each map figure; two side by side with a 0.5 in gap

# ---- numbers (analysis/national_hydrology_agu26, 2026-12-03) -----------------------
INV_ROWS, PLACED, SITE_LEVEL, COVERED, REACHES = 235, 231, 164, 149, 93
HIGHPLUS = {"2020": 94, "2040": 103, "2040mc": 102}
WORSEN_2040MC = 22
LOW_BASIN, LOW_BASIN_HIGHPLUS_2020 = 123, 68
GWS_DECLINE_SHARE, GWS_MEDIAN, GWS_SIG_SITES = 0.858, 4.13, 47
CAP_SITES, CAP_MEDIAN_PCT, CAP_NO_HEADROOM, CAP_OVER_Q95, CAP_LPS_100MW = 58, 0.08, 17, 5, 1.39
# checks (draft 7): robustness_checks.py -> validation/robustness_2026-12-03/; validation/2026-12-03_near_max_sensitivity.csv
CLASS_HIGHER, CLASS_RANKED, CLASS_LOWER = 124, 131, 0      # 2020: own reach vs basin's typical class (basins with a ranked class)
GW_ROBUST_BASINS = 5   # basins with sites that stay significant in every groundwater check: backs "robust" in finding 3
NEAR_KM, NEAR_SHARE_RANGE = 2, (63, 65)                    # NEAR_MAX 0-0.02 deg (~2 km): share >= 30 % of Q95, 2020
CLASS_PCT = 94.7                                           # 100 * CLASS_HIGHER / CLASS_RANKED
INSIDE_SITES, UNVERIFIED_COVERED = 148, 29                 # covered sites inside a catchment; covered sites 'as recorded (unverified)'
RES_REACHES = 4                                            # reservoir reaches where ANA's supply is not Q95 alone (NT 75/2020)
assert round(100 * HIGHPLUS["2020"] / COVERED) == 63 and round(100 * HIGHPLUS["2040mc"] / COVERED) == 68
BASINS = [("Basin (city)", "Sites", "Reach ≥ 30 % Q95, 2040 clim.", "Groundwater mm/yr"),
          ("Paraná (São Paulo)", "68", "28 of 44", "−3.4 ± 10.3"),
          ("RJ coast (Rio)", "30", "18 of 18", "−2.3 ± 3.9 †"),
          ("PCJ (Campinas)", "23", "5 of 16", "−6.3 ± 4.5 *†"),
          ("CE coast (Fortaleza)", "22", "12 of 12", "−0.8 ± 5.6 †"),
          ("Paranaíba (Brasília)", "13", "1 of 7", "−12.4 ± 4.3 *"),
          ("RS coast (Porto Alegre)", "12", "9 of 10", "−0.1 ± 4.1 †")]

PRESENTER_NOTES = """PRESENTER NOTES (draft 9; not printed)

10 SECONDS (anyone): "Brazil is offering tax breaks to attract data centers. I'm asking whether the rivers and groundwater where they sit are already under stress."

30 SECONDS (any scientist): "Brazil's ReData law gives data centers tax relief if they use renewable or low-emission electricity and stay under a water-efficiency cap. Water statistics for a whole basin can hide stress on the particular river stretch at a site. I matched 149 mapped data-center sites to ANA's river stretches and compared each with its basin, now, in 2040 and under a 2040 climate scenario, plus 22 years of satellite groundwater change."

2 MINUTES (technical): (1) Inventory: 235 records, 231 placed, 149 matched to an ANA catchment. (2) Surface water: ANA's balance = demand / Q95 per stretch; classes Low to Critical; 94 of 149 sites at >= 30 % of Q95 in 2020, 102 in 2040 climate; 22 worsen, none improve. (3) Basin vs stretch: 124 of 131 sites sit on a stretch in a higher class than the basin's modal class, none lower. (4) Groundwater: GRACE and GLDAS-2.2 trends 2003-2024; storage fell beyond 2 SE beneath 47 sites, steepest near Brasilia; holds under other error models and windows. (5) Policy: the 0.05 L/kWh cap is tiny next to most rivers (median 0.08 % of Q95), but 17 of 58 sites sit on stretches already past low flow. (6) Checks: reproduced on UVA's Rivanna; matching tolerance 0-2 km keeps 63-65 %.

ANALOGY: "If someone tells you your whole county has plenty of water, that doesn't mean the creek behind your house does. Basin averages are the county; the river stretch at a data center is the creek."

SAY ALOUD (limits): The mapped stretch is where a site sits, not a confirmed water source; utilities may import water. ANA advises against local use of its 1:1,000,000 balance, so treat stretch values as indicative. GLDAS has no pumping, so declines are not attributed to any user. The 94.7 % is large partly because a basin's modal class is set by many small headwater streams; that is the point: basin summaries are what siting decisions read.

PLAIN WORDS: Q95 = the low flow a river exceeds 95 % of the time. Reach = one stretch of river. Basin modal stress class = the most common stress class across a basin's rivers. GRACE = satellites that weigh changes in water through gravity. GLDAS = a land-surface model that estimates water storage. ReData = Brazil's 2026 tax regime for data centers (Law 15.504).

OPENERS: "Would you like the quick version?" / "Do you work more on surface water or groundwater?" / "Have you looked at data-center water use before?"

WHAT TO STRESS: hydrologist: basin vs stretch, Q95, reservoir reaches (ANA NT 75/2020). Climate scientist: 2040 climate scenario, groundwater trends. Data scientist: matching, robustness, reproducibility. Policy: ReData's cap and what the law does not cover. Public: AI infrastructure meets local water.

AT THE BOARD: stand beside the poster, not in front of the findings; give people a few seconds to read; point to the figures instead of reading text; ask about their background; when you don't know, say so and offer to follow up.
"""


def title_band(s):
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
        auth += [(n, {}), (mark, {"super": True})] + ([("        ", {})] if i < len(AUTHORS) - 1 else [])
    add_text(s, M, 3.55, W - 2 * M, 0.78, [auth], PT["author"], BOOK, WHITE, PP_ALIGN.CENTER, space_after=0)
    aff = []
    for i, (mark, a) in enumerate(AFFILS):
        aff += [(mark + " ", {"font": DEMI, "color": ORANGE}), (a, {})] + ([("      ", {})] if i < len(AFFILS) - 1 else [])
    add_text(s, M, 4.38, W - 2 * M, 0.6, [aff], PT["affil"], BOOK, WHITE, PP_ALIGN.CENTER, space_after=0)
    add_box(s, 0, BAND_H, W, 0.1, fill=ORANGE)
    add_box(s, 0, H - 0.55, W, 0.55, fill=NAVY)


def key_finding(st, number, side, below, num_w=3.3, num_pt=72, side_pt=24, pad=0.18):
    """Draft 9: the poster's 10-foot message. A tinted box at the top of the Findings column: a large number with one
    sentence beside it, and one line below. Text stays >= 24 pt."""
    side_w, below_w = st.w - num_w - 2 * pad - 0.1, st.w - 2 * pad - 0.1
    row_h = max(num_pt * 1.08 * 1.2 / 72, text_h(side, side_w, side_pt, pad=0.05, space_after=0))
    below_h = text_h(below, below_w, PT["body"], pad=0.05, space_after=0)
    h = pad + row_h + 0.08 + below_h + pad
    y = st.take(h, 0.12)
    add_box(st.s, st.x, y, st.w, h, fill=PEACH)
    add_box(st.s, st.x, y, 0.12, h, fill=ORANGE)
    x0 = st.x + pad + 0.1
    add_text(st.s, x0, y + pad, num_w, row_h, number, num_pt, DEMI, BRICK, anchor=MSO_ANCHOR.MIDDLE, space_after=0)
    add_text(st.s, x0 + num_w, y + pad, side_w, row_h, side, side_pt, anchor=MSO_ANCHOR.MIDDLE, space_after=0)
    add_text(st.s, x0, y + pad + row_h + 0.08, below_w, below_h, below, PT["body"], space_after=0)


def build(out=OUT):
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(W), Inches(H)
    s = prs.slides.add_slide(prs.slide_layouts[6])
    title_band(s)
    L, R = Stack(s, XL, SIDE, "Left"), Stack(s, XR, SIDE, "Right")

    # ---- left: abstract, methods, ReData cap, limits ---------------------------------
    h1(L, "Abstract", rule=False)
    h3(L, "The Context")
    body(L, ["Brazil's ReData law (2026) ties data-center tax relief to renewable or low-emission electricity and a "
             "water cap. "
             f"We list {INV_ROWS} sites, 58\u00a0% in the Southeast."])   # no-break space keeps "58 %" on one line
    h3(L, "The Challenge")
    body(L, ["Basin statistics can hide stress on the river stretch (reach) at a data-center site."])
    h3(L, "The Objective")
    body(L, ["Compare each site's mapped reach with its basin, now and in 2040, plus 22 years of groundwater change."])
    h1(L, "Data & Methods")
    numbered(L, 1, f"Sites: {PLACED} of {INV_ROWS} rows placed; {SITE_LEVEL} at facility level, "
                   f"{COVERED} inside ANA's catchments ({REACHES} reaches).")
    numbered(L, 2, "Surface water: ANA's balance, demand ÷ Q95 (flow exceeded 95 % of the time), per catchment "
                   "and basin, 2020, 2040, 2040 climate; classes recomputed: Low < 5, Medium 5–30, High 30–70, "
                   f"Very high 70–100, Critical > 100 %. Reservoir reaches ({RES_REACHES}) add regulation (ANA 2020).")
    numbered(L, 3, "Groundwater: GRACE/GRACE-FO satellite gravity and GLDAS-2.2 (assimilates GRACE), 2003–2024. "
                   "Basin trends ± 2 SE, allowing for seasonality and autocorrelation.")
    numbered(L, 4, "Checks: numbers reproduced exactly (macOS, Rivanna); re-pulled ANA and GRACE data matched; "
                   "GLDAS only partly checked.")
    h1(L, "ReData's Water Cap")
    body(L, [f"The cap is 0.05 L/kWh, measured yearly: {CAP_LPS_100MW} L/s per 100 MW at full load. "
             "It limits volume, not source."])
    figure(L, FIGS / "fig_nat_redata_cap.png")
    caption(L, "Figure 5.", f"Cap water as a share of reach low flow, for the {CAP_SITES} mapped sites "
                            "with a published capacity (an upper bound).")
    h1(L, "What This Cannot See")
    body(L, [f"Reaches are mapped, not confirmed sources (water may be imported); {UNVERIFIED_COVERED} of {COVERED} "
              "rest on unverified coordinates.",
              "MW figures mix IT and site power; 122 of 235 lack one.",
              "GRACE cannot resolve most of these basins; GLDAS has no withdrawal scheme.",
              "ANA advises against local use of its 1:1,000,000 balance (ANA 2026)."])

    # ---- centre: the two maps, then reach-vs-basin and the basin table -----------------
    CA = Stack(s, XC, MAPW, "Centre map 1")
    CB = Stack(s, XC + CENTRE - MAPW, MAPW, "Centre map 2")
    figure(CA, FIGS / "fig_nat_surface_map_ab.png", gap=0.0)
    caption(CA, "Figure 1.", "Surface-water stress, 2040 climate. Grey: share of each basin's river "
                             "network at ≥ 30 % of Q95. Dots: each site's mapped reach. (b) São Paulo–Rio corridor. Brazil Polyconic projection.")
    figure(CB, FIGS / "fig_nat_groundwater_map_ab.png", gap=0.0)
    caption(CB, "Figure 2.", f"Groundwater storage fell across {GWS_DECLINE_SHARE:.0%} of Brazil, 2003–2024 "
                             f"(median −{GWS_MEDIAN:.1f} mm/yr), most steeply in central Brazil. (b) The same corridor.")
    y = max(CA.y, CB.y) + 0.15
    lb = BODY_BOTTOM - LOGO_BAND
    C1 = Stack(s, XC, SIDE, "Centre lower left", top=y, bottom=lb - 0.3)
    C2 = Stack(s, XC + CENTRE - SIDE, SIDE, "Centre lower right", top=y, bottom=lb - 0.3)
    figure(C1, FIGS / "fig_nat_reach_vs_basin_v2.png", gap=0.0)   # draft 8 labels; draft 7 used fig_nat_reach_vs_basin.png
    caption(C1, "Figure 3.", f"Basin modal stress class vs. site-associated reach, {COVERED} sites (colours: Fig. 1). "
                             f"Match tolerances of 0–{NEAR_KM} km give {NEAR_SHARE_RANGE[0]}–{NEAR_SHARE_RANGE[1]} % at ≥ 30 % "
                             f"(2020); {INSIDE_SITES} of {COVERED} keep their reach.")
    h2(C2, "Table 1. Basins with the most sites")
    table_auto(C2, BASINS, [3.55, 1.05, 2.55, 2.6], gap=0.05,
               align=[PP_ALIGN.LEFT, PP_ALIGN.CENTER, PP_ALIGN.CENTER, PP_ALIGN.CENTER])
    body(C2, ["* decline beyond 2 SE.  † smaller than GRACE's ~150,000 km² footprint."], pt=PT["cap"], gap=0.1)
    # ---- right: findings, groundwater through time, next steps, references, footer -----
    foot_h = 2.6
    R.bottom = BODY_BOTTOM - foot_h - 0.25
    h1(R, "Findings", rule=False)
    key_finding(R, f"{CLASS_PCT}\u00a0%",
                f"of mapped sites ({CLASS_HIGHER} of {CLASS_RANKED}) sit on a river stretch more stressed than their "
                "basin's modal class; none less.",
                f"In basins whose modal class is Low, {LOW_BASIN_HIGHPLUS_2020} of {LOW_BASIN} sites sit on reaches at ≥ 30 % of Q95.")
    numbered(R, 1, f"Stress grows: {HIGHPLUS['2020']} of {COVERED} sites are on reaches at ≥ 30 % of Q95 in 2020, "
                   f"{HIGHPLUS['2040mc']} under the 2040 climate scenario; {WORSEN_2040MC} worsen, none improve.")
    numbered(R, 2, f"Groundwater fell beyond 2 SE beneath {GWS_SIG_SITES} sites, most steeply around Brasília "
                   f"(−12.4 ± 4.3 mm/yr), in all {GW_ROBUST_BASINS} basins under every estimator and window tested.")
    numbered(R, 3, f"The cap is small beside most rivers (median {CAP_MEDIAN_PCT} % of Q95), but "
                   f"{CAP_NO_HEADROOM} of {CAP_SITES} sites sit on reaches past low flow; on "
                   f"{CAP_OVER_Q95} Ceará reaches the cap alone exceeds it.")
    h1(R, "Groundwater Through Time")
    figure(R, FIGS / "fig_nat_gw_timeseries.png")
    caption(R, "Figure 4.", "Anomalies vs 2004–2009, 12-month means, six basins with most sites (count). "
                            "Trend: groundwater mm/yr ± 2 SE.")
    h1(R, "References")
    body(R, ["ANA (2026). Balanço hídrico quantitativo. SNIRH.",
             "ANA (2020). Nota Técnica nº 75/2020/SPR. SNIRH.",
             "Watkins et al. (2015). JGR Solid Earth 120, 2648–2671.",
             "Li et al. (2019). Water Resour. Res. 55, 7564–7586.",
             "Brasil (2026). Lei nº 15.504 (Redata). DOU.",
             "Smith (2026). github.com/giasmith/brazil-dc"], pt=PT["ref"], gap=0.03)


    qy = BODY_BOTTOM - 2.6
    picture(s, FIGS / QR_IMAGE, XR, qy, w=2.6)
    add_text(s, XR + 2.85, qy, SIDE - 2.85, 2.6,
             [[("Gia Smith", {"font": DEMI, "color": NAVY, "pt": 28})], [(EMAIL, {})],
              [(QR_LABEL, {})], [("Talk GC31C-05, Wed 09:10", {})]],
             24, anchor=MSO_ANCHOR.MIDDLE, space_after=0.1)

    # logo band across the bottom of the centre column: UVA (left), Duke (middle), JHU (right)
    from PIL import Image
    widths = [h * Image.open(HERE / "assets" / f).width / Image.open(HERE / "assets" / f).height for f, h in LOGOS]
    gap = (CENTRE - sum(widths)) / (len(LOGOS) - 1)
    x = XC
    for (f, h), w in zip(LOGOS, widths):
        picture(s, HERE / "assets" / f, x, lb + (LOGO_BAND - h) / 2, h=h)
        x += w + gap

    s.notes_slide.notes_text_frame.text = PRESENTER_NOTES + "\n\nBUILD HISTORY\n" + (
        "DRAFT 9 (2026-12-03 evening; changelog agu26/poster/CHANGELOG_draft9.md): draft 8 + readability (key-finding box with 94.7 %, plain-language glosses, findings renumbered). DRAFT 8: draft 7 + 'renewable or low-emission electricity' (Law 15.504/2026) and Figure 3 relabelled (site-associated reach, basin modal stress class). DRAFT 7: draft 6 + robustness checks, mapped-reach wording, ANA NT 75/2020 and scale citations (methods 2 and 4, findings 1-3, Figures 1, 3-5 captions, limits; numbers from robustness_checks.py and the near_max sensitivity table). Draft 6: draft 5 + email + QR to github.com/giasmith/brazil-dc. Draft 5: maps front and centre; affiliations and logos for UVA SDS, Duke CEE and JHU Whiting. Numbers as in draft 3: "
        "analysis/national_hydrology_agu26/dc_sites_hydrology.csv, ugrh_hydrology_trends.csv. "
        "The Duke logo was supplied in white and is recoloured to Duke Navy Blue (#012169).")
    prs.save(out)
    return {k: round(st.room(), 2) for k, st in (("left", L), ("centre_maps", CA), ("centre_low_left", C1), ("centre_low_right", C2), ("right", R))}


if __name__ == "__main__":
    print(build(), "->", OUT.name)
