"""Build the national H3 cell table for the incentive-feasibility framework.

    python build_cells.py --res 6          # ~235,000 cells, ~1 min; cells_r6.parquet is already committed
    python build_cells.py --res 7          # ~1.6 million cells; run this one on the HPC (not committed: too large)

One row per H3 cell whose centre lies in Brazil. Every column is either a 0-1 technical factor (f_*), a water,
rights or ecology attribute used by run_sweep.py, or a bookkeeping field. Definitions (all distances from the cell
centre, in km, in SIRGAS 2000 / Brazil Polyconic, EPSG:5880):

  Technical factors (higher = more attractive)
    f_energy       renewable capacity (GEM: solar, wind, hydro, bioenergy; operating or under construction) within
                   50 km, log-scaled: log1p(MW) / log1p(max MW)
    f_grid         exp(-d / 50 km), d = distance to the nearest ONS substation of 230 kV or more
    f_connect      exp(-d / 100 km), d = distance to the nearest internet exchange (PeeringDB IX records, placed at their
                   city); data-center facilities are NOT used, since the evaluation points are data centers
    f_flat         share of the cell with slope <= 5 deg (GMTED2010)
    f_developable  share of the cell in developable land use (MapBiomas 2024: pasture, crops, mosaic, urban, ...)
  Water
    basin_high_plus_2020/_2040mc   ANA: % of the basin's (UGRH) river network with demand >= 30 % of Q95
    basin_critical_2020/_2040mc    ANA: % of the basin's river network Critical (> 100 %) or Intermittent
    precip_cv                      coefficient of variation of annual rainfall 1994-2023 (CHIRPS)
    gws_trend_mm_yr                GLDAS-2.2 groundwater-storage trend 2003-2024 (from the AGU analysis)
  Rights and ecology (distance to the nearest polygon; 0 = inside; capped at 50 km)
    d_ti_tier1/2/3     Indigenous lands, tier 1 = homologated/regularized, 2 = + declared/delimited/interdicted,
                       3 = + under study (FUNAI phases via geobr 2025)
    d_qui_tier1/2      quilombola territories, tier 1 = titled (TITULADO, TITULO PARCIAL), 2 = every stage in
                       the geobr 2026-05 layer (RTID, PORTARIA, DECRETO, CCDRU, ...)
    d_uc_strict, d_uc_other, d_apa   conservation units: Proteção Integral; Uso Sustentável incl. RPPN, excl. APA; APA
    native_veg_frac    share of native vegetation (MapBiomas 2024)
    biome, legal_amazon, region_nne_co (North/Northeast/Centre-West, ReData's regional discount)
  Facilities (map_explorer inventory as placed in analysis/national_hydrology_agu26/dc_sites_basins.csv)
    n_fac              facility-level data centers in the cell (city-only rows are not counted)
"""
import argparse
import json
import time
from pathlib import Path

import geopandas as gpd
import h3
import numpy as np
import pandas as pd
import shapely
import tifffile
from pyproj import Transformer
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
AGU = REPO / "analysis" / "national_hydrology_agu26"
IN = HERE / "inputs"
CAP_KM = 50.0
TO_M = Transformer.from_crs("EPSG:4326", "EPSG:5880", always_xy=True)
T0 = time.time()


def step(msg):
    print(f"[{time.time() - T0:6.0f} s] {msg}", flush=True)


def read_tif(path):
    """Array (bands, rows, cols) and (x0, dx, y0, dy) for a north-up GeoTIFF written by GDAL or Earth Engine."""
    with tifffile.TiffFile(path) as tf:
        a = tf.asarray().astype("float32")
        tags = tf.pages[0].tags
        if 34264 in tags:                                   # ModelTransformationTag
            m = tags[34264].value; x0, dx, y0, dy = m[3], m[0], m[7], m[5]
        else:                                               # ModelPixelScale + ModelTiepoint
            sc, tp = tags[33550].value, tags[33922].value
            x0, dx, y0, dy = tp[3], sc[0], tp[4], -sc[1]
        nodata = tags[42113].value if 42113 in tags else None
    if a.ndim == 2:
        a = a[None]
    elif a.shape[-1] < a.shape[0]:                          # (rows, cols, bands) -> (bands, rows, cols)
        a = np.moveaxis(a, -1, 0)
    if nodata is not None:
        a[a == float(nodata)] = np.nan
    return a, (x0, dx, y0, dy)


