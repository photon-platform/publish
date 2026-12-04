:order: 1
:tags: directives, reference, book, geometry, apparatus
:excerpt: Complete reference for every custom reStructuredText directive in photon-platform/publish—covering geometric proofs, right-margin marginalia, interactive SVG pictures, collections, cards, and scholarly apparatus.

.. _usage-directives:

Directives Reference
====================

``photon-platform/publish`` registers **22 custom directives** (24 including aliases) through ``global_conf.py`` across five functional groups. All scholarly proof and margin directives also work in standalone Docutils mode inside the ``publish folio`` review workstation.

.. contents:: Directive Groups
   :local:
   :depth: 2

----

1. Proof & Geometric Structure Directives
-----------------------------------------

Registered by :mod:`photon_platform.publish.directives.elements`.

``.. enunciation::``
~~~~~~~~~~~~~~~~~~~~

Marks the formal statement (*protasis*) of a proposition, theorem, or problem.

- **Arguments**: None
- **Body**: Required (arbitrary nested RST)
- **Options**: ``:class:``, ``:name:``
- **Behavior**: Renders ``<div class="enunciation">`` (italicized lead statement in Book Codex style) and automatically populates the page's card ``:excerpt:`` metadata when no explicit ``:excerpt:`` field is set.

.. code-block:: rst

   .. enunciation::

      On a given finite straight line to construct an equilateral triangle.

``.. signature::``
~~~~~~~~~~~~~~~~~~

Declares the formal input/output contract of a geometric proposition or constructive function (e.g., *Given*, *Construct*, *Demonstrate*).

- **Arguments**: Optional ``kind`` label (default ``signature``)
- **Body**: Required (nested RST, typically a field list or definition list)
- **Options**: ``:kind:``, ``:class:``, ``:name:``
- **Behavior**: Renders ``<div class="geom-signature" data-sig-kind="...">``.

.. code-block:: rst

   .. signature:: proposition

      :Given: Finite straight line :g:`AB`
      :Construct: Equilateral triangle :g:`ABC`

``.. assertion::``
~~~~~~~~~~~~~~~~~~

Sets off a centered deductive step or geometric equality claim, with an optional right-margin justification.

- **Arguments**: Optional justification string (e.g., ``[Def. 15] <I.def.15>`` or ``[C. N. 1] <euclid:i.cn.1>``)
- **Body**: Required (nested RST)
- **Options**: ``:equal:`` (or alias ``:assert:`` — SVG equality tick-mark spec), ``:class:``, ``:name:``
- **Behavior**: Renders ``<div class="assertion">``, floats the justification into the right margin (``.justification.margin-just``) with hover enunciation tooltip and automatic dependency recording, and wires interactive SVG equality highlighting when ``:equal:`` is provided.

.. code-block:: rst

   .. assertion:: [Def. 15] <euclid:i.def.15>
      :equal: / A C / == / A B /

      :g:`AC` is equal to :g:`AB`.

``.. subclause::`` (alias ``.. sub-clause::``)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Indented sub-step inside a multi-part deduction. Accepts the exact same argument and options as ``.. assertion::``, rendering ``<div class="sub-clause">`` with its optional justification floated to the right margin.

.. code-block:: rst

   .. subclause:: [I. 4] <euclid:i.4>

      Therefore the base :g:`BC` is equal to the base :g:`EF`.

``.. step::``
~~~~~~~~~~~~~

Structured pseudocode or construction-playback step paired with interactive SVG step players (``.geom-steps-viewport``).

- **Arguments**: Optional ``[kind] [justification]`` where ``kind`` is one of ``given``, ``let``, ``construct``, ``intersect``, ``assert``, ``case``, ``conclude``, ``qed``, ``qef``, ``note``
- **Body**: Required (nested RST)
- **Options**: ``:kind:``, ``:equal:`` / ``:assert:``, ``:class:``, ``:name:``
- **Behavior**: Renders ``<div class="geom-step" data-step-kind="...">``. Justifications on ``.. step::`` remain anchored inside the step player card rather than floating into the page's outer right margin.

