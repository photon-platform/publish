photon_platform.publish.roles.geometry
======================================

.. py:module:: photon_platform.publish.roles.geometry

.. autoapi-nested-parse::

   Semantic roles for geometric elements (:g:), justifications (:just:), and diplomatic line numbers (:line:).



Classes
-------

.. autoapisummary::

   photon_platform.publish.roles.geometry.geom_ref_node
   photon_platform.publish.roles.geometry.just_ref_node
   photon_platform.publish.roles.geometry.line_num_node
   photon_platform.publish.roles.geometry.cite_ref_node
   photon_platform.publish.roles.geometry.term_ref_node
   photon_platform.publish.roles.geometry.person_ref_node
   photon_platform.publish.roles.geometry.eq_ref_node
   photon_platform.publish.roles.geometry.coincide_ref_node
   photon_platform.publish.roles.geometry.fn_ref_node
   photon_platform.publish.roles.geometry.locus_node
   photon_platform.publish.roles.geometry.margin_note_node


Functions
---------

.. autoapisummary::

   photon_platform.publish.roles.geometry.escape_data_ref_attr
   photon_platform.publish.roles.geometry.parse_geom_role_text
   photon_platform.publish.roles.geometry.format_geom_tooltip
   photon_platform.publish.roles.geometry.format_geom_display_html
   photon_platform.publish.roles.geometry.visit_geom_ref_node
   photon_platform.publish.roles.geometry.depart_geom_ref_node
   photon_platform.publish.roles.geometry.visit_just_ref_node
   photon_platform.publish.roles.geometry.depart_just_ref_node
   photon_platform.publish.roles.geometry.visit_line_num_node
   photon_platform.publish.roles.geometry.depart_line_num_node
   photon_platform.publish.roles.geometry.g_role
   photon_platform.publish.roles.geometry.just_role
   photon_platform.publish.roles.geometry.format_inline_emphasis_html
   photon_platform.publish.roles.geometry.parse_display_target
   photon_platform.publish.roles.geometry.visit_cite_ref_node
   photon_platform.publish.roles.geometry.depart_cite_ref_node
   photon_platform.publish.roles.geometry.visit_term_ref_node
   photon_platform.publish.roles.geometry.depart_term_ref_node
   photon_platform.publish.roles.geometry.visit_person_ref_node
   photon_platform.publish.roles.geometry.depart_person_ref_node
   photon_platform.publish.roles.geometry.cite_role
   photon_platform.publish.roles.geometry.term_role
   photon_platform.publish.roles.geometry.person_role
   photon_platform.publish.roles.geometry.line_role
   photon_platform.publish.roles.geometry.parse_eq_role_text
   photon_platform.publish.roles.geometry.visit_eq_ref_node
   photon_platform.publish.roles.geometry.depart_eq_ref_node
   photon_platform.publish.roles.geometry.eq_role
   photon_platform.publish.roles.geometry.visit_coincide_ref_node
   photon_platform.publish.roles.geometry.depart_coincide_ref_node
   photon_platform.publish.roles.geometry.coincide_role
   photon_platform.publish.roles.geometry.visit_fn_ref_node
   photon_platform.publish.roles.geometry.depart_fn_ref_node
   photon_platform.publish.roles.geometry.fn_role
   photon_platform.publish.roles.geometry.parse_locus_role_text
   photon_platform.publish.roles.geometry.visit_locus_node
   photon_platform.publish.roles.geometry.depart_locus_node
   photon_platform.publish.roles.geometry.locus_role
   photon_platform.publish.roles.geometry.parse_margin_role_text
   photon_platform.publish.roles.geometry.visit_margin_note_node
   photon_platform.publish.roles.geometry.depart_margin_note_node
   photon_platform.publish.roles.geometry.margin_role
   photon_platform.publish.roles.geometry.register_standalone_roles
   photon_platform.publish.roles.geometry.setup


Module Contents
---------------

.. py:function:: escape_data_ref_attr(value: str) -> str

   Escape a Geometor data-ref attribute value, ensuring < and > are encoded as &lt; and &gt;.


