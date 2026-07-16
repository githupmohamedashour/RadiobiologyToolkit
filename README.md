# Radiobiology Toolkit

A clinical-grade, Streamlit-based radiobiology calculation suite covering
fractionation (BED/EQD2), treatment-gap compensation, re-irradiation
accumulation, and DVH radiobiology analysis (TCP/NTCP), with professional
PDF/Excel/CSV reporting.

> **Research & education use.** This software is not a certified medical
> device. All outputs must be independently verified by a qualified medical
> physicist before any clinical use.

## Quick start

```bash
cd RadiobiologyToolkit
python -m venv .venv
source .venv/bin/activate       # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

The app opens at `http://localhost:8501`. Navigate between modules using the
cards on the dashboard or the page list in the left sidebar.

## Architecture

```
app.py                  Dashboard entry point, theme + sidebar bootstrap
pages/                  One file per module (Streamlit multipage app)
components/             Reusable UI: cards, alerts, charts, patient info,
                         navbar/sidebar, print buttons, PDF/Excel/CSV export
calculations/           Pure, typed, unit-testable radiobiology engines
                         (no Streamlit imports) — bed.py, eqd2.py,
                         interruption.py, repopulation.py, reirradiation.py,
                         tcp.py, ntcp.py, dvh.py
data/                   Reference CSV databases (alpha/beta, organ
                         constraints, tumor parameters, RCR gap guidelines)
assets/css/theme.py     Dark/light theme CSS injected once per page
tests/                  pytest suite for calculations/ (unit + DICOM I/O,
                         synthetic fixtures in tests/conftest.py)
validation/              Documented benchmark/worked-example validation cases
```

Calculation logic is fully separated from UI code: every `calculations/*.py`
module is plain Python + NumPy/SciPy/pandas and can be imported and unit
tested independently of Streamlit.

## Modules

1. **Fractionation Tools** — BED/EQD2 calculators with step-by-step LaTeX
   derivations, interactive sensitivity graphs, and unlimited schedule
   comparison via an editable table.
2. **Treatment Gap Compensation** — LQ-model + accelerated repopulation
   model, RCR-guideline-based traffic-light banding, compensation dose/
   fraction solver, and a treatment timeline. Extended with a **Compensation
   Strategy Comparison** section (additive — the original calculations,
   report, and UI above it are unchanged) offering conventional 2 Gy,
   user-defined fraction size, hyperfractionated (BID), and combined
   strategies, a comparison table with the best option highlighted, two
   comparison charts, and per-strategy clinical notes.
3. **Re-irradiation** — Unlimited prior/planned course entry, automatic
   BED/EQD2 accumulation against a built-in organ tolerance database, with
   **configurable biological recovery models** (see below), risk gauges,
   and stacked-dose visualizations.
4. **DVH Radiobiology Analysis** — Upload DVH exports (wide or long format
   CSV/TXT) **or DICOM RTDOSE + RTSTRUCT** (with optional RTPLAN for
   auto-fractionation), compute Dmean/Dmax/V5-V50/D2/D95/D98/BED/EQD2, and
   run TCP (Niemierko logistic) and NTCP (Lyman-Kutcher-Burman) models.
5. **References** — Consolidated literature list for every model used.
6. **Settings** — Theme, language, units, decimal precision, institution
   branding (name + logo used on generated PDFs).

## DICOM RT support

`calculations/dicom_io.py` parses RTDOSE, RTSTRUCT, and RTPLAN files with
pydicom and voxel-computes DVHs by rasterizing structure contours onto the
dose grid. **Read the module docstring before clinical use** — key
limitations:

- Structure rasterization uses even-odd (XOR) point-in-polygon filling
  across contour rings on each slice. This correctly handles the common
  "outer ring + hole ring" case but does not implement full DICOM
  island/hole boolean nesting for pathological multi-island ROIs.
- The dose grid is assumed axis-aligned in the patient coordinate system.
- Contours are matched to dose-grid slices by nearest z-position; no
  inter-slice interpolation is performed.
