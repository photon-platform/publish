photon_platform.publish.epub_postprocess
========================================

.. py:module:: photon_platform.publish.epub_postprocess

.. autoapi-nested-parse::

   Post-processing and EPUB 3 validation for strict reader compatibility (Google Play Books, EPUBCheck).



Attributes
----------

.. autoapisummary::

   photon_platform.publish.epub_postprocess.SVG_NS
   photon_platform.publish.epub_postprocess.XLINK_NS
   photon_platform.publish.epub_postprocess.XHTML_NS
   photon_platform.publish.epub_postprocess.OPF_NS
   photon_platform.publish.epub_postprocess.DC_NS
   photon_platform.publish.epub_postprocess.EPUB_OPS_NS
   photon_platform.publish.epub_postprocess.NCX_NS


Functions
---------

.. autoapisummary::

   photon_platform.publish.epub_postprocess.finalize_epub
   photon_platform.publish.epub_postprocess.validate_epub
   photon_platform.publish.epub_postprocess.run_epubcheck
   photon_platform.publish.epub_postprocess.check_epub
   photon_platform.publish.epub_postprocess.collect_epub_paths


Module Contents
---------------

.. py:data:: SVG_NS
   :value: 'http://www.w3.org/2000/svg'


.. py:data:: XLINK_NS
   :value: 'http://www.w3.org/1999/xlink'


.. py:data:: XHTML_NS
   :value: 'http://www.w3.org/1999/xhtml'


.. py:data:: OPF_NS
   :value: 'http://www.idpf.org/2007/opf'


.. py:data:: DC_NS
   :value: 'http://purl.org/dc/elements/1.1/'


.. py:data:: EPUB_OPS_NS
   :value: 'http://www.idpf.org/2007/ops'


.. py:data:: NCX_NS
   :value: 'http://www.daisy.org/z3986/2005/ncx/'


.. py:function:: finalize_epub(epub_path: str | pathlib.Path) -> dict[str, Any]

   Post-process an EPUB 3 archive for strict EPUBCheck / Google Play Books compliance.


.. py:function:: validate_epub(epub_path: str | pathlib.Path) -> list[str]

   Validate an EPUB 3 archive against strict structural and Play Books rules.


.. py:function:: run_epubcheck(epub_path: str | pathlib.Path) -> dict[str, Any]

   Run external W3C epubcheck if available on the system.


.. py:function:: check_epub(epub_path: str | pathlib.Path, *, use_epubcheck: bool = True) -> dict[str, Any]

   Run built-in strict EPUB 3 validation plus optional W3C epubcheck.


.. py:function:: collect_epub_paths(targets: collections.abc.Sequence[str | pathlib.Path]) -> list[pathlib.Path]

   Expand explicit files and directories into sorted unique resolved .epub paths.


