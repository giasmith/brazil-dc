# CLAUDE.md: Brazil data centers and water (AGU26 poster GC33D-0415), branch `hpc-agu-validation`

Read this first, then `HANDOFF.md` (what to do next), `FINDINGS_PROVENANCE.md` (number → script),
`DATA_MANIFEST.md` (data) and `README.md` § "AGU26 hydrology on UVA Rivanna" (commands).

This branch carries the complete AGU26 hydrology analysis so that a new session can **validate the existing findings
before 6 December 2026**. It is **not** a new study. `main` holds the earlier Ceará siting pipeline and the map explorer;
nothing on `main` was changed.

## Working rules for Claude in this repo

1. **Validate, don't redesign.** Keep every method choice below unless Gia decides otherwise. Sensitivity runs and
   independent re-pulls are welcome *as checks*; report them beside the poster value, never in its place.
2. **No method changes to suit HPC.** Paths, CLI options and Slurm wrappers are fine; thresholds, data versions and
   formulas are not.
3. **Never overwrite committed outputs.** Write runs to `$AGU_RUNS` (scratch) or `runs/` (git-ignored).
   `national_hydrology_figures.py` with no `--out` writes into the analysis folder, as it did on the Mac: always pass
   `--out` on Rivanna. `validate_agu_findings.py` refuses to write there.
4. **No secrets in git.** Earth Engine credentials stay in `~/.config/earthengine/`. The project id
   `studied-union-325415` is not a secret. The repo is **public**: commit nothing restricted, nothing from `/papers`,
   `/gov_docs`, `/CoLab_budget`, and no large raw data (`clean_data/`, `data/` are git-ignored on purpose).
5. **Every number has a source.** A number that appears on the poster must come from a run, with the script and file
   named. `validate_agu_findings.py` checks the poster's hard-coded numbers against a fresh run.
6. **Figure standards** (Gia): every map panel has a north arrow (true north) and a scale bar, in a projected CRS
   (SIRGAS 2000 / Brazil Polyconic, EPSG:5880, for national maps); poster text ≥ 24 pt at print size; figures drawn at
   their printed width (10.1 in maps, 9.9 in side-column figures) at 400 ppi.
7. **Gia's working style:** she asked for help catching *edge cases, syntax errors and logical errors*. Say so plainly
   when you find one, with the row, file and line, rather than fixing silently.
8. Commit only on a branch; `main` is preserved. Use `git -c push.negotiate=true push` if a push stalls.

## Research questions

- **RQ1 (surface water, local vs basin):** do Brazil's data centers draw on river reaches that are more stressed than
  their basin's typical reach? Basin statistics (ANA's 64 water-management basins, UGRH) may hide local stress.
- **RQ2 (change to 2040):** how does reach-level stress change under ANA's 2040 demand scenario and its 2040
  climate-change scenario (`2040mc`)?
- **RQ3 (groundwater):** is groundwater storage declining beneath the basins that hold data centers (2003–2024)?
- **RQ4 (policy):** how large is the water cap in Brazil's ReData law (Lei nº 15.504, 2026: WUE ≤ 0.05 L/kWh, measured
  annually) next to each reach's low flow, and where is there no headroom at all?

Poster: *Mapping the Water and Territorial Feasibility of Data-Center Expansion in Brazil*, AGU26 GC33D-0415,
Wed 9 Dec 2026, 14:15–17:45 PST, board 0415. Authors: Gia Smith¹, Kathryn A. Geoffroy², J. Reia¹, Peter A. Beling¹,
Venkataraman Lakshmi³ (¹UVA School of Data Science, ²Duke Civil & Environmental Engineering, ³Johns Hopkins Whiting
School of Engineering).

## Pipeline (execution order)

