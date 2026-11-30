:type: log
:date: 2026-11-30 08:52:00
:title: Release v0.10.0 — Bottom Navigation Bar Folio Links & Unbroken Prose

========================================================================
Release v0.10.0 — Bottom Navigation Bar Folio Links & Unbroken Prose
========================================================================

Removed inline folio milestones from Book Codex reading prose so words and paragraphs flow uninterrupted across original page breaks, and moved all source-folio provenance links into the Book Codex bottom navigation bar (``nav.book-footer-folios``) with one clickable link per source folio.

Key Changes
-----------

- **Frontmatter ``:folios:`` & Unbroken Assembly**: ``assemble_unit_folios`` now emits ``:folio:`` and ``:folios:`` in frontmatter with ``emit_inline_folios=False`` by default, healing cross-folio hyphenations and paragraphs cleanly; added ``migrate_inline_folios_to_frontmatter`` to migrate existing RST tracks and restore hyphenated text broken across inline ``.. folio::`` blocks.
- **Book Codex Bottom Navigation Bar**: ``resolve_book_context`` populates ``book_folios`` (merging ``:folios:``, any legacy doctree ``folio_node``s, and ``structure_map.json`` printed page labels) while ``resolve_book_doctree`` / ``visit_folio_node`` suppress inline visual folio pills inside Book Codex reading panes; ``book_layout.html`` and ``_geometor.scss`` render one pill link per source folio in ``.book-footer-nav``.
- **Auditing Parity**: Updated ``folio_links.py`` and ``book_audit.py`` to verify every folio listed in ``:folios:`` frontmatter for both URL resolution and EN/original track parity.
