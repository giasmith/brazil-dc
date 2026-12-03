# AGU26 poster kit: GC33D-0415

> **In the `brazil-dc` repo (branch `hpc-agu-validation`):** the analysis scripts named below (`national_hydrology_figures.py`, `pull_national_hydrology_qgis.py`) live in `analysis/national_hydrology_agu26/`; `figs/` holds copies of the five poster figures. Only draft 5 (`build_poster_hydro5.py`) and the helpers it imports are kept here; the draft 2–4 builders and the draft-1 figures are not. Rebuild into another folder: `python -c "import build_poster_hydro5 as b; b.build('/scratch/.../poster.pptx')"`.

*Mapping the Water and Territorial Feasibility of Data-Center Expansion in Brazil*.
Wednesday 9 Dec 2026, 14:15–17:45 PST, Moscone Center Halls ABC, board 0415.

| File | What it is |
|---|---|
| `GC33D-0415_template_44x36.pptx` | The poster template: **44 in wide × 36 in tall**, inside AGU26's 44 × 44 in maximum. It follows the IGARSS CRB poster's look, with AGU's minimum type sizes. Every placeholder says **TODO**. |
| `poster_preflight.py` | Checks the exported PDF before it goes to the printer (default target: 44 × 36 in). |
| `poster_tools.py` | Matplotlib helpers that make figures at the size they will print, plus a QR-code maker. |
| `build_template.py` + `assets/` | Rebuilds the template from code. Change `W, H` to switch size. |
| `test_poster_kit.py` | 33 tests: `python -m pytest -q test_poster_kit.py` |

Requirements: Python 3.10+, `pdfplumber`, `pypdf`, `matplotlib`, `reportlab`, `python-pptx`, `pillow` (and `pytest` for the tests).

## 0. Draft 1 (2 Dec 2026)

`GC33D-0415_poster_draft1_44x36.pptx` is a full first draft, built by `build_poster_draft.py` from the template's helpers. Rebuild with `python build_poster_draft.py`.

- **Numbers** come from `revision_2026-10-23/` (gate accounting, scenario summary, revised text) and the 2026-11-02 trade-off values. The template's old funnel (2,808 → 966 → 25, 12 flagged) belonged to the earlier 50 × 50 km grid and is gone.
- **Figures 1–2** are `revision_2026-10-23/figures/study_area_index.pdf` and `ceara_case_study.pdf`, rasterised at 400 ppi of print size into `figs/`. Their own labels print at about 15–20 pt: re-render them at poster size before printing.
- **Figure 3** is drawn at print size by `make_fig3_frontier_tradeoffs.py` (24 pt minimum).
- **QR** points to `https://giasmith.github.io/brazil-dc/map_explorer/`.
- **Still to fill:** contact email and the JHU logo. Preflight fails on exactly these two.
- `GC33D-0415_poster_draft1_preview.pdf` was rendered with LibreOffice, which substitutes Source Sans for Franklin Gothic. Export the print PDF from PowerPoint.

## 0e. Draft 5: affiliations, logos, map furniture (3 Dec 2026, current)

`GC33D-0415_poster_draft5_44x36.pptx`, built by `build_poster_hydro5.py`. The layout is the same as draft 4, with these changes:
- **Affiliations:** 1 UVA School of Data Science (Smith, Reia, Beling), 2 Duke Civil & Environmental Engineering (Geoffroy), 3 Johns Hopkins Whiting School of Engineering (Lakshmi).
- **Logo band** across the bottom of the centre column: UVA SDS, Duke CEE and JHU Whiting.
  - `assets/duke_cee_logo_blue.png` is Kathryn's white logo recoloured to Duke Navy Blue (#012169) so it shows on white.
  - `assets/jhu_wse_logo.png` is cropped from the supplied file.
- **Map furniture:** both maps are now in SIRGAS 2000 / Brazil Polyconic (EPSG:5880). Every panel has a north arrow (true north) and a scale bar.

## 0d. Draft 4: maps front and centre (3 Dec 2026)

`GC33D-0415_poster_draft4_maps_centre_44x36.pptx`, built by `build_poster_hydro4.py`. Columns are 9.9 | 20.7 | 9.9 in.
- **Centre:** the two national maps side by side at 10.1 in wide. Each has a close-up panel (b) of the São Paulo–Campinas–Rio corridor, replacing the old inset. Below them sit Figure 3 (basin vs. own reach) and Table 1.
- **Left:** Abstract, Data & Methods, ReData's Water Cap (Figure 5), What This Cannot See.
- **Right:** Findings, Groundwater Through Time (Figure 4), References, logos and QR.
- Draft 3's "Next Steps" were dropped for space.

## 0c. Draft 3: all national hydrology (3 Dec 2026)

`GC33D-0415_poster_draft3_hydrology_44x36.pptx`, built by `build_poster_hydro3.py`: four 9.9 in columns, Ceará screen removed. Columns: Abstract + Figures 1–2 | Data & Methods + Figure 3 + Table 1 | groundwater time series (Figure 4) + ReData water cap (Figure 5) | Findings, limits, next steps, references, logos and QR.
`national_hydrology_figures.py` reproduces all five national figures and the two tables. The ReData cap is 0.05 L/kWh: 1.39 L/s per 100 MW at full load, compared with each reach's 2020 Q95 (an upper bound).
"Next Steps" are suggestions; edit or delete them.

