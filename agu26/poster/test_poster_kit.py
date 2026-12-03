"""Tests for poster_preflight.py, poster_tools.py and build_template.py.

    python -m pytest -q test_poster_kit.py
"""
from __future__ import annotations

import subprocess
import sys
import warnings
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import numpy as np
import pytest
from PIL import Image, ImageDraw
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import poster_preflight as pf  # noqa: E402
import poster_tools as pt      # noqa: E402

TTF = Path(matplotlib.get_data_path()) / "fonts" / "ttf" / "DejaVuSans.ttf"
pdfmetrics.registerFont(TTFont("DejaVu", str(TTF)))
IN = 72.0
TITLE = "Mapping the Water and Territorial Feasibility of Data-Center Expansion in Brazil"


def make_pdf(path, size=(44, 36), draw=None, font="DejaVu", pages=1, base=True, encrypt=None):
    """A clean poster (unless ``base`` is False); ``draw(c, w_pt, h_pt)`` adds content."""
    w, h = size[0] * IN, size[1] * IN
    c = canvas.Canvas(str(path), pagesize=(w, h), encrypt=encrypt)
    k = size[0] / 44.0  # keep the clean content proportional on scaled pages
    for _ in range(pages):
        if base:
            c.setFont(font, 96 * k)
            c.drawString(2 * IN * k, h - 4 * IN * k, "Mapping the Water and Territorial Feasibility of Data‑")
            c.drawString(2 * IN * k, h - 5.5 * IN * k, "Center Expansion in Brazil")
            c.setFont(font, 40 * k)
            c.drawString(2 * IN * k, h - 7 * IN * k, "GC33D–0415")           # en dash on purpose
            c.setFont(font, 28 * k)
            c.drawString(2 * IN * k, h - 10 * IN * k, "Body text at twenty-eight points.")
            c.saveState()                                                      # rotated axis label
            c.translate(3 * IN * k, h - 25 * IN * k)
            c.rotate(90)
            c.drawString(0, 0, "Water stress index")
            c.restoreState()
        if draw:
            draw(c, w, h)
        c.showPage()
    c.save()
    return path


def run(path, **kw):
    findings, scale, _ = pf.check_pdf(str(path), **kw)
    return {(f.check, f.level) for f in findings}, findings, scale


def levels(findings, check):
    return {f.level for f in findings if f.check == check}


# ------------------------------------------------------------ preflight --
def test_clean_poster_has_no_fail(tmp_path):
    p = make_pdf(tmp_path / "good.pdf")
    keys, F, scale = run(p, required=[TITLE, "GC33D-0415"])
    assert scale == 1.0
    assert not any(f.level == "FAIL" for f in F), [f for f in F if f.level == "FAIL"]
    assert levels(F, "Required text") == {"PASS"}          # dash style + line break normalised
    assert levels(F, "Small text") == {"PASS"}             # rotated 28 pt label is not "small"
    assert levels(F, "Page size") == {"PASS"}
    assert levels(F, "Fonts embedded") == {"PASS"}


def test_rotated_text_size_is_em_height(tmp_path):
    import pdfplumber
    p = make_pdf(tmp_path / "rot.pdf")
    with pdfplumber.open(p) as pdf:
        rot = [c for c in pdf.pages[0].chars if not c["upright"] and c["text"].strip()]
        assert rot
        assert all(abs(pf.char_pt(c) - 28) < 0.5 for c in rot)


def test_scaled_down_page_fails_and_estimates_print_size(tmp_path):
    p = make_pdf(tmp_path / "small.pdf", size=(11, 9))
    keys, F, scale = run(p)
    assert scale == pytest.approx(4.0)
    assert ("Page size", "FAIL") in keys
    assert levels(F, "Small text") == {"PASS"}  # 7 pt on an 11 x 9 in page prints at 28 pt


def test_old_landscape_template_too_big(tmp_path):
    keys, F, _ = run(make_pdf(tmp_path / "old.pdf", size=(48, 36)))
    assert ("Page size", "FAIL") in keys
    assert "larger than" in next(f.detail for f in F if f.check == "Page size")


def test_portrait_instead_of_landscape_fails(tmp_path):
    keys, F, _ = run(make_pdf(tmp_path / "tall.pdf", size=(36, 44)))
    assert ("Page size", "FAIL") in keys
    assert "on its side" in next(f.detail for f in F if f.check == "Page size")


