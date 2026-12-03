#!/usr/bin/env bash
# One command for the incentive-feasibility sweep on UVA Rivanna/Afton (run from anywhere inside the repo):
#   bash hpc/run_framework.sh <your_allocation>            # 50-task array, then the summary job
#   bash hpc/run_framework.sh <your_allocation> quick      # smoke test (1 task, 2 configs, 50 draws)
# Results: $AGU_RUNS/framework_<jobid>/ (REPORT.md, summary_*.csv, baseline_robust_top_decile.png).
# Logs:    $BRAZIL_SCRATCH/logs/ifg-sweep-<jobid>_<task>.out and ifg-summary-<jobid>.out
# If a sweep task fails, the summary job waits forever (DependencyNeverSatisfied): cancel it with scancel <summary id>.
set -eo pipefail
ALLOC="${1:?usage: bash hpc/run_framework.sh <allocation> [quick]}"
MODE="${2:-full}"
cd "$(dirname "${BASH_SOURCE[0]}")/.."
source hpc/config.local.sh 2>/dev/null || source hpc/config.example.sh
mkdir -p "$BRAZIL_SCRATCH/logs" "$AGU_RUNS"

if [ "$MODE" = "quick" ]; then
  NT=1; ARR=0; QUICK=1; TIME=00:20:00
else
  NT=50; ARR=0-49; QUICK=; TIME=02:00:00
fi

JOB=$(sbatch --parsable -A "$ALLOC" --array="$ARR" -t "$TIME" --export=ALL,NT="$NT",QUICK="$QUICK" \
      -o "$BRAZIL_SCRATCH/logs/ifg-sweep-%A_%a.out" hpc/slurm/framework_sweep.slurm)
SUM=$(sbatch --parsable -A "$ALLOC" --dependency=afterok:"$JOB" --export=ALL,SWEEP_DIR="$AGU_RUNS/framework_$JOB" \
      -o "$BRAZIL_SCRATCH/logs/ifg-summary-%j.out" hpc/slurm/framework_summary.slurm)
echo "sweep array: $JOB   summary: $SUM (starts when every array task has succeeded)"
echo "watch:   squeue -u \$USER        logs: $BRAZIL_SCRATCH/logs/ifg-sweep-${JOB}_*.out"
echo "results: $AGU_RUNS/framework_$JOB/REPORT.md"
