"""National hydrology tables and figures for the AGU26 poster (GC33D-0415), draft 2.

Inputs (all in the same folder as this script, written by pull_national_hydrology_qgis.py):
    dc_sites_basins.csv            231 placed inventory rows with their ANA basin (UGRH) and basin classes
    dc_sites_microbasin_raw.json   ANA catchment balance at each facility-level site (2020, 2040, 2040mc)
    ugrh_balance_gw.geojson        64 UGRH polygons with ANA's class shares and groundwater availability
    states.geojson                 state outlines (for the Brazil border)
    grace_tws_ugrh_monthly.csv     GRACE/GRACE-FO JPL mascon (CRI) TWS, basin means, monthly
    gldas_clsm_gws_ugrh_monthly.csv GLDAS-2.2 CLSM-DA groundwater storage, basin means, monthly
    gldas_gws_trend_2003_2024.tif  per-pixel GWS trend (mm/yr), Feb 2003 - Sep 2024

Outputs: dc_sites_hydrology.csv, ugrh_hydrology_trends.csv, fig_nat_surface_map_ab.png, fig_nat_groundwater_map_ab.png
         (10.1 in wide), fig_nat_reach_vs_basin.png, fig_nat_gw_timeseries.png, fig_nat_redata_cap.png (9.9 in); 24 pt minimum;
         headline_numbers.json (every number the poster prints; added 2026-12-03 for validation, see FINDINGS_PROVENANCE.md).

    python national_hydrology_figures.py                       # as on 2026-12-03: reads and writes this folder
    python national_hydrology_figures.py --out runs/check1     # validation: same inputs, outputs elsewhere

Options (none changes the method; defaults reproduce the poster):
    --inputs DIR     folder holding the inputs above (default: this script's folder)
    --out DIR        folder for the outputs (default: this script's folder, which holds the poster's committed outputs)
    --inventory CSV  living inventory, for the inventory counts in headline_numbers.json
                     (default: <repo>/map_explorer/data/brazilian_data_centers.csv)
    --near-max DEG   sensitivity only: nearest-catchment distance accepted as a site's reach (default 0.005)
"""
import argparse
import json
import re
from pathlib import Path

import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import shapely  # noqa: E402
import tifffile  # noqa: E402
from matplotlib.cm import ScalarMappable  # noqa: E402
from matplotlib.colors import BoundaryNorm, ListedColormap, TwoSlopeNorm  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

D = Path(__file__).resolve().parent
_ap = argparse.ArgumentParser(description="National hydrology tables and figures for GC33D-0415")
_ap.add_argument("--inputs", type=Path, default=D)
_ap.add_argument("--out", type=Path, default=D)
_ap.add_argument("--inventory", type=Path, default=D.parents[1] / "map_explorer" / "data" / "brazilian_data_centers.csv")
_ap.add_argument("--near-max", type=float, default=0.005)
ARGS = _ap.parse_args()
IN, OUT = ARGS.inputs.resolve(), ARGS.out.resolve()
OUT.mkdir(parents=True, exist_ok=True)
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 24, "axes.labelsize": 32, "xtick.labelsize": 24,
                     "ytick.labelsize": 24, "legend.frameon": False, "axes.spines.top": False,
                     "axes.spines.right": False, "savefig.bbox": "standard"})

# ------------------------------------------------------------------ sites and reach classes
S = pd.read_csv(IN / "dc_sites_basins.csv")
mb = json.loads((IN / "dc_sites_microbasin_raw.json").read_text())
S["mw_num"] = S.mw.map(lambda x: float(m.group(1).replace(",", "")) if (m := re.match(r"^\s*([\d.,]+)\s*\+?\s*$", str(x))) else np.nan)
S["possible_double_count"] = S.verification.fillna("").str.contains(r"duplicate|overlap|counted twice|PoPs inside|tenant inside", case=False)
S["status_group"] = np.where(S.status.eq("Commissioned"), "Operating", "Planned or under construction")
EN = {"baixo": "Low", "mediano": "Medium", "moderado": "Medium", "alto": "High", "muito alto": "Very high",
      "muito_alto": "Very high", "crítico": "Critical", "critico": "Critical", "intermitente": "Intermittent"}