.. code-block:: rst

   .. step:: construct [Post. 3] <euclid:i.post.3>

      Draw circle :g:`BCD` with centre :g:`A` and radius :g:`AB`.

``.. qed::``
~~~~~~~~~~~~

Formats the formal proof conclusion (*Q.E.D.*, *Q.E.F.*, or Heath's *(Being) what it was required to do.*).

- **Arguments**: Optional single-line conclusion text (used if no indented body is given)
- **Body**: Optional (nested RST)
- **Options**: ``:class:``, ``:name:``
- **Behavior**: Renders a right-aligned ``<div class="qed">``.

.. code-block:: rst

   .. qed:: (Being) what it was required to do.

``.. porism::``, ``.. lemma::``, ``.. scholium::``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Semantic container blocks for corollaries (*porisms*), auxiliary lemmas, and historical commentary (*scholia*).

- **Arguments**: Optional block title
- **Body**: Required (nested RST)
- **Options**: ``:class:``, ``:name:``
- **Behavior**: Render ``<div class="porism">``, ``<div class="lemma">``, and ``<div class="scholium">`` with styled headers when a title argument is supplied.

.. code-block:: rst

   .. porism:: Corollary

      From this it is manifest that every equilateral triangle is also equiangular.

----

2. Right Margin Apparatus & Archival Directives
-----------------------------------------------

Registered by :mod:`photon_platform.publish.directives.elements`. See :doc:`margin_rail` for a live visual demonstration.

``.. margin::`` (alias ``.. marginalia::``)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Places a rich marginal note / sidenote in the right margin rail anchored to the vertical position where the directive appears—without moving authentic marginalia to bottom footnotes.

- **Arguments**: Optional label (or, when no indented body is supplied, a one-line shorthand note)
- **Body**: Optional (full nested RST: multiple paragraphs, ``:ref:``, ``:person:``, ``:cite:``, ``:math:``, or compact figures)
- **Options**: ``:label:``, ``:folio:`` (emits ``data-folio`` provenance), ``:class:``, ``:name:``
- **Behavior**: Renders a zero-height ``<div class="margin-block-anchor">`` wrapping ``<aside class="margin-note margin-note-block" role="note">`` so surrounding body paragraphs keep normal vertical rhythm. Automatically activates the page's right margin rail and collision resolver (``js/margin_notes.js``). Use the inline :ref:`margin role <role-margin>` when anchoring a short gloss mid-paragraph.

.. code-block:: rst

   .. margin:: See above fol. 123.

   .. margin:: Note on Proclus
      :folio: harmonices_mundi:0247

      Compares the Pythagorean world-soul with :person:`Proclus <proclus>`
      in *In Euclidem* (Book IV, Cap. I).

``.. folio::``
~~~~~~~~~~~~~~

Marks an inline primary-source folio transition milestone with optional page number, scan link, and illuminated initial drop-cap image.

- **Arguments**: Required ``folio_id`` (e.g., ``0247`` or ``harmonices_mundi:0247``)
- **Body**: None
- **Options**: ``:page:``, ``:url:``, ``:initial:`` (renders ``<img class="folio-initial-cap">``), ``:class:``
- **Editorial Note**: In modern Book Codices assembled via ``publish assemble``, keep body prose unbroken across page turns by recording source folios in page frontmatter (``:folio:`` / ``:folios:``), which renders automatically in the bottom navigation bar. Reserve inline ``.. folio::`` for explicit drop-caps or standalone folio witnesses.

.. code-block:: rst

   .. folio:: 0012
      :page: 1
      :initial: _static/initials/0012_init.png

``.. collapse::``
~~~~~~~~~~~~~~~~~

Renders a native HTML5 collapsible ``<details class="book-collapse">`` disclosure block for secondary apparatus, long tables, or verification proofs.

- **Arguments**: Optional summary title (default ``Details``)
- **Body**: Required (nested RST)
- **Options**: ``:badge:`` (right-aligned pill label), ``:open:`` (flag: expanded by default), ``:class:``, ``:name:``
- **Behavior**: Inside ``details.book-collapse``, right-margin floating is fenced off so contained content stays neatly within the disclosure box.

.. code-block:: rst

   .. collapse:: Symbolic Verification Transcript
      :badge: SymPy 100% Exact

      All coordinates are exact elements of :math:`\mathbb{Q}(\sqrt{3})`.

----

3. Media & Interactive Figures
------------------------------

Registered by :mod:`photon_platform.publish.images`.

``.. picture::``
~~~~~~~~~~~~~~~~

Inserts responsive raster images (with automatic WebP/srcset sizing) or inline theme-adaptive ``.euclid-graphic`` interactive SVG diagrams.

- **Arguments**: Required relative path to ``.svg``, ``.png``, ``.jpg``, or ``.webp``
- **Body**: None (captions must use ``:caption:`` rather than indented body lines)
- **Options** (strict 3-option contract):
  - ``:alt:`` — Accessible alternative text
  - ``:caption:`` — Caption text (supports inline RST roles and ``:math:``)
  - ``:class:`` — Extra CSS classes (e.g., ``archival-plate`` for white-on-black inverted historical woodcuts/engravings)
- **Behavior**: Inline SVGs are wrapped in ``<figure class="photon-picture photon-svg">`` with zoom/pan/fit/label toolbar support and bidirectional ``:g:`` / ``:eq:`` highlighting.

.. code-block:: rst

   .. picture:: 0111.g44.svg
      :alt: Inscribed ellipse construction in triangle ABC
      :caption: Ceva (1678), Tabula V, Fig. 44 — :g:`FED` touching :g:`ABC`.

----

4. Collections, Cards & Book Navigation
---------------------------------------

Registered by :mod:`photon_platform.publish.directives.collection`, :mod:`photon_platform.publish.directives.card`, and :mod:`photon_platform.publish.book`.

``.. collection::``
~~~~~~~~~~~~~~~~~~~

Container-aware aggregator that discovers child pages, registers them into a hidden Sphinx toctree (eliminating duplicate manual ``.. toctree::`` blocks), and renders card grids, hero book cards, banners, or lists.

- **Arguments**: None
- **Body**: Optional explicit list of local docnames or cross-project InterSphinx addresses (one per line)
- **Options**:
  - ``:type:`` — Filter items by frontmatter ``:type:`` (e.g., ``log``, ``book``, ``person``)
  - ``:sort:`` — Metadata key to sort by (``order``, ``date``, ``year``, ``death_year``, ``title``)
  - ``:reverse:`` — Flag: reverse sort order
  - ``:limit:`` — Positive integer cap on displayed items
  - ``:layout:`` — Visual layout preset: ``hero``, ``cards``, ``banners``, ``list``
  - ``:template:`` — Explicit Jinja template override
  - ``:title:`` — Optional heading above the collection
  - ``:class:`` — Extra CSS classes
  - ``:hidden:`` — Flag: register toctree without visible HTML output
  - ``:depth:`` — Directory discovery depth (default ``1``)
  - ``:recursive:`` — Flag: walk nested subdirectories
  - ``:docs:`` / ``:cards:`` — Space- or comma-separated explicit document/card addresses
  - ``:from-roles:`` — Build collection dynamically from cited ``person`` / ``cite`` / ``term`` keys
  - ``:featured:`` — Include pages tagged ``:featured:`` across the site

.. code-block:: rst

   .. collection::
      :layout: hero
      :sort: order

``.. people-directory::``, ``.. reference-directory::``, ``.. source-directory::``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Specialized subclasses of ``.. collection::`` that render searchable, client-side sortable directory tables (``collection/directory.html`` with ``js/collection_directory.js``):

- ``.. people-directory::`` — Defaults to ``:sort: death_year`` for historical figures in ``people/``.
- ``.. reference-directory::`` — Defaults to ``:sort: year`` for bibliographic records in ``bibliography/``.
- ``.. source-directory::`` — Defaults to ``:sort: year`` for primary archival witnesses in ``sources/``.

``.. card::``
~~~~~~~~~~~~~

Embeds a single rich Card for any local page or federated sister-repository page resolved via ``intersphinx_mapping`` and its sibling ``cards.json`` manifest.

- **Arguments**: Required local docname or InterSphinx address (e.g., ``aristotle:analytica_posteriora/index``)
- **Body**: Optional editorial annotation appended inside the card
- **Options**: ``:variant:`` / ``:layout:`` (``hero``, ``vertical``, ``banner``, ``compact``, ``inline``), ``:title:``, ``:description:``, ``:kicker:``, ``:highlights:`` (comma-separated ``Label <target>`` quick links), ``:media-style:`` (``vector``, ``inverted-plate``, ``dark-plate``, ``matted-plate``), ``:note-label:``, ``:class:``

.. code-block:: rst

   .. card:: brand/index
      :layout: hero
      :highlights: Codex Standards <standards/index>, Shelf Manifest <manifest/index>

``.. summary::``
~~~~~~~~~~~~~~~~

Marks an editorial summary block that renders cleanly on the page **and** feeds the page's ``Card.description`` metadata for collections and social cards.

- **Arguments**: None
- **Body**: Required (nested RST)
- **Options**: ``:hidden:`` (flag: populate card description metadata without emitting body HTML), ``:class:``

.. code-block:: rst

   .. summary::

      Concise one-paragraph summary surfaced in parent collection cards and logs.

``.. book-outline::``
~~~~~~~~~~~~~~~~~~~~~

Embeds the full nested hierarchical outline of the current ``:layout: book`` codex directly inside any page (in addition to the automatically generated ``<book>/outline.html`` page and slide-over header drawer).

- **Arguments**: None
- **Body**: None
- **Options**: ``:title:`` (optional ``<h2>`` heading above the outline)

.. code-block:: rst

   .. book-outline::
      :title: Complete Table of Contents

----

5. Scholarly Apparatus Automation Directives
--------------------------------------------

Registered by :mod:`photon_platform.publish.directives.card` and :mod:`photon_platform.publish.bibliography`.

``.. citation-formats::``
~~~~~~~~~~~~~~~~~~~~~~~~~

Renders interactive tabbed Chicago, MLA, APA, and BibTeX citation blocks auto-generated from the current record's frontmatter (or an optional referenced card address).

- **Arguments**: Optional card address (defaults to current document)
- **Body**: None
- **Options**: ``:title:``, ``:class:``

.. code-block:: rst

   .. citation-formats::

``.. backlinks::``
~~~~~~~~~~~~~~~~~~

Renders automated bidirectional passage backlinks—grouped by chapter and paired parallel tracks (English / Original / Notes)—for every ``:person:``, ``:cite:``, or ``:term:`` reference pointing to the current apparatus page.

- **Arguments**: Optional registry key (auto-inferred from current document slug when omitted)
- **Body**: None
- **Options**: ``:kind:`` (``auto``, ``person``, ``cite``, ``term``), ``:key:``, ``:title:``, ``:class:``

.. code-block:: rst

   .. backlinks::
      :kind: person

----

6. Bundled Sphinx Directives
----------------------------

In addition to the custom directives above, ``global_conf.py`` automatically activates:

- ``.. math::`` — MathJax v4 with click-to-zoom and automatic line wrapping (see :doc:`components/math`).
- ``.. graphviz::`` — Inline SVG Graphviz diagrams (see :doc:`components/diagrams`).
- ``.. glossary::`` & ``.. todo::`` — Glossary definitions and task tracking (see :doc:`components/references`).
- ``.. youtube::`` — Responsive YouTube embeds via ``sphinxcontrib.youtube``.
- ``.. revealjs`` & ``.. carousel`` — Auto-enabled only when detected in a repository's ``docsrc/``.