.. py:function:: parse_geom_role_text(raw_content: str) -> tuple[str, str]

   Parse :g: role content ``display <target>`` or bare ``target`` into ``(display, target)``.

   Handles targets that themselves contain angle brackets, such as:
   - ``AB <0255.g1:/ A B />`` -> ``("AB", "0255.g1:/ A B /")``
   - ``ABC <0255.g1:< A B C >>`` -> ``("ABC", "0255.g1:< A B C >")``
   - ``A <0309.g1:< K A G )>`` -> ``("A", "0309.g1:< K A G )")``
   - ``0255.g1:/ A B /`` -> ``("AB", "0255.g1:/ A B /")``
   - ``Δ_t`` -> ``("Δ_t", "Δ_t")``
   - ``BAD'C'`` -> ``("BAD'C'", "BAD'C'")``


.. py:class:: geom_ref_node(rawsource: str = '', text: str = '', *children, **attributes: Any)

   Bases: :py:obj:`docutils.nodes.Inline`, :py:obj:`docutils.nodes.TextElement`


   Inline AST node for geometric entity references (:g:).


.. py:class:: just_ref_node(rawsource: str = '', text: str = '', *children, **attributes: Any)

   Bases: :py:obj:`docutils.nodes.Inline`, :py:obj:`docutils.nodes.TextElement`


   Inline AST node for marginal/step justifications (:just:).


.. py:class:: line_num_node(rawsource: str = '', text: str = '', *children, **attributes: Any)

   Bases: :py:obj:`docutils.nodes.Inline`, :py:obj:`docutils.nodes.TextElement`


   Inline AST node for diplomatic line numbers (:line:).


.. py:function:: format_geom_tooltip(target: str) -> str

   Strip <folio>.<gid>: prefixes from a :g: target string to return the underlying element ID(s).


.. py:function:: format_geom_display_html(display: str) -> str

   Format :g: display text as HTML, stripping any outer $...$ and converting _sub / ^sup.


.. py:function:: visit_geom_ref_node(self: Any, node: docutils.nodes.Element) -> None

   HTML visitor for geom_ref_node.


.. py:function:: depart_geom_ref_node(self: Any, node: docutils.nodes.Element) -> None

   HTML departure visitor for geom_ref_node.


.. py:function:: visit_just_ref_node(self: Any, node: docutils.nodes.Element) -> None

   HTML visitor for just_ref_node.


.. py:function:: depart_just_ref_node(self: Any, node: docutils.nodes.Element) -> None

   HTML departure visitor for just_ref_node.


.. py:function:: visit_line_num_node(self: Any, node: docutils.nodes.Element) -> None

   HTML visitor for line_num_node.


.. py:function:: depart_line_num_node(self: Any, node: docutils.nodes.Element) -> None

   HTML departure visitor for line_num_node.


.. py:function:: g_role(name: str, rawtext: str, text: str, lineno: int, inliner: Any, options: dict[str, Any] | None = None, content: list[str] | None = None) -> tuple[list[docutils.nodes.Node], list[docutils.nodes.system_message]]

   Role `:g:` for interactive geometric references.


.. py:function:: just_role(name: str, rawtext: str, text: str, lineno: int, inliner: Any, options: dict[str, Any] | None = None, content: list[str] | None = None) -> tuple[list[docutils.nodes.Node], list[docutils.nodes.system_message]]

   Role `:just:` for proposition step justifications and dependency recording.


.. py:function:: format_inline_emphasis_html(text: str) -> str

   Escape HTML and convert ``**bold**`` and ``*italic*`` spans into ``<strong>`` and ``<em>``.


.. py:function:: parse_display_target(raw_content: str) -> tuple[str, str]

   Parse ``display <target>`` or bare ``display`` into ``(display, target)``.


.. py:class:: cite_ref_node(rawsource: str = '', text: str = '', *children, **attributes: Any)

   Bases: :py:obj:`docutils.nodes.Inline`, :py:obj:`docutils.nodes.TextElement`


   Inline AST node for bibliographic/locus citations (:cite:).


.. py:class:: term_ref_node(rawsource: str = '', text: str = '', *children, **attributes: Any)

   Bases: :py:obj:`docutils.nodes.Inline`, :py:obj:`docutils.nodes.TextElement`


   Inline AST node for foreign/glossary terms (:term:).


