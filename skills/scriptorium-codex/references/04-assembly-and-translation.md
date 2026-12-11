# Phases 4–5: Deterministic Assembly, Translation, Summaries & Homepage Hero Cards

Reference guide for [`scriptorium-codex`](../SKILL.md) Phases 4–5 — compiling vetted folios into de-paginated multi-track Book Codices, authoring English translations & universal summaries, curating Repo Homepage Hero Cards, and passing strict build gates.

---

## 1. Phase 4 — Deterministic Assembly (`publish assemble`)

Because graphics and interactive `:g:`/`:eq:`/`:just:`/`.. assertion::` wiring are already vetted at the folio layer in [Phase 3](./03-graphics-and-wiring.md), assembly is **100% deterministic, repeatable, and non-destructive**:

- Keep repository assembly modules under `src/<ns>/<pkg>/assemble.py` built on `photon_platform.publish.folio_assemble` (never ad-hoc `scripts/`).
- Run via first-class CLI or MCP tool:
  ```bash
  publish assemble --repo /home/phi/PROJECTS/<org>/<repo> --json
  ```
  *(Or MCP `publish_assemble`.)*
- What `folio_assemble` handles automatically:
  1. Heals cross-folio hyphenated word breaks and multi-folio (3+ page) paragraphs into seamless, unbroken reading prose, emitting all source folios in page frontmatter (`:folio:` + `:folios:`) rather than inline `.. folio::` body breaks (`emit_inline_folios=False` default).
  2. Moves all source-folio links cleanly into the Book Codex **bottom navigation bar** (`.book-footer-folios` — one clickable link per source folio for the page) while suppressing inline visual folio pills in reading prose.
  3. Provides `migrate_inline_folios_to_frontmatter(...)` to remove legacy inline `.. folio::` directives from English or primary tracks while restoring any hyphenated words broken across them.
  4. Preserves all folio-level interactive wiring (`:g:`, `:eq:`, `:just:`, `.. enunciation::`, `.. assertion::`, `.. picture::`) intact.
  5. Syncs calibrated `<NNNN>.g<k>.svg` vectors and **curated artwork `<NNNN>.g<k>.png` plates** into unit folders—automatically inverting monochrome artworks to crisp white-on-black (`invert_archival_plate`), corner-matting tonal portraits (`matte_dark_portrait`), stripping superseded routine diagram `.. picture:: *.g*.png` directives, and pruning redundant diagram `.png` files from `docsrc/`.
  6. Generates a compact, zero-table `.provenance-colophon` link block in each unit's `notes.rst` pointing to the GitHub witness directory and unit source (while individual 300-DPI scans live in `nav.book-footer-folios`).
  7. Keeps `docsrc/sources/` strictly bibliographic and reader-facing—never injecting redundant `_stats.rst.inc` build-telemetry tables above `.. source-directory::`.

---

## 1b. Narrative Sources Hub & Per-Book Source Dossiers (`docsrc/sources/`)

Every repository's `docsrc/sources/` section documents the archival witnesses and critical editions behind the work—kept **clean, crisp, and scannable** (never exposing internal build pipelines, file counts, or redundant tables duplicating `.. source-directory::`):

- **Multi-Book Repositories**: Organize witness records into one subfolder per book (`docsrc/sources/<book>/`):
  ```text
  docsrc/sources/
  ├── index.rst                  # Concise bibliographic overview + `.. source-directory::` (auto-lists book dossiers only)
  └── <book>/
      ├── index.rst              # Per-book bibliographic note + `.. source-directory::`
      └── <witness-slug>.rst     # Primary archival witness & critical edition records (`.. citation-formats::`, `.. backlinks::`)
  ```
  Because `.. source-directory::` enforces the Container Boundary Rule, `docsrc/sources/index.rst` automatically displays one card per `<book>/` folder (never leaking nested witness files), while each `docsrc/sources/<book>/index.rst` lists only that book's witnesses.
- **Single-Book Repositories**: Keep `docsrc/sources/index.rst` as the book's direct bibliographic dossier + `.. source-directory::` listing the book's witness records right below so readers avoid a redundant click.
- **Witness Card Purity & Zero Stale Counts**: Never hardcode volatile folio/unit/SVG/binding counts or duplicate the collection in a summary table. Never leave a stale `:site_url:` pointing to the repo's own homepage on local witness records (otherwise `.. source-directory::` cards redirect to the homepage instead of opening the local witness page with `.. citation-formats::` and `.. backlinks::`).

---

## 2. Compiled Book Codex Hierarchy (`docsrc/<edition>/`)

```text
docsrc/<edition>/
├── index.rst                       # Book Title Page (English, single :book_title: root, Hero Card metadata)
├── title-<lang>.rst                # Native-language Book Title Page (auto-linked English | <Language>)
├── summary.rst                     # Book-level summary (auto-detected on Book Title Page)
├── notes.rst                       # Book-level provenance & witness apparatus
└── <division>/<unit>/              # Folder-per-unit (English-first, bare companion tracks auto-registered):
    ├── index.rst                   # Primary English authorial text + co-located .. picture:: graphics
    ├── <lang>.rst                  # Assembled original witness (la.rst, el.rst, de.rst, fr.rst, it.rst, da.rst)
    ├── summary.rst                 # Universal summary & modern notation bridge (at EVERY container & leaf node!)
    ├── notes.rst                   # Provenance table, textual variants & cross-corpus links
    └── <NNNN>.g<k>.{svg,png}       # Co-located calibrated vector SVG + archival figure bitmap
```

