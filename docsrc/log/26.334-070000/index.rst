:type: log
:date: 26.334-070000
:author: phi
:tags: folio-assemble, mcp, sphinx, book-audit

First-Class ``publish assemble``, MCP ``publish_audit_book``, and Warm-Build Isolation (v0.8.0)
===============================================================================================

.. summary::

   ``photon-platform/publish`` v0.8.0 promotes ``folio_assemble`` to a first-class
   ``publish assemble`` CLI command and ``publish_assemble`` MCP tool, adds
   ``publish_audit_book`` to the MCP server, fixes the warm-process ``publish_build``
   MCP ``RecursionError``, and isolates Docutils registries across repeated in-process
   Sphinx builds.

Architectural Summary
---------------------

1. **First-Class ``publish assemble`` CLI & ``publish_assemble`` MCP Tool**:
   ``folio_assemble.assemble_repo`` discovers ``src/**/assemble.py`` in any target
   repository—supporting both multi-edition registries (e.g. ``geometor/kepler``)
   and single-edition codices (``hoenen``, ``lemoine``, ``ceva``, ``steiner``,
   ``petersen``, ``mascheroni``), delegating cleanly to ``<repo>/.venv/bin/python``
   when an assembler imports repo-specific libraries (e.g. ``geometor.model``),
   and falling back to ``audit_edition_structure`` when no assembler exists yet.
2. **``publish_audit_book`` MCP Tool**: Exposes ``book_audit.audit_repo_books``
   with ``strict=true`` zero-advisory gating directly over MCP JSON-RPC.
3. **Warm-Process ``publish_build`` MCP ``RecursionError`` & Isolation Fix**:
   Stashes original Docutils methods directly on ``RSTState`` and
   ``BaseHTMLTranslator`` in ``directives/elements.py`` so hot-reloading editable
   submodules in ``publish mcp`` can never self-wrap into infinite recursion,
   and wraps HTML/EPUB builds in ``_isolated_sphinx_docutils`` (``patch_docutils``
   + ``docutils_namespace`` + role-registry reset) to eliminate spurious
   ``[app.add_node]`` / ``[app.add_role]`` warnings across consecutive builds.

Verification
------------

- **89/89** tests passing in ``photon-platform/publish`` (including hot-reload
  recursion tests, multi-build warning-free isolation tests, and ``publish assemble``
  + ``publish_audit_book`` CLI/MCP tests).
- Verified ``publish assemble --check`` across all 7 auditable folio repositories
  (``kepler``, ``hoenen``, ``lemoine``, ``ceva``, ``steiner``, ``petersen``,
  ``mascheroni``).
- Removed the relative ``../../photon-platform/publish/src`` ``pythonpath`` entry
  from ``geometor/kepler/pyproject.toml`` (21/21 tests passing).
