"""Semantic directives for classical mathematical and philosophical texts (Elements, Pacioli, Hoenen)."""

from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Any

from docutils import nodes
from docutils.parsers.rst import Directive, directives
from docutils.writers._html_base import HTMLTranslator as BaseHTMLTranslator
from docutils.writers.html5_polyglot import HTMLTranslator as HTML5Translator

VALID_BOOKS = {
    "I",
    "II",
    "III",
    "IV",
    "V",
    "VI",
    "VII",
    "VIII",
    "IX",
    "X",
    "XI",
    "XII",
    "XIII",
    "XIV",
    "XV",
}


_ARABIC_TO_ROMAN = {
    "1": "I",
    "2": "II",
    "3": "III",
    "4": "IV",
    "5": "V",
    "6": "VI",
    "7": "VII",
    "8": "VIII",
    "9": "IX",
    "10": "X",
    "11": "XI",
    "12": "XII",
    "13": "XIII",
    "14": "XIV",
    "15": "XV",
}


def _normalize_book_numeral(raw: str) -> str | None:
    tok = (raw or "").strip().upper()
    if tok in VALID_BOOKS:
        return tok
    return _ARABIC_TO_ROMAN.get(tok)


def _get_current_book(env: Any) -> str | None:
    """Infer current Euclid book Roman numeral from Sphinx BuildEnvironment."""
    if not env:
        return None
    docname = getattr(env, "docname", "") or ""
    if hasattr(env, "metadata") and docname in env.metadata:
        bk = env.metadata[docname].get("book")
        if bk:
            return _normalize_book_numeral(str(bk)) or str(bk).strip().upper()
    m = re.search(r"(?:^|/)book[-_]([ivxlcdm]+|\d+)(?:/|$)", docname, re.IGNORECASE)
    if m:
        return _normalize_book_numeral(m.group(1))
    return None


def infer_justification_target(
    display: str, current_book: str | None = None
) -> str | None:
    """Infer canonical target ID(s) from justification display text when <target> is omitted."""
    s = (display or "").strip()
    if (s.startswith("[") and s.endswith("]")) or (s.startswith("(") and s.endswith(")")):
        s = s[1:-1].strip()
    if not s or re.match(
        r"^(?:Q\.\s*\$?E\$?\.|[*]?id[*]?\.|above|from above|Part\s+\d|First part|Prop\.\s*D|Simson|Pappus|\(\d+\))",
        s,
        re.IGNORECASE,
    ):
        return None

    g_matches = re.findall(r"\bG\.(\d+)\b", s, re.IGNORECASE)
    if g_matches:
        return ", ".join(dict.fromkeys(f"G.{num}" for num in g_matches))

    # Euclid Data propositions: "Data 1", "Euclid Data 12", "D.12"
    m_data = re.match(
        r"^(?:(?:Euclid(?:'s)?|Euc\.)\s+)?(?:Data|D\.)\s*(?:Prop\.?\s*)?(\d+)\.?$",
        s,
        re.IGNORECASE,
    )
    if m_data:
        return f"D.{m_data.group(1)}"

    m_deff = re.search(
        r"\b([IVXLCDM]+)\.\s*Deff?\.\s*(III|II)(?:\.\s*(\d+))?",
        s,
        re.IGNORECASE,
    )
    if m_deff and m_deff.group(1).upper() in VALID_BOOKS:
        bk = m_deff.group(1).upper()
        sub = m_deff.group(2).lower()
        num = m_deff.group(3)
        return f"{bk}.def.{sub}.{num}" if num else f"{bk}.def.{sub}"

    bk_default = (current_book or "I").upper()
    m_post = re.match(r"^(?:I\.\s*)?(?:Post\.?|Postulate)\s*(\d+)\.?$", s, re.IGNORECASE)
    if m_post:
        return f"I.post.{m_post.group(1)}"
    m_cn = re.match(
        r"^(?:I\.\s*)?(?:C\.\s*N\.?|Ax\.?|Axiom|Common\s+Notion)\s*(\d+)\.?$",
        s,
        re.IGNORECASE,
    )
    if m_cn:
        return f"I.cn.{m_cn.group(1)}"
    m_def_bare = re.match(r"^(?:Def\.?|Definition)\s*(\d+)\.?$", s, re.IGNORECASE)
    if m_def_bare:
        return f"{bk_default}.def.{m_def_bare.group(1)}"
    m_pr_bare = re.match(r"^(?:Pr\.?|Prop\.?|Proposition)\s*(\d+)(?:\s*,?\s*cor\.?)?\.?$", s, re.IGNORECASE)
    if m_pr_bare:
        return f"{bk_default}.{m_pr_bare.group(1)}"

    # Historical Book + item forms: "B. 1. pr. 47.", "Book V, Def. 5", "Bk. I, Post. 3", "Book 1, Ax. 1"
    m_book_item = re.search(
        r"\b(?:Book|Bk\.?|B\.)\s*([IVXLCDM]+|\d+)\s*[.,:]?\s*"
        r"(?:(Def\.?|Definition)|(Post\.?|Postulate)|(Ax\.?|Axiom|C\.\s*N\.?)|(Pr\.?|Prop\.?|Proposition))\s*(\d+)\b",
        s,
        re.IGNORECASE,
    )
    if m_book_item:
        bk = _normalize_book_numeral(m_book_item.group(1))
        if bk:
            num = m_book_item.group(6)
            if m_book_item.group(2):
                return f"{bk}.def.{num}"
            if m_book_item.group(3):
                return f"I.post.{num}"
            if m_book_item.group(4):
                return f"I.cn.{num}"
            return f"{bk}.{num}"

    results: list[str] = []
    pat = re.compile(
        r"\b([IVXLCDM]+)\s*[.,]\s*(?:(Def\.?)\s*(\d+)|(Post\.?)\s*(\d+)|(C\.\s*N\.?|Ax\.?)\s*(\d+)|(?:(?:Prop\.?|Pr\.?)\s*)?(\d+)(?:\s*(?:,|and|or)\s*(\d+))?)",
        re.IGNORECASE,
    )
    for m in pat.finditer(s):
        bk = m.group(1).upper()
        if bk not in VALID_BOOKS:
            continue
        if m.group(2):
            results.append(f"{bk}.def.{m.group(3)}")
        elif m.group(4):
            results.append(f"I.post.{m.group(5)}")
        elif m.group(6):
            results.append(f"I.cn.{m.group(7)}")
        else:
            results.append(f"{bk}.{m.group(8)}")
            if m.group(9):
                results.append(f"{bk}.{m.group(9)}")
    if results:
        return ", ".join(dict.fromkeys(results))
    return None


def parse_justification_arg(
    raw_arg: str, current_book: str | None = None
) -> tuple[str, str | None]:
    """Parse a justification string into (display_text, target_id).

    Supports forms:
    - ``[Def. 15] <I.def.15>`` -> ``("[Def. 15]", "I.def.15")``
    - ``[Def. 15]`` -> ``("[Def. 15]", "I.def.15")``
    - ``I.def.15`` -> ``("[I.def.15]", "I.def.15")``
    """
    text = (raw_arg or "").strip()
    if not text:
        return "", None

    match = re.match(r"^(.*?)\s*<([^>]+)>$", text)
    if match:
        display = match.group(1).strip()
        target = match.group(2).strip()
        if not display:
            display = f"[{target}]"
        return display, target

    if text.startswith("[") and text.endswith("]"):
        return text, infer_justification_target(text, current_book=current_book)

    # Bare canonical ID such as I.def.15 or I.post.3
    if re.match(r"^[A-Za-z0-9_.-]+$", text) and "." in text:
        return f"[{text}]", text

    return text, infer_justification_target(text, current_book=current_book)


