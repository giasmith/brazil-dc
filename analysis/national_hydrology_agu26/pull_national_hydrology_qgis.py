"""Inputs for the national hydrology poster (GC33D-0415), as run on 2026-12-03.

As run on 2026-12-03: in the QGIS Python console on the Mac (it needs the network, the Brazil repo and an authenticated
Earth Engine account):
    exec(open("<repo>/analysis/national_hydrology_agu26/pull_national_hydrology_qgis.py").read(),
         {"REPO": "<repo>", "EE_PROJECT": "studied-union-325415", "STEPS": ["sites", "microbasins", "grace", "gldas", "rasters", "export"]})
One-time setup done on 2026-12-03: `pip install --user earthengine-api` from inside QGIS, then
ee.Authenticate(auth_mode="localhost") (browser sign-in). Each step is resumable; long steps write progress to disk.

Writes to analysis/national_hydrology_agu26/:
  dc_sites_basins.csv, dc_sites_microbasin_raw.json, grace_tws_ugrh_monthly.csv, gldas_clsm_gws_ugrh_monthly.csv,
  grace_tws_trend_2003_2024.tif, gldas_gws_trend_2003_2024.tif, ugrh_balance_gw.geojson, hydro_regions.geojson, states.geojson
The groundwater-availability layers come from scripts/pull_brazil_water.py, step "gw_availability".

Outside QGIS (e.g. UVA Rivanna; added 2026-12-03 for the hpc-agu-validation branch). The script uses only GDAL's
Python bindings (osgeo) and earthengine-api, never qgis.core, so it runs from any Python that has both:
    python pull_national_hydrology_qgis.py --repo "$BRAZIL_REPO" --out "$RUN_DIR/pull" --steps microbasins --budget-s 3600
Paths come from, in order: the exec() globals above, the command line, environment variables, then the defaults below.
    BRAZIL_REPO              repo root (default: two folders above this script)
    AGU_PULL_OUT             output folder (default: <repo>/analysis/national_hydrology_agu26, as on the Mac)
    BRAZIL_WATER_GPKG        default <repo>/clean_data/water/brazil_water.gpkg   (built by scripts/pull_brazil_water.py)
    BRAZIL_TERRITORIAL_GPKG  default <repo>/clean_data/brazil_territorial_layers.gpkg
    AGU_MICROBASIN_SRC       default: ANA's national catchment file read remotely through /vsicurl/ (MICRO below);
                             a local copy of the same 3.9 GB file gives the same features
    EE_PROJECT               default studied-union-325415
Nothing about the method changes with these settings. Steps that find their outputs already in --out resume from them
(microbasins, gldas); write a validation re-pull to a fresh --out so the committed inputs are not overwritten.
"""
import argparse, csv, json, os, re, sys, time, unicodedata, urllib.request
from osgeo import gdal, ogr

ALL_STEPS = ["sites", "microbasins", "grace", "gldas", "rasters", "export"]
# Run by exec(open(...).read(), {...}) in QGIS: the exec globals have no __file__, and REPO must be given.
_EXEC = "__file__" not in globals()


def _default_repo():
    if os.environ.get("BRAZIL_REPO"):
        return os.environ["BRAZIL_REPO"]
    if not _EXEC:
        return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    raise RuntimeError("Pass REPO in the exec() globals or set BRAZIL_REPO to the repo root.")