### Canonical Hierarchy, Container Purity & Outline Rules
- **English-is-`index.rst` (Folder-Per-Unit)**: Always name the primary English track `index.rst` with bare siblings `<lang>.rst`, `summary.rst`, and `notes.rst`. `photon-platform/publish` automatically renders English-first tabs (`English · <Language> · Summary · Notes`) and auto-registers bare companion tracks—do **not** add redundant manual hidden `.. toctree::` blocks or `Parallel Reading Tracks` body lists.
- **Container Page Cleanliness**: Keep Division/Book/Chapter `index.rst` pages focused on the heading, native rubric, author's preamble (if any), and `.. collection:: :sort: order`. Place chapter synopses in `<chapter>/summary.rst` and witness provenance in `<chapter>/notes.rst`.
- **Single `:book_title:` Root**: Declare `:book_title:` ONLY on `docsrc/<edition>/index.rst` (never on sub-books or chapters).
- **Automatic Full-Book Outline**: Every `:layout: book` codex automatically generates `<edition>/outline.html` and the header/footer Outline drawer. Never hand-write duplicate bulleted TOCs above `.. collection::`.

---

## 3. Phase 5 — Translation, Universal Summaries & Studies Separation

- **English Primary Track (`index.rst`)**: For non-English originals, translate faithfully **in the author's own voice** (first-person prose, direct definitions, enunciations, constructions, demonstrations), carrying forward the exact `:g:`, `:eq:`, `:just:`, `:person:`, `:cite:`, and `:term:` bindings verified at the folio layer. **STRICTLY FORBIDDEN** on primary tracks: third-person meta-commentary (*"In Chapter I, Kepler states..."*), injected code identifiers, or embedded interactive `<iframe>` studios.
- **Universal `summary.rst` at EVERY Node**: Place a `summary.rst` on **every** container node (Book Title Page, Books/Libri/Parts/Chapters) and every leaf unit—explaining the principle clearly, linking forward/backward concordances, and pointing to `geometor.model` studies.
- **Keep the Books to the Books (`docsrc/studies/`)**: House interactive 3D CAD studios, Web Audio labs, and modern modeling investigations in top-level `docsrc/studies/` cross-linked from `summary.rst`, `notes.rst`, and `concordance.rst`.

---

## 4. Repo Homepage Hero Book Cards (`docsrc/index.rst`)

Wire every compiled book onto the repository homepage using the unified `publish v0.7.1+` hero card standard (see also [`publish`](../../publish/SKILL.md)):

1. **Curate Book Root Frontmatter (`docsrc/<edition>/index.rst`)**:
   ```rst
   :type: book
   :layout: book
   :book_title: The Cosmographic Mystery
   :book_subtitle: Prodromus Dissertationum Cosmographicarum (1596 / 1621) — Johannes Kepler
   :author: Johannes Kepler
   :year: 1596
   :edition_year: 1621
   :kicker: Tübingen · 1596 · Preface & 23 Chapters · 194 Folios · 4 Tracks
   :description: Concise 1–2 sentence card synopsis.
   :card_image: mysterium_cosmographicum/cap_02/0034.g1.png
   :media_style: dark-plate
   ```
   Use `:media_style: dark-plate` for assembly-inverted white-on-black PNG plates (zero CSS double-inversion in dark mode; automatic light-mode/print re-inversion), `:media_style: vector` for `.svg` heroes, and `:media_style: inverted-plate` only for legacy un-inverted ink-on-paper PNGs. Mark key chapters/propositions with `:featured: true` (or integer priority `:featured: 1`) so highlight links bubble automatically onto the Book Card.
2. **List Books on `docsrc/index.rst` via `.. card::` + `:layout: hero`** (never raw HTML or bespoke hero containers):
   ```rst
   .. card:: mysterium_cosmographicum/index
      :layout: hero
      :highlights: Chapter I <mc-cap_01-en>, Tabula III 3D Studio <mysterium-3d-studio>
   ```

---

## 5. Strict Build & Compliance Verification Gate

Run all three offline checks via CLI (`--repo <abs_path>`) or `publish` MCP:

```bash
publish folio-links --repo /home/phi/PROJECTS/<org>/<repo> --json
publish audit-book --repo /home/phi/PROJECTS/<org>/<repo> --strict --json
publish build --repo /home/phi/PROJECTS/<org>/<repo> --jobs 4 --json
publish epub --repo /home/phi/PROJECTS/<org>/<repo> --strict --json
publish epub-check /home/phi/PROJECTS/<org>/<repo>/docs --json
```

Confirm 100% resolved folio badges/directives, zero `audit-book --strict` defects, zero Sphinx errors, zero strict EPUB 3 / Play Books conformance errors (`publish epub-check`, plus W3C `epubcheck` when installed), MathJax v4 click-to-zoom (`mathjax4_config` inherited from `global_conf`), English-first reading tabs, and populated record-based `people/`, `sources/`, `bibliography/` (strictly in-text references with English-default `.. backlinks::`), and `glossary` indices.
