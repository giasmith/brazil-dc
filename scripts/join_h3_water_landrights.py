"""Join ANA water layers and land-rights layers onto the Phase 1 H3 cells (Ceará case study).

Writes a NEW table keyed by h3_id; the Phase 1 baseline itself is never modified:
    clean_data/sovereign_compute_nexus/phase1_h3_water_landrights.csv
    clean_data/sovereign_compute_nexus/phase1_h3_water_landrights_summary.json   (null counts, layer status, inputs)

Run (any Python with geopandas + h3 + pyogrio; no QGIS):
    python scripts/join_h3_water_landrights.py                       # all layers that exist
    python scripts/join_h3_water_landrights.py --inspect             # list layers and fields, join nothing

Inputs (defaults under clean_data/, override with flags):
    cells       sovereign_compute_nexus/phase1_h3_baseline.csv     (needs h3_id; uses outside_state_boundary if present)
    water       water/brazil_water.gpkg                            (scripts/pull_brazil_water.py)
    territorial brazil_territorial_layers.gpkg                     (municipalities, for the ANATEL join)
    land rights land_rights/land_rights.gpkg + land_rights/anatel_backhaul.csv  (scripts/pull_land_rights.py)

Rules (each one is an edge case found on 2026-12-04):
 1. CRS: every layer is reprojected explicitly. Areas and shares in ESRI:102033 (South America Albers, equal-area, as in
    the AGU work); the catchment NEAR_MAX test in the layer's own degrees (EPSG:4674), exactly as the AGU pipeline does.
 2. A cell gets the attributes of the polygon covering the LARGEST part of it (not the polygon under its centre), and
    records that polygon's share (`<p>_share`), the share covered by any polygon of the layer (`<p>_cover`, overlaps
    dissolved so they are not double counted) and the number of polygons touching it (`<p>_n`).
 3. A cell no polygon touches gets NULL attributes, never 0, and a status: `offshore` if the cell lies wholly outside
    the state boundary, else `no_polygon`. A 0 would read as "no stress" or "no recharge".
 4. ANA catchments (microbasin balance): if no catchment touches a cell, the nearest catchment within NEAR_MAX = 0.005°
    of the cell centre is used (status `nearest`, distance in `<p>_nearest_deg`); beyond that the cell is
    `not_covered`. Classes are recomputed from bal_perc with ANA's thresholds (as in the AGU poster); NaN stays NaN.
 5. Land-rights overlaps are flags and shares only: `hard_exclusion` is NOT changed (that is a method decision for Gia).
 6. ANATEL backhaul is a municipality table: joined through the cell's majority municipality on the 7-digit IBGE code
    (6-digit codes are matched on the first 6 digits). Offshore cells have no municipality and stay NULL.
"""
from __future__ import annotations

import argparse
import json
import warnings
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import pyogrio
from shapely.geometry import Polygon
from shapely.validation import make_valid

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "clean_data"
AREA_CRS = "ESRI:102033"          # South America Albers Equal Area Conic
NEAR_MAX = 0.005                  # degrees, same rule as analysis/national_hydrology_agu26 (do not change here)
SCEN = ("2020", "2040", "2040mc")
CLASSES = ["Low", "Medium", "High", "Very high", "Critical"]

# (prefix, gpkg layer, attribute fields or None for all, kind). kind: majority | catchment | cover | points
WATER_LAYERS = [
    ("rhi", "surface_hydrographic_regions", ["RHI_SG", "RHI_NM"], "majority"),
    ("uph", "surface_water_planning_units_uph", None, "majority"),
    *[(f"ugrh_{s}", f"surface_water_balance_ugrh_{s}",
       ["cdugf", "nmugf", "dsclasse", "baixo", "moderado", "alto", "muito_alto", "critico", "intermitente"], "majority")
      for s in SCEN],
    *[(f"mb_{s}", f"surface_water_balance_microbasin_{s}_ceara",
       ["cotrecho", "cobacia", "noriocomp", "nmres", "disp_q95", "dem_acm", "bal_perc", "classe"], "catchment")
      for s in SCEN],
    ("ish_2017", "surface_water_security_index_2017_ceara", None, "majority"),
    ("ish_2035", "surface_water_security_index_2035_ceara", None, "majority"),
    ("waterbody", "surface_water_bodies_2019", [], "cover"),
    ("gw_direct", "groundwater_availability_ugrh_direct_recharge", None, "majority"),
    ("gw_exploit", "groundwater_availability_ugrh_exploitable_recharge", None, "majority"),
    ("aquifer", "groundwater_aquifer_systems_outcrop", None, "majority"),
    ("hydrogeo", "groundwater_hydrogeological_domains", None, "majority"),
    ("aqavail_porous", "groundwater_aquifer_availability_porous", None, "majority"),
    ("aqavail_karst", "groundwater_aquifer_availability_karst", None, "majority"),
    ("aqavail_fractured", "groundwater_aquifer_availability_fractured", None, "majority"),
    ("wells", "groundwater_wells_siagas_gwdbrazil", [], "points"),
]
LAND_LAYERS = [
    ("quilombola", "quilombola_incra", None, "majority"),
    ("isa", "isa_territories", None, "majority"),
]


