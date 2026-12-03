#!/bin/bash
# Summary of a finished incentive-feasibility sweep. Submitted by hpc/run_framework.sh with SWEEP_DIR set; to re-run
# by hand:  sbatch -A <alloc> --export=ALL,SWEEP_DIR=$AGU_RUNS/framework_<jobid> hpc/slurm/framework_summary.slurm
#SBATCH --job-name=ifg-summary
#SBATCH --partition=standard
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=16G
#SBATCH --time=01:00:00
set -eo pipefail   # not -u: conda's activate scripts read unset variables and would abort under set -u
cd "${SLURM_SUBMIT_DIR:-.}"
source hpc/config.local.sh 2>/dev/null || source hpc/config.example.sh
module purge && module load miniforge
source activate "$AGU_ENV"
export PATH="$AGU_ENV/bin:$PATH"   # the env first even if the job inherited an already-active env (sbatch exports the caller's environment)
export PROJ_NETWORK=OFF   # conda's PROJ activation turns this ON (no proj-data); ON changes the SAD69-based ESRI:102033
                          # basin areas by up to 6e-5 vs the committed values. OFF reproduces them (found on Rivanna, job 23866269)
export MPLBACKEND=Agg
python analysis/incentive_feasibility/summarize.py "${SWEEP_DIR:?set SWEEP_DIR to the sweep folder}"
echo "report: $SWEEP_DIR/REPORT.md"
