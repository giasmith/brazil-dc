# Findings provenance: every poster figure, table and number → the script and key that make it

Poster: `agu26/poster/GC33D-0415_poster_draft9_44x36.pptx` (drafts 5–8 kept; drafts 8–9 embed `figs/fig_nat_reach_vs_basin_v2.png`). Draft 9 moved finding 1 into a key-finding box (94.7 %, 124 of 131; 68 of 123) and renumbered findings 2–4 as 1–3; the rows below use draft-7 numbering, built by `agu26/poster/build_poster_hydro5.py`.
Analysis folder: `analysis/national_hydrology_agu26/` (`A/` below). "Key" = path in `A/headline_numbers.json`,
written by `A/national_hydrology_figures.py` (section "headline numbers") and checked by `A/validate_agu_findings.py`
against `A/expected/headline_numbers.json` and against the constants in `build_poster_hydro5.py`.

## Figures

| Poster | File | Made by | Inputs | Notes |
|---|---|---|---|---|
| Figure 1: surface-water stress, 2040 climate; (a) Brazil, (b) SP–Campinas–Rio corridor | `A/fig_nat_surface_map_ab.png` (10.1 × 17.2 in, 400 ppi) | `national_hydrology_figures.py` → `make_map(..., draw_surface, ...)` | `ugrh_balance_gw.geojson` (shares), `dc_sites_hydrology` reach classes (2040mc), `states.geojson` | grey = `share_high_plus_2040mc`; dots = `reach_2040mc`; white = Not covered; × = city only |
| Figure 2: groundwater storage trend 2003–2024 | `A/fig_nat_groundwater_map_ab.png` | same → `make_map(..., draw_gw, ...)` | `gldas_gws_trend_2003_2024.tif` | caption numbers: `groundwater.pixel_decline_share`, `groundwater.pixel_median_mm_yr` |
| Figure 3: basin modal stress class vs site-associated reach (labels since draft 8; drafts 5–7: "basin's typical reach" / "site's own reach") | `A/fig_nat_reach_vs_basin.png` (9.9 in) | same, "figures" section, first plot | `cov.basin_2020`, `cov.reach_{2020,2040,2040mc}` | bar totals = `sites.covered`; segments = `surface.class_counts` |
| Figure 4: storage anomalies, six basins | `A/fig_nat_gw_timeseries.png` (9.9 in) | same, "Figure 4" section (`anom`) | `grace_tws_ugrh_monthly.csv`, `gldas_clsm_gws_ugrh_monthly.csv` | panel trends = `table1[].gws_trend_mm_yr ± gws_2se`; counts in brackets = sites per basin |
| Figure 5: ReData cap vs reach Q95 | `A/fig_nat_redata_cap.png` (9.9 in) | same, "Figure 5" section | `dc_sites_microbasin_raw.json` (2020 Q95, demand), MW from the inventory | `redata.*`; jitter seed 7 |
| QR code | `agu26/poster/figs/qr_explorer.png` | `agu26/poster/poster_tools.py` (`make_qr`) | URL `giasmith.github.io/brazil-dc/map_explorer/` | points to the 17 Sep build |

The poster embeds copies in `agu26/poster/figs/` (pixel-identical to the analysis folder copies).

## Table 1 (basins with the most sites)

`build_poster_hydro5.py: BASINS` ← key `table1` (top six UGRH by placed sites). Columns: `sites`;
`high_plus_2040mc` "of" `covered`; `gws_trend_mm_yr ± gws_2se`; `*` = `gws_sig_decline`; `†` = `below_grace_res`.
Row-by-row check: `validate_agu_findings.py` → `check_poster` ("Table 1 …").

## Numbers in the poster text

