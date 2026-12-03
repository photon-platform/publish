photon_platform.publish.directives.elements
===========================================

.. py:module:: photon_platform.publish.directives.elements

.. autoapi-nested-parse::

   Semantic directives for classical mathematical and philosophical texts (Elements, Pacioli, Hoenen).



Attributes
----------

.. autoapisummary::

   photon_platform.publish.directives.elements.VALID_BOOKS
   photon_platform.publish.directives.elements.FIXED_SECTION_LEVELS


Classes
-------

.. autoapisummary::

   photon_platform.publish.directives.elements.enunciation_node
   photon_platform.publish.directives.elements.signature_node
   photon_platform.publish.directives.elements.assertion_node
   photon_platform.publish.directives.elements.subclause_node
   photon_platform.publish.directives.elements.step_node
   photon_platform.publish.directives.elements.qed_node
   photon_platform.publish.directives.elements.porism_node
   photon_platform.publish.directives.elements.lemma_node
   photon_platform.publish.directives.elements.scholium_node
   photon_platform.publish.directives.elements.folio_node
   photon_platform.publish.directives.elements.collapse_node
   photon_platform.publish.directives.elements.margin_block_node
   photon_platform.publish.directives.elements.DualModeDirective
   photon_platform.publish.directives.elements.EnunciationDirective
   photon_platform.publish.directives.elements.AssertionDirective
   photon_platform.publish.directives.elements.SubclauseDirective
   photon_platform.publish.directives.elements.StepDirective
   photon_platform.publish.directives.elements.QedDirective
   photon_platform.publish.directives.elements.PorismDirective
   photon_platform.publish.directives.elements.LemmaDirective
   photon_platform.publish.directives.elements.ScholiumDirective
   photon_platform.publish.directives.elements.FolioDirective
   photon_platform.publish.directives.elements.SignatureDirective
   photon_platform.publish.directives.elements.CollapseDirective
   photon_platform.publish.directives.elements.MarginDirective


Functions
---------

.. autoapisummary::

   photon_platform.publish.directives.elements.infer_justification_target
   photon_platform.publish.directives.elements.parse_justification_arg
   photon_platform.publish.directives.elements.truncate_enunciation
   photon_platform.publish.directives.elements.format_justification_html
   photon_platform.publish.directives.elements.record_dependency
   photon_platform.publish.directives.elements.visit_enunciation_node
   photon_platform.publish.directives.elements.depart_enunciation_node
   photon_platform.publish.directives.elements.visit_signature_node
   photon_platform.publish.directives.elements.depart_signature_node
   photon_platform.publish.directives.elements.visit_assertion_node
   photon_platform.publish.directives.elements.depart_assertion_node
   photon_platform.publish.directives.elements.visit_subclause_node
   photon_platform.publish.directives.elements.depart_subclause_node
   photon_platform.publish.directives.elements.visit_step_node
   photon_platform.publish.directives.elements.depart_step_node
   photon_platform.publish.directives.elements.visit_qed_node
   photon_platform.publish.directives.elements.depart_qed_node
   photon_platform.publish.directives.elements.visit_porism_node
   photon_platform.publish.directives.elements.depart_porism_node
   photon_platform.publish.directives.elements.visit_lemma_node
   photon_platform.publish.directives.elements.depart_lemma_node
   photon_platform.publish.directives.elements.visit_scholium_node
   photon_platform.publish.directives.elements.depart_scholium_node
   photon_platform.publish.directives.elements.format_folio_display
   photon_platform.publish.directives.elements.visit_folio_node
   photon_platform.publish.directives.elements.depart_folio_node
   photon_platform.publish.directives.elements.visit_collapse_node
   photon_platform.publish.directives.elements.depart_collapse_node
   photon_platform.publish.directives.elements.visit_margin_block_node
   photon_platform.publish.directives.elements.depart_margin_block_node
   photon_platform.publish.directives.elements.install_fixed_section_levels
   photon_platform.publish.directives.elements.protect_rst_math_segments
   photon_platform.publish.directives.elements.register_standalone_directives
   photon_platform.publish.directives.elements.setup


Module Contents
---------------

.. py:data:: VALID_BOOKS