.. py:class:: person_ref_node(rawsource: str = '', text: str = '', *children, **attributes: Any)

   Bases: :py:obj:`docutils.nodes.Inline`, :py:obj:`docutils.nodes.TextElement`


   Inline AST node for historical/scholarly person references (:person:).


.. py:function:: visit_cite_ref_node(self: Any, node: docutils.nodes.Element) -> None

   HTML visitor for cite_ref_node.


.. py:function:: depart_cite_ref_node(self: Any, node: docutils.nodes.Element) -> None

   HTML departure visitor for cite_ref_node.


.. py:function:: visit_term_ref_node(self: Any, node: docutils.nodes.Element) -> None

   HTML visitor for term_ref_node.


.. py:function:: depart_term_ref_node(self: Any, node: docutils.nodes.Element) -> None

   HTML departure visitor for term_ref_node.


.. py:function:: visit_person_ref_node(self: Any, node: docutils.nodes.Element) -> None

   HTML visitor for person_ref_node.


.. py:function:: depart_person_ref_node(self: Any, node: docutils.nodes.Element) -> None

   HTML departure visitor for person_ref_node.


.. py:function:: cite_role(name: str, rawtext: str, text: str, lineno: int, inliner: Any, options: dict[str, Any] | None = None, content: list[str] | None = None) -> tuple[list[docutils.nodes.Node], list[docutils.nodes.system_message]]

   Role `:cite:` for bibliographic and locus citations.


.. py:function:: term_role(name: str, rawtext: str, text: str, lineno: int, inliner: Any, options: dict[str, Any] | None = None, content: list[str] | None = None) -> tuple[list[docutils.nodes.Node], list[docutils.nodes.system_message]]

   Role `:term:` for glossary and foreign philosophical/mathematical terms.


.. py:function:: person_role(name: str, rawtext: str, text: str, lineno: int, inliner: Any, options: dict[str, Any] | None = None, content: list[str] | None = None) -> tuple[list[docutils.nodes.Node], list[docutils.nodes.system_message]]

   Role `:person:` for historical mathematicians, philosophers, and commentators.


.. py:function:: line_role(name: str, rawtext: str, text: str, lineno: int, inliner: Any, options: dict[str, Any] | None = None, content: list[str] | None = None) -> tuple[list[docutils.nodes.Node], list[docutils.nodes.system_message]]

   Role `:line:` for diplomatic line numbers.


.. py:function:: parse_eq_role_text(raw_content: str) -> tuple[str, str]

   Parse :eq: role content ``display <spec>`` into ``(display, spec)``.

   Handles specs that themselves contain angle brackets (such as ``< A B C >``), e.g.:
   - ``equal <0255.g1:[ A C ] = 0255.g1:[ A B ]>`` -> ``("equal", "0255.g1:[ A C ] = 0255.g1:[ A B ]")``
   - ``equal <0265.g1:< A B C > = 0265.g1:< A C B >>`` -> ``("equal", "0265.g1:< A B C > = 0265.g1:< A C B >")``


.. py:class:: eq_ref_node(rawsource: str = '', text: str = '', *children, **attributes: Any)

   Bases: :py:obj:`docutils.nodes.Inline`, :py:obj:`docutils.nodes.TextElement`


   Inline AST node for equality assertion references (:eq:).


.. py:function:: visit_eq_ref_node(self: Any, node: docutils.nodes.Element) -> None

   HTML visitor for eq_ref_node.


.. py:function:: depart_eq_ref_node(self: Any, node: docutils.nodes.Element) -> None

   HTML departure visitor for eq_ref_node.


.. py:function:: eq_role(name: str, rawtext: str, text: str, lineno: int, inliner: Any, options: dict[str, Any] | None = None, content: list[str] | None = None) -> tuple[list[docutils.nodes.Node], list[docutils.nodes.system_message]]

   Role `:eq:` for interactive equality references wrapping 'equal' (or 'equilateral', etc.).


.. py:class:: coincide_ref_node(rawsource: str = '', text: str = '', *children, **attributes: Any)

   Bases: :py:obj:`docutils.nodes.Inline`, :py:obj:`docutils.nodes.TextElement`


   Inline AST node for coincidence/superposition references (:coincide:).