def test_square_file_against_landscape_target(tmp_path):
    p = make_pdf(tmp_path / "sq.pdf", size=(44, 44))
    keys, F, _ = run(p)                                   # default target 44 x 36
    assert ("Page size", "FAIL") in keys
    assert "larger than" not in next(f.detail for f in F if f.check == "Page size")
    keys, _, _ = run(p, width_in=44, height_in=44)        # explicit target
    assert ("Page size", "PASS") in keys


def test_base14_font_not_embedded_warns(tmp_path):
    keys, F, _ = run(make_pdf(tmp_path / "h.pdf", font="Helvetica"))
    assert ("Fonts embedded", "WARN") in keys


def _noise(px_w, px_h, mode="RGB"):
    rng = np.random.default_rng(0)
    return Image.fromarray(rng.integers(0, 255, (px_h, px_w, 3), dtype=np.uint8), "RGB")


@pytest.mark.parametrize("px, expect", [(100, "FAIL"), (1100, "WARN"), (1300, "PASS")])
def test_image_resolution_thresholds(tmp_path, px, expect):
    img = _noise(px, px)
    p = make_pdf(tmp_path / f"im{px}.pdf",
                 draw=lambda c, w, h: c.drawImage(ImageReader(img), 10 * IN, 10 * IN, 4 * IN, 4 * IN))
    _, F, _ = run(p)
    assert levels(F, "Image resolution") == {expect}


def test_flat_colour_block_is_not_a_resolution_problem(tmp_path):
    img = Image.new("RGB", (40, 40), (35, 45, 75))
    p = make_pdf(tmp_path / "flat.pdf",
                 draw=lambda c, w, h: c.drawImage(ImageReader(img), 0, 0, w, 6 * IN))  # full-bleed band
    keys, F, _ = run(p)
    assert ("Flat colour blocks", "INFO") in keys
    assert not any(f.level == "FAIL" for f in F)
    assert "Off-page content" not in {f.check for f in F}


def test_black_logo_on_transparent_is_still_checked(tmp_path):
    logo = Image.new("RGBA", (160, 60), (0, 0, 0, 0))
    ImageDraw.Draw(logo).rectangle([20, 10, 140, 50], fill=(0, 0, 0, 255))
    p = make_pdf(tmp_path / "logo.pdf",
                 draw=lambda c, w, h: c.drawImage(ImageReader(logo), 10 * IN, 10 * IN, 4 * IN, 1.5 * IN, mask="auto"))
    _, F, _ = run(p)
    assert levels(F, "Image resolution") == {"FAIL"}  # 40 ppi


@pytest.mark.parametrize("size, expect", [(12, "FAIL"), (20, "WARN")])
def test_small_text(tmp_path, size, expect):
    def d(c, w, h):
        c.setFont("DejaVu", size)
        c.drawString(10 * IN, 20 * IN, "tick label 0.25")
    _, F, _ = run(make_pdf(tmp_path / f"s{size}.pdf", draw=d))
    assert levels(F, "Small text") == {expect}


def test_margin_and_off_page(tmp_path):
    def d(c, w, h):
        c.setFont("DejaVu", 28)
        c.drawString(0.5 * IN, 20 * IN, "too close")
        c.drawString(w - 0.3 * IN, 30 * IN, "runs off the page")
    keys, F, _ = run(make_pdf(tmp_path / "m.pdf", draw=d))
    assert ("Safe margin", "WARN") in keys
    assert ("Off-page content", "WARN") in keys


def test_text_exactly_on_margin_line_passes(tmp_path):
    def d(c, w, h):
        c.setFont("DejaVu", 28)
        c.drawString(1.0 * IN, 20 * IN, "on the line")
    _, F, _ = run(make_pdf(tmp_path / "edge.pdf", draw=d))
    assert levels(F, "Safe margin") == {"PASS"}


@pytest.mark.parametrize("text, expect", [
    ("TODO: add caption", "FAIL"),
    ("Figure ?? shows the map", "FAIL"),
    ("Lorem ipsum dolor", "FAIL"),
    ("We mapped todo o território nacional", None),      # Portuguese, not a placeholder
    ("water from the", "WARN"),                                 # + "the" on the next line
])
def test_leftovers(tmp_path, text, expect):
    def d(c, w, h):
        c.setFont("DejaVu", 28)
        c.drawString(10 * IN, 20 * IN, text)
        if text.endswith("the"):
            c.drawString(10 * IN, 19.5 * IN, "the aquifer")
    _, F, _ = run(make_pdf(tmp_path / "l.pdf", draw=d))
    got = levels(F, "Leftovers")
    assert got == ({"PASS"} if expect is None else {expect})


