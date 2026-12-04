# Poster GC33D-0415: changelog, draft 8 → draft 9 (2026-12-03 evening)

Files: `GC33D-0415_poster_draft9_44x36.pptx` and `GC33D-0415_poster_draft9_preview.pdf`. Drafts 5–8 unchanged.
Requested by Gia (19:16): apply the readability tips. No number, figure, dataset or research question changed; every
number on the poster is the same constant as in draft 8 and is checked by `validate_agu_findings.py`.

## What changed and why

| Where | Draft 8 | Draft 9 | Tip it applies |
|---|---|---|---|
| Top of Findings (new tinted box) | — | **94.7 %** (72 pt) "of mapped sites (124 of 131) sit on a river stretch more stressed than their basin's modal class; none less." Below: "In basins whose modal class is Low, 68 of 123 sites sit on reaches at ≥ 30 % of Q95." | A headline readable from about 10 ft; a reason to stop |
| Findings list | 4 numbered findings (the first held 68 of 123 and 124 of 131) | The box replaces finding 1; the other three are renumbered 1–3 | Same content, less repetition |
| Finding 3 (was 4) | The cap is small next to most rivers … sit on reaches already past low flow, and on 5 Ceará reaches the cap water alone exceeds it. | The cap is small beside most rivers … sit on reaches past low flow; on 5 Ceará reaches the cap alone exceeds it. | Space for the box; same content |
| Abstract, The Challenge | Basin statistics can hide stress at a site's reach. | Basin statistics can hide stress on the river stretch (reach) at a data-center site. | Plain-language gloss for "reach" |
| Methods 2 | ANA's balance (demand ÷ Q95 low flow) … On 4 reservoir reaches supply includes regulation (ANA 2020). | ANA's balance, demand ÷ Q95 (flow exceeded 95 % of the time), … Reservoir reaches (4) add regulation (ANA 2020). | Gloss for Q95; same reservoir statement, shorter |
| Methods 3 | GRACE/GRACE-FO mascons and GLDAS-2.2 with GRACE assimilation … | GRACE/GRACE-FO satellite gravity and GLDAS-2.2 (assimilates GRACE) … | Gloss for GRACE |
| ReData section | The law caps water use at 0.05 L per kWh, measured yearly: 1.39 L/s per 100 MW at full load. It limits volume, not where the water comes from. | The cap is 0.05 L/kWh, measured yearly: 1.39 L/s per 100 MW at full load. It limits volume, not source. | Space for the glosses; same content |
| Speaker notes (not printed) | build history | **Presenter notes** first: 10-second, 30-second and 2-minute versions; the county-vs-creek analogy; limits to say aloud; plain-language terms; conversation openers; what to stress for each kind of visitor; tips for standing at the board. Build history follows. | Presentation tips, kept with the file |

## Scientific notes

- **The headline is the threshold-free comparison**, already validated in draft 7 (`robustness_checks.py`,
  `threshold_sensitivity.csv`, 2020): 124 of 131 sites sit on a stretch in a higher ANA class than their basin's modal
  class, 7 the same, none lower; 18 sites in basins ANA labels intermittent have no rank (the hatched bar in Figure 3).
  It drops the 30 % cutoff but still uses ANA's class boundaries.
- **Why 94.7 % is large, and why that is the point:** a basin's modal class is set by its many small headwater streams,
  nearly always Low; data centers sit on downstream urban stretches where demand accumulates. The number therefore
  partly reflects how basin summaries are built, which is exactly the claim (basin summaries understate local stress).
  The presenter notes tell you to say this.
- "More stressed than … none less" paraphrases "in a higher ANA class … none in a lower one".
- The pasted script's "Brazil has enough water in the right places to sustainably support…" was not used: the poster
  measures stress on mapped stretches, not sustainability or supply to facilities.

## Checks

Preflight on the PDF: 0 FAIL, 0 WARN; all 9 required phrases found; nothing below 24 pt. `test_poster_kit.py`: 33
passed. Column room: left 0.24 in, centre lower left 0.33, centre lower right 1.05, right 0.06. Validator: 0 FAIL,
1 WARN (reservoir reaches, expected), 55 OK, 5 INFO. Drafts 5–8 byte-identical to their committed versions.
