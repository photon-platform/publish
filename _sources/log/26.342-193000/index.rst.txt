:date: 26.342-193000
:author: phi
:type: log
:tags: release, v0.15.0

==========================================================================================
First-Class :subtitle: Metadata, Static EPUB 3 Back Matter & Symlink/CDATA Fixes (v0.15.0)
==========================================================================================

* **added**: First-class ``:subtitle:`` field metadata across HTML (``<p class="book-page-subtitle">``), Book Outline trees, and EPUB 3 templates without parent-to-child leaks.
* **added**: Hardlink-staged static EPUB 3 Back Matter assembly in ``publish.py`` (``glossary.rst`` / ``backmatter_glossary.rst``, ``backmatter_bibliography.rst``, ``backmatter_people.rst``) without duplicating files in ``docsrc/``.
* **fixed**: Computed logical un-resolved ``srcdir`` paths in :class:`~photon_platform.publish.images.processor.ImageProcessor` so staged EPUB trees process figures and SVGs reliably.
* **fixed**: Unwrapped ``<![CDATA[ ... ]]>`` blocks inside ``_scope_svg_styles()`` in ``images/directive.py`` so embedded SVG ``<style>`` sheets produce strictly well-formed XHTML inside EPUB 3 packages.
