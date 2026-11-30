:type: log
:date: 26.333-205700
:author: phi
:tags: folio-assemble, folio-review, book-audit, scriptorium-codex

Auditable Archival Folio Pipeline & Per-Book Dashboards (v0.7.0)
================================================================

.. summary::

   ``photon-platform/publish`` v0.7.0 introduces the reusable ``folio_assemble``
   compilation engine, dedicated per-book ``publish folio`` dashboards,
   container-level ``summary.rst`` auto-detection, and strict ``publish audit-book``
   gates enforcing primary-source traceability across every Digital Scriptorium edition.

Architectural Summary
---------------------

1. **Reusable Folio Assembler (``folio_assemble.py``)**: Compiles visually
   verified ``resources/<edition>/folios/<NNNN>.{rst,notes.rst,json}`` files
   into de-paginated multi-track Book Codex units—healing cross-folio split
   words and paragraphs spanning 3+ consecutive folios, guarding block quotes
   after ``.. folio::`` directives, syncing cropped bitmaps and calibrated SVGs,
   and generating GitHub PR provenance tables in each unit's ``notes.rst``.
2. **Per-Book ``publish folio`` Dashboards**: Adds a Books Hub (``/``),
   per-book dashboard routes (``/book/<volume>``), book-scoped Prev/Next
   navigation, content-first filtering via ``structure_map.json``, and a
   Folio Files strip exposing sibling ``.png``/``.rst``/``.notes.rst``/``.json``
   assets side-by-side.
3. **Strict Book Codex Auditing (``book_audit.py`` & ``book.py``)**: Auto-detects
   sibling ``summary.rst``/``notes.rst`` on Book Title Pages and checks English-first
   track parity, zero split words across ``.. folio::``, zero non-book embeds in
   primary tracks, universal ``summary.rst`` presence, and folio-layer gaps.

Verification
------------

- **84/84** tests passing (including ``tests/test_auditable_folio_pipeline.py``).
- Verified end-to-end on ``geometor/kepler`` (3 books, 442/442 verified content
  folios, 137 assembled units, 0 ``publish audit-book --strict`` issues, 0 Sphinx
  warnings).
- ``clerk agents status`` verified clean across all workspace and global symlinks.
