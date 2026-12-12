# Phase 2: Multimodal Scan Vision Transcription & Scholarly Apparatus

Reference guide for [`scriptorium-codex`](../SKILL.md) Phase 2 — transcribing primary witnesses directly from 300-DPI folio scans and populating scholarly apparatus registries.

---

## 1. Iron Law of Multimodal Scan Vision Over OCR

> **CRITICAL MANDATE — NEVER RELY ON EMBEDDED OCR OR `pdftotext`:**
> Even when an archival PDF embeds a hidden OCR text layer, **NEVER** rely on `pdftotext`, `pypdf`, or OCR text extraction to transcribe prose, infer semantic structure, or read mathematical notation.

Inspect every content `<NNNN>.png` folio scan **page-by-page using `read_file`** to verify:
1. **True Semantic & Rhetorical Structure**: book/chapter headings, proposition/article numbers, *enunciation* (*protasis*) vs. *analysis* / *construction* / *proof* / *porism* / *scholium* / *discussion*, marginal Bekker/Friedlein/Stephanus numbers, drop-cap initials, running headers, catchwords, signatures, and footnotes.
2. **100% Symbolic & Orthographic Fidelity**: fractions, radicals, geometric operators ($\triangle ABC$, $\angle AOB$, $\parallel$, $\perp$, $\sim$, $\cong$), primes ($A'$, $B''$, $C_1'$), subscripts ($M_1$, $X_n$), ratios, and polytonic Greek or Renaissance Latin/Italian/German/French orthography and ligatures.

---

## 2. Per-Folio Transcription (`<NNNN>.rst`) & Decision Logs (`<NNNN>.notes.rst`)

Every content folio under `resources/<edition>/` carries two paired RST files:

1. **`<NNNN>.rst` (Primary Witness Transcription)**:
   - Frontmatter metadata at top of file (`:folio:`, `:page:`, `:volume:` / `:book:`, `:section:`, `:title:`, `:language:`, `:signature:`).
   - Complete, faithful transcription of the printed witness—never brief paraphrases or silent omissions.
   - Structural markup (`.. enunciation::`, `.. assertion::`, `.. porism::`, `.. lemma::`, `.. scholium::`, `.. qed::`, footnotes `\ [#f1]_`) applied faithfully to the witness.
   - **Marginalia & Canonical Loci (Right Margin Rail — Never Demote to Footnotes)**:
     - Encode printed marginal glosses, side-headings, and figure callouts directly at their anchor position using **`:margin:\`note text\``** (inline, optional callout mark `:margin:\`* <note>\``) or **`.. margin:: [label]`** (block directive supporting `:ref:`, `:person:`, `:cite:`, `:g:`, `:math:`, or marginal figures)—never demote original marginalia to bottom footnotes (`.. [#f_..._m1]`) or stuff parenthetical `*[In the margin: ...]*` strings into prose.
     - Encode canonical paragraph/passage entry tags using **`:locus:\`tag\``** (or `:locus:\`display <anchor-id>\``); existing `**[1a1]**` / `**[I q. 84 a. 6 co.]**` paragraph tags and `.. _bekker-...:` / `.. _stephanus-...:` anchors are also automatically surfaced in the right margin rail on `:layout: book` pages.
   - *(Diagram embeds and `:g:` / `:eq:` / `:just:` interactive wiring are coordinated into `<NNNN>.rst` in [Phase 3](./03-graphics-and-wiring.md) alongside `<NNNN>.g<k>.svg` before assembly.)*
2. **`<NNNN>.notes.rst` (Mandatory Philological Decision Log)**:
   - Records every editorial decision for external scholar accountability: expanded Latin/Greek abbreviations (e.g., *q̄* → *quae*), orthographic normalizations (*u/v*, *i/j*, long *ſ* → *s*), emended printer errors, damaged/contextual readings, catchwords, quire signatures, marginalia, and cross-folio sentence continuity.

---

## 3. Common Source Registry → Book-Scoped Registers → Website Rollup

Every codex maintains **one canonical repository-root source registry** (`resources/{persons.json,citations.json,concordance.json}` using `"schema_version": "geometor.concordance.v2"`), compiled automatically during `publish assemble` (`apparatus_assemble.py` + `folio_assemble.py`) into **independent per-book registers** (`docsrc/<book>/{people,bibliography,concordance}/`) and a **site-wide union rollup** (`docsrc/{people,bibliography,concordance}/`):