| Where on the poster | Text | Poster constant | Key |
|---|---|---|---|
| Abstract | "We list 235 sites" | `INV_ROWS` | `inventory.rows` |
| Abstract | "58 % in the Southeast" | literal | `inventory.southeast_share` (SP, RJ, MG, ES; of all 235 rows) |
| Methods 1 | 231 placed, 164 facility level, 149 covered, 93 reaches | `PLACED, SITE_LEVEL, COVERED, REACHES` | `sites.placed`, `.facility_level`, `.covered`, `.distinct_reaches_2020` |
| Methods 2 | class thresholds 5/30/70/100 % | literal | `cls_from()` in `national_hydrology_figures.py` |
| ReData section | "1.39 L/s per 100 MW" | `CAP_LPS_100MW` | `redata.cap_l_s_per_100mw` |
| Figure 5 caption | "58 mapped sites" | `CAP_SITES` | `redata.sites` |
| Limits | "122 of 235 rows publish none" | literal | `inventory.rows_without_mw` |
| Figure 2 caption | "86 % of Brazil … median −4.1 mm/yr" | `GWS_DECLINE_SHARE, GWS_MEDIAN` | `groundwater.pixel_decline_share`, `.pixel_median_mm_yr` |
| Figure 3 caption | "The 149 sites" | `COVERED` | `sites.covered` |
| Finding 1 | 123 sites in Low basins; 68 at ≥ 30 % | `LOW_BASIN, LOW_BASIN_HIGHPLUS_2020` | `surface.basin_low_sites`, `.basin_low_high_plus_2020` |
| Finding 2 | 94 of 149 (2020) → 102 (2040mc); 22 worsen, none improve | `HIGHPLUS, WORSEN_2040MC` | `surface.high_plus`, `.worsen_2020_to_2040mc`, `.improve_2020_to_2040mc` |
| Finding 3 | 47 sites; Brasília −12.4 ± 4.3 mm/yr | `GWS_SIG_SITES`, literal | `groundwater.sites_in_gws_sig_decline_basins`; `table1[Paranaíba]` |
| Finding 4 | median 0.08 %; 17 of 58; 5 Ceará reaches | `CAP_MEDIAN_PCT, CAP_NO_HEADROOM, CAP_OVER_Q95` | `redata.median_cap_pct_q95`, `.no_headroom`, `.cap_over_q95`, `.cap_over_q95_states` |
| Methods 2 (draft 7) | "On 4 reservoir reaches supply includes regulation (ANA 2020)" | `RES_REACHES` | `dc_sites_microbasin_raw.json`: reaches with `nmres` where `bal_perc` ≠ 100·dem/Q95; source ANA Nota Técnica nº 75/2020/SPR |
| Methods 4 (draft 7) | "numbers reproduced exactly (macOS, Rivanna); re-pulled ANA and GRACE data matched; GLDAS only partly checked" | literal | validator reports (`validation/2026-12-03_container_validation_report.md`, Rivanna jobs 23867060, 23868229, `validation/2026-12-03_draft7_final_validation.md`); re-pull `validation/2026-12-03_mac_qgis_repull_check.md` (ANA basin files byte-identical, catchment fields identical, GRACE max diff 7e-15 cm, GLDAS 24 months) |
| Limits (draft 7) | "29 of 149 rest on unverified coordinates" | `UNVERIFIED_COVERED, COVERED` | `dc_sites_hydrology.csv`: covered sites with placement "as recorded (unverified)" |
| Limits (draft 7) | "ANA advises against local use of its 1:1,000,000 balance (ANA 2026)" | literal | ANA metadata record 35f247ac-b5c4-419e-9bdb-dcb20defb1f4 (Balanço Hídrico Quantitativo): scale denominator 1000000; "não sendo recomendável para aplicação em escala local" |
| Figure 3 caption (draft 7) | "Match tolerances of 0–2 km give 63–65 % at ≥ 30 % (2020); 148 of 149 keep their reach" | `NEAR_KM, NEAR_SHARE_RANGE, INSIDE_SITES` | `A/robustness_checks.py` → `validation/robustness_2026-12-03/spatial_assignment.csv` (aggregate share per NEAR_MAX, from the committed sensitivity run; `inside_catchment`) and `spatial_assignment_sites.csv` |
| Finding 1 (draft 7) | "124 of 131 (94.7 %) sit above their basin's class, none below" (2020; no 30 % cutoff, ANA's class bounds still apply) | `CLASS_HIGHER, CLASS_RANKED, CLASS_LOWER, CLASS_PCT` | `A/robustness_checks.py` → `threshold_sensitivity.csv`, rule "reach class vs basin typical class", 2020 (`sites` = higher, `covered` = ranked, `basin_low_hits` = lower) |
| Finding 3 (draft 7) | "in all 5 basins under every estimator and window tested" | `GW_ROBUST_BASINS, GWS_SIG_SITES` | `A/robustness_checks.py` → `groundwater_trend_robustness.csv`: all 5 poster-significant basins with sites (47 sites) keep `sig_decline` in all 8 checks |
| Script assertion | 63 % and 68 % | `assert` in `build_poster_hydro5.py` | `surface.high_plus_pct` |

## Supporting numbers (not printed, used in the narrative and the handoff)

`surface.critical` (43/45/46), `surface.high_plus_by_status` (2040mc: 91/133 operating, 11/16 planned),
`surface.ceara_coast` (12/12 Critical), `surface.ana_intermittent_2040_q95_above_5e-5` (18), `sites.not_covered_by_state`,
`groundwater.basins_gws_sig_decline` (17), `.basins_tws_sig_decline` (20), `.basins_below_grace_res` (47),
`.sig_sites_by_basin`, `.r_tws_gws_basin_trends` (0.674), `.months_in_trend_window`, `redata.no_headroom_mw` (2,616.2).

## Tables (CSV)

| File | Rows | Made by | Key columns |
|---|---|---|---|
| `A/dc_sites_hydrology.csv` | 231 placed sites | `national_hydrology_figures.py` | `site_level`, `basin_{s}`, `reach_{s}`, `reach_balpct_{s}`, `ana_intermittent_{s}`, `mw_num`, `possible_double_count`, `status_group`, basin trend columns |
| `A/ugrh_hydrology_trends.csv` | 64 UGRH | same | `tws_trend_mm_yr`, `tws_se_adj`, `gws_trend_mm_yr`, `gws_se_adj` (1 SE, AR(1)-inflated), `share_high_plus_{2020,2040mc}`, `gws_sig_decline`, `tws_sig_decline`, `below_grace_res`, `area_km2` |

Note: the Mac folder's copies of these two CSVs (13:08, 2026-12-03) came from the exploratory cell run before the
script was finalised: 28 and 14 columns. Every shared column is identical to the script's output; the older trends file
also has `n_grace` = 229 and `n_gldas` = 260 for every basin (now `groundwater.months_in_trend_window`).

## Upstream inputs

| Input | Made by (step) | Source |
|---|---|---|
| `dc_sites_basins.csv` | `pull_national_hydrology_qgis.py` `sites` | inventory + `brazil_water.gpkg` + `brazil_territorial_layers.gpkg` |
| `dc_sites_microbasin_raw.json` | `microbasins` | ANA microbasin GeoPackage (remote) |
| `grace_tws_ugrh_monthly.csv` | `grace` | Earth Engine, GRACE mascon CRI |
| `gldas_clsm_gws_ugrh_monthly.csv` | `gldas` | Earth Engine, GLDAS-2.2 CLSM-DA |
| `grace_tws_trend_2003_2024.tif`, `gldas_gws_trend_2003_2024.tif` | `rasters` | Earth Engine linearFit |
| `ugrh_balance_gw.geojson`, `hydro_regions.geojson`, `states.geojson` | `export` | `brazil_water.gpkg`, territorial layers |
| `brazil_water.gpkg` (not in git) | `scripts/pull_brazil_water.py` | ANA/SNIRH; manifest `agu26/reference/water_sources_manifest.csv` |
| `map_explorer/data/brazilian_data_centers.csv` | `scripts/update_dc_inventory_2026_12.py` | PeeringDB, operators, government records, press (`inventory_updates/`) |
