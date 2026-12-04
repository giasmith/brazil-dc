# Poster GC33D-0415: changelog, draft 7 → draft 8 (2026-12-03 evening)

Files: `GC33D-0415_poster_draft8_44x36.pptx` and `GC33D-0415_poster_draft8_preview.pdf`. Drafts 5, 6 and 7 (.pptx and .pdf)
are unchanged. Both corrections were approved by Gia on 2026-12-03 (19:05). No number, layout, panel or dataset changed.

## Changes

| Where | Draft 7 | Draft 8 | Why |
|---|---|---|---|
| Abstract, The Context | … ties data-center tax relief to clean power and a water cap. We list 235 sites, 58 % in the Southeast. | … ties data-center tax relief to renewable or low-emission electricity and a water cap. We list 235 sites, 58 % in the Southeast. | Law 15.504/2026 (Art. 11-B, Law 11.196/2005 as amended) requires electricity from renewable **or low-emission** sources; "clean" overstated it. A no-break space now keeps "58 %" on one line. |
| Figure 3 image, bar labels | Basin's typical reach, 2020 · Site's own reach, 2020 · Own reach, 2040 · Own reach, 2040 climate | Basin modal stress class, 2020 · Site-associated reach, 2020 · Site-associated reach, 2040 · Site-associated reach, 2040 climate | "Own" implied a confirmed water source; the basin bar shows ANA's modal class (`dsclasse`), not a reach. |
| Figure 3 caption | Basin's typical reach vs. the reach at the 149 mapped sites (colours: Fig. 1). … | Basin modal stress class vs. site-associated reach, 149 sites (colours: Fig. 1). … | Same terms as the bar labels; rest of the caption unchanged. |
| Finding 1 | … 68 of 123 sites in basins whose typical reach is Low … | … 68 of 123 sites in basins whose modal class is Low … | Same term as Figure 3 (consistency edit that follows from the relabel). |
| Slide notes | DRAFT 7 final … | DRAFT 8 … (previous notes kept below) | Record. |

## Figure 3 redraw

- Only the four label strings changed, in `analysis/national_hydrology_agu26/national_hydrology_figures.py` (the `bars`
  list of the Figure 3 block). Same size (9.9 × 5.4 in, 400 ppi, 3960 × 2160 px), colours, counts and axis.
- Re-run from the committed inputs (PROJ_NETWORK=OFF): `headline_numbers.json` identical to `expected/`; both tables
  identical in text, numbers within 1e-13 (floating-point order). The bar counts (123 / 18; 48 / 38 / 13 / 43;
  39 / 33 / 25 / 45; 40 / 35 / 21 / 46) are unchanged.
- Old image kept: `agu26/poster/figs/fig_nat_reach_vs_basin.png` (SHA-256 a7a1e533…ceb624d, used by drafts 5–7) is
  untouched. New image: `agu26/poster/figs/fig_nat_reach_vs_basin_v2.png` (SHA-256 d161f216…fad2cf), used by draft 8.
  The analysis-folder copy `analysis/national_hydrology_agu26/fig_nat_reach_vs_basin.png` now holds the relabelled
  figure (approved change to a committed output; the previous file is the same bytes as the poster's old copy and is in
  git at commit e17cdc2). `expected/poster_figures_sha256.json` records the draft-5 images and is left as history.

## Checks

- Preflight on the PDF: 0 FAIL, 0 WARN; all 9 required phrases found (including "renewable or low-emission
  electricity" and "Basin modal stress class vs. site-associated reach"); no text below 24 pt; no "clean power" left.
- `test_poster_kit.py`: 33 passed. Column room unchanged from draft 7 (left 0.24, centre lower left 0.33, right 0.39 in).
- `validate_agu_findings.py`: 0 FAIL, 1 WARN (reservoir reaches, expected), 55 OK, 5 INFO; Figure 3 fresh run vs the
  analysis-folder copy: 0.00 % of pixels differ.
- Drafts 5, 6 and 7 .pptx/.pdf byte-identical to their committed versions.

## Not changed

Figure 1 caption ("each site's mapped reach"), the Figure 3 x-axis ("Data centers with a mapped reach") and the limits
line ("Reaches are mapped, not confirmed sources") keep "mapped", which describes the matching, not the water source.
Say if you want "site-associated" there too.