def configure(repo=None, out=None, ee_project=None, steps=None, water=None, territorial=None, micro=None):
    """Set the module paths. Every argument left None keeps the exec() global, else the environment, else the default."""
    global REPO, OUTD, WATER, TERRITORIAL, INVENTORY, MICRO, EE_PROJECT, STEPS
    g = globals()
    REPO = repo or g.get("REPO") or _default_repo()
    OUTD = out or g.get("OUTD") or os.environ.get("AGU_PULL_OUT") or os.path.join(REPO, "analysis", "national_hydrology_agu26")
    os.makedirs(OUTD, exist_ok=True)
    WATER = water or os.environ.get("BRAZIL_WATER_GPKG") or os.path.join(REPO, "clean_data/water/brazil_water.gpkg")
    TERRITORIAL = territorial or os.environ.get("BRAZIL_TERRITORIAL_GPKG") or os.path.join(REPO, "clean_data/brazil_territorial_layers.gpkg")
    INVENTORY = os.path.join(REPO, "map_explorer/data/brazilian_data_centers.csv")
    MICRO = micro or os.environ.get("AGU_MICROBASIN_SRC") or (
        "/vsicurl/https://metadados.snirh.gov.br/files/35f247ac-b5c4-419e-9bdb-dcb20defb1f4/"
        "balanco_hidrico_quantitativo_microbacia.gpkg")          # 3.9 GB national file, read remotely per site
    EE_PROJECT = ee_project or g.get("EE_PROJECT") or os.environ.get("EE_PROJECT") or "studied-union-325415"
    STEPS = steps or g.get("STEPS") or ALL_STEPS


SCEN = ("2020", "2040", "2040mc")
fold = lambda s: unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower().strip()