# ----------------------------------------------------------------------------------------------------- helpers
def cell_polygon(h3mod, cell: str) -> Polygon:
    ring = h3mod.cell_to_boundary(cell)                       # (lat, lon) pairs, h3 >= 4
    return Polygon([(lon, lat) for lat, lon in ring])


def load_cells(path: Path) -> gpd.GeoDataFrame:
    import h3
    df = pd.read_csv(path, dtype={"h3_id": str})
    if df["h3_id"].duplicated().any():
        raise SystemExit(f"{path}: duplicated h3_id values: {df.loc[df.h3_id.duplicated(), 'h3_id'].head().tolist()}")
    bad = [c for c in df["h3_id"] if not h3.is_valid_cell(c)]
    if bad:
        raise SystemExit(f"{path}: {len(bad)} invalid H3 ids, e.g. {bad[:3]}")
    keep = ["h3_id"] + [c for c in ("outside_state_boundary", "state_code") if c in df.columns]
    g = gpd.GeoDataFrame(df[keep].copy(), geometry=[cell_polygon(h3, c) for c in df["h3_id"]], crs="EPSG:4326")
    if "outside_state_boundary" in g:
        g["outside_state_boundary"] = g["outside_state_boundary"].astype(str).str.lower().eq("true")
    else:
        g["outside_state_boundary"] = False
    return g


def read_layer(path: Path, layer: str, cells: gpd.GeoDataFrame, fields) -> gpd.GeoDataFrame | None:
    """Read only features near the cells (bbox in the layer's own CRS, padded by 0.03 deg for NEAR_MAX)."""
    if not path.exists() or layer not in {n for n, _ in pyogrio.list_layers(path)}:
        return None
    info = pyogrio.read_info(path, layer=layer)
    crs = info["crs"] or "EPSG:4674"                          # ANA layers are SIRGAS 2000; say so if CRS is missing
    if not info["crs"]:
        warnings.warn(f"{layer}: no CRS in file, assuming EPSG:4674")
    xmin, ymin, xmax, ymax = cells.to_crs(crs).total_bounds
    pad = 0.03 if gpd.GeoSeries([], crs=crs).crs.is_geographic else 3000
    cols = None if fields is None else [f for f in fields if f in info["fields"]]
    missing = [] if fields is None else [f for f in fields if f not in info["fields"]]
    if missing:
        warnings.warn(f"{layer}: fields not found and skipped: {missing}")
    g = pyogrio.read_dataframe(path, layer=layer, columns=cols, bbox=(xmin - pad, ymin - pad, xmax + pad, ymax + pad))
    if g.crs is None:
        g = g.set_crs(crs)
    g = g[g.geometry.notna() & ~g.geometry.is_empty].copy()
    g["geometry"] = g.geometry.apply(lambda x: x if x.is_valid else make_valid(x))
    g["_fid"] = np.arange(len(g))
    return g


