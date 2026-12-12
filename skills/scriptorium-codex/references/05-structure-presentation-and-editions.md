# Multi-Format Content Structure & Presentation (Web · EPUB 3 · Print PDF)

Reference guide for [`scriptorium-codex`](../SKILL.md) — capturing the editorial, typographic, and structural discipline established across *Foundations of Geometry* (Hilbert) and *Harmonices Mundi* / *Mysterium Cosmographicum* / *Strena* (Kepler) so every GEOMETOR Codex reads cleanly across **Web, EPUB 3, and Print PDF**.

---

## 1. Source-First Assembly Law (Zero Direct `docsrc/` Edits)

- **Edit only at the source root (`resources/<edition>/` or `src/<pkg>/assemble.py`)**: All `:subtitle:`, `:excerpt:`, `:canonical_id:`, `:card_image:`, `:folios:`, prose translations, witness transcriptions, annotations, and container metadata live in `resources/` and compile deterministically into `docsrc/`.
- **Never patch generated `docsrc/` files by hand**: Re-run `publish assemble --repo <repo>` after source edits and verify idempotency with `publish assemble --check --json` (`"diffs": []`).
- **Maintain per-language collections**: When a book offers parallel language editions (e.g., German/Townsend in Hilbert, Latin in Kepler), register dedicated container collections (`de.rst`, `la.rst`, `title-<lang>.rst`) so navigating a foreign track stays inside that language hierarchy cleanly.

---

## 2. Title, `:subtitle:` & `.. rubric::` Hierarchy (Zero Redundancy)

- **Keep `<h1>` crisp and structural**: Use concise canonical headings (`Chapter I`, `§ 1`, `Definition I`, `Proposition IV`) rather than cramming long enunciations or subtitles into `<h1>`.
- **Promote substantive meaning into `:subtitle:`**: Every chapter, definition, axiom, corollary, and proposition MUST carry a `:subtitle:` stating the defined term, topic, or concise enunciation (for example, *Congruence of Plane Figures* under `Definition I` or *Betweenness and Linear Order* under `§ 3`).
- **Keep historical native headings in `.. rubric::`**: Reserve `.. rubric::` for the original Latin/German/Greek title line so English `<h1>` + English `:subtitle:` + native `.. rubric::` never repeat the same phrase twice.
- **Inspect generated outputs**: Check rendered HTML, EPUB, and PDF together to guarantee zero duplicate headings, duplicated captions, or echoed subtitles.

---

## 3. Meaningful Print & Digital Tables of Contents

- **Lead with the substance in print TOCs (`codex_print.py`)**: Raw lists of `Definition I`, `Definition II`, …, `Definition XIII` are uninformative. Pair each entry with its `:subtitle:` topic/term/enunciation, and diminish the structural type label (`DEF. I`, `PROP. IV`, `CH. I`, `COR. XLVIII`, `AX. XXII`) into a subtle left-gutter label.
- **Avoid WeasyPrint negative `text-indent` on `<a>` with `leader()`**: WeasyPrint miscomputes line width when negative `text-indent` sits directly on an `<a>` bearing `::after { content: leader('.') target-counter(...); }`, causing page numbers to collide with text. Place `.toc-type` as an absolutely positioned sibling inside `<li class="toc-row-typed">` (`padding-left` gutter + `text-align: left !important;`).

---

## 4. Author-Voice Excerpts, Clean Cards & Honest Thumbnails

- **Excerpts (`:excerpt:`) belong in the author's voice**: Write a concise 1–2 sentence phrase expanding the thesis as the author would state it—**never** meta-commentary (`"In this chapter, Kepler discusses..."`).
- **Ditch track-pill clutter on collection cards and outlines**: Remove redundant per-card language pill lists (`excerpt-tracks`) and unit `card-tag` pills; readers switch tracks inside the page bar or browse language-track collections.
- **Honest thumbnails only**: Never synthesize or borrow a fallback SVG/figure from a neighboring proposition on imageless sections (`_CHAPTER_FALLBACK_SVG` anti-pattern). Exclude editorial tracks (`summary`, `notes`, `commentary`, `heath`, `lines`, `relations`, `code`, `video`, `folio`, `apparatus`) when bubbling representative figures.
- **Compact EPUB collection rows**: In reflowable EPUBs, render collection items cleanly as compact horizontal rows with a modest right-aligned thumbnail (`max-width: 4.6em`) so mobile readers see 4–6 chapters per screen without giant card chrome.
- **Slug-safe `:card_image:` resolution**: Book roots and sections inside multi-book repositories often write `:card_image: <book_slug>/...`. `publish` strips the active book-slug prefix automatically during single-book EPUB builds so thumbnails resolve cleanly.

