# Experiment specifications (scientific lead → Rivanna)

Written by the scientific lead on branch `hpc-agu-validation`. Rivanna implements and runs them on `rivanna-experiments`,
which the lead does not modify. Each spec states the question, rationale, inputs, method, settings and controls,
required outputs, validation criteria and limits. **No spec authorises a job by itself:** before any submission Rivanna
shows Gia the implementation diff and the SU estimate (`rivanna-su-estimator`) and waits for her explicit approval.

Common rules for every experiment
- The original national run (sweep 23868529, summary 23868530; `/scratch/nqj5zk/brazil-agu/runs/framework_23868529/`)
  is the **baseline of record**: copy it to persistent storage first and never overwrite it. Every new result is
  reported beside it ("before vs after"), never in its place.
- Inputs are the committed `analysis/incentive_feasibility/cells_r6.parquet` and `inputs/`; record their SHA-256 in each
  run folder. Record the git commit, Slurm job IDs, actual SU and every seed (`SEED = 20261203` unless a spec says
  otherwise).
- Modelled exclusion is a screening outcome, not a finding of illegality; scenario results are not causal evidence.
- Report negative and unexpected results as fully as positive ones.

| ID | Title | Status (2026-12-03) | Depends on |
|---|---|---|---|
| E01 | ReData: remove the +30 % nudge from the main sweep; hypothetical regional scenario as a supplement | Approved (Gia, 19:05). Main-sweep part ready; supplement waits for the statutory region table (lead) | — |
| E02 | Cross-validation correction: fold independence, training-only fitting, conditional scoring of R | Approved in principle (Gia, 19:05). Show diff + SU before running | E01 (main sweep = no nudge) |
| E03 | Infrastructure-leakage ablations: without internet exchanges, without substations, without both | Approved (Gia, 19:05) to prepare; run after E02 passes its validation | E02 |
| — | Legal-category re-run (prohibition / consultation / licensing trigger / precaution / unassessed) | Not yet specified: needs the lead's legal verification | lead |
| — | Weight-draw convergence | Not yet specified | — |
| — | Unassessed share | Not yet specified: needs the formal definition (lead) | lead |

Compute estimates below are CPU-hours from the measured cost of the first run (about 0.12 s per configuration ×
weight draw on one core, `run_sweep.py`); Rivanna converts them to SU with its estimator.