def _resolve_justification_href(translator: Any, target: str) -> str | None:
    """Resolve a canonical justification target (or comma-separated list) to a relative or intersphinx href."""
    if translator is None or not target:
        return None
    builder = getattr(translator, "builder", None)
    if builder is None or not hasattr(builder, "env") or not hasattr(builder, "get_relative_uri"):
        return None
    env = builder.env
    if env is None or not hasattr(env, "get_domain"):
        return None

    try:
        std_domain = env.get_domain("std")
    except Exception:
        return None

    anonlabels = getattr(std_domain, "anonlabels", {})
    labels = getattr(std_domain, "labels", {})
    current_docname = getattr(builder, "current_docname", "") or ""

    named_invs = getattr(env, "intersphinx_named_inventory", {}) or {}
    main_inv = getattr(env, "intersphinx_inventory", {}) or {}
    inv_search_list: list[dict[str, Any]] = []
    for inv_name in ("euclid", "elements"):
        if inv_name in named_invs and isinstance(named_invs[inv_name], dict):
            inv_search_list.append(named_invs[inv_name])
    if isinstance(main_inv, dict) and main_inv:
        inv_search_list.append(main_inv)

    candidates = [t.strip() for t in target.split(",") if t.strip()]
    for cand in candidates:
        explicit_inv: str | None = None
        bare_cand = cand
        if ":" in cand:
            pref, rest = cand.split(":", 1)
            pref_low = pref.strip().lower()
            if pref_low in named_invs or pref_low in ("euclid", "elements"):
                explicit_inv = pref_low
                bare_cand = rest.strip()

        key = bare_cand.lower()
        search_keys = [key]
        if key.startswith("viii.def."):
            search_keys.append("vii." + key[5:])
        prefix = key
        while "." in prefix:
            prefix = prefix.rsplit(".", 1)[0]
            search_keys.append(prefix)
            if prefix.startswith("viii.def"):
                search_keys.append("vii." + prefix[5:])

        def _lookup_in_invs(invs: list[dict[str, Any]]) -> str | None:
            for sk in search_keys:
                for inv in invs:
                    std_labels = inv.get("std:label", {})
                    if not isinstance(std_labels, dict):
                        continue
                    inv_item = std_labels.get(sk)
                    if inv_item is None:
                        for k_inv, v_inv in std_labels.items():
                            if k_inv.lower() == sk:
                                inv_item = v_inv
                                break
                    if inv_item is not None:
                        uri = getattr(inv_item, "uri", None)
                        if uri:
                            return str(uri)
            return None

        # 0. Explicit inventory prefix (e.g., `euclid:I.47`) resolves directly in that inventory first
        if explicit_inv and explicit_inv in named_invs and isinstance(named_invs[explicit_inv], dict):
            explicit_uri = _lookup_in_invs([named_invs[explicit_inv]])
            if explicit_uri:
                return explicit_uri

        # 1. Resolve against local std domain labels
        for sk in search_keys:
            target_docname: str | None = None
            label_id: str | None = None
            if sk in anonlabels:
                target_docname, label_id = anonlabels[sk]
            elif sk in labels:
                target_docname, label_id, _ = labels[sk]
            if target_docname and label_id:
                try:
                    rel_uri = builder.get_relative_uri(current_docname, target_docname)
                    return f"{rel_uri}#{label_id}" if rel_uri else f"#{label_id}"
                except Exception:
                    continue

        # 2. Fallback: resolve against intersphinx inventories (e.g., geometor/euclid or geometor/elements)
        inv_uri = _lookup_in_invs(inv_search_list)
        if inv_uri:
            return inv_uri
    return None


def truncate_enunciation(text: str, max_chars: int = 180) -> str:
    """Collapse whitespace and truncate a long enunciation cleanly at a word boundary."""
    cleaned = re.sub(r"\s+", " ", (text or "").strip())
    if len(cleaned) <= max_chars:
        return cleaned
    cut = cleaned[:max_chars].rsplit(" ", 1)[0].rstrip(".,;:")
    return f"{cut}…"


def _load_book_enunciations(env: Any, book_slug: str) -> dict[str, tuple[str, str]]:
    """Load and cache enunciations.json for a book (mapping lowercase id -> (canonical_id, text)),
    including fallback Euclid enunciations from sibling euclid/resources/heath/enunciations.json.
    """
    cache_attr = "_photon_enunciations_cache"
    cache = getattr(env, cache_attr, None) if env is not None else None
    if cache is None:
        cache = {}
        if env is not None:
            setattr(env, cache_attr, cache)
    if book_slug in cache:
        return cache[book_slug]

    registry: dict[str, tuple[str, str]] = {}
    if env is not None:
        srcdir = Path(getattr(env, "srcdir", "."))
        euclid_fallbacks = [
            srcdir.parent.parent / "euclid" / "resources" / "heath",
            srcdir.parent.parent.parent / "euclid" / "resources" / "heath",
        ]
        for base in euclid_fallbacks:
            fpath = base / "enunciations.json"
            if fpath.is_file():
                try:
                    raw_map = json.loads(fpath.read_text(encoding="utf-8"))
                    if isinstance(raw_map, dict):
                        for k, v in raw_map.items():
                            if isinstance(k, str) and isinstance(v, str) and v.strip():
                                registry[k.strip().lower()] = (k.strip(), v.strip())
                except Exception:
                    pass
                break

        candidates = [
            srcdir.parent / "resources" / book_slug,
            srcdir.parent.parent / "resources" / srcdir.name,
            srcdir / book_slug,
            srcdir.parent / "resources",
        ]
        for base in candidates:
            fpath = base / "enunciations.json"
            if fpath.is_file():
                try:
                    raw_map = json.loads(fpath.read_text(encoding="utf-8"))
                    if isinstance(raw_map, dict):
                        for k, v in raw_map.items():
                            if isinstance(k, str) and isinstance(v, str) and v.strip():
                                registry[k.strip().lower()] = (k.strip(), v.strip())
                except Exception:
                    pass
                break

    cache[book_slug] = registry
    return registry


def _lookup_single_enunciation(
    env: Any, book_slug: str, cand: str, max_chars: int = 180
) -> str | None:
    """Look up a single canonical Euclid ID in the enunciations registry or Sphinx metadata."""
    raw = (cand or "").strip()
    if ":" in raw:
        pref, rest = raw.split(":", 1)
        if pref.strip().lower() in ("euclid", "elements"):
            raw = rest.strip()
    key = raw.lower()
    if not key:
        return None
    registry = _load_book_enunciations(env, book_slug or "heath")
    search_keys = [key]
    if key.startswith("viii.def."):
        search_keys.append("vii." + key[5:])

    for sk in search_keys:
        if sk in registry:
            canon_id, text = registry[sk]
            short_text = truncate_enunciation(text, max_chars=max_chars)
            return f"{canon_id}: {short_text}"

    # Fallback: check Sphinx metadata if dynamically populated during build
    if env is not None and hasattr(env, "metadata"):
        for meta in env.metadata.values():
            cid = str(meta.get("canonical_id", "")).strip()
            excerpt = str(meta.get("excerpt", "")).strip()
            if cid and excerpt and cid.lower() in search_keys:
                return f"{cid}: {truncate_enunciation(excerpt, max_chars=max_chars)}"
    return None


