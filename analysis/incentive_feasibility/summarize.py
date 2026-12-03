"""Summarise a finished sweep: tables, a short report, and a robustness map of the baseline config.

    python summarize.py runs/sweep_<jobid>

Writes into that folder:
    summary_by_config.csv    median and IQR over weight draws of every metric, one row per config
    summary_by_setting.csv   each setting's value, with metrics pooled over all other settings (the main sensitivity table)
    cv_by_config.csv         blocked cross-validation results, T vs R, one row per config
    baseline_cells.parquet   per cell: share of weight draws in which the cell is in R's top decile (baseline config)
    baseline_robust_top_decile.png  map of that share (EPSG:5880, north arrow, scale bar)
    REPORT.md                headline numbers
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))   # run_sweep.py sits beside this file

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402
from pyproj import Transformer  # noqa: E402

import run_sweep as rs  # noqa: E402

METRICS = ["removed_water", "removed_rights", "jaccard_T_R", "spearman_T_R", "sensitive_share_T", "fac_excluded",
           "fac_prank_T", "fac_prank_R"]


def as_label(s):
    """Setting values as text, with None (read back from CSV as NaN) kept as "None". In pandas 3, .astype(str) leaves
    NaN missing, and groupby/pivot_table then drop those rows silently (found on Rivanna, quick test 23868425)."""
    return s.astype(object).where(s.notna(), "None").astype(str)


def q(x, p):
    return x.quantile(p)


def baseline_map(C, out):
    """Re-score the baseline config under every weight draw; map how often each cell is in R's top decile."""
    F = C[rs.FACTORS].fillna(0).values.astype("float32"); area = C.area_km2.values
    rng = np.random.default_rng(rs.SEED)
    Wt = np.vstack([np.full(len(rs.FACTORS), 1 / len(rs.FACTORS)), rng.dirichlet(np.ones(len(rs.FACTORS)), rs.N_DRAWS)])
    wx, wmult, rx, emult = rs.masks(C, rs.BASELINE)
    mult = wmult * emult * ~wx * ~rx
    hits = np.zeros(len(C))
    for w in Wt:
        hits += rs.top_decile((F @ w) * mult, area)
    C = C.assign(top_decile_share=hits / len(Wt), excluded=(wx | rx))
    C[["lat", "lon", "top_decile_share", "excluded"]].to_parquet(out / "baseline_cells.parquet")

    tr = Transformer.from_crs("EPSG:4326", "EPSG:5880", always_xy=True)
    x, y = tr.transform(C.lon.values, C.lat.values)
    fig, ax = plt.subplots(figsize=(10.1, 9.6))
    fig.subplots_adjust(left=0.01, right=0.99, top=0.99, bottom=0.12)
    ax.scatter(x[C.excluded], y[C.excluded], s=0.4, c="#bdbdbd", lw=0, rasterized=True)
    sc = ax.scatter(x[~C.excluded], y[~C.excluded], s=0.4, c=C.top_decile_share[~C.excluded], cmap="viridis", vmin=0, vmax=1,
                    lw=0, rasterized=True)
    f = C.n_fac.values > 0
    ax.scatter(x[f], y[f], s=14, facecolors="none", edgecolors="red", lw=0.8)
    ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([])
    # north arrow to true north at the panel centre, and a 1,000 km scale bar (figure standard)
    inv = Transformer.from_crs("EPSG:5880", "EPSG:4326", always_xy=True)
    lon0, lat0 = inv.transform(np.mean(ax.get_xlim()), np.mean(ax.get_ylim()))
    (xa, ya), (xb, yb) = tr.transform(lon0, lat0), tr.transform(lon0, lat0 + 0.5)
    ang = np.arctan2(xb - xa, yb - ya); X0, Y0 = ax.transAxes.transform((0.92, 0.85)); px = 0.6 * fig.dpi; it = ax.transData.inverted()
    ax.annotate("", xy=it.transform((X0 + np.sin(ang) * px, Y0 + np.cos(ang) * px)), xytext=it.transform((X0, Y0)),
                arrowprops=dict(arrowstyle="-|>,head_width=0.45,head_length=0.9", lw=2.5, color="black"))
    ax.text(*it.transform((X0 + np.sin(ang) * px * 1.35, Y0 + np.cos(ang) * px * 1.35)), "N", fontsize=18, fontweight="bold",
            ha="center", va="center")
    Xs, Ys = it.transform(ax.transAxes.transform((0.05, 0.05))); h = (ax.get_ylim()[1] - ax.get_ylim()[0]) * 0.012
    for i in range(4):
        ax.add_patch(Rectangle((Xs + i * 250e3, Ys), 250e3, h, fc="black" if i % 2 == 0 else "white", ec="black", lw=1))
    for i, lab in ((0, "0"), (2, "500"), (4, "1,000 km")):
        ax.text(Xs + i * 250e3, Ys + h * 1.8, lab, fontsize=13, ha="left" if i == 4 else "center", va="bottom")
    cax = fig.add_axes([0.1, 0.07, 0.8, 0.02])
    cb = fig.colorbar(sc, cax=cax, orientation="horizontal"); cb.set_label("Share of weight draws in the constrained top decile (grey: excluded; red: data centers)", fontsize=12)
    fig.savefig(out / "baseline_robust_top_decile.png", dpi=300); plt.close(fig)
    return C