def test_required_title_wrapping_beside_another_block(tmp_path):
    def d(c, w, h):
        y1, y2 = h - 14 * IN, h - 15.2 * IN
        c.setFont("DejaVu", 80)
        c.drawString(4 * IN, y1, "Mapping the Water and")       # title, two lines
        c.drawString(4 * IN, y2, "Territorial Feasibility")
        c.setFont("DejaVu", 30)
        c.drawString(34 * IN, y1, "GC33D-0415")                  # side block on the same lines
        c.drawString(34 * IN, y2, "Board 0415")
    keys, _, _ = run(make_pdf(tmp_path / "side.pdf", draw=d, base=False),
                     required=["Mapping the Water and Territorial Feasibility"])
    assert ("Required text", "PASS") in keys


def test_missing_required_text_fails(tmp_path):
    keys, _, _ = run(make_pdf(tmp_path / "r.pdf"), required=["GC33D-0416"])
    assert ("Required text", "FAIL") in keys


def test_multipage_warns(tmp_path):
    keys, _, _ = run(make_pdf(tmp_path / "two.pdf", pages=2))
    assert ("Page count", "WARN") in keys


def test_outlined_text_warns_and_cannot_verify(tmp_path):
    p = make_pdf(tmp_path / "out.pdf", base=False, draw=lambda c, w, h: c.rect(5 * IN, 5 * IN, 10 * IN, 10 * IN, fill=1))
    keys, _, _ = run(p, required=["GC33D-0415"])
    assert ("Text", "WARN") in keys and ("Required text", "WARN") in keys


def test_encrypted_fails(tmp_path):
    keys, _, _ = run(make_pdf(tmp_path / "enc.pdf", encrypt="secret"))
    assert ("Encryption", "FAIL") in keys


def test_matplotlib_type3_is_not_called_bitmap(tmp_path):
    import matplotlib.pyplot as plt
    with matplotlib.rc_context({"pdf.fonttype": 3}):
        fig, ax = plt.subplots(figsize=(44, 44))
        ax.set_xlabel("x", fontsize=40)
        fig.savefig(tmp_path / "t3.pdf")
        plt.close(fig)
    _, F, _ = run(tmp_path / "t3.pdf")
    assert "Bitmap fonts" not in {f.check for f in F}


def test_cli_exit_codes_and_overlay(tmp_path):
    good = make_pdf(tmp_path / "good.pdf")
    bad = make_pdf(tmp_path / "bad.pdf", size=(48, 36))
    junk = tmp_path / "junk.pdf"
    junk.write_bytes(b"not a pdf")
    cli = [sys.executable, str(HERE / "poster_preflight.py")]
    ov = tmp_path / "ov.png"
    assert subprocess.run(cli + [str(good), "--overlay", str(ov)], capture_output=True).returncode == 0
    assert ov.exists() and Image.open(ov).size == pytest.approx((44 * 36, 36 * 36), abs=2)
    assert subprocess.run(cli + [str(bad)], capture_output=True).returncode == 1
    assert subprocess.run(cli + [str(junk)], capture_output=True).returncode == 2


# ---------------------------------------------------------------- figures --
def test_column_widths_add_up():
    assert pt.colwidth("side") == 10.5 and pt.colwidth("center") == 19.5
    assert 2 * pt.colwidth("side") + pt.colwidth("center") + 2 * pt.GUTTER_IN == pytest.approx(pt.CONTENT_IN)
    assert pt.colwidth("full") == 42.0
    for bad in ("Center", 1, None, ""):
        with pytest.raises(ValueError):
            pt.colwidth(bad)