---

## 5. Cross-Track Structural Parity & Geometric Typography

- **1:1 structural parity across language tracks**: Match headings, paragraph breaks, calibrated SVGs, footnotes, and inline `:g:` geometric references across `index.rst` (English) and every native witness (`la.rst`, `de.rst`, `el.rst`, …) and historical translation (`townsend.rst`).
- **Upright bold sans-serif for geometric labels everywhere**: Render `:g:` tokens (`.geom-ref`, `.g-token`, `.geom-interactive-ref`) and SVG `.geom-label` text strictly in upright bold sans-serif (`Fira Sans Condensed` / `Fira Sans`, `font-weight: 700`, `font-style: normal`) across Web, EPUB 3, Print PDF, and `.euclid-graphic` generators—never italicized serif.
- **Canonical InterSphinx Euclid links & complete apparatus**: Link every reference to Euclid's *Elements* or *Data* (`euclid:...`), register every person cited in prose or footnotes under `people/`, bibliography entries under `bibliography/`, and terms under `glossary.rst`.
- **Footer-only folio provenance**: Declare source folios in frontmatter `:folios:` (driving bottom-bar links and `notes.rst` GitHub provenance tables) rather than inline `.. folio::` interruptions inside reading prose.

---

## 6. All-Form-Factors Build Gate (Web · EPUB 3 · Print PDF) & Governance

Every content or graphic change MUST be assembled from source (`publish assemble`) and build-tested across **ALL THREE form factors** before sign-off:

- **One-Word Imprint Series & Automated Covers (`shelf.yaml`, `epub_cover.py`)**:
  - Use plain-English single-word series titles mapped to the 5 mineral spine palettes: `Classics` (`fontes`), `Foundations` (`noetica`), `Constructions` (`synthesis`), `Nature` (`natura`), `Systems` (`architectura`).
  - `publish epub` automatically synthesizes `1600×2560` RGB JPEG covers using sturdy `NotoSerif-Bold` typography, auto-handles already-inverted `dark-plate` PNGs and CSS-baked `.svg` art, and stages `_static/medallion.png` above `<h1>` on `index.xhtml` with EPUB 3 `landmarks` in `nav.xhtml`.
- **Zero Developer Leakage, Clean Headings & Copyright Firewalls**:
  - Never allow internal status placeholders (`transcription_blocked: true`, `TODO`, draft instructions) to leak into Web, EPUB, or Print reader tracks (`en/`, `folios/`, `docs/`).
  - Never embed raw `:math:` directives inside `glossary.rst` section headings (use clean Unicode so EPUB `nav.xhtml` and Print TOCs never print raw LaTeX).
  - Maintain strict copyright firewalls in both `resources/sources_manifest.json` and public prose (`docsrc/about/index.rst`) — cite only verified public-domain witnesses and exclude copyrighted modern translations.
- **Author-Spirit & Specialist Consistency**:
  - Write and enrich editions embodying the author's own intellectual curiosity and constructive intent (*imagine if Kepler, Hilbert, Pacioli, Dürer, or Euler had a computer!*), pairing historical fidelity with exact `geometor.model` proofs, interactive SVGs, 3D models (`geometor.polyhedra` / IngeTrazo / Blender), and `photon-platform/studio` (`2560×1440` QHD) video companions.
  - Keep shared tooling unified: use `publish folio-compare`, `publish assemble`, `publish epub`, and `geometor.press codex-pdf` rather than inventing per-repo scripts.

### Form-Factor Verification Commands

1. **Source Assembly & SVG Verification**:
   - `publish folio-compare --repo <repo> --out-dir /tmp/folio_compare_<repo>` (visually inspect 3-panel diffs via `read_file`)
   - `publish assemble --repo <repo>` then `publish assemble --repo <repo> --check` (`"diffs": []`)
   - `publish folio-links --repo <repo>` & `publish audit-book --repo <repo> --strict`
2. **Web Build**:
   - `publish build --repo <repo> --jobs 4 --json` (`"ok": true`)
3. **EPUB 3 / Google Play Books Build (`publish epub --strict` & `publish epub-check`)**:
   - Pre-renders TeX math to self-contained inline SVGs (`render_math_svg.cjs` with stripped IDs for strict XML `NCName` safety), stages only `epub.css` + `geometor-svg.css`, strips duplicate `.toctree-wrapper` / companion `toctree-l1` bullet lists from body pages, embeds `urn:uuid:` `dc:identifier`, compact top+bottom `← Prev` / `Contents` / `Next →` buttons (bearing un-double-escaped hover `title` and `aria-label` attributes), `landmarks`, book-scoped Back Matter (`people/`, `bibliography/`, `concordance/`, `sources/`), and commit-stamped OPF + `index.xhtml` edition colophon (`geometor.<pkg> vX.Y.Z (<sha>)`, `photon_platform.publish vX.Y.Z`).
   - Require `0` errors in `publish epub --repo <repo> --strict` / `publish epub-check`.
