"""Update the living data-center inventory (2026-12-02).

    python3 update_dc_inventory_2026_12.py <repo_root> <work_dir> <out_dir>

Inputs
  <repo_root>/map_explorer/data/brazilian_data_centers.csv       current living inventory (119 rows)
  <repo_root>/clean_data/brazil_territorial_layers.gpkg           municipality centroids for rows without facility coordinates
  <work_dir>/pdb_br_classified.csv                                PeeringDB Brazil facilities (API names 2026-12-02, KML
                                                                  attributes 2026-05-25), classified by hand-checked rules
Outputs (<out_dir>)
  brazilian_data_centers.csv          living inventory: the 6 explorer columns unchanged in meaning + provenance columns
  inventory_changelog_2026-12-02.csv  one line per changed, added or removed record
  peeringdb_not_added_2026-12-02.csv  PeeringDB facilities left out (IX nodes, network PoPs, ISP sites, tenants), with reason

Sourcing rule (Data Center Map terms forbid copying its listings into another database): nothing here is taken from
Data Center Map. New facilities come from PeeringDB (operator-maintained), operator press releases, government records
(CZPE, MME, ONS) and the press; every added row carries its source URL.
"""
import csv, math, re, sys, unicodedata
from pathlib import Path
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gpkg_read import read_layer

ROOT, WORK, OUT = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]); OUT.mkdir(parents=True, exist_ok=True)
TODAY = "2026-12-02"
inv = pd.read_csv(ROOT / "map_explorer" / "data" / "brazilian_data_centers.csv", dtype=str, keep_default_na=False)
assert len(inv) == 119
pdb = pd.read_csv(WORK / "pdb_br_classified.csv")
pdb["fac_id"] = pdb["fac_id"].astype(int)
P = pdb.set_index("fac_id")

def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z ]", " ", s).split()
def nkey(s): return " ".join(norm(s))
munis = read_layer(ROOT / "clean_data" / "brazil_territorial_layers.gpkg", "municipalities", ("name_muni", "abbrev_state"))
def cent(polys):
    ring = max((p[0] for p in polys), key=len); xs = [p[0] for p in ring]; ys = [p[1] for p in ring]
    return sum(ys) / len(ys), sum(xs) / len(xs)
MUNI, OFFICIAL = {}, {}
for m in munis:
    if m["polys"]:
        MUNI.setdefault(nkey(m["name_muni"]), []).append((m["abbrev_state"], cent(m["polys"])))
        OFFICIAL[(nkey(m["name_muni"]), m["abbrev_state"])] = m["name_muni"]
def official(city, uf):
    if not isinstance(city, str) or not city: return city
    k = CITY_FIX.get(nkey(city), nkey(city))
    return OFFICIAL.get((k, uf), city)
CITY_FIX = {"salvador de bahia": "salvador"}
def muni_lookup(city, uf=""):
    k = CITY_FIX.get(nkey(city), nkey(city))
    hits = MUNI.get(k, [])
    if uf: hits = [h for h in hits if h[0] == uf] or hits
    return hits[0] if len(hits) >= 1 and (uf or len(hits) == 1) else (hits[0] if hits else None)

COLS = ["Operator & Campus", "Location & Coordinates", "Status", "Total Capacity (MW)", "Cooling & Important Metrics",
        "Official Documentation", "Inventory ID", "State", "Coordinate Precision", "Capacity Basis", "Capacity Source",
        "PeeringDB IDs", "Sources", "Verification", f"Change {TODAY}", "In Sep-2026 Snapshot"]
log = []
def loc_str(city, uf, lat=None, lon=None):
    city = "" if (city is None or (isinstance(city, float) and math.isnan(city))) else str(city)
    s = (f"{city}, {uf}" if city else uf) if uf else city
    return f"{s} ({lat:.4f}, {lon:.4f})" if lat is not None else s

