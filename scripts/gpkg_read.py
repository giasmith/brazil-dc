"""Minimal GeoPackage reader (sqlite3 + pure-Python WKB) for polygon layers; no GDAL/shapely needed."""
import sqlite3, struct

def _wkb(buf, off=0):
    bo = buf[off]; e = "<" if bo == 1 else ">"
    (gt,) = struct.unpack_from(e + "I", buf, off + 1); off += 5
    gt_base = gt % 1000; dims = 3 if (gt // 1000) in (1, 2) else (4 if gt // 1000 == 3 else 2)
    if gt & 0x80000000: gt_base = gt & 0xFF; dims = 3
    def ring(off):
        (n,) = struct.unpack_from(e + "I", buf, off); off += 4
        pts = struct.unpack_from(e + "d" * (n * dims), buf, off); off += 8 * n * dims
        return [(pts[i], pts[i + 1]) for i in range(0, len(pts), dims)], off
    if gt_base == 3:          # Polygon
        (nr,) = struct.unpack_from(e + "I", buf, off); off += 4
        rings = []
        for _ in range(nr):
            r, off = ring(off); rings.append(r)
        return [rings], off
    if gt_base == 6:          # MultiPolygon
        (np_,) = struct.unpack_from(e + "I", buf, off); off += 4
        polys = []
        for _ in range(np_):
            p, off = _wkb(buf, off); polys.extend(p)
        return polys, off
    if gt_base == 7:          # GeometryCollection
        (ng,) = struct.unpack_from(e + "I", buf, off); off += 4
        polys = []
        for _ in range(ng):
            p, off = _wkb(buf, off); polys.extend(p)
        return polys, off
    raise ValueError(f"unsupported WKB type {gt}")

def gpkg_geom(blob):
    """Return list of polygons; each polygon = [exterior_ring, *holes]; ring = [(lon, lat), ...]."""
    if blob is None: return []
    assert blob[:2] == b"GP", "not a GPKG geometry"
    flags = blob[3]; env = (flags >> 1) & 0b111
    hdr = 8 + {0: 0, 1: 32, 2: 48, 3: 48, 4: 64}[env]
    if (flags >> 4) & 1: return []           # empty geometry
    polys, _ = _wkb(blob, hdr)
    return polys

def read_layer(path, source_layer, cols=()):
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    sel = ", ".join(["geom"] + [f'"{c}"' for c in cols])
    out = []
    for row in con.execute(f'select {sel} from all_layers where source_layer = ?', (source_layer,)):
        out.append({"polys": gpkg_geom(row[0]), **{c: v for c, v in zip(cols, row[1:])}})
    return out