def _resolve_justification_tooltip(
    translator: Any, target: str, max_chars: int = 180
) -> str | None:
    """Resolve a canonical justification target (or comma-separated list) to a truncated enunciation tooltip."""
    if not target:
        return None
    builder = getattr(translator, "builder", None) if translator is not None else None
    env = getattr(builder, "env", None) if builder is not None else None
    current_docname = getattr(builder, "current_docname", "") or ""
    first_seg = current_docname.split("/")[0] if "/" in current_docname else "heath"

    parts: list[str] = []
    for cand in (t.strip() for t in target.split(",") if t.strip()):
        resolved = _lookup_single_enunciation(env, first_seg, cand, max_chars=max_chars)
        parts.append(resolved if resolved else cand)
    return " | ".join(parts) if parts else None


def format_justification_html(
    display: str,
    target: str | None = None,
    translator: Any = None,
    *,
    marginal: bool | None = None,
) -> str:
    """Render an <a class="justification"> or <span class="justification"> HTML fragment.

    When ``marginal`` is ``True`` (or ``None`` and ``display`` is bracketed ``[...]``),
    the element receives ``margin-just`` so Book Codex layouts float it cleanly into
    the right margin rail. Unbracketed prose ``:just:`` citations receive
    ``justification-inline`` and stay inline inside sentences.
    """
    esc_display = html.escape(display)
    if not target and translator is not None:
        env = getattr(getattr(translator, "builder", None), "env", None)
        target = infer_justification_target(display, current_book=_get_current_book(env))

    inner_disp = display.strip()
    is_bracketed = inner_disp.startswith("[") and inner_disp.endswith("]")
    is_marginal = is_bracketed if marginal is None else bool(marginal)
    just_cls = "justification margin-just" if is_marginal else "justification justification-inline"

    if target:
        candidates = [t.strip() for t in target.split(",") if t.strip()]

        # Rule-style justification: ∵ rule_name or ∵ rule1, rule2
        if inner_disp.startswith("∵"):
            rule_str = inner_disp[1:].strip()
            rule_parts = [p.strip() for p in rule_str.split(",") if p.strip()]
            if len(rule_parts) != len(candidates):
                rule_parts = [rule_str] if rule_str else candidates
            rendered_rules: list[str] = []
            for idx, r_part in enumerate(rule_parts):
                cand = candidates[idx] if idx < len(candidates) else candidates[0]
                esc_r = html.escape(r_part)
                esc_cand = html.escape(cand, quote=True)
                tip = _resolve_justification_tooltip(translator, cand) or cand
                esc_tip = html.escape(tip, quote=True)
                href = _resolve_justification_href(translator, cand)
                if href:
                    esc_href = html.escape(href, quote=True)
                    rendered_rules.append(
                        f'<a class="justification-link geom-rule" href="{esc_href}" '
                        f'data-ref-target="{esc_cand}" title="{esc_tip}">{esc_r}</a>'
                    )
                else:
                    rendered_rules.append(
                        f'<span class="geom-rule" data-ref-target="{esc_cand}" title="{esc_tip}">{esc_r}</span>'
                    )
            return (
                f'<span class="justification geom-rule-just">'
                f'<span class="geom-because">∵</span> {", ".join(rendered_rules)}</span>'
            )

        if is_bracketed:
            disp_parts = [p.strip() for p in inner_disp[1:-1].split(",") if p.strip()]
        else:
            disp_parts = []

        if len(candidates) > 1 and len(disp_parts) == len(candidates):
            rendered_items: list[str] = []
            for d_part, cand in zip(disp_parts, candidates):
                esc_d = html.escape(d_part)
                esc_cand = html.escape(cand, quote=True)
                tip = _resolve_justification_tooltip(translator, cand) or cand
                esc_tip = html.escape(tip, quote=True)
                href = _resolve_justification_href(translator, cand)
                if href:
                    esc_href = html.escape(href, quote=True)
                    rendered_items.append(
                        f'<a class="justification-link" href="{esc_href}" '
                        f'data-ref-target="{esc_cand}" title="{esc_tip}">{esc_d}</a>'
                    )
                else:
                    rendered_items.append(
                        f'<span data-ref-target="{esc_cand}" title="{esc_tip}">{esc_d}</span>'
                    )
            return f'<span class="{just_cls}">[{", ".join(rendered_items)}]</span>'

        esc_target = html.escape(target, quote=True)
        tooltip = _resolve_justification_tooltip(translator, target) or target
        esc_title = html.escape(tooltip, quote=True)
        href = _resolve_justification_href(translator, target)
        if href:
            esc_href = html.escape(href, quote=True)
            return (
                f'<a class="{just_cls}" href="{esc_href}" '
                f'data-ref-target="{esc_target}" title="{esc_title}">{esc_display}</a>'
            )
        return (
            f'<span class="{just_cls}" data-ref-target="{esc_target}" '
            f'title="{esc_title}">{esc_display}</span>'
        )
    return f'<span class="{just_cls}">{esc_display}</span>'


def record_dependency(env: Any, target: str | None) -> None:
    """Record a logical dependency target in the Sphinx build environment."""
    if not env or not target:
        return
    docname = getattr(env, "docname", None)
    if not docname or not hasattr(env, "metadata"):
        return
    doc_meta = env.metadata.setdefault(docname, {})
    deps = doc_meta.setdefault("dependencies", [])
    if isinstance(deps, str):
        deps = [d.strip() for d in deps.split(",") if d.strip()]
        doc_meta["dependencies"] = deps
    for single in (t.strip() for t in target.split(",") if t.strip()):
        if single not in deps:
            deps.append(single)


class enunciation_node(nodes.General, nodes.Element):
    """AST node for an enunciation (protasis) block."""


class signature_node(nodes.General, nodes.Element):
    """AST node for a formal proposition/element signature contract block."""


class assertion_node(nodes.General, nodes.Element):
    """AST node for a centered proof step / assertion with optional justification."""


class subclause_node(nodes.General, nodes.Element):
    """AST node for an indented proof sub-clause with optional justification."""


class step_node(nodes.General, nodes.Element):
    """AST node for a structured pseudocode construction/proof step."""


class qed_node(nodes.General, nodes.Element):
    """AST node for a conclusion sign-off (Q.E.D. / Q.E.F.)."""


class porism_node(nodes.General, nodes.Element):
    """AST node for a corollary / porism block."""


class lemma_node(nodes.General, nodes.Element):
    """AST node for a lemma block."""


class scholium_node(nodes.General, nodes.Element):
    """AST node for a scholium block."""


class folio_node(nodes.General, nodes.Element):
    """AST node for a diplomatic folio transition milestone."""


class collapse_node(nodes.General, nodes.Element):
    """AST node for a collapsible <details> section with optional count badge."""


class margin_block_node(nodes.General, nodes.Element):
    """AST node for a block-level marginal note / sidenote (``.. margin::``)."""


def _visit_single_or_multi_block(
    translator: Any,
    node: nodes.Element,
    base_class: str,
    prefix_html: str = "",
    extra_attrs: dict[str, str] | None = None,
) -> None:
    """Render a semantic block as <div class="...">, unwrapping single paragraphs for clean typography."""
    classes = [base_class] + list(node.get("classes", []))
    cls_str = " ".join(dict.fromkeys(c for c in classes if c))
    ids = node.get("ids", [])
    id_attr = f' id="{html.escape(ids[0], quote=True)}"' if ids else ""
    extra_str = ""
    if extra_attrs:
        for k, v in extra_attrs.items():
            if v:
                extra_str += f' {k}="{html.escape(str(v), quote=True)}"'

    translator.body.append(f'<div class="{html.escape(cls_str, quote=True)}"{id_attr}{extra_str}>')
    if prefix_html:
        translator.body.append(prefix_html)

    if len(node.children) == 1 and isinstance(node.children[0], nodes.paragraph):
        for child in node.children[0].children:
            child.walkabout(translator)
        translator.body.append("</div>\n")
        raise nodes.SkipNode

    if node.children:
        translator.body.append("\n")


