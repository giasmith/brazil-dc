"""Pull Brazil surface-water and groundwater data into clean_data/water/brazil_water.gpkg.

Run inside QGIS (Python console or the QGIS MCP execute_code tool), one step at a time or all:
    exec(open("<repo>/scripts/pull_brazil_water.py").read(), {"REPO": "<repo>", "STEPS": ["regions", ...]})

Downloads go to a temporary folder outside OneDrive (/tmp/brazil_water_dl, or $BRAZIL_WATER_DL); only the packaged layers are kept.
Needs QGIS's Python (qgis.core). On a machine without QGIS (e.g. UVA Rivanna) this script does not run: copy
clean_data/water/brazil_water.gpkg from the Mac instead (see DATA_MANIFEST.md). Paths: REPO from the exec() globals,
else $BRAZIL_REPO, else the folder above scripts/.
Each step appends one row per layer to clean_data/water/water_sources_manifest.csv (URL, retrieval time,
bytes and SHA-256 of the file downloaded, feature count, CRS, licence). National layers are kept whole; the two
fine-grained layers (catchment water balance, Water Security Index) are kept for Ceara only, as chosen on 2026-12-02.

Sources
  ANA (Agencia Nacional de Aguas e Saneamento Basico), SNIRH metadata portal and SNIRH ArcGIS services
  GWDBrazil: Uchoa et al. (2025), A Groundwater Wells Database for Brazil, Zenodo 10.5281/zenodo.16755455, CC BY 4.0
"""
import csv, datetime, hashlib, json, os, subprocess
from osgeo import gdal
from qgis.core import (QgsVectorLayer, QgsVectorFileWriter, QgsProject, QgsFeatureRequest, QgsCoordinateTransform,
                       QgsCoordinateReferenceSystem, QgsGeometry)

# Repo root: the exec() global REPO, else $BRAZIL_REPO, else the folder above scripts/ (when run as a file).
REPO = (globals().get("REPO") or os.environ.get("BRAZIL_REPO")
        or (os.path.dirname(os.path.dirname(os.path.abspath(__file__))) if "__file__" in globals() else None))
if not REPO:
    raise RuntimeError("Pass REPO in the exec() globals or set BRAZIL_REPO to the repo root.")
STEPS = globals().get("STEPS") or ["regions", "uph", "water_bodies", "balance_ugrh", "balance_ceara", "ish_ceara",
                                   "aquifers", "domains", "gw_availability", "aquifer_availability", "wells"]
OUT = os.path.join(REPO, "clean_data", "water"); os.makedirs(OUT, exist_ok=True)
GPKG = os.path.join(OUT, "brazil_water.gpkg")
MANIFEST = os.path.join(OUT, "water_sources_manifest.csv")
DL = os.environ.get("BRAZIL_WATER_DL", "/tmp/brazil_water_dl"); os.makedirs(DL, exist_ok=True)   # e.g. /scratch/$USER/brazil_water_dl
NOW = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
ANA_LICENCE = "ANA open data: reproduction permitted with source cited"
gdal.SetConfigOption("GDAL_HTTP_TIMEOUT", "120"); gdal.SetConfigOption("GDAL_HTTP_MAX_RETRY", "3")

# ------------------------------------------------------------------ helpers
def download(url, name):
    """Stream a file to the temporary folder (not OneDrive); return path, bytes, sha256."""
    path = os.path.join(DL, name)
    if not os.path.exists(path):                       # streaming read: some ANA links refuse HTTP range requests
        part = path + ".part"
        if os.path.exists(part): os.remove(part)
        assert gdal.CopyFile("/vsicurl_streaming/" + url, part) == 0, url
        os.replace(part, path)                         # only a complete download gets the final name
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""): h.update(chunk)
    return path, os.path.getsize(path), h.hexdigest()

def first_shp(vsi_zip):
    for f in gdal.ReadDirRecursive(vsi_zip) or []:
        if f.lower().endswith(".shp"): return f"{vsi_zip}/{f}"
    raise RuntimeError("no .shp in " + vsi_zip)

def write(layer, name, request=None):
    """Write a QGIS layer (optionally filtered) into the package GeoPackage, keeping its own CRS."""
    assert layer.isValid(), name
    opts = QgsVectorFileWriter.SaveVectorOptions()
    opts.driverName = "GPKG"; opts.layerName = name; opts.fileEncoding = "UTF-8"
    opts.actionOnExistingFile = (QgsVectorFileWriter.CreateOrOverwriteLayer if os.path.exists(GPKG)
                                 else QgsVectorFileWriter.CreateOrOverwriteFile)
    if request is not None:
        opts.filterExtent = request.get("rect"); opts.onlySelectedFeatures = False
        if request.get("fids") is not None:
            layer.selectByIds(request["fids"]); opts.onlySelectedFeatures = True
    res = QgsVectorFileWriter.writeAsVectorFormatV3(layer, GPKG, QgsProject.instance().transformContext(), opts)
    assert res[0] == QgsVectorFileWriter.NoError, (name, res)
    out = QgsVectorLayer(f"{GPKG}|layername={name}", name, "ogr"); n = out.featureCount()
    return n, out.crs().authid()