def test_small_text_detects_shrinking_and_ignores_hidden_ticks():
    import matplotlib.pyplot as plt
    pt.use_poster_style()
    fig, ax = pt.poster_figure("side", 0.7)
    ax.plot([0, 9], [0, 3])
    ax.set_xlabel("Distance to substation (km)")
    assert pt.small_text(fig) == []
    shrunk = pt.small_text(fig, placed_width_in=6.0)
    assert shrunk and all(p < 24 for _, p in shrunk)
    labels = {t for t, _ in shrunk}
    lo, hi = ax.get_xlim()
    for tick in ax.xaxis.get_major_ticks():                     # no phantom out-of-range ticks
        if not lo <= tick.get_loc() <= hi:
            assert tick.label1.get_text() not in labels or tick.label1.get_text() == ""
    plt.close(fig)
    with pytest.raises(ValueError):
        pt.poster_figure("side", aspect=0)


def test_save_poster_figure_size_and_fonts(tmp_path):
    import matplotlib.pyplot as plt
    from pypdf import PdfReader
    pt.use_poster_style()
    fig, ax = pt.poster_figure("center", 0.5)
    ax.plot([1, 2, 3])
    pt.save_poster_figure(fig, tmp_path / "f.pdf")
    page = PdfReader(tmp_path / "f.pdf").pages[0]
    assert float(page.mediabox.width) / 72 == pytest.approx(19.5, abs=0.01)
    fonts = list(pf.iter_fonts(page.get("/Resources")))
    assert fonts and all(pf.font_status(f)[2] for f in fonts)       # embedded
    assert all(pf.font_status(f)[1] != "Type3" for f in fonts)      # TrueType, not Type 3
    plt.close(fig)
    fig2, _ = plt.subplots(figsize=(8, 6))
    with pytest.warns(UserWarning, match="column widths"):
        pt.save_poster_figure(fig2, tmp_path / "g")
    plt.close(fig2)


def test_make_qr(tmp_path):
    from pypdf import PdfReader
    pdf, svg = pt.make_qr("https://example.org/poster", tmp_path / "qr", size_in=4)
    page = PdfReader(pdf).pages[0]
    assert float(page.mediabox.width) / 72 == pytest.approx(4.0)
    assert svg.read_text().lstrip().startswith("<?xml")
    with pytest.warns(UserWarning, match="http"):
        pt.make_qr("example.org", tmp_path / "qr2")


# --------------------------------------------------------------- template --
def test_template_respects_agu_rules(tmp_path):
    import build_template as bt
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE_TYPE
    out = tmp_path / "t.pptx"
    free = bt.build(out)
    assert free["left_free_in"] >= 0 and free["right_free_in"] >= 0
    prs = Presentation(out)
    E = 914400
    W, H = prs.slide_width / E, prs.slide_height / E
    assert (W, H) == (44, 36) and W <= 44 and H <= 44
    s = prs.slides[0]
    for sh in s.shapes:
        x0, y0 = sh.left / E, sh.top / E
        x1, y1 = x0 + sh.width / E, y0 + sh.height / E
        assert -0.01 <= x0 and x1 <= W + 0.01 and -0.01 <= y0 and y1 <= H + 0.01, sh.name
        if sh.has_text_frame and sh.text_frame.text.strip():
            assert x0 >= 1 - 1e-6 and x1 <= W - 1 + 1e-6 and y0 >= 1 - 1e-6 and y1 <= H - 1 + 1e-6, sh.text_frame.text[:40]
            for para in sh.text_frame.paragraphs:
                for r in para.runs:
                    if r.text.strip():
                        size = r.font.size.pt
                        sup = r._r.rPr is not None and r._r.rPr.get("baseline")
                        assert (size * 0.58 if sup else size) >= 24 - 0.3, (r.text, size)
        if sh.shape_type == MSO_SHAPE_TYPE.PICTURE:
            ppi = Image.open(__import__("io").BytesIO(sh.image.blob)).width / (sh.width / E)
            assert ppi >= 300, (sh.name, ppi)
            assert x0 >= 1 - 1e-6 and y0 >= 1 - 1e-6 and x1 <= W - 1 + 1e-6 and y1 <= H - 1 + 1e-6
        if sh.has_table:
            assert x0 >= 1 - 1e-6 and x1 <= W - 1 + 1e-6
            for row in sh.table.rows:
                for cell in row.cells:
                    for para in cell.text_frame.paragraphs:
                        for r in para.runs:
                            assert r.font.size.pt >= 24, (r.text, r.font.size.pt)
    text = " ".join(sh.text_frame.text for sh in s.shapes if sh.has_text_frame)
    assert "GC33D-0415" in text and bt.TITLE in text
    assert "TODO" in text  # placeholders are there to be caught