def step_sites():
    """Place inventory rows: parsed coordinates, else municipality point-on-surface; state/region-only rows skipped."""
    rows = list(csv.DictReader(open(INVENTORY, encoding="utf-8-sig")))
    pat = re.compile(r'\((-?\d+(?:\.\d+)?),\s*(-?\d+(?:\.\d+)?)\)')
    TD = ogr.Open(TERRITORIAL)            # keep the dataset referenced: a chained ogr.Open(...).GetLayerByName(...)
    T = TD.GetLayerByName("all_layers")   # returns a dead layer under GDAL 3.13 (found 2026-12-03)
    T.SetAttributeFilter("source_layer = 'municipalities'")
    muni = {(fold(f.GetField("name_muni")), f.GetField("abbrev_state")): f.GetGeometryRef().PointOnSurface() for f in T}
    placed, skipped = [], []
    for r in rows:
        loc = r["Location & Coordinates"]; m = pat.search(loc)
        if m:
            lat, lon, how = float(m.group(1)), float(m.group(2)), r["Coordinate Precision"]
        else:
            txt = re.sub(r"\((Metro|TBD)\)", "", loc).strip()
            if "State" in txt or "region" in txt or "," not in txt:
                skipped.append(r["Inventory ID"]); continue
            city, uf = [t.strip() for t in txt.rsplit(",", 1)]
            city = {"Tamboré": "Barueri"}.get(city, city)
            p = muni.get((fold(city), uf))
            if p is None:
                skipped.append(r["Inventory ID"]); continue
            lat, lon, how = p.GetY(), p.GetX(), "municipality point (city only)"
        placed.append(dict(inventory_id=r["Inventory ID"], name=r["Operator & Campus"], state=r["State"], status=r["Status"],
                           mw=r["Total Capacity (MW)"], lat=lat, lon=lon, placement=how,
                           site_level=how.startswith(("facility", "as recorded", "approximate")),
                           wue_note=r["Cooling & Important Metrics"], verification=r["Verification"],
                           in_sep_snapshot=r["In Sep-2026 Snapshot"]))
    W = ogr.Open(WATER)
    polys = lambda name, fields: [(f.GetGeometryRef().Clone(), {k: f.GetField(k) for k in fields}) for f in W.GetLayerByName(name)]
    ugrh = {s: polys(f"surface_water_balance_ugrh_{s}", ["cdugf", "nmugf", "dsclasse"]) for s in SCEN}
    rhi = polys("surface_hydrographic_regions", ["RHI_NM"])
    hit = lambda pt, lst: next((a for g, a in lst if g.Contains(pt)), None)
    for p in placed:
        pt = ogr.CreateGeometryFromWkt(f"POINT ({p['lon']} {p['lat']})")
        for s in SCEN:
            a = hit(pt, ugrh[s])
            p["ugrh_cd"], p["ugrh_name"], p[f"ugrh_class_{s}"] = (a["cdugf"], a["nmugf"], a["dsclasse"]) if a else (None, None, None)
        a = hit(pt, rhi); p["rhi"] = a["RHI_NM"] if a else None
    with open(os.path.join(OUTD, "dc_sites_basins.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(placed[0])); w.writeheader(); w.writerows(placed)
    print("placed", len(placed), "skipped", skipped)


def step_microbasins(budget_s=95):
    """ANA catchment balance at each facility-level site; nearest catchment within 0.02 deg recorded with its distance."""
    gdal.SetConfigOption("GDAL_HTTP_TIMEOUT", "60"); gdal.SetConfigOption("CPL_VSIL_CURL_CACHE_SIZE", "200000000")
    sites = [r for r in csv.DictReader(open(os.path.join(OUTD, "dc_sites_basins.csv"), encoding="utf-8")) if r["site_level"] == "True"]
    store = os.path.join(OUTD, "dc_sites_microbasin_raw.json")
    done = json.load(open(store)) if os.path.exists(store) else {}
    MB = ogr.Open(MICRO)
    fields = ("cotrecho", "cobacia", "noriocomp", "nmres", "disp_q95", "dem_acm", "bal_perc", "classe")
    t0 = time.time()
    for r in sites:
        if r["inventory_id"] in done:
            continue
        if time.time() - t0 > budget_s:
            break
        lon, lat = float(r["lon"]), float(r["lat"]); pt = ogr.CreateGeometryFromWkt(f"POINT ({lon} {lat})"); res = {}
        for s in SCEN:
            lyr = MB.GetLayerByName(f"balanco_hidrico_quantitativo_microbacia_{s}")
            lyr.SetSpatialFilterRect(lon - 1e-4, lat - 1e-4, lon + 1e-4, lat + 1e-4); lyr.ResetReading()
            f = next((f for f in lyr if f.GetGeometryRef().Contains(pt)), None)
            if f is None:                                   # coastal sites: nearest catchment, with its distance
                lyr.SetSpatialFilterRect(lon - 0.02, lat - 0.02, lon + 0.02, lat + 0.02); lyr.ResetReading()
                best = min(((g.GetGeometryRef().Distance(pt), g) for g in lyr), default=None, key=lambda x: x[0])
                res[s] = None if best is None else dict({k: best[1].GetField(k) for k in fields}, nearest_deg=round(best[0], 5))
            else:
                res[s] = {k: f.GetField(k) for k in fields}
        done[r["inventory_id"]] = res
    json.dump(done, open(store, "w"), ensure_ascii=False)
    print(len(done), "of", len(sites), "sites done")


def ugrh_fc():
    import ee
    W = ogr.Open(WATER)                   # keep the dataset referenced (see step_sites)
    lyr = W.GetLayerByName("surface_water_balance_ugrh_2020")
    return ee.FeatureCollection([{"type": "Feature", "geometry": json.loads(f.GetGeometryRef().SimplifyPreserveTopology(0.01).ExportToJson()),
                                  "properties": {"cdugf": int(f.GetField("cdugf"))}} for f in lyr])


def step_grace():
    import ee; ee.Initialize(project=EE_PROJECT); fc = ugrh_fc()
    col = ee.ImageCollection("NASA/GRACE/MASS_GRIDS_V04/MASCON_CRI").select("lwe_thickness")
    red = lambda img: img.reduceRegions(fc, ee.Reducer.mean(), scale=11132).map(
        lambda ft: ee.Feature(None, {"cdugf": ft.get("cdugf"), "date": img.date().format("YYYY-MM-dd"), "tws_cm": ft.get("mean")}))
    n = col.size().getInfo(); lst = col.toList(n); rows = []
    for i in range(0, n, 40):
        rows += [x["properties"] for x in ee.ImageCollection(lst.slice(i, min(i + 40, n))).map(red).flatten().getInfo()["features"]]
    with open(os.path.join(OUTD, "grace_tws_ugrh_monthly.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["cdugf", "date", "tws_cm"]); w.writeheader(); w.writerows(rows)


def step_gldas(budget_s=95):
    """Monthly means of daily GLDAS-2.2 CLSM-DA, 6 months per request ('Too many concurrent aggregations' above that)."""
    import ee; ee.Initialize(project=EE_PROJECT); fc = ugrh_fc()
    g = ee.ImageCollection("NASA/GLDAS/V022/CLSM/G025/DA1D").select(["GWS_tavg", "TWS_tavg"])
    months = [(y, m) for y in range(2003, 2027) for m in range(1, 13) if (2003, 2) <= (y, m) <= (2026, 9)]
    def feats(y, m):
        s = ee.Date.fromYMD(y, m, 1); img = g.filterDate(s, s.advance(1, "month")).mean()
        return img.reduceRegions(fc, ee.Reducer.mean(), scale=11132).map(lambda ft: ee.Feature(None, {
            "cdugf": ft.get("cdugf"), "month": s.format("YYYY-MM"), "gws_mm": ft.get("GWS_tavg"), "tws_mm": ft.get("TWS_tavg")}))
    store = os.path.join(OUTD, "gldas_clsm_gws_ugrh_monthly.csv")
    exists = os.path.exists(store) and os.path.getsize(store) > 0
    have = {r["month"] for r in csv.DictReader(open(store))} if exists else set()
    todo = [(y, m) for y, m in months if f"{y:04d}-{m:02d}" not in have]
    t0 = time.time()
    with open(store, "a", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["cdugf", "month", "gws_mm", "tws_mm"])
        if not exists:
            w.writeheader()
        for i in range(0, len(todo), 6):
            if time.time() - t0 > budget_s:
                break
            got = ee.FeatureCollection([feats(y, m) for y, m in todo[i:i + 6]]).flatten().getInfo()["features"]
            w.writerows([x["properties"] for x in got]); fh.flush()


def step_rasters():
    import ee; ee.Initialize(project=EE_PROJECT)
    start, end = "2003-02-01", "2024-10-01"
    with_t = lambda img: ee.Image.constant(img.date().difference(ee.Date("2003-01-01"), "year")).float().rename("t").addBands(img.float())
    grace = ee.ImageCollection("NASA/GRACE/MASS_GRIDS_V04/MASCON_CRI").select("lwe_thickness").filterDate(start, end)
    gr = grace.map(with_t).reduce(ee.Reducer.linearFit()).select("scale").multiply(10)            # cm -> mm per year
    gl = ee.ImageCollection("NASA/GLDAS/V022/CLSM/G025/DA1D").select("GWS_tavg").filterDate(start, end)
    ks = ee.List.sequence(0, ee.Date(end).difference(ee.Date(start), "month").subtract(1))
    glm = ee.ImageCollection(ks.map(lambda k: gl.filterDate(ee.Date(start).advance(k, "month"), ee.Date(start).advance(ee.Number(k).add(1), "month"))
                                    .mean().set("system:time_start", ee.Date(start).advance(k, "month").millis())))
    gw = glm.map(with_t).reduce(ee.Reducer.linearFit()).select("scale")
    region = ee.Geometry.Rectangle([-74.5, -34.5, -28.5, 6.0], None, False)
    for name, img, scale in [("grace_tws_trend_2003_2024.tif", gr, 55659.745), ("gldas_gws_trend_2003_2024.tif", gw, 27829.87)]:
        urllib.request.urlretrieve(img.getDownloadURL({"region": region, "scale": scale, "crs": "EPSG:4326", "format": "GEO_TIFF"}),
                                   os.path.join(OUTD, name))


def step_export():
    """Small GeoJSON copies (simplified 0.01 deg) for plotting outside QGIS."""
    W = ogr.Open(WATER); T = ogr.Open(TERRITORIAL)
    def fc(lyr, fields, where=None):
        if where:
            lyr.SetAttributeFilter(where)
        return {"type": "FeatureCollection", "features": [{"type": "Feature", "geometry": json.loads(f.GetGeometryRef().SimplifyPreserveTopology(0.01).ExportToJson()),
                                                           "properties": {k: f.GetField(k) for k in fields}} for f in lyr]}
    bal = {}
    for s in SCEN:
        for f in W.GetLayerByName(f"surface_water_balance_ugrh_{s}"):
            bal.setdefault(int(f.GetField("cdugf")), {})[s] = {k: f.GetField(k) for k in ("dsclasse", "baixo", "moderado", "alto", "muito_alto", "critico", "intermitente")}
    gw = {int(f.GetField("CDUGF")): {k: f.GetField(k) for k in ("ARKM2", "ARAFLAQKM2", "VZRPD", "VZRPE", "NMRHI")}
          for f in W.GetLayerByName("groundwater_availability_ugrh_exploitable_recharge")}
    u = fc(W.GetLayerByName("surface_water_balance_ugrh_2020"), ["cdugf", "nmugf"])
    for ft in u["features"]:
        c = int(ft["properties"]["cdugf"]); ft["properties"]["balance"] = bal[c]; ft["properties"]["gw"] = gw.get(c)
    json.dump(u, open(os.path.join(OUTD, "ugrh_balance_gw.geojson"), "w"), ensure_ascii=False)
    json.dump(fc(W.GetLayerByName("surface_hydrographic_regions"), ["RHI_SG", "RHI_NM", "RHI_AR_KM2"]), open(os.path.join(OUTD, "hydro_regions.geojson"), "w"), ensure_ascii=False)
    json.dump(fc(T.GetLayerByName("all_layers"), ["abbrev_state", "name_state"], "source_layer = 'states'"), open(os.path.join(OUTD, "states.geojson"), "w"), ensure_ascii=False)


def run(steps=None, budget_s=95):
    for step in steps or STEPS:
        print("step", step)
        fn = globals()[f"step_{step}"]
        fn(budget_s=budget_s) if step in ("microbasins", "gldas") else fn()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--repo", help="repo root (env BRAZIL_REPO)")
    ap.add_argument("--out", help="output folder (env AGU_PULL_OUT); use a fresh one for validation re-pulls")
    ap.add_argument("--steps", default=",".join(ALL_STEPS), help="comma-separated, from: " + ",".join(ALL_STEPS))
    ap.add_argument("--ee-project", help="Earth Engine Cloud project (env EE_PROJECT)")
    ap.add_argument("--water-gpkg", help="env BRAZIL_WATER_GPKG")
    ap.add_argument("--territorial-gpkg", help="env BRAZIL_TERRITORIAL_GPKG")
    ap.add_argument("--microbasin-src", help="env AGU_MICROBASIN_SRC: GDAL path of ANA's catchment balance GeoPackage")
    ap.add_argument("--budget-s", type=float, default=95,
                    help="seconds per call for the resumable steps (95 on the Mac, set by the device bridge's timeout)")
    a = ap.parse_args(argv)
    steps = [x.strip() for x in a.steps.split(",") if x.strip()]
    bad = sorted(set(steps) - set(ALL_STEPS))
    if bad:
        ap.error(f"unknown steps {bad}")
    configure(a.repo, a.out, a.ee_project, steps, a.water_gpkg, a.territorial_gpkg, a.microbasin_src)
    print("repo", REPO, "| out", OUTD, "| steps", STEPS)
    run(STEPS, a.budget_s)


if __name__ == "__main__":
    main()
elif _EXEC:                      # exec() in the QGIS console, as on 2026-12-03
    configure()
    run(STEPS)