.. py:function:: infer_justification_target(display: str, current_book: str | None = None) -> str | None

   Infer canonical target ID(s) from justification display text when <target> is omitted.


.. py:function:: parse_justification_arg(raw_arg: str, current_book: str | None = None) -> tuple[str, str | None]

   Parse a justification string into (display_text, target_id).

   Supports forms:
   - ``[Def. 15] <I.def.15>`` -> ``("[Def. 15]", "I.def.15")``
   - ``[Def. 15]`` -> ``("[Def. 15]", "I.def.15")``
   - ``I.def.15`` -> ``("[I.def.15]", "I.def.15")``


.. py:function:: truncate_enunciation(text: str, max_chars: int = 180) -> str

   Collapse whitespace and truncate a long enunciation cleanly at a word boundary.


.. py:function:: format_justification_html(display: str, target: str | None = None, translator: Any = None, *, marginal: bool | None = None) -> str

   Render an <a class="justification"> or <span class="justification"> HTML fragment.

   When ``marginal`` is ``True`` (or ``None`` and ``display`` is bracketed ``[...]``),
   the element receives ``margin-just`` so Book Codex layouts float it cleanly into
   the right margin rail. Unbracketed prose ``:just:`` citations receive
   ``justification-inline`` and stay inline inside sentences.


.. py:function:: record_dependency(env: Any, target: str | None) -> None

   Record a logical dependency target in the Sphinx build environment.


.. py:class:: enunciation_node(rawsource: str = '', *children, **attributes: Any)

   Bases: :py:obj:`docutils.nodes.General`, :py:obj:`docutils.nodes.Element`


   AST node for an enunciation (protasis) block.


.. py:class:: signature_node(rawsource: str = '', *children, **attributes: Any)

   Bases: :py:obj:`docutils.nodes.General`, :py:obj:`docutils.nodes.Element`


   AST node for a formal proposition/element signature contract block.


.. py:class:: assertion_node(rawsource: str = '', *children, **attributes: Any)

   Bases: :py:obj:`docutils.nodes.General`, :py:obj:`docutils.nodes.Element`


   AST node for a centered proof step / assertion with optional justification.


.. py:class:: subclause_node(rawsource: str = '', *children, **attributes: Any)

   Bases: :py:obj:`docutils.nodes.General`, :py:obj:`docutils.nodes.Element`


   AST node for an indented proof sub-clause with optional justification.


.. py:class:: step_node(rawsource: str = '', *children, **attributes: Any)

   Bases: :py:obj:`docutils.nodes.General`, :py:obj:`docutils.nodes.Element`


   AST node for a structured pseudocode construction/proof step.


.. py:class:: qed_node(rawsource: str = '', *children, **attributes: Any)

   Bases: :py:obj:`docutils.nodes.General`, :py:obj:`docutils.nodes.Element`


   AST node for a conclusion sign-off (Q.E.D. / Q.E.F.).


.. py:class:: porism_node(rawsource: str = '', *children, **attributes: Any)

   Bases: :py:obj:`docutils.nodes.General`, :py:obj:`docutils.nodes.Element`


   AST node for a corollary / porism block.


.. py:class:: lemma_node(rawsource: str = '', *children, **attributes: Any)

   Bases: :py:obj:`docutils.nodes.General`, :py:obj:`docutils.nodes.Element`


   AST node for a lemma block.


.. py:class:: scholium_node(rawsource: str = '', *children, **attributes: Any)

   Bases: :py:obj:`docutils.nodes.General`, :py:obj:`docutils.nodes.Element`


   AST node for a scholium block.


.. py:class:: folio_node(rawsource: str = '', *children, **attributes: Any)

   Bases: :py:obj:`docutils.nodes.General`, :py:obj:`docutils.nodes.Element`


   AST node for a diplomatic folio transition milestone.


.. py:class:: collapse_node(rawsource: str = '', *children, **attributes: Any)

   Bases: :py:obj:`docutils.nodes.General`, :py:obj:`docutils.nodes.Element`


   AST node for a collapsible <details> section with optional count badge.


.. py:class:: margin_block_node(rawsource: str = '', *children, **attributes: Any)

   Bases: :py:obj:`docutils.nodes.General`, :py:obj:`docutils.nodes.Element`


   AST node for a block-level marginal note / sidenote (``.. margin::``).