def main(folder):
    folder = Path(folder)
    df = pd.concat([pd.read_csv(f) for f in sorted(folder.glob("sweep_task*.csv"))], ignore_index=True)
    keys = list(rs.GRID)
    d, cv = df[df.draw >= 0], df[df.draw == -1]
    g = d.groupby("config")
    by_cfg = pd.concat([g[keys].first()] + [g[m].median().rename(m) for m in METRICS]
                       + [g[m].agg(lambda s: q(s, 0.25)).rename(m + "_q25") for m in METRICS]
                       + [g[m].agg(lambda s: q(s, 0.75)).rename(m + "_q75") for m in METRICS], axis=1)
    by_cfg.to_csv(folder / "summary_by_config.csv")
    rows = []
    for k in keys:
        for v, s in d.groupby(as_label(d[k])):
            rows.append({"setting": k, "value": v, **{m: s[m].median() for m in METRICS}, "n_rows": len(s)})
    by_set = pd.DataFrame(rows); by_set.to_csv(folder / "summary_by_setting.csv", index=False)
    cvc = cv.dropna(axis=1, how="all"); cvc.to_csv(folder / "cv_by_config.csv", index=False)

    C = pd.read_parquet(Path(rs.__file__).parent / f"cells_r{rs.RES}.parquet")
    baseline_map(C, folder)
    cfgs = rs.configs(); bid = cfgs.index(rs.BASELINE)
    if bid not in by_cfg.index:                          # e.g. a --quick run: report the first config instead
        bid = int(by_cfg.index[0])
    b = by_cfg.loc[bid]; bcv = cvc[cvc.config == bid].iloc[0] if (cvc.config == bid).any() else None
    d2 = d.assign(**{k: as_label(d[k]) for k in keys if k != "redata_nudge"})
    nud = d2.pivot_table(index=[*[k for k in keys if k != "redata_nudge"], "draw"], columns="redata_nudge", values="sensitive_share_T")
    nudge_delta = (nud[0.3] - nud[0.0]).median() if {0.0, 0.3} <= set(nud.columns) else np.nan
    lines = [f"# Incentive-feasibility sweep: {folder.name}", "",
             f"{d.config.nunique()} configs x {d.draw.nunique()} weight draws = {len(d):,} scored surfaces; H3 res {rs.RES}, "
             f"{len(C):,} cells, {int(C.n_fac.sum())} facility-level data centers.", "",
             f"## Config {bid}: {cfgs[bid]}" + (" (baseline)" if cfgs[bid] == rs.BASELINE else ""), "",
             "Medians over weight draws [IQR]:", ""]
    for m in METRICS:
        lines.append(f"- {m}: {b[m]:.3f} [{b[m + '_q25']:.3f}-{b[m + '_q75']:.3f}]")
    if bcv is not None:
        lines += ["", "Blocked CV (held-out facilities): " + ", ".join(f"{k} {bcv[k]:.3f}" for k in bcv.index if k.startswith("cv_"))]
    lines += ["", f"ReData nudge 0.3 vs 0, paired by draw and setting: median change in the sensitive share of T's top decile "
                  f"= {nudge_delta:+.3f}", "", "## Each setting, pooled over the others (medians)", "",
              "```", by_set.round(3).to_string(index=False), "```"]
    (folder / "REPORT.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines[:20]))


if __name__ == "__main__":
    main(sys.argv[1])
