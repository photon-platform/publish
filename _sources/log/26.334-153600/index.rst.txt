:type: log
:date: 26.334-153600
:author: phi
:tags: lint, docs, todos, skills, publish

Lint Cleanup, Deprecation Fixes, Skill Sync & Todo Triage (v0.10.4)
===================================================================

.. summary::

   Applied 501 safe ``ruff`` Python 3.13 fixes across ``src/`` and ``tests/``,
   preserved ``#occ-*`` backlink anchors for standalone citing pages in
   ``bibliography._resolve_default_english_doc``, fixed Sphinx AutoAPI
   docstring warnings and Docutils deprecation warnings
   (``doctree.findall``, ``publish_parts(writer=...)``), synced
   ``skills/publish/SKILL.md`` with ``v0.8.2``–``v0.10.3``, and retired 6
   shipped Dec 2025 todos from ``docsrc/todos/``.

Verification
------------

- Verified full ``uv run --no-sync pytest`` suite and clean ``publish build``
  (zero local Sphinx warnings).
