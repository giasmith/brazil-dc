# National hydrology for AGU26 (GC33D-0415)

Everything the poster's numbers and figures come from. Science and methods: `../../CLAUDE.md`. Number-by-number map:
`../../FINDINGS_PROVENANCE.md`. Data sources: `../../DATA_MANIFEST.md`.

| File | Role |
|---|---|
| `pull_national_hydrology_qgis.py` | makes the inputs (steps `sites`, `microbasins`, `grace`, `gldas`, `rasters`, `export`); exec in QGIS or run from the command line |
| `national_hydrology_figures.py` | reach classes, basin trends, `dc_sites_hydrology.csv`, `ugrh_hydrology_trends.csv`, figures 1–5, `headline_numbers.json` |
| `validate_agu_findings.py` | re-runs the analysis into a fresh folder and checks it against `expected/` and the poster |
| `dc_sites_basins.csv`, `dc_sites_microbasin_raw.json`, `grace_tws_ugrh_monthly.csv`, `gldas_clsm_gws_ugrh_monthly.csv`, `*_trend_2003_2024.tif`, `*.geojson` | committed inputs (2026-12-03) |
| `dc_sites_hydrology.csv`, `ugrh_hydrology_trends.csv`, `headline_numbers.json`, `fig_nat_*.png` | committed outputs; the PNGs are the files printed on poster draft 5 |
| `expected/` | frozen copies of the outputs plus input checksums: the validator's reference. Do not edit. |
| `validation/` | validation reports and sensitivity tables worth keeping |

```bash
python national_hydrology_figures.py --out ../../runs/check1          # never omit --out outside the Mac workflow
python validate_agu_findings.py --run-dir ../../runs/validate1        # 0 FAIL, 1 WARN expected (reservoir reaches)
```
