# DATA_MANIFEST: AGU26 hydrology analysis (branch `hpc-agu-validation`)

Paths are relative to the repo root. "In git" = committed on this branch. Everything needed to **validate** the poster
numbers is in git; the large GeoPackages are needed only to **re-pull** inputs.

## 1. Committed inputs (`analysis/national_hydrology_agu26/`, all made on 2026-12-03)

SHA-256 of each is in `analysis/national_hydrology_agu26/expected/inputs_sha256.json`; the validator reports any change.

| File | Size | Content | Made by | Upstream source and version |
|---|---|---|---|---|
| `dc_sites_basins.csv` | 61 KB | 231 placed inventory rows: id, name, state, status, MW, lat/lon, placement, `site_level`, UGRH code/name and ANA basin class per scenario, hydrographic region | `pull_national_hydrology_qgis.py` step `sites` | inventory (below); ANA UGRH balance; IBGE municipalities (geobr) |
| `dc_sites_microbasin_raw.json` | 100 KB | per facility-level site (164) and scenario (2020, 2040, 2040mc): `cotrecho, cobacia, noriocomp, nmres, disp_q95, dem_acm, bal_perc, classe` and `nearest_deg` when matched by distance; `null` = no catchment within 0.02° | step `microbasins` | ANA, *Balanço Hídrico Quantitativo por microbacia* (BHO 2017), `https://metadados.snirh.gov.br/files/35f247ac-b5c4-419e-9bdb-dcb20defb1f4/balanco_hidrico_quantitativo_microbacia.gpkg` (3.9 GB, read remotely 2026-12-03) |
| `grace_tws_ugrh_monthly.csv` | 517 KB | `cdugf, date, tws_cm`: basin-mean GRACE/GRACE-FO TWS anomaly, 64 basins × 238 months (to Sep 2024) | step `grace` | Earth Engine `NASA/GRACE/MASS_GRIDS_V04/MASCON_CRI`, band `lwe_thickness` (JPL GRACE/GRACE-FO RL06 mascons, version 04, CRI-filtered; Apr 2002 – Sep 2024), read 2026-12-03 |
| `gldas_clsm_gws_ugrh_monthly.csv` | 874 KB | `cdugf, month, gws_mm, tws_mm`: basin means of monthly-averaged daily GLDAS, 64 basins × 284 months (2003-02 to 2026-09) | step `gldas` | Earth Engine `NASA/GLDAS/V022/CLSM/G025/DA1D` (GLDAS-2.2 Catchment LSM with GRACE-DA, daily, 0.25°), bands `GWS_tavg`, `TWS_tavg`, read 2026-12-03 |
| `gldas_gws_trend_2003_2024.tif` | 149 KB | per-pixel GWS trend, mm/yr, Feb 2003–Sep 2024, EPSG:4326, 0.25° | step `rasters` | as above |
| `grace_tws_trend_2003_2024.tif` | 4 KB | per-pixel TWS trend, mm/yr, same window, 0.5° (not drawn on the poster) | step `rasters` | as above |
| `ugrh_balance_gw.geojson` | 1.1 MB | 64 UGRH polygons (simplified 0.01°) with ANA class shares and `dsclasse` per scenario, and ANA groundwater availability (`ARKM2, ARAFLAQKM2, VZRPD, VZRPE, NMRHI`) | step `export` | `brazil_water.gpkg` (below) |
| `hydro_regions.geojson` | 488 KB | 12 national hydrographic regions (simplified) | step `export` | ANA SNIRH_RHI |
| `states.geojson` | 624 KB | 27 state outlines (simplified) | step `export` | IBGE via geobr, `brazil_territorial_layers.gpkg` |

Earth Engine data are pulled through Gia's Cloud project `studied-union-325415`. The dataset IDs above are versioned by
Earth Engine; a re-pull can differ if NASA reprocesses (JPL mascon releases, GLDAS-2.2 extensions).

## 2. Inventory (in git)

