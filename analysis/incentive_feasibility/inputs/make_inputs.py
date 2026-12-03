"""Make the small national input files for the incentive-feasibility framework (run once; outputs are committed).

You do NOT need to run this on the HPC: its outputs are already in this folder. It documents where every input came
from. Run on 2026-12-03 with:
    python make_inputs.py --raw <folder with the raw files listed below> --out .

Raw files (all public):
  brazil_territorial_layers.gpkg      geobr prepared data (IPEA): indigenouslands_2025, conservationunits_202503
                                      (layer all_layers, field source_layer)
  quilombolalands_202605_simplified.parquet, biomes_2025_simplified.parquet, amazonialegal_2024_simplified.parquet
                                      geobr_prep_data release v2.0.0 (github.com/ipea/geobr_prep_data)
  solar.csv, wind.csv, hydropower.csv, bioenergy.csv
                                      Global Energy Monitor trackers, Brazil rows (CC BY 4.0), as cleaned in clean_data/energy
  ons_official_grid_buses.csv         ONS substations/buses with voltage and coordinates (clean_data/ons_official_grid)
  peeringdb_ix_br_2026-12-03.json     PeeringDB internet exchanges in Brazil (api/ix?country=BR, 54 records, 2026-12-03),
                                      placed at their city's municipality point (IBGE, geobr). Used for connectivity
                                      instead of PeeringDB data-center facilities, which would be circular (most
                                      facilities in the inventory ARE those facilities)
  slope_gmted_0p02.tif, mapbiomas2024_frac_0p02.tif, chirps_cv_1994_2023_0p05.tif
                                      Earth Engine exports (project studied-union-325415), see RASTERS below
RASTERS (Earth Engine, EPSG:4326 grids anchored at -74.5 E, 6.0 N):
  slope_gmted_0p02.tif   band 1 mean slope (deg), band 2 share of area with slope <= 5 deg; slope computed from
                         USGS/GMTED2010_FULL 'mea' (7.5 arc-sec) at native resolution, averaged to 0.02 deg
  mapbiomas2024_frac_0p02.tif  band 1 developable share, band 2 native-vegetation share; MapBiomas Collection 10
                         (classification_2024), classes taken at 480 m (MapBiomas pyramid) and averaged to 0.02 deg.
                         developable = 15,19,39,20,40,62,41,36,46,47,35,48,9,21,24,25,75 (pasture, crops, planted forest,
                         mosaic, urban, other non-vegetated, PV); native = 3,4,5,6,49,11,12,13,32,29,50
  chirps_cv_1994_2023_0p05.tif band 1 coefficient of variation of annual precipitation 1994-2023, band 2 mean annual
                         precipitation (mm); UCSB-CHG/CHIRPS/PENTAD summed by calendar year
"""
import argparse
import shutil
from pathlib import Path

import geopandas as gpd
import pandas as pd

ap = argparse.ArgumentParser()
ap.add_argument("--raw", type=Path, required=True)
ap.add_argument("--out", type=Path, default=Path(__file__).resolve().parent)
a = ap.parse_args()
R, O = a.raw, a.out

T = gpd.read_file(R / "brazil_territorial_layers.gpkg", layer="all_layers")

# Indigenous lands: three nested legal tiers (see CLAUDE.md, incentive-feasibility section)
ti = T[T.source_layer == "indigenous_lands"].copy()
homologated = {"Regularizada", "Homologada", "Encaminhada RI"}
declared = homologated | {"Declarada", "Delimitada"}
ti["tier"] = ti.fase_ti.map(lambda f: 1 if f in homologated else 2 if f in declared else 3)
ti.loc[ti.modalidade.eq("Interditada"), "tier"] = ti.loc[ti.modalidade.eq("Interditada"), "tier"].clip(upper=2)
ti[["name_indigenous_land", "fase_ti", "modalidade", "tier", "geometry"]].to_parquet(O / "indigenous_lands_2025.parquet")

# Conservation units: strict (Proteção Integral), sustainable use (excl. APA and RPPN), APA, RPPN
uc = T[T.source_layer == "protected_lands"].copy()
cat = uc.categoria.fillna("")
uc["uc_class"] = "sustainable"
uc.loc[uc.grupo.eq("Proteção Integral"), "uc_class"] = "strict"
uc.loc[cat.str.startswith("Área de Proteção Ambiental"), "uc_class"] = "apa"
uc.loc[cat.str.startswith("Reserva Particular"), "uc_class"] = "rppn"
uc["schematic"] = uc.quali_pol.fillna("").str.contains("esquemática")
uc[["nome_uc", "categoria", "grupo", "esfera", "uc_class", "schematic", "geometry"]].to_parquet(O / "conservation_units_202503.parquet")

for f in ["quilombolalands_202605_simplified.parquet", "biomes_2025_simplified.parquet", "amazonialegal_2024_simplified.parquet"]:
    if (R / f).exists():
        shutil.copy(R / f, O / f.replace("_simplified", ""))

# Internet exchanges (PeeringDB), placed at the municipality point of their city
import json, unicodedata  # noqa: E402
fold = lambda x: unicodedata.normalize("NFKD", str(x)).encode("ascii", "ignore").decode().lower().strip()
mun = T[T.source_layer == "municipalities"].copy()
mun["key"] = mun.name_muni.map(fold); mun["pt"] = mun.geometry.representative_point()
ix = pd.DataFrame(json.load(open(R / "peeringdb_ix_br_2026-12-03.json", encoding="utf-8")))
pts = []
for c in ix.city:
    name, _, uf = str(c).partition("/")
    m = mun[(mun.key == fold(name)) & ((mun.abbrev_state == uf.strip()) if uf else True)]
    if len(m) != 1:                                   # a name shared by several municipalities: take the largest city
        m = m.sort_values("code_muni").head(1) if len(m) else m
    pts.append((m.pt.iloc[0].y, m.pt.iloc[0].x, m.abbrev_state.iloc[0]) if len(m) else (None, None, None))
ix[["lat", "lon", "state"]] = pts
ix.dropna(subset=["lat"]).to_csv(O / "ix_peeringdb.csv", index=False)
print("IX placed:", int(ix.lat.notna().sum()), "of", len(ix), "| unplaced:", list(ix.city[ix.lat.isna()]))

# Renewable generation (operating or under construction), one row per GEM phase/unit
rows = []
for f, kind in [("solar.csv", "solar"), ("wind.csv", "wind"), ("hydropower.csv", "hydro"), ("bioenergy.csv", "bioenergy")]:
    d = pd.read_csv(R / f, low_memory=False)
    d = d[d.status.isin(["operating", "construction"])]
    rows.append(pd.DataFrame({"kind": kind, "status": d.status, "mw": pd.to_numeric(d["capacity_(mw)"], errors="coerce"),
                              "lat": d.latitude, "lon": d.longitude}))
pd.concat(rows).dropna().to_csv(O / "renewables_gem.csv", index=False)

# ONS substations: highest voltage per substation, with coordinates
b = pd.read_csv(R / "ons_official_grid_buses.csv")
s = b.groupby("id_subestacao").agg(name=("nom_subestacao", "first"), kv=("voltage_kv", "max"),
                                   lat=("latitude", "first"), lon=("longitude", "first")).reset_index()
s.dropna(subset=["lat", "lon"]).to_csv(O / "substations_ons.csv", index=False)

for f in ["slope_gmted_0p02.tif", "mapbiomas2024_frac_0p02.tif", "chirps_cv_1994_2023_0p05.tif"]:
    if (R / f).exists():
        shutil.copy(R / f, O / f)
print("inputs written to", O)
