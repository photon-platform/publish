:type: log
:date: 26.333-070800
:author: phi
:tags: svg-stage, folio-review, mathjax4, foundation-theme

Unified Geometric SVG Stage & Folio Review Consolidation (v0.6.0)
=================================================================

.. summary::

   ``photon-platform/publish`` now ships the canonical ``GeometorStage`` runtime
   (``geometor-svg.css``, ``geometor-stage.js``, ``geometor-math.js``) inside the
   Foundation theme and powers both published Book Codices and the local
   ``publish folio`` review workstation through one shared SVG engine.

Architectural Summary
---------------------

1. **Unified Foundation Theme Assets**: Added ``geometor-svg.css``,
   ``geometor-stage.js``, and ``geometor-math.js`` to the Foundation theme and
   registered them automatically in ``directives/elements.py``, eliminating
   per-file inline ``<script>`` blocks across published SVG figures.
2. **Folio Review Consolidation**: Added ``/theme-static/<path>`` in
   ``folio_review/app.py`` and refactored ``base.html`` and ``folio.html`` to
   adopt calibrated ``.euclid-graphic`` SVGs through ``GeometorStage``,
   removing over 700 lines of duplicated SVG viewport and highlight code.
3. **Inline Thumbnail Hygiene & Skill Alignment**: Updated
   ``images/directive.py`` to strip ``data-layer="highlights"`` groups and
   embedded JSON payloads when generating thumbnails, and aligned
   ``skills/scriptorium-codex/SKILL.md`` with the 5-layer ``data-layer``
   paint-order contract and MathJax v4 click-to-zoom standard.

Verification
------------

- **76/76** tests passing (including ``tests/test_svg_visibility.py``).
- ``clerk agents status`` verified clean across all workspace and global symlinks.
- Fresh social banners and clean ``publish build`` verified.
