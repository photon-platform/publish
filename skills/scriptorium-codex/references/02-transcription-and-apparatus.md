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
   - *(Diagram embeds and `:g:` / `:eq:` / `:just:` interactive wiring are coordinated into `<NNNN>.rst` in [Phase 3](./03-graphics-and-wiring.md) alongside `<NNNN>.g<k>.svg` before assembly.)*
2. **`<NNNN>.notes.rst` (Mandatory Philological Decision Log)**:
   - Records every editorial decision for external scholar accountability: expanded Latin/Greek abbreviations (e.g., *q̄* → *quae*), orthographic normalizations (*u/v*, *i/j*, long *ſ* → *s*), emended printer errors, damaged/contextual readings, catchwords, quire signatures, marginalia, and cross-folio sentence continuity.

---

## 3. Scholarly Apparatus Registries (`resources/<edition>/`)

Maintain structured JSON registries powering hover cards, automatic backlinks (`.. backlinks::`), and generated apparatus pages (`persons.rst`, `bibliography.rst`, `glossary.rst`):

- **`persons.json`**: Biographical profiles powering `:person:` hover cards and `persons.rst` / `people/index.rst`.
- **`citations.json`**: Primary witness & critical edition bibliography powering `:cite:` hover cards, Chicago/MLA/APA/BibTeX tabs (`.. citation-formats::`), and `bibliography.rst`.
- **`glossary.json`**: Defined historical/mathematical vocabulary powering `:term:` hover cards and `glossary.rst`.

---

## 4. Canonical Book Publication Year Standard (`:year:`, `:year_label:`, `:edition_year:`)

Apply consistently across Book Title Pages, `citations.json`, and Press metadata:

- **`:year:`** MUST ALWAYS be a **pure signed integer** representing the **author's original composition or first-publication year**—never a modern translator/critical-edition year (e.g., Euclid's *Elements* and *Data* use `-300`, not Heath's `1926` or Menge's `1896`; Apollonius's *Conics* uses `-200`, not `1896`). Negative integers denote BCE (`-300`); positive integers denote CE (`60`, `1509`, `1596`, `1952`).
- **`:year_label:`** *(optional)*: Clean, Docutils-safe display string when distinct from the bare integer (e.g., `ca. 300 BCE`, `ca. 60 CE`, `ca. 1257–1259`, `1950–1952`). **NEVER** begin `:year:` or `:year_label:` with `c. ` (Docutils parses single-letter `c. ` as an enumerated list `<ol start="3">`)—always use `ca. `, `BCE` (never `BC`), and `CE` (never `AD`).
- **`:edition_year:`** *(optional)*: Signed integer year of the modern critical edition, translation, or facsimile witness (e.g., `1926` for Heath's *Elements*, `1896` for Menge's *Data*, `1621` for Kepler's revised *Mysterium*). Never mix modern edition years into `:year:` with `/`.
