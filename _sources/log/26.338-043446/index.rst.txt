:type: log
:date: 26.338-043446
:author: phi
:tags: docs, directives, roles, marginalia, usage, publish

Complete Directives, Roles & Live Right Margin Rail Documentation (v0.13.1)
===========================================================================

.. summary::

   Published complete user-facing reference documentation in ``docsrc/usage/``
   covering all **22 custom directives** (24 including aliases), all **11
   semantic inline roles**, automatic canonical locus promotion, and a live
   ``:layout: book`` interactive demonstration of the Right Margin Rail.

What Was Added
--------------

- :doc:`/usage/directives`: Full syntax, options, HTML semantics, and examples
  for proof blocks (``.. enunciation::``, ``.. signature::``, ``.. assertion::``,
  ``.. subclause::`` / ``.. sub-clause::``, ``.. step::``, ``.. qed::``,
  ``.. porism::``, ``.. lemma::``, ``.. scholium::``), right-margin & archival
  blocks (``.. margin::`` / ``.. marginalia::``, ``.. folio::``,
  ``.. collapse::``), media (``.. picture::``), collections/cards/navigation
  (``.. collection::``, ``.. people-directory::``, ``.. reference-directory::``,
  ``.. source-directory::``, ``.. card::``, ``.. summary::``,
  ``.. book-outline::``), and scholarly apparatus automation
  (``.. citation-formats::``, ``.. backlinks::``).
- :doc:`/usage/roles`: Complete reference for all 11 inline roles
  (``:g:``, ``:eq:``, ``:coincide:``, ``:fn:``, ``:locus:``, ``:margin:``,
  ``:just:``, ``:line:``, ``:person:``, ``:cite:``, ``:term:``), RST spacing
  rules, standalone ``publish folio`` compatibility, and automatic Bekker /
  Stephanus / Aquinas / Engelbart locus promotion.
- :doc:`/usage/margin_rail`: Live ``:layout: book`` showcase rendering
  auto-promoted Purple Numbers, Bekker anchors, explicit ``:locus:``, Euclid
  justifications, inline & block marginalia, and collision resolution directly
  inside ``publish``'s own documentation site.