en = lambda c: None if c is None or (isinstance(c, float) and np.isnan(c)) else EN[str(c).strip().lower()]
CLS = ["Low", "Medium", "High", "Very high", "Critical"]
NEAR_MAX = ARGS.near_max   # 0.005 deg (~0.5 km): a nearest catchment farther than this counts as 'Not covered'


def cls_from(q95, bal):
    """ANA thresholds on bal_perc = 100 x accumulated demand / Q95. ANA's own 2040 labels are not used:
    they mark 18 sites 'intermitente' whose balance says High to Critical."""
    if q95 is None or bal is None:
        return None
    if q95 == 0:
        return "Intermittent"
    return "Low" if bal < 5 else "Medium" if bal < 30 else "High" if bal < 70 else "Very high" if bal <= 100 else "Critical"


for s in ("2020", "2040", "2040mc"):
    S[f"basin_{s}"] = S[f"ugrh_class_{s}"].map(en)
    cls, bal, inter = [], [], []
    for _, r in S.iterrows():
        rec = (mb.get(r.inventory_id) or {}).get(s) if r.site_level else None
        if not r.site_level:
            cls.append(None); bal.append(np.nan); inter.append(False)
        elif rec is None or rec.get("nearest_deg", 0) > NEAR_MAX:
            cls.append("Not covered"); bal.append(np.nan); inter.append(False)
        else:
            cls.append(cls_from(rec["disp_q95"], rec["bal_perc"])); bal.append(rec["bal_perc"])
            inter.append(en(rec["classe"]) == "Intermittent")
    S[f"reach_{s}"], S[f"reach_balpct_{s}"], S[f"ana_intermittent_{s}"] = cls, bal, inter

# ------------------------------------------------------------------ basin trends
U = gpd.read_file(IN / "ugrh_balance_gw.geojson")
U["cdugf"] = U.cdugf.astype(int)
U["bal"] = U["balance"].map(lambda b: json.loads(b) if isinstance(b, str) else b)
U["area_km2"] = U.to_crs("ESRI:102033").area / 1e6


def fit_trend(t, y):
    """OLS slope with annual + semi-annual terms; SE inflated for lag-1 autocorrelation (n_eff)."""
    X = np.column_stack([np.ones_like(t), t, np.sin(2 * np.pi * t), np.cos(2 * np.pi * t), np.sin(4 * np.pi * t), np.cos(4 * np.pi * t)])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    res = y - X @ beta
    n, p = len(y), X.shape[1]
    se = np.sqrt(res @ res / (n - p) * np.linalg.inv(X.T @ X)[1, 1])
    r1 = np.corrcoef(res[:-1], res[1:])[0, 1]
    neff = n * (1 - r1) / (1 + r1)
    return beta[1], se * np.sqrt(n / max(neff, p + 1))


G = pd.read_csv(IN / "grace_tws_ugrh_monthly.csv", parse_dates=["date"])
L = pd.read_csv(IN / "gldas_clsm_gws_ugrh_monthly.csv")
L["date"] = pd.to_datetime(L.month + "-15")
t0, t1, ref = pd.Timestamp("2003-02-01"), pd.Timestamp("2024-10-01"), pd.Timestamp("2003-01-01")
rows = []
for c in sorted(U.cdugf):
    g = G[(G.cdugf == c) & G.date.between(t0, t1)].sort_values("date")
    l = L[(L.cdugf == c) & L.date.between(t0, t1)].sort_values("date")
    bg, sg = fit_trend((g.date - ref).dt.days.values / 365.25, g.tws_cm.values * 10.0)
    bl, sl = fit_trend((l.date - ref).dt.days.values / 365.25, l.gws_mm.values)
    rows.append(dict(cdugf=c, tws_trend_mm_yr=bg, tws_se_adj=sg, gws_trend_mm_yr=bl, gws_se_adj=sl))
U = U.merge(pd.DataFrame(rows), on="cdugf")
for s in ("2020", "2040mc"):
    U[f"share_high_plus_{s}"] = U.bal.map(lambda b, s=s: sum((b[s][k] or 0) for k in ("alto", "muito_alto", "critico")))
U["gws_sig_decline"] = (U.gws_trend_mm_yr + 2 * U.gws_se_adj) < 0
U["tws_sig_decline"] = (U.tws_trend_mm_yr + 2 * U.tws_se_adj) < 0
U["below_grace_res"] = U.area_km2 < 150_000
S2 = S.merge(U[["cdugf", "nmugf", "area_km2", "tws_trend_mm_yr", "tws_se_adj", "gws_trend_mm_yr", "gws_se_adj",
                "gws_sig_decline", "tws_sig_decline", "below_grace_res"]], left_on="ugrh_cd", right_on="cdugf", how="left")
