# Re-pull check in QGIS on Gia's Mac (2026-12-03, after the branch was pushed)

The branch's `pull_national_hydrology_qgis.py` (commit `ad10f10`, fetched from GitHub) was exec'd in QGIS 3.44.16
(GDAL 3.13.3, Python 3.12.11, earthengine-api 1.7.55) with `REPO` = the Mac's Brazil folder and `OUTD` = a temporary
folder, so nothing in the Brazil folder was written. Results compared with the committed inputs:

| Step | Result |
|---|---|
| `sites` | `dc_sites_basins.csv` byte-identical (231 placed; skipped BRDC-0047, -0048, -0049, -0074) |
| `export` | `ugrh_balance_gw.geojson`, `hydro_regions.geojson`, `states.geojson` byte-identical |
| `microbasins` | all 164 facility-level sites re-read from ANA's remote GeoPackage: 0 differing fields in any scenario |
| `grace` | all 15,232 rows (64 basins × 238 months) match; max difference 7e-15 cm |
| `gldas` | partial (stopped by a 60 s tool timeout): 1,536 rows, 2003-02 to 2005-01, identical (max difference 0.0 mm) |
| `rasters` | not run |

The first attempt (commit `7fb4626`) failed in `step_sites`: under GDAL 3.13.3 a chained
`ogr.Open(path).GetLayerByName(name)` returns a layer whose dataset is already closed
(`TypeError ... OGRLayerShadow *`). The same two lines were in the 2026-12-03 Mac copy (`step_sites` and `ugrh_fc`);
commit `ad10f10` keeps the dataset referenced. No method changed.

Edge case noted, unchanged: an empty `STEPS` list in the exec globals (`"STEPS": []`) is falsy and therefore runs **all**
steps, exactly as the original script did. Pass the steps you want explicitly.