def polygon_join(cells: gpd.GeoDataFrame, layer: gpd.GeoDataFrame, prefix: str, fields) -> pd.DataFrame:
    """Majority-area polygon per cell plus cover share; NULL + status where nothing touches the cell."""
    c = cells[["h3_id", "outside_state_boundary", "geometry"]].to_crs(AREA_CRS)
    c["_cell_area"] = c.area
    attrs = [f for f in layer.columns if f not in ("geometry", "_fid")] if fields is None else \
            [f for f in fields if f in layer.columns]
    lay = layer[attrs + ["_fid", "geometry"]].to_crs(AREA_CRS)
    lay = lay[lay.geom_type.isin(["Polygon", "MultiPolygon", "GeometryCollection"])]
    pieces = gpd.overlay(c[["h3_id", "_cell_area", "geometry"]], lay, how="intersection", keep_geom_type=True)
    pieces["_a"] = pieces.area
    pieces = pieces[pieces["_a"] > 0]
    out = c[["h3_id", "outside_state_boundary", "_cell_area"]].copy()
    if len(pieces):
        best = (pieces.sort_values(["h3_id", "_a", "_fid"], ascending=[True, False, True])
                .drop_duplicates("h3_id").set_index("h3_id"))
        cover = pieces[["h3_id", "geometry"]].dissolve(by="h3_id").area          # overlaps counted once
        n = pieces.groupby("h3_id")["_fid"].nunique()
        out = out.join(best[attrs + ["_a"]], on="h3_id")
        out[f"{prefix}_share"] = out["_a"] / out["_cell_area"]
        out[f"{prefix}_cover"] = out["h3_id"].map(cover).fillna(0) / out["_cell_area"]
        out[f"{prefix}_n"] = out["h3_id"].map(n).fillna(0).astype(int)
        out = out.drop(columns="_a")
    else:
        for a in attrs:
            out[a] = np.nan
        out[f"{prefix}_share"] = np.nan; out[f"{prefix}_cover"] = 0.0; out[f"{prefix}_n"] = 0
    hit = out[f"{prefix}_n"] > 0
    out[f"{prefix}_status"] = np.where(hit, "matched", np.where(out["outside_state_boundary"], "offshore", "no_polygon"))
    out = out.rename(columns={a: f"{prefix}_{a}" for a in attrs})
    return out.drop(columns=["outside_state_boundary", "_cell_area"])


def ana_class(q95, bal) -> object:
    """ANA thresholds on bal_perc (same as national_hydrology_figures.cls_from) but NaN-safe: a NaN bal_perc would
    otherwise fail every '<' test and fall through to 'Critical'."""
    if q95 is None or bal is None or pd.isna(q95) or pd.isna(bal):
        return None
    if q95 == 0:
        return "Intermittent"
    return "Low" if bal < 5 else "Medium" if bal < 30 else "High" if bal < 70 else "Very high" if bal <= 100 else "Critical"


def catchment_join(cells: gpd.GeoDataFrame, layer: gpd.GeoDataFrame, prefix: str, fields, near_max: float) -> pd.DataFrame:
    out = polygon_join(cells, layer, prefix, fields)
    out[f"{prefix}_nearest_deg"] = np.nan
    miss = out[f"{prefix}_status"].ne("matched")
    if miss.any():
        # Distance in the layer's own degrees, exactly as the AGU pipeline measured it for coastal sites.
        cen = cells.loc[cells.h3_id.isin(out.loc[miss, "h3_id"]), ["h3_id", "geometry"]].copy()
        cen["geometry"] = cen.to_crs(AREA_CRS).centroid.to_crs(cells.crs)   # true centre, not a degree-space one
        cen = cen.to_crs(layer.crs)
        attrs = [f for f in fields if f in layer.columns]
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)          # geographic CRS on purpose (degrees rule)
            near = gpd.sjoin_nearest(cen, layer[attrs + ["geometry"]], how="left", distance_col="_d")
        near = near.sort_values("_d").drop_duplicates("h3_id").set_index("h3_id")   # ties: one catchment per cell
        for h in near.index:
            d = near.at[h, "_d"]
            i = out.index[out.h3_id.eq(h)][0]
            if pd.notna(d) and d <= near_max:
                for a in attrs:
                    out.at[i, f"{prefix}_{a}"] = near.at[h, a]
                out.at[i, f"{prefix}_status"] = "nearest"
            elif out.at[i, f"{prefix}_status"] != "offshore":
                out.at[i, f"{prefix}_status"] = "not_covered"
            out.at[i, f"{prefix}_nearest_deg"] = d
    q, b = f"{prefix}_disp_q95", f"{prefix}_bal_perc"
    for col in (q, b):
        if col in out:
            out[col] = pd.to_numeric(out[col], errors="coerce")
    if q in out and b in out:
        out[f"{prefix}_class"] = [ana_class(x, y) for x, y in zip(out[q], out[b])]
        out[f"{prefix}_high_plus"] = pd.array([None if k is None or pd.isna(k) else k in ("High", "Very high", "Critical")
                                               for k in out[f"{prefix}_class"]], dtype="boolean")
    c = f"{prefix}_classe"
    if c in out:
        # ANA's own label, kept as a flag (Gia, 2026-12-04): ANA stores Q95 = 5e-5 (not 0) on intermittent catchments,
        # so the class stays Critical under the AGU rule; this flag lets later phases filter or down-weight them.
        lab = out[c].map(lambda v: None if v is None or pd.isna(v) else str(v).strip().lower())   # values end in '\n'
        out[c] = lab
        # explicit object array: Series.map on a string dtype turns a missing label into False, not NULL
        out[f"{prefix}_ana_intermittent"] = pd.array([None if v is None or pd.isna(v) else v == "intermitente"
                                                      for v in lab], dtype="boolean")
    return out