.. py:function:: visit_enunciation_node(self: Any, node: docutils.nodes.Element) -> None

   HTML visitor for enunciation_node.


.. py:function:: depart_enunciation_node(self: Any, node: docutils.nodes.Element) -> None

   HTML departure visitor for enunciation_node.


.. py:function:: visit_signature_node(self: Any, node: docutils.nodes.Element) -> None

   HTML visitor for signature_node.


.. py:function:: depart_signature_node(self: Any, node: docutils.nodes.Element) -> None

   HTML departure visitor for signature_node.


.. py:function:: visit_assertion_node(self: Any, node: docutils.nodes.Element) -> None

   HTML visitor for assertion_node.


.. py:function:: depart_assertion_node(self: Any, node: docutils.nodes.Element) -> None

   HTML departure visitor for assertion_node.


.. py:function:: visit_subclause_node(self: Any, node: docutils.nodes.Element) -> None

   HTML visitor for subclause_node.


.. py:function:: depart_subclause_node(self: Any, node: docutils.nodes.Element) -> None

   HTML departure visitor for subclause_node.


.. py:function:: visit_step_node(self: Any, node: docutils.nodes.Element) -> None

   HTML visitor for step_node.


.. py:function:: depart_step_node(self: Any, node: docutils.nodes.Element) -> None

   HTML departure visitor for step_node.


.. py:function:: visit_qed_node(self: Any, node: docutils.nodes.Element) -> None

   HTML visitor for qed_node.


.. py:function:: depart_qed_node(self: Any, node: docutils.nodes.Element) -> None

   HTML departure visitor for qed_node.


.. py:function:: visit_porism_node(self: Any, node: docutils.nodes.Element) -> None

   HTML visitor for porism_node.


.. py:function:: depart_porism_node(self: Any, node: docutils.nodes.Element) -> None

   HTML departure visitor for porism_node.


.. py:function:: visit_lemma_node(self: Any, node: docutils.nodes.Element) -> None

   HTML visitor for lemma_node.


.. py:function:: depart_lemma_node(self: Any, node: docutils.nodes.Element) -> None

   HTML departure visitor for lemma_node.


.. py:function:: visit_scholium_node(self: Any, node: docutils.nodes.Element) -> None

   HTML visitor for scholium_node.


.. py:function:: depart_scholium_node(self: Any, node: docutils.nodes.Element) -> None

   HTML departure visitor for scholium_node.


.. py:function:: format_folio_display(raw_folio_id: str, raw_page: str = '', *, masthead: bool = False) -> tuple[str, str]

   Return ``(visible_label, hover_title)`` for a folio milestone or masthead badge.

   Strips redundant ``<edition_slug>:`` book prefixes (readers already know which
   book they are in) and verbose parenthetical descriptions from the visible text,
   while preserving full witness provenance in the hover ``title`` tooltip.


.. py:function:: visit_folio_node(self: Any, node: docutils.nodes.Element) -> None

   HTML visitor for folio_node.


.. py:function:: depart_folio_node(self: Any, node: docutils.nodes.Element) -> None

   HTML departure visitor for folio_node.


.. py:class:: DualModeDirective(name, arguments, options, content, lineno, content_offset, block_text, state, state_machine)

   Bases: :py:obj:`docutils.parsers.rst.Directive`


   Base directive class compatible with both Sphinx and standalone Docutils.


   .. py:property:: env
      :type: Any


      Return the Sphinx BuildEnvironment if running inside Sphinx, else None.


.. py:class:: EnunciationDirective(name, arguments, options, content, lineno, content_offset, block_text, state, state_machine)

   Bases: :py:obj:`DualModeDirective`


   Directive for proposition enunciations (protasis): ``.. enunciation::``.


   .. py:attribute:: has_content
      :value: True


      May the directive have content?


   .. py:attribute:: required_arguments
      :value: 0


      Number of required directive arguments.


   .. py:attribute:: optional_arguments
      :value: 0


      Number of optional arguments after the required arguments.


   .. py:attribute:: option_spec

      Mapping of option names to validator functions.


   .. py:method:: run() -> list[docutils.nodes.Node]

      Parse enunciation body and register excerpt in Sphinx metadata if available.



