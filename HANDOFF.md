# HANDOFF: continuing the AGU26 hydrology work on UVA Rivanna

Written 2026-12-03 by the Claude session that built the analysis and the poster with Gia. You have no access to that
conversation; everything you need is in this repo. Read `CLAUDE.md` first (science, methods, rules), then this file.

## 1. The task in one paragraph

Gia presents poster **GC33D-0415** at AGU26 on **Wed 9 Dec 2026**, and prints it at UVA after Friday 4 Dec. Her
immediate objective is to **validate the existing AGU findings before 6 December 2026**, not to start a new study. The
analysis asks whether Brazil's data centers draw on river reaches more stressed than their basins suggest, how that
changes by 2040, whether groundwater is declining beneath them, and how ReData's water cap compares with low flow.
Every number on the poster is reproduced by one script from committed inputs, and a validator checks them all.

## 2. State on 2026-12-03 (what is done)

- Inputs pulled (QGIS on Gia's Mac + Earth Engine project `studied-union-325415`) and committed.
- `national_hydrology_figures.py` makes both tables, all five poster figures and `headline_numbers.json` in ~10 s.
- `validate_agu_findings.py` was run in a clean Linux container from this branch's files:
  **0 FAIL, 1 WARN, 46 OK** (`analysis/national_hydrology_agu26/validation/2026-12-03_container_validation_report.md`).
  - Every headline number and both CSV tables reproduce exactly; all 22 poster-text numbers and 6 Table 1 rows match.
  - The WARN is real and known: ANA's `bal_perc` ≠ 100·dem_acm/disp_q95 on 4 reservoir reaches (7 sites). It moves no
    "≥ 30 % of Q95" count; see CLAUDE.md, "Known limitations".
  - Re-drawn figures differ from the poster PNGs in 0.3–0.6 % of pixels (text placed a pixel differently); same content.
- NEAR_MAX sensitivity (0 to 0.02°) run: `validation/2026-12-03_near_max_sensitivity.csv`. The share of covered sites
  at ≥ 30 % of Q95 stays 63–65 %.
- Poster draft 5 rebuilt from the branch: same text as the committed .pptx; 33/33 kit tests pass.
- Re-pull check in QGIS on the Mac from the pushed branch (`validation/2026-12-03_mac_qgis_repull_check.md`):
  steps `sites` and `export` byte-identical; ANA catchment values at all 164 sites identical; GRACE series identical
  (15,232 rows); GLDAS identical for the 24 months re-pulled. The check found and fixed a GDAL 3.13 bug (chained
  `ogr.Open(...).GetLayerByName(...)` returns a dead layer) that was already in the Mac copy of the script.

## 3. What to do next, in order (validation before 6 Dec)

1. **Reproduce on Rivanna** (30 min): set up (README § AGU26), then `sbatch -A <alloc> hpc/slurm/validate_agu.slurm`.
   Expect 0 FAIL / 1 WARN. If anything FAILs, read `<run>/validation_report.md`; a FAIL in `numbers` or `tables`
   with unchanged inputs means a software difference: record versions (`environment/VERSIONS_RECORDED.md`) and diff.
2. **NEAR_MAX sensitivity on Rivanna** (`hpc/slurm/near_max_sensitivity.slurm` + `hpc/summarize_sensitivity.py`) and
   compare with the committed CSV.
3. **Independent re-pull of the catchment balance** (`hpc/slurm/repull_microbasins.slurm`): already identical on
   the Mac on 2026-12-03; repeat on Rivanna only if time allows. Test outbound HTTPS from a compute node first.
4. **Optional: independent Earth Engine re-pull** (`hpc/slurm/repull_earth_engine.slurm`), only if Gia authenticates
   Earth Engine on Rivanna herself. Then run the validator with `--inputs <re-pull folder>` (expect input WARNs; any
   number that moves is a finding to report, not to "fix").
5. **Spot-check by hand** the handful of numbers a reviewer would ask about: the 12 Ceará-coast sites (all Critical,
   Q95 = 5e-5 m³/s), the 7 reservoir-reach sites, the Paranaíba trend (−12.4 ± 4.3 mm/yr), the 17 no-headroom ReData
   sites, and the 4 unplaced inventory rows.
6. **Report to Gia**: a short table of poster value vs reproduced value vs sensitivity range, plus anything that
   looks like an edge case or a logical error (she asked for those to be flagged explicitly).

Do **not** change the poster numbers, thresholds or method without Gia's decision. If a check suggests a change,
write it up with the evidence and let her choose.

## 4. Things a new session tends to get wrong here

- `national_hydrology_figures.py` with no `--out` writes into the analysis folder (that was the Mac workflow).
  Always give `--out` on Rivanna; never commit a run's outputs over the committed ones.
- `reach_*` classes are **recomputed** from `bal_perc`; do not use ANA's `classe` field (its 2040 labels are wrong at
  18 sites). `ana_intermittent_*` only records what ANA's label said.
