# E02. Cross-validation correction: fold independence, training-only fitting, conditional scoring of R

Status: approved in principle by Gia, 2026-12-03 19:05. **Before running:** Rivanna shows Gia the implementation diff and
the SU estimate and waits for approval. Original results (run 23868529) are preserved and reported beside the new ones.

## 1. Question and hypothesis

How well do the technical surface T and the constrained surface R rank held-out data-center locations when the
evaluation is spatially independent, fitted on training data only, and does not let excluded cells decide R's score?
Expectation, stated before the run and not a target: T's held-out scores fall somewhat once nearby training facilities
are buffered out; R's conditional scores differ from the unconditional 0.244 / 0.415 / 0.418 of run 23868529, in a
direction we do not predict.

## 2. Problems found in the current evaluation (`analysis/incentive_feasibility/run_sweep.py`)

1. **Weight selection for R degenerates to a tie-break.** Line 165 picks the draw with the highest median training
   percentile rank. In R, excluded cells are all 0 and share one tied rank whatever the weights. At the baseline 53 % of
   facilities sit in excluded cells (run 23868529), so in any fold whose training set is more than half excluded the
   training median is that tied rank for all 1,001 draws, and `np.argmax` returns draw 0 (equal weights). The fold
   table (§5.5) must report how many folds this affects. R's "fitted" weights are an artefact, and its median
   rank (0.244, IQR 0) is the tied rank of excluded land, not a measure of fit.
2. **Folds are not spatially independent.** Folds are H3 resolution-2 blocks (line 131). A check on 2026-12-03
   (`cells_r6.parquet`): in 8 of the 32 folds a training facility cell lies under 50 km from a test facility cell (as
   close as 5.6 km); these folds hold 28 of the 164 facilities. Metro areas are split across blocks, so test and
   training sites share the same neighbourhood and the same infrastructure values.
3. **Facilities are pseudo-replicated.** 164 facilities sit in 92 cells (up to 9 per cell; `fac_idx`, line 130). Each
   counts separately in the median, top-decile capture and Boyce index, so a few dense cells dominate. One fold holds
   57 of 164 (35 %).
4. **Exclusion and ranking are mixed.** R's held-out metrics combine "is the site excluded?" and "how well is it ranked
   among permitted cells?" in one number.

Checked and found sound (to be re-confirmed by a test, §7): no preprocessing uses facility locations. Factor scaling is
label-free (`build_cells.py` lines 158–180: national maximum for `f_energy`, fixed decay constants; facilities enter only
at lines 215–227 as `n_fac`); drought is rescaled by national min–max (`run_sweep.py` line 113); the percentile scale
is area-weighted over all cells (lines 73–80) and uses no facility data. Weight selection uses training facilities
only (line 165). The remaining leakage risk is in the features themselves (E03).

## 3. Rationale and literature

