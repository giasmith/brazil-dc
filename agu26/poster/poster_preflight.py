#!/usr/bin/env python3
"""Preflight a poster PDF before it goes to the printer.

Defaults: the GC33D-0415 design size (44 in wide x 36 in tall), checked
against AGU26's 44 x 44 in maximum; 1 in safe margin; 24 pt minimum text;
>= 300 dpi images; 50 MB iPoster PDF limit. Change the target with
--width-in / --height-in.

    python poster_preflight.py poster.pdf \
        --require "GC33D-0415" \
        --require "Mapping the Water and Territorial Feasibility of Data-Center Expansion in Brazil" \
        --overlay poster_preflight.png

Exit code 0 = no FAIL (WARNs are things to look at), 1 = at least one FAIL,
2 = the file could not be read. Only page 1 is checked.
"""
from __future__ import annotations

import argparse
import math
import os
import re
import sys
import unicodedata
from dataclasses import dataclass, field

PT = 72.0  # points per inch

BASE14 = {
    "Courier", "Courier-Bold", "Courier-Oblique", "Courier-BoldOblique",
    "Helvetica", "Helvetica-Bold", "Helvetica-Oblique", "Helvetica-BoldOblique",
    "Times-Roman", "Times-Bold", "Times-Italic", "Times-BoldItalic",
    "Symbol", "ZapfDingbats",
}

# (pattern, label, case_sensitive). TODO/TBD/XX are matched in CAPITALS only:
# Portuguese "todo" ("todo o pais") is a real word on a Brazil poster.
PLACEHOLDERS = [
    (r"\bTODO\b", "TODO", True),
    (r"\bTBD\b", "TBD", True),
    (r"\bFIXME\b", "FIXME", True),
    (r"\bX{2,}\b", "XX placeholder", True),
    (r"lorem\s+ipsum", "lorem ipsum", False),
    (r"click\s+to\s+(add|edit)", "PowerPoint 'Click to add'", False),
    (r"reference\s+source\s+not\s+found", "broken Word cross-reference", False),
    (r"\?\?", "'??' (LaTeX undefined reference?)", True),
    (r"\[\s*\?\s*\]", "'[?]' (LaTeX undefined citation?)", True),
    (r"\b([^\W\d_]{2,})\s+\1\b", "repeated word", False),
]


@dataclass
class Finding:
    level: str          # PASS / INFO / WARN / FAIL
    check: str
    detail: str
    boxes: list = field(default_factory=list)  # (x0, top, x1, bottom, colour) in PDF pt


# ----------------------------------------------------------------- helpers --
def norm_text(s: str) -> str:
    """NFKC (splits ligatures like 'fi'), unify dashes/quotes, drop all whitespace, casefold."""
    s = unicodedata.normalize("NFKC", s)
    s = re.sub(r"[‐‑‒–—―−­]", "-", s)
    s = s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    return re.sub(r"\s+", "", s).casefold()


def char_pt(ch: dict) -> float | None:
    """Em size of a character in PDF points, also for rotated text.

    pdfplumber's ``size`` is the glyph *advance* for non-upright text, which
    would flag every rotated y-axis label. Solve the bounding box for the em
    height instead.
    """
    if ch.get("upright", True):
        return float(ch["size"])
    a, b, c, d = (abs(v) for v in ch["matrix"][:4])
    W, H = ch["x1"] - ch["x0"], ch["bottom"] - ch["top"]
    det = a * d - b * c
    scale = math.hypot(c, d)
    if abs(det) < 0.2 * (math.hypot(a, b) * scale) or scale == 0:
        return None  # near 45 degrees: cannot separate advance from em height
    fs = (a * H - b * W) / det
    return fs * scale if fs > 0 else None