def log(row):
    new = not os.path.exists(MANIFEST)
    rows = [] if new else [r for r in csv.DictReader(open(MANIFEST, encoding="utf-8")) if r["layer"] != row["layer"]]
    rows.append(row)
    cols = ["layer", "theme", "source", "title", "url", "retrieved_utc", "download_bytes", "download_sha256", "features",
            "crs", "coverage", "licence", "note"]
    with open(MANIFEST, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols); w.writeheader(); [w.writerow({c: r.get(c, "") for c in cols}) for r in rows]
    print(f"  {row['layer']}: {row['features']} features, {row['crs']}")

def ceara():
    """Ceara state polygon from the workspace's IBGE layer (EPSG:4326)."""
    src = os.path.join(REPO, "clean_data", "brazil_territorial_layers.gpkg")
    L = QgsVectorLayer(f"{src}|layername=all_layers", "s", "ogr")
    L.setSubsetString("\"source_layer\" = 'states' AND \"abbrev_state\" = 'CE'")
    f = next(L.getFeatures()); return QgsGeometry(f.geometry()), L.crs()

def ceara_subset(layer):
    """Feature ids of `layer` that intersect Ceara (whole features kept, not clipped), and the filter rectangle."""
    g, crs = ceara()
    if crs != layer.crs():
        g.transform(QgsCoordinateTransform(crs, layer.crs(), QgsProject.instance()))
    eng = QgsGeometry.createGeometryEngine(g.constGet()); eng.prepareGeometry()
    req = QgsFeatureRequest().setFilterRect(g.boundingBox()).setNoAttributes()
    fids = [f.id() for f in layer.getFeatures(req) if eng.intersects(f.geometry().constGet())]
    return fids, g.boundingBox()

def featureserver(url, title):
    return QgsVectorLayer(f"crs='EPSG:4674' url='{url}'", title, "arcgisfeatureserver")

# ------------------------------------------------------------------ steps
MD = "https://metadados.snirh.gov.br"
def step_regions():
    u = f"{MD}/geonetwork/srv/api/records/fe192ba0-45a9-4215-90a5-3fba6abea174/attachments/SNIRH_RHI.zip"
    p, b, h = download(u, "SNIRH_RHI.zip"); L = QgsVectorLayer(first_shp("/vsizip/" + p), "rh", "ogr")
    n, crs = write(L, "surface_hydrographic_regions")
    log(dict(layer="surface_hydrographic_regions", theme="surface", source="ANA", title="Divisão Hidrográfica Nacional: 12 Regiões Hidrográficas (CNRH)",
             url=u, retrieved_utc=NOW, download_bytes=b, download_sha256=h, features=n, crs=crs, coverage="Brazil", licence=ANA_LICENCE))
def step_uph():
    u = f"{MD}/geonetwork/srv/api/records/fe192ba0-45a9-4215-90a5-3fba6abea174/attachments/SNIRH_UPH.zip"
    p, b, h = download(u, "SNIRH_UPH.zip"); L = QgsVectorLayer(first_shp("/vsizip/" + p), "uph", "ogr")
    n, crs = write(L, "surface_water_planning_units_uph")
    log(dict(layer="surface_water_planning_units_uph", theme="surface", source="ANA", title="Unidades de Planejamento Hídrico (UPH)",
             url=u, retrieved_utc=NOW, download_bytes=b, download_sha256=h, features=n, crs=crs, coverage="Brazil", licence=ANA_LICENCE))
def step_water_bodies():
    u = f"{MD}/files/7d054e5a-8cc9-403c-9f1a-085fd933610c/geoft_bho_massa_dagua_v2019.zip"
    p, b, h = download(u, "geoft_bho_massa_dagua_v2019.zip"); L = QgsVectorLayer(first_shp("/vsizip/" + p), "md", "ogr")
    n, crs = write(L, "surface_water_bodies_2019")
    log(dict(layer="surface_water_bodies_2019", theme="surface", source="ANA", title="Massas d'Água, versão 2019 (lakes, reservoirs and other water bodies)",
             url=u, retrieved_utc=NOW, download_bytes=b, download_sha256=h, features=n, crs=crs, coverage="Brazil", licence=ANA_LICENCE,
             note="Field definitions: dicionario_dados_massa_dagua.pdf on the same metadata record"))