Spatially structured data make random or adjacent-block cross-validation optimistic, and blocks with buffers are the
usual remedy: [Roberts 2017](https://doi.org/10.1111/ecog.02881) (not read in full),
[Valavi 2018](https://doi.org/10.1111/2041-210X.13107) (not read in full; the blockCV package),
[Ploton 2020](https://doi.org/10.1038/s41467-020-18321-y) (not read in full). Leakage, information about the held-out
target reaching the model through features or preprocessing, is defined and classified in
[Kaufman 2012](https://doi.org/10.1145/2382577.2382579) (not read in full) and
[Kapoor 2023](https://doi.org/10.1016/j.patter.2023.100804) (not read in full). The continuous Boyce index is from
[Hirzel 2006](https://doi.org/10.1016/j.ecolmodel.2006.05.017) (not read in full). Counterpoint for the limits section:
[Wadoux 2021](https://doi.org/10.1016/j.ecolmodel.2021.109692) (not read in full) argue that spatial CV does not estimate
map accuracy; here the target is transfer to unseen regions, which is what blocked CV measures, and the paper should say so.

## 4. Inputs

`cells_r6.parquet` and `inputs/` (committed; record SHA-256); the 108 no-nudge configurations (E01); seed 20261203.

## 5. Method

Notation: cells i with area aᵢ; for draw k, surface Sₖ ∈ {T, R}; area-weighted mid-rank percentile Pₖ(i) as now.
Facility cells j ∈ F (92), with counts nⱼ. Feasible set Φ = {i : R-multiplier(i) > 0} for the configuration.

1. **Folds.** Blocks b = H3 res-2 parents of facility cells (32, as now). Test set Fᵦ = facility cells in b. Training set
   F₋ᵦ(D) = facility cells outside b **and farther than D km** (great-circle, cell centres) from every cell of Fᵦ.
   D ∈ {0, 50, 100} km; **D = 50 km is the proposed primary** (the factors vary over 50–100 km: `f_grid` decay 50 km,
   `f_energy` 50 km radius, `f_connect` decay 100 km). A fold whose buffered training set is empty is reported and skipped.
2. **Unit.** Primary: facility **cells** (each counts once). Secondary: facilities (weights nⱼ), for comparison with run
   23868529.
3. **T.** k*ᵦ = argmax over k of median{Pₖ(j) : j ∈ F₋ᵦ(D)}. Ties: lowest k; record the number of tied draws per fold.
   Held-out score of j ∈ Fᵦ: P_{k*ᵦ}(j).
4. **R, two separate quantities.**
   - Exclusion rate: e = share of held-out facility cells with j ∉ Φ (weight-independent; report per configuration).
   - Conditional ranking: Pᴿ|Φₖ(i) = area-weighted mid-rank percentile of Rₖ(i) **among feasible cells only**. Select
     k*ᵦ on training facility cells in Φ; score held-out cells in Φ. Report median, top-decile capture (Pᴿ|Φ ≥ 0.9) and
     Boyce on the feasible area.
   - Keep the original unconditional R metrics, computed as before, in a clearly labelled "as in run 23868529" column.
5. **Metrics.** Pool held-out scores over folds: median percentile rank, top-decile capture, continuous Boyce index
   (window 0.1, step 0.01, as now; ≥ 5 held-out cells). Add a fold table: block, test cells and facilities, training
   cells before/after the buffer, minimum test–training distance before/after, k*ᵦ for T and R, tied-draw counts.
6. **Before vs after.** One table per configuration: run 23868529 values; corrected values with D = 0, 50, 100; cells
   vs facilities. Differences reported as they are, without tuning.

## 6. Settings and controls

Seed 20261203; N_DRAWS = 1,000 + equal weights; 108 configurations (E01). Controls computed in the same job:
(a) a **random surface** (independent uniform scores per cell, 100 replicates: expected median ≈ 0.5, capture ≈ 0.1,
Boyce ≈ 0); (b) **each factor alone** (five single-factor surfaces, no weight selection), which also feed E03.

## 7. Validation criteria (all must pass before results are reported)

1. Regression: with the old code path, three configurations (IDs 0, 128, the strictest) reproduce run 23868529's CV
   values exactly.
2. Fold assertions in code: Fᵦ ∩ F₋ᵦ = ∅; every training cell is more than D km from every test cell; every facility
   cell is tested once.
3. Training-only: a unit test that permuting `n_fac` (the labels) leaves every factor, mask and percentile surface
   unchanged; weight selection reads only training rows.
4. Synthetic checks: a surface equal to the facility indicator gives capture = 1; the random-surface control gives
   capture within its Monte Carlo interval around 0.1 and Boyce near 0.
5. Determinism: two runs with the same seed give identical outputs.

## 8. Required outputs

`cv_folds.csv`, `cv_by_config_corrected.csv` (D = 0/50/100; cells and facilities; T, R-conditional, R-exclusion,
R-unconditional), `cv_before_after.csv`, `cv_controls.csv`, one figure (before vs after for the baseline and strictest
configurations, with control bands), REPORT.md section; run metadata (commit, input SHA-256, seeds, job IDs, SU).

## 9. Limits

Blocked CV measures transfer to held-out regions, not map accuracy (Wadoux 2021). With 92 facility cells, metrics are
noisy; report fold-level spread. Facilities are where firms chose to build, not where building is feasible: high
held-out scores mean the surface reproduces past choices, which may reflect the same infrastructure the model uses (E03).

## Compute

The conditional ranking adds about one percentile computation per draw: ~0.16 s × 108 × 1,001 ≈ 4.8 CPU-h for the full
no-nudge sweep; the three buffers reuse the same draws. Controls and regression ≈ 0.3 CPU-h. Total ≈ 5–6 CPU-h,
8 GB per task (as in run 23868529); Rivanna converts to SU before asking for approval.
