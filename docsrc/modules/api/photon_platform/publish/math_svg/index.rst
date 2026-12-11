photon_platform.publish.math_svg
================================

.. py:module:: photon_platform.publish.math_svg

.. autoapi-nested-parse::

   Offline LaTeX math prerendering into self-contained EPUB 3 SVG 1.1.



Attributes
----------

.. autoapisummary::

   photon_platform.publish.math_svg.SVG_NS


Functions
---------

.. autoapisummary::

   photon_platform.publish.math_svg.shutdown_math_svg_worker
   photon_platform.publish.math_svg.render_math_to_svg


Module Contents
---------------

.. py:data:: SVG_NS
   :value: 'http://www.w3.org/2000/svg'


.. py:function:: shutdown_math_svg_worker() -> None

   Terminate the persistent Node.js MathJax SVG worker if running.


.. py:function:: render_math_to_svg(latex_str: str, *, inline: bool = True) -> str | None

   Prerender a LaTeX math string into a self-contained EPUB 3 SVG 1.1 element.