# ------------------------------------------------------------------ 1. existing rows: provenance + corrections
rows = []
for i, r in inv.iterrows():
    n = i + 1
    d = {c: r.get(c, "") for c in COLS[:6]}
    m = re.search(r",\s*([A-Z]{2})\b", d["Location & Coordinates"])
    uf0 = m.group(1) if m else ""
    if not uf0:   # rows that name only a state or a region ("São Paulo State", "Osasco/São Paulo region")
        for nm_, code_ in (("são paulo", "SP"), ("rio de janeiro", "RJ")):
            if nm_ in d["Location & Coordinates"].lower(): uf0 = code_; break
    has_xy = bool(re.search(r"\(\s*-?\d+(\.\d+)?\s*,\s*-?\d", d["Location & Coordinates"]))   # "(TBD)" is not a coordinate
    d.update({"Inventory ID": f"BRDC-{n:04d}", "State": uf0, "PeeringDB IDs": "", "Sources": "",
              "Coordinate Precision": "as recorded (unverified)" if has_xy else "none (city or state only)",
              "Capacity Basis": "not stated in source", "Verification": "", f"Change {TODAY}": "",
              "In Sep-2026 Snapshot": "yes" if n <= 110 else "no (added 2026-10-05)",
              "Capacity Source": "Sep-2026 inventory, value not traced to a cited source" if re.match(r"^\d", d["Total Capacity (MW)"])
                                 else ("not published" if d["Total Capacity (MW)"] in ("", "Undisclosed") else "")})
    if d["Total Capacity (MW)"] == "": d["Total Capacity (MW)"] = "Not published"
    rows.append(d)

def upd(n, why, **kw):
    d = rows[n - 1]; before = {k: d[k] for k in kw}
    for k, v in kw.items():
        d[k.replace("_", " ") if k not in d else k] = v
    d[f"Change {TODAY}"] = (d[f"Change {TODAY}"] + "; " if d[f"Change {TODAY}"] else "") + why
    log.append({"Inventory ID": d["Inventory ID"], "Action": "updated", "Record": d["Operator & Campus"], "Detail": why})

def pdb_fix(n, fid_main, extra_ids=(), rename=None, city=None):
    """Replace location with the PeeringDB facility record (operator-maintained)."""
    f = P.loc[fid_main]; d = rows[n - 1]
    uf = d["State"] or (f.state if isinstance(f.state, str) else "")
    c = official(city or f.city, uf)
    ids = ";".join(str(x) for x in (fid_main, *extra_ids))
    if not pd.isna(f.lat):
        old = d["Location & Coordinates"]
        oc = re.search(r"\((-?[\d.]+),\s*(-?[\d.]+)\)", old)
        shift = ""
        if oc:
            la, lo = float(oc.group(1)), float(oc.group(2))
            km = 6371 * 2 * math.asin(math.sqrt(math.sin(math.radians(f.lat - la) / 2) ** 2 + math.cos(math.radians(la)) *
                                                 math.cos(math.radians(f.lat)) * math.sin(math.radians(f.lon - lo) / 2) ** 2))
            shift = f" (moved {km:.1f} km)"
        d["Location & Coordinates"] = loc_str(c, uf, f.lat, f.lon); d["Coordinate Precision"] = "facility (PeeringDB)"
        why = f"location from PeeringDB fac {fid_main}{shift}"
    else:
        why = f"matched to PeeringDB fac {fid_main} (no coordinates there)"
    d["PeeringDB IDs"] = ids
    d["Verification"] = "facility listed by its operator in PeeringDB"
    if rename: d["Operator & Campus"] = rename; why += f"; renamed to '{rename}'"
    upd(n, why)

pdb_fix(2, 5226, (12037, 12267, 13397, 14820, 14821))
upd(2, "capacity basis noted", **{"Capacity Basis": "campus power (substation ~600 MW consumption; 450 MW IT at full build-out, 17 buildings)",
       "Capacity Source": "Scala via DCD (2024, 2026)", "Sources": "https://www.datacenterdynamics.com/br/not%C3%ADcias/engie-e-scala-data-centers-inauguram-subesta%C3%A7%C3%A3o-el%C3%A9trica-para-atender-ao-campus-tambor%C3%A9/"})
upd(1, "AI City figures from MME/Scala noted", **{"Capacity Basis": "announced full build-out; MME reserved 1,800 MW of demand by 2033; phase 1 = 54 MW IT; Scala cites up to 5 GW",
       "Capacity Source": "4,750 is the Sep-2026 value (Interglobix); MME/Scala via DCD 2026 give 54 MW / 1.8 GW / 5 GW",
       "Sources": "https://www.datacenterdynamics.com/br/not%C3%ADcias/minist%C3%A9rio-de-minas-e-energia-autoriza-reserva-energ%C3%A9tica-para-a-scala-ai-city/",
       "Verification": "project confirmed by MME ordinance; capacity figure differs by source"})