def visit_enunciation_node(self: Any, node: nodes.Element) -> None:
    """HTML visitor for enunciation_node."""
    _visit_single_or_multi_block(self, node, "enunciation")


def depart_enunciation_node(self: Any, node: nodes.Element) -> None:
    """HTML departure visitor for enunciation_node."""
    self.body.append("</div>\n")


def visit_signature_node(self: Any, node: nodes.Element) -> None:
    """HTML visitor for signature_node."""
    sig_kind = str(node.get("sig_kind") or "signature").strip().lower()
    base_cls = f"geom-signature geom-signature-{sig_kind}"
    _visit_container_block(self, node, base_cls)


def depart_signature_node(self: Any, node: nodes.Element) -> None:
    """HTML departure visitor for signature_node."""
    _depart_container_block(self, node)


def visit_assertion_node(self: Any, node: nodes.Element) -> None:
    """HTML visitor for assertion_node."""
    just_display = node.get("justification_display", "")
    just_target = node.get("justification_target")
    prefix = (
        format_justification_html(just_display, just_target, translator=self, marginal=True)
        if just_display
        else ""
    )
    extra = {"data-assert-equal": node["assert_equal"]} if node.get("assert_equal") else None
    _visit_single_or_multi_block(self, node, "assertion", prefix_html=prefix, extra_attrs=extra)


def depart_assertion_node(self: Any, node: nodes.Element) -> None:
    """HTML departure visitor for assertion_node."""
    self.body.append("</div>\n")


def visit_subclause_node(self: Any, node: nodes.Element) -> None:
    """HTML visitor for subclause_node."""
    just_display = node.get("justification_display", "")
    just_target = node.get("justification_target")
    prefix = (
        format_justification_html(just_display, just_target, translator=self, marginal=True)
        if just_display
        else ""
    )
    extra = {"data-assert-equal": node["assert_equal"]} if node.get("assert_equal") else None
    _visit_single_or_multi_block(self, node, "sub-clause", prefix_html=prefix, extra_attrs=extra)


def depart_subclause_node(self: Any, node: nodes.Element) -> None:
    """HTML departure visitor for subclause_node."""
    self.body.append("</div>\n")


def visit_step_node(self: Any, node: nodes.Element) -> None:
    """HTML visitor for step_node."""
    step_kind = str(node.get("step_kind") or "step").strip().lower()
    just_display = node.get("justification_display", "")
    just_target = node.get("justification_target")
    just_html = (
        format_justification_html(just_display, just_target, translator=self, marginal=False)
        if just_display
        else ""
    )
    badge_label = "∴" if step_kind == "conclude" else step_kind
    badge_title = ' title="conclude"' if step_kind == "conclude" else ""
    badge_html = f'<span class="geom-step-badge geom-badge-{html.escape(step_kind, quote=True)}"{badge_title}>{html.escape(badge_label)}</span> '
    extra: dict[str, str] = {"data-step-kind": step_kind}
    if node.get("assert_equal"):
        extra["data-assert-equal"] = node["assert_equal"]
    _visit_single_or_multi_block(
        self,
        node,
        f"geom-step geom-step-{step_kind}",
        prefix_html=just_html + badge_html,
        extra_attrs=extra,
    )


def depart_step_node(self: Any, node: nodes.Element) -> None:
    """HTML departure visitor for step_node."""
    self.body.append("</div>\n")


def visit_qed_node(self: Any, node: nodes.Element) -> None:
    """HTML visitor for qed_node."""
    _visit_single_or_multi_block(self, node, "qed")


def depart_qed_node(self: Any, node: nodes.Element) -> None:
    """HTML departure visitor for qed_node."""
    self.body.append("</div>\n")


def _visit_container_block(self: Any, node: nodes.Element, base_class: str) -> None:
    classes = [base_class] + list(node.get("classes", []))
    cls_str = " ".join(dict.fromkeys(c for c in classes if c))
    ids = node.get("ids", [])
    id_attr = f' id="{html.escape(ids[0], quote=True)}"' if ids else ""
    self.body.append(f'<div class="{html.escape(cls_str, quote=True)}"{id_attr}>\n')
    title = node.get("title")
    if title:
        self.body.append(f'<div class="{base_class}-title">{html.escape(title)}</div>\n')


def _depart_container_block(self: Any, node: nodes.Element) -> None:
    self.body.append("</div>\n")


def visit_porism_node(self: Any, node: nodes.Element) -> None:
    """HTML visitor for porism_node."""
    _visit_container_block(self, node, "porism")


def depart_porism_node(self: Any, node: nodes.Element) -> None:
    """HTML departure visitor for porism_node."""
    _depart_container_block(self, node)


def visit_lemma_node(self: Any, node: nodes.Element) -> None:
    """HTML visitor for lemma_node."""
    _visit_container_block(self, node, "lemma")


def depart_lemma_node(self: Any, node: nodes.Element) -> None:
    """HTML departure visitor for lemma_node."""
    _depart_container_block(self, node)


def visit_scholium_node(self: Any, node: nodes.Element) -> None:
    """HTML visitor for scholium_node."""
    _visit_container_block(self, node, "scholium")


def depart_scholium_node(self: Any, node: nodes.Element) -> None:
    """HTML departure visitor for scholium_node."""
    _depart_container_block(self, node)


def _resolve_folio_png_url(translator: Any, folio_id: str) -> str | None:
    """Resolve a folio ID to its primary-source scan or text-locus URL."""
    from ..folio_links import resolve_folio_url

    builder = getattr(translator, "builder", None) if translator is not None else None
    env = getattr(builder, "env", None) if builder is not None else None
    if env is None:
        return None
    current_docname = getattr(builder, "current_docname", "") or ""
    return resolve_folio_url(env, current_docname, folio_id)


_FOLIO_PAGE_PREFIX_RE = re.compile(
    r"^(?:(?:p|pp|s|f|fol|tab|pl|fig|taf)\.|§|"
    r"(?:tabella|tabula|plate|folio|menge|heiberg|hoche|hultsch|friedlein|bekker|stephanus|d'ooge|heath|boncompagni)\b)",
    re.IGNORECASE,
)


def format_folio_display(
    raw_folio_id: str,
    raw_page: str = "",
    *,
    masthead: bool = False,
) -> tuple[str, str]:
    """Return ``(visible_label, hover_title)`` for a folio milestone or masthead badge.

    Strips redundant ``<edition_slug>:`` book prefixes (readers already know which
    book they are in) and verbose parenthetical descriptions from the visible text,
    while preserving full witness provenance in the hover ``title`` tooltip.
    """
    fid = raw_folio_id.strip()
    short_fid = fid.rsplit(":", 1)[-1].strip() if ":" in fid else fid
    short_fid = re.sub(r"^(?:folio|fol\.|f\.)\s+", "", short_fid, flags=re.IGNORECASE).strip()

    page = raw_page.strip()
    short_page = re.sub(r"\s*\([^)]*\)", "", page).strip()
    if short_page:
        if _FOLIO_PAGE_PREFIX_RE.match(short_page):
            page_disp = short_page
        elif any(sep in short_page for sep in ("–", "—", "-")):
            page_disp = f"pp. {short_page}"
        else:
            page_disp = f"p. {short_page}"
    else:
        page_disp = ""

    if page:
        page_title = page if _FOLIO_PAGE_PREFIX_RE.match(page) else f"p. {page}"
        title = f"View Folio {fid} ({page_title})"
    else:
        title = f"View Folio {fid}"

    if masthead:
        label = f"Folio {short_fid}" + (f" | {page_disp}" if page_disp else "")
    else:
        label = f"f. {short_fid}" + (f" · {page_disp}" if page_disp else "")
    return label, title


