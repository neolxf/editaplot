---
name: editaplot
description: >-
  EditaPlot 科研绘图：把 CSV/TXT/XLS/XLSX 表格变成可编辑的 Origin 工程图（OPJU + PNG/PDF/TIF），
  并支持催化/材料 DFT 计算图（能带、DOS/PDOS、反应路径）及出版级矢量 SVG 输出。
  支持 XPS 分峰、XRD/GSAS、PL/TRPL、UV-Vis/Tauc、FTIR、NMR、DSC、XAS、EIS、CV/LSV 等光谱与
  电化学路线，以及柱状图、箱线图、小提琴、热力图、桑基图、雷达图、三维曲线、ROC/PR、SHAP 等
  统计与医学图形，共 48 个公开模板。适用于「丢一个数据文件让它画图」「XPS 分峰拟合图」
  「投稿级科研插图」「出可编辑 Origin 图」「DFT 能带/DOS/反应路径图」等请求。仅支持物理
  Windows 10/11 x64 + 本机 Origin/OriginPro。Use when the user asks to plot scientific data
  into a publication figure or an editable Origin project, especially
  spectroscopy/electrochemistry or catalysis/materials DFT data.
---

# EditaPlot (WorkBuddy port)

Turn a read-only scientific table into an auditable, editable Origin figure. The engine is
deterministic: it inspects data, proposes templates, freezes a plan, renders through the local
Origin automation server, then reads the result back and verifies it.

## Runtime location

```
<ED_ROOT>                 <- repository root (engine + project venv)
<ED_ROOT>\editaplot.cmd   <- single entry point
```

Always call the launcher by absolute path. Never import `runtime/src` directly and never call
`scripts/editaplot.py` yourself. The project venv lives at
`runtime\.editaplot-venv` and is created by `editaplot.cmd setup`.

**Do not set `EDITAPLOT_PYTHON`.** If it is set, the launcher bypasses the project venv and runs
the bare interpreter, and `doctor` then reports every dependency as missing. Only use it once,
deliberately, when rebuilding the environment.

## Environment facts (verified on this machine)

| Item | Value |
|---|---|
| Origin | Origin 2024 SR1, `10.10.178`（安装路径以 `doctor` 输出为准） |
| COM | `Origin.Application` (launch) and `Origin.ApplicationSI` (attach), both registered |
| Python | CPython 3.12.14 x64 (uv-managed), project venv already built |
| Layout | 50 template directories = 48 `public` + 2 `internal` |
| Status | `doctor` ok, `origin-smoke` passed, **51/51 runs rendered + verified** |
| Timing | spectroscopy 81–94 s/route (avg 88 s); non-spectroscopy 126–251 s (avg 179 s) |

Compatibility is reported as `compatible_unverified`, because the upstream live-regression
baseline is Origin 2024b `10.15.132` while this host runs `10.10.178`. Every route listed below
was actually run here; treat only the untested corners as unverified.

### Route status on Origin 10.10.178

All 48 public templates pass `understand → plan → render → verify` with the bundled example data.
51 runs total, because `diagnostic_curve` was run twice (ROC and PR contracts).

| Family | Routes |
|---|---|
| Diffraction | `xrd` (standard, GSAS-II powder, GSAS-II publication) |
| Optical | `uv_vis` (Tauc inset, multi-spectrum), `pl` (TRPL decay, temperature series) |
| Vibrational / magnetic | `ftir`, `nmr`, `xas`, `dsc` |
| Electrochemistry | `eis` (Nyquist), `cv`, `lsv` |
| Photoelectron | `xps`, `xps_compare` |
| **DFT / catalysis** | `band_structure` (能带), `dos_pdos` (态密度/PDOS), `reaction_profile` (反应路径) |
| Statistical | `bar`, `grouped_box`, `violin`, `raincloud`, `histogram`, `horizontal_bar`, `line_error`, `scatter`, `bubble`, `trend`, `raw_summary`, `paired_trajectory`, `stacked_bar`, `percent_stacked_bar` |
| Distribution / 2D | `heatmap`, `time_frequency`, `signal_stack` |
| Medical / diagnostic | `diagnostic_curve` (ROC + PR), `decision_curve`, `forest`, `bland_altman`, `calibration_curve`, `confusion_matrix`, `event_raster`, `flim_phasor` |
| Composition / relation | `pie`, `radar`, `sankey`, `circular_network` |
| 3D | `density_ridgeline3d`, `trajectory3d` |
| Model explanation | `shap_dashboard`, `shap_summary` |

`xps_adaptive` and `xps_c1s_fit` are `internal` sub-templates; they cannot be called with
`--template-id`. Use `xps`.

### Routes that pass verification but need a human look

Programmatic checks cannot see label collisions. Check these before delivery:

| Route | Defect |
|---|---|
| `eis` (Bode) | the phase series never lands on `y2`; the right axis is built and labelled but empty |
| `sankey` | node labels from adjacent columns overlap |
| `radar` | vertex category labels drift away from the vertices |
| `circular_network` | edge-weight labels overlap where edges are dense |
| `percent_stacked_bar` | slanted bar tops, oversized gaps between bars |
| `density_ridgeline3d`, `trajectory3d` | 3D axis titles sit on top of the tick labels; `trajectory3d` has no legend |
| `bar`, `line_error`, `raincloud`, `violin` | X-axis title sits close to the tick labels |

## DFT / catalysis figure support (v1.2.0)

Three DFT templates were added for catalysis/materials research, plus publication-grade vector
SVG output. The Origin routes render an editable OPJU; the matplotlib companion scripts render
the same data into publication-grade **SVG (vector, editable text)** + PDF + PNG, which is the
recommended delivery when Origin 10.10's axis-title underline defect matters.

| Template | Figure | Input | Palette |
|---|---|---|---|
| `band_structure` | 能带结构 (band structure) | k-path × bands wide table (or `.bands`+`.cell`) | `dft_bands` (navy ramp, legendless) |
| `dos_pdos` | 态密度 / 分波态密度 (DOS/PDOS) | E−E_F × DOS series (or `.pdos_bin`+`.bands`) | `dft_dos` (element colours) |
| `reaction_profile` | 反应自由能路径 (reaction path) | coordinate × relative-energy series | `dft_energy` (path colours) |

Four palettes were added: `dft_bands`, `dft_dos`, `dft_energy`, `cvd_safe` (colourblind-safe).

### CASTEP raw output → publication figure

The helper scripts live in `scripts/` (see the packaged `CATALYSIS-FIGURE-SOP.md` for the full
SOP and data contracts):

```bash
# raw CASTEP -> wide table (handles eV/Hartree units + k-path distance)
python scripts/castep_to_table.py bands --bands X.bands --cell X.cell --out X_bands.csv
python scripts/castep_to_table.py dos   --pdos X.pdos_bin --dos-bands X_DOS.bands --out X_dos.csv

# publication-grade vector figures (SVG is editable in Inkscape/Illustrator/PPT)
python scripts/castep_band_pdos.py --bands X.bands --cell X.cell \
    --pdos X.pdos_bin --dos-bands X_DOS.bands --out fig --formats svg,pdf,png
python scripts/reaction_profile_figure.py --data profile.csv --labels "IS,TS,INT,FS" \
    --out rxn --formats svg,pdf,png
```

The SVG files keep text as editable `<text>` elements (`svg.fonttype="none"`), so labels,
colours and line styles can be changed losslessly in vector editors.

## Local patches vs upstream

**16 fixes across 13 files** are applied to `runtime/` for Origin 10.10. The full table — symptom,
fix, and which route proves it — is in `PATCHES.md` next to this file. The ones that matter when
a figure misbehaves:

| Area | Behaviour on 10.10 | Patch |
|---|---|---|
| Legend geometry | tall legend anchored above the page (`top < 0`), frame width excludes text | re-anchor inside the page + `autowidth` |
| Axis-title font | handle goes stale after `doc -uw`, font reads back as page default | re-acquire the label and reapply the font |
| Multi-series legend | inside legend covers the curves | external right-hand column for 8 `plot_kind`s |
| Colour-scale labels | `spectrum1.labels.fsize` / `.font` always read back 0 | enforce only when the build exposes a value |
| Categorical tick labels | `axis -ps` leaves a framed tick-label table behind | `x.label.table = 0`, then `doc -uw` |
| `calibration_curve` | `count` classified `support_only`, plan rejected | `render_secondary` for that template |
| `confusion_matrix` | 1.5 % X-title upshift landed on the middle category | no upshift for that `plot_kind` |
| `verify` | 0-valued colour-scale fonts failed the whole figure | skip those paths when aggregating |
| Legend underline ghost | `\b()` rich-text stored verbatim (not parsed), resets label format | drop `\b()`, apply bold via LT_execute |

The package ships `patches/apply.py` (hash-checked apply / check / rollback) and
`patches/orig/` with the pristine upstream copies. Any upstream zip update overwrites these
files — re-run `python patches/apply.py --root <repo> --check` afterwards.

Known cosmetic issue that cannot be fixed through the API: axis titles render underlined. The
text `bold` / `underline` / `style` properties read back as `0`, so this comes from the Origin
theme's rich-text rendering, not from the skill's formatting calls. This was narrowed to Origin
2024 SR1 `10.10.178`; `underline=0` / `attach=0` / disabling axes+ticks / switching fonts do not
clear it. Use the matplotlib SVG companions (above) for publication figures.

## Standard flow

Run every step from the repository root so relative paths resolve.