def zonal_mean(path, cells, res, bands):
    """Mean of each band over the raster pixels whose centres fall in each cell; cells with no pixel centre take the
    pixel under their own centre."""
    a, (x0, dx, y0, dy) = read_tif(path)
    rows, cols = np.indices(a.shape[1:])
    lon = x0 + dx * (cols.ravel() + 0.5); lat = y0 + dy * (rows.ravel() + 0.5)
    ok = np.isfinite(a.reshape(a.shape[0], -1)).all(0)
    lon, lat = lon[ok], lat[ok]
    ids = np.array([h3.latlng_to_cell(y, x, res) for y, x in zip(lat, lon)])
    df = pd.DataFrame({b: a[i].ravel()[ok] for i, b in enumerate(bands)}); df["h3"] = ids
    m = df[df.h3.isin(set(cells.index))].groupby("h3")[bands].mean()
    out = m.reindex(cells.index)
    miss = out[bands[0]].isna()
    if miss.any():                                          # sample at the cell centre
        c = ((cells.lon[miss] - x0) / dx).astype(int).clip(0, a.shape[2] - 1)
        r = ((cells.lat[miss] - y0) / dy).astype(int).clip(0, a.shape[1] - 1)
        for i, b in enumerate(bands):
            out.loc[miss, b] = a[i][r.values, c.values]
    return out


def nearest_km(points_xy, target_xy):
    d, _ = cKDTree(target_xy).query(points_xy)
    return d / 1000.0


def poly_distance_km(cells_gdf, polys):
    """Distance (km) from each cell centre to the nearest polygon, 0 inside, capped at CAP_KM."""
    if len(polys) == 0:
        return pd.Series(CAP_KM, index=cells_gdf.index)
    j = gpd.sjoin_nearest(cells_gdf[["geometry"]], polys[["geometry"]].to_crs(5880), how="left",
                          max_distance=CAP_KM * 1000, distance_col="d")
    d = j.groupby(level=0).d.min() / 1000.0
    return d.reindex(cells_gdf.index).fillna(CAP_KM).clip(upper=CAP_KM)


