photon_platform.publish.app
===========================

.. py:module:: photon_platform.publish.app

.. autoapi-nested-parse::

   Command-line interface for the publish tool.



Functions
---------

.. autoapisummary::

   photon_platform.publish.app.cli
   photon_platform.publish.app.build
   photon_platform.publish.app.clean
   photon_platform.publish.app.test
   photon_platform.publish.app.serve
   photon_platform.publish.app.epub
   photon_platform.publish.app.epub_check_cmd
   photon_platform.publish.app.mcp
   photon_platform.publish.app.folio
   photon_platform.publish.app.folio_links_cmd
   photon_platform.publish.app.social_banner_cmd
   photon_platform.publish.app.folio_ingest_cmd
   photon_platform.publish.app.audit_book_cmd
   photon_platform.publish.app.audit_content_cmd
   photon_platform.publish.app.assemble_cmd
   photon_platform.publish.app.folio_compare_cmd


Module Contents
---------------

.. py:function:: cli()

   A tool to streamline and enhance the Sphinx documentation framework.


.. py:function:: build(repo, clean_build, jobs, as_json)

   Builds the Sphinx documentation (incremental by default; keep source assembly separate via ``publish assemble``).


.. py:function:: clean(repo)

   Removes the docs/ build directory and generated autoapi files.


.. py:function:: test(port)

   Builds and serves the documentation locally.


.. py:function:: serve(repo, host, port, build_first, no_browser)

   Serves docs/ on the first open port >= 8000 and launches Chrome.


.. py:function:: epub(repo, book, output, strict, no_epubcheck, as_json)

   Builds and validates an EPUB 3 edition for the book subtree in docsrc/.


.. py:function:: epub_check_cmd(paths, no_epubcheck, as_json)

   Validates one or more EPUB 3 files or directories against Play Books & EPUBCheck rules.


.. py:function:: mcp()

   Launches the Model Context Protocol (MCP) JSON-RPC stdio server for publish.


.. py:function:: folio(host, port, root, title, edition, debug)

   Launches the interactive Folio Review & Vetting web application for resources/.


.. py:function:: folio_links_cmd(repo, optimize_scans, grayscale, as_json)

   Audits primary-source .. folio:: and :folio: links (and optionally optimizes scans).


.. py:function:: social_banner_cmd(repo, force, as_json)

   Generates dedicated 1200x630 sharing-only PNG banners in docsrc/_static/social/.


.. py:function:: folio_ingest_cmd(repo, pdf, edition, dpi, preserve_color, vector_svg, first_page, last_page, force, as_json)

   Renders 300-DPI <NNNN>.png folios, extracts embedded text & graphics, and updates folio_map.json.


.. py:function:: audit_book_cmd(repo, strict, as_json)

   Audits Book Codex hierarchy, English-first tracks, collections, purity, and folio traceability.


.. py:function:: audit_content_cmd(repo, strict, as_json)

   Audits rendered HTML for table containment, collection redundancy, and internal process leakage.


.. py:function:: assemble_cmd(repo, edition, check, notes_only, as_json)

   Audits and compiles vetted per-folio transcriptions into Book Codex sources.


.. py:function:: folio_compare_cmd(repo, edition, folio, graphic, out_dir, tolerance, no_images, as_json)

   Compare calibrated .euclid-graphic SVGs against archival scan crops (`<NNNN>.g<k>.png`).