def snippets(chars, sizes, scale):
    """Group consecutive characters into short text runs with one size."""
    runs, cur = [], None
    for ch, s in zip(chars, sizes):
        if s is None or not ch["text"].strip():
            if cur is not None and ch["text"].isspace():
                cur["text"] += " "
            continue
        pt = s * scale
        if (cur is not None and abs(pt - cur["pt"]) < 0.6 and ch["upright"] == cur["upright"]
                and abs(ch["top"] - cur["top"]) < 0.6 * s and ch["x0"] - cur["x1"] < 2.5 * s
                if ch["upright"] else
                cur is not None and abs(pt - cur["pt"]) < 0.6 and not cur["upright"]
                and abs(ch["x0"] - cur["x0"]) < 0.6 * s):
            cur["text"] += ch["text"]
            cur["x0"], cur["x1"] = min(cur["x0"], ch["x0"]), max(cur["x1"], ch["x1"])
            cur["top"], cur["bottom"] = min(cur["top"], ch["top"]), max(cur["bottom"], ch["bottom"])
        else:
            cur = {"text": ch["text"], "pt": pt, "upright": ch["upright"],
                   "x0": ch["x0"], "x1": ch["x1"], "top": ch["top"], "bottom": ch["bottom"]}
            runs.append(cur)
    for r in runs:
        r["text"] = re.sub(r"\s+", " ", r["text"]).strip()
    return runs


def flat_colour(pil) -> bool:
    """True for a solid-colour block (soft, partly transparent edges allowed).

    A logo drawn as one colour on a transparent background is NOT flat: its
    shape lives in the alpha channel, so transparent pixels inside the image
    disqualify it.
    """
    w, h = pil.size
    if w < 6 or h < 6:
        return False
    box = (2, 2, w - 2, h - 2)  # ignore anti-aliased edge pixels
    if pil.mode in ("P", "PA") or "transparency" in pil.info:
        pil = pil.convert("RGBA")
    if "A" in pil.getbands():
        if pil.getchannel("A").crop(box).getextrema() != (255, 255):
            return False
        pil = pil.convert("RGB")
    return pil.crop(box).getcolors(1) is not None


def fmt_loc(obj, page_bbox, scale):
    """'(x in, y in)' of an object's top-left, measured from the page's top-left."""
    x = (obj["x0"] - page_bbox[0]) * scale / PT
    y = (obj["top"] - page_bbox[1]) * scale / PT
    return f"({x:.1f} in, {y:.1f} in)"


def iter_fonts(resources, seen=None, depth=0):
    """Yield every font dictionary reachable from a resource dict (forms, patterns, Type 3)."""
    if seen is None:
        seen = set()
    if resources is None or depth > 25:
        return
    ref = getattr(resources, "indirect_reference", None)
    resources = resources.get_object()
    ref = ref or getattr(resources, "indirect_reference", None)
    key = (ref.idnum, ref.generation) if ref is not None else id(resources)
    if key in seen:
        return
    seen.add(key)
    fonts = resources.get("/Font")
    if fonts is not None:
        for _, f in fonts.get_object().items():
            f = f.get_object()
            yield f
            if f.get("/Subtype") == "/Type3":
                yield from iter_fonts(f.get("/Resources"), seen, depth + 1)
    for kind in ("/XObject", "/Pattern"):
        objs = resources.get(kind)
        if objs is None:
            continue
        for _, o in objs.get_object().items():
            o = o.get_object()
            if o.get("/Subtype") == "/Form" or kind == "/Pattern":
                yield from iter_fonts(o.get("/Resources"), seen, depth + 1)