def point_join(cells: gpd.GeoDataFrame, layer: gpd.GeoDataFrame, prefix: str) -> pd.DataFrame:
    pts = layer[layer.geom_type.isin(["Point", "MultiPoint"])][["geometry"]].to_crs(cells.crs)
    hits = gpd.sjoin(pts, cells[["h3_id", "geometry"]], how="inner", predicate="within")
    out = cells[["h3_id"]].copy()
    out[f"{prefix}_count"] = out["h3_id"].map(hits.groupby("h3_id").size()).fillna(0).astype(int)
    return out


def municipality_join(cells, territorial: Path) -> pd.DataFrame | None:
    if not territorial.exists():
        return None
    m = pyogrio.read_dataframe(territorial, layer="all_layers", where="source_layer = 'municipalities'",
                               bbox=tuple(cells.to_crs("EPSG:4674").total_bounds + np.array([-0.1, -0.1, 0.1, 0.1])))
    code = next((c for c in ("code_muni", "CD_MUN", "cd_mun") if c in m.columns), None)
    if code is None:
        raise SystemExit(f"no municipality code field in {territorial}; fields: {list(m.columns)}")
    m["muni_code7"] = m[code].map(norm_ibge)
    m["_fid"] = np.arange(len(m))
    name = next((c for c in ("name_muni", "NM_MUN") if c in m.columns), None)
    keep = ["muni_code7"] + ([name] if name else [])
    out = polygon_join(cells, m, "muni", keep)
    return out.rename(columns={"muni_muni_code7": "muni_code7", f"muni_{name}": "muni_name"} if name else
                      {"muni_muni_code7": "muni_code7"})


def norm_ibge(v) -> str | None:
    """IBGE municipality code as a 7-digit string. Floats from CSVs ('2304400.0') and ints are normalised;
    a 6-digit code (no check digit) is kept as 6 digits and matched on prefix later."""
    if v is None or (isinstance(v, float) and np.isnan(v)) or str(v).strip() in ("", "nan", "<NA>"):
        return None
    s = str(v).strip()
    if s.endswith(".0"):
        s = s[:-2]
    s = "".join(ch for ch in s if ch.isdigit())
    return s if len(s) in (6, 7) else None


def read_table(path: Path) -> pd.DataFrame:
    """ANATEL CSVs are often ';'-separated and latin-1 or UTF-8 with BOM: sniff instead of guessing."""
    for enc in ("utf-8-sig", "latin-1"):
        try:
            return pd.read_csv(path, sep=None, engine="python", encoding=enc, dtype=str)
        except UnicodeDecodeError:
            continue
    raise SystemExit(f"cannot decode {path}")


def backhaul_join(muni: pd.DataFrame, path: Path, code_col: str | None) -> tuple[pd.DataFrame, dict]:
    t = read_table(path)
    if code_col is None:
        cands = [c for c in t.columns if "ibge" in c.lower() or "cod_mun" in c.lower() or "código" in c.lower()]
        if len(cands) != 1:
            raise SystemExit(f"pick the IBGE code column with --backhaul-code-col; candidates {cands}, all {list(t.columns)}")
        code_col = cands[0]
    t["_code"] = t[code_col].map(norm_ibge)
    info = {"rows": len(t), "code_col": code_col, "rows_without_code": int(t["_code"].isna().sum()),
            "duplicated_codes": int(t["_code"].dropna().duplicated().sum())}
    if info["duplicated_codes"]:
        # One municipality, several rows (e.g. one per operator or year): keep all of them visible, joined with ' | '.
        t = t.groupby("_code", as_index=False).agg(lambda s: " | ".join(sorted({str(x) for x in s.dropna()})))
    t = t.drop(columns=code_col)                              # the normalised code is kept as muni_code7
    vals = [c for c in t.columns if c != "_code"]
    t = t.rename(columns={c: f"backhaul_{c}" for c in vals})
    t7 = t[t["_code"].str.len() == 7].set_index("_code")
    t6 = t[t["_code"].str.len() == 6].set_index("_code")
    out = muni[["h3_id", "muni_code7"]].copy()
    rows = []
    for code in out["muni_code7"]:
        if code is None or pd.isna(code):
            rows.append({}); continue
        if code in t7.index:
            rows.append(t7.loc[code].to_dict())
        elif code[:6] in t6.index:
            rows.append(t6.loc[code[:6]].to_dict())
        else:
            rows.append({})
    add = pd.DataFrame(rows, index=out.index)
    out = pd.concat([out, add], axis=1)
    out["backhaul_status"] = np.where(out["muni_code7"].isna(), "no_municipality",
                                      np.where(add.notna().any(axis=1) if len(add.columns) else False, "matched", "municipality_not_in_table"))
    return out.drop(columns="muni_code7"), info


