# Phase 3: Graphics Capture, Ink-to-Vector SVG Calibration & Folio-Level Interactive Wiring

Reference guide for [`scriptorium-codex`](../SKILL.md) Phase 3 — capturing archival plates, calibrating interactive `.euclid-graphic` SVGs, and wiring interactive RST roles **directly inside `<NNNN>.rst` folios vetted in `publish folio` BEFORE Phase 4 assembly** (matching [euclid/.../0255.rst](file:///home/phi/PROJECTS/geometor/euclid/resources/heath/volume_I/book_i/propositions/0255.rst)).

---

## 1. Archival Folio Crops vs. Curated Artworks & Vector-First Codex

Every original woodcut, copperplate, marginal sketch, folding plate, and geometric figure MUST be registered in `<NNNN>.json` (NO `py_file` entries!) and kept in `resources/<edition>/folios/` as an archival black-ink-on-paper crop (`<NNNN>.g<k>.png`) for verification & Ink-to-Vector calibration.

- **Routine geometric constructions** (`"type": "diagram"`, `"publish_png": false`): pair with a calibrated theme-adaptive interactive SVG (`<NNNN>.g<k>.svg`) — during `publish assemble`, `docsrc/` publishes **only the vector SVG** (stripping superseded `.g<k>.png` embeds and pruning stale `.g<k>.png` copies from `docsrc/`).
- **Exceptional works of art** (`"type"` in `artwork | plate | engraving | woodcut | ornament | score | title_page | plate_sheet | portrait`, `"publish_png": true`): carried into `docsrc/` by `publish assemble` and automatically inverted to crisp **white-on-black** (`invert_archival_plate`) for our default dark theme (set `"invert_png": false` on tonal portraits and polychrome plates so faces/colors keep natural polarity with transparent corner matting).
- **Zero Sketch/Trace SVGs & Real 3D Polyhedra Rendering (Non-Negotiable)**:
  - **NEVER attempt to "sketch" or raster-trace an archival graphic into SVG** (no Hough-line fragment dumps, no edge-detector polylines, no hand-sketched outlines of woodcuts, engravings, folding plates, or musical scores). For pure archival artworks, leave `"svg_file": ""` and present the crisp inverted/matted art plate PNG (`:class: archival-plate`).
  - **2D Geometric Constructions**: ALWAYS produce genuine mathematical vector constructions using clean geometric primitives (circles, lines, 3-vertex segments, exact regular polygons, arcs, labeled vertices) — even when parametrically fitted to the figure's proportions.
  - **3D Solids & Polyhedra**: NEVER draw hand-sketched 2D SVG approximations of 3D solids — render real 3D projections using **`geometor.polyhedra`** (`build_catalog_solid` + `geometor.polyhedra.render.svg3d.render_solid_svg`, or `ingetrazo`), paired with the inverted archival engraving where appropriate.

---

## 2. 4-Step Ink-to-Vector `.euclid-graphic` SVG Calibration

Excellent vector capture is a hallmark of GEOMETOR editions. **Never fabricate schematic approximations** or bake modern titles, captions, or explanatory equations inside `<svg>` canvases. Keep archival pixel-calibrated plates (`resources/<edition>/folios/<NNNN>.g<k>.svg`, `data-coord-space="pixel"`) cleanly separated from exact symbolic `geometor.model` constructions (`data-coord-space="math"` in `src/` / `docsrc/studies/` / `_static/constructions/`).

1. **Step 1 — Tight Diagram Crop, `diagram_bbox` & Ink Extraction**:
   - Measure exact bounding box `bbox: [x, y, w, h]` directly from `<NNNN>.png` via `read_file` and record in `<NNNN>.json` with paper background `white_point`. Exclude figure numbers (`Fig. 12.`), running headers, neighboring diagrams, and paper margins from routine diagram crops.
   - For multi-zone full-page folding plates whose archival PNG preserves printed legends (`publish_png: true`), add an optional `"diagram_bbox": [x, y, w, h]` (coordinates relative to `<NNNN>.g<k>.png`) in `<NNNN>.json` so `publish folio-compare` scores the pure-geometry SVG cleanly against the diagram sub-region without cropping the historical legends off the archival image.
   - Threshold paper background (using `white_point` / adaptive 85th-percentile paper normalization for aged/grey paper) to isolate historical ink pixels and extract exact pixel coordinates of line intersections, circle centers/radii, and printed vertex labels.
2. **Step 2 — `<svg class="geometor-svg euclid-graphic">` Contract & `<defs>` Tick Infrastructure**:
   - Root attributes: `class="geometor-svg euclid-graphic"`, `data-coord-space="pixel"` (calibrated archival print graphics; live SymPy/`geometor.explorer.render` constructions use `data-coord-space="math"`), `data-graphic-id="<NNNN>.g<k>"`, `data-folio="<NNNN>"`, `data-graphic="g<k>"`, tight `viewBox` + matching `width`/`height` aligned to the scan crop's exact aspect ratio (`Aspect Δ% <= 2%`).
   - Use unified `--geom-*` tokens (`--geom-fg`, `--geom-bg`, `--geom-accent`, `--geom-assert`, `--geom-coincide` via `geometor-svg.css`, with `@media (prefers-color-scheme: dark)` when standalone). Render geometric `.geom-label` text strictly in **upright bold sans-serif** (`Fira Sans Condensed` / `Fira Sans`, `font-weight: 700`, `font-style: normal` — never italic serif or baked-in modern titles/subtitles).
   - **Zero Inline `<script>` & Strict XML NCName IDs**: Never embed executable `<script>` blocks inside `.svg` files (`GeometorStage` + `geometor_interactive.js` adopt all diagrams externally; only optional `<script type="application/json" class="geometor-model-data">` payloads are permitted), and never put colons (`:`) or illegal characters inside `id="..."`.
   - Include `<defs>` with midpoint equality markers `#geom-tick-1`, `#geom-tick-2`, and `#geom-tick-3` (`viewBox="-6 -6 12 12"`, `orient="auto"`, `markerUnits="userSpaceOnUse"`).
   - Organize elements in the **canonical Explorer 5-layer paint order (bottom → top)** using `data-layer` attributes (with legacy `#id` mirrors):
     1. `<g data-layer="graphics" id="graphics">` (polygons, wedges, segments)
     2. `<g data-layer="highlights" id="highlights" style="pointer-events: none;">` (`.geom-overlay`, `.geom-ang-arc`)
     3. `<g data-layer="elements" id="elements">` (lines, circles, arcs)
     4. `<g data-layer="points" id="points">` (vertex dots)
     5. `<g data-layer="labels" id="labels">` (letter labels)
3. **Step 3 — 3-Vertex Midpoint `<path>` & Canonical `data-ref` Attributes**:
   - **3-Vertex Straight Paths**: Write every segment and `#highlights` `.geom-overlay` segment as `d="M x1 y1 L mx my L x2 y2"` where `(mx, my) = ((x1+x2)/2, (y1+y2)/2)`—never 2-point `<line>`—so CSS `marker-mid: url(#geom-tick-1..3)` places equality ticks at the exact midpoint.
   - **3-Vertex Angle Arcs**: Pair every angle `.wedge` with a `.geom-ang-arc.geom-overlay` open 2-arc `<path d="M x1 y1 A r r 0 0 sf mx my A r r 0 0 sf x2 y2">` split at the exact angular midpoint.
   - **Canonical `data-ref` Identifiers**: Use clean alphanumeric point IDs without underscores (`A`, `B`, `M1`, `A0`) and canonical GEOMETOR tokens:
     - Point: `data-ref="A"`
     - Segment: `data-ref="/ A B /"`
     - Line: `data-ref="[ A B ]"`
     - Circle: `data-ref="( A B )"` (center `A`, radius point `B`) with `data-aliases="( B C D )"` for 3-letter classical circle names
     - Angle: `data-ref="< B A C )"` (vertex `A` in middle)
     - Polygon: `data-ref="< A B C >"`
4. **Step 4 — Canonical `publish folio-compare` Gate (`>= 95%`) & Visual Inspection**:
   - Always run the shared comparison tool (`publish folio-compare --repo <repo> --out-dir /tmp/folio_compare_<repo>`) rather than writing ad-hoc scripts.
   - Require **`>= 95%` stroke-to-ink precision (`SVG->Scan`)**, **`<= 2%` aspect-ratio delta**, and **zero structural warnings** (layers, scripts, colon IDs, italic labels).
   - Inspect the generated 3-panel `Scan | SVG | Registered Diff` composites alongside `<NNNN>.g<k>.png` via `read_file` to catch mirrored/rotated figures, missing peripheral geometry, wrong polygon vertex counts, or uncaptured **inscribed plate text, legends, tables, and marginal callouts**.
   - Transcribe and translate **all** printed text, legends, keys, and inscriptions directly on plates/Tabulae into both the folio RST and English track, wiring every point/segment/arc bidirectionally with `:g:`, `:eq:`, and `:just:` (note: bare `:g:` tokens without `<target>` preserve primes, subscripts, parentheses, and Greek letters intact via `parse_geom_role_text`).

---

## 3. Folio-Level Interactive RST Wiring (BEFORE Assembly)

Wire `.. picture::` and interactive roles directly into the vetted folio `<NNNN>.rst` so `resources/<edition>/` stays the **single source of truth** verified side-by-side inside `publish folio` before deterministic Phase 4 assembly:

```rst
:folio: 0255
:page: 241
:book: I
:section: propositions
:title: Proposition 1

PROPOSITION 1.
--------------

.. enunciation::

   On a given finite straight line\ [#f1]_ to construct an equilateral triangle.

.. picture:: 0255.g1.svg
   :alt: Proposition 1 figure

With centre :g:`A <0255.g1:A>` and distance :g:`AB <0255.g1:/ A B />` let the circle
:g:`BCD <0255.g1:( B C D )>` be described; :just:`[Post. 3] <I.post.3>`

.. assertion:: [Def. 15] <I.def.15>

   :g:`AC <0255.g1:/ A C />` is :eq:`equal <0255.g1:/ A C / = 0255.g1:/ A B />` to :g:`AB <0255.g1:/ A B />`.
```

- **Strict `.. picture::` Options**: Use only `:alt:`, `:caption:`, and `:class:` (never `:width:`, `:name:`, `:align:`, or `.. py_file::`).
- **Geometric Roles** *(bind `:g:` strictly to real printed diagram labels—never inject synthetic modern tokens into historical prose)*:
  - `:g:` — Bidirectional text ↔ SVG hover/click highlight (use display mapping ``:g:`A' <0042.g1:A1>` `` or ``:g:`M_{01} <g1:M01>` `` for primes/subscripts).
  - `:eq:` — Highlights equal segments or angles in `--geom-assert` green and activates `#geom-tick-1..3` midpoint tick markers across `=` chains.
  - `:just:` — Renders justification links resolved locally or via `intersphinx` (`euclid`, `elements`). Bracketed step justifications (`[Post. 3]`, `[Def. 15]`, `[I. 4]`) and `.. assertion::` / `.. subclause::` justifications automatically float into the right margin rail; unbracketed prose citations stay inline.
- **Right-Margin Loci & Marginalia**:
  - `:locus:` — Floats canonical paragraph/passage tags (e.g. Purple Numbers, Bekker, Stephanus, Summa loci) into the right margin rail as clickable `#anchor` permalinks (existing `**[tag]**` lead-ins and `bekker-`/`stephanus-` anchors are auto-promoted).
  - `:margin:` / `.. margin::` — Floats original printed marginalia cleanly into the right margin beside their anchor line instead of demoting them to bottom footnotes (inline `:margin:\`note\`` or `:margin:\`* <note>\``; block `.. margin:: [label]` for rich RST roles/math/figures).
- **Structural Directives**: `.. enunciation::`, `.. assertion:: [just]`, `.. subclause:: [just]`, `.. step:: <kind> [just]`, `.. signature:: <kind>`, `.. porism::`, `.. lemma::`, `.. scholium::`, `.. qed::`, `.. folio:: <id>`, `.. margin:: [label]`, `.. collapse:: <title>`.
- **Scholarly Apparatus Roles**: `:person:` (`persons.json`), `:cite:` (`citations.json`), `:term:` (`glossary.json`).
- **Vet in `publish folio`**: Confirm every interactive highlight, graphic crop, and folio transcription in `publish folio` and record review status in `folio_reviews.json` before running Phase 4 assembly.