def visit_folio_node(self: Any, node: nodes.Element) -> None:
    """HTML visitor for folio_node."""
    raw_folio_id = str(node.get("folio_id", ""))
    raw_page = str(node.get("page", ""))
    folio_id = html.escape(raw_folio_id, quote=True)
    page = html.escape(raw_page, quote=True)

    # When the folio is surfaced in the masthead or bottom navigation bar, keep only a
    # zero-height anchor for #folio-<id> deep links without inline body clutter.
    if node.get("in_masthead") or node.get("in_footer"):
        self.body.append(
            f'<span class="folio-anchor" id="folio-{folio_id}" '
            f'data-folio="{folio_id}" data-page="{page}"></span>'
        )
        if not len(node.children):
            raise nodes.SkipNode
        return

    short_label, title_base = format_folio_display(raw_folio_id, raw_page, masthead=False)
    label_html = html.escape(short_label, quote=False)

    target_url = node.get("url") or _resolve_folio_png_url(self, raw_folio_id)
    if target_url:
        esc_url = html.escape(str(target_url), quote=True)
        suffix = " PNG" if str(target_url).lower().endswith(".png") else (
            " JPG" if str(target_url).lower().endswith((".jpg", ".jpeg")) else ""
        )
        esc_title = html.escape(title_base + suffix, quote=True)
        inner_html = (
            f'<a class="folio-link" href="{esc_url}" target="_blank" '
            f'rel="noopener" title="{esc_title}">{label_html}</a>'
        )
    else:
        inner_html = label_html

    self.body.append(
        f'<span class="folio-milestone" id="folio-{folio_id}" '
        f'data-folio="{folio_id}" data-page="{page}">'
        f"{inner_html}</span>\n"
    )
    if not len(node.children):
        raise nodes.SkipNode


def depart_folio_node(self: Any, node: nodes.Element) -> None:
    """HTML departure visitor for folio_node."""


class DualModeDirective(Directive):
    """Base directive class compatible with both Sphinx and standalone Docutils."""

    @property
    def env(self) -> Any:
        """Return the Sphinx BuildEnvironment if running inside Sphinx, else None."""
        return getattr(self.state.document.settings, "env", None)


class EnunciationDirective(DualModeDirective):
    """Directive for proposition enunciations (protasis): ``.. enunciation::``."""

    has_content = True
    required_arguments = 0
    optional_arguments = 0
    option_spec = {
        "class": directives.class_option,
        "name": directives.unchanged,
    }

    def run(self) -> list[nodes.Node]:
        """Parse enunciation body and register excerpt in Sphinx metadata if available."""
        node = enunciation_node()
        node["classes"] = list(self.options.get("class", []))
        self.add_name(node)
        self.state.nested_parse(self.content, self.content_offset, node)

        if hasattr(self, "env") and self.env:
            doc_meta = self.env.metadata.setdefault(self.env.docname, {})
            if "excerpt" not in doc_meta:
                doc_meta["excerpt"] = node.astext().strip()
                doc_meta["_enunciation_excerpt"] = True

        return [node]


class AssertionDirective(DualModeDirective):
    """Directive for proof steps / assertions: ``.. assertion:: [optional_justification]``."""

    node_class = assertion_node
    has_content = True
    required_arguments = 0
    optional_arguments = 1
    final_argument_whitespace = True
    option_spec = {
        "class": directives.class_option,
        "name": directives.unchanged,
        "equal": directives.unchanged,
        "assert": directives.unchanged,
    }

    def run(self) -> list[nodes.Node]:
        """Parse assertion body, optional justification argument, and record dependency."""
        node = self.node_class()
        node["classes"] = list(self.options.get("class", []))
        self.add_name(node)

        assert_equal = (self.options.get("equal") or self.options.get("assert") or "").strip()
        if assert_equal:
            node["assert_equal"] = assert_equal

        if self.arguments:
            env = getattr(self, "env", None)
            display, target = parse_justification_arg(
                self.arguments[0], current_book=_get_current_book(env)
            )
            node["justification_display"] = display
            node["justification_target"] = target
            if env and target:
                record_dependency(env, target)

        self.state.nested_parse(self.content, self.content_offset, node)
        return [node]


class SubclauseDirective(AssertionDirective):
    """Directive for indented proof sub-clauses: ``.. subclause:: [optional_justification]``."""

    node_class = subclause_node


_STEP_KINDS = {
    "given",
    "let",
    "construct",
    "intersect",
    "assert",
    "case",
    "conclude",
    "qed",
    "qef",
    "note",
}


class StepDirective(DualModeDirective):
    """Directive for structured pseudocode construction/proof steps: ``.. step:: [kind] [optional_justification]``."""

    has_content = True
    required_arguments = 0
    optional_arguments = 1
    final_argument_whitespace = True
    option_spec = {
        "class": directives.class_option,
        "name": directives.unchanged,
        "kind": directives.unchanged,
        "equal": directives.unchanged,
        "assert": directives.unchanged,
    }

    def run(self) -> list[nodes.Node]:
        """Parse pseudocode step kind, optional justification, and body."""
        node = step_node()
        node["classes"] = list(self.options.get("class", []))
        self.add_name(node)

        step_kind = (self.options.get("kind") or "").strip().lower()
        just_raw = ""

        if self.arguments:
            raw_arg = self.arguments[0].strip()
            parts = raw_arg.split(None, 1)
            first_word = parts[0].lower() if parts else ""
            if first_word in _STEP_KINDS:
                if not step_kind:
                    step_kind = first_word
                just_raw = parts[1].strip() if len(parts) > 1 else ""
            else:
                just_raw = raw_arg

        if not step_kind:
            step_kind = "step"
        node["step_kind"] = step_kind

        assert_equal = (self.options.get("equal") or self.options.get("assert") or "").strip()
        if assert_equal:
            node["assert_equal"] = assert_equal

        if just_raw:
            env = getattr(self, "env", None)
            display, target = parse_justification_arg(
                just_raw, current_book=_get_current_book(env)
            )
            node["justification_display"] = display
            node["justification_target"] = target
            if env and target:
                record_dependency(env, target)

        self.state.nested_parse(self.content, self.content_offset, node)
        return [node]


class QedDirective(DualModeDirective):
    """Directive for proof conclusions: ``.. qed:: [optional_label]``."""

    has_content = True
    required_arguments = 0
    optional_arguments = 1
    final_argument_whitespace = True
    option_spec = {
        "class": directives.class_option,
        "name": directives.unchanged,
    }

    def run(self) -> list[nodes.Node]:
        """Parse Q.E.D. / Q.E.F. conclusion block."""
        node = qed_node()
        node["classes"] = list(self.options.get("class", []))
        self.add_name(node)

        if self.content:
            self.state.nested_parse(self.content, self.content_offset, node)
        elif self.arguments:
            para = nodes.paragraph(text=self.arguments[0].strip())
            node += para

        return [node]


class _SemanticBlockDirective(DualModeDirective):
    """Shared base for porism, lemma, and scholium directives."""

    node_class = porism_node
    has_content = True
    required_arguments = 0
    optional_arguments = 1
    final_argument_whitespace = True
    option_spec = {
        "class": directives.class_option,
        "name": directives.unchanged,
    }

    def run(self) -> list[nodes.Node]:
        """Parse semantic container block."""
        node = self.node_class()
        node["classes"] = list(self.options.get("class", []))
        if self.arguments:
            node["title"] = self.arguments[0].strip()
        self.add_name(node)
        self.state.nested_parse(self.content, self.content_offset, node)
        return [node]


