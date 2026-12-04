:layout: book
:order: 3
:tags: marginalia, loci, justifications, layout, book
:excerpt: Live interactive demonstration and architecture guide for the unified Right Margin Rail—floating canonical loci, Euclid justifications, and printed marginalia across QHD, laptop, and mobile screens.

.. _usage-margin-rail:

Right Margin Rail (Loci, Justifications & Marginalia)
=====================================================

.. rubric:: Live ``:layout: book`` Demonstration & Architecture Guide (``v0.13.0``)

In traditional printed mathematics and philosophy—from Linz 1619 (*Harmonices Mundi*) and Milan 1678 (*De lineis rectis*) to Bekker's Aristotle, Stephanus's Plato, Heath's Euclid, and Engelbart's 1962 Purple Numbers—the **outer margin** carries three distinct scholarly instruments: canonical paragraph locators, deductive justifications, and authentic authorial marginalia.

``photon-platform/publish`` unifies all three into a single **Right Margin Rail** so marginalia stay beside the exact sentence they illuminate rather than being banished to bottom footnotes.

----

Live Demonstration
------------------

Resize the browser window on this page to observe all three responsive tiers live (centered ``46rem`` spread on ``1920px+``/QHD, smoothly left-shifted spread on ``1440px–1760px`` laptops, and inline pills + clickable ``◦`` / ``*`` disclosure buttons on mobile).

1. Canonical Paragraph Loci (Auto-Promoted & ``:locus:``)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

.. _demo-ahi-1a1:

**[1a1]** Leading bold bracketed tags like Engelbart's Purple Numbers or Aquinas's Summa/Commentary loci are automatically promoted into the right margin without editing legacy RST files. Clicking ``1a1`` links directly to this paragraph anchor and highlights the passage.

.. _bekker-76a31:

Aristotle ``.. _bekker-...:`` and Plato ``.. _stephanus-...:`` targets above a paragraph are likewise promoted automatically, numerically sorted, and collapsed into compact ranges (such as ``76a31``, ``76b``, or ``509e–510a``).

:locus:`[IV.7.1] <demo-explicit-locus>` New texts can declare canonical locators explicitly using the ``:locus:`` role, which attaches its anchor directly to the containing paragraph.

2. Deductive Justifications (``:just:``, ``.. assertion::``, ``.. subclause::``)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

With centre A and distance AB let the circle BCD be described; :just:`[Post. 3]`

.. assertion:: [Def. 15]

   AC is equal to AB.

.. subclause:: [C. N. 1]

   Therefore CA is also equal to CB.

Unbracketed commentary citations like :just:`Prop. I.1` remain inline inside running prose so historical scholia (Proclus, Pacioli) read naturally.

3. Inline & Block Marginalia (``:margin:`` & ``.. margin::``)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

.. margin:: Block Note
   :folio: demo:0001

   Use ``.. margin::`` (or ``.. marginalia::``) for multi-paragraph notes,
   multiple roles, math (:math:`a^2 + b^2 = c^2`), or compact figures.

Kepler's printed marginalia float cleanly beside their exact anchor line without interrupting prose rhythm\ :margin:`Fol. 115. 117.`—and when the original print carries an explicit callout mark, the symbol stays visible as a crisp superscript\ :margin:`* <Beware of ambiguity: explicit callout marks stay visible on both desktop and mobile.>` while unmarked notes introduce zero horizontal spacing gap in desktop prose.

Multiple marginal notes within a tight paragraph\ :margin:`First note in a dense cluster.` are automatically separated vertically by ``js/margin_notes.js``\ :margin:`Second note pushed cleanly below the first with an 8px gap so notes never overlap.` while genuine textual or diplomatic footnotes [1]_ remain at the bottom of the page where critical apparatus belongs.

.. [1] *Nota diplomatica*: Genuine textual variants, misprints, and modern editorial commentary stay in standard RST footnotes—separate from the author's printed marginalia.

----

Responsive Layout Geometry
--------------------------

The rail adapts via CSS container queries on ``.book-content`` (``container-name: book-content``) so it responds cleanly whether sidebars are open or collapsed:

.. list-table:: Responsive Right Margin Breakpoints
   :header-rows: 1
   :widths: 24 22 54

   * - Viewport Tier
     - ``.book-content`` Width
     - Layout Behavior
   * - **Wide / QHD** (``1920px+`` / ``2560px``)
     - ``>= 78rem``
     - ``46rem`` reading column stays dead-center; ``14rem–15.5rem`` right margin rail floats in the natural outer whitespace.
   * - **Medium Laptop** (``1440px–1760px``)
     - ``52rem .. 77.99rem``
     - Reading column shifts left via ``padding-right`` on ``.has-margin-rail > section`` so headings, SVG figures, assertions, and prose move in lockstep while keeping the right rail visible between both sidebars.
   * - **Narrow / Mobile** (``< 52rem``)
     - ``< 52rem``
     - Loci render as compact inline pills; Euclid justifications right-float inside the line; ``:margin:`` notes collapse behind interactive ``.margin-toggle`` buttons; ``.. margin::`` blocks render as left-bordered inset cards.

Safety Fences & Secondary Formats
---------------------------------

- **Fenced Containers**: Tables, ``aside.footnote``, ``.geom-steps-viewport``, and ``details.book-collapse`` force all loci, justifications, and marginalia to remain local/inline.
- **Collision & Footer Guard**: ``static/js/margin_notes.js`` snaps inline ``:margin:`` notes to their exact anchor line, resolves vertical collisions greedily (``8px`` minimum gap), and adds bottom clearance when trailing marginalia extend past the last body line.
- **Print & EPUB 3.3**: ``print.scss`` styles marginalia as clean right-floated print boxes with ``break-inside: avoid``; ``epub.css`` renders graceful inline locus badges and left-accented aside boxes compatible with reflowable e-readers.
