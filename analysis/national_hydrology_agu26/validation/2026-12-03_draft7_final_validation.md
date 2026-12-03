# Draft 7 (final) validation, 2026-12-03 evening

Poster: `agu26/poster/GC33D-0415_poster_draft7_44x36.pptx` + `GC33D-0415_poster_draft7_preview.pdf`. Changelog: `agu26/poster/CHANGELOG_draft7.md`.

| Check | Result |
|---|---|
| `validate_agu_findings.py` (fresh run from committed inputs, PROJ_NETWORK=OFF) | **0 FAIL, 1 WARN, 55 OK, 5 INFO**; the 9 draft-7 checks are all OK; WARN = 4 reservoir reaches (ANA NT 75/2020, expected) |
| `robustness_checks.py` re-run inside the validator vs committed tables | `threshold_sensitivity.csv`, `spatial_assignment.csv`, `spatial_assignment_sites.csv` identical; `groundwater_trend_robustness.csv` equal to ~1e-13 mm/yr, same flags |
| `poster_preflight.py` on the PDF, 14 required phrases | **0 FAIL, 0 WARN**; all 14 phrases found |
| `test_poster_kit.py` | 33 passed |
| Column fit (builder) | spare room: left 0.24 in, centre lower left 0.33 in, centre lower right 1.05 in, right 0.39 in |
| Drafts 5 and 6 | .pptx and .pdf byte-identical to their committed versions |
| Headline numbers | unchanged (validator section 3, `expected/headline_numbers.json`) |

## Preflight

```
[INFO] Text sizes: 3441 characters; printed sizes 24.0-80.0 pt
[PASS] Page count: 1 page(s)
[PASS] Page size: 44.00 x 36.00 in (111.8 x 91.4 cm), within AGU26's 44 x 44 in maximum
[PASS] File size: 3.5 MB
[PASS] Fonts embedded: 1 font(s) in use, all embedded
[PASS] Image resolution: lowest 299 ppi at print size
[PASS] Small text: Nothing below 24 pt
[PASS] Safe margin: No text or images within 1 in of the edge
[PASS] Leftovers: No TODO/placeholder/undefined-reference text or repeated words
[PASS] Required text: Found '124 of 131 (94.7 %)'
[PASS] Required text: Found 'none below'
[PASS] Required text: Found '(no 30 % cutoff)'
[PASS] Required text: Found 'in all 5 basins under every estimator and window tested'
[PASS] Required text: Found '63–65 %'
[PASS] Required text: Found '148 of 149 keep their reach'
[PASS] Required text: Found '1:1,000,000'
[PASS] Required text: Found '(ANA 2026)'
[PASS] Required text: Found '(ANA 2020)'
[PASS] Required text: Found 'Nota Técnica nº 75/2020/SPR'
[PASS] Required text: Found 'GLDAS only partly checked'
[PASS] Required text: Found 'not confirmed sources'
[PASS] Required text: Found 'mapped reach'
[PASS] Required text: Found 'nqj5zk@virginia.edu'

0 FAIL, 0 WARN -> OK to print (review any WARNs)
```

## Validator report

Python 3.13.18, numpy 2.5.3, pandas 3.0.5

**0 FAIL, 1 WARN, 55 OK, 5 INFO**

