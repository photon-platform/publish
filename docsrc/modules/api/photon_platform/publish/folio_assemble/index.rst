photon_platform.publish.folio_assemble
======================================

.. py:module:: photon_platform.publish.folio_assemble

.. autoapi-nested-parse::

   Reusable folio-to-codex assembly, de-pagination, and scholarly provenance primitives.

   Operates on vetted per-folio assets under ``resources/<edition>/`` (``structure_map.json``,
   ``<NNNN>.png``, ``<NNNN>.rst``, ``<NNNN>.notes.rst``, ``<NNNN>.json``, ``<NNNN>.g<k>.{png,svg}``)
   and compiles clean, de-paginated multi-track Book Codex RST sources under ``docsrc/<edition>/``.



Attributes
----------

.. autoapisummary::

   photon_platform.publish.folio_assemble.NON_CONTENT_FOLIO_KINDS
   photon_platform.publish.folio_assemble.ARTWORK_GRAPHIC_KINDS
   photon_platform.publish.folio_assemble.NON_INVERT_GRAPHIC_KINDS
   photon_platform.publish.folio_assemble.render_provenance_colophon


Classes
-------

.. autoapisummary::

   photon_platform.publish.folio_assemble.FolioGraphic
   photon_platform.publish.folio_assemble.FolioRecord


Functions
---------

.. autoapisummary::

   photon_platform.publish.folio_assemble.is_heading_block
   photon_platform.publish.folio_assemble.is_blockquote
   photon_platform.publish.folio_assemble.is_structural_block
   photon_platform.publish.folio_assemble.parse_rst_frontmatter_and_blocks
   photon_platform.publish.folio_assemble.load_folio_graphics
   photon_platform.publish.folio_assemble.load_structure_map
   photon_platform.publish.folio_assemble.parse_folio_rst
   photon_platform.publish.folio_assemble.should_merge_folio_boundary
   photon_platform.publish.folio_assemble.join_across_folio_boundary
   photon_platform.publish.folio_assemble.format_folio_directive
   photon_platform.publish.folio_assemble.strip_superseded_png_pictures
   photon_platform.publish.folio_assemble.invert_archival_plate
   photon_platform.publish.folio_assemble.matte_dark_portrait
   photon_platform.publish.folio_assemble.parse_folio_list_field
   photon_platform.publish.folio_assemble.migrate_inline_folios_to_frontmatter
   photon_platform.publish.folio_assemble.assemble_unit_folios
   photon_platform.publish.folio_assemble.sync_unit_graphics
   photon_platform.publish.folio_assemble.render_provenance_table
   photon_platform.publish.folio_assemble.collect_repo_stats
   photon_platform.publish.folio_assemble.render_book_stats_rst
   photon_platform.publish.folio_assemble.render_repo_stats_rst
   photon_platform.publish.folio_assemble.emit_repo_stats_rst
   photon_platform.publish.folio_assemble.audit_edition_structure
   photon_platform.publish.folio_assemble.render_collection_container_rst
   photon_platform.publish.folio_assemble.sync_collection_containers
   photon_platform.publish.folio_assemble.assemble_collection_containers
   photon_platform.publish.folio_assemble.discover_repo_assembler
   photon_platform.publish.folio_assemble.discover_resource_editions
   photon_platform.publish.folio_assemble.assemble_repo


Module Contents
---------------

.. py:data:: NON_CONTENT_FOLIO_KINDS
   :type:  frozenset[str]

.. py:data:: ARTWORK_GRAPHIC_KINDS
   :type:  frozenset[str]

.. py:data:: NON_INVERT_GRAPHIC_KINDS
   :type:  frozenset[str]

.. py:class:: FolioGraphic

   Single figure entry declared in ``<NNNN>.json``.


   .. py:attribute:: id
      :type:  str


   .. py:attribute:: file
      :type:  str


   .. py:attribute:: svg_file
      :type:  str


   .. py:attribute:: bbox
      :type:  list[int]
      :value: []



   .. py:attribute:: kind
      :type:  str
      :value: 'diagram'



   .. py:attribute:: caption
      :type:  str
      :value: ''



   .. py:attribute:: png_exists
      :type:  bool
      :value: False



   .. py:attribute:: svg_exists
      :type:  bool
      :value: False



   .. py:attribute:: publish_png
      :type:  bool
      :value: False



   .. py:attribute:: invert_png
      :type:  bool
      :value: True



