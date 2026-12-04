"""Offline tests for scripts/join_h3_water_landrights.py on a synthetic Ceará-like grid (no clean_data needed).

    python -m pytest scripts/tests/test_join_h3_water_landrights.py -q

Each test pins one edge case named in the script's docstring.
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

import geopandas as gpd
import h3
import numpy as np
import pandas as pd
import pytest
from shapely.geometry import box

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import join_h3_water_landrights as J  # noqa: E402

LAT, LON = -3.70, -38.90


@pytest.fixture(scope="module")
def world():
    d = Path(tempfile.mkdtemp())
    cells = sorted(h3.grid_disk(h3.latlng_to_cell(LAT, LON, 8), 6))          # ~127 cells, ~10 km across
    cen = {c: h3.cell_to_latlng(c) for c in cells}
    # "coast": cells whose centre is east of LON + 0.03 are offshore (outside state), the rest on land
    coast = LON + 0.03
    df = pd.DataFrame({"h3_id": cells, "h3_resolution": 8,
                       "outside_state_boundary": [cen[c][1] > coast for c in cells]})
    df.to_csv(d / "cells.csv", index=False)
    land = box(LON - 0.2, LAT - 0.2, coast, LAT + 0.2)
    west, east = box(LON - 0.2, LAT - 0.2, LON, LAT + 0.2), box(LON, LAT - 0.2, coast, LAT + 0.2)
    water = d / "water.gpkg"
    # two UGRH polygons split at LON, in SIRGAS 2000 like ANA
    gpd.GeoDataFrame({"cdugf": [1, 2], "nmugf": ["West", "East"], "dsclasse": ["baixo", "alto"],
                      "alto": [0.0, 40.0], "critico": [0.0, 10.0]},
                     geometry=[west, east], crs="EPSG:4674").to_file(water, layer="surface_water_balance_ugrh_2020")
    # catchments: land minus a 0.003-deg strip at the coast (gap) -> cells just inside should take the nearest one
    cat = box(LON - 0.2, LAT - 0.2, coast - 0.003, LAT)
    cat2 = box(LON - 0.2, LAT, coast - 0.003, LAT + 0.2)
    gpd.GeoDataFrame({"cotrecho": [10, 20], "disp_q95": [1.0, 0.5], "dem_acm": [0.01, 2.0],
                      "bal_perc": [1.0, np.nan], "classe": ["baixo\n", "intermitente\n"]},
                     geometry=[cat, cat2], crs="EPSG:4674").to_file(water, layer="surface_water_balance_microbasin_2020_ceara")
    terr = d / "territorial.gpkg"
    gpd.GeoDataFrame({"source_layer": ["municipalities", "municipalities"], "code_muni": [2304400.0, 2312403.0],
                      "name_muni": ["Fortaleza", "São Gonçalo"]},
                     geometry=[west, east], crs="EPSG:4674").to_file(terr, layer="all_layers")
    lr = d / "land.gpkg"
    q = box(LON - 0.01, LAT - 0.01, LON + 0.01, LAT + 0.01)
    gpd.GeoDataFrame({"nome": ["Quilombo A", "Quilombo B"]}, geometry=[q, q.buffer(0.002)],
                     crs="EPSG:4674").to_file(lr, layer="quilombola_incra")     # overlapping polygons
    (d / "backhaul.csv").write_bytes("Código IBGE;Município;Backhaul\n230440;Fortaleza;Fibra\n2312403;São Gonçalo;Rádio\n"
                                     .encode("latin-1"))
    out = d / "joined.csv"
    r = subprocess.run([sys.executable, str(HERE.parent / "join_h3_water_landrights.py"), "--cells", str(d / "cells.csv"),
                        "--water", str(water), "--territorial", str(terr), "--land", str(lr),
                        "--backhaul", str(d / "backhaul.csv"), "--out", str(out)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return dict(df=df, out=pd.read_csv(out, dtype={"muni_code7": str}), cen=cen, coast=coast)


def test_one_row_per_cell(world):
    assert len(world["out"]) == len(world["df"]) and world["out"].h3_id.is_unique


def test_majority_not_centroid(world):
    o = world["out"].set_index("h3_id")
    # a cell straddling LON gets the polygon covering most of it: at least half of the covered part
    split = o[o.ugrh_2020_n.eq(2)]
    assert len(split) and (split.ugrh_2020_share >= split.ugrh_2020_cover / 2 - 1e-12).all()


def test_offshore_is_null_not_zero(world):
    o, df = world["out"], world["df"]
    off = o[o.ugrh_2020_status.eq("offshore")]
    assert len(off) > 0 and off["ugrh_2020_cdugf"].isna().all() and off["ugrh_2020_alto"].isna().all()
    assert set(off.h3_id) <= set(df.loc[df.outside_state_boundary, "h3_id"])


def test_nearest_rule_and_nan_class(world):
    o = world["out"]
    st = set(o["mb_2020_status"])
    assert {"matched", "not_covered"} <= st or {"matched", "offshore"} <= st
    near = o[o.mb_2020_status.eq("nearest")]
    assert (near["mb_2020_nearest_deg"] <= J.NEAR_MAX).all()
    # bal_perc NaN must give no class, never "Critical"
    nanbal = o[o.mb_2020_cotrecho.eq(20)]
    assert len(nanbal) and nanbal["mb_2020_class"].isna().all()
    assert (o.loc[o.mb_2020_cotrecho.eq(10), "mb_2020_class"] == "Low").all()


def test_overlapping_polygons_not_double_counted(world):
    o = world["out"]
    assert (o["quilombola_cover"].fillna(0) <= 1 + 1e-9).all()
    assert (o.loc[o.quilombola_n.eq(2), "quilombola_cover"] > 0).all()


def test_backhaul_six_digit_and_latin1(world):
    o = world["out"]
    fort = o[o.muni_code7.eq("2304400")]
    assert len(fort) and (fort["backhaul_Backhaul"] == "Fibra").all()      # 6-digit 230440 matched by prefix
    assert (o.loc[o.muni_code7.eq("2312403"), "backhaul_Município"] == "São Gonçalo").all()
    assert set(o.loc[o.muni_code7.isna(), "backhaul_status"]) <= {"no_municipality"}


def test_ana_class_thresholds():
    c = J.ana_class
    assert [c(1, v) for v in (4.99, 5, 29.9, 30, 69.9, 70, 100, 100.01)] == \
        ["Low", "Medium", "Medium", "High", "High", "Very high", "Very high", "Critical"]
    assert c(0, 50) == "Intermittent" and c(1, np.nan) is None and c(None, 3) is None


def test_norm_ibge():
    assert J.norm_ibge("2304400.0") == "2304400" and J.norm_ibge(230440) == "230440"
    assert J.norm_ibge(np.nan) is None and J.norm_ibge("12") is None


def test_refuses_to_overwrite_baseline(tmp_path):
    r = subprocess.run([sys.executable, str(HERE.parent / "join_h3_water_landrights.py"),
                        "--out", str(tmp_path / "phase1_h3_baseline.csv")], capture_output=True, text=True)
    assert r.returncode != 0 and "overwrite" in r.stderr


def test_ana_intermittent_flag(world):
    o = world["out"]
    assert (o.loc[o.mb_2020_cotrecho.eq(20), "mb_2020_ana_intermittent"] == True).all()   # noqa: E712
    assert (o.loc[o.mb_2020_cotrecho.eq(10), "mb_2020_ana_intermittent"] == False).all()  # noqa: E712
    assert set(o["mb_2020_classe"].dropna()) <= {"baixo", "intermitente"}                  # trailing newline stripped
    assert o.loc[o.mb_2020_status.eq("offshore"), "mb_2020_ana_intermittent"].isna().all()
    # no class -> high_plus must be NULL, not False (pandas .map turned it into False before 2026-12-04)
    assert o.loc[o.mb_2020_class.isna(), "mb_2020_high_plus"].isna().all()
