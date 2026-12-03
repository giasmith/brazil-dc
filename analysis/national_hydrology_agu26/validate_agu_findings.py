"""Validate the AGU26 poster findings (GC33D-0415) by re-running the analysis from the committed inputs.

    python validate_agu_findings.py                          # fresh run into runs/validate_<timestamp>/
    python validate_agu_findings.py --run-dir /scratch/$USER/agu/v1
    python validate_agu_findings.py --inputs /scratch/$USER/agu/pull --run-dir ...   # after a re-pull (expect drift)
    python validate_agu_findings.py --skip-run --run-dir DIR  # only compare an existing run

What it checks, in order (FAIL makes the exit code 1; WARN and INFO do not):
  1. inputs      sha256 of each input against expected/inputs_sha256.json (WARN on change: a re-pull may legitimately differ)
  2. run         national_hydrology_figures.py --inputs IN --out RUN (never writes into this folder)
  3. numbers     RUN/headline_numbers.json against expected/headline_numbers.json (ints exact, floats to 1e-6)
  4. tables      RUN/dc_sites_hydrology.csv and ugrh_hydrology_trends.csv against expected/ (text exact, numbers rtol 1e-9)
  5. poster      the numbers hard-coded in agu26/poster/build_poster_hydro5.py against the fresh headline numbers,
                 rounded as printed (a mismatch means the poster text is out of date)
  6. method      independent checks on the raw inputs: ANA's bal_perc = 100 x dem_acm / disp_q95; reach classes
                 recomputed from bal_perc with ANA's thresholds; UGRH dsclasse = class with the largest share;
                 the ReData unit conversion; months in the trend window
  7. figures     pixel share that differs from the committed poster PNGs (INFO; text can shift by a pixel between
                 machines and matplotlib/font versions, so this is reported, not failed)
A markdown report is written to RUN/validation_report.md.
"""
from __future__ import annotations

import argparse
import ast
import datetime as dt
import hashlib
import json
import math
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
EXP = HERE / "expected"
POSTER = REPO / "agu26" / "poster" / "build_poster_hydro5.py"
INPUTS = ["dc_sites_basins.csv", "dc_sites_microbasin_raw.json", "ugrh_balance_gw.geojson", "states.geojson",
          "hydro_regions.geojson", "grace_tws_ugrh_monthly.csv", "gldas_clsm_gws_ugrh_monthly.csv",
          "gldas_gws_trend_2003_2024.tif", "grace_tws_trend_2003_2024.tif"]
FIGS = ["fig_nat_surface_map_ab.png", "fig_nat_groundwater_map_ab.png", "fig_nat_reach_vs_basin.png",
        "fig_nat_gw_timeseries.png", "fig_nat_redata_cap.png"]
ROWS: list[tuple[str, str, str]] = []          # (level, check, message)


def log(level, check, msg):
    ROWS.append((level, check, msg))
    print(f"[{level:4}] {check:8} {msg}")


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


# ------------------------------------------------------------------------------------------------ 1. inputs
def check_inputs(inp: Path, inventory: Path):
    exp = json.loads((EXP / "inputs_sha256.json").read_text())["sha256"]
    for f in INPUTS:
        p = inp / f
        if not p.exists():
            log("FAIL", "inputs", f"missing {p}")
        elif sha(p) != exp[f]:
            log("WARN", "inputs", f"{f} differs from the 2026-12-03 input (sha256); numbers may move")
        else:
            log("OK", "inputs", f"{f} unchanged")
    key = "../../map_explorer/data/brazilian_data_centers.csv"
    if inventory.exists():
        log("OK" if sha(inventory) == exp[key] else "WARN", "inputs", f"inventory {'unchanged' if sha(inventory) == exp[key] else 'differs'}: {inventory}")


# ------------------------------------------------------------------------------------------------ 3. numbers
def compare(a, b, path=""):
    """Yield (path, expected, got) for every leaf that differs."""
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                yield f"{path}/{k}", a.get(k, "<absent>"), b.get(k, "<absent>")
            else:
                yield from compare(a[k], b[k], f"{path}/{k}")
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            yield path, f"len {len(a)}", f"len {len(b)}"
        for i, (x, y) in enumerate(zip(a, b)):
            yield from compare(x, y, f"{path}[{i}]")
    elif isinstance(a, float) or isinstance(b, float):
        if not (isinstance(a, (int, float)) and isinstance(b, (int, float)) and math.isclose(a, b, rel_tol=0, abs_tol=1e-6)):
            yield path, a, b
    elif a != b:
        yield path, a, b