.. py:class:: FolioRecord

   Parsed per-folio transcription, metadata, notes, and graphics manifest.


   .. py:attribute:: folio_id
      :type:  str


   .. py:attribute:: rst_path
      :type:  pathlib.Path | None


   .. py:attribute:: png_path
      :type:  pathlib.Path | None


   .. py:attribute:: notes_path
      :type:  pathlib.Path | None


   .. py:attribute:: json_path
      :type:  pathlib.Path | None


   .. py:attribute:: page
      :type:  str
      :value: ''



   .. py:attribute:: book
      :type:  str
      :value: ''



   .. py:attribute:: section
      :type:  str
      :value: ''



   .. py:attribute:: title
      :type:  str
      :value: ''



   .. py:attribute:: language
      :type:  str
      :value: 'la'



   .. py:attribute:: status
      :type:  str
      :value: 'ok'



   .. py:attribute:: unit
      :type:  str
      :value: ''



   .. py:attribute:: kind
      :type:  str
      :value: 'body'



   .. py:attribute:: signature
      :type:  str
      :value: ''



   .. py:attribute:: frontmatter
      :type:  dict[str, str]


   .. py:attribute:: body_blocks
      :type:  list[str]
      :value: []



   .. py:attribute:: footnote_blocks
      :type:  list[str]
      :value: []



   .. py:attribute:: graphics
      :type:  list[FolioGraphic]
      :value: []



.. py:function:: is_heading_block(block: str) -> bool

   Return True if ``block`` is a 2-line (or overlined 3-line) RST heading.


.. py:function:: is_blockquote(block: str) -> bool

   Return True if every non-empty line in ``block`` is indented by >= 3 spaces.


.. py:function:: is_structural_block(block: str) -> bool

   Return True if ``block`` is a heading, directive, table, transition, or list item.


.. py:function:: parse_rst_frontmatter_and_blocks(text: str) -> tuple[dict[str, str], list[str], list[str]]

   Split a folio ``.rst`` file into ``(frontmatter, body_blocks, footnote_blocks)``.


.. py:function:: load_folio_graphics(json_path: pathlib.Path, folio_id: str) -> list[FolioGraphic]

   Read graphics manifest entries from ``<NNNN>.json`` if present.


.. py:function:: load_structure_map(edition_dir: pathlib.Path) -> dict[str, Any]

   Load ``structure_map.json`` from ``edition_dir`` if present.


.. py:function:: parse_folio_rst(rst_path: pathlib.Path, *, structure_entry: dict[str, Any] | None = None) -> FolioRecord

   Parse a single ``<NNNN>.rst`` folio transcription and discover sibling assets.


.. py:function:: should_merge_folio_boundary(prev_block: str, next_block: str) -> bool

   Return True if ``prev_block`` (end of folio N) continues directly into ``next_block`` (start of folio N+1).


.. py:function:: join_across_folio_boundary(prev_block: str, next_block: str) -> str

   Merge ``prev_block`` and ``next_block`` cleanly across a folio page break.


.. py:function:: format_folio_directive(edition_slug: str, folio_id: str, page: str = '') -> str

   Render a clean ``.. folio::`` directive block.


.. py:function:: strip_superseded_png_pictures(rst_text: str, folios: list[FolioRecord]) -> str

   Remove ``.. picture::`` blocks for routine diagram PNGs superseded by calibrated SVGs.


.. py:function:: invert_archival_plate(src_png: pathlib.Path, dst_png: pathlib.Path, *, paper_margin: int = 22, gamma: float = 0.9) -> bool

   Convert an archival black-ink-on-paper plate into crisp white-on-black PNG for dark themes.

   Leaves already-dark images untouched (returning ``False``) to guarantee idempotence and
   prevent accidental double-inversion.


.. py:function:: matte_dark_portrait(src_png: pathlib.Path, dst_png: pathlib.Path, *, corner_threshold: int = 215) -> bool

   Preserve a tonal portrait's natural polarity while turning bright exterior corners transparent.

   Flood-fills only bright background pixels connected to the four outer corners so interior
   highlights (e.g. a face or collar inside an oval medallion) remain completely untouched.


.. py:function:: parse_folio_list_field(raw: str) -> list[str]

   Parse a comma- or semicolon-separated ``:folios:`` frontmatter field into ordered unique IDs.


.. py:function:: migrate_inline_folios_to_frontmatter(rst_text: str, *, edition_slug: str = '', explicit_folios: list[str] | None = None) -> str

   Remove inline ``.. folio::`` directives from RST body, heal split hyphens/paragraphs, and record ``:folios:`` in frontmatter.

   If ``explicit_folios`` is supplied, it becomes the authoritative ordered ``:folios:`` list;
   otherwise, source folios are collected in order from existing ``:folios:`` / ``:folio:``
   frontmatter and inline ``.. folio::`` directives.