.. py:class:: AssertionDirective(name, arguments, options, content, lineno, content_offset, block_text, state, state_machine)

   Bases: :py:obj:`DualModeDirective`


   Directive for proof steps / assertions: ``.. assertion:: [optional_justification]``.


   .. py:attribute:: node_class


   .. py:attribute:: has_content
      :value: True


      May the directive have content?


   .. py:attribute:: required_arguments
      :value: 0


      Number of required directive arguments.


   .. py:attribute:: optional_arguments
      :value: 1


      Number of optional arguments after the required arguments.


   .. py:attribute:: final_argument_whitespace
      :value: True


      May the final argument contain whitespace?


   .. py:attribute:: option_spec

      Mapping of option names to validator functions.


   .. py:method:: run() -> list[docutils.nodes.Node]

      Parse assertion body, optional justification argument, and record dependency.



.. py:class:: SubclauseDirective(name, arguments, options, content, lineno, content_offset, block_text, state, state_machine)

   Bases: :py:obj:`AssertionDirective`


   Directive for indented proof sub-clauses: ``.. subclause:: [optional_justification]``.


   .. py:attribute:: node_class


.. py:class:: StepDirective(name, arguments, options, content, lineno, content_offset, block_text, state, state_machine)

   Bases: :py:obj:`DualModeDirective`


   Directive for structured pseudocode construction/proof steps: ``.. step:: [kind] [optional_justification]``.


   .. py:attribute:: has_content
      :value: True


      May the directive have content?


   .. py:attribute:: required_arguments
      :value: 0


      Number of required directive arguments.


   .. py:attribute:: optional_arguments
      :value: 1


      Number of optional arguments after the required arguments.


   .. py:attribute:: final_argument_whitespace
      :value: True


      May the final argument contain whitespace?


   .. py:attribute:: option_spec

      Mapping of option names to validator functions.


   .. py:method:: run() -> list[docutils.nodes.Node]

      Parse pseudocode step kind, optional justification, and body.



.. py:class:: QedDirective(name, arguments, options, content, lineno, content_offset, block_text, state, state_machine)

   Bases: :py:obj:`DualModeDirective`


   Directive for proof conclusions: ``.. qed:: [optional_label]``.


   .. py:attribute:: has_content
      :value: True


      May the directive have content?


   .. py:attribute:: required_arguments
      :value: 0


      Number of required directive arguments.


   .. py:attribute:: optional_arguments
      :value: 1


      Number of optional arguments after the required arguments.


   .. py:attribute:: final_argument_whitespace
      :value: True


      May the final argument contain whitespace?


   .. py:attribute:: option_spec

      Mapping of option names to validator functions.


   .. py:method:: run() -> list[docutils.nodes.Node]

      Parse Q.E.D. / Q.E.F. conclusion block.



.. py:class:: PorismDirective(name, arguments, options, content, lineno, content_offset, block_text, state, state_machine)

   Bases: :py:obj:`_SemanticBlockDirective`


   Directive for corollaries / porisms: ``.. porism:: [optional_title]``.


   .. py:attribute:: node_class


.. py:class:: LemmaDirective(name, arguments, options, content, lineno, content_offset, block_text, state, state_machine)

   Bases: :py:obj:`_SemanticBlockDirective`


   Directive for lemmas: ``.. lemma:: [optional_title]``.


   .. py:attribute:: node_class


.. py:class:: ScholiumDirective(name, arguments, options, content, lineno, content_offset, block_text, state, state_machine)

   Bases: :py:obj:`_SemanticBlockDirective`


   Directive for scholia: ``.. scholium:: [optional_title]``.


   .. py:attribute:: node_class


