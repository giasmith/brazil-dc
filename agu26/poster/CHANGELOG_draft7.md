# Poster GC33D-0415: changelog, draft 6 → draft 7 (final, 2026-12-03 evening)

Files: `GC33D-0415_poster_draft7_44x36.pptx` and `GC33D-0415_poster_draft7_preview.pdf`, built by
`build_poster_hydro5.py`. Drafts 5 and 6 (.pptx and .pdf) are unchanged. An earlier draft-7 build from the same evening
(commit `50856f3`) is replaced by this one and stays retrievable from git.

Scope (Gia): text swaps only. No new panels, no change to the layout, figures, Table 1, title, authors, logos, QR or
contact block, and no incentive–feasibility material. Every headline number is unchanged. All text stays at 24 pt or
larger (body 26 pt, captions and references 24 pt).

## Text changes, in poster order

| Where | Draft 6 | Draft 7 | Why |
|---|---|---|---|
| Abstract, The Challenge | A data center competes for water on one local river or aquifer, where stress can be invisible in basin statistics. | Basin statistics can hide stress at a site's reach. | Implied sourcing ("competes for water on"); space |
| Abstract, The Objective | Compare each site's own river with its basin, … | Compare each site's mapped reach with its basin, … | Mapped, not confirmed, reach |
| Methods 1 | 231 of 235 inventory rows placed; … 149 inside ANA's mapped catchments (93 distinct reaches). | 231 of 235 rows placed; … 149 inside ANA's catchments (93 reaches). | Space; same content |
| Methods 2 | Surface water: ANA's balance, demand as a share of Q95 low flow, by catchment and basin (2020, 2040, 2040 climate). Low < 5, … Critical > 100 %, recomputed from ANA's balance. | Surface water: ANA's balance (demand ÷ Q95 low flow) per catchment and basin, 2020, 2040 and 2040 climate; classes recomputed: Low < 5, … Critical > 100 %. On 4 reservoir reaches supply includes regulation (ANA 2020). | Cites ANA's technical note for reservoir reaches |
| Methods 3 | … 2003–2024, via Earth Engine. … | … 2003–2024. … | Space ("via Earth Engine" is a tool, not a method) |
| Methods 4 (new) | — | Checks: numbers reproduced exactly (macOS, Rivanna); re-pulled ANA and GRACE data matched; GLDAS only partly checked. | Reproducibility, without overstating GLDAS (see note 1) |
| Figure 5 caption | Cap water as a share of each reach's low flow, … | Cap water as a share of reach low flow, … | Space |
| Limits, line 1 | Sites may draw on utilities that import water from other basins. | Reaches are mapped, not confirmed sources (water may be imported); 29 of 149 rest on unverified coordinates. | Mapped vs confirmed source; individual assignment depends on coordinates |
| Limits, line 2 | Published MW mix IT and facility power; 122 of 235 rows publish none. | MW figures mix IT and site power; 122 of 235 lack one. | Space; same content |
| Limits, line 4 (new) | — | ANA advises against local use of its 1:1,000,000 balance (ANA 2026). | Cartographic scale, cited (see note 4) |
| Figure 1 caption | Surface-water stress, 2040 climate scenario. … Dots: each site's own reach. … | Surface-water stress, 2040 climate. … Dots: each site's mapped reach. … | Mapped reach; length kept at 4 lines |
| Figure 3 caption | The 149 sites with a mapped reach: their basin's typical reach vs. their own (colours as in Figure 1). | Basin's typical reach vs. the reach at the 149 mapped sites (colours: Fig. 1). Match tolerances of 0–2 km give 63–65 % at ≥ 30 % (2020); 148 of 149 keep their reach. | Spatial robustness: aggregate share and individual assignment, separately |
| Finding 1 | Basin averages hide local stress: 123 sites sit in basins whose typical reach is Low, yet 68 draw on reaches already at ≥ 30 % of Q95. | Basin averages hide stress: 68 of 123 sites in basins whose typical reach is Low map to reaches at ≥ 30 % of Q95. On ANA's classes (no 30 % cutoff), 124 of 131 (94.7 %) sit above their basin's class, none below. | Threshold-free comparison; "draw on" replaced |
| Finding 2 | … 94 of 149 sites are at ≥ 30 % of Q95 in 2020, … | … 94 of 149 sites are on reaches at ≥ 30 % of Q95 in 2020, … | The reach, not the site, carries the stress |
| Finding 3 | Groundwater fell beyond 2 SE beneath 47 sites, most steeply around Brasília (−12.4 ± 4.3 mm/yr). | … (−12.4 ± 4.3 mm/yr), in all 5 basins under every estimator and window tested. | Groundwater robustness |
| Figure 4 caption | Storage anomalies from 2004–2009, 12-month means, in the six basins with the most sites (count in brackets). Trend: groundwater, mm/yr ± 2 SE. | Anomalies vs 2004–2009, 12-month means, six basins with most sites (count). Trend: groundwater mm/yr ± 2 SE. | Space; same content |
| References | 5 entries | + ANA (2020). Nota Técnica nº 75/2020/SPR. SNIRH. | Source for the reservoir sentence |
| Slide notes | DRAFT 6 … | DRAFT 7 final … | Record of this change |

Unchanged: title band, authors and affiliations, Figures 1–5 (images), Figure 2 caption, Table 1 and its footnote,
ReData body text, the GRACE limit line, Finding 4, the QR code and contact block, the logo band.

## New numbers and where each comes from

Each is a constant in `build_poster_hydro5.py` and is checked by `validate_agu_findings.py` (section `check_robustness`)
against a fresh run of `analysis/national_hydrology_agu26/robustness_checks.py`.