pdb_fix(4, 7589, (7590,))
pdb_fix(5, 7582)
pdb_fix(6, 3913)
pdb_fix(7, 1585); pdb_fix(8, 1283, city="Barueri"); pdb_fix(9, 4309); pdb_fix(10, 165, city="Barueri")
pdb_fix(11, 1586); pdb_fix(12, 1899)
pdb_fix(13, 2812, rename="Ascenty - CPS01 (Campinas)")
pdb_fix(15, 5140)
pdb_fix(16, 7592, rename="Ascenty - RJO01 (Rio de Janeiro)"); pdb_fix(17, 7593, rename="Ascenty - RJO02 (Rio de Janeiro)")
pdb_fix(18, 7579, rename="Ascenty - SPO01 (Osasco campus)")
upd(19, "flagged: may be SPO05, announced Jul 2025 and operating since May 2026 (added separately below)",
    Verification="not matched; possible duplicate of Ascenty SPO05")
pdb_fix(20, 7591, rename="Ascenty - PLN01 (Paulínia)")
pdb_fix(21, 15093); pdb_fix(23, 13381)
for n, fid in ((24, 11612), (25, 11613), (26, 11611), (30, 11609)):
    pdb_fix(n, fid)
pdb_fix(27, 11610)
upd(27, "status Planned -> Commissioned (Elea listed two operating Brasília sites in Oct 2025)", Status="Commissioned",
    Sources="https://www.baguete.com.br/public/noticias/elea-vai-construir-data-center-para-a-petrobras")
rows[27]["PeeringDB IDs"] = "5375"
upd(28, "Elea RJO1 is at the Parque Olímpico (Jacarepaguá), not downtown; capacity 10 MW per Elea",
    **{"Location & Coordinates": loc_str("Rio de Janeiro", "RJ", -22.9773, -43.3955), "Coordinate Precision": "approximate (Parque Olímpico)",
       "Total Capacity (MW)": "10", "Capacity Source": "Elea at DCD Connect 2025 via Mobile Time",
       "Sources": "https://www.mobiletime.com.br/noticias/05/11/2025/rio-ai-city-hyperscalers/", "Verification": "operator statement"})
upd(29, "RIO2 is RJO2, first phase of Elea's Rio AI City; status and capacity from Elea",
    **{"Operator & Campus": "Elea Data Centers - Rio AI City (RJO2 onward)", "Status": "Under Construction",
       "Location & Coordinates": loc_str("Rio de Janeiro", "RJ", -22.9773, -43.3955), "Coordinate Precision": "approximate (Parque Olímpico)",
       "Total Capacity (MW)": "1500", "Capacity Basis": "initial campus energy capacity; expandable to 3,200 MW by 2032; RJO2 first delivery ~80 MW",
       "Capacity Source": "Elea press releases 2025-2026", "Official Documentation": "https://datacenterdynamics.com/br/not%C3%ADcias/elea-anuncia-a-rio-ai-city-projeto-de-campus-de-data-centers-com-capacidade-de-at%C3%A9-32-gw/",
       "Sources": "https://teletime.com.br/08/06/2026/elea-data-centers-anuncia-aporte-de-us-550-milhoes-no-rio-ai-city/", "Verification": "operator announcement"})
for n in (31, 32, 33, 34):
    upd(n, "flagged", Verification="not matched; Tecto is V.tal's data-center company, so these may overlap Tecto rows; capacity unsourced")
pdb_fix(36, 5210)
pdb_fix(39, 8553, rename="Telxius - Fortaleza DC (cable landing)"); pdb_fix(40, 13843, rename="Telxius - Rio DC (cable landing)")
upd(41, "Telefónica's data centers now belong to NextStream (Actis); capacity 8 MW per NextStream, expanding to 16 MW",
    **{"Operator & Campus": "NextStream (ex-Telefónica/Nabiax) - Tamboré", "Total Capacity (MW)": "8",
       "Capacity Basis": "operator-stated power, expanding to 16 MW", "Capacity Source": "NextStream via Teletime (Jan 2026)",
       "Sources": "https://teletime.com.br/27/01/2026/nextstream-vai-duplicar-data-center-em-sp-com-apoio-de-nuvem-da-vivo/",
       "Verification": "operator statement; Sep-2026 value was 25 MW"})
