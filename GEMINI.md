# Publish

Unified Sphinx publishing engine, **Book Codex (`:layout: book`)** Digital Scriptorium platform, interactive SVG geometry apparatus, and archival folio review workstation for the PHOTON and GEOMETOR ecosystems.

## Overview

`photon_platform.publish` streamlines and extends Sphinx under **"Simple HTML, State of the Art CSS"**, pairing centralized global configuration (`global_conf.py`) with the **Foundation / Book Codex** three-column theme, bidirectional `:g:` / `:eq:` $\leftrightarrow$ `svg.euclid-graphic` highlighting, scholarly apparatus registries (`persons.json`, `citations.json`, `glossary.json`), and the native `publish folio` review workstation.

## Key Modules (`src/photon_platform/publish/`)

- `app.py` & `publish.py`: Click CLI (`publish build`, `publish test`, `publish epub`, `publish folio`, `publish assemble`, `publish audit-book`, `publish folio-links`, `publish folio-ingest`) and reload-safe Sphinx execution (`patch_docutils` + `docutils_namespace`).
- `mcp_server.py`: Zero-dependency JSON-RPC 2.0 MCP stdio server (`publish mcp`) exposing `publish_build`, `publish_build_batch`, `publish_clean`, `publish_epub`, `publish_folio_links`, `publish_social_banner`, `publish_folio_ingest`, `publish_audit_book`, and `publish_assemble`.
- `global_conf.py`: Shared Sphinx configuration, dynamic `sphinx-autoapi`, and automatic cross-repository `intersphinx` wiring.
- `book.py` & `book_audit.py`: Multi-track `:layout: book` codex engine (outline tree, parallel language/commentary/code tracks, container `summary.rst`/`notes.rst` auto-detection, Prev/Next unit navigation, and Right Margin Rail canonical locus auto-promotion) and strict Book Codex auditing (`publish audit-book --strict` / MCP `publish_audit_book`).
- `folio_assemble.py`: Deterministic folio-to-codex compiler & repository dispatcher (`publish assemble` / MCP `publish_assemble`) healing cross-folio hyphenation/paragraphs, syncing archival plates, and generating GitHub provenance tables in `notes.rst`.
- `directives/elements.py` & `roles/geometry.py`: Semantic directives (`.. enunciation::`, `.. assertion::`, `.. subclause::`, `.. step::`, `.. margin::` / `.. marginalia::`, `.. signature::`, `.. folio::`, `.. porism::`, `.. lemma::`, `.. scholium::`, `.. qed::`, `.. collapse::`) and inline roles (`:g:`, `:eq:`, `:just:`, `:locus:`, `:margin:`, `:person:`, `:cite:`, `:term:`).
- `directives/collection.py`: Taxonomic and chronological `.. collection::` cards with inline SVG thumbnails and enunciation excerpts.
- `themes/foundation/` & `static/js/{geometor_interactive,margin_notes}.js`: Classical Scriptorium CSS Grid theme, interactive SVG highlight/tick/step-playback controller, and Right Margin Rail collision/alignment controller.
- `folio_review/`: Native Flask workstation (`FolioScanner`, `ReviewManager`) with Books Hub (`/`), per-book dashboards (`/book/<volume>`), book-scoped navigation, and side-by-side 300 DPI folio inspection and RST vetting.

## Canonical Agent Customizations (`skills/` & `agents/`)

- `agents/publish.md`: Unified 2-mode **PUBLISH** subagent (`enable_mcp_tools: true`, Single-Repo Scope Fence) consolidating general Sphinx publishing, deterministic folio assembly/auditing (zero binary vision), and Digital Scriptorium Book Codex workflows (replacing retired `scriptorium.md` and `folio-curator.md`).
- `skills/publish/SKILL.md`: General Sphinx sites, portals, `global_conf`, unified homepage `:layout: hero` book cards & `:featured:` bubbling, and complete `publish` CLI + MCP tool reference.
- `skills/scriptorium-codex/SKILL.md` + `references/{01-ingestion-and-mapping,02-transcription-and-apparatus,03-graphics-and-wiring,04-assembly-and-translation}.md`: Progressive-disclosure Book Codex runbook with Phase 3 folio-level interactive wiring vetted in `publish folio` before deterministic Phase 4 `publish assemble`.
