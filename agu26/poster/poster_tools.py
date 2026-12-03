"""Figure helpers for the AGU26 poster GC33D-0415 (44 x 36 in landscape, 3 columns).

The idea: make every figure at the exact size it will be printed, so a 24 pt
label in matplotlib is a 24 pt label on paper. If you then shrink the figure
in PowerPoint/LaTeX, the fonts shrink too -- that is the most common way
poster figures end up unreadable.

    from poster_tools import use_poster_style, poster_figure, save_poster_figure
    use_poster_style()
    fig, ax = poster_figure("center", aspect=0.8)   # the 19.5 in map column
    ...
    save_poster_figure(fig, "fig_water_stress")     # PDF + 300 dpi PNG, with checks

Then place the figure at 100 % scale (width = colwidth(which)).
"""
from __future__ import annotations

import math
import warnings
from pathlib import Path

# ---------------------------------------------------------------- layout ----
# Matches GC33D-0415_template_44x36.pptx: narrow | wide (map) | narrow,
# the IGARSS poster's proportions on a 44 in wide x 36 in tall page
# (AGU26 maximum is 44 x 44 in).
POSTER_IN = 44.0          # page width
POSTER_H_IN = 36.0        # page height
SAFE_MARGIN_IN = 1.0      # keep text/images/logos >= 1 in from the edge
GUTTER_IN = 0.75          # space between columns
CONTENT_IN = POSTER_IN - 2 * SAFE_MARGIN_IN                    # 42.0
SIDE_IN, CENTER_IN = 10.5, 19.5                                # 10.5 + 0.75 + 19.5 + 0.75 + 10.5 = 42
WIDTHS = {
    "side": SIDE_IN,                                 # left or right column
    "center": CENTER_IN,                             # the map column
    "side+center": SIDE_IN + GUTTER_IN + CENTER_IN,  # 30.75
    "full": CONTENT_IN,                              # 42.0
}
assert abs(2 * SIDE_IN + CENTER_IN + 2 * GUTTER_IN - CONTENT_IN) < 1e-9

MIN_TEXT_PT = 24.0        # AGU minimum for paragraphs and captions

# Okabe-Ito: distinguishable with the common colour-vision deficiencies.
OKABE_ITO = ["#0072B2", "#E69F00", "#009E73", "#D55E00",
             "#CC79A7", "#56B4E9", "#F0E442", "#000000"]
NAVY, ORANGE = "#232D4B", "#E57200"   # poster accent colours


def colwidth(which: str = "side") -> float:
    """Width in inches of a figure that fills a poster column.

    ``which``: "side" (10.5), "center" (19.5), "side+center" (30.75) or "full" (42).
    """
    try:
        return WIDTHS[which]
    except (KeyError, TypeError):
        raise ValueError(f"which must be one of {sorted(WIDTHS)}, got {which!r}") from None


def poster_rcparams(base_pt: float = 26.0) -> dict:
    """rcParams for print-size figures. Tick labels never go below 24 pt."""
    if base_pt < MIN_TEXT_PT:
        raise ValueError(f"base_pt={base_pt} is below the {MIN_TEXT_PT} pt minimum")
    from cycler import cycler
    return {
        "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "Helvetica", "Liberation Sans", "DejaVu Sans"],
        "font.size": base_pt,
        "axes.labelsize": base_pt + 2,
        "axes.titlesize": base_pt + 4,
        "figure.titlesize": base_pt + 6,
        "xtick.labelsize": max(MIN_TEXT_PT, base_pt - 2),
        "ytick.labelsize": max(MIN_TEXT_PT, base_pt - 2),
        "legend.fontsize": max(MIN_TEXT_PT, base_pt - 2),
        "legend.title_fontsize": max(MIN_TEXT_PT, base_pt - 2),
        "axes.linewidth": 2.0,
        "lines.linewidth": 3.5,
        "lines.markersize": 12,
        "patch.linewidth": 2.0,
        "xtick.major.width": 2.0, "ytick.major.width": 2.0,
        "xtick.major.size": 10, "ytick.major.size": 10,
        "xtick.minor.width": 1.5, "ytick.minor.width": 1.5,
        "xtick.minor.size": 5, "ytick.minor.size": 5,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.prop_cycle": cycler(color=OKABE_ITO),
        "image.cmap": "viridis",
        "figure.constrained_layout.use": True,
        # Embed real (TrueType) fonts instead of Type 3, keep SVG text editable.
        "pdf.fonttype": 42, "ps.fonttype": 42, "svg.fonttype": "none",
        "savefig.dpi": 300,
        # NOT "tight": a tight bbox changes the saved size, so the figure would
        # no longer be exactly one column wide.
        "savefig.bbox": "standard",
        "savefig.transparent": False,
    }


def use_poster_style(base_pt: float = 26.0) -> None:
    import matplotlib as mpl
    mpl.rcParams.update(poster_rcparams(base_pt))


def poster_figure(which: str = "side", aspect: float = 0.75, **subplots_kw):
    """``plt.subplots`` at print size: width = ``colwidth(which)``, height = width * aspect."""
    import matplotlib.pyplot as plt
    if not (isinstance(aspect, (int, float)) and math.isfinite(aspect) and aspect > 0):
        raise ValueError(f"aspect must be a positive finite number, got {aspect!r}")
    w = colwidth(which)
    return plt.subplots(figsize=(w, w * aspect), **subplots_kw)