upd(42, "Telefónica's Curitiba data center now belongs to NextStream",
    **{"Operator & Campus": "NextStream (ex-Telefónica/Nabiax) - Curitiba",
       "Sources": "https://teletime.com.br/04/06/2025/nextstream-reforca-aposta-no-brasil-e-avalia-expansao-de-data-centers/",
       "Verification": "existence confirmed by operator; capacity unsourced"})
pdb_fix(58, 5304, rename="Tecto - TFOR1 Lobster (ex GlobeNet CLS Fortaleza)")
pdb_fix(59, 9408, rename="Tecto - TGIG1 (ex GlobeNet CLS Rio de Janeiro)")
pdb_fix(61, 7586, rename="Ascenty - HTL01 (Hortolândia)"); pdb_fix(62, 7587, rename="Ascenty - HTL02 (Hortolândia)")
pdb_fix(63, 7588, rename="Ascenty - HTL03 (Hortolândia)"); pdb_fix(64, 11686, rename="Ascenty - HTL04 (Hortolândia)")
for n in (65, 66):
    upd(n, "flagged", Verification="not matched; probably a building of the Tamboré campus (BRDC-0002), so capacity may be counted twice")
pdb_fix(67, 12038, rename="Scala Data Centers - SVCPCP01 (Campinas)")
pdb_fix(69, 13398, rename="Scala Data Centers - SGIGSM01 (São João de Meriti, RJ)")
pdb_fix(70, 14336, rename="Scala Data Centers - SPOAPA01 (Porto Alegre)")
for n in (75, 76, 77, 78, 79):
    upd(n, "flagged", Verification="not matched; EdgeUno nodes are probably network PoPs inside other operators' facilities; 1 MW values unsourced")
upd(80, "Lumen's Latin American business became Cirion (2022)", **{"Operator & Campus": "Cirion (ex-Lumen) - SP1",
    "Verification": "not matched in PeeringDB"})
pdb_fix(81, 1057, rename="Cirion (ex-Lumen) - SAO1 (Cotia)"); pdb_fix(82, 1374, rename="Cirion (ex-Lumen) - RIO1")
pdb_fix(83, 1564, rename="Cirion (ex-Lumen) - CUR1 (Curitiba)")
pdb_fix(90, 17249, (1325,), rename="Takoda (ex-TIVIT) - SP01")
pdb_fix(91, 17251, rename="Takoda (ex-TIVIT) - RJ01")
for n in (90, 91):
    upd(n, "Takoda note", **{"Capacity Source": "Sep-2026 value unsourced; Takoda reports 14 MW across four sites incl. Bogotá (DCD, 2026)",
        "Sources": "https://www.datacenterdynamics.com/br/not%C3%ADcias/monte-capital-adquire-a-takoda-da-apax-partners-com-foco-no-mercado-de-data-centers/"})
upd(111, "operator, capacity basis and stage updated",
    **{"Operator & Campus": "Omnia (Pátria) - Data Center Pecém (TikTok/ByteDance tenant)", "Total Capacity (MW)": "300",
       "Capacity Basis": "power demand 300 MW; 200 MW IT (phase 1); up to 900 MW at full build-out", "Capacity Source": "TikTok/Omnia via Olhar Digital (Dec 2025)",
       "Sources": "https://olhardigital.com.br/2025/12/03/pro/tiktok-oficializa-data-center-no-ceara-com-investimento-de-r-200-bi/; https://www.datacenterdynamics.com/br/etiquetas/complexo-industrial-e-portuario-do-pecem/",
       "Cooling & Important Metrics": rows[110]["Cooling & Important Metrics"] + " | Omnia bought Casa dos Ventos' stake (Mar 2026); Casa dos Ventos holds 2,100 MW of further connection rights at Pecém (Forbes, May 2026)",
       "Verification": "operator and press; location inferred from Sentinel-2"})
