"""Incentive-feasibility sweep: technical attractiveness vs water- and rights-constrained surfaces, with blocked CV.

    python run_sweep.py --task 0 --ntasks 1 --out runs/test --quick     # 1-2 minute local test
    sbatch -A <alloc> hpc/slurm/framework_sweep.slurm                   # the full sweep as a 50-task array
    python summarize.py runs/<sweep folder>                              # afterwards

Everything you might want to change is in SETTINGS below. One sweep "config" is one combination of the constraint
settings; every config is scored under N_DRAWS random weight vectors for the technical factors (plus equal weights).
Task i of n handles configs i, i+n, i+2n, ... and writes one CSV: one row per (config, weight draw).

Surfaces, per cell (all in [0, 1]):
    T  technical attractiveness     T = sum_i w_i f_i                       (x (1 + nudge) in N/NE/CO, see REDATA_NUDGE)
    W  water-constrained            W = T x (1 - WATER_PENALTY x basin_high_plus_2040mc/100 - DROUGHT_PENALTY x drought)
                                    and W = 0 where the basin's Critical/Intermittent share >= the config's threshold
    R  rights-and-ecology-constrained
                                    R = W x (1 - ECO_PENALTY x native_veg_frac)
                                    and R = 0 within the config's buffer of Indigenous lands / quilombola territories of
                                    the config's legal tier, of conservation units (APA optional), and where native
                                    vegetation >= ECO_EXCLUDE_NATIVE in the Amazon and Pantanal biomes
Metrics per (config, draw) - "top decile" = the best-scoring cells holding 10 % of Brazil's area:
    removed_water, removed_rights   share of T's top-decile area excluded by the water / the rights-ecology rules
    jaccard_T_R, spearman_T_R       overlap of the T and R top deciles; rank correlation of T and R over all cells
    sensitive_share_T               share of T's top-decile area that the strictest config excludes ("sensitive land")
    fac_excluded                    share of facility-level data centers whose cell R excludes
    fac_prank_T, fac_prank_R        median area-weighted percentile rank of facility cells in T and in R
Blocked cross-validation (per config, over all draws): spatial blocks are H3 cells at CV_BLOCK_RES. For each block
holding facilities, the weight draw with the best median training percentile rank is chosen on the other blocks, and
the held-out facilities are scored with it. Reported once per config (row draw = -1): cv_median_prank, cv_top10_capture
and cv_boyce (continuous Boyce index, window 0.1) for T and for R.
"""
import argparse
import itertools
import time
from pathlib import Path

import h3
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent

# ============================== SETTINGS (edit here) ==============================
RES = 6                                   # H3 resolution of the cell table (cells_r{RES}.parquet)
FACTORS = ["f_energy", "f_grid", "f_connect", "f_flat", "f_developable"]
N_DRAWS = 1000                            # Dirichlet(1,...,1) weight draws per config (+ draw 0 = equal weights)
SEED = 20261203
WATER_PENALTY = 0.5                       # graded: share of the basin network at >= 30 % of Q95 (2040 climate)
DROUGHT_PENALTY = 0.25                    # graded: rainfall variability (CV) rescaled to 0-1 over Brazil
ECO_PENALTY = 0.5                         # graded: native-vegetation share
ECO_EXCLUDE_NATIVE = 0.8                  # exclude cells this native in the Amazon and Pantanal (biome-specific rule)
CV_BLOCK_RES = 2                          # H3 res of CV blocks (~87,000 km2, edge ~158 km)
GRID = {                                  # the sweep: every combination is one config
    "water_exclude_critical": [None, 50, 25],   # exclude basins with >= X % of their network Critical/Intermittent
    "territory_tier": [1, 2],                   # 1 homologated + titled quilombola; 2 + declared/delimited/interdicted
                                                # + every quilombola stage. (Tier 3, + lands "em estudo", is identical to
                                                # tier 2 with the 2025 FUNAI layer: its 6 such lands change no distance.)
    "territory_buffer_km": [0, 8, 10],          # Portaria 60 point-project distances (8, 10 in the Legal Amazon)
    "uc_buffer_km": [0, 2, 3],                  # CONAMA 428/2010 transitional distances
    "apa": ["ignore", "exclude"],               # APAs have no buffer zone under SNUC
    "redata_nudge": [0.0, 0.3],                 # ReData's regional pull on N/NE/CO; 0.3 ~ Georgia's 30 % "but-for" share
}
STRICTEST = dict(water_exclude_critical=25, territory_tier=2, territory_buffer_km=10, uc_buffer_km=3, apa="exclude")
BASELINE = dict(water_exclude_critical=50, territory_tier=2, territory_buffer_km=8, uc_buffer_km=3, apa="ignore",
                redata_nudge=0.0)         # the config summarize.py maps and reports first (provisional; Gia to confirm)
