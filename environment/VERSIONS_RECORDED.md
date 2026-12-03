# Software versions recorded on 2026-12-03

These are the versions that actually produced the AGU26 poster's inputs and numbers. They were read from the running
interpreters, not copied from a lock file.

## Analysis, figures, tables, validation (cloud container, Linux)

| Package | Version |
|---|---|
| Python | 3.13.18 |
| numpy | 2.5.3 |
| pandas | 3.0.5 |
| scipy | 1.18.1 (not imported by the AGU scripts) |
| matplotlib | 3.11.2 |
| geopandas | 1.2.1 |
| shapely | 2.2.0 |
| pyproj | 3.8.0 (PROJ 9.8.1) |
| pyogrio | 0.13.0 (GDAL 3.12.4, bundled) |
| tifffile | 2026.9.20 |
| pillow | 13.0.0.post1 |
| openpyxl | 3.1.5 |
| python-pptx | 1.0.2 |
| pdfplumber 0.11.10, pypdf 6.17.0, reportlab 5.0.1, pytest 9.1.1 | poster kit tests |

## Input pull (QGIS on Gia's Mac)

| Package | Version |
|---|---|
| QGIS | 3.44.16-Solothurn |
| Python | 3.12.11 |
| GDAL | 3.13.3 |
| earthengine-api | 1.7.55 |
| google-auth | 2.63.2 |
| google-api-python-client | 2.202.0 |
| protobuf | 7.36.2 |
| cryptography | 51.0.0 |

The repo's `pyproject.toml` and `uv.lock` (on `main`) describe the older Ceará pipeline's environment (Python >= 3.12) and
were not used for the AGU analysis.

## Environment setting that matters: `PROJ_NETWORK`

The committed AGU outputs were made with PROJ's network access **off** (the default outside conda). On Rivanna
(PROJ 9.9.0), conda's PROJ activation script sets `PROJ_NETWORK=ON` because `proj-data` is not installed; PROJ then
downloads a datum grid for the SAD69-based `ESRI:102033` projection used for basin areas, and `area_km2` moves by up to
5.7e-5 (8.8 km²). No headline number, flag or figure changes (the nearest basin is 6,928 km² from the 150,000 km² GRACE
threshold), but the validator's 1e-9 table tolerance fails. The Slurm scripts and the validator therefore set
`PROJ_NETWORK=OFF`; with it, PROJ 9.9.0 reproduces the committed areas to 2e-16 (checked on Rivanna, 2026-12-03).