- This is a research/educational voxelizer, not a substitute for a TPS's
  validated DVH engine — cross-check against the TPS DVH before clinical use.

## Configurable re-irradiation recovery models

`calculations/reirradiation.py` supports optional time-dependent "recovery"
of earlier courses' BED (`RECOVERY_MODELS`), in addition to the original
fully-conservative no-recovery accumulation. **The magnitude and time-course
of inter-course normal-tissue recovery is one of the most debated areas of
re-irradiation radiobiology** — estimates vary by organ, endpoint, and
author. The bundled models are illustrative parameterizations of the
*shape* of recovery reported in the literature (recovery fraction rising
with elapsed time, saturating at an organ-appropriate cap), not validated
per-patient dose limits. `"none"` (fully conservative, all prior BED
retained indefinitely) is the recommended default for safety-critical
decisions; the UI displays both the conservative and recovery-adjusted
values side by side and flags non-default models with an explicit warning.

## Testing & validation

```bash
pip install -r requirements.txt
pytest tests/ -v                                    # full suite
pytest tests/ --cov=calculations --cov-report=term-missing   # coverage
python validation/benchmark_cases.py                 # standalone benchmark report
```

- `tests/` — 70+ unit tests covering every `calculations/*.py` module
  (~95% statement coverage), including hard mathematical-identity checks
  (e.g. EQD2 at 2 Gy/fraction must equal total physical dose, for any
  alpha/beta — true by construction, not a citation) and synthetic
  in-memory DICOM RT fixtures (`tests/conftest.py`) so DICOM I/O tests run
  without external sample data.
- `validation/benchmark_cases.py` — a small set of documented worked
  examples. **Read its module docstring**: cases are either pure LQ-model
  identities (true regardless of source) or standard, widely-taught worked
  examples, explicitly labeled as such rather than claimed as verbatim
  transcriptions from a specific page of QUANTEC/ICRU/AAPM/ESTRO/RCR
  documents. Formal clinical validation should additionally cross-check
  outputs against your institution's TPS/plan-check tool using real patient
  data and against the primary source documents directly.

## Reporting & export

Every module includes a shared toolbar (`components/export_toolbar.py`) for:

- **Print** (current module / entire report / graph) via a browser print
  bridge and print-only CSS.
- **PDF** — hospital-style report (logo/institution header, patient info,
  calculation table, equations, interpretation, recommendations, references,
  signature line, page numbers) built with ReportLab.
- **Excel** — formatted multi-sheet workbook (OpenPyXL).
- **CSV** — flat parameter/value export.
- **Reset** — clears module-specific session state.

## Session persistence

Use **Save** / **Load** in the sidebar to export/import patient info and
settings as a portable `session.json` file.

## Data sources

CSV reference tables in `data/` (alpha/beta ratios, organ constraints, tumor
TCP parameters, RCR gap guidelines) are compiled from QUANTEC, Emami 1991,
RCR guidelines, and standard radiobiology texts (Joiner & van der Kogel).
They are provided as reasonable defaults; verify against your institution's
protocols before use.

## Changelog (latest)

- **Fixed:** `StreamlitDuplicateElementId` on the Settings page — the
  sidebar's "Quick Settings" (Dark Mode/Units/Precision) and the Settings
  page rendered identically-labeled widgets with no `key`, which Streamlit
  requires to be unique. All sidebar and Settings-page widgets now have
  explicit, unique `key=` arguments.
- **Added:** Module 2 "Compensation Strategy Comparison" (conventional 2 Gy,
  user-defined fraction size, BID hyperfractionation, combined strategies)
  as a purely additive extension — see `calculations/compensation_strategies.py`
  and `tests/test_compensation_strategies.py`. No existing Module 2
  calculation, report, or chart was modified.
