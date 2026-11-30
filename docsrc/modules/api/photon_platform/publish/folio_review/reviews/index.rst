photon_platform.publish.folio_review.reviews
============================================

.. py:module:: photon_platform.publish.folio_review.reviews

.. autoapi-nested-parse::

   Persistent review and vetting status tracker for folios.

   Stores vetting checklist, review status, and notes in `folio_reviews.json`
   inside the edition's `resources/<edition>/` directory.



Classes
-------

.. autoapisummary::

   photon_platform.publish.folio_review.reviews.ReviewManager


Module Contents
---------------

.. py:class:: ReviewManager(storage_path: pathlib.Path | None = None)

   Manages reading and writing vetting / review records for folios.


   .. py:method:: get_review(volume: str, folio: str) -> dict[str, Any]

      Get review record for a specific folio, returning default if unreviewed.



   .. py:method:: set_review(volume: str, folio: str, status: str, checklist: dict[str, bool] | None = None, notes: str = '', reviewer: str | None = 'phi') -> dict[str, Any]

      Save or update review record for a specific folio.



   .. py:method:: get_all_reviews() -> dict[str, dict[str, Any]]

      Return all stored reviews.



   .. py:method:: get_review_stats(volume: str | None = None) -> dict[str, int]

      Return count breakdown of review statuses, optionally scoped to a single volume/book.