def check_numbers(run: Path):
    exp = json.loads((EXP / "headline_numbers.json").read_text())
    got = json.loads((run / "headline_numbers.json").read_text())
    diffs = list(compare(exp, got))
    for p, a, b in diffs:
        log("FAIL", "numbers", f"{p}: expected {a}, got {b}")
    if not diffs:
        log("OK", "numbers", "all headline numbers reproduce exactly")
    return got


# ------------------------------------------------------------------------------------------------ 4. tables
def check_table(run: Path, name: str, key: str):
    a, b = pd.read_csv(EXP / name), pd.read_csv(run / name)
    if list(a.columns) != list(b.columns) or len(a) != len(b):
        log("FAIL", "tables", f"{name}: shape/columns differ ({a.shape} vs {b.shape})")
        return
    a, b = a.set_index(key).sort_index(), b.set_index(key).sort_index()
    bad = []
    for c in a.columns:
        x, y = a[c], b[c].reindex(a.index)
        if pd.api.types.is_numeric_dtype(x) and pd.api.types.is_numeric_dtype(y):
            if not np.allclose(x.astype(float), y.astype(float), rtol=1e-9, atol=1e-12, equal_nan=True):
                bad.append(c)
        elif not (x.astype(object).where(x.notna(), "<NA>").astype(str) == y.astype(object).where(y.notna(), "<NA>").astype(str)).all():
            bad.append(c)
    log("FAIL" if bad else "OK", "tables", f"{name}: " + (f"columns differ: {bad}" if bad else f"{len(a)} rows identical"))


# ------------------------------------------------------------------------------------------------ 5. poster text
def poster_constants() -> dict:
    tree = ast.parse(POSTER.read_text(encoding="utf-8"))
    out = {}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            names = [t.id for t in node.targets if isinstance(t, ast.Name)]
            tuples = [t for t in node.targets if isinstance(t, ast.Tuple)]
            try:
                val = ast.literal_eval(node.value)
            except ValueError:
                continue
            for n in names:
                out[n] = val
            for t in tuples:
                for elt, v in zip(t.elts, val):
                    out[elt.id] = v
    return out


def check_poster(H: dict):
    if not POSTER.exists():
        log("WARN", "poster", f"{POSTER} not found; poster text not checked")
        return
    P = poster_constants()
    s, sf, g, rd = H["sites"], H["surface"], H["groundwater"], H["redata"]
    pairs = [("INV_ROWS", P["INV_ROWS"], H.get("inventory", {}).get("rows")), ("PLACED", P["PLACED"], s["placed"]),
             ("SITE_LEVEL", P["SITE_LEVEL"], s["facility_level"]), ("COVERED", P["COVERED"], s["covered"]),
             ("REACHES", P["REACHES"], s["distinct_reaches_2020"]), ("HIGHPLUS", P["HIGHPLUS"], sf["high_plus"]),
             ("WORSEN_2040MC", P["WORSEN_2040MC"], sf["worsen_2020_to_2040mc"]),
             ("LOW_BASIN", P["LOW_BASIN"], sf["basin_low_sites"]),
             ("LOW_BASIN_HIGHPLUS_2020", P["LOW_BASIN_HIGHPLUS_2020"], sf["basin_low_high_plus_2020"]),
             ("GWS_DECLINE_SHARE (3 dp)", P["GWS_DECLINE_SHARE"], round(g["pixel_decline_share"], 3)),
             ("GWS_MEDIAN (2 dp)", P["GWS_MEDIAN"], round(-g["pixel_median_mm_yr"], 2)),
             ("GWS_SIG_SITES", P["GWS_SIG_SITES"], g["sites_in_gws_sig_decline_basins"]),
             ("CAP_SITES", P["CAP_SITES"], rd["sites"]), ("CAP_MEDIAN_PCT (2 dp)", P["CAP_MEDIAN_PCT"], round(rd["median_cap_pct_q95"], 2)),
             ("CAP_NO_HEADROOM", P["CAP_NO_HEADROOM"], rd["no_headroom"]), ("CAP_OVER_Q95", P["CAP_OVER_Q95"], rd["cap_over_q95"]),
             ("CAP_LPS_100MW (2 dp)", P["CAP_LPS_100MW"], round(rd["cap_l_s_per_100mw"], 2)),
             ("'improve: none'", 0, sf["improve_2020_to_2040mc"]),
             ("'5 Ceara reaches'", {"CE": P["CAP_OVER_Q95"]}, rd["cap_over_q95_states"])]
    if "inventory" in H:
        pairs += [("'58 % in the Southeast'", 58, round(100 * H["inventory"]["southeast_share"])),
                  ("'122 of 235 rows publish none'", 122, H["inventory"]["rows_without_mw"])]
    pb = next(t for t in H["table1"] if t["basin"] == "Paranaíba")
    pairs.append(("'Brasilia (-12.4 +/- 4.3 mm/yr)'", (-12.4, 4.3), (pb["gws_trend_mm_yr"], pb["gws_2se"])))
    for name, want, got in pairs:
        log("OK" if want == got else "FAIL", "poster", f"{name}: poster {want}, analysis {got}")
    # Table 1 rows, as printed: sites, 'x of y', 'trend +/- 2SE' with * (decline beyond 2 SE) and dagger (below GRACE footprint)
    for row, t in zip(P["BASINS"][1:], H["table1"]):
        mark = ("*" if t["gws_sig_decline"] else "") + ("†" if t["below_grace_res"] else "")
        txt = f"{t['gws_trend_mm_yr']:.1f} ± {t['gws_2se']:.1f}".replace("-", "−") + (f" {mark}" if mark else "")
        printed = (row[1], row[2], row[3])
        computed = (str(t["sites"]), f"{t['high_plus_2040mc']} of {t['covered']}", txt)
        log("OK" if printed == computed else "FAIL", "poster", f"Table 1 {row[0]}: poster {printed}, analysis {computed}")


