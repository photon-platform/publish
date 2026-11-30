:type: log
:date: 26.334-083500
:author: phi
:tags: folio-assemble, archival-plates, dark-theme, book-audit

Curated Art-Plate Pipeline & Automated Dark-Theme PNG Inversion (v0.9.0)
========================================================================

.. summary::

   ``photon-platform/publish`` v0.9.0 adds assembly-time white-on-black archival
   plate inversion, tonal portrait corner matting, automatic stripping/pruning of
   superseded routine geometric construction PNGs in favor of vector-only
   ``.euclid-graphic`` SVGs, ``:media_style: dark-plate`` card support, and
   edition-aware multi-witness folio parity auditing.

Architectural Summary
---------------------

1. **Automated Dark-Theme Inversion (``folio_assemble.py``)**:
   ``invert_archival_plate`` adaptively clamps aged-paper background bleed-through
   to pure black (``#000000``) and renders crisp luminous white ink strokes while
   guarding against double-inversion. ``matte_dark_portrait`` preserves natural
   tonal faces while turning bright exterior corners transparent.
2. **Artwork-Only ``docsrc/`` Curation**:
   ``FolioGraphic`` supports declarative ``publish_png`` and ``invert_png`` flags
   (defaulting to vector-only SVG for ``type="diagram"`` and inverted PNG for
   engravings, woodcuts, plates, ornaments, and musical scores). ``assemble_unit_folios``
   and ``sync_unit_graphics`` automatically strip superseded ``.. picture:: *.g*.png``
   blocks and prune stale bitmap files from ``docsrc/`` while keeping 100% of
   archival crops intact in ``resources/``.
3. **Foundation Theme & Fleet Audit Polish**:
   Adds ``:media_style: dark-plate`` (no double-inversion in dark mode; automatic
   light-mode/print re-inversion), guards ``audit_edition_structure`` against
   legacy list-shaped ``structure_map.json`` files, and makes ``book_audit.py``
   edition-prefix-aware for multi-witness editions.