| # | Step | Script | Runs where | Output |
|---|---|---|---|---|
| 0 | Water package (ANA basins, regions, groundwater availability) | `scripts/pull_brazil_water.py` | QGIS only | `clean_data/water/brazil_water.gpkg` (864 MB, not in git) |
| 0 | Inventory update 119 → 235 rows (2026-12-02) | `scripts/update_dc_inventory_2026_12.py` | any Python | `map_explorer/data/brazilian_data_centers.csv` + `inventory_updates/` |
| 1 | `sites`: place inventory rows, basin per scenario | `analysis/national_hydrology_agu26/pull_national_hydrology_qgis.py` | QGIS or GDAL+EE env | `dc_sites_basins.csv` |
| 2 | `microbasins`: ANA catchment balance at each facility site | same | network | `dc_sites_microbasin_raw.json` |
| 3 | `grace`, `gldas`: basin-mean monthly series | same | Earth Engine | `grace_tws_ugrh_monthly.csv`, `gldas_clsm_gws_ugrh_monthly.csv` |
| 4 | `rasters`: per-pixel trend GeoTIFFs | same | Earth Engine | `grace_tws_trend_2003_2024.tif`, `gldas_gws_trend_2003_2024.tif` |
| 5 | `export`: simplified GeoJSON for plotting | same | GDAL | `ugrh_balance_gw.geojson`, `hydro_regions.geojson`, `states.geojson` |
| 6 | Classes, trends, tables, all 5 figures, headline numbers | `analysis/national_hydrology_agu26/national_hydrology_figures.py` | any Python (~10 s) | `dc_sites_hydrology.csv`, `ugrh_hydrology_trends.csv`, `fig_nat_*.png`, `headline_numbers.json` |
| 7 | Validation | `analysis/national_hydrology_agu26/validate_agu_findings.py` | any Python (~15 s) | `<run>/validation_report.md` |
| 8 | Poster | `agu26/poster/build_poster_hydro5.py` | any Python | `GC33D-0415_poster_draft5_44x36.pptx` |

Steps 1–5 are already done; their outputs are committed, so validation (steps 6–7) needs no network and no credentials.

## Methods, equations, units and thresholds

### Inventory and placement (`step_sites`)
- Inventory: 235 rows (living file, 2026-12-02). Coordinates are parsed from "Location & Coordinates" with the regex
  `\((-?\d+(?:\.\d+)?),\s*(-?\d+(?:\.\d+)?)\)` → (lat, lon). Rows with no coordinates fall back to the municipality's
  point-on-surface (IBGE layer in `brazil_territorial_layers.gpkg`); "Tamboré" is mapped to Barueri; rows naming only a
  state or region are skipped. **231 placed**, 4 skipped.
- **Facility level** (`site_level`) = placement starting with `facility`, `as recorded` or `approximate`:
  facility (PeeringDB) 128, as recorded (unverified) 31, approximate 5 → **164**. **City only** = municipality point or
  centroid → 67. City-only rows are used for basin counts and the groundwater map but **never** for reach-level results.
- Basin: point-in-polygon on ANA's UGRH polygons for each scenario (`surface_water_balance_ugrh_{2020,2040,2040mc}` in
  `brazil_water.gpkg`). ANA's `dsclasse` is the basin's modal class (largest share of its river network); verified for
  192 of 192 basin-scenarios.

### Reach matching (`step_microbasins`)
- Source: ANA *Balanço Hídrico Quantitativo por microbacia* (BHO 2017, 401,275 catchments per scenario, one 3.9 GB
  GeoPackage, read remotely through GDAL `/vsicurl/` with a spatial filter, never downloaded whole).
- Point-in-polygon with a ±1e-4° filter. If no catchment contains the point (coastal sites), the nearest catchment
  within a ±0.02° box is recorded with `nearest_deg` (distance in degrees).
- **`NEAR_MAX = 0.005°` (~0.5 km):** a nearest catchment farther than this counts as **Not covered**. On 2026-12-03 one
  site was accepted by this rule (BRDC-0001, 0.00384°) and 15 were Not covered (CE 7, RJ 3, ES 2, SP 1, SC 1, AL 1).
  → **149 covered** sites on **93 distinct reaches**.
- Fields kept: `cotrecho, cobacia, noriocomp, nmres, disp_q95, dem_acm, bal_perc, classe`.