# ==================================================================================


def configs():
    keys = list(GRID)
    return [dict(zip(keys, v)) for v in itertools.product(*GRID.values())]


def weighted_prank(score, area):
    """Area-weighted percentile rank of every cell: share of Brazil's area scoring strictly lower (ties averaged)."""
    o = np.argsort(score, kind="stable"); s = score[o]; a = area[o]
    cum = np.cumsum(a) / a.sum()
    lo = np.searchsorted(s, s, side="left"); hi = np.searchsorted(s, s, side="right")
    below = np.where(lo > 0, cum[lo - 1], 0.0); upto = cum[hi - 1]
    pr = np.empty_like(score); pr[o] = (below + upto) / 2
    return pr


def top_decile(score, area):
    """Boolean mask of the best cells holding 10 % of the area (cells with score 0 never qualify)."""
    o = np.argsort(-score, kind="stable")
    keep = np.cumsum(area[o]) <= 0.1 * area.sum()
    m = np.zeros(len(score), bool); m[o[keep]] = True
    return m & (score > 0)


def spearman(x, y):
    rx = pd.Series(x).rank().values; ry = pd.Series(y).rank().values
    return float(np.corrcoef(rx, ry)[0, 1])


def boyce(held_pr, width=0.1, step=0.01):
    """Continuous Boyce index on the area-weighted percentile scale: expected share of presences in a window = width."""
    held_pr = np.asarray(held_pr)
    if len(held_pr) < 5:
        return np.nan
    centres = np.arange(width / 2, 1 - width / 2 + 1e-9, step)
    pe = np.array([np.mean((held_pr >= c - width / 2) & (held_pr < c + width / 2)) / width for c in centres])
    ok = np.isfinite(pe)
    return spearman(centres[ok], pe[ok])


def masks(C, cfg):
    """Exclusion masks and graded multipliers for one config."""
    n = len(C)
    wx = np.zeros(n, bool)
    if cfg["water_exclude_critical"] is not None:
        wx = C.basin_critical_2020.fillna(0).values >= cfg["water_exclude_critical"]
    drought = (C.precip_cv - C.precip_cv.min()) / (C.precip_cv.max() - C.precip_cv.min())
    wmult = (1 - WATER_PENALTY * C.basin_high_plus_2040mc.fillna(0).values / 100 - DROUGHT_PENALTY * drought.fillna(0).values).clip(0, 1)
    t, b = cfg["territory_tier"], cfg["territory_buffer_km"]
    rx = (C[f"d_ti_tier{t}"].values <= b) | (C[f"d_qui_tier{min(t, 2)}"].values <= b)
    rx |= (C.d_uc_strict.values <= cfg["uc_buffer_km"]) | (C.d_uc_other.values <= cfg["uc_buffer_km"])
    if cfg["apa"] == "exclude":
        rx |= C.d_apa.values <= 0
    rx |= C.biome.isin(["Amazônia", "Pantanal"]).values & (C.native_veg_frac.fillna(0).values >= ECO_EXCLUDE_NATIVE)
    emult = (1 - ECO_PENALTY * C.native_veg_frac.fillna(0).values).clip(0, 1)
    return wx, wmult, rx & ~wx, emult


