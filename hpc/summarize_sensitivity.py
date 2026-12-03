"""Collect headline_numbers.json from several run folders into one CSV (one row per run).

    python hpc/summarize_sensitivity.py "$AGU_RUNS"/near_max_* > near_max_summary.csv
"""
import json
import sys
from pathlib import Path

import pandas as pd


def flat(d, prefix=""):
    out = {}
    for k, v in d.items():
        key = f"{prefix}{k}"
        if isinstance(v, dict):
            out.update(flat(v, key + "."))
        elif isinstance(v, list):
            out[key] = json.dumps(v, ensure_ascii=False)
        else:
            out[key] = v
    return out


rows = []
for d in map(Path, sys.argv[1:]):
    f = d / "headline_numbers.json"
    if f.exists():
        rows.append({"run": d.name, **flat(json.loads(f.read_text()))})
df = pd.DataFrame(rows).sort_values("near_max_deg") if rows else pd.DataFrame()
keep = [c for c in df.columns if c in ("run", "near_max_deg") or c.startswith(("sites.", "surface.high_plus.", "surface.critical.",
        "surface.worsen", "surface.basin_low", "redata."))]
df[keep].to_csv(sys.stdout, index=False)