- **Removed:** Module 2's single-extra-fraction "Current Method" recommendation
  (`current_method_as_strategy`). For many real gaps it solved for a
  clinically undeliverable fraction size (e.g. >9 Gy in a single fraction).
  It no longer appears in the Clinical Recommendation text, the strategy
  comparison table, or the PDF/Excel report. The "Specify extra-fraction
  dose" input that only fed this method was also removed from Gap Details.
- **Changed:** Module 2's PDF/Excel report now includes all four compensation
  strategies (with a full "Compensation Strategies" sheet in the Excel
  export) instead of the old single-fraction figure.
- **Removed:** Module 2's two basic "BED Delivered Through Time" /
  "Tumor Repopulation Loss vs Time" line charts, which duplicated the
  metrics already shown above them without adding insight. The Gantt-style
  treatment timeline and the two newer strategy-comparison charts are
  unaffected.
- **Added:** Module 3 "Maximum Tolerable Dose — Current Course" — given the
  organ's tolerance and every *other* course's (recovery-adjusted) BED, this
  solves for the maximum physical dose the current/planned course could
  still deliver, at its own fractionation, before cumulative EQD2 reaches
  exactly 100% of tolerance. See `calculations.reirradiation.
  max_tolerable_current_course` and the new `calculations.eqd2.bed_from_eqd2`
  inverse helper (both purely additive).
- **Upgraded graphs** in Modules 1, 3, and 4 from basic single-purpose line/
  bar charts to more advanced, information-dense visualizations
  (`components/charts.py`: `dual_axis_chart`, `surface_3d_chart`,
  `grouped_bar_chart`, `threshold_timeline_chart`, `tcp_ntcp_overlay_chart`,
  `differential_dvh_chart`, `heatmap_chart`):
  - **Module 1:** BED and EQD2 vs dose/fraction combined on one dual-axis
    chart; the flat "BED Sensitivity to Alpha/Beta" line replaced with a
    rotatable 3D BED surface over (dose/fraction × α/β); the two separate
    schedule-comparison bar charts replaced with one grouped bar chart plus
    a bubble chart (total dose vs EQD2, bubble size = BED, color = α/β).
  - **Module 3:** the single-category stacked bar and disconnected
    accumulated/remaining bar replaced with a chronological cumulative-EQD2
    timeline shaded by risk band against the tolerance line, a grouped bar
    comparing undiscounted vs. recovery-adjusted BED per course, and a
    per-course metrics heatmap. The tolerance gauge is kept.
  - **Module 4:** added a differential DVH alongside the cumulative DVH, a
    structure-metrics heatmap alongside the existing radar chart, and a new
    TCP/NTCP "therapeutic window" overlay tab (shared notional dose axis,
    explicitly captioned as illustrative rather than a per-patient dose
    correspondence).

- **Fixed a modeling gap:** Module 3 previously assumed the organ at risk
  received the *full PTV/target prescription dose* in every course (e.g. a
  60 Gy/30# plan implied the spinal cord also got 60 Gy/30#). In real plans
  the OAR is usually spared well below the prescription. The course table
  now asks for each course's **organ-specific Dmean or Dmax** (whichever is
  clinically appropriate for that organ — see the new `dose_metric` column
  in `data/organ_constraints.csv`: serial organs like spinal cord, brainstem,
  and optic apparatus default to Dmax; parallel organs like lung, heart,
  kidney, and parotid default to Dmean; the UI lets you override per
  analysis). Per-fraction organ dose is derived from this total, not
  assumed equal to the target's. This changes `accumulate_courses` and
  `max_tolerable_current_course` inputs (not their internal math), and the
  "Maximum Tolerable Dose" card now states the result as an explicit
  sentence (e.g. "Spinal Cord should receive no more than X Gy total ...").
  See `tests/test_data_integrity.py` for the new dose_metric data checks.