def check_robustness(inp: Path, run: Path):
    """Draft-7 numbers, checked against robustness_checks.py run on this validation's fresh tables (its spatial section
    reads the committed NEAR_MAX sensitivity table, which needs the network to redo)."""
    P = poster_constants()
    if "CLASS_HIGHER" not in P:
        return
    out = run / "robustness"
    r = subprocess.run([sys.executable, str(HERE / "robustness_checks.py"), "--inputs", str(inp), "--tables", str(run),
                        "--out", str(out)], capture_output=True, text=True)
    if r.returncode:
        log("FAIL", "poster", f"robustness_checks.py exited {r.returncode}: {r.stderr[-300:]}")
        return

    def same(label, want, got):
        log("OK" if want == got else "FAIL", "poster", f"{label}: poster {want}, analysis {got}")

    # Finding 1: own reach's ANA class vs the basin's typical class, 2020 (no 30 % cutoff; ANA's class bounds still apply)
    T = pd.read_csv(out / "threshold_sensitivity.csv")
    c = T[(T.rule == "reach class vs basin typical class") & (T.scenario.astype(str) == "2020")].iloc[0]
    hi, ranked, lo = int(c.sites), int(c.covered), int(c.basin_low_hits)   # higher, ranked, lower (see robustness_checks.py)
    same("Finding 1 '124 of 131 ... none below' (higher, ranked, lower)", (P["CLASS_HIGHER"], P["CLASS_RANKED"], P["CLASS_LOWER"]),
         (hi, ranked, lo))
    same("Finding 1 '(94.7 %)'", P["CLASS_PCT"], round(100 * hi / ranked, 1))
    # Finding 3: every significant basin holding sites stays significant in every check; their sites = GWS_SIG_SITES
    G = pd.read_csv(out / "groundwater_trend_robustness.csv")
    sig = G[G.gws_sig_decline & (G.sites > 0)]
    held = sig.groupby("cdugf").sig_decline.all()
    held_sites = int(sig.drop_duplicates("cdugf").set_index("cdugf").sites[held[held].index].sum())
    same("Finding 3 'in all 5 basins under every estimator and window' (basins held / basins, sites)",
         (P["GW_ROBUST_BASINS"], P["GW_ROBUST_BASINS"], P["GWS_SIG_SITES"]), (int(held.sum()), len(held), held_sites))
    # Figure 3 caption: aggregate share by tolerance, and sites whose reach cannot depend on it
    A = pd.read_csv(out / "spatial_assignment.csv")
    same("Figure 3 'tolerances of 0-2 km' (km, rounded)", P["NEAR_KM"], round(float(A.approx_km.max())))
    sh = A.share_pct_2020.round()
    same("Figure 3 '63-65 % at >= 30 %' (aggregate share range)", tuple(P["NEAR_SHARE_RANGE"]), (int(sh.min()), int(sh.max())))
    same("Figure 3 '148 sites keep their reach' (inside a catchment)", P["INSIDE_SITES"], int(A.inside_catchment.iloc[0]))
    same("spatial_assignment: inside + by distance = covered at every tolerance", True, bool((A.check_covered == A.covered).all()))
    # Limits: covered sites on unverified ('as recorded') coordinates
    S = pd.read_csv(run / "dc_sites_hydrology.csv")
    cov = S[S.site_level & (S.reach_2020 != "Not covered")]
    same("Limits '29 of 149 rest on unverified coordinates'", (P["UNVERIFIED_COVERED"], P["COVERED"]),
         (int(cov.placement.str.startswith("as recorded").sum()), len(cov)))
    # Methods 2: reservoir reaches where ANA's supply is not Q95 alone (NT 75/2020)
    mb = json.loads((inp / "dc_sites_microbasin_raw.json").read_text())
    res = {rec["cotrecho"] for site in mb.values() for rec in site.values()
           if rec and rec.get("nmres") and rec["disp_q95"] and rec["bal_perc"] is not None
           and abs(100 * rec["dem_acm"] / rec["disp_q95"] - rec["bal_perc"]) > 1e-3 * max(abs(rec["bal_perc"]), 1e-9)}
    same("Methods 2 'On 4 reservoir reaches supply includes regulation'", P["RES_REACHES"], len(res))


