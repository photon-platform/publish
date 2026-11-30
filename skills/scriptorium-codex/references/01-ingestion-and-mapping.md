# Phase 1: Folio Ingestion, Scan Optimization & Structural Mapping

Reference guide for [`scriptorium-codex`](../SKILL.md) Phase 1 — transforming archival source PDFs into a 100%-classified, lossless, auditable folio layer under `resources/<edition>/`.

---

## 1. Canonical Directory Architecture

```text
<repo>/
└── resources/<edition>/
    ├── pdfs/<source>.pdf               # Archival source PDF(s) (git-ignored)
    ├── structure_map.json              # 100%-classified Folio <-> Printed Page <-> Unit map
    ├── folio_map.json                  # Deterministic folio_id -> repo-relative scan/source anchor map
    ├── persons.json                    # Biographical registry (:person: hover cards & persons.rst)
    ├── citations.json                  # Bibliographic registry (:cite: hover cards & bibliography.rst)
    ├── glossary.json                   # Technical vocabulary registry (:term: hover cards & glossary.rst)
    ├── folio_reviews.json              # Vetting status managed natively by publish folio (ReviewManager)
    └── <unit_or_folios_dir>/           # e.g., folios/ or volume_I/book_i/propositions/
        ├── <NNNN>.png                  # 300 DPI lossless archival page scan (tracked in Git)
        ├── <NNNN>.rst                  # Visually verified + interactively wired folio transcription
        ├── <NNNN>.notes.rst            # Mandatory philological decision log
        ├── <NNNN>.json                 # Calibrated figure manifest (bbox, white_point, svg_file — NO py_file)
        ├── <NNNN>.g1.png               # Tightly cropped & contrast-normalized archival figure plate
        └── <NNNN>.g1.svg               # Calibrated Ink-to-Vector interactive .euclid-graphic SVG
```

---

## 2. Deterministic PDF Ingestion & Lossless Scan Optimization

1. **Render 300-DPI Archival Folio Scans**:
   ```bash
   publish folio-ingest --repo /home/phi/PROJECTS/<org>/<repo> --edition <edition> --dpi 300 --json
   ```
   *(Or call MCP `publish_folio_ingest`.)* Extracts zero-padded 4-digit `<NNNN>.png` folio scans (never keep stale `extracted_text/*.txt` OCR dumps or uncropped `extracted_graphics/` dumps in `resources/`).
2. **Optimize Scans Losslessly Before Committing to Git**:
   - Keep raw `*.pdf` files ignored in `.gitignore`; track optimized 300-DPI `<NNNN>.png` scans in Git so external scholars can audit every folio directly on GitHub:
     ```bash
     publish folio-links --repo /home/phi/PROJECTS/<org>/<repo> --optimize-scans --json
     ```
3. **Text-Only Editions (No Page Scans)**:
   - When an edition is backed by tracked `.txt`, `.xml`, or `.tex` sources under `resources/`, generate `resources/<edition>/folio_map.json` deterministically mapping each `folio_id` to exact repo-relative `resources/...#L<line>` anchors (using per-language track keys such as `"el"`, `"en"`, `"la"`, `"de"`, `"default"` when multiple language sources exist).

---

## 3. 100%-Classified `structure_map.json`

Account for **every** `<NNNN>.png` scan in `resources/<edition>/structure_map.json` so zero folios are silently skipped:

- Classify each folio explicitly by `kind`:
  - `body`: main treatise prose, definitions, enunciations, proofs
  - `frontmatter`: title pages, dedicatory epistles, prefaces, tables of contents, Roman-numeral frontmatter
  - `plate`: standalone or folding engraved/woodcut plates (e.g., Tabula III)
  - `blank`: blank versos or flyleaves
  - `archive_boilerplate`: Google Books / Internet Archive / library target sheets
  - `bound_with`: unrelated treatises bound into the same physical volume
- Visually inspect key boundary folios (title page, TOC, book/chapter openings, folding plates) via `read_file` to confirm exact `folio_id` ↔ printed `page` ↔ `unit` routing.

---

## 4. Native `publish folio` Workstation (Never Duplicate Flask Apps)

Always inspect and vet `resources/<edition>/` using the shared workstation (`FolioScanner` + `ReviewManager`, Books Hub `/` + per-book dashboards `/book/<volume>` + content-first filtering via `structure_map.json` + Folio Files strip):

```bash
publish folio --root /home/phi/PROJECTS/<org>/<repo>/resources/<edition> --port 5050
```

**Never** build custom per-repository Flask apps for folio review.
