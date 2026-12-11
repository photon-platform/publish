photon_platform.publish.svg_compare
===================================

.. py:module:: photon_platform.publish.svg_compare

.. autoapi-nested-parse::

   Canonical SVG-to-scan comparison and visual diff engine for GEOMETOR folios.

   Provides precision/recall pixel overlap scoring against archival paper crops,
   structural `.euclid-graphic` conformance checks, and 3-panel visual comparison
   composites (`Scan | SVG | Registered Diff`) for `publish folio-compare`.



Classes
-------

.. autoapisummary::

   photon_platform.publish.svg_compare.GraphicPair
   photon_platform.publish.svg_compare.ScanOnlyGraphic
   photon_platform.publish.svg_compare.CompareResult


Functions
---------

.. autoapisummary::

   photon_platform.publish.svg_compare.discover_folio_graphics
   photon_platform.publish.svg_compare.inspect_svg_conformance
   photon_platform.publish.svg_compare.render_svg_to_png
   photon_platform.publish.svg_compare.compare_svg_to_scan
   photon_platform.publish.svg_compare.compare_repo_graphics


Module Contents
---------------

.. py:class:: GraphicPair

   Matched `<NNNN>.g<k>.png` archival crop and `<NNNN>.g<k>.svg` vector.


   .. py:attribute:: edition
      :type:  str


   .. py:attribute:: folio
      :type:  str


   .. py:attribute:: graphic_id
      :type:  str


   .. py:attribute:: scan_png
      :type:  pathlib.Path


   .. py:attribute:: svg_path
      :type:  pathlib.Path


   .. py:attribute:: caption
      :type:  str
      :value: ''



   .. py:attribute:: graphic_type
      :type:  str
      :value: 'diagram'



   .. py:attribute:: publish_png
      :type:  bool
      :value: False



   .. py:attribute:: diagram_bbox
      :type:  tuple[int, int, int, int] | None
      :value: None



   .. py:attribute:: white_point
      :type:  int | None
      :value: None



.. py:class:: ScanOnlyGraphic

   Archival crop `<NNNN>.g<k>.png` that has no paired `.svg` file yet.


   .. py:attribute:: edition
      :type:  str


   .. py:attribute:: folio
      :type:  str


   .. py:attribute:: graphic_id
      :type:  str


   .. py:attribute:: scan_png
      :type:  pathlib.Path


   .. py:attribute:: caption
      :type:  str
      :value: ''



   .. py:attribute:: graphic_type
      :type:  str
      :value: 'diagram'



   .. py:attribute:: publish_png
      :type:  bool
      :value: False



   .. py:method:: to_dict() -> dict[str, Any]


.. py:class:: CompareResult

   Comparison metrics and optional composite path for a single SVG/scan pair.


   .. py:attribute:: edition
      :type:  str


   .. py:attribute:: folio
      :type:  str


   .. py:attribute:: graphic_id
      :type:  str


   .. py:attribute:: scan_png
      :type:  pathlib.Path


   .. py:attribute:: svg_path
      :type:  pathlib.Path


   .. py:attribute:: width
      :type:  int


   .. py:attribute:: height
      :type:  int


   .. py:attribute:: svg_viewbox
      :type:  tuple[float, float, float, float] | None


   .. py:attribute:: aspect_diff_pct
      :type:  float


   .. py:attribute:: svg_on_scan_pct
      :type:  float


   .. py:attribute:: scan_covered_pct
      :type:  float


   .. py:attribute:: f1_score
      :type:  float


   .. py:attribute:: scan_ink_pixels
      :type:  int


   .. py:attribute:: svg_ink_pixels
      :type:  int


   .. py:attribute:: warnings
      :type:  list[str]


   .. py:attribute:: compare_png
      :type:  pathlib.Path | None
      :value: None



   .. py:attribute:: caption
      :type:  str
      :value: ''



   .. py:attribute:: graphic_type
      :type:  str
      :value: 'diagram'



   .. py:attribute:: diagram_bbox
      :type:  tuple[int, int, int, int] | None
      :value: None



   .. py:method:: to_dict() -> dict[str, Any]


.. py:function:: discover_folio_graphics(repo_path: pathlib.Path, edition: str | None = None, folio: str | None = None, graphic: str | None = None) -> tuple[list[GraphicPair], list[ScanOnlyGraphic]]

   Discover `.g<k>.png`/`.svg` pairs and scan-only crops across `resources/*/folios/`.


.. py:function:: inspect_svg_conformance(svg_text: str) -> tuple[tuple[float, float, float, float] | None, list[str]]

   Inspect SVG XML for canonical 5-layer structure, viewBox, and script/ID hygiene.


.. py:function:: render_svg_to_png(svg_path: pathlib.Path, width: int, height: int, out_png: pathlib.Path) -> None

   Rasterize an SVG onto a crisp white background at exact pixel `(width, height)`.


.. py:function:: compare_svg_to_scan(scan_png: pathlib.Path, svg_path: pathlib.Path, *, edition: str = '', folio: str = '', graphic_id: str = '', caption: str = '', graphic_type: str = 'diagram', diagram_bbox: tuple[int, int, int, int] | None = None, white_point: int | None = None, out_compare_png: pathlib.Path | None = None, tolerance: int = 4) -> CompareResult

   Compare a single `.svg` against its `.png` scan crop using Pillow dilation overlap.


.. py:function:: compare_repo_graphics(repo_path: pathlib.Path, *, edition: str | None = None, folio: str | None = None, graphic: str | None = None, out_dir: pathlib.Path | None = None, tolerance: int = 4, render_images: bool = True) -> dict[str, Any]

   Compare all matched `.g<k>.png`/`.svg` folio graphics in a repository.