S2.to_csv(OUT / "dc_sites_hydrology.csv", index=False)
U.drop(columns=["geometry", "bal", "balance", "gw"]).to_csv(OUT / "ugrh_hydrology_trends.csv", index=False)

cov = S2[S2.site_level & (S2.reach_2020 != "Not covered")]
hp = lambda s: int(cov[f"reach_{s}"].isin(["High", "Very high", "Critical"]).sum())
print(f"placed {len(S2)}, facility-level {int(S2.site_level.sum())}, covered {len(cov)}")
print("High or worse:", {s: hp(s) for s in ("2020", "2040", "2040mc")}, "| basin-Low sites:", int((cov.basin_2020 == "Low").sum()))
print("sites in basins with significant GWS decline:", int(S2.gws_sig_decline.sum()))

# ------------------------------------------------------------------ figures
COL = dict(zip(CLS, ["#ffffb2", "#fecc5c", "#fd8d3c", "#e31a1c", "#800026"]))
TXT = {"Very high": "white", "Critical": "white"}
STEP = 1.45
fig, ax = plt.subplots(figsize=(9.9, 5.4))
fig.subplots_adjust(left=0.035, right=0.955, top=0.985, bottom=0.235)
# Labels (Gia, 2026-12-03, poster draft 8): "site-associated reach" (the catchment the site falls in, not a confirmed
# water source) and "basin modal stress class" (ANA's dsclasse, the class with the largest share of the basin's network).
bars = [("Basin modal stress class, 2020", cov.basin_2020), ("Site-associated reach, 2020", cov.reach_2020),
        ("Site-associated reach, 2040", cov.reach_2040), ("Site-associated reach, 2040 climate", cov.reach_2040mc)]
for i, (lab, ser) in enumerate(bars):
    y, left = (len(bars) - 1 - i) * STEP, 0
    counts = ser.value_counts()
    for c in CLS + ["Intermittent"]:
        n = int(counts.get(c, 0))
        if not n:
            continue
        kw = dict(color=COL[c], edgecolor="black", lw=1) if c != "Intermittent" else dict(color="#d9d9d9", edgecolor="black", lw=1, hatch="//")
        ax.barh(y, n, left=left, height=0.7, **kw)
        if n >= 9:
            ax.text(left + n / 2, y, str(n), ha="center", va="center", fontsize=24, color=TXT.get(c, "black"),
                    bbox=dict(fc="#d9d9d9", ec="none", pad=1) if c == "Intermittent" else None)
        left += n
    ax.text(0, y + 0.42, lab, ha="left", va="bottom", fontsize=24)
ax.set_xlim(0, len(cov)); ax.set_ylim(-0.5, (len(bars) - 1) * STEP + 0.95)
ax.set_yticks([]); ax.spines["left"].set_visible(False)
ax.set_xticks([0, 50, 100, len(cov)]); ax.set_xlabel("Data centers with a mapped reach")
fig.savefig(OUT / "fig_nat_reach_vs_basin.png", dpi=400); plt.close(fig)

# ---- maps: SIRGAS 2000 / Brazil Polyconic, north arrow and scale bar on every panel (Gia's standard, 2026-12-03)
from pyproj import Transformer  # noqa: E402
from shapely.geometry import box  # noqa: E402
CRS = "EPSG:5880"
tr = Transformer.from_crs("EPSG:4326", CRS, always_xy=True)
inv_tr = Transformer.from_crs(CRS, "EPSG:4326", always_xy=True)
brazil_ll = shapely.union_all(gpd.read_file(IN / "states.geojson").geometry.values)
brazil = gpd.GeoSeries([brazil_ll], crs=4674).to_crs(CRS)
UP = U.set_crs(4674, allow_override=True).to_crs(CRS)
S2["x"], S2["y"] = tr.transform(S2.lon.values, S2.lat.values)
site = S2[S2.site_level]
covm = site[site.reach_2020 != "Not covered"].assign(k=lambda d: d.reach_2040mc.map(CLS.index))
unmapped, city = site[site.reach_2020 == "Not covered"], S2[~S2.site_level]
share_bins = [0, 5, 15, 30, 50, 100]
share_cmap = ListedColormap(["#f7f7f7", "#d9d9d9", "#bdbdbd", "#969696", "#636363"])
share_norm = BoundaryNorm(share_bins, share_cmap.N)
gnorm = TwoSlopeNorm(vmin=-15, vcenter=0, vmax=15)
with tifffile.TiffFile(IN / "gldas_gws_trend_2003_2024.tif") as tf:
    A = tf.asarray().astype(float)
    mt = tf.pages[0].tags[34264].value                      # ModelTransformationTag
