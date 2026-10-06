"""Publication figure for the Ceará case study: three maps in one plot with keys.

    python3 scripts/make_ceara_figures.py            # writes docs/figures/
    python3 scripts/make_ceara_figures.py out_dir

Reads map_explorer/data.js (the explorer's own data) so the figure matches the dashboard exactly;
re-run after `python3 map_explorer/build_data.py`. Needs only numpy and matplotlib.
Colours were checked with the dataviz palette validator (colour-vision safe, all pairs).
Panels: (a) policy stringency gate, (b) site shortlist tiers, (c) frontier trade-off types.
Overlays on every panel: coastline/land, study box, conservation units, Indigenous lands,
curated data centers, the located Pecém site, municipality labels, scale bar, north arrow.
"""
import json, math, sys, textwrap
import numpy as np
import matplotlib, matplotlib.patheffects
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MplPoly, Rectangle
from matplotlib.collections import PolyCollection, PatchCollection
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs" / "figures"
OUT.mkdir(parents=True, exist_ok=True)
DATA_JS = ROOT / "map_explorer" / "data.js"
_raw = DATA_JS.read_text(encoding="utf-8")
S = json.loads(_raw[_raw.index("{"):_raw.rindex("}") + 1])   # strip "window.SCN=" and the trailing ";"
C, N = S["ceara"], S["national"]
n = C["n"]

# ---------------------------------------------------------------- palette (validated with the dataviz validator)
SURF = "#fcfcfb"; INK = "#0b0b0b"; INK2 = "#52514e"; MUTED = "#8a887f"; HAIR = "#d9d7cf"
NEUTRAL = "#e3e1d9"            # excluded / not on the frontier
WATER = "#dfe9f3"
CAT = {"blue": "#2a78d6", "orange": "#eb6834", "aqua": "#1baf7a", "violet": "#4a3aa7"}
STATUS = {"Low": "#0ca30c", "Medium": "#fab219", "Critical": "#d03b3b"}
PROT = "#2f6b3a"; INDI = "#8a4b00"; DC = "#111111"; SITE = "#c2185b"

# ---------------------------------------------------------------- geometry
def cell_ring(i):
    g = C["geom"][i]; x, y = g[0], g[1]
    pts = [(C["x0"] + x / C["scale"], C["y0"] + y / C["scale"])]
    for j in range(2, len(g), 2):
        x += g[j]; y += g[j + 1]
        pts.append((C["x0"] + x / C["scale"], C["y0"] + y / C["scale"]))
    return pts

rings = [cell_ring(i) for i in range(n)]
box = C["box"]
bx = [p[0] for p in box]; by = [p[1] for p in box]
X0, X1, Y0, Y1 = min(bx), max(bx), min(by), max(by)
pad = 0.01
lat_mid = (Y0 + Y1) / 2
aspect = 1 / math.cos(math.radians(lat_mid))   # degrees-lon per degree-lat so km are square

label = [C["labelVals"][k] for k in C["label"]]
string = [C["stringVals"][k] for k in C["string"]]
tt = C["tt"]; ttMeta = C["ttMeta"]
TT_COLORS = [CAT["blue"], CAT["orange"], CAT["aqua"], CAT["violet"]]

def fill_for(panel, i):
    if panel == "string":
        if C["outside"][i]: return NEUTRAL
        return STATUS[string[i]]
    if panel == "short":
        return {"recommended_shortlist": CAT["aqua"], "pareto_frontier": CAT["orange"],
                "feasible_candidate": CAT["blue"], "excluded_by_hard_constraint": NEUTRAL}[label[i]]
    if panel == "tt":
        if label[i] in ("pareto_frontier", "recommended_shortlist") and tt[i] >= 0:
            return TT_COLORS[tt[i] % 4]
        return NEUTRAL
    return NEUTRAL

def draw_base(ax):
    ax.set_facecolor(WATER)
    # land (clipped visually by the axes limits)
    for f in C["land"]:
        for ring in f["p"]:
            ax.add_patch(MplPoly(ring, closed=True, facecolor=SURF, edgecolor="none", zorder=0))