upd(113, "flagged", Verification="tenant inside Ascenty FTZ1 (BRDC-0015): not a separate building; 27 MW exceeds FTZ1's 10 MW, so check")
for n, fid in ((115, 8277), (116, 5304), (117, 16578), (118, 6563), (119, 11690), (38, 6702)):
    pdb_fix(n, fid)
# outside Brazil: remove from the living file (kept in the snapshot)
removed = [rows[34]]
log.append({"Inventory ID": rows[34]["Inventory ID"], "Action": "removed", "Record": rows[34]["Operator & Campus"],
            "Detail": "facility is in Barranquilla, Colombia; kept in the Sep-2026 snapshot"})
rows = [r for r in rows if r is not rows[34]]
for d in rows:
    if not d["Verification"]:
        d["Verification"] = "not matched to an operator-maintained record; capacity unsourced" if d["Capacity Source"].startswith("Sep") else "not matched to an operator-maintained record"

used = set()
for d in rows:
    for x in str(d["PeeringDB IDs"]).split(";"):
        if x.strip(): used.add(int(x))

# ------------------------------------------------------------------ 2. new facilities from PeeringDB
STATE_FROM_CITY = {"Cotia": "SP", "Maracanaú": "CE", "Joao Pessoa": "PB", "Jundiai": "SP", "Barueri": "SP", "Salvador de Bahia": "BA",
                   "Muriaé": "MG", "Caucaia": "CE", "Fortaleza": "CE", "Praia Grande": "SP", "Rio de Janeiro": "RJ"}
next_id = 120
def nid():
    global next_id
    s = f"BRDC-{next_id:04d}"; next_id += 1; return s
new_rows, skipped = [], []
for fid, f in P.iterrows():
    if f["class"] != "data_center":
        skipped.append({"PeeringDB ID": fid, "Name": f["name"], "Organisation": f.org, "City": f.city, "Reason": f["class"]})
        continue
    if fid in used or fid in (15433, 16948):    # Elea SPO2 and Ascenty SPO05 are added below with sourced capacity
        continue
    uf = f.state if isinstance(f.state, str) and len(f.state) == 2 else STATE_FROM_CITY.get(f.city, "")
    if pd.isna(f.lat):
        hit = muni_lookup(f.city, uf) if isinstance(f.city, str) else None
        lat, lon, prec = (hit[1][0], hit[1][1], "municipality centroid") if hit else (None, None, "none")
        uf = uf or (hit[0] if hit else "")
    else:
        lat, lon, prec = f.lat, f.lon, "facility (PeeringDB)"
    if not isinstance(f.city, str) and not pd.isna(f.lat) and fid == 16450: f = f.copy(); f["city"] = "Rio de Janeiro"
    city_o = official(f.city, uf)
    org = str(f.org) if isinstance(f.org, str) else ""
    legal = bool(re.search(r"\b(LTDA|ME|EIRELI|EPP|S\.?A\.?|SERVICOS|PREFEITURA|EMPRESA|UNIVERSIDADE|LABORATORIO)\b", org.upper()))
    if (org and org.split()[0].lower().strip(",.") in f["name"].lower()) or not org or legal or len(org) > 28:
        name = f["name"]
    else:
        name = f"{org} - {f['name']}"
    name = re.sub(r"^(Ascenty|Equinix|Elea|Scala Data Centers|Cirion|Tecto|BR\.Digital|Telxius) (?!-)", r"\1 - ", name)
    web = f.website if isinstance(f.website, str) and f.website else f"https://www.peeringdb.com/fac/{fid}"
    new_rows.append({"Operator & Campus": name, "Location & Coordinates": loc_str(city_o, uf, lat, lon), "Status": "Commissioned",
                     "Total Capacity (MW)": "Not published", "Cooling & Important Metrics": "", "Official Documentation": web,
                     "Inventory ID": nid(), "State": uf, "Coordinate Precision": prec, "Capacity Basis": "", "Capacity Source": "not researched",
                     "PeeringDB IDs": str(fid), "Sources": f"https://www.peeringdb.com/fac/{fid}",
                     "Verification": "facility listed by its operator in PeeringDB; status assumed operating",
                     f"Change {TODAY}": "added from PeeringDB", "In Sep-2026 Snapshot": "no"})