### Surface-water balance and classes
- ANA's definition (`agu26/reference/dicionario_balanco_hidrico_ANA.xlsx`):
  **bal_perc = 100 × dem_acm / disp_q95** (%), where `disp_q95` = Q95 low flow (m³/s; in `2040mc` under ANA's climate
  scenario) and `dem_acm` = accumulated withdrawal demand for the balance (m³/s).
- **Classes recomputed from `bal_perc`** with ANA's thresholds: Low < 5; Medium 5–< 30; High 30–< 70;
  Very high 70–≤ 100; Critical > 100; Intermittent if Q95 = 0 (none among covered sites).
  **"High or worse" = ≥ 30 % of Q95** (High + Very high + Critical).
- Why recomputed: ANA's own 2040 `classe` labels 18 covered sites (6 reaches) "intermitente" although their Q95 > 5e-5
  m³/s and their balance gives Very high (9), Critical (8) or Medium (1). In 2020, "intermitente" marks Q95 = 5e-5
  m³/s (14 sites, including all 12 covered Ceará-coast sites, all > 100 %); in 2040mc, Q95 3.8–4.9e-5 m³/s.
- Change: a site **worsens** if its class rank rises from 2020 to 2040mc (Low < Medium < High < Very high < Critical).
- Basin map shading: `share_high_plus_{s}` = ANA's per-UGRH shares (%) `alto + muito_alto + critico` (shares sum to
  100 ± 0.2 per basin-scenario).

### Groundwater (GRACE/GRACE-FO and GLDAS)
- GRACE/GRACE-FO: JPL mascon CRI, Earth Engine `NASA/GRACE/MASS_GRIDS_V04/MASCON_CRI`, band `lwe_thickness` (cm;
  ×10 → mm). GLDAS-2.2 CLSM with GRACE data assimilation, `NASA/GLDAS/V022/CLSM/G025/DA1D`, band `GWS_tavg` (mm),
  daily → monthly means, Feb 2003–Sep 2026 pulled.
- Basin means: `reduceRegions(mean, scale=11132 m)` over the 64 UGRH polygons simplified at 0.01°.
- **Trend model** (per basin, window 2003-02-01 ≤ t < 2024-10-01; 229 GRACE months, 260 GLDAS months):
  `y(t) = β0 + β1·t + a1 sin 2πt + b1 cos 2πt + a2 sin 4πt + b2 cos 4πt + ε`, t in years since 2003-01-01 (GRACE dated by
  image date, GLDAS on the 15th), OLS.
  `SE(β1) = sqrt(σ̂² [(XᵀX)⁻¹]₁₁) · sqrt(n / n_eff)`, `n_eff = n (1 − r1)/(1 + r1)` (r1 = lag-1 autocorrelation of
  residuals; n_eff floored at p + 1 = 7). **Significant decline: β1 + 2·SE < 0.** Units mm/yr.
- **GRACE resolution flag:** basin area < 150,000 km² (area in ESRI:102033, South America Albers) → †. 47 of 64.
- Per-pixel maps: `ee.Reducer.linearFit` on monthly images (no harmonics) over the same window; GLDAS 0.25°, GRACE ×10.
  Brazil share = pixels whose centres fall inside the union of state polygons.
- Figure 4: anomalies from each basin's 2004–2009 mean, monthly, 12-month centred running mean (≥ 9 months present).

### ReData water cap
- `cap_flow (m³/s) = MW × 1000 (kW/MW) × 0.05 (L/kWh) / 1000 (L/m³) / 3600 (s/h)` → **1.389 L/s per 100 MW**, at full
  load all year (an **upper bound**: published MW mix IT and facility power).
- `cap_pct_q95 = 100 × cap_flow / disp_q95(2020)`. **No headroom:** `disp_q95 − dem_acm ≤ 0` (2020).
- Sample: covered sites with a numeric MW (66; "100+" read as 100; "Not published"/"Undisclosed" excluded) minus 8
  rows flagged as possible double counts (regex on Verification:
  `duplicate|overlap|counted twice|PoPs inside|tenant inside`, 13 flagged rows overall) → **58 sites**.