def draw_overlays(ax, with_labels=True):
    for f in C["land"]:
        for ring in f["p"]:
            ax.add_patch(MplPoly(ring, closed=True, facecolor="none", edgecolor=INK2, lw=0.9, zorder=5))
    for f in C["protected"]:
        for ring in f["p"]:
            ax.add_patch(MplPoly(ring, closed=True, facecolor="none", edgecolor=PROT, lw=1.1, zorder=6))
    for f in C["indigenous"]:
        for ring in f["p"]:
            ax.add_patch(MplPoly(ring, closed=True, facecolor="none", edgecolor=INDI, lw=1.1, ls=(0, (3, 1.5)), zorder=6))
    ax.add_patch(MplPoly(list(zip(bx, by)), closed=True, facecolor="none", edgecolor=INK2, lw=0.9, ls=(0, (5, 3)), zorder=7))
    # curated data centers in the box
    dc = N["dc"]
    xs = [dc["lon"][k] for k in range(len(dc["lon"])) if X0 - 0.2 < dc["lon"][k] < X1 + 0.2 and Y0 - 0.2 < dc["lat"][k] < Y1 + 0.2]
    ys = [dc["lat"][k] for k in range(len(dc["lon"])) if X0 - 0.2 < dc["lon"][k] < X1 + 0.2 and Y0 - 0.2 < dc["lat"][k] < Y1 + 0.2]
    ax.scatter(xs, ys, marker="D", s=22, facecolor=SURF, edgecolor=DC, lw=0.9, zorder=9)
    # the located Pecém site footprint + marker
    if N.get("cases"):
        poly = N["cases"][0]["site"]["polygon"]
        ax.add_patch(MplPoly(poly, closed=True, facecolor=SITE, edgecolor=SITE, lw=1.2, alpha=0.9, zorder=10))
        cx, cy = N["cases"][0]["site"]["centroid"]
        ax.scatter([cx], [cy], marker="*", s=140, facecolor=SITE, edgecolor=SURF, lw=0.8, zorder=11)
        if with_labels:
            ax.annotate("Pecém data center\n(inferred site, under litigation)", (cx, cy), xytext=(cx - 0.06, cy - 0.055), fontsize=7.0, color=SITE,
                        ha="right", va="top", arrowprops=dict(arrowstyle="-", color=SITE, lw=0.7), zorder=12,
                        path_effects=[matplotlib.patheffects.withStroke(linewidth=2.2, foreground=SURF)])
    if with_labels:
        for m in C["munis"]:
            ax.text(m["lx"], m["ly"], m["nm"].upper(), fontsize=6.3, color=INK2, ha="center", va="center",
                    zorder=12, path_effects=[matplotlib.patheffects.withStroke(linewidth=2, foreground=SURF)])
    ax.set_xlim(X0 - pad, X1 + pad); ax.set_ylim(Y0 - pad, Y1 + pad)
    ax.set_aspect(aspect)
    ax.set_xticks([]); ax.set_yticks([])
    for sp in ax.spines.values(): sp.set_edgecolor(HAIR)

def scale_bar(ax, km=20):
    deg = km / (111.32 * math.cos(math.radians(lat_mid)))
    x0 = X0 + 0.02; y0 = Y0 + 0.012
    ax.plot([x0, x0 + deg], [y0, y0], color=INK, lw=2.2, solid_capstyle="butt", zorder=20)
    ax.plot([x0, x0 + deg / 2], [y0, y0], color=SURF, lw=1.0, zorder=21)
    ax.text(x0 + deg / 2, y0 + 0.009, f"{km} km", fontsize=6.5, ha="center", color=INK, zorder=22)

def north(ax):
    x = X1 - 0.022; y = Y0 + 0.055
    ax.annotate("", xy=(x, y + 0.045), xytext=(x, y), arrowprops=dict(arrowstyle="-|>", color=INK, lw=1.0), zorder=20)
    ax.text(x, y + 0.052, "N", fontsize=7, ha="center", color=INK, zorder=20)

LAND_RING = max((ring for f in C["land"] for ring in f["p"]), key=len)
def cells(ax, panel):
    cols = [fill_for(panel, i) for i in range(n)]
    pc = PolyCollection(rings, facecolors=cols, edgecolors=cols, linewidths=0.25, zorder=2)
    ax.add_collection(pc)
    clip = MplPoly(LAND_RING, closed=True, facecolor="none", edgecolor="none", transform=ax.transData)
    ax.add_patch(clip)
    pc.set_clip_path(clip)

def counts(pred):
    return sum(1 for i in range(n) if pred(i))