def font_status(f):
    """(name, subtype, embedded: bool, bitmap_type3: bool)"""
    sub = str(f.get("/Subtype", "?"))
    name = str(f.get("/BaseFont", f.get("/Name", "?"))).lstrip("/")
    if sub == "/Type3":
        bitmap = False
        procs = f.get("/CharProcs")
        if procs is not None:
            for _, p in list(procs.get_object().items())[:20]:
                try:
                    data = p.get_object().get_data()
                except Exception:
                    continue
                if re.search(rb"(^|\s)BI(\s|$)", data):
                    bitmap = True
                    break
        return name, "Type3", True, bitmap
    desc_src = f
    if sub == "/Type0":
        desc_src = f["/DescendantFonts"][0].get_object()
    desc = desc_src.get("/FontDescriptor")
    embedded = False
    if desc is not None:
        desc = desc.get_object()
        embedded = any(k in desc for k in ("/FontFile", "/FontFile2", "/FontFile3"))
    return name, sub.lstrip("/"), embedded, False


# ------------------------------------------------------------------ checks --
AGU_MAX_IN = (44.0, 44.0)  # AGU26 maximum, width x height


def check_pdf(path, width_in=44.0, height_in=36.0, tol_in=0.1, margin_in=1.0,
              min_text_pt=24.0, floor_text_pt=16.0, min_title_pt=60.0,
              warn_ppi=300.0, fail_ppi=150.0, required=(), max_mb=50.0):
    import pdfplumber
    from pypdf import PdfReader

    out: list[Finding] = []
    size_mb = os.path.getsize(path) / 1e6
    reader = PdfReader(path)
    if reader.is_encrypted:
        out.append(Finding("FAIL", "Encryption", "PDF is encrypted/password-protected; printers may refuse it. Re-export without security."))
        try:
            ok = reader.decrypt("")  # opens files with an owner password only
        except Exception:
            ok = 0
        if not ok:
            out[-1].detail += " It needs a password to open, so nothing else could be checked."
            return out, 1.0, None
    n_pages = len(reader.pages)
    out.append(Finding("PASS" if n_pages == 1 else "WARN", "Page count",
                       f"{n_pages} page(s)" + ("" if n_pages == 1 else " -- a poster should be 1 page; only page 1 is checked, and the printer may print the wrong one.")))
    pg = reader.pages[0]

    # ---- page size ---------------------------------------------------------
    uu = float(pg.get("/UserUnit", 1.0))
    box = pg.cropbox
    w_in, h_in = float(box.width) * uu / PT, float(box.height) * uu / PT
    if (pg.get("/Rotate", 0) or 0) % 180 == 90:
        w_in, h_in = h_in, w_in
    mb = pg.mediabox
    if abs(float(mb.width) - float(box.width)) > 1 or abs(float(mb.height) - float(box.height)) > 1:
        out.append(Finding("WARN", "Crop box", f"Crop box differs from media box ({float(mb.width)*uu/PT:.2f} x {float(mb.height)*uu/PT:.2f} in); some printers use the media box. Re-export so they match."))
    scale = 1.0
    mw, mh = AGU_MAX_IN
    over_max = w_in > mw + tol_in or h_in > mh + tol_in
    if over_max:
        scale = min(mw / w_in, mh / h_in)
        out.append(Finding("FAIL", "Page size", f"{w_in:.2f} x {h_in:.2f} in is larger than AGU26's {mw:g} x {mh:g} in maximum. (Old AGU templates were 48 x 36 or 72 x 48 in -- they do not fit the new board.)"))
    elif abs(w_in - width_in) <= tol_in and abs(h_in - height_in) <= tol_in:
        out.append(Finding("PASS", "Page size", f"{w_in:.2f} x {h_in:.2f} in ({w_in*2.54:.1f} x {h_in*2.54:.1f} cm), within AGU26's {mw:g} x {mh:g} in maximum"))
    elif abs(w_in / h_in - width_in / height_in) < 0.01:
        scale = width_in / w_in
        out.append(Finding("FAIL", "Page size", f"{w_in:.2f} x {h_in:.2f} in: right shape, wrong size (it would print x{scale:.2f}). Set the slide/page to {width_in:g} x {height_in:g} in and export at actual size. Sizes below are estimated at that print size."))
    elif abs(w_in - h_in * width_in / height_in) > 0.01 * w_in and abs(w_in - height_in) <= tol_in and abs(h_in - width_in) <= tol_in:
        out.append(Finding("FAIL", "Page size", f"{w_in:.2f} x {h_in:.2f} in is the target turned on its side: expected {width_in:g} wide x {height_in:g} tall."))
    else:
        scale = min(width_in / w_in, height_in / h_in)
        out.append(Finding("FAIL", "Page size", f"{w_in:.2f} x {h_in:.2f} in does not match the {width_in:g} x {height_in:g} in target (aspect {w_in/h_in:.2f} vs {width_in/height_in:.2f}). If that size is intended, pass --width-in/--height-in."))

    out.append(Finding("PASS" if size_mb <= max_mb else "WARN", "File size",
                       f"{size_mb:.1f} MB" + ("" if size_mb <= max_mb else f" -- above the {max_mb:g} MB iPoster PDF upload limit (printing is fine); downsample photos to 300 ppi at placed size.")))

    pl = pdfplumber.open(path)
    page = pl.pages[0]
    used = {str(c.get("fontname", "")).split("+")[-1] for c in page.chars}

    # ---- fonts -------------------------------------------------------------
    fonts = {}
    for f in iter_fonts(pg.get("/Resources")):
        name, sub, emb, bmp = font_status(f)
        prev = fonts.get(name)
        fonts[name] = (sub, emb and (prev is None or prev[1]), bmp or (prev is not None and prev[2]))
    # A font listed in the resources but never used to draw a glyph cannot be
    # substituted on paper (ReportLab, for one, always lists Helvetica).
    unused = sorted(n for n, (s, e, _) in fonts.items() if not e and n.split("+")[-1] not in used)
    missing = sorted(n for n, (s, e, _) in fonts.items() if not e and n not in unused and n.split("+")[-1] not in BASE14)
    base14 = sorted(n for n, (s, e, _) in fonts.items() if not e and n not in unused and n.split("+")[-1] in BASE14)
    if unused:
        out.append(Finding("INFO", "Unused fonts", f"Listed but not used for any text: {', '.join(unused)}"))
    bitmap = sorted(n for n, (s, e, b) in fonts.items() if b)
    if missing:
        out.append(Finding("FAIL", "Fonts embedded", f"Not embedded: {', '.join(missing)}. The printer will substitute fonts and text can reflow. Export with 'embed fonts' (PowerPoint: Options > Save > Embed fonts; or print to PDF with 'High quality print')."))
    if base14:
        out.append(Finding("WARN", "Fonts embedded", f"Standard fonts not embedded: {', '.join(base14)}. Usually fine, but embedding is safer."))
    if bitmap:
        out.append(Finding("WARN", "Bitmap fonts", f"Type 3 bitmap fonts ({', '.join(bitmap)}) look blurry at poster size. LaTeX: use \\usepackage[T1]{{fontenc}} with lmodern or cm-super."))
    if fonts and not (missing or base14):
        out.append(Finding("PASS", "Fonts embedded", f"{len(fonts) - len(unused)} font(s) in use, all embedded"))
    if not fonts:
        out.append(Finding("INFO", "Fonts", "No fonts on the page (text may be outlined or rasterised)."))

    pb = page.bbox  # x0, top, x1, bottom in pt
    pw, ph = pb[2] - pb[0], pb[3] - pb[1]

    # ---- images ------------------------------------------------------------
    # Some exporters (LibreOffice, Google Slides) turn solid shapes into tiny
    # one-colour images. Those print fine at any resolution, so they are not
    # judged on ppi or margins. Transparency counts as colour: a black logo on
    # a transparent background is NOT flat.
    by_name = {}
    for pim in pg.images:
        by_name.setdefault(pim.name.rsplit("/", 1)[-1].rsplit(".", 1)[0], []).append(pim)

    def is_flat(im):
        cands = by_name.get(str(im.get("name", "")), [])
        if not cands:
            return False
        try:
            return all(flat_colour(c.image) for c in cands)
        except Exception:
            return False  # cannot decode -> judge it like any other image

    low, worst, flat_ids = [], None, set()
    for im in page.images:
        dw, dh = (im["x1"] - im["x0"]) * scale / PT, (im["bottom"] - im["top"]) * scale / PT
        if dw < 0.25 or dh < 0.25:
            continue  # bullets, icons
        sw, sh = im["srcsize"]
        ppi = max(min(sw / dw, sh / dh), min(sw / dh, sh / dw))  # tolerate 90-degree rotation
        if ppi < warn_ppi * 0.98 and is_flat(im):
            flat_ids.add(id(im))
            continue
        worst = ppi if worst is None else min(worst, ppi)
        if ppi < warn_ppi * 0.98:  # 2 % slack: exporters resample to "300 dpi" and round
            low.append((ppi, im, dw, dh, sw, sh))
    if flat_ids:
        out.append(Finding("INFO", "Flat colour blocks", f"{len(flat_ids)} solid-colour shape(s) were exported as images; harmless, skipped in the resolution and margin checks."))
    if worst is None:
        out.append(Finding("INFO", "Image resolution", "No raster images (all-vector is ideal)."))
    else:
        low.sort(key=lambda t: t[0])
        lvl = "FAIL" if low and low[0][0] < fail_ppi else ("WARN" if low else "PASS")
        det = f"lowest {worst:.0f} ppi at print size"
        if low:
            det += "; below " + f"{warn_ppi:g}: " + "; ".join(
                f"{sw}x{sh} px over {dw:.1f}x{dh:.1f} in = {p:.0f} ppi at {fmt_loc(im, pb, scale)}"
                for p, im, dw, dh, sw, sh in low[:6])
            det += ". Re-export those figures as vector PDF/SVG, or at 300 dpi at the placed size."
        out.append(Finding(lvl, "Image resolution", det,
                           [(im["x0"], im["top"], im["x1"], im["bottom"], "orange") for _, im, *_ in low]))

    # ---- text sizes --------------------------------------------------------
    chars = [c for c in page.chars if c["text"].strip()]
    sizes = [char_pt(c) for c in page.chars]
    known = [(c, s * scale) for c, s in zip(page.chars, sizes) if s is not None and c["text"].strip()]
    if chars and not known:
        out.append(Finding("WARN", "Text", "All text is set at an angle near 45 degrees; sizes cannot be measured."))
    if not chars:
        out.append(Finding("WARN", "Text", "No extractable text: it was outlined or the poster was exported as one picture. Sizes and required text cannot be checked, and the iPoster gallery cannot search it."))
    elif known:
        runs = snippets(page.chars, sizes, scale)
        small = [r for r in runs if r["pt"] < min_text_pt - 0.05]
        tiny = [r for r in small if r["pt"] < floor_text_pt - 0.05]
        n_small = sum(1 for _, p in known if p < min_text_pt - 0.05)
        largest = max(p for _, p in known)
        out.append(Finding("INFO", "Text sizes", f"{len(known)} characters; printed sizes {min(p for _, p in known):.1f}-{largest:.1f} pt"))
        if small:
            ex = "; ".join(f"{r['text'][:40]!r} {r['pt']:.1f} pt at {fmt_loc(r, pb, scale)}" for r in sorted(small, key=lambda r: r["pt"])[:8])
            lvl = "FAIL" if tiny else "WARN"
            msg = (f"{n_small} of {len(known)} characters ({100*n_small/len(known):.0f}%) are below {min_text_pt:g} pt"
                   + (f", {len(tiny)} run(s) below {floor_text_pt:g} pt (unreadable at 1-2 m)" if tiny else "")
                   + f". Smallest: {ex}. AGU minimum is 24 pt for paragraphs and captions; check figure tick labels and references.")
            out.append(Finding(lvl, "Small text", msg, [(r["x0"], r["top"], r["x1"], r["bottom"], "red") for r in small]))
        else:
            out.append(Finding("PASS", "Small text", f"Nothing below {min_text_pt:g} pt"))
        if largest < min_title_pt:
            out.append(Finding("WARN", "Title size", f"Largest text is {largest:.0f} pt; a title on a 44 in poster should be ~85-110 pt to read from across the aisle."))

    # ---- safe margin & off-page -------------------------------------------
    m = margin_in * PT / scale
    tol = 0.02 * PT / scale  # 0.02 in: an object placed exactly on the margin line passes
    inner = (pb[0] + m - tol, pb[1] + m - tol, pb[2] - m + tol, pb[3] - m + tol)
    objs = [("text", c) for c in chars]
    objs += [("image", im) for im in page.images if id(im) not in flat_ids
             and not ((im["x1"] - im["x0"]) >= 0.9 * pw and (im["bottom"] - im["top"]) >= 0.9 * ph)]
    intrude, offpage = [], []
    for kind, o in objs:
        if o["x1"] < pb[0] - 0.5 or o["x0"] > pb[2] + 0.5 or o["bottom"] < pb[1] - 0.5 or o["top"] > pb[3] + 0.5:
            offpage.append((kind, o))
        elif o["x0"] < pb[0] - 0.5 or o["x1"] > pb[2] + 0.5 or o["top"] < pb[1] - 0.5 or o["bottom"] > pb[3] + 0.5:
            offpage.append((kind, o))
        elif o["x0"] < inner[0] or o["x1"] > inner[2] or o["top"] < inner[1] or o["bottom"] > inner[3]:
            intrude.append((kind, o))
    if offpage:
        out.append(Finding("WARN", "Off-page content", f"{len(offpage)} object(s) extend past the page edge and will be cut, e.g. "
                           + "; ".join(f"{k} {o.get('text', '')!r} at {fmt_loc(o, pb, scale)}" for k, o in offpage[:4]),
                           [(o["x0"], o["top"], o["x1"], o["bottom"], "purple") for _, o in offpage]))
    if intrude:
        n_txt = sum(1 for k, _ in intrude if k == "text")
        out.append(Finding("WARN", "Safe margin", f"{n_txt} character(s) and {len(intrude) - n_txt} image(s) sit within {margin_in:g} in of the edge (AGU: keep text, images and logos 1 in in). First: "
                           + "; ".join(f"{k} {o.get('text', '')!r} at {fmt_loc(o, pb, scale)}" for k, o in intrude[:4]),
                           [(o["x0"], o["top"], o["x1"], o["bottom"], "purple") for _, o in intrude]))
    elif chars:
        out.append(Finding("PASS", "Safe margin", f"No text or images within {margin_in:g} in of the edge"))

    # ---- leftover placeholders, repeated words, required strings ----------
    raw = page.extract_text() or ""
    flat = unicodedata.normalize("NFKC", raw)
    hits = []
    for pat, label, case in PLACEHOLDERS:
        for mt in re.finditer(pat, flat, flags=0 if case else re.IGNORECASE):
            s = max(0, mt.start() - 25)
            hits.append(f"{label}: ...{flat[s:mt.end() + 25]!s}...".replace("\n", " "))
    if hits:
        lvl = "FAIL" if any(not h.startswith("repeated word") for h in hits) else "WARN"
        out.append(Finding(lvl, "Leftovers", f"{len(hits)} hit(s): " + " | ".join(hits[:8])))
    elif chars:
        out.append(Finding("PASS", "Leftovers", "No TODO/placeholder/undefined-reference text or repeated words"))
    # Page-level extraction merges lines that share a height, so a title that
    # wraps beside another text block gets interleaved with it. Text in drawing
    # order keeps each text box together; accept a match in either.
    hay = norm_text(raw)
    hay_stream = norm_text("".join(c["text"] for c in page.chars))
    for req in required:
        if not chars:
            out.append(Finding("WARN", "Required text", f"Cannot verify {req!r} (no extractable text)"))
        elif norm_text(req) in hay or norm_text(req) in hay_stream:
            out.append(Finding("PASS", "Required text", f"Found {req!r}"))
        else:
            out.append(Finding("FAIL", "Required text", f"Missing {req!r} (compared ignoring case, spacing, line breaks and dash style)"))

    # ---- annotations ---------------------------------------------------------
    annots = [a.get_object().get("/Subtype") for a in (pg.get("/Annots") or [])]
    odd = [str(a) for a in annots if a not in ("/Link",)]
    if odd:
        out.append(Finding("WARN", "Annotations", f"{len(odd)} non-link annotation(s) ({', '.join(sorted(set(odd)))}): comments or form fields may or may not print. Flatten or delete them."))

    pl.close()
    return out, scale, (path, pb)