### Maps
SIRGAS 2000 / Brazil Polyconic (EPSG:5880); rasters drawn with `pcolormesh` on transformed cell edges (no resampling);
north arrow to true north at each panel's centre; scale bars 1,000 km (panel a) and 200 km (panel b: the São
Paulo–Campinas–Rio corridor, −48.6 to −41.6° E, −24.4 to −21.0° N).

## Headline findings (2026-12-03; all reproduced by `validate_agu_findings.py`)

| Finding | Value |
|---|---|
| Inventory | 235 rows, 58 % in the Southeast (SP, RJ, MG, ES); 122 publish no MW |
| Sites | 231 placed; 164 facility level; 149 covered; 93 distinct reaches; 15 not covered |
| Own reach ≥ 30 % of Q95 | 94/149 (63 %) in 2020 → 103 (2040) → 102 (68 %, 2040mc) |
| Critical (> 100 %) | 43 → 45 → 46 |
| Change 2020 → 2040mc | 22 sites worsen, none improves |
| Basins hide local stress | 123 sites sit in basins whose typical reach is Low; 68 of them draw on reaches ≥ 30 % (76 in 2040mc with the 2020 basin class held; 75 of 121 with the 2040mc basin class) |
| Operating vs planned (≥ 30 %, 2040mc) | 91/133 operating; 11/16 planned or under construction (2020: 83/133, 11/16) |
| Ceará coast | 12/12 covered sites Critical in 2020 (all ANA-intermittent, Q95 = 5e-5 m³/s) |
| Groundwater, pixels | storage falls in 85.8 % of Brazil's GLDAS pixels; median −4.13 mm/yr |
| Groundwater, basins | 17 basins with a significant GWS decline (20 for GRACE TWS); 47 sites in them: PCJ 23, Paranaíba 13, São Francisco 6, Grande 3, Tocantins-Araguaia 2 |
| Steepest | Paranaíba (Brasília) −12.4 ± 4.3 mm/yr; PCJ (Campinas) −6.3 ± 4.5 mm/yr (± 2 SE) |
| GRACE vs GLDAS | r = 0.674 between the 64 basins' TWS and GWS trends (not independent: GLDAS-DA assimilates GRACE) |
| ReData cap | 58 sites; median 0.078 % of Q95; 17 sites (2,616 MW) on reaches with no headroom; on 5 (all Ceará) the cap water alone exceeds Q95 |

Table 1 (six basins with the most placed sites): Paraná 68 sites, 28/44 ≥ 30 % (2040mc), −3.4 ± 10.3; RJ coast 30,
18/18, −2.3 ± 3.9 †; PCJ 23, 5/16, −6.3 ± 4.5 *†; CE coast 22, 12/12, −0.8 ± 5.6 †; Paranaíba 13, 1/7,
−12.4 ± 4.3 *; RS coast 12, 9/10, −0.1 ± 4.1 † (GWS mm/yr ± 2 SE; * decline beyond 2 SE; † below GRACE footprint).

**Sensitivity to NEAR_MAX** (`validation/2026-12-03_near_max_sensitivity.csv`): from 0 to 0.01° the covered count
moves 148–152 and the share ≥ 30 % stays 63–64 %; at 0.02° (the search radius) 161 covered, 104 (65 %) ≥ 30 %.

**Robustness checks** (`robustness_checks.py` → `validation/robustness_2026-12-03/`, checks only): at ANA's other class
boundaries, 142 (≥ 5 %), 56 (≥ 70 %) and 43 (> 100 %) of 149 sites in 2020; 124 of the 131 sites whose basin has a ranked
typical class sit on a reach in a higher ANA class, none lower. GLDAS GWS: all 17 significant basins stay significant
with Newey–West (lag 12/24) and moving-block-bootstrap SEs (which flag 24–34); 15 of 17 with a 2005 start or with all
months to 2026-09 (the 2 that drop hold no sites); the five basins with data centers (47 sites) pass every check. The
poster's AR(1) test is the strictest of these.