# ---------------------------------------------------------------- figure
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8, "axes.titlesize": 9.5, "axes.titleweight": "semibold"})
fig = plt.figure(figsize=(16.5, 7.9), facecolor="white")
gs = fig.add_gridspec(2, 3, height_ratios=[1, 0.6], hspace=0.05, wspace=0.06, left=0.012, right=0.988, top=0.915, bottom=0.015)
axes = [fig.add_subplot(gs[0, k]) for k in range(3)]
keys = [fig.add_subplot(gs[1, k]) for k in range(3)]

panels = [
    ("string", "(a) Policy stringency gate (Phase 3)"),
    ("short", "(b) Site screening result (Phase 4)"),
    ("tt", "(c) Frontier trade-off types (reading aid)"),
]
for ax, (panel, title) in zip(axes, panels):
    draw_base(ax); cells(ax, panel); draw_overlays(ax, with_labels=(panel == "short")); scale_bar(ax); north(ax)
    ax.set_title(title, loc="left", pad=6)

# legends
feas = counts(lambda i: label[i] != "excluded_by_hard_constraint")
front = counts(lambda i: label[i] in ("pareto_frontier", "recommended_shortlist"))
short = counts(lambda i: label[i] == "recommended_shortlist")
excl = n - feas
p3 = C["p3"]["params"]
cs = {k: counts(lambda i, k=k: string[i] == k and not C["outside"][i]) for k in ("Low", "Medium", "Critical")}
outside = counts(lambda i: C["outside"][i])

def key(ax, title, entries, note, width=96):
    """entries: list of (color-or-None, text). Wraps text to the column and stacks by line count (axes fractions)."""
    ax.axis("off")
    tl = textwrap.wrap(title, width=int(width * 0.92))
    ax.text(0, 1.0, "\n".join(tl), fontsize=8, fontweight="semibold", color=INK, va="top", transform=ax.transAxes, linespacing=1.25)
    line_h = 0.075
    y = 1.0 - line_h * 1.25 * len(tl) - 0.03
    for color, txt in entries:
        lines = textwrap.wrap(txt, width=width - 6)
        if color is not None:
            ax.add_patch(Rectangle((0.0, y - 0.062), 0.026, 0.058, facecolor=color, edgecolor="none", transform=ax.transAxes))
        ax.text(0.04, y, "\n".join(lines), fontsize=7.2, color=INK, va="top", transform=ax.transAxes, linespacing=1.15)
        y -= line_h * len(lines) + 0.022
    ax.text(0, y - 0.01, "\n".join(textwrap.wrap(note, width=width + 12)), fontsize=6.5, color=INK2, va="top", transform=ax.transAxes, linespacing=1.2)

sq = lambda c: c

key(keys[0], "Legal stringency class (fixed rules, not document reading)", [
    (sq(STATUS["Low"]), f"Low · weight 1 · {cs['Low']:,} cells"),
    (sq(STATUS["Medium"]), f"Medium · weight 5 · {cs['Medium']:,} cells — within {p3['boundary_review_km']} km of a protected or Indigenous boundary, or degradation above the cap; sent to human review"),
    (sq(STATUS["Critical"]), f"Critical · weight 100 · {cs['Critical']:,} cells — overlaps a conservation unit or Indigenous land, is water, or degradation ≥ {p3['critical_pdeg']}; excluded"),
    (sq(NEUTRAL), f"Outside Ceará · {outside:,} cells (offshore; cells are clipped to the coastline)"),
], "Boundaries: conservation units (solid green), Indigenous lands (dashed brown), 75 × 55 km study box (dashed). The classifier sees boundaries and land state only — not licence status, consultation or court actions.")

key(keys[1], "Screening tiers after the hard gates", [
    (sq(CAT["aqua"]), f"Recommended shortlist · {short} — top 25 of the frontier by resilience score"),
    (sq(CAT["orange"]), f"Pareto frontier · {front - short:,} — passes every gate; best on at least one objective, worse on others"),
    (sq(CAT["blue"]), f"Feasible but dominated · {feas - front:,} — passes every gate; another cell is at least as good on all objectives"),
    (sq(NEUTRAL), f"Excluded · {excl:,} — fails a gate: legal, degradation > ε {p3['epsilon']}, or too far from grid / line / fiber"),
], "◇ curated data-center facilities (operating, building, planned). ★ Pecém (Casa dos Ventos / Omnia) data center: footprint inferred from Sentinel-2 and the 2022 CIPP plan; under litigation (ACP 0080626-66.2026.4.05.8100). Its cell is on the frontier, flagged for review.")

