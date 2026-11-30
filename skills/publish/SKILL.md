---
name: publish
description: >-
  Build, audit, assemble, and publish Sphinx documentation sites, portals,
  unified hero book cards, EPUB 3 editions, social banners, and deterministic
  folio-link/ingestion pipelines using photon-platform/publish CLI and MCP tools.
---

# PHOTON Publish Workflow (`publish`)

Authoritative runbook for general Sphinx documentation sites, portals (`geometor.com`, `phiarchitect.com`, `press`), unified homepage hero book cards, and deterministic `publish` CLI/MCP pipeline operations across `/home/phi/PROJECTS`.

> **Mode Rule (Zero Binary Vision)**: For deterministic builds, `folio-links`, `folio-ingest`, `assemble`, and `audit-book` tasks, **never** call `read_file` on `.png`, `.jpg`, or `.pdf` files. Inspect asset counts, dimensions, and link coverage via CLI/Python. For multimodal folio transcription, SVG calibration, or literary translation, load [`scriptorium-codex`](../scriptorium-codex/SKILL.md) instead.

---

## 1. Standard Sphinx Configuration (`docsrc/conf.py`)

Every repository inherits the shared Foundation theme, MathJax v4 click-to-zoom (`mathjax4_config`), Explorer SVG stage assets (`geometor-svg.css`, `geometor-stage.js`, `geometor-math.js`), and cross-repo `intersphinx` federation from `photon_platform.publish.global_conf`:

```python
from photon_platform.publish.global_conf import *  # noqa: F403

setup_globals(
    globals(),
    org="geometor",
    repo="example",
    title="Example Archive",
    description="Concise repository summary.",
)
```

- **Never** import legacy `ablog` or `photon_platform.sphinxilator`, redefine `mathjax3_config`, or load KaTeX.
- Keep `docs/` and `docsrc/modules/api/` git-ignored on codex repos (or committed only on GitHub Pages repos that publish directly from `main/docs`).

---

## 2. Repo Homepage Book Listing & Unified Hero Cards (`publish v0.7.1+`)

Author and codex repository homepages (`docsrc/index.rst`) follow a unified 5-part architecture—never bespoke `raw:: html` or manual `home-book-hero` containers:

1. **Masthead**: `:site_title:`, `.. container:: author-overline`, H1 title, `.. image:: _static/medallion.svg` (`:class: repo-medallion-hero`), and concise lead paragraph.
2. **Books / Works Section**:
   - **Curated Hero Cards (default for author archives)**:
     ```rst
     .. card:: mysterium_cosmographicum/index
        :layout: hero
        :highlights: Chapter I <mc-cap_01-en>, Tabula III 3D Studio <mysterium-3d-studio>
     ```
   - **Dynamic Hero Collection** (when relying strictly on automatic `:featured:` child highlight bubbling):
     ```rst
     .. collection::
        :type: book
        :layout: hero
        :sort: order
     ```
3. **Self-Describing Book Root Frontmatter (`docsrc/<book>/index.rst`)**:
   - Required identity: `:type: book`, `:layout: book`, `:book_title:`, `:book_subtitle:`, `:author:`, `:year:` (signed integer original composition year), `:year_label:` (optional, e.g. `ca. 300 BCE`), `:edition_year:` (modern critical edition year).
   - Card presentation: `:kicker:` (compact metadata ribbon), `:description:` / `:excerpt:`, `:card_image:` (preferred over legacy `:featured_image:`; `.euclid-graphic` SVGs auto-inline with dark-mode `--geom-fg`), `:media_style:` (`vector` | `inverted-plate` | `matted-plate`).
   - Highlight bubbling: mark key descendant pages `:featured: true` (or integer priority `:featured: 1`) so they auto-attach to their parent Book Card.
4. **Feature Grid & 2-Column Reference**: `.. container:: home-feature-grid` (`home-feature-card`) + `.. container:: home-columns` (`home-col` for *Scholarly Apparatus* and *About This Project*).
5. **Single Hidden Toctree**: `.. toctree:: :hidden: :maxdepth: 2`.

---

## 3. CLI & MCP Tool Reference (Prefix-Matchable, Offline-Safe)

Always pass explicit `--repo /home/phi/PROJECTS/<org>/<repo>` (never `cd` or legacy `Cwd`) or invoke the matching `publish` MCP tool:

| Operation | CLI Command | MCP Tool |
| :--- | :--- | :--- |
| Build Sphinx HTML | `publish build --repo <repo> --jobs 4 --json` | `publish_build` / `publish_build_batch` |
| Clean build cache | `publish clean --repo <repo>` | `publish_clean` |
| Ingest archival PDF → 300 DPI PNGs | `publish folio-ingest --repo <repo> --json` | `publish_folio_ingest` |
| Audit/optimize folio links & scans | `publish folio-links --repo <repo> [--optimize-scans] --json` | `publish_folio_links` |
| Compile vetted folios → Book Codex | `publish assemble --repo <repo> --json` | `publish_assemble` |
| Strict Book Codex compliance audit | `publish audit-book --repo <repo> --strict --json` | `publish_audit_book` |
| Build EPUB 3 edition | `publish epub --repo <repo>` | `publish_epub` |
| Render OG social banner | `publish social-banner --repo <repo>` | `publish_social_banner` |
| Launch interactive folio review UI | `publish folio --root <repo>/resources/<ed> --port 5050` | *(CLI interactive server)* |

---

## 4. Verification Gate

Before finishing any site, portal, or pipeline change:
1. Run `publish folio-links --repo <repo> --json` (confirm 100% resolved folio directives/badges on codex repos).
2. Run `publish audit-book --repo <repo> --strict --json` (confirm zero strict compliance defects on `:layout: book` repos).
3. Run `publish build --repo <repo> --jobs 4 --json` (confirm `"ok": true` and zero Sphinx errors).
