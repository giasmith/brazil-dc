#!/bin/bash
# Re-run the AGU26 analysis from the committed inputs and check every poster number (minutes, 1 core).
#   sbatch -A <your_allocation> hpc/slurm/validate_agu.slurm
# Expected on 2026-12-03: 0 FAIL, 1 WARN (ANA bal_perc on 4 reservoir reaches), 5 INFO: the re-drawn figures differ
# from the poster PNGs in 0.3-0.6 % of pixels (the validator reports INFO below 2 %, WARN at 2 % or more).
#SBATCH --job-name=agu-validate
#SBATCH --partition=standard
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=8G
#SBATCH --time=00:30:00
#SBATCH --output=slurm-%x-%j.out
set -eo pipefail   # not -u: conda's activate scripts read unset variables and would abort under set -u
cd "${SLURM_SUBMIT_DIR:-.}"
source hpc/config.local.sh 2>/dev/null || source hpc/config.example.sh
module purge && module load miniforge
source activate "$AGU_ENV"
export PATH="$AGU_ENV/bin:$PATH"   # the env first even if the job inherited an already-active env (sbatch exports the caller's environment)
export PROJ_NETWORK=OFF   # conda's PROJ activation turns this ON (no proj-data); ON changes the SAD69-based ESRI:102033
                          # basin areas by up to 6e-5 vs the committed values. OFF reproduces them (found on Rivanna, job 23866269)
export MPLBACKEND=Agg

RUN="$AGU_RUNS/validate_${SLURM_JOB_ID:-local}"
status=0
python "$BRAZIL_REPO/analysis/national_hydrology_agu26/validate_agu_findings.py" --run-dir "$RUN" || status=$?

# Poster kit: 33 unit tests, and a rebuild into the run folder (never over the committed .pptx)
( cd "$BRAZIL_REPO/agu26/poster" && python -m pytest -q -p no:cacheprovider test_poster_kit.py )
python -c "import sys; sys.dont_write_bytecode=True; sys.path.insert(0, '$BRAZIL_REPO/agu26/poster'); import build_poster_hydro5 as b; print(b.build('$RUN/poster_rebuild.pptx'))"
echo "report: $RUN/validation_report.md"
exit $status