- **Added: Compact / Mobile Mode.** A new toggle (sidebar Quick Settings, or
  Settings → Appearance) makes the app usable on a phone without constant
  scrolling:
  - Secondary content (step-by-step derivations, references, clinical
    notes, graphs sections) collapses into tap-to-open expanders via the
    new `components/responsive.py::section()` helper, instead of being
    always visible. Primary inputs and headline results are never hidden.
  - New mobile CSS in `assets/css/theme.py` (`@media (max-width: 700px)`)
    forces multi-column input rows to stack vertically, tightens card
    padding/spacing, enlarges buttons to full-width touch targets, and
    shrinks metric/header text — regardless of whether compact mode is on,
    so narrow screens are usable either way.
  - Off by default — existing desktop layout and behavior are unchanged
    unless you turn it on. Persists through session save/load like any
    other setting.

- **Added: Clinical Mode** — a third display mode alongside Desktop and
  Compact, purpose-built for a fast clinical decision rather than a small
  screen. Toggle via sidebar Quick Settings or Settings → Appearance
  (`Display Mode`: Desktop / Compact / Clinical).
  - Hides step-by-step math, LQ/BED/EQD2 equations, references, clinical
    notes, and research-oriented/comparison graphs *entirely* (not just
    collapsed, as in Compact Mode) via `visible_in_mode()` guards around
    each section — the underlying code is untouched and reappears
    immediately when you switch back to Desktop or Compact.
  - Every module ends with one consolidated **🩺 Clinical Summary** card
    (`clinical_summary_card()`): key result(s), the recommendation, risk
    level, and a warning if applicable — no equations, no derivations.
  - Module 1: shows only inputs, BED, EQD2, regimen classification, and the
    summary card; hides the 3D surface, BED/EQD2 curves, bubble chart, and
    the unlimited-schedule comparison table.
  - Module 2: shows Planned OTT, Actual OTT, Gap Duration, BED Loss, and
    **Gap-Attributable BED Loss** (the loss specifically caused by the
    interruption, isolated from the loss already inherent to the planned
    course length — computed by calling the existing `analyze_gap()` a
    second time with no gap, not a new calculation), plus the single best
    compensation strategy; hides the full strategy table, per-strategy
    notes, and comparison charts.
  - Module 3: shows the organ, dose metric, course table, effective EQD2,
    remaining tolerance, and the maximum-safe-dose statement for the
    current course; hides the timeline/gauge/heatmap graphs, the organ
    constraint database table, and references.
  - Module 4: shows the structure/DVH metrics and a new **constraint
    pass/fail** check (`calculations.dvh.constraint_status` — a new,
    additive, unit-tested threshold comparison, best-effort matched against
    `organ_constraints.csv`), plus TCP and NTCP as single numbers instead
    of exploratory curves; hides the differential DVH, radar/heatmap
    structure comparison, and the TCP/NTCP overlay tab.
  - **Guarantee, not just a claim:** `tests/test_mode_parity.py` proves
    display mode cannot affect any computed result — by signature
    inspection (no calculation function accepts a settings/mode parameter),
    static source scanning (nothing under `calculations/` imports
    Streamlit or touches `session_state`/`settings`), and determinism
    checks (repeated calls with identical inputs give bit-identical
    outputs). This is a stronger guarantee than spot-checking one UI
    scenario, and it's why display mode was implemented as pure
    presentation-layer conditional rendering rather than by branching any
    calculation.

