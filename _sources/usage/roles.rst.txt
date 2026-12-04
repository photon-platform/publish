:order: 2
:tags: roles, reference, geometry, marginalia, loci, apparatus
:excerpt: Complete reference for all 11 semantic inline roles in photon-platform/publish (:g:, :eq:, :coincide:, :fn:, :locus:, :margin:, :just:, :line:, :person:, :cite:, :term:) plus automatic locus promotion.

.. _usage-roles:

Inline Roles Reference
======================

``photon-platform/publish`` registers **11 semantic inline roles** in :mod:`photon_platform.publish.roles.geometry`. Every role is registered for both full Sphinx builds and standalone Docutils rendering inside ``publish folio``.

.. list-table:: Summary of All Custom Inline Roles
   :header-rows: 1
   :widths: 16 24 60

   * - Role
     - Category
     - Purpose
   * - ``:g:``
     - Interactive Geometry
     - Bidirectional SVG geometric element reference (point, line, circle, angle, polygon)
   * - ``:eq:``
     - Interactive Geometry
     - Equality assertion with dynamic SVG tick marks
   * - ``:coincide:``
     - Interactive Geometry
     - Superposition / coincidence assertion on SVG figures
   * - ``:fn:``
     - Interactive Geometry
     - Composable construction/rule function link (G-Index)
   * - ``:locus:``
     - Right Margin Rail
     - Explicit canonical paragraph/passage locus floated to the right margin
   * - ``:margin:``
     - Right Margin Rail
     - Inline marginalia / sidenote floated beside its anchor line
   * - ``:just:``
     - Right Margin Rail
     - Deductive justification (bracketed floats to margin; unbracketed stays inline)
   * - ``:line:``
     - Diplomatic Text
     - Diplomatic line-number superscript
   * - ``:person:``
     - Scholarly Apparatus
     - Historical person link with automatic ``.. backlinks::`` tracking
   * - ``:cite:``
     - Scholarly Apparatus
     - Bibliographic citation link with automatic ``.. backlinks::`` tracking
   * - ``:term:``
     - Scholarly Apparatus
     - Glossary term link (overrides Sphinx ``std:term``) with automatic backlinks

----

1. Interactive Geometry Roles
-----------------------------

.. _role-g:

``:g:`` — Geometric Element Reference
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Connects prose identifiers (points, segments, circles, arcs, angles, polygons) to primitives inside inline ``.euclid-graphic`` SVGs for bidirectional hover/click highlighting.

- **Syntax**: role ``:g:`` taking ``Display <target>`` or bare ``target`` (see example below)
- **Target grammar**: ``<folio>.<gid>:<primitive>`` (e.g., ``0255.g1:A``, ``0255.g1:/ A B /``, ``0255.g1:( A B )``, ``0255.g1:< A B C >``), or multiple semicolon-separated targets. Supports subscripts/superscripts in display text (``A_1`` → ``A₁``).
- **Output**: ``<span class="geom-ref" data-ref="..." title="...">Display</span>`` (all ``<`` / ``>`` / ``&`` safely XML-escaped).

.. code-block:: rst

   Join the straight line :g:`AB <0255.g1:/ A B />` and describe circle
   :g:`BCD <0255.g1:( A B )>` around centre :g:`A <0255.g1:A>`.

.. _role-eq:

``:eq:`` — Equality Assertion
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Highlights pairs or chains of equal magnitudes (segments, angles, areas) and draws dynamic SVG equality tick marks when hovered or active.

- **Syntax**: role ``:eq:`` taking ``equal <spec>`` or hidden marker ``<spec>``
- **Spec grammar**: ``<ref1> == <ref2>`` (multiple chains separated by ``;``).
- **Output**: ``<span class="geom-eq-ref" data-assert-equal="...">equal</span>``.

.. code-block:: rst

   Therefore :g:`AC` is :eq:`equal <g1:/ A C / == g1:/ A B />` to :g:`AB`.

.. _role-coincide:

``:coincide:`` — Coincidence / Superposition
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Highlights geometric superposition / congruence claims (such as Euclid I.4 side-angle-side application) with dedicated coincidence accent styling.