def step_balance_ugrh():
    u = f"{MD}/geonetwork/srv/api/records/35f247ac-b5c4-419e-9bdb-dcb20defb1f4/attachments/balanco_hidrico_quantitativo_ugrh.gpkg"
    p, b, h = download(u, "balanco_hidrico_quantitativo_ugrh.gpkg")
    du = f"{MD}/geonetwork/srv/api/records/35f247ac-b5c4-419e-9bdb-dcb20defb1f4/attachments/dicionariobalanco.xlsx"
    dp, _, _ = download(du, "dicionariobalanco.xlsx")
    import shutil; shutil.copy(dp, os.path.join(OUT, "dicionario_balanco_hidrico_ANA.xlsx"))
    from osgeo import ogr
    ds = ogr.Open(p)
    for i in range(ds.GetLayerCount()):
        src = ds.GetLayerByIndex(i).GetName(); name = "surface_water_balance_ugrh_" + src.split("_")[-1]
        n, crs = write(QgsVectorLayer(f"{p}|layername={src}", src, "ogr"), name)
        log(dict(layer=name, theme="surface", source="ANA", title=f"Balanço Hídrico Quantitativo por UGRH ({src})",
                 url=u, retrieved_utc=NOW, download_bytes=b, download_sha256=h, features=n, crs=crs, coverage="Brazil", licence=ANA_LICENCE,
                 note="bal_perc = withdrawal demand / Q95 availability; classes low <5%, medium 5-30%, high 30-70%, very high 70-100%, critical >100%. "
                      "Fields: dicionario_balanco_hidrico_ANA.xlsx"))
def step_balance_ceara():
    u = f"{MD}/files/35f247ac-b5c4-419e-9bdb-dcb20defb1f4/balanco_hidrico_quantitativo_microbacia.gpkg"
    for scen in ("2020", "2040", "2040mc"):
        src = f"balanco_hidrico_quantitativo_microbacia_{scen}"
        L = QgsVectorLayer(f"/vsicurl/{u}|layername={src}", src, "ogr")          # read remotely through the spatial index
        fids, rect = ceara_subset(L)
        name = f"surface_water_balance_microbasin_{scen}_ceara"
        n, crs = write(L, name, {"rect": rect, "fids": fids})
        log(dict(layer=name, theme="surface", source="ANA", title=f"Balanço Hídrico Quantitativo por microbacia, BHO 2017 ({scen})",
                 url=u, retrieved_utc=NOW, download_bytes="remote read (Ceará features only)", download_sha256="", features=n, crs=crs,
                 coverage="Ceará (catchments intersecting the state)", licence=ANA_LICENCE,
                 note="2040mc = 2040 with a climate-change scenario. National file has 401,275 catchments per scenario (3.9 GB)."))
def step_ish_ceara():
    for zipname, year in (("ISH_Brasil.zip", "2035"), ("ISH_2017.zip", "2017")):
        u = f"{MD}/files/c349dc5a-0c01-4f14-9519-e3340fef2c66/{zipname}"
        p, b, h = download(u, zipname); L = QgsVectorLayer(first_shp("/vsizip/" + p), "ish", "ogr")
        fids, rect = ceara_subset(L)
        name = f"surface_water_security_index_{year}_ceara"
        n, crs = write(L, name, {"rect": rect, "fids": fids})
        log(dict(layer=name, theme="surface", source="ANA (Plano Nacional de Segurança Hídrica)", title=f"Índice de Segurança Hídrica (ISH) {year}",
                 url=u, retrieved_utc=NOW, download_bytes=b, download_sha256=h, features=n, crs=crs,
                 coverage="Ceará (units intersecting the state)", licence=ANA_LICENCE,
                 note="Human, economic, ecosystem and resilience dimensions; methodology Metodologia_ISH.pdf on the metadata record"))
def step_aquifers():
    u = f"{MD}/geonetwork/srv/api/records/3ec60e4f-85ea-4ba7-a90c-734b57594f90/attachments/GEOFT_SISTEMA_AQUIFERO_AFLORANTE.zip"
    p, b, h = download(u, "GEOFT_SISTEMA_AQUIFERO_AFLORANTE.zip"); L = QgsVectorLayer(first_shp("/vsizip/" + p), "aq", "ogr")
    n, crs = write(L, "groundwater_aquifer_systems_outcrop")
    log(dict(layer="groundwater_aquifer_systems_outcrop", theme="groundwater", source="ANA (GESUB, 2013)", title="Sistemas Aquíferos aflorantes, 1:1,000,000",
             url=u, retrieved_utc=NOW, download_bytes=b, download_sha256=h, features=n, crs=crs, coverage="Brazil", licence=ANA_LICENCE,
             note="181 aquifers / aquifer systems classed porous, fractured or karst; includes recharge and exploitable-reserve fields"))