# ------------------------------------------------------------------------------------------------ 6. method checks
CLS = ["Low", "Medium", "High", "Very high", "Critical"]


def ana_class(q95, bal):
    if q95 is None or bal is None:
        return None
    if q95 == 0:
        return "Intermittent"
    for lim, c in ((5, "Low"), (30, "Medium"), (70, "High")):
        if bal < lim:
            return c
    return "Very high" if bal <= 100 else "Critical"


def check_method(inp: Path, run: Path, H: dict):
    mb = json.loads((inp / "dc_sites_microbasin_raw.json").read_text())
    # ANA's bal_perc should be 100 x dem_acm / disp_q95. On 2026-12-03 it was, to < 1e-3, except on 4 reaches that
    # carry a reservoir (nmres: PCH Edgard de Souza, UHE Paranoa x2, UHE Luis Eduardo Magalhaes): 7 sites, 21 site-scenarios.
    # The poster uses bal_perc as ANA publishes it; with dem/Q95 the 4 Lake Paranoa (DF) sites would be Low, not Medium.
    n, off = 0, []
    for sid, site in mb.items():
        for s, rec in site.items():
            if rec and rec["disp_q95"] and rec["disp_q95"] > 0 and rec["bal_perc"] is not None:
                n += 1
                calc = 100 * rec["dem_acm"] / rec["disp_q95"]
                if abs(calc - rec["bal_perc"]) > 1e-3 * max(abs(rec["bal_perc"]), 1e-9):
                    off.append((sid, s, rec["cotrecho"], rec.get("nmres") or ""))
    res = {r[3] for r in off}
    all_res = all(r[3] for r in off)
    log("OK" if not off else "WARN" if all_res and len(off) <= 21 else "FAIL", "method",
        f"ANA bal_perc = 100*dem_acm/disp_q95 in {n - len(off)} of {n} site-scenarios; the {len(off)} others "
        f"({len({r[0] for r in off})} sites, {len({r[2] for r in off})} reaches) sit on reservoir reaches: {sorted(res)}")
    S = pd.read_csv(run / "dc_sites_hydrology.csv")
    near = H.get("near_max_deg", 0.005)
    bad = 0
    for _, r in S[S.site_level].iterrows():
        for s in ("2020", "2040", "2040mc"):
            rec = (mb.get(r.inventory_id) or {}).get(s)
            want = "Not covered" if rec is None or rec.get("nearest_deg", 0) > near else ana_class(rec["disp_q95"], rec["bal_perc"])
            bad += want != r[f"reach_{s}"]
    log("OK" if bad == 0 else "FAIL", "method", f"reach classes recomputed independently from bal_perc: {bad} mismatches")
    U = json.loads((inp / "ugrh_balance_gw.geojson").read_text())["features"]
    keys = {"baixo": "baixo", "moderado": "moderado", "alto": "alto", "muito_alto": "muito alto", "critico": "crítico", "intermitente": "intermitente"}
    n_bad = n = 0
    for ft in U:
        bal = ft["properties"]["balance"]
        bal = json.loads(bal) if isinstance(bal, str) else bal
        for s, b in bal.items():
            shares = {k: (b.get(k) or 0) for k in keys}
            top = max(shares, key=shares.get)
            n += 1
            n_bad += keys[top].lower() != str(b["dsclasse"]).strip().lower()
    log("OK" if n_bad == 0 else "WARN", "method", f"UGRH dsclasse = class with the largest share: {n - n_bad} of {n} basin-scenarios")
    cap = 100 * 1000 * 0.05 / 1000 / 3600 * 1000           # 100 MW -> L/s
    log("OK" if abs(cap - 1.3889) < 1e-3 else "FAIL", "method", f"ReData cap at 0.05 L/kWh: {cap:.3f} L/s per 100 MW")
    m = H["groundwater"]["months_in_trend_window"]
    log("OK" if m == {"grace": [229], "gldas": [260]} else "WARN", "method",
        f"months in the 2003-02..2024-09 trend window per basin: GRACE {m['grace']}, GLDAS {m['gldas']}")


