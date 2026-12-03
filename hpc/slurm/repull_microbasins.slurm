#!/bin/bash
# Independent re-pull of ANA's catchment balance at the 164 facility-level sites, into a fresh folder, then a diff
# against the committed dc_sites_microbasin_raw.json. Needs outbound HTTPS to metadados.snirh.gov.br from the compute
# node (test first: srun -p interactive -A <alloc> --pty curl -sI https://metadados.snirh.gov.br | head -1), or a local
# copy of the 3.9 GB GeoPackage in $AGU_MICROBASIN_SRC (download it once from a login node; see DATA_MANIFEST.md).
#   sbatch -A <your_allocation> hpc/slurm/repull_microbasins.slurm
# Deliberately serial: the lookups are I/O-bound HTTP range reads against ANA's server, and parallel workers would
# mostly add load there. With a local copy the whole step takes minutes.
#SBATCH --job-name=agu-microbasins
#SBATCH --partition=standard
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=8G
#SBATCH --time=04:00:00
#SBATCH --output=slurm-%x-%j.out
set -eo pipefail   # not -u: conda's activate scripts read unset variables and would abort under set -u
cd "${SLURM_SUBMIT_DIR:-.}"
source hpc/config.local.sh 2>/dev/null || source hpc/config.example.sh
module purge && module load miniforge
source activate "$AGU_PULL_ENV"
export PATH="$AGU_PULL_ENV/bin:$PATH"   # the env first even if the job inherited an already-active env (sbatch exports the caller's environment)

A="$BRAZIL_REPO/analysis/national_hydrology_agu26"
OUT="$AGU_RUNS/repull_${SLURM_JOB_ID:-local}"
mkdir -p "$OUT"
# The step reads the site list from <out>/dc_sites_basins.csv: start from the committed one (step 'sites' needs the
# large GeoPackages; run it separately if you want to re-check placement too).
cp "$A/dc_sites_basins.csv" "$OUT/"
python "$A/pull_national_hydrology_qgis.py" --repo "$BRAZIL_REPO" --out "$OUT" --steps microbasins --budget-s 13800

python - "$A/dc_sites_microbasin_raw.json" "$OUT/dc_sites_microbasin_raw.json" <<'EOF'
import json, math, sys
a, b = (json.load(open(p)) for p in sys.argv[1:3])
diff = [(i, s, k, a[i][s][k] if a[i][s] else None, (b.get(i, {}).get(s) or {}).get(k))
        for i in a for s in a[i] for k in (a[i][s] or {})
        if not (b.get(i, {}).get(s) or {}).get(k) == a[i][s][k]
        and not (isinstance(a[i][s][k], float) and math.isclose(a[i][s][k], (b.get(i, {}).get(s) or {}).get(k) or float("nan"), rel_tol=1e-12))]
print(f"sites committed {len(a)}, re-pulled {len(b)}; differing fields: {len(diff)}")
for d in diff[:50]:
    print("  ", d)
EOF