def step_domains():
    u = f"{MD}/files/226381bf-48bd-4c75-8b3e-2372157438fb/GEOFT_DOMINIO_HIDROGEOLOGICO.zip"
    p, b, h = download(u, "GEOFT_DOMINIO_HIDROGEOLOGICO.zip"); L = QgsVectorLayer(first_shp("/vsizip/" + p), "dom", "ogr")
    n, crs = write(L, "groundwater_hydrogeological_domains")
    log(dict(layer="groundwater_hydrogeological_domains", theme="groundwater", source="ANA / SGB-CPRM (2007)", title="Domínios e subdomínios hidrogeológicos",
             url=u, retrieved_utc=NOW, download_bytes=b, download_sha256=h, features=n, crs=crs, coverage="Brazil", licence=ANA_LICENCE))
def step_gw_availability():
    base = "https://www.snirh.gov.br/arcgis/rest/services/SNIRH2016/Disponibilidade_hidrica_subterranea_UGRH/FeatureServer"
    for lid, tag, title in ((0, "direct_recharge", "Recarga Potencial Direta (m³/s)"), (1, "exploitable_recharge", "Recarga Potencial Explotável (m³/s)")):
        L = featureserver(f"{base}/{lid}", title); name = f"groundwater_availability_ugrh_{tag}"
        n, crs = write(L, name)
        log(dict(layer=name, theme="groundwater", source="ANA (SNIRH)", title=f"Disponibilidade hídrica subterrânea por UGRH: {title}",
                 url=f"{base}/{lid}", retrieved_utc=NOW, download_bytes="feature service", features=n, crs=crs, coverage="Brazil", licence=ANA_LICENCE,
                 note="ANA estimates national groundwater availability at about 13,205 m3/s, with well withdrawals about 8% of exploitable reserves (2021)"))
def step_aquifer_availability():
    base = "https://www.snirh.gov.br/arcgis/rest/services/SNIRH2016/Disponibilidade_hidrica_sistemas_aquiferos/FeatureServer"
    for lid, tag in ((0, "porous"), (1, "karst"), (2, "fractured")):
        L = featureserver(f"{base}/{lid}", tag); name = f"groundwater_aquifer_availability_{tag}"
        n, crs = write(L, name)
        log(dict(layer=name, theme="groundwater", source="ANA (SNIRH)", title=f"Disponibilidade hídrica dos sistemas aquíferos ({tag})",
                 url=f"{base}/{lid}", retrieved_utc=NOW, download_bytes="feature service", features=n, crs=crs, coverage="Brazil", licence=ANA_LICENCE))
def step_wells():
    u = "https://zenodo.org/api/records/16755455/files/data.rar/content"
    p, b, h = download(u, "gwdbrazil_data.rar")
    rd, _, _ = download("https://zenodo.org/api/records/16755455/files/README_08_06_2025.txt/content", "GWDBrazil_README.txt")
    import shutil; shutil.copy(rd, os.path.join(OUT, "GWDBrazil_README_08_06_2025.txt"))
    listing = gdal.ReadDirRecursive("/vsirar/" + p)                                 # GDAL built with libarchive reads RAR in place
    if listing:
        shps = {os.path.basename(f): f"/vsirar/{p}/{f}" for f in listing if f.lower().endswith(".shp")}
    else:                                                                            # otherwise unpack into the temporary folder
        x = os.path.join(DL, "gwdbrazil"); os.makedirs(x, exist_ok=True)
        if not any(f.endswith(".shp") for _, _, fs in os.walk(x) for f in fs):
            subprocess.run(["/usr/bin/bsdtar", "-xf", p, "-C", x], check=True)      # macOS bsdtar reads RAR
        shps = {f: os.path.join(dp, f) for dp, _, fs in os.walk(x) for f in fs if f.lower().endswith(".shp")}
    print("  shapefiles in archive:", sorted(shps))
    for shp, name, title in (("SIAGAS_data.shp", "groundwater_wells_siagas_gwdbrazil", "Wells (SIAGAS, quality-controlled)"),
                             ("SIAGAS_data_flagged.shp", "groundwater_wells_siagas_flagged_gwdbrazil", "Wells flagged by the cross-verification"),
                             ("Additional_data.shp", "groundwater_wells_additional_gwdbrazil", "Wells from additional sources")):
        if shp not in shps: print("  missing", shp); continue
        n, crs = write(QgsVectorLayer(shps[shp], name, "ogr"), name)
        log(dict(layer=name, theme="groundwater", source="GWDBrazil (Uchôa et al. 2025, with SGB)", title=title, url=u, retrieved_utc=NOW,
                 download_bytes=b, download_sha256=h, features=n, crs=crs, coverage="Brazil", licence="CC BY 4.0",
                 note="Zenodo 10.5281/zenodo.16755455; RIMAS daily monitoring series are in the archive's csv folder"))

for s in STEPS:
    print("step", s); globals()["step_" + s]()
print("package:", GPKG)