- **Syntax**: role ``:coincide:`` taking ``coincides with <spec>``
- **Output**: ``<span class="geom-eq-ref geom-coincide-ref" data-assert-coincide="..." data-assert-equal="...">``.

.. _role-fn:

``:fn:`` — Construction / Rule Function Call
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Links composable geometric operations to their defining proposition or G-Index node while recording formal dependency edges.

- **Syntax**: role ``:fn:`` taking ``Display <target>``
- **Output**: ``<a class="geom-fn" href="..." data-ref-target="..." title="...">Display</a>`` (or ``<span class="geom-fn geom-fn-def">`` when defining the rule locally).

.. code-block:: rst

   Construct :fn:`equilateral_triangle <I.1>` on segment :g:`AB`.

----

2. Right Margin Rail Roles
--------------------------

Introduced in ``v0.13.0`` for ``:layout: book`` pages. See :doc:`margin_rail` for responsive layout rules and live examples.

.. _role-locus:

``:locus:`` — Canonical Paragraph / Passage Locus
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Floats a canonical citation tag (Purple Number, Bekker number, Stephanus page, Summa article, or section locus) into the right margin and attaches a clickable self-permalink anchor to its parent paragraph.

- **Syntax**: role ``:locus:`` taking ``[1a1]``, ``1a1 <ahi-1a1>``, or ``76a31 <bekker-76a31>``
- **Behavior**: Strips redundant outer square brackets from display text, promotes the anchor ``id`` onto the parent ``<p>`` when placed at paragraph start (so ``#anchor`` targets highlight the entire paragraph), and falls back to an inline monospace pill on mobile screens.
- **Automatic Promotion** (``:layout: book``): Existing codices do **not** need manual ``:locus:`` rewrites—``promote_book_margin_loci()`` in :mod:`photon_platform.publish.book` automatically promotes:

  - Leading ``**[tag]**`` tags (Engelbart Purple Numbers ``**[1a1]**``, Aquinas ``**[I q. 84 a. 6 arg. 1]**`` / ``**[lib. 1 l. 19 n. 1]**``), while ignoring numbered ``**1.**`` paragraphs, descriptive ``·`` headings, tables, footnotes, lists, and admonitions.
  - Aristotle ``.. _bekker-...:`` and Plato ``.. _stephanus-...:`` paragraph targets (numerically sorted and collapsed, e.g., ``76a31``, ``76b``, ``509e–510a``, ``510c–d``).
  - Inline Greek column markers such as ``[1016b]`` inside Bekker-indexed Greek paragraphs.

.. code-block:: rst

   :locus:`[1a1] <ahi-1a1>` By augmenting human intellect we mean increasing
   the capability of a man to approach a complex problem situation.

.. _role-margin:

``:margin:`` — Inline Marginalia / Sidenote
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Anchors an authentic marginal gloss, printed marginal citation, or concise sidenote directly inside a paragraph so it floats into the right margin **on the exact line of its anchor** instead of being banished to bottom footnotes.

- **Syntax**:

  - **Standard unmarked marginal note**: ``:margin:`` with ``Fol. 115. 117.`` (preceded mid-paragraph by a backslash-space escape)
  - **Explicit historical callout mark** (``*``, ``†``, ``‡``, ``§``, ``#``, ``¶``, ``[a]``, digit, or single letter): ``:margin:`` with ``* <Cave ambiguitatem.>``
  - **Lightweight inline emphasis**: supports ``*italic*``, ``**bold**``, double-backtick code, and ``\*`` literal asterisks without emitting Docutils warnings.
  - **Whole-note Sphinx / InterSphinx link**: ``:margin:`` with ``2. sexti. <euclid:vi.2>`` resolves through Sphinx's standard ``:ref:`` / InterSphinx resolver (falling back to clean display text in standalone ``publish folio`` previews).

- **RST Spacing Rule**: Prefix mid-paragraph notes with an escaped space (backslash + space immediately before ``:margin:``, as shown below) so desktop prose renders with zero stray spaces before punctuation and zero double spaces mid-sentence.
- **Responsive Behavior**: On desktop (``>= 52rem`` container), unmarked notes take zero horizontal width in the prose while ``js/margin_notes.js`` snaps each note to its anchor line and prevents collisions; explicit callout marks (``*``, ``†``) stay visible as crisp superscripts. On narrow/mobile screens (``< 52rem``), every note collapses behind a compact clickable ``.margin-toggle`` pill (``◦`` or the custom mark).
- **Rich / Multi-Paragraph Notes**: Use the block ``.. margin::`` (or ``.. marginalia::``) directive when a marginal note contains multiple paragraphs, multiple inline roles, math blocks, or figures.

.. code-block:: rst

   Sit triangulum :g:`ABC`, & in eo data puncta :g:`FE`\ :margin:`tab. 5. fig. 44.`,
   ergo linea :g:`EK` parallela erit diametro :g:`BG`\ :margin:`2. sexti. <euclid:vi.2>`.

.. _role-just:

``:just:`` — Deductive Justification
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Links a deductive step to the supporting definition, postulate, common notion, or prior proposition (locally or cross-codex via InterSphinx) with a hover tooltip displaying the target's enunciation.

- **Syntax**: role ``:just:`` taking bracketed ``[Post. 3] <euclid:i.post.3>`` or unbracketed ``Prop. I.1 <euclid:i.1>``
- **Marginal vs. Inline Distinction**:
  - **Bracketed** justifications (``[Post. 3]``, ``[Def. 15]``, ``[C. N. 1]``, ``[I. 4]``) receive ``class="justification margin-just"`` and float cleanly into the right margin rail beside their proof line (Heath's Euclid style).
  - **Unbracketed** prose citations (``Prop. I.1`` in Proclus or Pacioli commentary) receive ``class="justification justification-inline"`` and remain inline in the sentence.
  - Inside tables, footnotes, and ``.geom-steps-viewport``, justifications are fenced to remain inline/local.

.. code-block:: rst

   With centre :g:`A` and distance :g:`AB` let the circle :g:`BCD` be described;
   :just:`[Post. 3] <euclid:i.post.3>`

----

3. Diplomatic & Scholarly Apparatus Roles
-----------------------------------------

.. _role-line:

``:line:`` — Diplomatic Line Number
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Renders a subtle diplomatic folio line-number superscript (``<sup class="line-num" data-line="14">14</sup>``) for critical apparatus or line-by-line manuscript alignment.

.. code-block:: rst

   :line:`14` Quoniam igitur :g:`FB` contingit sectionem in :g:`F`.

.. _role-person:

``:person:`` — Historical Person Reference
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Links a name in prose to its structured biographical record in ``people/`` (or ``resources/persons.json``) with small-caps typography and automatic bidirectional ``.. backlinks::`` registration.

- **Syntax**: role ``:person:`` taking ``Display <slug>`` or bare ``Name``

.. code-block:: rst

   Timaeus Locrensis apud :person:`Platonem <plato>` defendit;
   :person:`Proclus <proclus>` stabilivit.

.. _role-cite:

``:cite:`` — Bibliographic Citation Reference
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Links an inline reference to a bibliographic record in ``bibliography/`` (or ``resources/citations.json``) and registers the citing passage for automated ``.. backlinks::``.

- **Syntax**: role ``:cite:`` taking ``Display <citation_key>`` or bare ``citation_key``

.. code-block:: rst

   See :cite:`Heath 1908, Vol. I, p. 241 <heath-1908>`.

.. _role-term:

``:term:`` — Glossary & Concept Reference
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Overrides Sphinx's default ``std:term`` role to resolve canonical scholarly concepts against ``glossary.json`` / ``glossary.rst`` with hover definitions and bidirectional ``.. backlinks::`` support.

- **Syntax**: role ``:term:`` taking ``Display <term_slug>`` or bare ``Term``

.. code-block:: rst

   Construct the :term:`Divine Proportion <sectio-divina>` on a finite straight line.