.. py:class:: FolioDirective(name, arguments, options, content, lineno, content_offset, block_text, state, state_machine)

   Bases: :py:obj:`DualModeDirective`


   Directive for folio transition milestones: ``.. folio:: <folio_id>``.


   .. py:attribute:: has_content
      :value: False


      May the directive have content?


   .. py:attribute:: required_arguments
      :value: 1


      Number of required directive arguments.


   .. py:attribute:: optional_arguments
      :value: 0


      Number of optional arguments after the required arguments.


   .. py:attribute:: final_argument_whitespace
      :value: True


      May the final argument contain whitespace?


   .. py:attribute:: option_spec

      Mapping of option names to validator functions.


   .. py:method:: run() -> list[docutils.nodes.Node]

      Create folio milestone node.



.. py:class:: SignatureDirective(name, arguments, options, content, lineno, content_offset, block_text, state, state_machine)

   Bases: :py:obj:`DualModeDirective`


   Directive for formal proposition/element signature contracts: ``.. signature:: [optional_kind]``.


   .. py:attribute:: has_content
      :value: True


      May the directive have content?


   .. py:attribute:: required_arguments
      :value: 0


      Number of required directive arguments.


   .. py:attribute:: optional_arguments
      :value: 1


      Number of optional arguments after the required arguments.


   .. py:attribute:: final_argument_whitespace
      :value: True


      May the final argument contain whitespace?


   .. py:attribute:: option_spec

      Mapping of option names to validator functions.


   .. py:method:: run() -> list[docutils.nodes.Node]

      Parse formal signature contract block.



.. py:function:: visit_collapse_node(self: Any, node: docutils.nodes.Element) -> None

   HTML visitor for collapse_node.


.. py:function:: depart_collapse_node(self: Any, node: docutils.nodes.Element) -> None

   HTML departure visitor for collapse_node.


.. py:class:: CollapseDirective(name, arguments, options, content, lineno, content_offset, block_text, state, state_machine)

   Bases: :py:obj:`DualModeDirective`


   Directive for collapsible <details> apparatus blocks: ``.. collapse:: <title>``.


   .. py:attribute:: has_content
      :value: True


      May the directive have content?


   .. py:attribute:: required_arguments
      :value: 0


      Number of required directive arguments.


   .. py:attribute:: optional_arguments
      :value: 1


      Number of optional arguments after the required arguments.


   .. py:attribute:: final_argument_whitespace
      :value: True


      May the final argument contain whitespace?


   .. py:attribute:: option_spec

      Mapping of option names to validator functions.


   .. py:method:: run() -> list[docutils.nodes.Node]

      Parse collapsible <details> section.



.. py:function:: visit_margin_block_node(self: Any, node: docutils.nodes.Element) -> None

   HTML visitor for block-level marginalia (``.. margin::``).


.. py:function:: depart_margin_block_node(self: Any, node: docutils.nodes.Element) -> None

   HTML departure visitor for margin_block_node.


.. py:class:: MarginDirective(name, arguments, options, content, lineno, content_offset, block_text, state, state_machine)

   Bases: :py:obj:`DualModeDirective`


   Directive for rich marginalia / sidenotes floating in the right margin: ``.. margin:: [label]``.


   .. py:attribute:: has_content
      :value: True


      May the directive have content?


   .. py:attribute:: required_arguments
      :value: 0


      Number of required directive arguments.


   .. py:attribute:: optional_arguments
      :value: 1


      Number of optional arguments after the required arguments.


   .. py:attribute:: final_argument_whitespace
      :value: True


      May the final argument contain whitespace?


   .. py:attribute:: option_spec

      Mapping of option names to validator functions.


   .. py:method:: run() -> list[docutils.nodes.Node]

      Parse rich marginal note block (supports inline roles, citations, math, and figures).



.. py:data:: FIXED_SECTION_LEVELS
   :type:  dict[str, int]

.. py:function:: install_fixed_section_levels(custom_levels: dict[str, int] | None = None) -> None

   Install fixed underline-character to heading-level mapping into Docutils and Sphinx.


.. py:function:: protect_rst_math_segments(rst_body: str, start_counter: int = 0) -> tuple[str, dict[str, str], int]

   Protect inline $...$ and display $$...$$ math outside of RST roles/backticks from Docutils escaping.


.. py:function:: register_standalone_directives() -> None

   Register directives, fixed section levels, and HTML node visitors with standalone Docutils.


.. py:function:: setup(app: Any) -> dict[str, Any]

   Register elements directives, fixed section levels, and nodes with Sphinx.