- **Redesigned: Display settings split into two independent axes.**
  Previously a single 3-way "Display Mode" (Desktop/Compact/Clinical)
  conflated device layout with information density. Now:
  - **Display Layout** (`settings["layout"]`: `"desktop"` | `"mobile"`) —
    responsive/layout concerns ONLY: column stacking, spacing, button
    width, whether secondary content collapses into tap-to-open
    expanders. Never changes how much information is shown.
  - **Display Mode** (`settings["info_mode"]`: `"research"` | `"clinical"`)
    — information-density concerns ONLY: Research shows everything;
    Clinical hides equations/derivations/references/notes/research graphs
    entirely and adds one Clinical Summary card per module. Never changes
    layout.
  - All four combinations (Desktop+Research, Desktop+Clinical,
    Mobile+Research, Mobile+Clinical) are fully independent and supported.
    Old sessions with the single-axis `display_mode` or the even older
    boolean `compact_mode` migrate automatically via
    `components.responsive.get_layout()` / `get_info_mode()`.
  - `assets/css/theme.py::inject_theme()` gained a `force_mobile_layout`
    parameter: the mobile CSS rule-set is still applied automatically
    under `@media (max-width: 700px)` regardless of the Layout setting
    (any narrow browser window gets compact spacing), and is now ALSO
    applied unconditionally when Mobile Layout is explicitly selected
    (so it applies even on a wide desktop browser, for testing or
    preference).
  - `tests/test_mode_parity.py` extended with dedicated tests proving all
    four combinations produce identical numerical outputs for each
    module's calculation pipeline, plus `tests/test_responsive.py`
    verifying the two axes resolve independently (changing one never
    affects the other).

- **Redesigned: Re-irradiation workflow split into two clinically distinct
  sections.** Previously one editable table mixed historical courses with
  the course currently being planned, and asked for the planned course's
  organ dose — which isn't clinically knowable yet, since determining it
  is the module's entire purpose. Now:
  - **Section 1 — Previous Treatment Courses**: historical courses only
    (name, date, technique, fractions, organ Dmax/Dmean). No prescription
    dose needed — previous BED/EQD2 comes directly from organ dose,
    fractions, and organ α/β, exactly as before.
  - **Section 2 — Planned Re-irradiation Course**: fractions and target/
    PTV dose (per-fraction or total — informational only, shown in the
    report for context, not used in the organ-dose calculation). The
    organ dose is deliberately never requested — it's solved for.
  - The "Course Breakdown" table is now explicitly read-only (data entry
    happens in Sections 1 and 2 above it) and shows previous courses plus
    the planned course *at its solved maximum dose*.
  - The "Maximum Tolerable Dose" card always refers to "the planned
    re-irradiation course" by design (its name defaults to that and is
    never auto-generated from row position/date labels like the old
    "Course 1 (prior)"/"Course 2 (current)" pattern), and now shows a new
    three-tier **PASS / WARNING / EXCEEDED** constraint status
    (`calculations.reirradiation.max_tolerable_constraint_status` — a new,
    additive, unit-tested threshold label, not a new radiobiological
    model) alongside the existing max-dose/dose-per-fraction/BED-budget/
    EQD2-budget figures.
  - **No calculation code changed.** The planned course's organ dose is
    unknown by construction, so it's passed into the *existing*,
    *unmodified* `max_tolerable_current_course()` as a `0.0` placeholder —
    safe because that function only calls `calculate_bed()` on *other*
    courses (verified by test and by direct reasoning about the existing
    code, not by inspection alone). `accumulate_courses()` is now called
    on the previous-courses list alone (for the "before the planned
    course" metrics) — the same existing function, just with a narrower
    input list, mirroring the pattern already used for Module 2's
    gap-attributable-loss decomposition.

## Status & honest limitations

Modules 1-4 are fully functional end-to-end (inputs → calculation → graphs →
interpretation → export), backed by a 70+ case pytest suite (~95% coverage
of `calculations/`) and a documented benchmark suite. This is **research and
education software**, not a certified/regulatory-cleared medical device:

- The DICOM voxelizer has known contour-handling simplifications (see above)
  and should be cross-checked against your TPS's DVH before clinical use.
- Re-irradiation recovery models are illustrative parameterizations of a
  genuinely unsettled area of the literature, not validated dose limits —
  the UI always shows the conservative no-recovery number alongside them.
- Benchmark cases are honestly labeled by provenance (mathematical identity
  vs. standard worked example) rather than over-claimed as verified
  citations to specific guideline pages.
- Suggested next steps for further hardening: expand DICOM tests against
  real (anonymized) clinical exports in addition to synthetic fixtures,
  add a formal TPS-DVH cross-validation harness, and multi-language
  (Arabic) UI strings.
