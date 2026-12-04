# E01. ReData: remove the +30 % nudge from the main sweep; keep it only as a hypothetical supplement

Status: approved by Gia, 2026-12-03 19:05. Spec author: scientific lead. Implementer: Rivanna (`rivanna-experiments`).

## 1. Question and hypothesis

The main sweep should contain only terms that the statute or measured data support. Does removing the analyst-defined
regional multiplier change the main results? Expectation (not a target): the metrics of the 108 no-nudge configurations
equal those already computed in run 23868529 for `redata_nudge = 0`, because the nudge enters no other term.

## 2. Rationale (primary legal source)

Law 15.504/2026 amends Law 11.196/2005 (Planalto consolidated text,
https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2026/lei/L15504.htm, read 2026-12-03):
- Art. 11-B §1 III–IV: all electricity from "fontes renováveis ou de baixa emissão"; water-use efficiency "igual ou
  inferior a 0,05 L/kWh", assessed annually. These apply everywhere.
- Art. 11-B §7: a 20 % reduction of the commitments in §1 I and V (domestic-market supply and research spending) where
  the establishment is in the North, Northeast or Centre-West, "incluídas as respectivas áreas de abrangência" (the
  coverage areas of the regional development agencies; the article does not name them).
- Art. 11-I sole paragraph: at least 40 % of the research resources go to programmes in those regions.
- Art. 11-J sole paragraph: the PIS/Cofins and IPI benefits of Art. 11-C I–III have effect until 31 Dec 2026.

The statute lowers **obligations**; it does not make a location more attractive by a stated amount. The current
`redata_nudge = 0.3` (`run_sweep.py` line 59, applied at line 148 as T × (1 + 0.3) in `region_nne_co`) borrows a 30 %
"but-for" share from a Georgia (US) incentive study. It has no basis in Law 15.504 (also found by the 2026-12-03
novelty review, claim C7). It may stay only as an explicitly hypothetical scenario.

## 3. Inputs

`cells_r6.parquet` (committed; record SHA-256). For the supplement only: a **statutory region table** (H3 cell →
`redata_region_v2`), built by the lead from the official coverage areas of SUDAM (LC 124/2007), SUDENE (LC 125/2007)
and SUDECO (LC 129/2009) at municipality level (the complementary-law numbers are from memory: the lead verifies them
and the current coverage lists at their primary sources before building the table). Not yet delivered. The current `region_nne_co`
(`build_cells.py` lines 150–151) is state-based and misses coverage areas outside the three regions (for example
northern Minas Gerais and northern Espírito Santo in SUDENE).

## 4. Method

Main sweep: `GRID["redata_nudge"] = [0.0]` → 3 × 2 × 3 × 3 × 2 = **108 configurations** × 1,001 weight draws. Nothing
else changes. The `BASELINE` configuration is unchanged.

Supplement ("hypothetical regional attractiveness scenario", never called a ReData effect): T′ = T × (1 + m ×
`redata_region_v2`) with m = 0.3, same 108 constraint configurations and draws. Report as Δ against the main sweep,
paired by configuration and draw.

## 5. Settings and controls

Seed 20261203; Dirichlet(1,…,1) draws as now. Control: the main-sweep metrics must equal run 23868529's
`redata_nudge = 0` rows (same configuration index mapping recorded in a crosswalk table).

## 6. Required outputs

`configs_main.csv` (108 rows) and a crosswalk to the 216 original configuration IDs; the no-nudge summary tables;
for the supplement, paired Δ tables (sensitive share of T's top decile, Jaccard, Spearman) labelled
"hypothetical scenario (not statutory)"; a one-paragraph note in REPORT.md.

## 7. Validation criteria

(a) The 108 main-sweep rows reproduce run 23868529's `redata_nudge = 0` rows exactly (same seed, same code path) or
the difference is explained. (b) No output, label or figure calls the supplement a ReData or statutory effect. (c) The
supplement runs only on `redata_region_v2`, never on the state-based flag.

## 8. Limits

The statute's regional term changes compliance costs, whose effect on siting is unknown; any multiplier is an
assumption. The implementing regulation may define the coverage areas or other terms; check it before the paper.

## Compute

Main sweep: none new if run 23868529's `nudge = 0` rows are re-used for non-CV metrics; E02 recomputes them with the
corrected CV anyway. Supplement: 108 × 1,001 × ~0.16 s ≈ 4.8 CPU-h (after `redata_region_v2` exists).
