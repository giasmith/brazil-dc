# E03. Infrastructure-leakage ablations: without internet exchanges, without substations, without both

Status: approved to prepare (Gia, 2026-12-03 19:05). Runs only after E02 passes its validation; Rivanna shows the diff
and SU estimate first. Original results preserved.

## 1. Question and hypotheses

How much of the technical surface's ability to rank held-out data-center locations comes from infrastructure that
co-locates with data centers, or exists because of them?
- H1: removing `f_connect` (distance to internet exchanges) lowers T's held-out median rank and top-decile capture.
- H2: removing `f_grid` (distance to ≥ 230 kV substations) lowers them.
- H3: removing both lowers them more than either alone.
Each is tested two-sided; a null or reversed result is reported as such.

## 2. Rationale

Evidence from the cell table (`cells_r6.parquet`, checked 2026-12-03): facility cells have median `f_connect` 0.864
against 0.061 for all cells, and median `f_grid` 0.894 against 0.191; the median facility cell is 14.6 km from an
internet exchange and 5.6 km from a ≥ 230 kV substation. In run 23868529 T placed held-out facilities at the
99.8th percentile, with top-decile capture 0.976.

Why that can be leakage rather than skill: internet exchanges are commonly housed inside data-center buildings, and
PeeringDB places each exchange at its city (`build_cells.py` lines 172–175), so `f_connect` partly encodes where data
centers already are. Substations at ≥ 230 kV are built near large loads, possibly for these facilities. This is
feature leakage in the sense of [Kaufman 2012](https://doi.org/10.1145/2382577.2382579) (not read in full) and
[Kapoor 2023](https://doi.org/10.1016/j.patter.2023.100804) (not read in full): a feature carries information about
the target that would not be available before the outcome. The novelty review (2026-12-03, claim C8) also asked for this
ablation before the validation is presented. Both factors are, however, real siting needs, so the ablation measures
**dependence**, not wrongdoing.

## 3. Inputs

`cells_r6.parquet` and `inputs/` (committed; SHA-256 recorded); E02's corrected evaluation code; 108 no-nudge
configurations (E01).

## 4. Method

Four feature sets, each with weights drawn from a Dirichlet(1,…,1) over its own factors:

| Set | Factors | k |
|---|---|---|
| FULL (reference, = E02) | energy, grid, connect, flat, developable | 5 |
| NO_IX | energy, grid, flat, developable | 4 |
| NO_SUB | energy, connect, flat, developable | 4 |
| NO_BOTH | energy, flat, developable | 3 |

Same seed (20261203), 1,000 draws + equal weights per set; the draws differ between sets because k differs (record
them). Constraint masks and R are unchanged. Evaluate every set with E02's corrected CV (D = 50 km primary; 0 and 100
as sensitivity; cells primary, facilities secondary).

Effect sizes: Δ = metric(set) − metric(FULL) for T's held-out median rank, top-decile capture and Boyce, and for R's
conditional metrics; R's exclusion rate does not depend on the factors and should not change (a check). Uncertainty: a
bootstrap over facility cells within folds (2,000 resamples, seed 20261203) for each Δ, reported as a 95 % interval.

## 5. Controls

E02's random surface and the five single-factor surfaces (in particular `f_connect` alone and `f_grid` alone). If either
alone reaches most of FULL's held-out score, that is the clearest sign of leakage.

## 6. Required outputs

`ablation_cv.csv` (set × configuration × D × unit), `ablation_delta.csv` with bootstrap intervals, `ablation_draws.csv`
(the weight draws per set), a figure of held-out capture by set with control bands, the baseline top-decile map for
each set (EPSG:5880, north arrow, scale bar), REPORT.md section; run metadata (commit, SHA-256, seeds, job IDs, SU).

## 7. Validation criteria

FULL reproduces E02's numbers exactly; R's exclusion rate is identical across sets; draws sum to 1 and have the
expected k; random-surface control as in E02; determinism with the seed.

## 8. Limits

A drop in skill after ablation shows that the model depends on co-located infrastructure; it cannot separate a real
siting driver from reverse causation. That needs a temporal test: features as they stood before each facility was built
(substation commissioning dates; PeeringDB `created` dates for exchanges), which is a separate spec if Gia wants it.
`f_developable` includes urban land, another possible proxy for existing facilities; it is not ablated here (a MapBiomas
class split would be needed, in the MapBiomas track).

## Compute

Three new feature sets × ~4.8 CPU-h (E02's per-sweep cost) ≈ 14.4 CPU-h; bootstrap and maps ≈ 0.5 CPU-h. Total
≈ 15 CPU-h, 8 GB per task, as 50-task arrays per set. Rivanna converts to SU before asking for approval.
