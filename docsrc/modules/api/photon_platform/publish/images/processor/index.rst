photon_platform.publish.images.processor
========================================

.. py:module:: photon_platform.publish.images.processor

.. autoapi-nested-parse::

   Image processing logic.



Attributes
----------

.. autoapisummary::

   photon_platform.publish.images.processor.CARD_SPECS


Classes
-------

.. autoapisummary::

   photon_platform.publish.images.processor.ImageProcessor


Module Contents
---------------

.. py:data:: CARD_SPECS
   :type:  dict[str, dict[str, int]]

.. py:class:: ImageProcessor(app: Any)

   Handles image processing including resizing, format conversion (WebP), and caching.


   .. py:attribute:: app


   .. py:attribute:: srcdir


   .. py:attribute:: outdir


   .. py:attribute:: final_images_dir


   .. py:attribute:: thumbs_dir


   .. py:method:: ensure_dirs() -> None

      Ensure that the cache and final image directories exist.



   .. py:method:: get_image_hash(source_path: pathlib.Path, width: int, options: str) -> str

      Generate a unique hash based on file content and processing options.

      :param source_path: Path to the source image.
      :param width: Width of the resized image.
      :param options: String representation of processing options.

      :returns: The SHA256 hash of the image and options.



   .. py:method:: process_image(rel_source_path: str, options: dict | None = None) -> dict[str, str]

      Process an image generating variants.

      :returns: Paths to the processed 'main' and 'thumb' images relative to output root.
      :rtype: dict



   .. py:method:: process_card_image(source_path: pathlib.Path | str) -> dict[str, Any] | None

      Generate cached WebP `thumb` (480w) and `hero` (960w) card variants in `outdir/_thumbs`.

      Returns a dict containing relative URIs and intrinsic pixel dimensions, or `None`
      if `source_path` is not a readable raster image.



