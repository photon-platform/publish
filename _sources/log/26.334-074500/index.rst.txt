:type: log
:date: 26.334-074500
:author: phi
:tags: agents, skills, publish, scriptorium-codex, hero-cards

Unified Publish Agent, Modular Scriptorium References & Hero Card Docs (v0.8.1)
===============================================================================

.. summary::

   Consolidated ``scriptorium.md`` and ``folio-curator.md`` into the unified
   two-mode ``agents/publish.md`` subagent (with ``publish`` MCP enabled), added
   ``skills/publish/SKILL.md`` documenting the unified ``.. card:: :layout: hero``
   homepage standard and all 9 CLI/MCP tools, and split ``scriptorium-codex``
   into a concise router plus four phase references encoding folio-level
   interactive wiring before deterministic ``publish assemble``.

Verification
------------

- Synced ``photon-platform/publish/.venv`` on Python 3.13 with ``[dependency-groups] dev``.
- Verified ``uv run --no-sync pytest``, ``ruff check``, and ``publish build``.