# ----------------------------------------------------------------------------------------------------- main
def parse_args():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--cells", type=Path, default=CLEAN / "sovereign_compute_nexus" / "phase1_h3_baseline.csv")
    p.add_argument("--water", type=Path, default=CLEAN / "water" / "brazil_water.gpkg")
    p.add_argument("--territorial", type=Path, default=CLEAN / "brazil_territorial_layers.gpkg")
    p.add_argument("--land", type=Path, default=CLEAN / "land_rights" / "land_rights.gpkg")
    p.add_argument("--backhaul", type=Path, default=CLEAN / "land_rights" / "anatel_backhaul.csv")
    p.add_argument("--backhaul-code-col", default=None)
    p.add_argument("--near-max", type=float, default=NEAR_MAX)
    p.add_argument("--out", type=Path, default=CLEAN / "sovereign_compute_nexus" / "phase1_h3_water_landrights.csv")
    p.add_argument("--inspect", action="store_true", help="list layers and fields of the inputs, join nothing")
    return p.parse_args()


def main():
    a = parse_args()
    if a.out.resolve() == a.cells.resolve() or a.out.name.startswith("phase1_h3_baseline"):
        raise SystemExit("--out would overwrite the Phase 1 baseline; choose another name")
    if a.inspect:
        for path in (a.water, a.land, a.territorial):
            if path.exists():
                for name, gt in pyogrio.list_layers(path):
                    i = pyogrio.read_info(path, layer=name)
                    print(f"{path.name}:{name} [{gt}] n={i['features']} crs={i['crs']} fields={list(i['fields'])}")
            else:
                print("missing:", path)
        return
    cells = load_cells(a.cells)
    out = cells[["h3_id"]].copy()
    summary = {"cells": len(cells), "offshore_cells": int(cells.outside_state_boundary.sum()), "near_max_deg": a.near_max,
               "area_crs": AREA_CRS, "inputs": {k: str(v) for k, v in vars(a).items() if isinstance(v, Path)}, "layers": {}}
    for src, specs in ((a.water, WATER_LAYERS), (a.land, LAND_LAYERS)):
        for prefix, layer, fields, kind in specs:
            g = read_layer(src, layer, cells, fields)
            if g is None:
                summary["layers"][prefix] = {"layer": layer, "status": "missing from " + src.name}
                print(f"skip {prefix}: {layer} not in {src.name}")
                continue
            if kind == "catchment":
                j = catchment_join(cells, g, prefix, fields, a.near_max)
            elif kind == "points":
                j = point_join(cells, g, prefix)
            else:
                j = polygon_join(cells, g, prefix, fields)
                if kind == "cover":
                    j = j[["h3_id", f"{prefix}_cover", f"{prefix}_n", f"{prefix}_status"]]
            out = out.merge(j, on="h3_id", how="left", validate="one_to_one")
            st = j[f"{prefix}_status"].value_counts().to_dict() if f"{prefix}_status" in j else {}
            summary["layers"][prefix] = {"layer": layer, "features_read": len(g), "status_counts": st}
            print(f"{prefix}: {len(g)} features read; {st}")
    muni = municipality_join(cells, a.territorial)
    if muni is not None:
        out = out.merge(muni, on="h3_id", how="left", validate="one_to_one")
        if a.backhaul.exists():
            b, info = backhaul_join(muni, a.backhaul, a.backhaul_code_col)
            out = out.merge(b, on="h3_id", how="left", validate="one_to_one")
            summary["layers"]["backhaul"] = dict(info, status_counts=b["backhaul_status"].value_counts().to_dict())
        else:
            summary["layers"]["backhaul"] = {"status": f"missing {a.backhaul}"}
    assert len(out) == len(cells) and out.h3_id.is_unique, "join changed the cell count"
    summary["null_counts"] = {c: int(v) for c, v in out.isna().sum().items() if v}
    a.out.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(a.out, index=False)
    a.out.with_name(a.out.stem + "_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str))
    print(f"wrote {a.out} ({len(out)} cells, {out.shape[1]} columns)")


if __name__ == "__main__":
    main()