## 0b. Draft 2: national hydrology + Ceará (3 Dec 2026)

`GC33D-0415_poster_draft2_hydrology_44x36.pptx`, built by `build_poster_hydro.py`. Left half: water where data centers sit (national). Right half: the Ceará four-gate screen.

- **National inputs** are made in QGIS on the Mac by `pull_national_hydrology_qgis.py` (inventory placement, ANA catchment balance read remotely at each site, GRACE/GLDAS through Earth Engine project studied-union-325415). Tables and Figures 1–3 come from `national_hydrology_figures.py`.
- **Reach classes are recomputed** from ANA's `bal_perc` with ANA's thresholds. ANA's own 2040 `classe` field labels 18 sites "intermitente" although their balance is High to Critical, and in 2020/2040mc "intermitente" marks reaches with Q95 = 0.00005 m³/s.
- **GRACE resolution:** 47 of 64 ANA basins are smaller than ~150,000 km², including the Campinas (PCJ) and Rio coastal basins; their groundwater values reflect the regional signal.
- **Still to fill:** contact email and the JHU logo. Figure 4 (Ceará) labels still print at about 15–20 pt.

## 1. Fill the template

The look follows the IGARSS poster:
- a navy title band with a white AGU26 logo (left) and the paper number (right);
- ALL-CAPS section heads with thin orange rules, and dark-red subheads;
- IGARSS-style tables with peach highlights;
- a grey-blue Data Sources box under the centre figures;
- logos and a QR code at the bottom right.

Sizes:
- **Columns:** left **10.5 in**, centre **19.5 in**, right **10.5 in**, with 0.75 in gutters and a 1 in safe margin.
- **Type:** title 80 pt, authors 42, section heads 46, subheads 34/30, body 26, captions, tables and references 24. The IGARSS poster used 20 pt body text and 10 pt references; **AGU's minimum is 24 pt.**

Already filled in:
- the Data Sources box and the Hard Constraints table, from your README;
- the Screening Funnel table, with the README counts of 21 Sep 2026.

**Verify the funnel counts before printing.**

**Rule of thumb for journal figures.** Enlarging a figure by 300 % turns 8 pt labels into 24 pt.
- A 6.5 in double-column figure such as `fig1_jem_v4` fits the **centre** column at 300 %.
- A 3.5 in single-column figure fits a **side** column at 300 %.
- Use the **PDF or SVG** version. A 600 dpi PNG enlarged 3× prints at only 200 ppi.

**Logos.**
- `agu26_logo_white.png` is your AGU26 logo recoloured white for the navy band. If AGU's presenter kit has an official white version, use that instead.
- The JHU logo in the IGARSS file is 200 px, which is too low-res, so there is a slot for a better one.

## 2. Make new figures at print size

```python
from poster_tools import use_poster_style, poster_figure, save_poster_figure, make_qr
use_poster_style()                              # 24 pt+ text, Okabe-Ito colours, embedded fonts
fig, ax = poster_figure("side", aspect=0.75)    # "side" 10.5 in | "center" 19.5 in | "full" 42 in
...
save_poster_figure(fig, "figs/frontier")        # PDF + 300 dpi PNG; warns about small text or odd widths
make_qr("https://…/map_explorer/", "figs/qr")   # vector PDF + SVG
```

Do not use `bbox_inches="tight"`: it changes the saved size, so the figure is no longer exactly one column wide.

## 3. Preflight the PDF

```bash
python poster_preflight.py poster.pdf \
  --require "GC33D-0415" \
  --require "Mapping the Water and Territorial Feasibility of Data-Center Expansion in Brazil" \
  --overlay preflight.png
```

**Fails on:**
- anything larger than 44 × 44 in;
- a page that isn't the 44 × 36 target, including one turned on its side;
- fonts that aren't embedded;
- images below 150 ppi;
- text below 16 pt;
- leftover `TODO`, `TBD`, `XX`, lorem ipsum, "Click to add", LaTeX `??` or `[?]`, or "Reference source not found";
- missing required text.

**Warns on:**
- images below 300 ppi;
- text below 24 pt;
- anything within 1 in of the edge or off the page;
- repeated words;
- files over 50 MB (the iPoster upload limit);
- comments and form fields.

**Handled on purpose:**
- **Rotated axis labels** are measured correctly.
- **Lowercase Portuguese "todo"** is not treated as a placeholder.
- **A title that wraps beside another text block** still matches `--require`.
- **Solid colour blocks** that exporters turn into images are skipped. A black logo on a transparent background is still checked.
- **Unused fonts** are ignored.

Exit code: 0 = no FAIL, 1 = at least one FAIL, 2 = the file can't be read.

In the overlay, red = small text, orange = low-resolution image, purple = margin or off-page, and blue = the safe area.