def run(task, ntasks, out, quick):
    C = pd.read_parquet(HERE / f"cells_r{RES}.parquet")
    F = C[FACTORS].fillna(0).values.astype("float32")
    area = C.area_km2.values
    fac = C.n_fac.values
    fac_idx = np.repeat(np.arange(len(C)), fac)                       # one entry per facility-level data center
    blocks = np.array([h3.cell_to_parent(h, CV_BLOCK_RES) for h in C.index])[fac_idx]
    rng = np.random.default_rng(SEED)
    n_draws = 50 if quick else N_DRAWS
    Wt = np.vstack([np.full(len(FACTORS), 1 / len(FACTORS)), rng.dirichlet(np.ones(len(FACTORS)), n_draws)])
    cfgs = configs()
    mine = cfgs[task::ntasks][: (2 if quick else None)]
    sens = masks(C, STRICTEST | {"redata_nudge": 0.0})
    sensitive = sens[0] | sens[2]
    nudge_vec = C.region_nne_co.values.astype("float32")
    rows = []
    t0 = time.time()
    for cfg in mine:
        cid = cfgs.index(cfg)
        wx, wmult, rx, emult = masks(C, cfg)
        mult = wmult * emult * ~wx * ~rx
        prT, prR = np.zeros((len(Wt), len(fac_idx))), np.zeros((len(Wt), len(fac_idx)))
        for k, w in enumerate(Wt):
            T = F @ w * (1 + cfg["redata_nudge"] * nudge_vec)
            R = T * mult
            topT, topR = top_decile(T, area), top_decile(R, area)
            aT = area[topT].sum()
            pT, pR = weighted_prank(T, area), weighted_prank(R, area)
            prT[k], prR[k] = pT[fac_idx], pR[fac_idx]
            rows.append(dict(config=cid, draw=k, **{f"w_{f}": x for f, x in zip(FACTORS, w)},
                             removed_water=area[topT & wx].sum() / aT, removed_rights=area[topT & rx].sum() / aT,
                             jaccard_T_R=(topT & topR).sum() / max((topT | topR).sum(), 1),
                             spearman_T_R=spearman(T, R), sensitive_share_T=area[topT & sensitive].sum() / aT,
                             fac_excluded=float(np.mean((wx | rx)[fac_idx])),
                             fac_prank_T=float(np.median(prT[k])), fac_prank_R=float(np.median(prR[k]))))
        cv = dict(config=cid, draw=-1)
        for name, pr in (("T", prT), ("R", prR)):
            held = np.full(len(fac_idx), np.nan)
            for b in np.unique(blocks):
                test = blocks == b
                best = np.argmax(np.median(pr[:, ~test], axis=1))
                held[test] = pr[best, test]
            cv |= {f"cv_median_prank_{name}": float(np.median(held)), f"cv_top10_capture_{name}": float(np.mean(held >= 0.9)),
                   f"cv_boyce_{name}": boyce(held)}
        rows.append(cv)
        print(f"config {cid} {cfg} done ({time.time() - t0:.0f} s)", flush=True)
    out.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(rows)
    for k in GRID:
        df[k] = df.config.map(lambda c, k=k: cfgs[c][k])
    df.to_csv(out / f"sweep_task{task:03d}.csv", index=False)
    if task == 0:
        pd.DataFrame(cfgs).rename_axis("config").to_csv(out / "configs.csv")
    print(f"task {task}: {len(mine)} configs, {len(df)} rows -> {out}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Incentive-feasibility sweep (one array task)")
    ap.add_argument("--task", type=int, default=0)
    ap.add_argument("--ntasks", type=int, default=1)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--quick", action="store_true", help="2 configs x 50 draws, for a smoke test")
    a = ap.parse_args()
    run(a.task, a.ntasks, a.out, a.quick)
