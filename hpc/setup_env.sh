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
# Call the env's python by path: if this script is run from a shell where the env is already active, `module load
# miniforge` puts the base Python (3.14) first on PATH and the activation above changes nothing (seen on Rivanna).
PY="$AGU_ENV/bin/python"
# An env built before 2026-12-03 evening lacks the framework's packages; add them (setup is otherwise skipped).
# pyarrow must come from conda-forge, NOT pip: the pip wheel loads the system /lib64/libstdc++ (GLIBCXX <= 3.4.25 on
# Rivanna), after which conda's numpy cannot import (GLIBCXX_3.4.29 not found). Seen on Rivanna, job 23867704.
# mamba, not conda: conda's solve was killed by the login nodes' 6 GiB per-user cap. h3's wheel is plain C, so pip is fine.
if [ "$("$PY" -c 'import importlib.metadata as m; print((m.distribution("pyarrow").read_text("INSTALLER") or "").strip())' 2>/dev/null)" = "pip" ]; then
  "$PY" -m pip uninstall -y pyarrow
fi
"$PY" -c "import pyarrow" 2>/dev/null || mamba install -y -p "$AGU_ENV" -c conda-forge "pyarrow>=20"
"$PY" -c "import h3" 2>/dev/null || "$PY" -m pip install "h3==4.5.1"
# Import pyarrow BEFORE numpy: that order is the one that fails with a bad pyarrow (numpy first hides the problem).
"$PY" -c "import pyarrow, numpy, h3, pyarrow.parquet" || { echo "pyarrow/numpy still clash: see HANDOFF.md section 10"; exit 1; }
"$PY" - <<'EOF'
import importlib.metadata as md, sys
print("python", sys.version.split()[0])
for p in ["numpy", "pandas", "matplotlib", "geopandas", "shapely", "pyproj", "pyogrio", "tifffile", "h3", "pyarrow", "python-pptx", "pytest"]:
    print(f"  {p:12} {md.version(p)}")
EOF
echo "analysis env ready: source activate $AGU_ENV"