def small_text(fig, min_pt: float = MIN_TEXT_PT, placed_width_in: float | None = None):
    """Return ``[(text, printed_pt), ...]`` for visible text below ``min_pt``.

    ``placed_width_in``: the width you will actually place the figure at on the
    poster. If it differs from the figure's own width, every font is scaled
    by the same factor, and this accounts for it.
    """
    from matplotlib.text import Text
    fig.canvas.draw()  # tick labels only exist after a draw
    scale = 1.0
    if placed_width_in is not None:
        if placed_width_in <= 0:
            raise ValueError("placed_width_in must be positive")
        scale = placed_width_in / fig.get_figwidth()
    # Matplotlib keeps Tick objects just outside the view limits; their labels
    # are never drawn, so skip them rather than report phantom ticks.
    hidden = set()
    for ax in fig.axes:
        for axis in (ax.xaxis, ax.yaxis):
            lo, hi = sorted(axis.get_view_interval())
            tol = 1e-9 * max(1.0, abs(hi - lo))
            for tick in axis.get_major_ticks() + axis.get_minor_ticks():
                loc = tick.get_loc()
                if loc is None or not (lo - tol <= loc <= hi + tol):
                    hidden.update({id(tick.label1), id(tick.label2)})
    out = []
    for t in fig.findobj(Text):
        if id(t) in hidden or not t.get_visible() or not t.get_text().strip():
            continue
        pt = float(t.get_fontsize()) * scale
        if pt < min_pt - 1e-6:
            out.append((t.get_text(), round(pt, 1)))
    return out


def save_poster_figure(fig, stem, min_pt: float = MIN_TEXT_PT,
                       placed_width_in: float | None = None, png: bool = True):
    """Save ``stem``.pdf (vector) and ``stem``.png (300 dpi) after size checks.

    Warns (does not raise) when text will print below ``min_pt`` or when the
    figure width is not a column width, because both usually mean the figure
    will be scaled on the poster.
    """
    stem = Path(stem)
    if stem.suffix.lower() in {".pdf", ".png", ".svg"}:
        stem = stem.with_suffix("")
    w = fig.get_figwidth()
    if placed_width_in is None and not any(abs(w - c) < 0.05 for c in WIDTHS.values()):
        warnings.warn(
            f"{stem.name}: figure is {w:.2f} in wide; column widths are "
            f"{', '.join(f'{k} {c:.2f}' for k, c in WIDTHS.items())} in. If you resize it on the "
            "poster, fonts scale too. Pass placed_width_in= to check the printed size.",
            stacklevel=2)
    bad = small_text(fig, min_pt, placed_width_in)
    if bad:
        shown = "; ".join(f"{s!r} = {p} pt" for s, p in bad[:8])
        more = f" (+{len(bad) - 8} more)" if len(bad) > 8 else ""
        warnings.warn(f"{stem.name}: {len(bad)} text item(s) print below {min_pt} pt: "
                      f"{shown}{more}", stacklevel=2)
    stem.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(stem.with_suffix(".pdf"))
    if png:
        fig.savefig(stem.with_suffix(".png"), dpi=300)
    return bad


# -------------------------------------------------------------- QR codes ----
def make_qr(url: str, stem, size_in: float = 4.0, level: str = "M"):
    """Vector QR code as ``stem``.pdf and ``stem``.svg (SVG drops into PowerPoint).

    Rule of thumb: scan distance is ~10x the code width, so a 4 in code reads
    from ~1 m. Shorter URLs give fewer, larger modules.
    """
    from reportlab.graphics import renderPDF, renderSVG
    from reportlab.graphics.barcode.qr import QrCodeWidget
    from reportlab.graphics.shapes import Drawing

    url = url.strip()
    if not url.lower().startswith(("https://", "http://")):
        warnings.warn(f"QR target {url!r} has no http(s):// prefix; some phone "
                      "cameras will show it as plain text instead of a link.", stacklevel=2)
    if level not in {"L", "M", "Q", "H"}:
        raise ValueError("level must be one of L, M, Q, H")
    if size_in < 2.0:
        warnings.warn(f"{size_in} in is small for a poster; aim for >= 3 in.", stacklevel=2)
    w = QrCodeWidget(url, barLevel=level, barBorder=4)  # 4-module quiet zone
    x0, y0, x1, y1 = w.getBounds()
    side = size_in * 72.0
    d = Drawing(side, side, transform=[side / (x1 - x0), 0, 0, side / (y1 - y0), 0, 0])
    d.add(w)
    stem = Path(stem).with_suffix("")
    stem.parent.mkdir(parents=True, exist_ok=True)
    renderPDF.drawToFile(d, str(stem.with_suffix(".pdf")))
    renderSVG.drawToFile(d, str(stem.with_suffix(".svg")))
    return stem.with_suffix(".pdf"), stem.with_suffix(".svg")


if __name__ == "__main__":
    print(f"Poster {POSTER_IN:g} x {POSTER_H_IN:g} in, safe margin {SAFE_MARGIN_IN:g} in, gutter {GUTTER_IN:g} in")
    for k, w in WIDTHS.items():
        print(f"  {k:12s} figure width: {w:5.2f} in ({w * 2.54:.1f} cm)")