def draw_overlay(path, findings, scale, png, dpi=36, margin_in=1.0):
    import pdfplumber
    with pdfplumber.open(path) as pl:
        page = pl.pages[0]
        res = dpi * scale  # constant pixels per printed inch, whatever the page size
        im = page.to_image(resolution=res)
        pb = page.bbox
        m = margin_in * PT / scale
        im.draw_rect((pb[0] + m, pb[1] + m, pb[2] - m, pb[3] - m), fill=(0, 0, 0, 0), stroke="blue", stroke_width=2)
        colors = {"red": (220, 0, 0), "orange": (255, 140, 0), "purple": (140, 0, 200)}
        for f in findings:
            for x0, t, x1, b, col in f.boxes:
                im.draw_rect((x0, t, x1, b), fill=colors[col] + (60,), stroke=colors[col], stroke_width=2)
        im.save(png)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pdf")
    ap.add_argument("--width-in", type=float, default=44.0, help="target width (default 44)")
    ap.add_argument("--height-in", type=float, default=36.0, help="target height (default 36)")
    ap.add_argument("--margin-in", type=float, default=1.0)
    ap.add_argument("--min-text-pt", type=float, default=24.0, help="WARN below this (AGU: 24)")
    ap.add_argument("--floor-text-pt", type=float, default=16.0, help="FAIL below this")
    ap.add_argument("--warn-ppi", type=float, default=300.0)
    ap.add_argument("--fail-ppi", type=float, default=150.0)
    ap.add_argument("--require", action="append", default=[], help="text that must appear (repeatable)")
    ap.add_argument("--overlay", help="write a PNG preview with problems boxed (red=small text, orange=low-res image, purple=margin, blue=safe area)")
    a = ap.parse_args(argv)
    try:
        findings, scale, opened = check_pdf(a.pdf, a.width_in, a.height_in, margin_in=a.margin_in,
                                       min_text_pt=a.min_text_pt, floor_text_pt=a.floor_text_pt,
                                       warn_ppi=a.warn_ppi, fail_ppi=a.fail_ppi, required=a.require)
    except Exception as e:  # unreadable/corrupt file
        print(f"ERROR: could not read {a.pdf}: {type(e).__name__}: {e}", file=sys.stderr)
        return 2
    order = {"FAIL": 0, "WARN": 1, "INFO": 2, "PASS": 3}
    for f in sorted(findings, key=lambda f: order[f.level]):
        print(f"[{f.level}] {f.check}: {f.detail}")
    n_fail = sum(f.level == "FAIL" for f in findings)
    n_warn = sum(f.level == "WARN" for f in findings)
    print(f"\n{n_fail} FAIL, {n_warn} WARN -> " + ("NOT ready to print" if n_fail else "OK to print (review any WARNs)"))
    if a.overlay and opened is not None:
        draw_overlay(a.pdf, findings, scale, a.overlay, margin_in=a.margin_in)
        print(f"Overlay written to {a.overlay}")
    return 1 if n_fail else 0


if __name__ == "__main__":
    sys.exit(main())