class PorismDirective(_SemanticBlockDirective):
    """Directive for corollaries / porisms: ``.. porism:: [optional_title]``."""

    node_class = porism_node


class LemmaDirective(_SemanticBlockDirective):
    """Directive for lemmas: ``.. lemma:: [optional_title]``."""

    node_class = lemma_node


class ScholiumDirective(_SemanticBlockDirective):
    """Directive for scholia: ``.. scholium:: [optional_title]``."""

    node_class = scholium_node


class FolioDirective(DualModeDirective):
    """Directive for folio transition milestones: ``.. folio:: <folio_id>``."""

    has_content = False
    required_arguments = 1
    optional_arguments = 0
    final_argument_whitespace = True
    option_spec = {
        "page": directives.unchanged,
        "url": directives.unchanged,
        "initial": directives.unchanged,
        "class": directives.class_option,
    }

    def run(self) -> list[nodes.Node]:
        """Create folio milestone node."""
        folio_id = self.arguments[0].strip()
        page = (self.options.get("page") or "").strip()
        url = (self.options.get("url") or "").strip()
        initial = (self.options.get("initial") or "").strip()
        node = folio_node()
        node["folio_id"] = folio_id
        node["page"] = page
        if url:
            node["url"] = url
        node["classes"] = list(self.options.get("class", []))
        if initial:
            img_node = nodes.image(
                uri=initial,
                alt=f"Folio {folio_id} Initial",
                classes=["folio-initial-cap"],
            )
            node += img_node
        return [node]


class SignatureDirective(DualModeDirective):
    """Directive for formal proposition/element signature contracts: ``.. signature:: [optional_kind]``."""

    has_content = True
    required_arguments = 0
    optional_arguments = 1
    final_argument_whitespace = True
    option_spec = {
        "class": directives.class_option,
        "name": directives.unchanged,
        "kind": directives.unchanged,
    }

    def run(self) -> list[nodes.Node]:
        """Parse formal signature contract block."""
        node = signature_node()
        node["classes"] = list(self.options.get("class", []))
        sig_kind = (
            self.options.get("kind")
            or (self.arguments[0] if self.arguments else "signature")
        ).strip().lower()
        node["sig_kind"] = sig_kind
        self.add_name(node)
        self.state.nested_parse(self.content, self.content_offset, node)
        return [node]


def visit_collapse_node(self: Any, node: nodes.Element) -> None:
    """HTML visitor for collapse_node."""
    classes = ["book-collapse"] + list(node.get("classes", []))
    cls_str = " ".join(dict.fromkeys(c for c in classes if c))
    ids = node.get("ids", [])
    id_attr = f' id="{html.escape(ids[0], quote=True)}"' if ids else ""
    open_attr = " open" if node.get("is_open") else ""
    title = html.escape(str(node.get("title") or "Details"))
    badge = str(node.get("badge") or "").strip()
    badge_html = (
        f'<span class="book-collapse-badge">{html.escape(badge)}</span>'
        if badge
        else ""
    )
    self.body.append(
        f'<details class="{html.escape(cls_str, quote=True)}"{id_attr}{open_attr}>\n'
        f'<summary class="book-collapse-summary">'
        f'<span class="book-collapse-title"><span class="collapse-icon">▸</span> {title}</span>'
        f"{badge_html}</summary>\n"
        f'<div class="book-collapse-body">\n'
    )


def depart_collapse_node(self: Any, node: nodes.Element) -> None:
    """HTML departure visitor for collapse_node."""
    self.body.append("</div>\n</details>\n")


class CollapseDirective(DualModeDirective):
    """Directive for collapsible <details> apparatus blocks: ``.. collapse:: <title>``."""

    has_content = True
    required_arguments = 0
    optional_arguments = 1
    final_argument_whitespace = True
    option_spec = {
        "class": directives.class_option,
        "name": directives.unchanged,
        "badge": directives.unchanged,
        "open": directives.flag,
    }

    def run(self) -> list[nodes.Node]:
        """Parse collapsible <details> section."""
        node = collapse_node()
        node["classes"] = list(self.options.get("class", []))
        node["title"] = (self.arguments[0] if self.arguments else "Details").strip()
        node["badge"] = (self.options.get("badge") or "").strip()
        node["is_open"] = "open" in self.options
        self.add_name(node)
        self.state.nested_parse(self.content, self.content_offset, node)
        return [node]


def visit_margin_block_node(self: Any, node: nodes.Element) -> None:
    """HTML visitor for block-level marginalia (``.. margin::``)."""
    classes = ["margin-note", "margin-note-block"] + list(node.get("classes", []))
    cls_str = " ".join(dict.fromkeys(c for c in classes if c))
    ids = node.get("ids", [])
    id_attr = f' id="{html.escape(ids[0], quote=True)}"' if ids else ""
    folio = str(node.get("folio") or "").strip()
    folio_attr = f' data-folio="{html.escape(folio, quote=True)}"' if folio else ""
    label = str(node.get("label") or "").strip()
    self.body.append(
        f'<div class="margin-block-anchor"{id_attr}>'
        f'<aside class="{html.escape(cls_str, quote=True)}" role="note"{folio_attr}>'
    )
    if label:
        self.body.append(f'<span class="margin-note-label">{html.escape(label)}</span> ')
    if len(node.children) == 1 and isinstance(node.children[0], nodes.paragraph):
        for child in node.children[0].children:
            child.walkabout(self)
        self.body.append("</aside></div>\n")
        raise nodes.SkipNode
    if node.children:
        self.body.append("\n")


def depart_margin_block_node(self: Any, node: nodes.Element) -> None:
    """HTML departure visitor for margin_block_node."""
    self.body.append("</aside></div>\n")


class MarginDirective(DualModeDirective):
    """Directive for rich marginalia / sidenotes floating in the right margin: ``.. margin:: [label]``."""

    has_content = True
    required_arguments = 0
    optional_arguments = 1
    final_argument_whitespace = True
    option_spec = {
        "class": directives.class_option,
        "name": directives.unchanged,
        "label": directives.unchanged,
        "folio": directives.unchanged,
    }

    def run(self) -> list[nodes.Node]:
        """Parse rich marginal note block (supports inline roles, citations, math, and figures)."""
        node = margin_block_node()
        node["classes"] = list(self.options.get("class", []))
        label = (self.options.get("label") or (self.arguments[0] if self.arguments else "")).strip()
        if label:
            node["label"] = label
        folio = (self.options.get("folio") or "").strip()
        if folio:
            node["folio"] = folio
        self.add_name(node)
        if self.content:
            self.state.nested_parse(self.content, self.content_offset, node)
        elif label:
            # Support one-line `.. margin:: Short note` form when body content is omitted
            node.attributes.pop("label", None)
            para = nodes.paragraph(text=label)
            node += para
        return [node]


_NODE_VISITORS = [
    (enunciation_node, visit_enunciation_node, depart_enunciation_node),
    (signature_node, visit_signature_node, depart_signature_node),
    (assertion_node, visit_assertion_node, depart_assertion_node),
    (subclause_node, visit_subclause_node, depart_subclause_node),
    (step_node, visit_step_node, depart_step_node),
    (qed_node, visit_qed_node, depart_qed_node),
    (porism_node, visit_porism_node, depart_porism_node),
    (lemma_node, visit_lemma_node, depart_lemma_node),
    (scholium_node, visit_scholium_node, depart_scholium_node),
    (folio_node, visit_folio_node, depart_folio_node),
    (collapse_node, visit_collapse_node, depart_collapse_node),
    (margin_block_node, visit_margin_block_node, depart_margin_block_node),
]

