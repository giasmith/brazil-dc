#!/usr/bin/env bash
# One command for the incentive-feasibility sweep on UVA Rivanna/Afton:
#   bash hpc/run_framework.sh <your_allocation>            # 50-task array, then the summary job
#   bash hpc/run_framework.sh <your_allocation> quick      # a 5-minute smoke test (1 task, 2 configs, 50 draws)
# Results: $AGU_RUNS/framework_<jobid>/ (REPORT.md, summary_*.csv, baseline_robust_top_decile.png).
# Run from the repo root after `bash hpc/setup_env.sh` (see README). Nothing here needs network or credentials.
set -euo pipefail
ALLOC="${1:?usage: bash hpc/run_framework.sh <allocation> [quick]}"
MODE="${2:-full}"
cd "$(dirname "${BASH_SOURCE[0]}")/.."
source hpc/config.local.sh 2>/dev/null || source hpc/config.example.sh
mkdir -p "$BRAZIL_SCRATCH/logs"
A=analysis/incentive_feasibility

if [ "$MODE" = "quick" ]; then
  NT=1; ARR=0; EXTRA="--quick"; TIME=00:20:00
else
  NT=50; ARR=0-49; EXTRA=""; TIME=02:00:00
fi

JOB=$(sbatch --parsable -A "$ALLOC" -p standard --array="$ARR" -c 1 --mem=8G -t "$TIME" \
  -J ifg-sweep -o "$BRAZIL_SCRATCH/logs/ifg-sweep-%A_%a.out" \
  --wrap "module purge; module load miniforge; source activate $AGU_ENV; export MPLBACKEND=Agg; \
          python $A/run_sweep.py --task \$SLURM_ARRAY_TASK_ID --ntasks $NT $EXTRA --out $AGU_RUNS/framework_\$SLURM_ARRAY_JOB_ID")
SUM=$(sbatch --parsable -A "$ALLOC" -p standard -c 1 --mem=16G -t 01:00:00 --dependency=afterok:"$JOB" \
  -J ifg-summary -o "$BRAZIL_SCRATCH/logs/ifg-summary-%j.out" \
  --wrap "module purge; module load miniforge; source activate $AGU_ENV; export MPLBACKEND=Agg; \
          cd $A && python summarize.py $AGU_RUNS/framework_$JOB")
echo "sweep array: $JOB   summary: $SUM (starts when the array finishes)"
echo "watch:   squeue -u \$USER"
echo "results: $AGU_RUNS/framework_$JOB/REPORT.md"
