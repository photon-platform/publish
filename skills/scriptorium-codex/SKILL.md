---
name: scriptorium-codex
description: >-
  End-to-end Digital Scriptorium Book Codex (:layout: book) runbook for
  archival folio ingestion, multimodal scan vision transcription, Ink-to-Vector
  .euclid-graphic SVG calibration, folio-level interactive wiring, deterministic
  publish assemble compilation, English translation, and homepage hero cards.
---

# Digital Scriptorium & Book Codex Workflow (`scriptorium-codex`)

Authoritative lifecycle router for developing scholarly multi-track **Book Codices (`:layout: book`)** powered by `photon-platform/publish`.

> **Progressive Disclosure**: Read **only** the phase reference file(s) under `references/` matching your active task so subagent context stays lean and focused.

---

## 1. End-to-End Book Production Lifecycle

| Phase | Activities | Reference Guide |
| :--- | :--- | :--- |
| **1. Ingestion & Structural Mapping** | Render 300-DPI `<NNNN>.png` scans (`publish folio-ingest`), optimize PNGs losslessly (`publish folio-links --optimize-scans`), generate `folio_map.json`, and classify 100% of folios in `structure_map.json`. | [`references/01-ingestion-and-mapping.md`](./references/01-ingestion-and-mapping.md) |
| **2. Vision Transcription & Apparatus** | Page-by-page multimodal vision reading (`read_file` on `<NNNN>.png`), faithful original-language `<NNNN>.rst` + `<NNNN>.notes.rst` philological decision logs, canonical repo-root `resources/{persons.json,citations.json,concordance.json}` (`v2`, separating authorial Bibliography from contemporary/subsequent Concordance), and `:year:` metadata. | [`references/02-transcription-and-apparatus.md`](./references/02-transcription-and-apparatus.md) |
| **3. Graphics, SVG & Folio-Level Wiring** | Register figure `bbox`/`white_point` in `<NNNN>.json`, crop normalized `<NNNN>.g<k>.png`, calibrate 4-step `.euclid-graphic` `<NNNN>.g<k>.svg` (`>= 95%` overlap), wire `:g:`, `:eq:`, `:just:`, `.. enunciation::`, `.. assertion::`, and `.. picture::` **directly into `<NNNN>.rst`**, and vet side-by-side in `publish folio` **before assembly**. | [`references/03-graphics-and-wiring.md`](./references/03-graphics-and-wiring.md) |
| **4. Deterministic Assembly & 5. Translation / Homepage Cards** | Run `publish assemble` (non-destructive compilation preserving all folio-level wiring intact), author direct-voice English `index.rst` + universal container/leaf `summary.rst`, wire repo homepage `.. card:: <book>/index` (`:layout: hero`), and pass `publish audit-book --strict` + `publish build`. | [`references/04-assembly-and-translation.md`](./references/04-assembly-and-translation.md) |
| **5b. Multi-Format Presentation (Web · EPUB 3 · Print PDF)** | Enforce `:subtitle:` + `.. rubric::` hierarchy, meaningful print TOCs, author-voice `:excerpt:`s, upright bold sans-serif `:g:` labels, cross-track parity, honest thumbnails, and strict `publish epub --strict` / `publish epub-check` zero-error gates. | [`references/05-structure-presentation-and-editions.md`](./references/05-structure-presentation-and-editions.md) |

*(Phase 0 Research/Scaffolding is owned by `clerk` / `clerk-branch`; optional Phase 6 Symbolic Proofs & Studies is owned by `geometer` / `geometor-construct`; Phase 7 Release/Broadcast is owned by `publish` → `studio` → `clerk-rollup`.)*

---

## 2. Non-Negotiable Universal Invariants

1. **Multimodal Scan Vision Over OCR**: Never rely on `pdftotext`, `pypdf`, or embedded PDF OCR layers for transcription, semantic structure, formulas, primes, subscripts, or Greek/Latin orthography. Inspect 300-DPI `<NNNN>.png` scans directly via `read_file`.
2. **Folio-First Single Source of Truth & Full Source Assembly (`publish assemble`)**: Perform graphic calibration and interactive RST wiring (`:g:`, `:eq:`, `:just:`, `.. enunciation::`, `.. assertion::`, `.. picture::`) **at the folio layer (`resources/<edition>/.../<NNNN>.rst`)** vetted in `publish folio`, and declare every Book Root and Chapter/Part/Section `.. collection::` container in `resources/<edition>/structure_map.json["collections"]` (or `sync_collection_containers` in `assemble.py`). Every book is **assembled completely from source (`resources/<edition>/`) every time via `publish assemble`**—including all `.. collection::` container pages—as an explicit, separate step before `publish build`.
3. **Strict Content / Code Separation**: Never embed `.. py_file::` Python construction scripts inside historical/philosophical editions (`euclid`, `pacioli`, `hoenen`, `kepler`, `altshiller-court`, `aristotle`, `aquinas`, `proclus`, `hilbert`, `bertrand-russell`) or `<NNNN>.json` manifests. Executable SymPy models belong in `src/` / constructive packages or `docsrc/studies/`.
4. **Iron Law of Track Purity & Our Own Semantic Translation**:
   - **Primary Paper Scans & Original Graphics**: Every treatise since the Renaissance should be backed by a scanned primary-source paper copy (`<NNNN>.png`) so original geometric figures and woodcuts/plates are faithfully captured.
   - **Original-language tracks (`la.rst`, `el.rst`, `de.rst`, `fr.rst`, `it.rst`, `da.rst`)**: complete primary-witness transcription—never paraphrases or injected modern tokens.
   - **English primary track (`index.rst`)**: our own GEOMETOR semantic translation speaking directly in the author's voice (wired with `:g:`, `:eq:`, `:term:`, `:person:`, `:cite:`, and InterSphinx links to `geometor/euclid`)—never third-person meta-commentary (*"In Chapter I, Kepler states..."*) or embedded `<iframe>` studios. Historical public-domain translations (e.g., Townsend 1902, Heath 1908) may inform us and live on an explicit companion track (e.g., `townsend.rst`), while `index.rst` carries our own semantic translation.
   - **Summaries (`summary.rst`) & Notes (`notes.rst`)**: place `summary.rst` at **every** container and leaf node; keep textual variants and GitHub folio provenance tables in `notes.rst`; isolate modern CAD/audio/modeling labs in `docsrc/studies/`.
5. **Collections Over Contrived TOCs & Canonical Euclid InterSphinx Links**:
   - Navigate book hierarchies exclusively through `.. collection::` with curated `:excerpt:` descriptions and thoughtfully chosen chapter/section graphics (`:card_image:` / `:featured_image:` / calibrated `.euclid-graphic` SVG). Remove contrived manual TOCs (`.toc-outline`, bullet link lists duplicating `.. collection::`); preserve ONLY authentic printed historical Tables of Contents actually present in the source book.
   - Link every reference to Euclid's *Elements* and *Data* consistently to canonical `geometor/euclid` InterSphinx targets (`:ref:`Euclid I.47 <euclid:i.47>`` in prose, `:just:`(B. 1. pr. 47.) <euclid:I.47>`` in proofs).
6. **Single-Repository Fence**: Operate strictly inside the assigned codex repository; invoke `publish` strictly via CLI (`--repo <abs_path>`) or `publish` MCP tools.
