"""Robustness checks for two AGU26 poster findings. Checks only: the poster values stay as they are (CLAUDE.md rule 1).

1. Surface water: the poster counts sites whose own reach is at >= 30 % of Q95 (ANA's High class and worse). This repeats
   the count at each of ANA's other class boundaries (5, 70, > 100 %), and compares each site's reach class with its
   basin's typical class, which needs no threshold at all.
2. Groundwater: the poster calls a GLDAS GWS decline significant when trend + 2 SE < 0, with the SE inflated by an AR(1)
   effective sample size. This repeats the test with Newey-West SEs, a moving-block bootstrap of the residuals, a later
   start (2005) and all months pulled (to 2026-09). Same harmonic model throughout.

Reads only committed outputs (no network):
    python analysis/national_hydrology_agu26/robustness_checks.py [--out DIR]
Writes <DIR>/threshold_sensitivity.csv, groundwater_trend_robustness.csv, spatial_assignment.csv and
spatial_assignment_sites.csv (DIR defaults to ./runs/robustness).
3. Spatial assignment: the NEAR_MAX tolerance changes only sites matched to the nearest catchment by distance;
   sites inside a catchment keep their reach. Aggregate share per tolerance from the committed sensitivity table.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
ap.add_argument("--inputs", default=str(HERE))
ap.add_argument("--tables", help="folder with dc_sites_hydrology.csv and ugrh_hydrology_trends.csv (default: --inputs);"
                " the validator passes its fresh run here")
ap.add_argument("--out", default="runs/robustness")
ARGS = ap.parse_args()
IN, OUT = Path(ARGS.inputs), Path(ARGS.out)
TAB = Path(ARGS.tables or ARGS.inputs)
if OUT.resolve() == HERE:
    raise SystemExit("write the checks somewhere else than the analysis folder (rule 3: never overwrite committed outputs)")
OUT.mkdir(parents=True, exist_ok=True)

CLS = ["Low", "Medium", "High", "Very high", "Critical"]
S = pd.read_csv(TAB / "dc_sites_hydrology.csv")
cov = S[S.site_level & (S.reach_2020 != "Not covered")]

# ------------------------------------------------------------------ 1. surface water
rows = []
for t in (5, 30, 70, 100):
    for sc in ("2020", "2040", "2040mc"):
        b = cov[f"reach_balpct_{sc}"]
        hit = (b > t) if t == 100 else (b >= t)          # ANA: Critical is > 100 %, the other boundaries are >=
        low = cov[f"basin_{sc}"] == "Low"
        rows.append(dict(threshold_pct=t, rule="> 100" if t == 100 else f">= {t}", scenario=sc, covered=len(cov),
                         sites=int(hit.sum()), share_pct=round(100 * hit.mean(), 1),
                         basin_low_sites=int(low.sum()), basin_low_hits=int(hit[low].sum())))
T = pd.DataFrame(rows)
for sc in ("2020", "2040mc"):
    rank = {c: i for i, c in enumerate(CLS)}
    rk, bk = cov[f"reach_{sc}"].map(rank), cov[f"basin_{sc}"].map(rank)
    ok = rk.notna() & bk.notna()                        # drops sites whose basin's typical class is Intermittent
    T = pd.concat([T, pd.DataFrame([dict(threshold_pct=np.nan, rule="reach class vs basin typical class", scenario=sc,
                                         covered=int(ok.sum()), sites=int((rk > bk)[ok].sum()),
                                         share_pct=round(100 * (rk > bk)[ok].mean(), 1),
                                         basin_low_sites=int((rk == bk)[ok].sum()),
                                         basin_low_hits=int((rk < bk)[ok].sum()))])])
T.to_csv(OUT / "threshold_sensitivity.csv", index=False)
# in the last two rows: sites = reach in a higher class, basin_low_sites = same class, basin_low_hits = lower class

# ------------------------------------------------------------------ 2. groundwater
U = pd.read_csv(TAB / "ugrh_hydrology_trends.csv")
L = pd.read_csv(IN / "gldas_clsm_gws_ugrh_monthly.csv")
L["date"] = pd.to_datetime(L.month + "-15")
REF = pd.Timestamp("2003-01-01")
W0 = (pd.Timestamp("2003-02-01"), pd.Timestamp("2024-10-01"))


def design(t):
    return np.column_stack([np.ones_like(t), t, np.sin(2 * np.pi * t), np.cos(2 * np.pi * t),
                            np.sin(4 * np.pi * t), np.cos(4 * np.pi * t)])


def se_ar1(X, e):  # the poster's SE (national_hydrology_figures.py, fit_trend)
    n, p = X.shape
    se = np.sqrt(e @ e / (n - p) * np.linalg.inv(X.T @ X)[1, 1])
    r1 = np.corrcoef(e[:-1], e[1:])[0, 1]
    return se * np.sqrt(n / max(n * (1 - r1) / (1 + r1), p + 1))


def se_newey_west(X, e, lag):
    XtXi, Xe = np.linalg.inv(X.T @ X), X * e[:, None]
    M = Xe.T @ Xe
    for k in range(1, lag + 1):
        G = Xe[k:].T @ Xe[:-k]
        M += (1 - k / (lag + 1)) * (G + G.T)
    return np.sqrt((XtXi @ M @ XtXi)[1, 1])


def se_block_boot(X, e, fitted, block, rng, B=2000):
    n, P = len(e), np.linalg.pinv(X)
    starts = rng.integers(0, n - block + 1, size=(B, int(np.ceil(n / block))))
    idx = (starts[:, :, None] + np.arange(block)).reshape(B, -1)[:, :n]
    return ((fitted[None, :] + e[idx]) @ P[1]).std(ddof=1)


CHECKS = [("poster: AR(1) n_eff", W0, "ar1", None), ("Newey-West, lag 12", W0, "nw", 12),
          ("Newey-West, lag 24", W0, "nw", 24), ("block bootstrap, 12-month blocks", W0, "boot", 12),
          ("block bootstrap, 24-month blocks", W0, "boot", 24), ("block bootstrap, 36-month blocks", W0, "boot", 36),
          ("later start 2005-01, AR(1)", (pd.Timestamp("2005-01-01"), W0[1]), "ar1", None),
          ("all months to 2026-09, AR(1)", (W0[0], pd.Timestamp("2026-10-01")), "ar1", None)]
rows = []
for label, (t0, t1), method, k in CHECKS:
    rng = np.random.default_rng(20261203)
    for c in sorted(U.cdugf):
        g = L[(L.cdugf == c) & (L.date >= t0) & (L.date < t1)].sort_values("date")
        t, y = (g.date - REF).dt.days.values / 365.25, g.gws_mm.values
        X = design(t)
        beta, *_ = np.linalg.lstsq(X, y, rcond=None)
        e = y - X @ beta
        se = (se_ar1(X, e) if method == "ar1" else se_newey_west(X, e, k) if method == "nw"
              else se_block_boot(X, e, X @ beta, k, rng))
        rows.append(dict(check=label, cdugf=c, months=len(y), gws_trend_mm_yr=beta[1], se=se,
                         sig_decline=bool(beta[1] + 2 * se < 0)))
R = pd.DataFrame(rows).merge(U[["cdugf", "nmugf", "gws_sig_decline"]], on="cdugf")
R["sites"] = R.cdugf.map(S.groupby("ugrh_cd").size()).fillna(0).astype(int)
R.to_csv(OUT / "groundwater_trend_robustness.csv", index=False)

# ------------------------------------------------------------------ 3. spatial assignment (reach matching)
# Aggregate: the share >= 30 % of Q95 at each NEAR_MAX tolerance, from the committed sensitivity run (redoing it needs
# ANA's remote catchment file). Individual: which facility-level sites lie inside a catchment (their reach cannot change
# with the tolerance) and which are matched by distance (dc_sites_microbasin_raw.json, 'nearest_deg').
mb = json.loads((IN / "dc_sites_microbasin_raw.json").read_text())
fac = S[S.site_level]
site_rows = []
for sid in fac.inventory_id:
    rec = (mb.get(sid) or {}).get("2020")
    site_rows.append(dict(inventory_id=sid, has_catchment=rec is not None,
                          nearest_deg=(rec or {}).get("nearest_deg", np.nan) if rec is not None else np.nan))
P = pd.DataFrame(site_rows)
P["match"] = np.where(~P.has_catchment, "none within the 0.02 deg box",
                      np.where(P.nearest_deg.isna(), "inside a catchment", "nearest catchment"))
P.to_csv(OUT / "spatial_assignment_sites.csv", index=False)
inside = set(P.loc[P.match == "inside a catchment", "inventory_id"])
nm = pd.read_csv(IN / "validation" / "2026-12-03_near_max_sensitivity.csv")
A = pd.DataFrame(dict(near_max_deg=nm.near_max_deg, approx_km=(nm.near_max_deg * 111.32).round(2),
                      covered=nm["sites.covered"], high_plus_2020=nm["surface.high_plus.2020"],
                      share_pct_2020=(100 * nm["surface.high_plus.2020"] / nm["sites.covered"]).round(1),
                      inside_catchment=len(inside),
                      by_distance=[int(((P.match == "nearest catchment") & (P.nearest_deg <= d)).sum()) for d in nm.near_max_deg]))
A["check_covered"] = A.inside_catchment + A.by_distance      # must equal 'covered' in the sensitivity run
A.to_csv(OUT / "spatial_assignment.csv", index=False)

# ------------------------------------------------------------------ summary
print("Surface water, covered sites at or above each of ANA's class boundaries:")
print(T.pivot_table(index="rule", columns="scenario", values="sites", sort=False).to_string())
print("\nGroundwater, basins with a significant GWS decline (trend + 2 SE < 0):")
summ = R.groupby("check", sort=False).apply(lambda d: pd.Series(dict(
    sig=int(d.sig_decline.sum()), kept_of_poster=int((d.sig_decline & d.gws_sig_decline).sum()),
    sites_in_sig=int(d.sites[d.sig_decline].sum()))), include_groups=False)
print(summ.to_string())
always = R.groupby("cdugf").sig_decline.all()
keep = R[R.cdugf.isin(always[always].index)].drop_duplicates("cdugf")
print("\nSpatial assignment (aggregate share by tolerance; individual: sites inside a catchment):")
print(A.to_string(index=False))
print(f"\nSignificant in every check: {len(keep)} basins, {keep.sites.sum()} sites; with sites: "
      + ", ".join(sorted(keep.loc[keep.sites > 0, "nmugf"])))
