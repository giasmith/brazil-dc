#!/usr/bin/env bash
# One-time setup on UVA Rivanna/Afton, run on a login node (conda solves need network; login nodes have it).
#   bash hpc/setup_env.sh            # analysis env only (enough to validate the poster numbers)
#   bash hpc/setup_env.sh --pull     # also the re-pull env (GDAL + earthengine-api)
set -eo pipefail   # not -u: conda's activate scripts read unset variables and would abort under set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/config.local.sh" 2>/dev/null || source "$HERE/config.example.sh"

module purge
module load miniforge            # UVA's conda module (provides conda/mamba); check `module spider miniforge`

if [ ! -d "$AGU_ENV" ]; then
  conda env create -f "$BRAZIL_REPO/environment/agu-analysis.yml" -p "$AGU_ENV"
fi
if [ "${1:-}" = "--pull" ] && [ ! -d "$AGU_PULL_ENV" ]; then
  conda env create -f "$BRAZIL_REPO/environment/agu-pull.yml" -p "$AGU_PULL_ENV"
fi

source activate "$AGU_ENV"
# An env built before 2026-12-03 evening lacks the framework's packages; add them (setup is otherwise skipped).
# pip, not conda: both are self-contained wheels, and a conda solve can exceed the login nodes' 6 GiB per-user memory cap.
python -c "import h3, pyarrow" 2>/dev/null || python -m pip install "h3==4.5.1" "pyarrow>=20"
python - <<'EOF'
import importlib.metadata as md, sys
print("python", sys.version.split()[0])
for p in ["numpy", "pandas", "matplotlib", "geopandas", "shapely", "pyproj", "pyogrio", "tifffile", "h3", "pyarrow", "python-pptx", "pytest"]:
    print(f"  {p:12} {md.version(p)}")
EOF
echo "analysis env ready: source activate $AGU_ENV"