.. py:function:: visit_coincide_ref_node(self: Any, node: docutils.nodes.Element) -> None

   HTML visitor for coincide_ref_node.


.. py:function:: depart_coincide_ref_node(self: Any, node: docutils.nodes.Element) -> None

   HTML departure visitor for coincide_ref_node.


.. py:function:: coincide_role(name: str, rawtext: str, text: str, lineno: int, inliner: Any, options: dict[str, Any] | None = None, content: list[str] | None = None) -> tuple[list[docutils.nodes.Node], list[docutils.nodes.system_message]]

   Role `:coincide:` for interactive coincidence/superposition references.


.. py:class:: fn_ref_node(rawsource: str = '', text: str = '', *children, **attributes: Any)

   Bases: :py:obj:`docutils.nodes.Inline`, :py:obj:`docutils.nodes.TextElement`


   Inline AST node for geometric construction/theorem function references (:fn:).


.. py:class:: locus_node(rawsource: str = '', text: str = '', *children, **attributes: Any)

   Bases: :py:obj:`docutils.nodes.Inline`, :py:obj:`docutils.nodes.TextElement`


   Inline AST node for canonical paragraph/passage loci (:locus:, Purple Numbers, Bekker, Stephanus).


.. py:class:: margin_note_node(rawsource: str = '', text: str = '', *children, **attributes: Any)

   Bases: :py:obj:`docutils.nodes.Inline`, :py:obj:`docutils.nodes.TextElement`


   Inline AST node for right-margin marginalia / sidenotes (:margin:).


.. py:function:: visit_fn_ref_node(self: Any, node: docutils.nodes.Element) -> None

   HTML visitor for fn_ref_node.


.. py:function:: depart_fn_ref_node(self: Any, node: docutils.nodes.Element) -> None

   HTML departure visitor for fn_ref_node.


.. py:function:: fn_role(name: str, rawtext: str, text: str, lineno: int, inliner: Any, options: dict[str, Any] | None = None, content: list[str] | None = None) -> tuple[list[docutils.nodes.Node], list[docutils.nodes.system_message]]

   Role `:fn:` for composable construction/rule function calls linking to G-nodes.


.. py:function:: parse_locus_role_text(raw_content: str) -> tuple[str, str]

   Parse ``:locus:`` content ``display <anchor_id>`` or bare ``label`` into ``(display, anchor_id)``.

   Strips redundant outer square brackets from display text (e.g., ``[1a1]`` -> ``1a1``).


.. py:function:: visit_locus_node(self: Any, node: docutils.nodes.Element) -> None

   HTML visitor for locus_node (floating canonical paragraph/passage locus).


.. py:function:: depart_locus_node(self: Any, node: docutils.nodes.Element) -> None

   HTML departure visitor for locus_node.


.. py:function:: locus_role(name: str, rawtext: str, text: str, lineno: int, inliner: Any, options: dict[str, Any] | None = None, content: list[str] | None = None) -> tuple[list[docutils.nodes.Node], list[docutils.nodes.system_message]]

   Role ``:locus:`` for canonical paragraph/passage loci floated to the right margin.


.. py:function:: parse_margin_role_text(raw_content: str) -> tuple[str, str]

   Parse ``:margin:`` content into ``(marker, note_text)``.

   Supports optional short callout mark ``* <Note text>`` or ``† <Note text>``;
   otherwise returns ``("◦", text)``.


.. py:function:: visit_margin_note_node(self: Any, node: docutils.nodes.Element) -> None

   HTML visitor for inline ``:margin:`` marginalia.


.. py:function:: depart_margin_note_node(self: Any, node: docutils.nodes.Element) -> None

   HTML departure visitor for margin_note_node.


.. py:function:: margin_role(name: str, rawtext: str, text: str, lineno: int, inliner: Any, options: dict[str, Any] | None = None, content: list[str] | None = None) -> tuple[list[docutils.nodes.Node], list[docutils.nodes.system_message]]

   Role ``:margin:`` for inline marginalia floated to the right margin.


.. py:function:: register_standalone_roles() -> None

   Register roles and HTML node visitors with standalone Docutils.


.. py:function:: setup(app: Any) -> dict[str, Any]

   Register geometry and scholarly roles and nodes with Sphinx.