_DIRECTIVES = {
    "enunciation": EnunciationDirective,
    "signature": SignatureDirective,
    "assertion": AssertionDirective,
    "subclause": SubclauseDirective,
    "sub-clause": SubclauseDirective,
    "step": StepDirective,
    "qed": QedDirective,
    "porism": PorismDirective,
    "lemma": LemmaDirective,
    "scholium": ScholiumDirective,
    "folio": FolioDirective,
    "collapse": CollapseDirective,
    "margin": MarginDirective,
    "marginalia": MarginDirective,
}


from docutils.parsers.rst import states as rst_states

FIXED_SECTION_LEVELS: dict[str, int] = {
    "=": 1,
    "-": 2,
    "~": 3,
    "^": 4,
    '"': 5,
    "'": 6,
    "#": 1,
    "*": 2,
    "+": 3,
}

def _capture_docutils_original(cls: Any, attr: str, stash_attr: str) -> Any:
    """Capture and stash an unpatched Docutils method once so reloads never self-wrap."""
    orig = getattr(cls, stash_attr, None)
    if orig is None:
        orig = getattr(cls, attr)
        setattr(cls, stash_attr, orig)
    return orig


_FIXED_LEVELS_INSTALLED = False
_ORIG_CHECK_SUBSECTION = _capture_docutils_original(
    rst_states.RSTState, "check_subsection", "_photon_orig_check_subsection"
)
_ORIG_NEW_SUBSECTION = _capture_docutils_original(
    rst_states.RSTState, "new_subsection", "_photon_orig_new_subsection"
)
_ORIG_SECTION_TITLE_TAGS = _capture_docutils_original(
    BaseHTMLTranslator, "section_title_tags", "_photon_orig_section_title_tags"
)


def _fixed_check_subsection(self: Any, source: str, style: Any, lineno: int) -> bool:
    """Resolve section hierarchy using fixed underline character levels instead of per-page order."""
    char = style[-1] if isinstance(style, tuple) else str(style)
    fixed_level = FIXED_SECTION_LEVELS.get(char)
    if fixed_level is None:
        self.memo._current_fixed_level = None
        self.memo._current_adornment_char = None
        return _ORIG_CHECK_SUBSECTION(self, source, style, lineno)

    self.memo._current_fixed_level = fixed_level
    self.memo._current_adornment_char = char

    while isinstance(self.parent, nodes.section) and self.parent.get("fixed_level", 0) >= fixed_level:
        self.parent = self.parent.parent

    self.memo.section_level = len(self.parent.section_hierarchy())
    if style not in self.memo.title_styles:
        self.memo.title_styles.append(style)
    return True


def _fixed_new_subsection(self: Any, title: str, lineno: int, messages: list[Any]) -> None:
    """Attach fixed_level and adornment_char metadata to newly created section nodes."""
    _ORIG_NEW_SUBSECTION(self, title, lineno, messages)
    fixed_level = getattr(self.memo, "_current_fixed_level", None)
    adornment_char = getattr(self.memo, "_current_adornment_char", None)
    if fixed_level is not None and isinstance(self.parent, nodes.section):
        self.parent["fixed_level"] = fixed_level
        self.parent["adornment_char"] = adornment_char
        cls_name = f"level-{fixed_level}"
        if cls_name not in self.parent["classes"]:
            self.parent["classes"].append(cls_name)


def _fixed_section_title_tags(self: Any, node: nodes.Element) -> tuple[str, str]:
    """Emit <h1..h6> tag matching the section's fixed underline character level."""
    fixed_level = node.parent.get("fixed_level") if isinstance(node.parent, nodes.section) else None
    if fixed_level is not None:
        saved_sec = self.section_level
        saved_init = self.initial_header_level
        try:
            self.section_level = int(fixed_level)
            self.initial_header_level = 1
            return _ORIG_SECTION_TITLE_TAGS(self, node)
        finally:
            self.section_level = saved_sec
            self.initial_header_level = saved_init
    return _ORIG_SECTION_TITLE_TAGS(self, node)


def install_fixed_section_levels(custom_levels: dict[str, int] | None = None) -> None:
    """Install fixed underline-character to heading-level mapping into Docutils and Sphinx."""
    global _FIXED_LEVELS_INSTALLED
    if custom_levels:
        FIXED_SECTION_LEVELS.update(custom_levels)
    if (
        _FIXED_LEVELS_INSTALLED
        and rst_states.RSTState.check_subsection is _fixed_check_subsection
        and rst_states.RSTState.new_subsection is _fixed_new_subsection
        and BaseHTMLTranslator.section_title_tags is _fixed_section_title_tags
    ):
        return
    rst_states.RSTState.check_subsection = _fixed_check_subsection  # type: ignore[method-assign]
    rst_states.RSTState.new_subsection = _fixed_new_subsection  # type: ignore[method-assign]
    BaseHTMLTranslator.section_title_tags = _fixed_section_title_tags  # type: ignore[method-assign]
    _FIXED_LEVELS_INSTALLED = True


_MATH_PROTECT_PATTERN = re.compile(
    r"(``[^`]+``|:[A-Za-z0-9_.-]+:`[^`]+`|`[^`\n]+`_?|\$\$[\s\S]+?\$\$|\$(?!\s)[^$\n]+?(?<!\s)\$|\$[A-Za-z0-9]+\$)"
)
_PLACEHOLDER_TOKEN_RE = re.compile(r"PHOTONMATHPLACEHOLDER\d+END")


def protect_rst_math_segments(
    rst_body: str, start_counter: int = 0
) -> tuple[str, dict[str, str], int]:
    """Protect inline $...$ and display $$...$$ math outside of RST roles/backticks from Docutils escaping."""
    placeholders: dict[str, str] = {}
    counter = start_counter

    def _store(math_str: str) -> str:
        nonlocal counter
        counter += 1
        token = f"PHOTONMATHPLACEHOLDER{counter:06d}END"
        placeholders[token] = math_str
        return token

    def _replacer(match: re.Match) -> str:
        seg = match.group(0)
        if seg.startswith("$"):
            if not seg.startswith("$$"):
                inner = seg[1:-1]
                # Guard against English currency prose like "$100,000 a simultaneous debit of $40,000"
                if re.match(r"^\d[\d,.]*\s+[a-z]{2,}\s+[a-z]{2,}", inner):
                    return seg
            return _store(seg)
        return seg

    protected = _MATH_PROTECT_PATTERN.sub(_replacer, rst_body)
    if placeholders:
        lines = protected.splitlines()
        adorn_re = re.compile(r"^([=\-~^\"'#*+])\1{2,}$")
        for i in range(len(lines) - 1):
            if "PHOTONMATHPLACEHOLDER" in lines[i]:
                m_adorn = adorn_re.match(lines[i + 1].strip())
                if m_adorn:
                    target_len = len(lines[i].rstrip())
                    if len(lines[i + 1].strip()) < target_len:
                        char = m_adorn.group(1)
                        lines[i + 1] = char * target_len
                        if i > 0 and adorn_re.match(lines[i - 1].strip()):
                            lines[i - 1] = char * target_len
        protected = "\n".join(lines) + ("\n" if rst_body.endswith("\n") else "")

    return protected, placeholders, counter


def _restore_math_string(text: str, placeholders: dict[str, str]) -> str:
    """Restore any PHOTONMATHPLACEHOLDER...END tokens in a string."""
    if not text or "PHOTONMATHPLACEHOLDER" not in text:
        return text
    return _PLACEHOLDER_TOKEN_RE.sub(lambda m: placeholders.get(m.group(0), m.group(0)), text)


