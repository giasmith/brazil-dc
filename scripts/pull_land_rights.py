"""Package land-rights and backhaul sources into clean_data/land_rights/ with a provenance manifest.

One call per source; the file can be a URL (downloaded to $BRAZIL_LAND_DL, default /tmp/brazil_land_dl) or a local
path (for sources behind a form or a browser download). Every call appends or replaces one row of
clean_data/land_rights/land_rights_sources_manifest.csv (URL, retrieval time, bytes, SHA-256, features, CRS, licence),
the same columns as clean_data/water/water_sources_manifest.csv.

    python scripts/pull_land_rights.py quilombola_incra --src <zip|shp|gpkg|URL> --url <where it came from> \
        --licence "INCRA public data (Acervo Fundiário), source cited"
    python scripts/pull_land_rights.py isa_territories --src <file> --url <...> --licence "<as stated by ISA>"
    python scripts/pull_land_rights.py anatel_backhaul --src <csv|URL> --url <...> --licence "<as stated by ANATEL>"

Vector layers go into clean_data/land_rights/land_rights.gpkg in their own CRS; the ANATEL table is copied to
clean_data/land_rights/anatel_backhaul.csv. Pass the publisher's zip, not a bare .shp: the SHA-256 covers the file
given, so a .shp alone would leave its .dbf/.prj out of the checksum. `retrieved_utc` is the file's modification time
(the download time for a browser download). clean_data/ is git-ignored: nothing here is committed. Before committing any
DERIVED file built from ISA data, confirm ISA's terms (unconfirmed on 2026-12-04).
"""
from __future__ import annotations

import argparse
import csv
import datetime
import hashlib
import os
import shutil
import urllib.request
from pathlib import Path

import pyogrio

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "clean_data" / "land_rights"
GPKG = OUT / "land_rights.gpkg"
MANIFEST = OUT / "land_rights_sources_manifest.csv"
DL = Path(os.environ.get("BRAZIL_LAND_DL", "/tmp/brazil_land_dl"))
COLS = ["layer", "theme", "source", "title", "url", "retrieved_utc", "download_bytes", "download_sha256", "features",
        "crs", "coverage", "licence", "note"]
META = {
    "quilombola_incra": ("land_rights", "INCRA", "Áreas de Quilombolas (Acervo Fundiário)"),
    "isa_territories": ("land_rights", "ISA (Instituto Socioambiental)", "Terras Indígenas / territories, ISA"),
    "anatel_backhaul": ("telecom", "ANATEL", "Backhaul by municipality"),
}


def fetch(src: str) -> Path:
    if src.startswith(("http://", "https://")):
        DL.mkdir(parents=True, exist_ok=True)
        p = DL / src.rstrip("/").split("/")[-1].split("?")[0]
        if not p.exists():
            part = p.with_suffix(p.suffix + ".part")
            with urllib.request.urlopen(src, timeout=300) as r, open(part, "wb") as fh:
                shutil.copyfileobj(r, fh)
            part.replace(p)                                     # only a complete download gets the final name
        return p
    p = Path(src).expanduser()
    if not p.exists():
        raise SystemExit(f"not found: {p}")
    if p.name.endswith((".crdownload", ".part", ".download")):
        raise SystemExit(f"{p.name} looks like an unfinished browser download")
    return p


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def vector_path(p: Path, sublayer: str | None) -> str:
    """A zip is read in place; pick the single .shp/.gpkg inside or the one named by --sublayer."""
    if p.suffix.lower() != ".zip":
        return str(p)
    import zipfile
    names = [n for n in zipfile.ZipFile(p).namelist() if n.lower().endswith((".shp", ".gpkg", ".geojson"))]
    if sublayer:
        names = [n for n in names if sublayer.lower() in n.lower()]
    if len(names) != 1:
        raise SystemExit(f"{p.name}: choose one with --sublayer; vector files inside: {names}")
    return f"/vsizip/{p}/{names[0]}"


def log(row: dict):
    rows = []
    if MANIFEST.exists():
        rows = [r for r in csv.DictReader(open(MANIFEST, encoding="utf-8")) if r["layer"] != row["layer"]]
    rows.append(row)
    with open(MANIFEST, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLS)
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in COLS})
    print(f"  {row['layer']}: {row['features']} features, {row['crs']}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("layer", choices=sorted(META))
    ap.add_argument("--src", required=True, help="URL or local file")
    ap.add_argument("--url", default=None, help="original URL, if --src is a local copy")
    ap.add_argument("--licence", required=True, help="licence or terms as stated by the publisher")
    ap.add_argument("--sublayer", default=None, help="file inside a zip, or layer inside a GeoPackage")
    ap.add_argument("--note", default="")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    theme, source, title = META[a.layer]
    p = fetch(a.src)
    row = dict(layer=a.layer, theme=theme, source=source, title=title, url=a.url or a.src,
               retrieved_utc=datetime.datetime.fromtimestamp(p.stat().st_mtime, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
               download_bytes=p.stat().st_size, download_sha256=sha(p), coverage="Brazil", licence=a.licence, note=a.note)
    if a.layer == "anatel_backhaul":
        shutil.copy(p, OUT / "anatel_backhaul.csv")
        with open(p, "rb") as fh:
            row.update(features=max(sum(1 for _ in fh) - 1, 0), crs="table (IBGE municipality code)")
    else:
        vp = vector_path(p, a.sublayer if p.suffix.lower() == ".zip" else None)
        g = pyogrio.read_dataframe(vp, layer=a.sublayer if p.suffix.lower() == ".gpkg" else None)
        if g.crs is None:
            raise SystemExit(f"{p.name}: no CRS; refusing to guess (check the .prj)")
        bad = int((~g.geometry.is_valid).sum())
        pyogrio.write_dataframe(g, GPKG, layer=a.layer, driver="GPKG")   # replaces the layer, keeps the others
        row.update(features=len(g), crs=g.crs.to_string(),
                   note=(a.note + f"; {bad} invalid geometries (repaired at join time)").strip("; "))
    log(row)


if __name__ == "__main__":
    main()
