#!/bin/bash
# Sensitivity of the headline numbers to NEAR_MAX, the farthest nearest-catchment distance accepted as a site's reach.
# The poster uses 0.005 deg (~0.5 km). This is a check, not a change of method: the poster values stay at 0.005.
#   sbatch -A <your_allocation> hpc/slurm/near_max_sensitivity.slurm
#   then: python hpc/summarize_sensitivity.py "$AGU_RUNS"/near_max_* > near_max_summary.csv
# Embarrassingly parallel: one array task per value, each ~10 s on one core.
#SBATCH --job-name=agu-nearmax
#SBATCH --partition=standard
#SBATCH --array=0-5
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=6G
#SBATCH --time=00:20:00
#SBATCH --output=slurm-%x-%A_%a.out
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:-.}"
source hpc/config.local.sh 2>/dev/null || source hpc/config.example.sh
module purge && module load miniforge
source activate "$AGU_ENV"
export MPLBACKEND=Agg

VALUES=(0 0.0025 0.005 0.0075 0.01 0.02)      # 0.02 = the search radius of the microbasin lookup (the maximum possible)
V=${VALUES[${SLURM_ARRAY_TASK_ID:-2}]}
OUT="$AGU_RUNS/near_max_${V}"
python "$BRAZIL_REPO/analysis/national_hydrology_agu26/national_hydrology_figures.py" --near-max "$V" --out "$OUT"
