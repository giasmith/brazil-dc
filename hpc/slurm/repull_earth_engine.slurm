#!/bin/bash
# Independent re-pull of the GRACE and GLDAS basin series and trend rasters from Earth Engine, into a fresh folder.
# Prerequisites (HANDOFF.md, "Earth Engine on Rivanna"):
#   * ~/.config/earthengine/credentials, made once on a login node by `earthengine authenticate --auth_mode=notebook`
#     (it prints a URL; sign in as the account that owns the project and paste the code back). Never copy credentials
#     into the repo or into job output.
#   * $BRAZIL_WATER_GPKG (the 64 ANA basins come from it), and outbound HTTPS from the compute node.
#   sbatch -A <your_allocation> hpc/slurm/repull_earth_engine.slurm
# Earth Engine does the computing server-side; this job only waits. More cores do not help: EE allows a few concurrent
# aggregations per user ("Too many concurrent aggregations" above 6 months per GLDAS request on 2026-12-03).
#SBATCH --job-name=agu-ee
#SBATCH --partition=standard
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=4G
#SBATCH --time=03:00:00
#SBATCH --output=slurm-%x-%j.out
set -eo pipefail   # not -u: conda's activate scripts read unset variables and would abort under set -u
cd "${SLURM_SUBMIT_DIR:-.}"
source hpc/config.local.sh 2>/dev/null || source hpc/config.example.sh
module purge && module load miniforge
source activate "$AGU_PULL_ENV"
export PATH="$AGU_PULL_ENV/bin:$PATH"   # the env first even if the job inherited an already-active env (sbatch exports the caller's environment)

A="$BRAZIL_REPO/analysis/national_hydrology_agu26"
OUT="$AGU_RUNS/repull_ee_${SLURM_JOB_ID:-local}"
mkdir -p "$OUT"
python "$A/pull_national_hydrology_qgis.py" --repo "$BRAZIL_REPO" --out "$OUT" --steps grace,gldas,rasters \
       --ee-project "$EE_PROJECT" --budget-s 10000
# Compare with the committed series (same layout); then, if they match, run the validator on the new inputs:
#   cp $A/{dc_sites_basins.csv,dc_sites_microbasin_raw.json,ugrh_balance_gw.geojson,states.geojson,hydro_regions.geojson} $OUT/
#   python $A/validate_agu_findings.py --inputs $OUT --run-dir $OUT/validate
echo "re-pulled into $OUT"