1. **Canonical Root Precedence**: Repository-root `resources/persons.json` and `resources/citations.json` are the single authoritative source of truth across single-book and multi-book repositories (overriding any legacy per-book JSONs once present).
2. **Strict Bibliography vs. Concordance Boundary**:
   - **`resources/citations.json` → `<book>/bibliography/` & `bibliography/` (Authorial References)**: Contains **strictly works referenced by the author himself** (composed ≤ the treatise/author's lifetime—never anachronistic commentary). Collapse locus-level inline citations (e.g., `:cite:\`euclid:elements:XIII.1\``) to one canonical work-level record using `"aliases": [...]` and longest-stem prefix matching.
   - **`resources/concordance.json` → `<book>/concordance/` & `concordance/` (Contemporary Dialogue & Subsequent Lineage)**: Declares `"schema_version": "geometor.concordance.v2"` with `"works": [...]` classifying strictly contemporary works (`"relation_era": "contemporary"`) or subsequent lineage / modern critical editions (`"relation_era": "subsequent"`). Scope works cleanly with `"books": [...]` where appropriate, include full untruncated `"why"` context (zero `…` truncation), and verify every `"target_loci"` `{repo, doc, label, note}` docname against local `<sister>/docs/objects.inv`.
   - **`docsrc/sources/` (`.. source-directory::`)**: Houses **only primary archival witnesses, manuscript facsimiles, and edition dossiers** used for transcription/translation—never duplicate `.. _cite-*` stubs that collide with `bibliography/` or `concordance/`.
3. **Per-Book Independence & Rollup**:
   - Each book (`docsrc/<book>/`) receives only the `people/`, `bibliography/`, and `concordance/` records cited in (or `"books"`-scoped to) that book, using book-prefixed RST anchors (`<book>-person-<slug>`, `<book>-cite-<slug>`) and **book-scoped `.. backlinks::`** filtered strictly to occurrences inside `<book>/`.
   - Top-level `docsrc/{people,bibliography,concordance}/` compiles the deduplicated site-wide union with `"In This Edition"` links back to each book and cross-book backlinks. Both book-level and site-level records include standardized citations (`.. citation-formats::`), `GEOMETOR Website` links, and `In the GEOMETOR Library` locators (`:card_ref:` / `target_loci`).
4. **100% Reference Accountability (`publish audit-book --strict`)**:
   - Every `:person:` and `:cite:` role in prose, translations, footnotes, and notes MUST resolve cleanly (`unaccounted_persons: []`, `unaccounted_cites: []`, `truncated_concordance_records: []`).
5. **Glossary**: Maintain historical/mathematical terminology in `docsrc/<book>/glossary.rst` (or `resources/<book>/glossary.json`) powering `:term:` hover cards.

---

## 4. Canonical Book Publication Year Standard (`:year:`, `:year_label:`, `:edition_year:`)

Apply consistently across Book Title Pages, `citations.json`, and Press metadata:

- **`:year:`** MUST ALWAYS be a **pure signed integer** representing the **author's original composition or first-publication year**—never a modern translator/critical-edition year (e.g., Euclid's *Elements* and *Data* use `-300`, not Heath's `1926` or Menge's `1896`; Apollonius's *Conics* uses `-200`, not `1896`). Negative integers denote BCE (`-300`); positive integers denote CE (`60`, `1509`, `1596`, `1952`).
- **`:year_label:`** *(optional)*: Clean, Docutils-safe display string when distinct from the bare integer (e.g., `ca. 300 BCE`, `ca. 60 CE`, `ca. 1257–1259`, `1950–1952`). **NEVER** begin `:year:` or `:year_label:` with `c. ` (Docutils parses single-letter `c. ` as an enumerated list `<ol start="3">`)—always use `ca. `, `BCE` (never `BC`), and `CE` (never `AD`).
- **`:edition_year:`** *(optional)*: Signed integer year of the modern critical edition, translation, or facsimile witness (e.g., `1926` for Heath's *Elements*, `1896` for Menge's *Data*, `1621` for Kepler's revised *Mysterium*). Never mix modern edition years into `:year:` with `/`.