def _on_sphinx_source_read(app: Any, docname: str, source: list[str]) -> None:
    """Sphinx source-read hook to protect $...$ and $$...$$ segments before Docutils parsing."""
    if not source or not source[0] or "$" not in source[0]:
        return
    env = getattr(app, "env", None)
    if env is None:
        return
    store: dict[str, str] = getattr(env, "_photon_math_placeholders", None)
    if store is None:
        store = {}
        env._photon_math_placeholders = store
    counter = getattr(env, "_photon_math_counter", 0)
    protected, new_placeholders, counter = protect_rst_math_segments(source[0], start_counter=counter)
    env._photon_math_counter = counter
    if new_placeholders:
        store.update(new_placeholders)
        source[0] = protected


def _on_sphinx_doctree_read(app: Any, doctree: nodes.document) -> None:
    """Sphinx doctree-read hook to convert protected $...$ / $$...$$ tokens into Sphinx math nodes."""
    env = getattr(app, "env", None)
    store: dict[str, str] | None = getattr(env, "_photon_math_placeholders", None) if env else None
    if not store:
        return

    created_math = False
    for text_node in list(doctree.findall(nodes.Text)):
        raw_str = str(text_node)
        if "PHOTONMATHPLACEHOLDER" not in raw_str or text_node.parent is None:
            continue
        parent = text_node.parent
        # Check if parent is a paragraph containing solely a single display $$...$$ math token
        stripped = raw_str.strip()
        if (
            isinstance(parent, nodes.paragraph)
            and len(parent.children) == 1
            and _PLACEHOLDER_TOKEN_RE.fullmatch(stripped)
            and parent.parent is not None
        ):
            orig = store.get(stripped, "")
            if orig.startswith("$$") and orig.endswith("$$"):
                latex = orig[2:-2].strip()
                docname_cur = getattr(env, "docname", "")
                mb = nodes.math_block(
                    orig,
                    latex,
                    nowrap=False,
                    number=None,
                    label=None,
                    docname=docname_cur,
                )
                parent.parent.replace(parent, mb)
                created_math = True
                continue

        # Split mixed text and math placeholders into Text + nodes.math siblings
        new_nodes: list[nodes.Node] = []
        pos = 0
        for m in _PLACEHOLDER_TOKEN_RE.finditer(raw_str):
            if m.start() > pos:
                new_nodes.append(nodes.Text(raw_str[pos : m.start()]))
            tok = m.group(0)
            orig = store.get(tok, tok)
            if orig.startswith("$$") and orig.endswith("$$"):
                latex = orig[2:-2].strip()
                new_nodes.append(nodes.math(orig, latex))
                created_math = True
            elif orig.startswith("$") and orig.endswith("$"):
                latex = orig[1:-1].strip()
                new_nodes.append(nodes.math(orig, latex))
                created_math = True
            else:
                new_nodes.append(nodes.Text(orig))
            pos = m.end()
        if pos < len(raw_str):
            new_nodes.append(nodes.Text(raw_str[pos:]))

        if new_nodes:
            parent.replace(text_node, new_nodes)

    docname = getattr(env, "docname", None)
    if created_math and docname and hasattr(env, "domains") and "math" in env.domains:
        env.domains["math"].data.setdefault("has_equations", {})[docname] = True

    lower_token_re = re.compile(r"photonmathplaceholder\d+end")
    for el in doctree.findall(nodes.Element):
        for attr_key, attr_val in list(el.attributes.items()):
            if isinstance(attr_val, str) and "PHOTONMATHPLACEHOLDER" in attr_val:
                el.attributes[attr_key] = _restore_math_string(attr_val, store)
            elif isinstance(attr_val, list) and attr_key in ("ids", "names"):
                new_list = []
                changed = False
                for item in attr_val:
                    if isinstance(item, str) and "photonmathplaceholder" in item.lower():
                        changed = True
                        def _slug_repl(m: re.Match) -> str:
                            orig = store.get(m.group(0).upper(), "")
                            return re.sub(r"[^a-z0-9]+", "-", orig.lower()).strip("-")
                        cleaned = lower_token_re.sub(_slug_repl, item.lower()).strip("-")
                        cleaned = re.sub(r"-{2,}", "-", cleaned)
                        new_list.append(cleaned or item)
                    else:
                        new_list.append(item)
                if changed:
                    el.attributes[attr_key] = new_list

    if docname and hasattr(env, "metadata") and docname in env.metadata:
        meta = env.metadata[docname]
        for k, v in list(meta.items()):
            if isinstance(v, str) and "PHOTONMATHPLACEHOLDER" in v:
                meta[k] = _restore_math_string(v, store)


def _on_sphinx_doctree_resolved(
    app: Any, doctree: nodes.document, fromdocname: str
) -> None:
    """Attach enunciation tooltips (reftitle) to internal and intersphinx :ref: nodes targeting Euclid elements."""
    env = getattr(app, "env", None)
    if env is None:
        return
    first_seg = fromdocname.split("/")[0] if "/" in fromdocname else "heath"
    for ref_node in doctree.findall(nodes.reference):
        existing_title = str(ref_node.get("reftitle", ""))
        if existing_title and not existing_title.startswith("(in "):
            continue
        label_text = ref_node.astext().strip()
        tooltip = _lookup_single_enunciation(env, first_seg, label_text)
        if not tooltip:
            refuri = str(ref_node.get("refuri", ""))
            if "#" in refuri:
                anchor = refuri.split("#", 1)[1].replace("-", ".")
                tooltip = _lookup_single_enunciation(env, first_seg, anchor)
        if tooltip:
            ref_node["reftitle"] = tooltip


def register_standalone_directives() -> None:
    """Register directives, fixed section levels, and HTML node visitors with standalone Docutils."""
    install_fixed_section_levels()
    for name, directive_cls in _DIRECTIVES.items():
        directives.register_directive(name, directive_cls)

    for node_cls, visit_fn, depart_fn in _NODE_VISITORS:
        for translator_cls in (BaseHTMLTranslator, HTML5Translator):
            setattr(translator_cls, f"visit_{node_cls.__name__}", visit_fn)
            setattr(translator_cls, f"depart_{node_cls.__name__}", depart_fn)


def setup(app: Any) -> dict[str, Any]:
    """Register elements directives, fixed section levels, and nodes with Sphinx."""
    register_standalone_directives()
    app.add_config_value("rst_fixed_section_levels", dict(FIXED_SECTION_LEVELS), "env")
    app.connect(
        "config-inited",
        lambda _app, config: install_fixed_section_levels(getattr(config, "rst_fixed_section_levels", None)),
    )
    app.connect("source-read", _on_sphinx_source_read)
    app.connect("doctree-read", _on_sphinx_doctree_read)
    app.connect("doctree-resolved", _on_sphinx_doctree_resolved)
    for node_cls, visit_fn, depart_fn in _NODE_VISITORS:
        app.add_node(
            node_cls,
            html=(visit_fn, depart_fn),
            epub=(visit_fn, depart_fn),
            override=True,
        )
    for name, directive_cls in _DIRECTIVES.items():
        app.add_directive(name, directive_cls, override=True)

    builder_name = getattr(getattr(app, "builder", None), "name", "")
    app.add_css_file("geometor-svg.css" if builder_name == "epub" else "css/geometor-svg.css")
    app.add_js_file("js/geometor-stage.js")
    app.add_js_file("js/geometor_interactive.js")
    app.add_js_file("js/margin_notes.js")
    return {
        "version": "0.1",
        "parallel_read_safe": True,
        "parallel_write_safe": True,
    }