| level | check | result |
|---|---|---|
| OK | inputs | dc_sites_basins.csv unchanged |
| OK | inputs | dc_sites_microbasin_raw.json unchanged |
| OK | inputs | ugrh_balance_gw.geojson unchanged |
| OK | inputs | states.geojson unchanged |
| OK | inputs | hydro_regions.geojson unchanged |
| OK | inputs | grace_tws_ugrh_monthly.csv unchanged |
| OK | inputs | gldas_clsm_gws_ugrh_monthly.csv unchanged |
| OK | inputs | gldas_gws_trend_2003_2024.tif unchanged |
| OK | inputs | grace_tws_trend_2003_2024.tif unchanged |
| OK | inputs | inventory unchanged: /home/claude/brazil-dc/map_explorer/data/brazilian_data_centers.csv |
| OK | run | national_hydrology_figures.py completed |
| OK | numbers | all headline numbers reproduce exactly |
| OK | tables | dc_sites_hydrology.csv: 231 rows identical |
| OK | tables | ugrh_hydrology_trends.csv: 64 rows identical |
| OK | poster | INV_ROWS: poster 235, analysis 235 |
| OK | poster | PLACED: poster 231, analysis 231 |
| OK | poster | SITE_LEVEL: poster 164, analysis 164 |
| OK | poster | COVERED: poster 149, analysis 149 |
| OK | poster | REACHES: poster 93, analysis 93 |
| OK | poster | HIGHPLUS: poster {'2020': 94, '2040': 103, '2040mc': 102}, analysis {'2020': 94, '2040': 103, '2040mc': 102} |
| OK | poster | WORSEN_2040MC: poster 22, analysis 22 |
| OK | poster | LOW_BASIN: poster 123, analysis 123 |
| OK | poster | LOW_BASIN_HIGHPLUS_2020: poster 68, analysis 68 |
| OK | poster | GWS_DECLINE_SHARE (3 dp): poster 0.858, analysis 0.858 |
| OK | poster | GWS_MEDIAN (2 dp): poster 4.13, analysis 4.13 |
| OK | poster | GWS_SIG_SITES: poster 47, analysis 47 |
| OK | poster | CAP_SITES: poster 58, analysis 58 |
| OK | poster | CAP_MEDIAN_PCT (2 dp): poster 0.08, analysis 0.08 |
| OK | poster | CAP_NO_HEADROOM: poster 17, analysis 17 |
| OK | poster | CAP_OVER_Q95: poster 5, analysis 5 |
| OK | poster | CAP_LPS_100MW (2 dp): poster 1.39, analysis 1.39 |
| OK | poster | 'improve: none': poster 0, analysis 0 |
| OK | poster | '5 Ceara reaches': poster {'CE': 5}, analysis {'CE': 5} |
| OK | poster | '58 % in the Southeast': poster 58, analysis 58 |
| OK | poster | '122 of 235 rows publish none': poster 122, analysis 122 |
| OK | poster | 'Brasilia (-12.4 +/- 4.3 mm/yr)': poster (-12.4, 4.3), analysis (-12.4, 4.3) |
| OK | poster | Table 1 Paraná (São Paulo): poster ('68', '28 of 44', '−3.4 ± 10.3'), analysis ('68', '28 of 44', '−3.4 ± 10.3') |
| OK | poster | Table 1 RJ coast (Rio): poster ('30', '18 of 18', '−2.3 ± 3.9 †'), analysis ('30', '18 of 18', '−2.3 ± 3.9 †') |
| OK | poster | Table 1 PCJ (Campinas): poster ('23', '5 of 16', '−6.3 ± 4.5 *†'), analysis ('23', '5 of 16', '−6.3 ± 4.5 *†') |
| OK | poster | Table 1 CE coast (Fortaleza): poster ('22', '12 of 12', '−0.8 ± 5.6 †'), analysis ('22', '12 of 12', '−0.8 ± 5.6 †') |
| OK | poster | Table 1 Paranaíba (Brasília): poster ('13', '1 of 7', '−12.4 ± 4.3 *'), analysis ('13', '1 of 7', '−12.4 ± 4.3 *') |
| OK | poster | Table 1 RS coast (Porto Alegre): poster ('12', '9 of 10', '−0.1 ± 4.1 †'), analysis ('12', '9 of 10', '−0.1 ± 4.1 †') |
| OK | poster | Finding 1 '124 of 131 ... none below' (higher, ranked, lower): poster (124, 131, 0), analysis (124, 131, 0) |
| OK | poster | Finding 1 '(94.7 %)': poster 94.7, analysis 94.7 |
| OK | poster | Finding 3 'in all 5 basins under every estimator and window' (basins held / basins, sites): poster (5, 5, 47), analysis (5, 5, 47) |
| OK | poster | Figure 3 'tolerances of 0-2 km' (km, rounded): poster 2, analysis 2 |
| OK | poster | Figure 3 '63-65 % at >= 30 %' (aggregate share range): poster (63, 65), analysis (63, 65) |
| OK | poster | Figure 3 '148 sites keep their reach' (inside a catchment): poster 148, analysis 148 |
| OK | poster | spatial_assignment: inside + by distance = covered at every tolerance: poster True, analysis True |
| OK | poster | Limits '29 of 149 rest on unverified coordinates': poster (29, 149), analysis (29, 149) |
| OK | poster | Methods 2 'On 4 reservoir reaches supply includes regulation': poster 4, analysis 4 |
| WARN | method | ANA bal_perc = 100*dem_acm/disp_q95 in 465 of 486 site-scenarios; the 21 others (7 sites, 4 reaches) sit on reservoir reaches: ['PCH Edgard de Souza', 'UHE Luis Eduardo Magalhães', 'UHE Paranoá'] |
| OK | method | reach classes recomputed independently from bal_perc: 0 mismatches |
| OK | method | UGRH dsclasse = class with the largest share: 192 of 192 basin-scenarios |
| OK | method | ReData cap at 0.05 L/kWh: 1.389 L/s per 100 MW |
| OK | method | months in the 2003-02..2024-09 trend window per basin: GRACE [229], GLDAS [260] |
| INFO | figures | fig_nat_surface_map_ab.png: 0.31% of pixels differ from the poster PNG |
| INFO | figures | fig_nat_groundwater_map_ab.png: 0.29% of pixels differ from the poster PNG |
| INFO | figures | fig_nat_reach_vs_basin.png: 0.64% of pixels differ from the poster PNG |
| INFO | figures | fig_nat_gw_timeseries.png: 0.54% of pixels differ from the poster PNG |
| INFO | figures | fig_nat_redata_cap.png: 0.55% of pixels differ from the poster PNG |