def tt_entries_fn():
    e = [(TT_COLORS[k], f"{m['name']} · {m['n']} cells · mean score {m['meanScore']}" + (f" · {m['shortlisted']} shortlisted" if m["shortlisted"] else "")) for k, m in enumerate(ttMeta)]
    e.append((NEUTRAL, "Not on the frontier"))
    return e
tt_entries = tt_entries_fn()
objs = ", ".join(C["ttInfo"]["objLabels"][o].lower() for o in C["ttInfo"]["objectives"])
key(keys[2], f"Frontier cells grouped by profile (k-means, k = {C['ttInfo']['k']}; descriptive — changes no gate or score)", tt_entries_fn(),
    f"Grouped on {objs}; curtailment is constant in this run and is left out. Names read each group's mean profile: bottom third of the frontier's range = strength, top third = weakness.")

fig.suptitle("Ceará case study — data-center siting under legal, land and grid constraints (4,633 H3 cells, resolution 8, 75 × 55 km box)",
             x=0.012, ha="left", fontsize=11.5, fontweight="semibold", color=INK, y=0.982)
fig.text(0.012, 0.948, "Sovereign Compute Nexus · run of 2026-10-05 · sources: ONS Dados Abertos, geobr/IPEA (CNUC, FUNAI, IBGE), MapBiomas, GEM, PeeringDB & OpenStreetMap, Copernicus Sentinel-1/2 via Google Earth Engine",
         fontsize=7.6, color=INK2)

fig.savefig(f"{OUT}/ceara_case_study_three_maps.png", dpi=300, facecolor="white")
fig.savefig(f"{OUT}/ceara_case_study_three_maps.pdf", facecolor="white")
fig.savefig(f"{OUT}/ceara_case_study_three_maps.svg", facecolor="white")
print("wrote three-map figure")

# ---------------------------------------------------------------- single panels (same styling) for slides
for panel, title in panels:
    f2 = plt.figure(figsize=(7.2, 6.9), facecolor="white")
    g2 = f2.add_gridspec(2, 1, height_ratios=[1, 0.42], hspace=0.04, left=0.02, right=0.98, top=0.94, bottom=0.02)
    ax = f2.add_subplot(g2[0]); kx = f2.add_subplot(g2[1])
    draw_base(ax); cells(ax, panel); draw_overlays(ax, with_labels=True); scale_bar(ax); north(ax)
    ax.set_title(title, loc="left", pad=6)
    src = {"string": keys[0], "short": keys[1], "tt": keys[2]}[panel]
    # re-create the matching key
    if panel == "string":
        key(kx, "Legal stringency class", width=80, entries=[(sq(STATUS["Low"]), f"Low · weight 1 · {cs['Low']:,}"), (sq(STATUS["Medium"]), f"Medium · weight 5 · {cs['Medium']:,} · human review"), (sq(STATUS["Critical"]), f"Critical · weight 100 · {cs['Critical']:,} · excluded"), (sq(NEUTRAL), f"Outside Ceará · {outside:,}")],
            note="Solid green: conservation units. Dashed brown: Indigenous lands. ◇ data centers. ★ Pecém site (inferred).")
    elif panel == "short":
        key(kx, "Screening tiers", width=80, entries=[(sq(CAT["aqua"]), f"Recommended shortlist · {short}"), (sq(CAT["orange"]), f"Pareto frontier · {front - short:,}"), (sq(CAT["blue"]), f"Feasible but dominated · {feas - front:,}"), (sq(NEUTRAL), f"Excluded · {excl:,}")],
            note="Solid green: conservation units. Dashed brown: Indigenous lands. ◇ data centers. ★ Pecém site (inferred, under litigation).")
    else:
        key(kx, f"Frontier trade-off types (k-means, k = {C['ttInfo']['k']}; descriptive)", tt_entries_fn(), width=80, note="Solid green: conservation units. Dashed brown: Indigenous lands. ◇ data centers. ★ Pecém site.")
    f2.savefig(f"{OUT}/ceara_{panel}_map.png", dpi=300, facecolor="white")
    plt.close(f2)
print("wrote single panels")