x0, dx, y0, dy = mt[3], mt[0], mt[7], mt[5]
cxx, cyy = np.meshgrid(x0 + dx * (np.arange(A.shape[1]) + 0.5), y0 + dy * (np.arange(A.shape[0]) + 0.5))
inside = shapely.contains_xy(brazil_ll, cxx, cyy)
v = A[inside]
print(f"GWS trend: {np.mean(v < 0):.1%} of Brazil's pixels decline; median {np.median(v):.2f} mm/yr")
Am = np.ma.masked_invalid(np.where(inside, A, np.nan))
EX, EY = tr.transform(*np.meshgrid(x0 + dx * np.arange(A.shape[1] + 1), y0 + dy * np.arange(A.shape[0] + 1)))
W_, H_ = 10.1, 17.2
AX_A, AX_B = [0.01, 0.405, 0.98, 0.59], [0.01, 0.168, 0.98, 0.228]
bA = brazil.total_bounds
EXT_A = (bA[0] - 60e3, bA[2] + 60e3, bA[1] - 60e3, bA[3] + 60e3)
ins = gpd.GeoSeries([box(-48.6, -24.4, -41.6, -21.0).segmentize(0.05)], crs=4326).to_crs(CRS).iloc[0].bounds
need_w = (ins[3] - ins[1]) * (AX_B[2] * W_) / (AX_B[3] * H_)
EXT_B = ((ins[0] + ins[2]) / 2 - need_w / 2, (ins[0] + ins[2]) / 2 + need_w / 2, ins[1], ins[3])
CITIES = [("São Paulo", -46.63, -23.55, (-25, -45)), ("Campinas", -47.06, -22.91, (-14, 30)), ("Rio de Janeiro", -43.20, -22.91, (-20, 36))]


def base(ax, ext, lw=1.0):
    UP.boundary.plot(ax=ax, color="#5a5a5a", lw=0.6 * lw, zorder=3)
    brazil.boundary.plot(ax=ax, color="black", lw=1.2 * lw, zorder=4)
    ax.set_xlim(ext[0], ext[1]); ax.set_ylim(ext[2], ext[3]); ax.set_aspect("equal")
    ax.set_xticks([]); ax.set_yticks([]); ax.set_xlabel(""); ax.set_ylabel("")
    for sp in ax.spines.values():
        sp.set_visible(True); sp.set_linewidth(1.2)


def north_arrow(ax, fx, fy, size_in):
    """Arrow to true north at the panel centre (polyconic grid north differs from true north away from 54 W)."""
    lon, lat = inv_tr.transform(np.mean(ax.get_xlim()), np.mean(ax.get_ylim()))
    (xa, ya), (xb, yb) = [tr.transform(lon, la) for la in (lat, lat + 0.5)]
    ang = np.arctan2(xb - xa, yb - ya)
    X0, Y0 = ax.transAxes.transform((fx, fy)); inv = ax.transData.inverted(); px = size_in * ax.figure.dpi
    tip, tail = inv.transform((X0 + np.sin(ang) * px, Y0 + np.cos(ang) * px)), inv.transform((X0, Y0))
    ax.annotate("", xy=tip, xytext=tail, arrowprops=dict(arrowstyle="-|>,head_width=0.45,head_length=0.9", lw=3, color="black"), zorder=30)
    ax.text(*inv.transform((X0 + np.sin(ang) * px * 1.35, Y0 + np.cos(ang) * px * 1.35)), "N", fontsize=28, fontweight="bold",
            ha="center", va="center", zorder=30)