- City-only rows (`site_level == False`, 67) are excluded from every reach-level number; Not covered (15) are excluded
  from the denominators (149 = 164 − 15).
- "High or worse" means ≥ 30 % of Q95 (High + Very high + Critical), not "High" alone.
- The 47 "sites in basins with significant decline" counts **all placed sites** (city-only included) in those 17
  basins; the 149 denominator applies only to reach-level numbers.
- Table 1's "Sites" column counts all placed sites in the basin; its "x of y" counts covered sites only.
- `gws_se_adj` in `ugrh_hydrology_trends.csv` is **1 SE**; the poster prints **± 2 SE**.
- GLDAS-2.2 DA assimilates GRACE, so GRACE–GLDAS agreement (r = 0.674) is not independent confirmation.
- `headline_numbers.json` → `redata.median_cap_pct_q95` is 0.078; the poster prints 0.08 (2 dp).
- `pull_national_hydrology_qgis.py` keeps its name for continuity with the Mac, but needs only GDAL + earthengine-api.
  Run with no `__file__` (exec in QGIS), it behaves exactly as on 2026-12-03.
- In the exec globals, `"STEPS": []` is falsy and runs **all** steps (original behaviour). Name the steps.
- Keep GDAL datasets referenced (`ds = ogr.Open(p); lyr = ds.GetLayerByName(n)`); a chained call gives a dead
  layer under GDAL 3.13.
- pandas 3 uses a string dtype where `NaN != NaN` after `astype(str)`; compare text columns with explicit `<NA>`.

## 5. Earth Engine on Rivanna (only for step 3.4)

- Install with `environment/agu-pull.yml`. Authenticate **once, interactively, by Gia** on a login node:
  `earthengine authenticate --auth_mode=notebook` (prints a URL; paste back the code). Credentials land in
  `~/.config/earthengine/credentials` in her home directory. Never copy them into the repo, a job script or output.
- The scripts call `ee.Initialize(project=EE_PROJECT)` with `EE_PROJECT=studied-union-325415`.
- Earth Engine computes server-side and limits concurrent aggregations per user: more cores do not help, and the
  GLDAS step must stay at 6 months per request (larger failed with HTTP 429 on 2026-12-03).

## 6. Parallelisation: what benefits and what does not

