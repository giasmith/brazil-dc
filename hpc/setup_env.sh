#!/usr/bin/env bash
# One-time setup on UVA Rivanna/Afton, run on a login node (conda solves need network; login nodes have it).
#   bash hpc/setup_env.sh            # analysis env only (enough to validate the poster numbers)
#   bash hpc/setup_env.sh --pull     # also the re-pull env (GDAL + earthengine-api)
set -euo pipefail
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
python - <<'EOF'
import importlib.metadata as md, sys
print("python", sys.version.split()[0])
for p in ["numpy", "pandas", "matplotlib", "geopandas", "shapely", "pyproj", "pyogrio", "tifffile", "python-pptx", "pytest"]:
    print(f"  {p:12} {md.version(p)}")
EOF
echo "analysis env ready: source activate $AGU_ENV"
