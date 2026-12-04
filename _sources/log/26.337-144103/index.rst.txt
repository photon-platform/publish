:type: log
:date: 26.337-144103
:author: phi
:tags: book, marginalia, loci, justifications, theme, publish

Unified Right Margin Rail: Loci, Justifications & Marginalia (v0.13.0)
======================================================================

.. summary::

   Implemented a unified Right Margin Rail for ``:layout: book`` Digital
   Scriptorium codices floating canonical paragraph loci (Engelbart Purple
   Numbers, Aquinas loci, Aristotle Bekker, Plato Stephanus, and ``:locus:``),
   bracketed Euclid deductive justifications (``:just:``, ``.. assertion::``,
   ``.. subclause::``), and first-class marginalia (``:margin:``,
   ``.. margin::`` / ``.. marginalia::``) out into the right margin without
   banishing marginalia to footnotes.

Architectural Decisions
-----------------------

- **Auto-Promotion + Explicit Roles**: ``promote_book_margin_loci`` in
  ``book.py`` automatically promotes existing ``**[tag]**`` tags and
  ``bekker-`` / ``stephanus-`` anchors (numerically sorted and collapsed) while
  preserving numbered list paragraphs, ``·`` descriptive headings, tables, and
  footnotes; explicit ``:locus:``, ``:margin:`` (supporting callout marks and
  whole-note Sphinx/InterSphinx ``<target>`` links), and ``.. margin::`` serve
  new and migrated editions.
- **Container-Queried Responsive Spread**: ``.book-content`` uses CSS container
  queries to keep the ``46rem`` reading column centered on ``1920px+``/QHD
  screens, shift smoothly left on ``1440px–1760px`` laptops so the right rail
  remains visible between both sidebars, and fall back to inline locus pills
  and clickable ``.margin-toggle`` buttons on mobile screens.
- **Exact Line Alignment & Collision Resolution**: ``js/margin_notes.js``
  aligns inline ``:margin:`` notes to their exact in-flow line anchor, pushes
  down overlapping items with an ``8px`` gap, guards footer clearance, and
  couples desktop hover states.

Verification
------------

- Full ``uv run --no-sync pytest`` suite: **108 passed** (including new
  ``tests/test_right_margin_apparatus.py`` covering standalone Docutils and
  multi-codex Sphinx builds).
- Visually verified via headless Chromium captures across QHD (``2560px``),
  desktop (``1920px``), laptop (``1440px``), and mobile (``520px``) on
  ``engelbart``, ``aristotle``, ``plato``, ``aquinas``, ``euclid``, ``kepler``
  (*Harmonices Mundi* IV.Cap. VII), and ``ceva`` (*De lineis rectis* II.Prop. IX).

Documentation & Live Showcase
-----------------------------

- :doc:`/usage/margin_rail` — Live interactive demonstration and responsive
  architecture guide for the unified Right Margin Rail.
- :doc:`/usage/directives` — Reference for all 22 custom directives
  (24 including aliases).
- :doc:`/usage/roles` — Reference for all 11 semantic inline roles and
  automatic locus promotion rules.