## Known limitations

- **Where the water comes from:** a site may draw on a utility that imports water from another basin (e.g. São Paulo's
  Cantareira system takes water from the PCJ basin), on groundwater, or on reuse; the reach under a site is a proxy
  for local competition, not its actual source.
- **Coastal sites** outside ANA's catchments are "Not covered" (15); the result depends on NEAR_MAX (see sensitivity).
- **Reservoir reaches:** on 4 reaches with a reservoir (`nmres`: PCH Edgard de Souza; UHE Paranoá ×2; UHE Luís
  Eduardo Magalhães), ANA's `bal_perc` ≠ 100·dem_acm/disp_q95 (7 sites, 21 site-scenarios). The poster uses ANA's
  `bal_perc`; with dem/Q95 the 4 Lake Paranoá (DF) sites would be Low, not Medium. No ≥ 30 % count changes.
- **Scale:** ANA's metadata gives the balance layer as 1:1,000,000 and "not recommended" for local use (municipalities,
  very small basins); its availability base covers only watercourses draining > 5 km² (NT 75/2020). Reach-level use at
  facilities is below ANA's recommended scale: state it as a limitation (candidate line for the poster's limits box).
- **ANA's 2040 demand** does not include new data-center demand; 2040mc changes both Q95 and demand.
- **GRACE resolution** (~150,000 km²) is coarser than 47 of 64 basins, including PCJ and the RJ coast.
- **GLDAS-2.2 CLSM** has no groundwater-pumping scheme: declines reflect climate and assimilated GRACE signal, not
  withdrawals by any user.
- **MW** mix IT and facility capacity; 122 of 235 rows publish none; the cap is computed at full load all year.
- **City-only placement** (67 rows) is too coarse for reach matching; 4 rows could not be placed at all.
- **Inventory:** 31 rows "as recorded (unverified)"; 13 rows flagged as possible double counts (excluded from ReData only).
- ANA's river names (`noriocomp`) carry encoding damage in the JSON (e.g. "Rio Tiet2"); IDs (`cotrecho`) are unaffected.

## Considered and rejected (keep rejected unless Gia reopens them)

