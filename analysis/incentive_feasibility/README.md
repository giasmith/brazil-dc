# Incentive–feasibility framework (national, H3 grid)

Where do locations that look attractive for data centers (energy, grid, connectivity, flat developable land) stop
being suitable once basin water limits, Indigenous and quilombola territories, conservation units and biome rules are
imposed? Three scripts and one command.

## Run it on Rivanna

```bash
cd ~/brazil-dc && git pull                      # branch hpc-agu-validation
bash hpc/setup_env.sh                           # once (conda env with h3 + pyarrow)
bash hpc/run_framework.sh <allocation> quick    # smoke test, ~5 min in the queue
bash hpc/run_framework.sh <allocation>          # full sweep: 50-task array + summary job
cat /scratch/$USER/brazil-agu/runs/framework_<jobid>/REPORT.md
```

That is all. The national cell table (`cells_r6.parquet`) is already built and committed, so nothing needs the network,
Earth Engine or the large GeoPackages.

## The three scripts

| Script | What it does | Where it runs |
|---|---|---|
| `build_cells.py` | One row per H3 cell in Brazil: 5 technical factors, water, rights and ecology attributes, facility counts | Done here for res 6 (committed). Run `--res 7` on the HPC if you want the finer grid |
| `run_sweep.py` | Scores every combination of constraint settings under 1,001 weight vectors; blocked cross-validation. **All settings are at the top of the file** | Slurm array (one task = a slice of the configs) |
| `summarize.py` | Tables, `REPORT.md`, and a robustness map of the baseline config | One job after the array |

`inputs/make_inputs.py` documents where every input came from (run once on 2026-12-03; you don't need to run it).
`python -m pytest -q test_framework.py` checks the metric functions.

## What the sweep varies (edit `GRID` in `run_sweep.py`)

| Setting | Values | Basis |
|---|---|---|
| Water exclusion | none; basins with ≥ 50 % or ≥ 25 % of their river network Critical/Intermittent (ANA, 2020) | Only "demand > available low flow" has a physical and regulatory meaning |
| Territory legal tier | 1 homologated + titled quilombola; 2 + declared/delimited/interdicted + all quilombola stages | Lei 15.190/2025 (FUNAI), Portaria 60/2015. A tier 3 (+ lands "em estudo") would equal tier 2 with this data |
| Territory buffer | 0, 8, 10 km | Portaria 60/2015 point projects (8 km; 10 km in the Legal Amazon), by analogy |
| Conservation-unit buffer | 0, 2, 3 km | CONAMA 428/2010 transitional distances, by analogy |
| APA | ignore, exclude | APAs have no buffer zone under SNUC |
| ReData nudge | 0, +30 % on technical attractiveness in N/NE/CO | ≈ Georgia's 30 % "but-for" share; a scenario, not an estimate |

3 × 2 × 3 × 3 × 2 × 2 = 216 configs, each under equal weights plus 1,000 Dirichlet weight draws over the five factors.
Fixed (also at the top of `run_sweep.py`): graded water penalty 0.5 × basin share ≥ 30 % of Q95 (2040 climate),
drought penalty 0.25 × rainfall CV (rescaled), ecology penalty 0.5 × native-vegetation share, and exclusion of cells
≥ 80 % native vegetation in the Amazon and Pantanal.

## Outputs (in the run folder)

- `REPORT.md`: headline numbers for the baseline config, the CV results, the ReData-nudge effect, and every setting's
  effect pooled over the others.
- `summary_by_setting.csv`: the sensitivity table, one row per setting value.
- `summary_by_config.csv`, `cv_by_config.csv`: per config.
- `baseline_robust_top_decile.png`: share of weight draws in which each cell stays in the constrained top decile
  (grey = excluded, red = data centers), EPSG:5880 with a north arrow and scale bar.

## Provisional choices: Gia to confirm

These are defaults chosen to get a first national run, not settled method:
- factor definitions (50 km renewable radius; 50 km and 100 km decay lengths for grid and connectivity; slope ≤ 5°);
- the graded-penalty strengths (0.5, 0.25, 0.5) and the 80 % native-vegetation rule for the Amazon and Pantanal;
- basin-level (UGRH) water rather than reach level: the reach-level ANA file is 3.9 GB and would need a separate HPC
  job (see `CLAUDE.md`);
- the baseline config (`BASELINE` in `run_sweep.py`): water ≥ 50 %, tier 2, 8 km, 3 km, APA ignored, no nudge;
- CV blocks = H3 resolution-2 cells (~87,000 km²).

Data limits to state: distances are measured from cell centres; the conservation-unit file has no buffer-zone
polygons (so buffers are distances); the Indigenous-lands layer lists only 6 lands "em estudo" (they change no
distance), so lands under study such as TI Anacé are effectively missing: a known gap for the Caucaia case.
