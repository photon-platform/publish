photon_platform.publish.epub_cover
==================================

.. py:module:: photon_platform.publish.epub_cover

.. autoapi-nested-parse::

   Deterministic GEOMETOR Press EPUB 3 cover generator (`1600×2560` RGB JPEG).

   Synthesizes publication-grade e-reader cover artwork aligned with the three
   GEOMETOR Press lookbook archetypes (`nocturnal`, `aldine`, `blueprint`) directly
   from a Book Codex's frontmatter metadata and hero `:card_image:`, or fits an
   explicit `:cover_image:` override when provided.



Attributes
----------

.. autoapisummary::

   photon_platform.publish.epub_cover.COVER_WIDTH
   photon_platform.publish.epub_cover.COVER_HEIGHT


Functions
---------

.. autoapisummary::

   photon_platform.publish.epub_cover.generate_epub_cover


Module Contents
---------------

.. py:data:: COVER_WIDTH
   :value: 1600


.. py:data:: COVER_HEIGHT
   :value: 2560


.. py:function:: generate_epub_cover(output_path: pathlib.Path, *, repo_name: str, book_slug: str, docsrc_dir: pathlib.Path, book_srcdir: pathlib.Path, metadata: dict[str, Any]) -> pathlib.Path

   Generate a `1600×2560` RGB JPEG cover image for an EPUB 3 Book Codex.