- **ANA's own `classe` labels** → rejected for 2040 (the "intermitente" inconsistency above); classes are recomputed.
- **Basin class as the site's exposure** → rejected: it is the comparison baseline (Figure 3), not the measure.
- **Accepting any nearest catchment within 0.02°** → rejected for 0.005° (too far a reach is not the site's river).
- **GRACE alone for groundwater** → rejected: TWS mixes soil moisture and surface water and is below resolution for
  most basins; GLDAS-2.2 CLSM-DA GWS is the groundwater signal, GRACE TWS the context.
- **Downloading the 3.9 GB national catchment file** → rejected on the Mac; read remotely per site instead
  (a local copy is fine on Rivanna and gives the same features).
- **GLDAS requests larger than 6 months** → failed with Earth Engine 429 "Too many concurrent aggregations".
- **Plate carrée maps and an inset** → replaced by EPSG:5880 with a close-up panel (b), north arrows and scale bars.
- **The Ceará four-gate siting screen** (drafts 1–2) → removed from the poster (Gia, 2026-12-03); it lives on `main`.
- **"Next Steps" section** → dropped for space in draft 4.

## Outstanding scientific questions

1. Reservoir reaches — **answered 2026-12-03 from ANA's own documents** (no further search needed): ANA's supply term
   is "Q95 plus the extra guarantee reservoirs provide" (metadata record
   https://metadados.snirh.gov.br/geonetwork/srv/api/records/35f247ac-b5c4-419e-9bdb-dcb20defb1f4), and Nota Técnica
   nº 75/2020/SPR sets supply *below dams* as the reservoir's minimum operating release plus the reach's incremental
   Q95, and in regularisation reservoirs as the 95 %-guarantee regularisation potential (electricity-sector reservoirs
   excepted) (https://metadados.snirh.gov.br/files/7ac42372-3605-44a4-bae4-4dee7af1a2f8/NT75_2020.pdf). So `bal_perc`
   ≠ 100·dem/Q95 on those 4 reaches by design; using ANA's `bal_perc`, as the poster does, is correct. The validator's
   WARN is expected and explained. Still worth one sentence in the paper's methods.
2. Water source: which sites are on municipal supply that imports from another basin (Cantareira/PCJ, Paranoá/DF)?
3. Exact meaning of ANA's UGRH class shares (share of river length or of reaches?); the caption says "share of the
   river network".
4. Is the 2003-02 → 2024-09 trend window, with harmonics and AR(1) n_eff, robust? A block bootstrap or a second
   window would be a check, not a replacement.
5. Do the 17 significant GLDAS basins hold under GRACE TWS (20 significant) and under a GRACE-only solution of another
   centre (CSR/GSFC mascons)?
6. Inventory: verify the 31 "as recorded (unverified)" coordinates and the 13 possible double counts.
7. ReData: which MW figure does the law's WUE apply to, and should the cap be compared with Q95 or with Q95 − demand?

## AGU poster status (draft 9, 2026-12-03 evening)

**Draft 9** = draft 8 + readability (Gia, 19:16): key-finding box at the top of Findings (94.7 % = 124 of 131; 68 of 123
below), findings renumbered 1–3, plain-language glosses (reach, Q95, GRACE), presenter notes in the speaker notes.
Numbers unchanged; drafts 5–8 kept. `agu26/poster/CHANGELOG_draft9.md`. Preflight 0 FAIL / 0 WARN; validator 0 FAIL.

Draft 8 (kept as built):

**Draft 8** = draft 7 + two approved corrections (Gia, 19:05): "renewable or low-emission electricity" for "clean power"
(Law 15.504/2026) and Figure 3 relabelled "Basin modal stress class" / "Site-associated reach" (Finding 1: "modal class").
Numbers unchanged; drafts 5–7 kept. `agu26/poster/GC33D-0415_poster_draft8_44x36.pptx` + `_preview.pdf`;
`agu26/poster/CHANGELOG_draft8.md`. Preflight 0 FAIL / 0 WARN; validator 0 FAIL / 1 WARN / 55 OK / 5 INFO.

Draft 7 (kept as built):

`agu26/poster/GC33D-0415_poster_draft7_44x36.pptx` (44 × 36 in), built by `build_poster_hydro5.py` (the builder keeps its
name; it now writes draft 7); `GC33D-0415_poster_draft7_preview.pdf` beside it (LibreOffice render: Source Sans 3 in place
of Franklin Gothic). Drafts 5 and 6 are unchanged. Full changelog: `agu26/poster/CHANGELOG_draft7.md`; validation:
`analysis/national_hydrology_agu26/validation/2026-12-03_draft7_final_validation.md` (validator 0 FAIL / 1 WARN / 55 OK /
5 INFO with 9 draft-7 checks; preflight 0 FAIL / 0 WARN; 33/33 kit tests).
- Draft 7 = draft 6 + text swaps only (Gia approved): reproducibility (Methods 4), reservoir reaches cited to ANA NT 75/2020
  (Methods 2), "124 of 131 (94.7 %) … none below" (Finding 1), groundwater robustness (Finding 3), match tolerance 63–65 %
  and 148 of 149 keep their reach (Figure 3 caption), ANA's 1:1,000,000 scale cited and 29 of 149 unverified coordinates
  (limits), mapped-reach wording instead of sourcing language, NT 75/2020 in the references.
- Draft 7's Figure 3 bar labels said "Site's own reach" / "Own reach"; relabelled in draft 8.
- "Byte for byte" holds for ANA's basin files only; GRACE matched to 7e-15 cm and GLDAS to 24 months, so the poster says
  "matched" and "GLDAS only partly checked".
- Contact email: nqj5zk@virginia.edu. QR → https://github.com/giasmith/brazil-dc (opens `main`: merge this branch before
  9 Dec so visitors see the checks). `figs/qr_explorer.png` (map explorer, 17 Sep build, 110 sites) is kept.
- Affiliations confirmed by Gia: Venkataraman Lakshmi = Johns Hopkins; Kathryn A. Geoffroy = Duke; J. (Jess) Reia =
  UVA School of Data Science.
- Validated on Rivanna: jobs 23867060 and 23868229, 0 FAIL / 1 WARN (reservoir reaches, explained) / 5 INFO.
Left before printing at UVA (after Friday 4 Dec): export the print PDF from PowerPoint and run `poster_preflight.py` on it;
Duke may prefer an official blue logo file.

## Second study on this branch: the incentive–feasibility framework (`analysis/incentive_feasibility/`)

Added 2026-12-03 evening at Gia's request, for a **new journal paper** (not the poster). It asks where locations that
look attractive under fiscal and engineering criteria become unsuitable once water, territorial and ecological
constraints govern siting. Literature brief behind the design: Gia has `article.md` (STORM run, 75 sources).
- Three scripts: `build_cells.py` (national H3 table; res 6 committed), `run_sweep.py` (Slurm array; **all settings at
  the top**), `summarize.py`. One command: `bash hpc/run_framework.sh <allocation> [quick]`.
- Surfaces: T = Σ wᵢfᵢ over five factors (energy, grid, connectivity, flat, developable); W = T with basin water
  exclusion and graded water/drought penalties; R = W with territory/conservation-unit exclusions and an ecology
  penalty. 216 constraint configs × 1,001 weight vectors (equal weights + 1,000 Dirichlet draws, same draws in every
  config, seed 20261203).
- Evaluation: blocked leave-one-block-out CV (H3 res-2 blocks) choosing the weight draw on training facilities;
  held-out median percentile rank, top-decile capture, continuous Boyce index; Spearman and top-decile Jaccard T vs R.
- **Everything in `run_sweep.py` SETTINGS and `build_cells.py` factor definitions is provisional** (listed in the
  folder README). Treat them as Gia's decisions to confirm, the same way the AGU method is fixed.
- Keep it simple: Gia asked for the least complicated version. Prefer editing SETTINGS over adding scripts or options.
- Next methodological step if Gia wants it: reach-level water per cell (download ANA's 3.9 GB catchment file to
  scratch, point-in-polygon of cell centres) as an HPC job; not done yet.

## Using Claude (with the claude-science plugin) on Rivanna

Start Claude Code in the repo on a login node (`cd ~/brazil-dc && claude`). Cells that the claude-science plugin runs
execute on that login node, so keep them to quick checks (reading `REPORT.md`, plotting a CSV, `--quick` tests).
Send anything longer than a few minutes through Slurm (`bash hpc/run_framework.sh`, `sbatch hpc/slurm/*.slurm`):
login nodes are shared, and UVA asks that heavy work run through Slurm, not on them. A good first prompt: "Read CLAUDE.md and HANDOFF.md,
run the AGU validation job, then the framework quick test, and report."

## Where things are

- `analysis/national_hydrology_agu26/`: the AGU pipeline, its inputs, committed outputs, `expected/` (frozen values
  for validation) and `validation/` (reports and sensitivity tables).
- `agu26/poster/`: poster builder, kit, assets, the five poster figures and the draft-5 .pptx/.pdf.
- `agu26/reference/`: ANA field dictionary and the water-layer manifest (URLs, retrieval times, SHA-256, licences).
- `scripts/`: `pull_brazil_water.py`, `update_dc_inventory_2026_12.py`, `gpkg_read.py` (plus `main`'s Ceará scripts).
- `map_explorer/data/`: the living inventory (235 rows), the Sep snapshot (110), the pre-update file (119) and
  `inventory_updates/` (changelog, PeeringDB classification).
- `analysis/incentive_feasibility/`: the framework (three scripts, inputs, `cells_r6.parquet`, README).
- `environment/`, `hpc/`: environments, versions recorded, Slurm scripts, `run_framework.sh`.
