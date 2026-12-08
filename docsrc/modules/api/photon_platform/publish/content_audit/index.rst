photon_platform.publish.content_audit
=====================================

.. py:module:: photon_platform.publish.content_audit

.. autoapi-nested-parse::

   Rendered-HTML and RST content hygiene auditor for tables, collections, and process leakage.



Classes
-------

.. autoapisummary::

   photon_platform.publish.content_audit.ContentHygieneReport


Functions
---------

.. autoapisummary::

   photon_platform.publish.content_audit.audit_content_hygiene


Module Contents
---------------

.. py:class:: ContentHygieneReport

   Structured content & table hygiene report for a single repository.


   .. py:attribute:: repo
      :type:  str


   .. py:attribute:: scanned_html
      :type:  int
      :value: 0



   .. py:attribute:: scanned_tables
      :type:  int
      :value: 0



   .. py:attribute:: unwrapped_tables
      :type:  list[dict[str, Any]]
      :value: []



   .. py:attribute:: tables_duplicating_collection
      :type:  list[dict[str, Any]]
      :value: []



   .. py:attribute:: manual_index_tables
      :type:  list[dict[str, Any]]
      :value: []



   .. py:attribute:: redundant_single_row_conspectus
      :type:  list[dict[str, Any]]
      :value: []



   .. py:attribute:: folio_audit_tables
      :type:  list[str]
      :value: []



   .. py:attribute:: internal_process_leakage
      :type:  list[dict[str, Any]]
      :value: []



   .. py:property:: issue_count
      :type: int



   .. py:property:: ok
      :type: bool



   .. py:method:: to_dict() -> dict[str, Any]


.. py:function:: audit_content_hygiene(repo_root: pathlib.Path | str) -> ContentHygieneReport

   Audit rendered HTML under ``docs/`` for table layout, redundancy, and process leakage.


