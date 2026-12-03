#!/bin/bash
# One array task of the incentive-feasibility sweep. Submitted by hpc/run_framework.sh (which sets the array size,
# NT and QUICK); you do not normally sbatch this file yourself. Log: $BRAZIL_SCRATCH/logs/ifg-sweep-<job>_<task>.out
#SBATCH --job-name=ifg-sweep
#SBATCH --partition=standard
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=8G
set -eo pipefail   # not -u: conda's activate scripts read unset variables and would abort under set -u
cd "${SLURM_SUBMIT_DIR:-.}"
source hpc/config.local.sh 2>/dev/null || source hpc/config.example.sh
module purge && module load miniforge
source activate "$AGU_ENV"
export PATH="$AGU_ENV/bin:$PATH"   # the env first even if the job inherited an already-active env (sbatch exports the caller's environment)
export PROJ_NETWORK=OFF   # conda's PROJ activation turns this ON (no proj-data); ON changes the SAD69-based ESRI:102033
                          # basin areas by up to 6e-5 vs the committed values. OFF reproduces them (found on Rivanna, job 23866269)
export MPLBACKEND=Agg
python -c "import h3, pyarrow, geopandas, scipy" || {
  echo "Missing packages in $AGU_ENV. Fix once on a login node:  bash hpc/setup_env.sh   (adds h3 and pyarrow)"; exit 1; }
OUT="$AGU_RUNS/framework_${SLURM_ARRAY_JOB_ID:-local}"
python analysis/incentive_feasibility/run_sweep.py --task "${SLURM_ARRAY_TASK_ID:-0}" --ntasks "${NT:-50}" ${QUICK:+--quick} --out "$OUT"