| File | Rows | Content |
|---|---|---|
| `map_explorer/data/brazilian_data_centers.csv` | 235 | living inventory, 2026-12-02: the 6 explorer columns plus Inventory ID, State, Coordinate Precision, Capacity Basis, Capacity Source, PeeringDB IDs, Sources, Verification, Change 2026-12-02, In Sep-2026 Snapshot |
| `map_explorer/data/brazilian_data_centers_2026-09_snapshot.csv` | 110 | the 17 Sep 2026 explorer snapshot |
| `map_explorer/data/inventory_updates/brazilian_data_centers_pre_2026-12-02_119rows.csv` | 119 | the file on `main` before the update (input of the update script) |
| `map_explorer/data/inventory_updates/inventory_changelog_2026-12-02.csv` | 188 | one line per changed, added or removed record |
| `map_explorer/data/inventory_updates/peeringdb_br_classified_2026-12-02.csv` | 370 | PeeringDB Brazil facilities (API names 2026-12-02, KML attributes 2026-05-25) with a hand-checked class (`data_center`, `ix_node`, …) |
| `map_explorer/data/inventory_updates/peeringdb_not_added_2026-12-02.csv` | 213 | facilities left out, with the reason |
| `map_explorer/data/inventory_updates/peeringdb_br_names_2026-12-02.txt` | 370 | facility names as listed by the PeeringDB API |

Sourcing rule: nothing is copied from Data Center Map (its terms forbid it). Rows come from PeeringDB
(operator-maintained, public), operator press releases, government records (CZPE, MME, ONS) and the press, each with its
source URL. The explorer's `map_explorer/data.js` on this branch was **not** rebuilt from the 235-row file.

## 3. Reference files (in git, `agu26/reference/`)

| File | Content |
|---|---|
| `dicionario_balanco_hidrico_ANA.xlsx` | ANA's field dictionary for the catchment balance (defines `bal_perc = 100 × dem_acm / disp_q95` and the classes) |
| `water_sources_manifest.csv` | one row per layer of `brazil_water.gpkg`: URL, retrieval time (UTC), bytes and SHA-256 of the download, feature count, CRS, licence |

## 4. Large or derived data NOT in git (needed only for re-pulls)

| Path (default) | Size | Needed by | How to get it on Rivanna |
|---|---|---|---|
| `clean_data/water/brazil_water.gpkg` | 864 MB | steps `sites`, `grace`, `gldas`, `export` (basin polygons) | Copy from the Mac (`Brazil/clean_data/water/`) with Globus or `scp` to `/scratch/$USER/brazil-agu/data/`; set `BRAZIL_WATER_GPKG`. Rebuilding needs QGIS (`scripts/pull_brazil_water.py`, steps `regions uph water_bodies balance_ugrh gw_availability`). Layers used: `surface_water_balance_ugrh_{2020,2040,2040mc}`, `surface_hydrographic_regions`, `groundwater_availability_ugrh_exploitable_recharge` |
| `clean_data/brazil_territorial_layers.gpkg` | 39 MB | steps `sites`, `export`; the inventory update | Copy from the Mac; set `BRAZIL_TERRITORIAL_GPKG`. Built from the `geobr` prepared-data releases (layer `all_layers`, field `source_layer` = `municipalities`, `states`, …) |
| ANA microbasin GeoPackage | 3.9 GB | step `microbasins` | Default: read remotely (`/vsicurl/`). For a local copy: `wget` the URL in §1 from a login node into scratch and set `AGU_MICROBASIN_SRC` |
| `/tmp/brazil_water_dl` (`BRAZIL_WATER_DL`) | ~0.6 GB | `pull_brazil_water.py` downloads | temporary |

## 5. Outputs (in git, `analysis/national_hydrology_agu26/`)

`dc_sites_hydrology.csv` (231 rows), `ugrh_hydrology_trends.csv` (64 rows), `headline_numbers.json`, and the five poster
figures `fig_nat_*.png`. Frozen copies for validation: `expected/`. Validation outputs: `validation/`.

## 6. Access and licences

| Source | Access | Licence / terms |
|---|---|---|
| ANA / SNIRH (balance, basins, regions, groundwater availability) | public, no login | ANA open data: reproduction permitted with the source cited |
| NASA GRACE/GRACE-FO JPL mascons; GLDAS-2.2 (NASA GES DISC) via Earth Engine | Earth Engine account + Cloud project (non-commercial use registered) | NASA data are free of restriction; Earth Engine terms apply to the platform |
| IBGE boundaries (via geobr) | public | IBGE open data |
| PeeringDB | public API | PeeringDB Acceptable Use Policy |
| Inventory compilation | this repo | as the repo's LICENSE |

Restricted or third-party material stays out of git (`.gitignore`): `/papers/`, `/gov_docs/` (PDFs not ours to
redistribute), `/CoLab_budget/`, `.env`, Earth Engine credentials (`~/.config/earthengine/credentials`), and the
large data above.