.. py:function:: assemble_unit_folios(folios: list[FolioRecord], *, edition_slug: str, heading: str, subtitle: str = '', canonical_id: str = '', order: int | None = None, track_type: str = 'la', rst_class: str = 'latin-source', anchor: str = '', skip_leading_headings: bool = True, strip_superseded_pngs: bool = True, emit_inline_folios: bool = False) -> str

   Deterministically compile ordered ``FolioRecord`` instances into a single de-paginated RST unit.

   Cross-folio split words and mid-sentence breaks are healed into seamless unbroken prose.
   Source folio provenance is emitted in frontmatter (``:folio:`` and ``:folios:``) for the
   Book Codex bottom navigation bar, omitting inline ``.. folio::`` body breaks by default.


.. py:function:: sync_unit_graphics(folios: list[FolioRecord], unit_dir: pathlib.Path, *, invert_art_pngs: bool = True, prune_superseded_pngs: bool = True) -> dict[str, list[str]]

   Sync calibrated SVGs and curated archival artwork PNGs into ``unit_dir``.

   Routine geometric construction PNGs (``publish_png=False`` with an existing ``.svg``) are
   omitted from ``unit_dir`` (and pruned if previously copied), while curated artwork plates
   (``publish_png=True``) are automatically inverted white-on-black (or corner-matted for tonal
   portraits) when written into ``docsrc/``.


.. py:function:: render_provenance_table(folios: list[FolioRecord], *, repo_root: pathlib.Path, gh_org: str, gh_repo: str, gh_branch: str = 'main', unit_rel_docsrc: str = '') -> str

   Generate a compact, zero-table archival provenance colophon linking to GitHub witness files.

   Individual 300-DPI scan links are rendered in the bottom navigation bar
   (``nav.book-footer-folios``); this colophon keeps ``notes.rst`` clean while
   preserving direct editorial auditability on GitHub.


.. py:data:: render_provenance_colophon

.. py:function:: collect_repo_stats(repo_root: str | pathlib.Path) -> dict[str, Any]

   Deterministically collect per-book and apparatus statistics across a repository.


.. py:function:: render_book_stats_rst(book: dict[str, Any]) -> str

   Render a compact per-book assembly metrics table (`docsrc/sources/<book>/_stats.rst.inc`).


.. py:function:: render_repo_stats_rst(stats: dict[str, Any]) -> str

   Render a compact, include-ready RST stats table (`docsrc/sources/_stats.rst.inc`).


.. py:function:: emit_repo_stats_rst(repo_root: str | pathlib.Path, *, write: bool = True) -> dict[str, Any]

   Compute and write ``docsrc/sources/_stats.rst.inc`` and per-book
   ``docsrc/sources/<book>/_stats.rst.inc`` fragments for ``.. include::``.


.. py:function:: audit_edition_structure(edition_dir: pathlib.Path) -> dict[str, Any]

   Audit scan coverage, ``structure_map.json`` completeness, folio transcriptions, notes, and graphics.


.. py:function:: render_collection_container_rst(spec: dict[str, Any]) -> str

   Render a canonical Book Codex ``.. collection::`` container page from a declarative spec.

   Generates clean frontmatter, optional Sphinx anchors, heading, rubric, title-page metadata,
   epigraph, introductory prose, and a ``.. collection::`` directive (never a contrived manual
   bullet TOC). Driven directly from ``structure_map.json["collections"]`` or an assembler's
   declarative container registry so collection building is always part of source assembly.


.. py:function:: sync_collection_containers(book_docsrc_dir: pathlib.Path, containers: list[dict[str, Any]], *, write: bool = True) -> list[dict[str, Any]]

   Deterministically generate/check all ``.. collection::`` container ``index.rst`` pages.


.. py:function:: assemble_collection_containers(edition_dir: pathlib.Path, book_docsrc_dir: pathlib.Path, *, write: bool = True) -> list[dict[str, Any]]

   Read ``collections`` (or ``containers``) from ``structure_map.json`` and sync container pages.


.. py:function:: discover_repo_assembler(repo_root: pathlib.Path) -> pathlib.Path | None

   Locate a repository's ``src/<ns>/<pkg>/assemble.py`` module if present.


.. py:function:: discover_resource_editions(repo_root: pathlib.Path) -> list[pathlib.Path]

   Discover edition directories under ``resources/`` containing folio scans or ``structure_map.json``.


.. py:function:: assemble_repo(repo_root: pathlib.Path | str, *, edition: str | None = None, check: bool = False, notes_only: bool = False, emit_stats: bool = False, _allow_venv_fallback: bool = True) -> dict[str, Any]

   Run a repository's auditable folio-to-codex assembler (or structural audit fallback).

   Discovers ``src/**/assemble.py`` inside ``repo_root`` and invokes its ``assemble_edition``
   entry point (handling both multi-edition repositories defining ``EDITIONS`` such as
   ``geometor/kepler`` and single-edition repositories defining ``EDITION_SLUG``). If no
   assembler module exists yet, falls back to auditing every ``resources/<edition>/`` scan tree.


