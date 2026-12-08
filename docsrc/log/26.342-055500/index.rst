:date: 26.342-055500
:author: phi
:type: log
:categories: release
:tags: publish, thumbnails, webp, content-audit, v0.14.0

=====================================================================
Release v0.14.0 — Build-Time WebP Card Thumbnails & Content Hygiene
=====================================================================

Release ``0.14.0`` ships two major improvements across the PHOTON and GEOMETOR publishing ecosystem:

1. **Build-Time Card & Hero WebP Thumbnails**: ``ImageProcessor.process_card_image()`` generates cached ``480w`` (``thumb``, WebP ``q=82``) and ``960w`` (``hero``, WebP ``q=85``) variants into ``docs/_thumbs/``, exposes their URLs and intrinsic dimensions in ``docs/cards.json``, adds ``width``/``height`` + ``loading="lazy"``/``fetchpriority="high"`` in ``components/card.html``, caps inline thumbnail ``<svg>`` embedding at **48 KB**, and adds un-inverted ``color-plate`` styling for polychrome plates.
2. **Content Hygiene & Table Layout**: Adds ``content_audit.py`` checks for table hygiene, collection parity, and internal process leakage alongside updated foundation/print CSS rules and streamlined ``sources/`` assembly.