def scale_bar(ax, fx, fy, km, segs):
    X, Y = ax.transData.inverted().transform(ax.transAxes.transform((fx, fy)))
    h = (ax.get_ylim()[1] - ax.get_ylim()[0]) * (0.012 if km > 500 else 0.03)
    step = km * 1000 / segs
    for i in range(segs):
        ax.add_patch(Rectangle((X + i * step, Y), step, h, fc="black" if i % 2 == 0 else "white", ec="black", lw=1.2, zorder=30))
    for i, lab in ((0, "0"), (segs // 2, f"{km // 2:,}"), (segs, f"{km:,} km")):
        ax.text(X + i * step, Y + h * 1.6, lab, fontsize=24, ha="left" if i == segs else "center", va="bottom", zorder=30,
                bbox=dict(fc="white", ec="none", alpha=0.75, pad=0.5))


def draw_surface(ax, ext, close=False):
    UP.plot(ax=ax, column="share_high_plus_2040mc", cmap=share_cmap, norm=share_norm, lw=0, zorder=1)
    base(ax, ext, 1.2 if close else 1.0)
    ms = 150 if close else 45
    ax.scatter(city.x, city.y, s=ms * 0.6, marker="x", c="#4d4d4d", lw=1.4, zorder=5)
    ax.scatter(unmapped.x, unmapped.y, s=ms, facecolors="white", edgecolors="black", lw=1.3, zorder=6)
    for k in range(5):
        d = covm[covm.k == k]
        ax.scatter(d.x, d.y, s=ms, c=COL[CLS[k]], edgecolors="black", lw=1.0, zorder=7 + k)


def draw_gw(ax, ext, close=False):
    ax.pcolormesh(EX, EY, Am, cmap="RdBu", norm=gnorm, shading="flat", zorder=1, rasterized=True)
    base(ax, ext, 1.2 if close else 1.0)
    ax.scatter(S2.x, S2.y, s=110 if close else 30, c="black", edgecolors="white", lw=0.8, zorder=6)


def label_cities(ax):
    for name, lo, la, (ox, oy) in CITIES:
        ax.annotate(name, tr.transform(lo, la), xytext=(ox, oy), textcoords="offset points", ha="right" if ox < 0 else "left",
                    va="top" if oy < 0 else "bottom", fontsize=24, zorder=20, bbox=dict(fc="white", ec="none", alpha=0.85, pad=1.5),
                    arrowprops=dict(arrowstyle="-", lw=1.2, color="black"))


def make_map(name, drawer, mappable, ticks, label, handles, ncol, extend):
    """Panel a: Brazil; panel b: the corridor; colour bar and legend below. Printed width 10.1 in."""
    fig = plt.figure(figsize=(W_, H_))
    ax = fig.add_axes(AX_A); drawer(ax, EXT_A)
    ax.add_patch(Rectangle((EXT_B[0], EXT_B[2]), EXT_B[1] - EXT_B[0], EXT_B[3] - EXT_B[2], fill=False, lw=2, ec="black", zorder=12))
    ax.text(0.02, 0.98, "a", transform=ax.transAxes, fontsize=32, fontweight="bold", va="top")
    north_arrow(ax, 0.92, 0.84, 0.75); scale_bar(ax, 0.05, 0.05, 1000, 4)
    axc = fig.add_axes(AX_B); drawer(axc, EXT_B, close=True); label_cities(axc)
    axc.text(0.015, 0.96, "b", transform=axc.transAxes, fontsize=32, fontweight="bold", va="top", bbox=dict(fc="white", ec="none", alpha=0.8, pad=1))
    north_arrow(axc, 0.95, 0.60, 0.5); scale_bar(axc, 0.66, 0.08, 200, 4)
    cax = fig.add_axes([0.06, 0.128, 0.88, 0.011])
    cb = fig.colorbar(mappable, cax=cax, orientation="horizontal", ticks=ticks, extend=extend)
    cb.set_label(label, fontsize=24); cb.ax.tick_params(labelsize=24)
    fig.legend(handles=handles, loc="lower left", bbox_to_anchor=(0.0, 0.0), ncol=ncol, fontsize=24,
               handletextpad=0.05, columnspacing=0.35, labelspacing=0.3, borderaxespad=0.1)
    fig.savefig(OUT / name, dpi=400)
    plt.close(fig)


UP["share_high_plus_2040mc"] = U["share_high_plus_2040mc"].values
leg = [plt.Line2D([], [], marker="o", ls="none", ms=13, mfc=COL[c], mec="black", label=c) for c in ["Low", "Critical"]]
leg += [plt.Line2D([], [], marker="o", ls="none", ms=13, mfc=COL["Medium"], mec="black", label="Medium"),
        plt.Line2D([], [], marker="o", ls="none", ms=13, mfc="white", mec="black", label="Unmapped"),
        plt.Line2D([], [], marker="o", ls="none", ms=13, mfc=COL["High"], mec="black", label="High"),
        plt.Line2D([], [], marker="x", ls="none", ms=12, mec="#4d4d4d", mew=1.5, label="City only"),
        plt.Line2D([], [], marker="o", ls="none", ms=13, mfc=COL["Very high"], mec="black", label="Very high")]
make_map("fig_nat_surface_map_ab.png", draw_surface, ScalarMappable(share_norm, share_cmap), share_bins,
         "Basin network at ≥ 30 % of Q95, 2040 climate (%)", leg, 4, "neither")
make_map("fig_nat_groundwater_map_ab.png", draw_gw, ScalarMappable(gnorm, "RdBu"), [-15, -10, -5, 0, 5, 10, 15],
         "Groundwater storage trend, 2003–2024 (mm/yr)",
         [plt.Line2D([], [], marker="o", ls="none", ms=11, mfc="black", mec="white", label=f"Data center ({len(S2)} placed)")], 1, "both")
print("figures 1-2 written")

# ------------------------------------------------------------------ Figure 4: groundwater through time
basins = [("Paranaíba", "Brasília"), ("PCJ", "Campinas"), ("Paraná", "São Paulo"),
          ("Bacias Litorâneas Estaduais do RJ", "Rio coast"), ("Bacias Litorâneas Estaduais do CE", "Ceará coast"),
          ("Bacias Litorâneas Estaduais do RS", "Porto Alegre coast")]
nsites = S2.nmugf.value_counts()


def anom(df, col, cd):
    """Anomaly from the 2004-2009 mean, monthly, centred 12-month running mean (>= 9 months present)."""
    d = df[df.cdugf == cd].set_index("date")[col].sort_index()
    m = (d - d["2004-01-01":"2009-12-31"].mean()).resample("MS").mean()
    return m.rolling(12, center=True, min_periods=9).mean()


fig, axes = plt.subplots(3, 2, figsize=(9.9, 10.5), sharex=True, sharey=True)
fig.subplots_adjust(left=0.165, right=0.985, top=0.875, bottom=0.064, hspace=0.45, wspace=0.08)
for ax, (b, cityname) in zip(axes.flat, basins):
    u = U[U.nmugf == b].iloc[0]; cd = int(u.cdugf)
    tws = anom(G.assign(v=G.tws_cm * 10), "v", cd); gws = anom(L, "gws_mm", cd)
    ax.axhline(0, color="#bdbdbd", lw=1, zorder=0)
    ax.plot(tws.index, tws.values, color="#9e9e9e", lw=2.2, ls="--", zorder=2)
    ax.plot(gws.index, gws.values, color="#08519c", lw=3, zorder=3)
    ax.text(0.02, 1.06, f"{cityname} ({nsites.get(b, 0)})", transform=ax.transAxes, fontsize=24, ha="left", va="bottom")
    ax.text(0.04, 0.05, f"{u.gws_trend_mm_yr:.1f} ± {2 * u.gws_se_adj:.1f}{'*' if u.gws_sig_decline else ''}".replace("-", "−"),
            transform=ax.transAxes, fontsize=24, color="#08519c", va="bottom", zorder=5, bbox=dict(fc="white", ec="none", alpha=0.85, pad=1.5))
for ax in axes[-1]:
    ax.set_xticks(pd.to_datetime(["2005-01-01", "2015-01-01", "2025-01-01"])); ax.set_xticklabels(["2005", "2015", "2025"])
fig.supylabel("Storage anomaly (mm)", fontsize=24, x=0.005)
fig.legend(handles=[plt.Line2D([], [], color="#08519c", lw=3, label="Groundwater (GLDAS-DA)"),
                    plt.Line2D([], [], color="#9e9e9e", lw=2.2, ls="--", label="Total (GRACE)")],
           loc="upper left", bbox_to_anchor=(0.0, 1.0), ncol=2, fontsize=24, handlelength=1.3, columnspacing=0.8, handletextpad=0.4)
fig.savefig(OUT / "fig_nat_gw_timeseries.png", dpi=400); plt.close(fig)

# ------------------------------------------------------------------ Figure 5: the ReData water cap at each reach
WUE_CAP = 0.05                                              # L/kWh, Law 15.504, measured annually
c = cov.copy()
c["q95_2020"] = c.inventory_id.map(lambda i: mb[i]["2020"]["disp_q95"])
c["dem_2020"] = c.inventory_id.map(lambda i: mb[i]["2020"]["dem_acm"])
c["cap_m3s"] = c.mw_num * 1000 * WUE_CAP / 1000 / 3600     # MW -> kW; x L/kWh = L/h; -> m3/s (full load, all year)
c["cap_pct_q95"] = 100 * c.cap_m3s / c.q95_2020
w = c[c.mw_num.notna() & ~c.possible_double_count]
print(f"ReData cap: {len(w)} sites; median {w.cap_pct_q95.median():.2f} % of Q95; no headroom {int((w.q95_2020 - w.dem_2020 <= 0).sum())}; "
      f"cap > Q95 {int((w.cap_pct_q95 > 100).sum())}")
rng = np.random.default_rng(7)
fig, ax = plt.subplots(figsize=(9.9, 5.6))
fig.subplots_adjust(left=0.285, right=0.975, top=0.97, bottom=0.215)
for i, c_ in enumerate(CLS):
    d = w[w.reach_2020 == c_]
    ax.scatter(d.cap_pct_q95, i + rng.uniform(-0.22, 0.22, len(d)), s=110, c=COL[c_], edgecolors="black", lw=1, zorder=3)
ax.axvline(100, color="black", lw=1.5, ls="--", zorder=2)
ax.text(140, 0.05, "more than\nlow flow", fontsize=24, va="center", ha="left")
ax.set_xscale("log"); ax.set_xlim(1e-4, 3e4)
ax.set_xticks([1e-3, 1e-1, 1e1, 1e3]); ax.set_xticklabels(["0.001", "0.1", "10", "1,000"])
ax.set_yticks(range(5), [f"{c_} ({int((w.reach_2020 == c_).sum())})" for c_ in CLS]); ax.set_ylim(-0.6, 4.6)
ax.tick_params(axis="y", length=0); ax.spines["left"].set_visible(False)
ax.set_xlabel("Cap water, % of reach Q95")
fig.savefig(OUT / "fig_nat_redata_cap.png", dpi=400); plt.close(fig)
print("figures 4-5 written")

# ------------------------------------------------------------------ headline numbers (added 2026-12-03 for validation)
# Every number printed on the poster (build_poster_hydro5.py) and in the findings, recomputed from the frames above.
# validate_agu_findings.py compares this file with expected/headline_numbers.json. FINDINGS_PROVENANCE.md maps each key.
HP = ["High", "Very high", "Critical"]
rank = lambda ser: ser.map(lambda x: CLS.index(x) if x in CLS else np.nan)
H = {"near_max_deg": NEAR_MAX}
if ARGS.inventory.exists():
    inv = pd.read_csv(ARGS.inventory, dtype=str, keep_default_na=False)
    inv_mw = inv["Total Capacity (MW)"].map(
        lambda x: float(m.group(1).replace(",", "")) if (m := re.match(r"^\s*([\d.,]+)\s*\+?\s*$", str(x))) else np.nan)
    H["inventory"] = {"rows": len(inv), "southeast_share": round(float(inv.State.isin(["SP", "RJ", "MG", "ES"]).mean()), 4),
                      "rows_without_mw": int(inv_mw.isna().sum())}
else:
    print("inventory not found, inventory counts skipped:", ARGS.inventory)
H["sites"] = {"placed": len(S2), "facility_level": int(S2.site_level.sum()), "city_only": int((~S2.site_level).sum()),
              "covered": len(cov), "distinct_reaches_2020": len({mb[i]["2020"]["cotrecho"] for i in cov.inventory_id}),
              "not_covered": int((site.reach_2020 == "Not covered").sum()),
              "not_covered_by_state": {k: int(v_) for k, v_ in site[site.reach_2020 == "Not covered"].state.value_counts().items()}}
H["surface"] = {
    "high_plus": {s: hp(s) for s in ("2020", "2040", "2040mc")},
    "high_plus_pct": {s: round(100 * hp(s) / len(cov), 1) for s in ("2020", "2040", "2040mc")},
    "critical": {s: int((cov[f"reach_{s}"] == "Critical").sum()) for s in ("2020", "2040", "2040mc")},
    "class_counts": {s: {k: int(v_) for k, v_ in cov[f"reach_{s}"].value_counts().items()} for s in ("2020", "2040", "2040mc")},
    "worsen_2020_to_2040mc": int((rank(cov.reach_2040mc) > rank(cov.reach_2020)).sum()),
    "improve_2020_to_2040mc": int((rank(cov.reach_2040mc) < rank(cov.reach_2020)).sum()),
    "worsen_2020_to_2040": int((rank(cov.reach_2040) > rank(cov.reach_2020)).sum()),
    "basin_low_sites": int((cov.basin_2020 == "Low").sum()),
    "basin_low_high_plus_2020": int(((cov.basin_2020 == "Low") & cov.reach_2020.isin(HP)).sum()),
    "basin_low_high_plus_2040mc": int(((cov.basin_2020 == "Low") & cov.reach_2040mc.isin(HP)).sum()),
    "high_plus_by_status": {s: {g: [int(x[f"reach_{s}"].isin(HP).sum()), len(x)] for g, x in cov.groupby("status_group")}
                            for s in ("2020", "2040mc")},
    "ana_intermittent_2040_q95_above_5e-5": int(sum(1 for _, r in cov.iterrows()
                                                    if r.ana_intermittent_2040 and mb[r.inventory_id]["2040"]["disp_q95"] > 5e-05)),
}
ce = cov[cov.nmugf == "Bacias Litorâneas Estaduais do CE"]
H["surface"]["ceara_coast"] = {"covered": len(ce), "critical_2020": int((ce.reach_2020 == "Critical").sum()),
                               "ana_intermittent_2020": int(ce.ana_intermittent_2020.sum())}
sig = S2[S2.gws_sig_decline.fillna(False).astype(bool)]
H["groundwater"] = {
    "pixel_decline_share": round(float(np.mean(v < 0)), 4), "pixel_median_mm_yr": round(float(np.median(v)), 2),
    "basins": len(U), "basins_gws_sig_decline": int(U.gws_sig_decline.sum()), "basins_tws_sig_decline": int(U.tws_sig_decline.sum()),
    "basins_below_grace_res": int(U.below_grace_res.sum()),
    "sites_in_gws_sig_decline_basins": len(sig), "sig_sites_by_basin": {k: int(v_) for k, v_ in sig.nmugf.value_counts().items()},
    "r_tws_gws_basin_trends": round(float(np.corrcoef(U.tws_trend_mm_yr, U.gws_trend_mm_yr)[0, 1]), 3),
    "months_in_trend_window": {"grace": sorted({int(n) for n in G[G.date.between(t0, t1)].groupby("cdugf").size()}),
                               "gldas": sorted({int(n) for n in L[L.date.between(t0, t1)].groupby("cdugf").size()})}}
nohead = w[(w.q95_2020 - w.dem_2020) <= 0]
H["redata"] = {"wue_cap_l_per_kwh": WUE_CAP, "cap_l_s_per_100mw": round(100 * 1000 * WUE_CAP / 3600, 3), "sites": len(w),
               "median_cap_pct_q95": round(float(w.cap_pct_q95.median()), 3), "no_headroom": len(nohead),
               "no_headroom_mw": round(float(nohead.mw_num.sum()), 1), "cap_over_q95": int((w.cap_pct_q95 > 100).sum()),
               "cap_over_q95_states": {k: int(v_) for k, v_ in w[w.cap_pct_q95 > 100].state.value_counts().items()}}
tab = []
for b, n in S2.nmugf.value_counts().head(6).items():
    u = U[U.nmugf == b].iloc[0]; cb_ = cov[cov.nmugf == b]
    tab.append({"basin": b, "sites": int(n), "high_plus_2040mc": int(cb_.reach_2040mc.isin(HP).sum()), "covered": len(cb_),
                "gws_trend_mm_yr": round(float(u.gws_trend_mm_yr), 1), "gws_2se": round(float(2 * u.gws_se_adj), 1),
                "gws_sig_decline": bool(u.gws_sig_decline), "below_grace_res": bool(u.below_grace_res)})
H["table1"] = tab
(OUT / "headline_numbers.json").write_text(json.dumps(H, indent=2, ensure_ascii=False) + "\n")
print("headline numbers written:", OUT / "headline_numbers.json")
