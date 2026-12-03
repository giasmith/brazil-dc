# Site settings for UVA Rivanna/Afton. Copy and edit (hpc/config.local.sh is git-ignored):
#   cp hpc/config.example.sh hpc/config.local.sh && $EDITOR hpc/config.local.sh
# Every Slurm script in hpc/slurm/ sources hpc/config.local.sh if it exists, else this file.
# Nothing secret belongs here: Earth Engine credentials live in ~/.config/earthengine/, never in the repo.

# The clone of this branch: by default the repo this file sits in (works wherever you cloned it).
export BRAZIL_REPO="${BRAZIL_REPO:-$(git -C "$(dirname "${BASH_SOURCE[0]}")/.." rev-parse --show-toplevel 2>/dev/null || echo "$HOME/brazil-dc")}"
export BRAZIL_SCRATCH="${BRAZIL_SCRATCH:-/scratch/$USER/brazil-agu}"  # runs, logs, large data (scratch is purged; copy keepers to /project or /standard)
export AGU_RUNS="${AGU_RUNS:-$BRAZIL_SCRATCH/runs}"
export AGU_ENV="${AGU_ENV:-/scratch/$USER/envs/brazil-agu}"           # conda env from environment/agu-analysis.yml
export AGU_PULL_ENV="${AGU_PULL_ENV:-/scratch/$USER/envs/brazil-agu-pull}"   # from environment/agu-pull.yml
export EE_PROJECT="${EE_PROJECT:-studied-union-325415}"              # Gia's Earth Engine Cloud project (an id, not a secret)

# Large inputs copied from the Mac (DATA_MANIFEST.md). Only the re-pull jobs need them.
export BRAZIL_WATER_GPKG="${BRAZIL_WATER_GPKG:-$BRAZIL_SCRATCH/data/brazil_water.gpkg}"
export BRAZIL_TERRITORIAL_GPKG="${BRAZIL_TERRITORIAL_GPKG:-$BRAZIL_SCRATCH/data/brazil_territorial_layers.gpkg}"
# ANA's national catchment balance: unset = read remotely (/vsicurl/); or point to a local copy of the 3.9 GB file.
# export AGU_MICROBASIN_SRC="$BRAZIL_SCRATCH/data/balanco_hidrico_quantitativo_microbacia.gpkg"

mkdir -p "$AGU_RUNS" "$BRAZIL_SCRATCH/logs"
