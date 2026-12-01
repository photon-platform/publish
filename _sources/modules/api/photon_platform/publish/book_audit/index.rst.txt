photon_platform.publish.book_audit
==================================

.. py:module:: photon_platform.publish.book_audit

.. autoapi-nested-parse::

   Book Codex hierarchy, track, collection, apparatus, and folio-traceability compliance linter.



Classes
-------

.. autoapisummary::

   photon_platform.publish.book_audit.BookAuditReport


Functions
---------

.. autoapisummary::

   photon_platform.publish.book_audit.audit_repo_books


Module Contents
---------------

.. py:class:: BookAuditReport

   .. py:attribute:: repo
      :type:  str


   .. py:attribute:: book_roots
      :type:  list[str]
      :value: []



   .. py:attribute:: non_english_first_tracks
      :type:  list[dict[str, str]]
      :value: []



   .. py:attribute:: legacy_track_filenames
      :type:  list[str]
      :value: []



   .. py:attribute:: nested_book_titles
      :type:  list[str]
      :value: []



   .. py:attribute:: duplicate_collection_toctree
      :type:  list[str]
      :value: []



   .. py:attribute:: contrived_toc_alongside_collection
      :type:  list[str]
      :value: []



   .. py:attribute:: duplicated_apparatus
      :type:  list[str]
      :value: []



   .. py:attribute:: redundant_track_lists_in_body
      :type:  list[str]
      :value: []



   .. py:attribute:: split_words_across_folios
      :type:  list[str]
      :value: []



   .. py:attribute:: track_folio_parity_mismatches
      :type:  list[dict[str, Any]]
      :value: []



   .. py:attribute:: non_book_embeds_in_tracks
      :type:  list[str]
      :value: []



   .. py:attribute:: missing_summaries
      :type:  list[str]
      :value: []



   .. py:attribute:: folio_layer_gaps
      :type:  list[dict[str, Any]]
      :value: []



   .. py:attribute:: unlinked_euclid_refs
      :type:  list[dict[str, Any]]
      :value: []



   .. py:attribute:: missing_card_excerpts
      :type:  list[str]
      :value: []



   .. py:property:: issue_count
      :type: int



   .. py:property:: advisory_count
      :type: int



   .. py:property:: unlinked_euclid_ref_total
      :type: int



   .. py:method:: to_dict() -> dict[str, Any]


.. py:function:: audit_repo_books(repo_root: pathlib.Path) -> BookAuditReport

   Audit a repository's docsrc/ and resources/ against the canonical GEOMETOR Book Codex standard.