def join_attr(points, polys, col):
    """Attribute of the polygon containing each point; the nearest polygon for points that fall outside all of them."""
    polys = polys[[col, "geometry"]].to_crs(5880)
    j = gpd.sjoin(points, polys, how="left", predicate="within").groupby(level=0)[col].first()
    miss = j.index[j.isna()]
    if len(miss):
        jn = gpd.sjoin_nearest(points.loc[miss], polys, how="left").groupby(level=0)[col].first()
        j.loc[miss] = jn
    return j


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--res", type=int, default=6)
    ap.add_argument("--out", type=Path, default=HERE)
    a = ap.parse_args()
    res = a.res

    # --- cells: H3 cells whose centre lies in Brazil
    states = gpd.read_file(AGU / "states.geojson").to_crs(4326)
    brazil = shapely.union_all(states.geometry.values)
    polys = list(brazil.geoms) if brazil.geom_type == "MultiPolygon" else [brazil]
    ids = sorted({c for p in polys for c in h3.geo_to_cells(p.__geo_interface__, res)})
    lat, lon = np.array([h3.cell_to_latlng(c) for c in ids]).T
    cells = pd.DataFrame({"lat": lat, "lon": lon, "area_km2": [h3.cell_area(c, "km^2") for c in ids]}, index=pd.Index(ids, name="h3"))
    x, y = TO_M.transform(cells.lon.values, cells.lat.values)
    xy = np.column_stack([x, y])
    g = gpd.GeoDataFrame(cells[[]], geometry=gpd.points_from_xy(x, y), crs=5880)
    print(f"res {res}: {len(cells):,} cells")

    # --- state, region, biome, Legal Amazon
    step("state, biome, Legal Amazon")
    cells["state"] = join_attr(g, states, "abbrev_state")
    cells["region_nne_co"] = cells.state.isin(["AC", "AP", "AM", "PA", "RO", "RR", "TO", "AL", "BA", "CE", "MA", "PB", "PE",
                                               "PI", "RN", "SE", "DF", "GO", "MT", "MS"])
    bio = gpd.read_parquet(IN / "biomes_2025.parquet")
    bio_name = [c for c in bio.columns if c.startswith("name")][0]
    cells["biome"] = join_attr(g, bio, bio_name)
    la = gpd.read_parquet(IN / "amazonialegal_2024.parquet").to_crs(5880)
    cells["legal_amazon"] = g.within(shapely.union_all(la.geometry.values)).values

    # --- technical factors
    step("technical factors")
    ren = pd.read_csv(IN / "renewables_gem.csv")
    rx, ry = TO_M.transform(ren.lon.values, ren.lat.values)
    tree = cKDTree(xy); mw = np.zeros(len(cells))
    for (px, py), m in zip(zip(rx, ry), ren.mw.values):
        idx = tree.query_ball_point([px, py], r=50_000)
        np.add.at(mw, idx, m)
    cells["renew_mw_50km"] = mw
    cells["f_energy"] = np.log1p(mw) / np.log1p(mw.max())
    sub = pd.read_csv(IN / "substations_ons.csv"); sub = sub[sub.kv >= 230]
    sx, sy = TO_M.transform(sub.lon.values, sub.lat.values)
    cells["d_substation_km"] = nearest_km(xy, np.column_stack([sx, sy]))
    cells["f_grid"] = np.exp(-cells.d_substation_km / 50.0)
    ix = pd.read_csv(IN / "ix_peeringdb.csv")      # internet exchanges, not data centers (avoids circularity)
    px_, py_ = TO_M.transform(ix.lon.values, ix.lat.values)
    cells["d_connect_km"] = nearest_km(xy, np.column_stack([px_, py_]))
    cells["f_connect"] = np.exp(-cells.d_connect_km / 100.0)
    step("zonal means: slope, land cover")
    z = zonal_mean(IN / "slope_gmted_0p02.tif", cells, res, ["slope_deg", "flat_share"])
    cells["slope_deg"], cells["f_flat"] = z.slope_deg, z.flat_share.clip(0, 1)
    z = zonal_mean(IN / "mapbiomas2024_frac_0p02.tif", cells, res, ["developable", "native"])
    cells["f_developable"], cells["native_veg_frac"] = z.developable.clip(0, 1), z.native.clip(0, 1)

    # --- water: ANA basin (UGRH) shares, rainfall variability, groundwater trend
    step("water")
    U = gpd.read_file(AGU / "ugrh_balance_gw.geojson")
    U["bal"] = U["balance"].map(lambda b: json.loads(b) if isinstance(b, str) else b)
    for s in ("2020", "2040mc"):
        U[f"basin_high_plus_{s}"] = U.bal.map(lambda b, s=s: sum((b[s][k] or 0) for k in ("alto", "muito_alto", "critico")))
        U[f"basin_critical_{s}"] = U.bal.map(lambda b, s=s: sum((b[s][k] or 0) for k in ("critico", "intermitente")))
    wc = ["cdugf", "basin_high_plus_2020", "basin_high_plus_2040mc", "basin_critical_2020", "basin_critical_2040mc"]
    U = U.set_crs(4674, allow_override=True)
    cells["basin_cd"] = join_attr(g, U, "cdugf")
    attrs = U.set_index("cdugf")[wc[1:]]
    for c in wc[1:]:
        cells[c] = cells.basin_cd.map(attrs[c])
    z = zonal_mean(IN / "chirps_cv_1994_2023_0p05.tif", cells, res, ["precip_cv", "precip_mean_mm"])
    cells["precip_cv"], cells["precip_mean_mm"] = z.precip_cv, z.precip_mean_mm
    a_, (x0, dx, y0, dy) = read_tif(AGU / "gldas_gws_trend_2003_2024.tif")
    c = ((cells.lon - x0) / dx).astype(int).clip(0, a_.shape[2] - 1); r = ((cells.lat - y0) / dy).astype(int).clip(0, a_.shape[1] - 1)
    cells["gws_trend_mm_yr"] = a_[0][r.values, c.values]

    # --- rights and ecology: distances to territories and conservation units
    step("rights and ecology")
    ti = gpd.read_parquet(IN / "indigenous_lands_2025.parquet")
    for t in (1, 2, 3):
        cells[f"d_ti_tier{t}"] = poly_distance_km(g, ti[ti.tier <= t])
    qu = gpd.read_parquet(IN / "quilombolalands_202605.parquet")
    titled = qu[qu["stage"].isin(["TITULADO", "TITULO PARCIAL"])]          # INCRA stage; "TITULO ANULADO" is not titled
    cells["d_qui_tier1"] = poly_distance_km(g, titled)
    cells["d_qui_tier2"] = poly_distance_km(g, qu)
    uc = gpd.read_parquet(IN / "conservation_units_202503.parquet")
    cells["d_uc_strict"] = poly_distance_km(g, uc[uc.uc_class == "strict"])
    cells["d_uc_other"] = poly_distance_km(g, uc[uc.uc_class.isin(["sustainable", "rppn"])])
    cells["d_apa"] = poly_distance_km(g, uc[uc.uc_class == "apa"])

    # --- facilities
    step("facilities")
    S = pd.read_csv(AGU / "dc_sites_basins.csv")
    S = S[S.site_level]
    S["h3"] = [h3.latlng_to_cell(la_, lo_, res) for la_, lo_ in zip(S.lat, S.lon)]
    off = ~S.h3.isin(cells.index)                                       # cell centre offshore: snap to nearest cell
    if off.any():
        fx, fy = TO_M.transform(S.lon[off].values, S.lat[off].values)
        dist, k = cKDTree(xy).query(np.column_stack([fx, fy]))
        S.loc[off, "h3"] = cells.index.values[k]
        step(f"{int(off.sum())} coastal facilities snapped to the nearest cell (max {dist.max() / 1000:.1f} km)")
    cells["n_fac"] = S.h3.value_counts().reindex(cells.index).fillna(0).astype(int)
    cells["n_fac_operating"] = S[S.status.eq("Commissioned")].h3.value_counts().reindex(cells.index).fillna(0).astype(int)

    out = a.out / f"cells_r{res}.parquet"
    cells.to_parquet(out)
    print(f"wrote {out} ({out.stat().st_size / 1e6:.1f} MB); facilities in cells: {cells.n_fac.sum()} of {len(S)}")
    print(cells.describe().T[["mean", "min", "max"]].round(3).to_string())


if __name__ == "__main__":
    main()