| Poster text | Constant | Source table (`validation/robustness_2026-12-03/`) | Value |
|---|---|---|---|
| 124 of 131 (94.7 %) … none below | `CLASS_HIGHER, CLASS_RANKED, CLASS_LOWER, CLASS_PCT` | `threshold_sensitivity.csv`, rule "reach class vs basin typical class", 2020 (`sites` = higher, `covered` = ranked, `basin_low_hits` = lower) | 124, 131, 0; 94.66 → 94.7 |
| in all 5 basins under every estimator and window tested | `GW_ROBUST_BASINS`, `GWS_SIG_SITES` | `groundwater_trend_robustness.csv`: every poster-significant basin with sites keeps `sig_decline` in all 8 checks | 5 of 5 basins; 47 sites (PCJ 23, Paranaíba 13, São Francisco 6, Grande 3, Tocantins-Araguaia 2) |
| Match tolerances of 0–2 km give 63–65 % | `NEAR_KM, NEAR_SHARE_RANGE` | `spatial_assignment.csv` (from the committed NEAR_MAX sensitivity run) | 0–0.02° = 0–2.2 km; 63.5, 63.5, 63.1, 63.3, 63.8, 64.6 % |
| 148 of 149 keep their reach | `INSIDE_SITES` | `spatial_assignment.csv`, `spatial_assignment_sites.csv` | 148 inside a catchment; inside + distance-matched = covered at every tolerance |
| 29 of 149 rest on unverified coordinates | `UNVERIFIED_COVERED` | `dc_sites_hydrology.csv` (placement "as recorded (unverified)") | 29 |
| On 4 reservoir reaches | `RES_REACHES` | `dc_sites_microbasin_raw.json` (reaches with `nmres` where `bal_perc` ≠ 100·dem/Q95) | 4 reaches, 7 sites |

## Scientific notes (read before presenting)

1. **"Byte for byte" is true for part of the re-download only** (`validation/2026-12-03_mac_qgis_repull_check.md`). ANA's
   basin files (`dc_sites_basins.csv`, the three GeoJSON exports) were byte-identical; ANA's catchment values were
   compared field by field (0 differing fields in 164 sites × 3 scenarios); **GRACE matched to a maximum difference of
   7e-15 cm, not byte for byte**; GLDAS was checked for 24 months only (2003-02 to 2005-01). The poster therefore says
   "matched" and "GLDAS only partly checked". The headline numbers were computed on macOS and reproduced exactly on
   Rivanna (jobs 23867060, 23868229) and in a Linux container; the validator itself has not been run on macOS.
2. **What 94.7 % does and does not remove.** The class comparison drops the single 30 % cutoff but still uses ANA's
   class boundaries (5, 30, 70, 100 %). 18 sites sit in basins whose typical class ANA labels intermittent, which has no
   rank, so the denominator is 131 of 149; 7 sites are in the same class as their basin.
3. **Aggregate vs individual spatial stability.** The 63–65 % is an aggregate share across NEAR_MAX 0–0.02°. Individually,
   148 of the 149 sites lie inside a catchment, so no tolerance changes their reach; only BRDC-0001 (RS, 0.0038°) depends
   on it, and 12 coastal sites join at 0.02°. Whether each facility's mapped reach is right depends on its coordinates
   (29 of 149 unverified), which no tolerance test addresses. One site (BRDC-0193, ES) has a nearest catchment at
   0.027°, outside every tolerance tested, because the search box is square (±0.02°).
4. **Scale citation.** ANA's metadata record for "Balanço Hídrico Quantitativo" (the record that hosts both the UGRH and
   the catchment GeoPackages) gives the scale as 1:1,000,000 and says the data are "não sendo recomendável para
   aplicação em escala local" (municipalities and small basins as examples). The record's description dates from the
   2016 release; it is the only ANA statement of scale for these files. Cited on the poster as (ANA 2026), the existing
   dataset reference.
5. **Reservoir reaches** (ANA 2020, Nota Técnica nº 75/2020/SPR): below dams, supply is the reservoir's minimum release
   plus the reach's incremental Q95; in regularisation reservoirs it is the 95 %-guarantee regularisation potential.
   So `bal_perc` ≠ 100·dem/Q95 on 4 reaches (7 sites) by design; the poster uses ANA's `bal_perc`.
6. **Groundwater checks:** the three error estimators (Newey–West lag 12 and 24; moving-block bootstrap with 12-, 24-
   and 36-month blocks) were run on the poster's window; the two other windows (2005 start; all months to 2026-09) used
   the poster's AR(1) estimator. Each of the 8 checks keeps all 5 basins significant. Re-running the checks gives trend
   differences of about 1e-13 mm/yr (floating-point order); no significance flag changes.
7. **Not changed, for Gia to decide:** the bar labels inside the Figure 3 image still read "Site's own reach, 2020",
   "Own reach, 2040" and "Own reach, 2040 climate". Changing them means redrawing a committed figure with
   `national_hydrology_figures.py` (and updating the validator's reference image), so it was left as is; the caption now
   says "the reach at the 149 mapped sites".

## Print-ready PDF

`GC33D-0415_poster_draft7_preview.pdf` is a LibreOffice render: 44 × 36 in, one page, all fonts embedded, every text
24 pt or larger, lowest image 299 ppi, preflight 0 FAIL / 0 WARN. Franklin Gothic is not available here, so the PDF
uses Source Sans 3 (embedded as Type 3). For the exact typeface, export the print PDF from PowerPoint on the Mac
(File → Export → PDF, best quality), and run `python poster_preflight.py <that.pdf>` on it.