# ------------------------------------------------------------------ 3. new large or announced projects (primary sources)
def proj(name, city, uf, lat, lon, prec, status, mw, basis, cap_src, doc, sources, verification, notes=""):
    return {"Operator & Campus": name, "Location & Coordinates": loc_str(city, uf, lat, lon), "Status": status,
            "Total Capacity (MW)": mw, "Cooling & Important Metrics": notes, "Official Documentation": doc, "Inventory ID": nid(),
            "State": uf, "Coordinate Precision": prec, "Capacity Basis": basis, "Capacity Source": cap_src, "PeeringDB IDs": "",
            "Sources": sources, "Verification": verification, f"Change {TODAY}": "added from primary/press sources",
            "In Sep-2026 Snapshot": "no"}
def mc(city, uf):
    h = muni_lookup(city, uf); return h[1]
ZPE = (-3.62, -38.86)     # ZPE Ceará, Complexo do Pecém (approximate)
projects = [
 proj("Voltalia - Pecém Data Center (ZPE Ceará)", "Caucaia", "CE", *ZPE, "approximate (ZPE Ceará)", "Planned", "322.5",
      "grid connection contracted with ONS (CUST)", "Voltalia via Movimento Econômico (Aug 2026)",
      "https://movimentoeconomico.com.br/tecnologia/2026/08/27/zpe-do-pecem-atrai-2o-megadatacenter-com-investimento-de-r-1817-bi-da-voltalia/",
      "https://diariodonordeste.verdesmares.com.br/negocios/voltalia-recebe-aval-para-construir-data-center-de-r-1817-bilhoes-no-ceara-1.3787235; https://www.datacenterdynamics.com/en/news/voltalia-secures-322mw-grid-capacity-in-cear%C3%A1-brazil-to-support-data-centers/",
      "approved by CZPE (Aug 2026)", "62 ha; R$ 181.7 bn estimated; dedicated wind parks planned"),
 proj("Qair - Grand Réseau Data Center", "São Gonçalo do Amarante", "CE", *mc("São Gonçalo do Amarante", "CE"), "municipality centroid", "Planned", "565",
      "installed capacity at full build-out; phase 1 = 150 MW", "Qair Brasil president via Diário do Nordeste (Sep 2026)",
      "https://diariodonordeste.verdesmares.com.br/negocios/obra-do-data-center-da-francesa-qair-comeca-no-1-semestre-de-2027-no-pecem-diz-empresa-1.3788244",
      "https://mais.opovo.com.br/jornal/economia/2026/09/24/qair-brasil-vai-construir-ate-dois-data-centers-no-pecem-a-partir-de-2027.html",
      "company statement", "Construction to start H1 2027; Qair says up to two data centers at Pecém"),
 proj("Exportdata Company I-IV - four approved data centers (ZPE Ceará)", "Caucaia", "CE", *ZPE, "approximate (ZPE Ceará)", "Planned", "Not published",
      "", "not published", "https://www.datacenterdynamics.com/br/not%C3%ADcias/zpe-de-pec%C3%A9m-recebe-sinal-verde-para-data-centers-do-tiktok/",
      "https://diariodonordeste.verdesmares.com.br/negocios/o-que-se-sabe-sobre-o-hub-digital-verde-que-tera-ao-menos-5-data-centers-no-pecem-1.3707462; https://diariodonordeste.verdesmares.com.br/negocios/por-que-a-dona-do-tiktok-comprou-fatia-da-casa-dos-ventos-em-data-centers-de-r-571-bi-no-ceara-1.3726671",
      "approved by CZPE (Resolutions 103-112, Nov 2025); one row for four units",
      "Operation 2027-2032; R$ 349 bn incl. own wind/solar; ByteDance bought Casa dos Ventos' stake in Exportdata I (Jan 2026); may overlap the Omnia/TikTok campus"),
 proj("Elea Data Centers - BEL1 (Belém)", "Belém", "PA", *mc("Belém", "PA"), "municipality centroid", "Planned", "7.5",
      "initial capacity; up to 100 MW", "Elea press release (Jun 2026)",
      "https://www.datacenterdynamics.com/en/news/elea-announces-first-ai-data-center-in-the-amazon-region-with-electrical-infrastructure-provided-by-axia-energia/",
      "https://eepower.com/news/renewable-energy-to-power-ai-data-center-near-amazon-river/", "operator announcement",
      "Opening Q2 2027; next to AXIA's Miramar substation"),
 proj("Elea Data Centers - SPO2 (São Bernardo do Campo; Petrobras HPC)", "São Bernardo do Campo", "SP", P.loc[15433].lat, P.loc[15433].lon,
      "facility (PeeringDB)", "Partially Commissioned & Construction", "30", "contracted power, 30 MVA", "Elea/Petrobras contract (Oct 2025)",
      "https://teletime.com.br/01/10/2025/elea-vence-licitacao-da-petrobras-para-construir-data-center-em-sao-paulo/",
      "https://www.peeringdb.com/fac/15433; https://www.datacenterdynamics.com/br/not%C3%ADcias/petrobras-inicia-primeira-fase-de-seu-data-center-no-abc-paulista/",
      "operator; first phase operating May 2026", "Liquid cooling; Petrobras supercomputers; R$ 2.3 bn, 17-year contract"),
 proj("Ascenty - SPO05 (Osasco campus)", "Osasco", "SP", P.loc[16948].lat, P.loc[16948].lon, "facility (PeeringDB)", "Commissioned", "6",
      "derived: 26 MW for SPO05+SPO06 minus 20 MW for SPO06", "Ascenty (May 2026)",
      "https://ascenty.com/en/blog/news-ascenty-en/ascenty-sao-paulo-campus/", "https://www.peeringdb.com/fac/16948",
      "operator; operating since May 2026", ""),
 proj("Ascenty - SPO06 (Osasco campus)", "Osasco", "SP", P.loc[16948].lat, P.loc[16948].lon, "approximate (same campus as SPO05)",
      "Under Construction", "20", "operator-stated capacity", "Ascenty via DCD (May 2026)",
      "https://ascenty.com/en/blog/news-ascenty-en/ascenty-sao-paulo-campus/", "https://datacenterdynamics.com/en/news/ascenty-announces-12-billion-investment-in-ai-with-a-record-150-mw/",
      "operator", "Opening May 2027; R$ 600 m"),
 proj("Ascenty - SPO07 and SPO08", "Osasco", "SP", *mc("Osasco", "SP"), "municipality centroid (site not published)", "Planned", "40",
      "combined, operator-stated", "Ascenty via DCD (Jul 2025)",
      "https://www.datacenterdynamics.com/br/not%C3%ADcias/ascenty-celebra-15-anos-com-an%C3%BAncio-da-constru%C3%A7%C3%A3o-de-novo-data-center-em-s%C3%A3o-paulo/",
      "", "operator", "R$ 1.5 bn; municipality assumed from the SPO campus"),
 proj("Ascenty - Sumaré 3", "Sumaré", "SP", *mc("Sumaré", "SP"), "municipality centroid", "Under Construction", "90",
      "total power; 60 MW IT; +90 MW possible", "Ascenty via Teletime (May 2026)",
      "https://teletime.com.br/27/05/2026/ascenty-vai-investir-us-12-bilhao-em-quatro-data-centers-de-ia-em-sp/",
      "https://www.datacenterdynamics.com/br/not%C3%ADcias/ascenty-anuncia-investimento-de-us-12-bilh%C3%A3o-em-ia-com-recorde-de-150-mw/",
      "operator", "Works began Mar 2026; delivery Q3 2027; single tenant; direct-to-chip liquid cooling"),
 proj("Ascenty - Vinhedo 3", "Vinhedo", "SP", *mc("Vinhedo", "SP"), "municipality centroid", "Under Construction", "90",
      "operator figure for AI load (Teletime reports 80 MW)", "Ascenty via DCD (May 2026)",
      "https://www.datacenterdynamics.com/br/not%C3%ADcias/ascenty-anuncia-investimento-de-us-12-bilh%C3%A3o-em-ia-com-recorde-de-150-mw/",
      "https://teletime.com.br/27/05/2026/ascenty-vai-investir-us-12-bilhao-em-quatro-data-centers-de-ia-em-sp/", "operator",
      "Vinhedo 2 expanding 50 -> 80 MW; Vinhedo 4 and 5 in development (no capacity published)"),
 proj("Terranova (Actis) - Campinas campus", "Campinas", "SP", *mc("Campinas", "SP"), "municipality centroid", "Under Construction", "216",
      "initial planned IT capacity", "Campinas city government via W.Media (Aug 2026)", "https://w.media/?p=42775",
      "https://teletime.com.br/19/02/2026/terranova-tera-megaestruturas-e-estuda-expansao-de-data-centers-no-brasil/",
      "municipal statement and company interview", "Near Unicamp; US$ 500 m initial; a Praia Grande campus is also planned"),
 proj("Twenty Four Seven Data Centers - São Paulo (ex Golgi Rodoanel)", "São Paulo", "SP", *mc("São Paulo", "SP"), "municipality centroid",
      "Planned", "90", "grid connection: 30 MW from Jan 2027, 60 MW in 2028, 90 MW in 2029 (ONS opinion)", "ONS via DCD",
      "https://www.datacenterdynamics.com/br/not%C3%ADcias/twenty-four-seven-pede-liga%C3%A7%C3%A3o-de-data-center-%C3%A0-rede-b%C3%A1sica-em-s%C3%A3o-paulo/",
      "", "ONS access opinion and transmission contract", ""),
 proj("Renova Energia - Satoshi I_A (Igaporã)", "Igaporã", "BA", *mc("Igaporã", "BA"), "municipality centroid", "Under Construction", "5",
      "installed load; ~85 MW planned for the first data centers", "Renova via DCD/Agência Sertão",
      "https://www.datacenterdynamics.com/br/not%C3%ADcias/renova-energia-ir%C3%A1-implementar-seu-primeiro-data-center-em-igapor%C3%A3-na-bahia/",
      "https://www.datacenterdynamics.com/br/not%C3%ADcias/brasil-autoriza-conex%C3%A3o-do-data-center-da-renova-na-bahia/",
      "MME connection authorisation; start of operation (planned Apr 2026) not confirmed", "Five further 'Satoshi' projects in Bahia under MME review"),
 proj("Parks - Cachoeirinha Data Center", "Cachoeirinha", "RS", *mc("Cachoeirinha", "RS"), "municipality centroid", "Under Construction", "5",
      "installed capacity", "Parks via DCD (Jul 2026)",
      "https://www.datacenterdynamics.com/en/news/parks-sa-to-invest-r500-million-in-a-new-tier-iii-data-center-in-cachoeirinha-rio-grande-do-sul/",
      "https://teletime.com.br/24/07/2026/parks-data-center-rio-grande-do-sul/", "operator", "Tier III; live by end-2026"),
 proj("Atlas Renewable Energy - Paracatu (proposed)", "Paracatu", "MG", *mc("Paracatu", "MG"), "municipality centroid", "Planned", "Not published",
      "", "not published", "https://pulitzercenter.org/pt-br/node/37665", "",
      "company filing to MME reported by Intercept Brasil/Mongabay", "Proposed to absorb curtailed solar output at its Paracatu plant"),
]
new_rows += projects
for d in new_rows:
    log.append({"Inventory ID": d["Inventory ID"], "Action": "added", "Record": d["Operator & Campus"], "Detail": d[f"Change {TODAY}"]})

# ------------------------------------------------------------------ 4. write
allrows = rows + new_rows
df = pd.DataFrame(allrows)[COLS]
assert df["Inventory ID"].is_unique
df.to_csv(OUT / "brazilian_data_centers.csv", index=False, quoting=csv.QUOTE_MINIMAL)
pd.DataFrame(log).to_csv(OUT / f"inventory_changelog_{TODAY}.csv", index=False)
pd.DataFrame(skipped).to_csv(OUT / f"peeringdb_not_added_{TODAY}.csv", index=False)
print("rows:", len(df), "| kept/updated:", len(rows), "| added from PeeringDB:", len(new_rows) - len(projects), "| added projects:", len(projects),
      "| removed:", len(removed), "| PeeringDB facilities not added:", len(skipped))
print(df["Status"].value_counts().to_dict()); print(df["State"].value_counts().to_dict())