# ------------------------------------------------------------------------------------------------ 7. figures
def check_figures(run: Path):
    try:
        from PIL import Image
    except ImportError:
        log("INFO", "figures", "Pillow missing; figures not compared")
        return
    for f in FIGS:
        a, b = HERE / f, run / f
        if not b.exists():
            log("FAIL", "figures", f"{f} not written")
            continue
        x, y = np.asarray(Image.open(a).convert("RGB")).astype(int), np.asarray(Image.open(b).convert("RGB")).astype(int)
        if x.shape != y.shape:
            log("WARN", "figures", f"{f}: size {y.shape[1]}x{y.shape[0]} vs poster {x.shape[1]}x{x.shape[0]}")
            continue
        share = float((np.abs(x - y).sum(2) > 0).mean())
        log("INFO" if share < 0.02 else "WARN", "figures", f"{f}: {share:.2%} of pixels differ from the poster PNG")


def main():
    ap = argparse.ArgumentParser(description="Validate the AGU26 poster findings")
    ap.add_argument("--inputs", type=Path, default=HERE)
    ap.add_argument("--run-dir", type=Path, default=REPO / "runs" / f"validate_{dt.datetime.now():%Y%m%d_%H%M%S}")
    ap.add_argument("--inventory", type=Path, default=REPO / "map_explorer" / "data" / "brazilian_data_centers.csv")
    ap.add_argument("--skip-run", action="store_true", help="compare an existing --run-dir without re-running")
    a = ap.parse_args()
    run, inp = a.run_dir.resolve(), a.inputs.resolve()
    if run == HERE:
        sys.exit("--run-dir must not be the analysis folder: the committed outputs live there")
    run.mkdir(parents=True, exist_ok=True)
    print(f"inputs {inp}\nrun    {run}")
    check_inputs(inp, a.inventory)
    if not a.skip_run:
        cmd = [sys.executable, str(HERE / "national_hydrology_figures.py"), "--inputs", str(inp), "--out", str(run),
               "--inventory", str(a.inventory)]
        env = dict(os.environ, PROJ_NETWORK="OFF")  # committed values were made with PROJ's network off (see VERSIONS_RECORDED.md)
        r = subprocess.run(cmd, capture_output=True, text=True, env=env)
        (run / "figures_stdout.txt").write_text(r.stdout + "\n--- stderr ---\n" + r.stderr)
        if r.returncode:
            log("FAIL", "run", f"national_hydrology_figures.py exited {r.returncode}; see figures_stdout.txt")
            print(r.stderr[-3000:])
            return finish(run)
        log("OK", "run", "national_hydrology_figures.py completed")
    H = check_numbers(run)
    check_table(run, "dc_sites_hydrology.csv", "inventory_id")
    check_table(run, "ugrh_hydrology_trends.csv", "cdugf")
    check_poster(H)
    check_robustness(inp, run)
    check_method(inp, run, H)
    check_figures(run)
    return finish(run)


def finish(run: Path) -> int:
    n = {k: sum(1 for r in ROWS if r[0] == k) for k in ("OK", "INFO", "WARN", "FAIL")}
    lines = [f"# AGU26 validation report ({dt.datetime.now():%Y-%m-%d %H:%M})", "",
             f"Python {sys.version.split()[0]}, numpy {np.__version__}, pandas {pd.__version__}", "",
             f"**{n['FAIL']} FAIL, {n['WARN']} WARN, {n['OK']} OK, {n['INFO']} INFO**", "",
             "| level | check | result |", "|---|---|---|"]
    lines += [f"| {lv} | {c} | {m.replace('|', '/')} |" for lv, c, m in ROWS]
    (run / "validation_report.md").write_text("\n".join(lines) + "\n")
    print(f"\n{n}  ->  {run / 'validation_report.md'}")
    return 1 if n["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main())