| Computation | Cost | Parallel? |
|---|---|---|
| `national_hydrology_figures.py` (classes, 64 trend fits, 5 figures) | ~10 s, 1 core, < 2 GB | no need; run sensitivity values as a Slurm **array** (one value per task) |
| `validate_agu_findings.py` | ~15 s | no |
| Microbasin lookups (164 sites × 3 scenarios) | I/O-bound HTTP range reads; ~minutes per batch remotely, fast on a local copy | serial on purpose (load on ANA's server); a local copy on scratch is the speed-up |
| Earth Engine pulls | server-side, rate-limited | no (one job, long walltime) |
| Bootstrap / alternative-window trend checks (if Gia wants them) | 64 basins × N resamples | yes: array over basins or resamples |
| Poster build and tests | seconds | no |

UVA modules: `module load miniforge` (conda; create envs with `-p` under `/scratch/$USER/envs`). Nothing else is
needed; GDAL, PROJ and GEOS come from conda-forge in the environment, so do not mix in the `gdal`/`proj` system
modules. Partitions: `standard` for batch, `interactive` for a shell (`ijob` or `srun --pty`); there is no default
partition, and every job needs `-A <allocation>`. Scratch is purged after inactivity: copy reports worth keeping into
`analysis/national_hydrology_agu26/validation/` and commit them.

## 7. Repo map for this work (branch `hpc-agu-validation`)

```
CLAUDE.md  HANDOFF.md  DATA_MANIFEST.md  FINDINGS_PROVENANCE.md  README.md (AGU section at the top)
analysis/national_hydrology_agu26/
    pull_national_hydrology_qgis.py      inputs (steps sites, microbasins, grace, gldas, rasters, export)
    national_hydrology_figures.py        classes, trends, tables, figures 1-5, headline_numbers.json
    validate_agu_findings.py             the validator
    *.csv *.json *.geojson *.tif         committed inputs and outputs; fig_nat_*.png = poster figures
    expected/                            frozen numbers, tables and checksums the validator compares against
    validation/                          validation reports and sensitivity tables worth keeping
agu26/poster/                            build_poster_hydro5.py (+ build_template.py, build_poster_draft.py helpers),
                                         poster_tools.py, poster_preflight.py, test_poster_kit.py, assets/, figs/,
                                         GC33D-0415_poster_draft5_44x36.pptx and preview PDF
agu26/reference/                         ANA dictionary, water-layer manifest
scripts/pull_brazil_water.py             QGIS-only; builds clean_data/water/brazil_water.gpkg
scripts/update_dc_inventory_2026_12.py   inventory 119 -> 235 rows (+ scripts/gpkg_read.py)
map_explorer/data/                       inventory files (see DATA_MANIFEST §2)
environment/  hpc/                       envs, versions, Slurm scripts, config template
```

`build_poster_draft.py` is the superseded draft-1 builder (Ceará screen); it is kept because draft 5 imports its layout
helpers (`caption`, `figure`, `numbered`, `table_auto`).

## 8. Known loose ends outside the validation

- Four `main` scripts still hold Mac paths (`load_lulc_water_layers.py`, `fetch_drive_exports.py`,
  `ingest_sentinel_drive_exports.py`, `run_scn_phase3_policy.py`); they belong to the Ceará pipeline, not to the AGU
  analysis, and were left untouched.
- The root `README.md` here is `main`'s (dated 2026-09-21) with the AGU section added on top; Gia's Mac has a later
  README (2 Nov) that was not merged into this branch.
- `map_explorer/data.js` was not rebuilt for the 235-row inventory; the live explorer (and the poster's QR) still show
  the 17 Sep build.
- Gia's Mac copies of `dc_sites_hydrology.csv` and `ugrh_hydrology_trends.csv` are the earlier 28- and 14-column
  versions (identical values in shared columns; see FINDINGS_PROVENANCE.md).
- To rerun the inventory update: make a scratch root whose `map_explorer/data/brazilian_data_centers.csv` is the
  119-row file in `inventory_updates/`, copy `brazil_territorial_layers.gpkg` into its `clean_data/`, put
  `peeringdb_br_classified_2026-12-02.csv` into a work folder as `pdb_br_classified.csv`, then
  `python scripts/update_dc_inventory_2026_12.py <root> <work> <out>` and diff `<out>` with the committed files.

## 9. Tonight's plan (2026-12-03, Gia): AGU check first, then the framework sweep

1. `sbatch -A <alloc> hpc/slurm/validate_agu.slurm` → expect 0 FAIL, 1 WARN (section 3).
2. `bash hpc/run_framework.sh <alloc> quick` → a 2-config smoke test of the incentive-feasibility framework; read its
   `REPORT.md`.
3. `bash hpc/run_framework.sh <alloc>` → the full sweep (50 array tasks + summary). Read `REPORT.md`, look at
   `baseline_robust_top_decile.png`, and report to Gia: share of attractive land removed by water and by rights rules,
   Spearman/Jaccard T vs R, held-out CV metrics T vs R, the ReData-nudge effect on sensitive land, and which settings
   move the results most (`summary_by_setting.csv`).
4. Optional, if the sweep is done early: `python analysis/incentive_feasibility/build_cells.py --res 7` as a batch job
   (about 1.6 million cells), then set `RES = 7` in `run_sweep.py` and re-run as a grain check.
The framework's settings are provisional (folder README, "Provisional choices"); report results as a first pass.

## 10. Troubleshooting on Rivanna (added 2026-12-03, after the first runs)

- **Validator FAILs only on `area_km2` (~1e-5 relative), every headline number fine:** conda's PROJ activation set
  `PROJ_NETWORK=ON` (no `proj-data`), which changes the SAD69 datum shift for basin areas. The Slurm scripts and the
  validator now set `PROJ_NETWORK=OFF`, which reproduces the committed areas exactly (Rivanna job 23866269 diagnosis).
  Interactive runs: `export PROJ_NETWORK=OFF` after `source activate`.
- **A job fails in seconds right after `source activate`:** the scripts used `set -u`, which conda's activation scripts
  trip. Fixed in commit "Slurm fixes" (all scripts now `set -eo pipefail`). `git pull` and resubmit.
- **`ModuleNotFoundError: h3` or `pyarrow`:** the env predates the framework. `bash hpc/setup_env.sh` adds them to an
  existing env: pyarrow from conda-forge with `mamba`, h3 with pip.
- **`ImportError: ... GLIBCXX_3.4.29 not found` when numpy is imported (job 23867704):** pyarrow came from **pip**. Its
  wheel loads the system `/lib64/libstdc++.so.6` (GLIBCXX ≤ 3.4.25), and conda's numpy then fails whenever pyarrow is
  imported first (numpy first hides it). Commit 805050b's setup line caused this; fixed since. Repair:
  `source activate $AGU_ENV && python -m pip uninstall -y pyarrow && bash hpc/setup_env.sh`, check with
  `python -c "import pyarrow, numpy, h3"`, then re-run `validate_agu.slurm` (expect 0 FAIL / 1 WARN / 5 INFO; the container
  gave exactly that with pandas 3.0.5 + pyarrow 26, so pandas 3's pyarrow-backed strings do not move any number).
  Don't use `conda install` on a login node: its solve was killed by the 6 GiB per-user cap. If `mamba` is killed too,
  run the same command in an interactive job with more memory (`ijob -A <alloc> -p interactive -c 4 --mem=16G`),
  provided the compute node can reach conda-forge (untested). Not recommended: `LD_LIBRARY_PATH=$CONDA_PREFIX/lib`
  also works but puts conda's libraries in front of every system program in the job.
- **`setup_env.sh` reports `No module named 'pyarrow'` although mamba installed it, and pip puts h3 under
  `~/.local/lib/python3.14/`:** the script was run from a shell where `$AGU_ENV` was already active, so after
  `module load miniforge` plain `python` was the base Python 3.14 (Rivanna, 2026-12-03). Fixed: the script now calls
  `$AGU_ENV/bin/python` by path, and every Slurm script puts `$AGU_ENV/bin` first on PATH after activating (sbatch
  passes the caller's environment to the job). The stray copy is harmless but worth removing, from a fresh shell:
  `module load miniforge && python -m pip uninstall -y h3` (that is the base Python's user copy, not the env's).
- **Framework `REPORT.md` shows `ReData nudge ... = +nan`, and `summary_by_setting.csv` has no
  `water_exclude_critical = None` row (quick test 23868425):** a pandas 3 change. `.astype(str)` now leaves NaN as
  missing, and `groupby`/`pivot_table` dropped those rows silently. Fixed in `summarize.py` (`as_label`). The sweep
  outputs are unaffected; only the summary needs re-running:
  `sbatch -A <alloc> --export=ALL,SWEEP_DIR=$AGU_RUNS/framework_<sweep job id> hpc/slurm/framework_summary.slurm`.
- **`git push` from Rivanna: `could not read Username`:** Rivanna has no GitHub credentials, and Claude Code's `!` shell
  cannot answer a password prompt. Push from an ordinary SSH terminal (not inside Claude): `git -c push.negotiate=true
  push`, user name `giasmith`, password = a fine-grained personal access token limited to this repo (Contents: write).
  Never paste the token into a Claude chat.
- **Framework summary job stuck in `PD (DependencyNeverSatisfied)`:** a sweep task failed. `scancel <summary id>`,
  read `$BRAZIL_SCRATCH/logs/ifg-sweep-<job>_<task>.out`, fix, and run `bash hpc/run_framework.sh <alloc> quick` again.
- The framework jobs are now ordinary bash job scripts (`hpc/slurm/framework_sweep.slurm`, `framework_summary.slurm`),
  not `sbatch --wrap` one-liners (which run under /bin/sh, where `module` and `source activate` are unreliable).
- Reservoir-reach WARN: explained by ANA's NT 75/2020 (CLAUDE.md, outstanding question 1). No STORM run needed.
- Save a clean validation report (0 FAIL) as `analysis/national_hydrology_agu26/validation/2026-12-03_rivanna_<jobid>_report.md`
  and commit it; a report from a run that died early is not worth keeping. `git pull` before committing.


## 11. Roles and experiments for Rivanna (added 2026-12-03 evening, scientific lead)

Roles (Gia, 2026-12-03): the **scientific lead** (Claude on Gia's desktop) owns methodology, literature, legal and policy
verification, Earth Engine data, manuscripts and the AGU poster, on this branch (`hpc-agu-validation`). The **Rivanna
instance** implements and runs approved experiments on `rivanna-experiments`. Neither modifies the other's branch or
`main`. Nothing is pushed without Gia's approval; Rivanna has no GitHub credentials, so Gia pushes from a normal SSH
terminal.

What Rivanna does next, in order:
1. **Preserve the baseline of record** (no compute): copy `/scratch/nqj5zk/brazil-agu/runs/framework_23868529/` (the
   50 sweep CSVs, `configs.csv`, `summary_by_config.csv`, `summary_by_setting.csv`, `cv_by_config.csv`,
   `baseline_cells.parquet`, `baseline_robust_top_decile.png`, `REPORT.md`, the Slurm logs of 23868529 and 23868530) to
   persistent storage, record SHA-256 of every file, and commit the small files to `rivanna-experiments` under
   `results/framework_23868529/`. Never overwrite them.
2. Read `experiments/specifications/` (README first). Implement **E01** (main sweep without the +30 % nudge) and **E02**
   (cross-validation correction) together; run the validation tests in E02 §7 on a login node only if they take
   seconds, otherwise as a short Slurm job.
3. Show Gia the implementation diff and the SU estimate (`rivanna-su-estimator`, expected and maximum) for E01+E02, and
   wait for explicit approval before `sbatch`.
4. After E02's results pass validation and Gia approves: **E03** (internet-exchange and substation ablations), same
   procedure.
5. For each finished experiment: results tables, figures, diagnostics, configuration and seeds, git commit and input
   SHA-256, Slurm job IDs and actual SU, a short results report, limits and open issues; before vs after for anything
   that replaces a baseline number.

Known problems the specs fix (found in the lead's audit, 2026-12-03; code by the lead): R's weight selection
degenerates to draw 0 when most training facilities are excluded (`run_sweep.py` line 165); 8 of 32 folds have a
training facility within 50 km of a test facility; 164 facilities in 92 cells are counted as independent; the +30 %
nudge is not statutory. Not yet specified (needs the lead's legal and data work first): the legal-category re-run
(prohibition / consultation / licensing trigger / precaution / unassessed; includes the Portaria 60 regional split,
10 km in the Legal Amazon and 8 km elsewhere, which `run_sweep.py` lines 57 and 115–116 apply nationwide as strictness
levels), the unassessed share, weight-draw convergence, and the statutory region table for E01's supplement.