```bash
cd "<ED_ROOT>"

# 0. gate
./editaplot.cmd doctor

# 1. understand the table (never modifies the source file)
./editaplot.cmd inspect   <data.csv> --output inspection.json
./editaplot.cmd recommend <data.csv> --intent "<what to show>" --limit 3 --output rec.json

# 2. explain every column and freeze the semantic contract
./editaplot.cmd understand <data.csv> --template-id <id> --output understanding.json
#    copy understanding.json -> confirmation_gate.confirmation_payload_template
#    into semantic-confirmation.json, then:

# 3. freeze the render plan
./editaplot.cmd plan <data.csv> \
  --template-id <id> \
  --claim "<the scientific claim the figure supports>" \
  --evidence-role "fit decomposition" \
  --semantic-confirmation-json semantic-confirmation.json \
  --visual-style-json visual-style.json \
  --output render-plan.json

# 4. mandatory sequence: smoke -> render -> verify
./editaplot.cmd origin-smoke --output-dir <out>/smoke
./editaplot.cmd render render-plan.json --output-dir <out>/render --close-origin
./editaplot.cmd verify <out>/render
```

`verify` must return `ok: true`, `programmatic_pass: true`, `origin_readback_valid: true`.
A PNG alone is not a delivery: the OPJU plus the export set plus the readback are the deliverable.

**Clear the output directory before a re-render.** The renderer appends a numeric suffix when
`render/` already exists, so a stale directory makes a batch run look like a failure.

## Visual style tokens (XPS route)

`--visual-style-json` accepts:

`palette_id`, `line_weight` (`light|medium|heavy`), `fill_transparency`, `aspect_ratio_class`,
`legend_position` (`adaptive|inside|outside_right|none`), `legend_frame`, `series_colors`,
`line_width_pt`, `fill_transparency_percent`, `page_size_cm` `{width, height}` (12–40 cm),
`legend_visible`, and **`legend_size_pt`** (10–40 pt, added in this port).

Fixed page contract: 22.31 x 16.82 cm, plot layer 85 % wide, Arial, axis title 26 pt, ticks 24 pt,
legend 24 pt by default. At 24 pt a six-entry legend cannot fit beside an 85 %-wide plot layer, so
`outside_right` is unusable and `inside` overflows the page. For 5+ legend entries pass
`{"legend_size_pt": 15}` — that is the tested, publication-legible value here.

## Timing baseline (this host)

| Step | Elapsed |
|---|---|
| `doctor` | ~10 s |
| `origin-smoke` | 18–31 s |
| `render` (XPS, 6 series) | 50–53 s |
| Full XPS route incl. plan + verify | ~2 min |
| Full statistical route (multi-panel) | 2–4 min |

Origin is launched as an isolated instance per render and closed again. Do not run two renders
concurrently; they queue on the same interactive session.

## Hard rules

- Never modify or fabricate source data. `source_data_modified` must stay `false`.
- Never hand-edit a frozen plan JSON; rerun `understand` and `plan` instead.
- Do not fit peaks, find peaks, interpolate, or train models in the plotting layer. If a residual
  or component column is absent, say so instead of inventing one.
- XPS keeps the high-to-low binding-energy axis; do not flip it for aesthetics.
- The `residual` column is intentionally worksheet-only (`residuals_column_plotted: false`).
  If the user needs a residual panel, that is a separate figure, not a missing artifact.
- Output goes to a new `*_EditaPlot_<time>/` folder beside the source data unless `--output-dir`
  is given.

## Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `doctor` lists every dependency missing | `EDITAPLOT_PYTHON` is set; unset it and rerun |
| `python_command_unavailable` | no 64-bit CPython 3.11/3.12 found by the launcher; the project venv should cover this |
| `origin_draw_failed` + `... clipped outside the graph page` | legend geometry overflow; pass `legend_size_pt` ≤ 16 or set `legend_visible: false` |
| `semantic_required_element_not_renderable` on `calibration_curve` | the count column was classified as support data; patch 10 handles it, check it survived an upstream update |
| `... colorbar ... failed exact readback` | 10.10 does not expose colour-scale font properties; patch 12 relaxes only those two fields. If it still fires, the message now lists every measured value |
| Framed cells behind category labels | inherited tick-label table; patch 11 resets `x.label.table` |
| `font verification failed` | axis-title font reset by a page refresh; patch 3 handles it, recheck after upstream update |
| `analysis_changed` on render | source file or mapping changed after the plan was frozen; rerun `understand` → `plan` |
| Render seems stuck | first Origin launch of a session is slow; a 4–5 min XPS route is normal, 30+ min with no new progress is not |
| `reg.exe` blocked by sandbox | harmless; the launcher probes the registry and falls back to the managed venv |

## Reference

Full upstream docs live in the repository: `docs/quickstart.zh-CN.md` (tutorial),
`docs/gallery.md` (all 47 routes + data formats), `docs/origin-2021-2026-compatibility.md`,
`skill/editaplot/references/` (data contracts, palette, verification rules).

Verification evidence for this host: `ROUTE-VERIFICATION.md` (48 runs, per-route timing and
visual findings) and `PATCHES.md` (14 fixes).