4. **Print PDF Build (`geometor.press codex-pdf`)**:
   - Run `/home/phi/PROJECTS/geometor/.venv/bin/python -m geometor.press codex-pdf --repo <repo> --book <book> --format trade --output /tmp/codex_pdf_<repo>/<book>_trade.pdf` (plus `--format bilingual` or `quarto`), then verify `pdfinfo` page count and render sample TOC/figure/prose pages via `pdftoppm -png` + `read_file` (confirming fresh chapter page breaks, indented book paragraphs, bottom footnotes, wide-margin table containment, `--geom-fg` SVG print contrast, full backmatter, and the p. 4 Colophon source version/commit stamp).
5. **Rollup-Before-Build Provenance Discipline (`--force` for Iteration Drafts)**:
   - Always assemble, audit (`--strict`), build HTML (`0` warnings), pass `pytest`, bump `__version__` / `CHANGELOG.rst`, and **commit & tag (`vX.Y.Z`) the source repository BEFORE minting release EPUBs or Print PDFs**.
   - Both `publish epub` and `geometor.press codex-pdf` enforce a clean-working-tree guard by default—alerting if uncommitted source changes remain—and require `--force` for iteration test builds (which stamps `-dirty` into provenance).
6. **Multi-Book Source-First Wiring & Test Scopes**:
   - Every book root (`structure_map.json` / `<book>/index.rst` / `<book>/title-*.rst`) MUST link to book-scoped `people/index`, `bibliography/index`, `concordance/index`, `glossary` and declare them in hidden backmatter `toctree` blocks.
   - Register all referenced sister repositories in `docsrc/conf.py` using local `docs/objects.inv` with HTTPS fallback so cross-corpus `:external+<repo>:doc:` links build offline with `0` Sphinx warnings.
   - Exclude assembled `people/`, `bibliography/`, `concordance/`, and `sources/` subdirectories in repository `tests/test_title_parity.py` and `tests/test_assemble.py` edition-parity checks.

---

## Unified Summary Style & Heath-Style Print Integration

Keep the four reader layers cleanly separated:
- **`:excerpt:`**: One author-voice sentence (~15–25 words) used in cards, TOCs, and social previews.
- **Primary track (`index.rst`)**: Complete text strictly in the author's own voice.
- **Summary track (`summary.rst`)**: 1–2 concise editorial paragraphs (~60–150 words; plus optional compact coordinate table or 2–4 structured points for dense sections) explaining what is established, the geometric mechanism, and its role in the treatise. Never emit redundant rubrics, `"Section Overview"` filler headings, or `"In this chapter, X states..."` openings.
- **Print integration (`codex-pdf --summaries auto|inline|appendix|none`)**:
  - `trade` and `bilingual` default to **`inline`** (Heath-style `SYNOPSIS` box set beneath each chapter in smaller type with a thin top rule and left ochre rule).
  - `quarto` defaults to **`appendix`** (`Analytical Synopsis` in Back Matter with live coordinated `p. N` back-references).

---

## Local Book-Bound People, Bibliography & Concordance Record Hub

Every `:person:` and `:cite:` reference in book prose must resolve first to a **local record page bundled inside the book** (`<book>/people/<slug>`, `<book>/bibliography/<slug>`, or `<book>/concordance/<slug>`), with hover `title` tooltips and zero off-book leaks inside EPUB 3 (EPUB staging automatically strips `<book>-` anchor prefixes so alias and locus-qualified targets resolve inside single-book EPUBs identically to HTML):
1. **Short Description**: Who the authority is or what the work contains and its historical/structural role in this book (`Authorial Reference` vs. `Contemporary Dialogue` / `Subsequent Lineage`).
2. **Passages in This Book**: Automated section backlinks (`.. backlinks::` scoped to `<book>/`) pointing to internal English-track occurrences.
3. **In the GEOMETOR Library / Website**: Clean `.geometor-library-locator` and `GEOMETOR Website` links showing exact GEOMETOR series, sister loci (`target_loci`), and outward InterSphinx destinations (`Open Edition in GEOMETOR Press ↗`) so readers know where the authority or work lives in the library before leaving the book.

