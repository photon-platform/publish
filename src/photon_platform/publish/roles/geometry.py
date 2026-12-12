"""Semantic roles for geometric elements (:g:), justifications (:just:), and diplomatic line numbers (:line:)."""

from __future__ import annotations

import html
import json
import re
import unicodedata
from pathlib import Path
from typing import Any

from docutils import nodes, utils
from docutils.parsers.rst import roles
from docutils.writers._html_base import HTMLTranslator as BaseHTMLTranslator
from docutils.writers.html5_polyglot import HTMLTranslator as HTML5Translator
from photon_platform.publish.directives.elements import (
    _get_current_book,
    _resolve_justification_href,
    _resolve_justification_tooltip,
    format_justification_html,
    parse_justification_arg,
    record_dependency,
)


def escape_data_ref_attr(value: str) -> str:
    """Escape a Geometor data-ref attribute value, ensuring < and > are encoded as &lt; and &gt;."""
    return (
        value.replace("&", "&amp;")
        .replace('"', "&quot;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


_SPACED_PRIM_EXPR_RE = re.compile(r"^[/\[<(]\s+.+\s+[/\]>)]$")


def parse_geom_role_text(raw_content: str) -> tuple[str, str]:
    """Parse :g: role content ``display <target>`` or bare ``target`` into ``(display, target)``.

    Handles targets that themselves contain angle brackets, such as:
    - ``AB <0255.g1:/ A B />`` -> ``("AB", "0255.g1:/ A B /")``
    - ``ABC <0255.g1:< A B C >>`` -> ``("ABC", "0255.g1:< A B C >")``
    - ``A <0309.g1:< K A G )>`` -> ``("A", "0309.g1:< K A G )")``
    - ``0255.g1:/ A B /`` -> ``("AB", "0255.g1:/ A B /")``
    - ``Δ_t`` -> ``("Δ_t", "Δ_t")``
    - ``BAD'C'`` -> ``("BAD'C'", "BAD'C'")``
    """
    text = (raw_content or "").strip()
    if not text:
        return "", ""

    # Match non-greedy display text followed by whitespace and <target>
    match = re.match(r"^(.+?)\s+<(.+)>$", text)
    if match:
        display = match.group(1).strip()
        if len(display) >= 2 and display.startswith("$") and display.endswith("$"):
            display = display[1:-1].strip()
        target = match.group(2).strip()
        return display, target

    # Bare target without explicit display text
    target = text
    if ":" in target:
        expr = target.split(":", 1)[-1].strip()
        if _SPACED_PRIM_EXPR_RE.match(expr):
            letters = "".join(re.findall(r"[A-Za-z0-9]+", expr))
            display = letters if letters else expr
        else:
            display = expr if expr else target
        return display, target

    if _SPACED_PRIM_EXPR_RE.match(target):
        letters = "".join(re.findall(r"[A-Za-z0-9]+", target))
        display = letters if letters else target
        return display, target

    display = target
    if len(display) >= 2 and display.startswith("$") and display.endswith("$"):
        display = display[1:-1].strip()
    return display, target


class geom_ref_node(nodes.Inline, nodes.TextElement):
    """Inline AST node for geometric entity references (:g:)."""


class just_ref_node(nodes.Inline, nodes.TextElement):
    """Inline AST node for marginal/step justifications (:just:)."""


class line_num_node(nodes.Inline, nodes.TextElement):
    """Inline AST node for diplomatic line numbers (:line:)."""


def format_geom_tooltip(target: str) -> str:
    """Strip <folio>.<gid>: prefixes from a :g: target string to return the underlying element ID(s)."""
    parts = []
    for raw_part in (target or "").split(";"):
        part = raw_part.strip()
        if not part:
            continue
        expr = part.split(":", 1)[-1].strip() if ":" in part else part
        if expr:
            parts.append(expr)
    return "; ".join(parts)


def format_geom_display_html(display: str) -> str:
    """Format :g: display text as HTML, stripping any outer $...$ and converting _sub / ^sup."""
    text = (display or "").strip()
    if len(display) >= 2 and text.startswith("$") and text.endswith("$"):
        text = text[1:-1].strip()
    esc = html.escape(text, quote=False)
    esc = re.sub(r"_\{([^}]+)\}", r"<sub>\1</sub>", esc)
    esc = re.sub(r"\^\{([^}]+)\}", r"<sup>\1</sup>", esc)
    esc = re.sub(
        r"_(\d+|[a-z]+|[A-Z])", r"<sub>\1</sub>", esc
    )
    esc = re.sub(
        r"\^(\d+|[a-z]+|[A-Z])", r"<sup>\1</sup>", esc
    )
    return esc


def visit_geom_ref_node(self: Any, node: nodes.Element) -> None:
    """HTML visitor for geom_ref_node."""
    target = str(node.get("ref_target", ""))
    display = str(node.get("display", node.astext()))
    esc_target = escape_data_ref_attr(target)
    esc_display = format_geom_display_html(display)
    tooltip = format_geom_tooltip(target)
    title_attr = f' title="{html.escape(tooltip, quote=True)}"' if tooltip else ""
    self.body.append(
        f'<span class="geom-ref" data-ref="{esc_target}"{title_attr}>{esc_display}</span>'
    )
    raise nodes.SkipNode


def depart_geom_ref_node(self: Any, node: nodes.Element) -> None:
    """HTML departure visitor for geom_ref_node."""


def visit_just_ref_node(self: Any, node: nodes.Element) -> None:
    """HTML visitor for just_ref_node."""
    display = str(node.get("display", node.astext()))
    target = node.get("ref_target")
    self.body.append(format_justification_html(display, target, translator=self))
    raise nodes.SkipNode


def depart_just_ref_node(self: Any, node: nodes.Element) -> None:
    """HTML departure visitor for just_ref_node."""


def visit_line_num_node(self: Any, node: nodes.Element) -> None:
    """HTML visitor for line_num_node."""
    line_num = html.escape(str(node.get("line_num", node.astext())), quote=True)
    self.body.append(f'<sup class="line-num" data-line="{line_num}">{line_num}</sup>')
    raise nodes.SkipNode


def depart_line_num_node(self: Any, node: nodes.Element) -> None:
    """HTML departure visitor for line_num_node."""


def g_role(
    name: str,
    rawtext: str,
    text: str,
    lineno: int,
    inliner: Any,
    options: dict[str, Any] | None = None,
    content: list[str] | None = None,
) -> tuple[list[nodes.Node], list[nodes.system_message]]:
    """Role `:g:` for interactive geometric references."""
    restored = utils.unescape(text, restore_backslashes=True)
    display, target = parse_geom_role_text(restored)
    node = geom_ref_node(rawtext, display)
    node["display"] = display
    node["ref_target"] = target
    return [node], []


def just_role(
    name: str,
    rawtext: str,
    text: str,
    lineno: int,
    inliner: Any,
    options: dict[str, Any] | None = None,
    content: list[str] | None = None,
) -> tuple[list[nodes.Node], list[nodes.system_message]]:
    """Role `:just:` for proposition step justifications and dependency recording."""
    restored = utils.unescape(text, restore_backslashes=True)
    env = getattr(inliner.document.settings, "env", None)
    display, target = parse_justification_arg(
        restored, current_book=_get_current_book(env)
    )
    node = just_ref_node(rawtext, display)
    node["display"] = display
    node["ref_target"] = target

    if env and target:
        record_dependency(env, target)

    return [node], []


def format_inline_emphasis_html(text: str) -> str:
    """Escape HTML and convert ``**bold**`` and ``*italic*`` spans into ``<strong>`` and ``<em>``."""
    parts = re.split(r"(\*\*[^*\n]+\*\*|\*[^*\n]+\*)", text)
    out: list[str] = []
    for part in parts:
        if len(part) >= 4 and part.startswith("**") and part.endswith("**"):
            out.append(f"<strong>{html.escape(part[2:-2], quote=False)}</strong>")
        elif len(part) >= 2 and part.startswith("*") and part.endswith("*"):
            out.append(f"<em>{html.escape(part[1:-1], quote=False)}</em>")
        else:
            out.append(html.escape(part, quote=False))
    return "".join(out)


def parse_display_target(raw_content: str) -> tuple[str, str]:
    """Parse ``display <target>`` or bare ``display`` into ``(display, target)``."""
    text = (raw_content or "").strip()
    match = re.match(r"^(.+?)\s+<([^>]+)>$", text)
    if match:
        return match.group(1).strip(), match.group(2).strip()
    slug = re.sub(r"[^a-z0-9:._-]+", "-", text.lower()).strip("-")
    return text, slug


class cite_ref_node(nodes.Inline, nodes.TextElement):
    """Inline AST node for bibliographic/locus citations (:cite:)."""


class term_ref_node(nodes.Inline, nodes.TextElement):
    """Inline AST node for foreign/glossary terms (:term:)."""


class person_ref_node(nodes.Inline, nodes.TextElement):
    """Inline AST node for historical/scholarly person references (:person:)."""


def _apparatus_slug(key: str) -> str:
    """Create a deterministic anchor slug for a citation, person, or glossary term key."""
    return re.sub(r"[^a-z0-9]+", "-", (key or "").lower()).strip("-")


def _ascii_slug(key: str) -> str:
    """Fold Unicode characters via NFKD before slugifying (mirrors Sphinx/docutils ASCII IDs)."""
    folded = unicodedata.normalize("NFKD", key or "").encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "-", folded.lower()).strip("-")


def _resolve_std_anchor(
    env: Any,
    role_type: str,
    anchor_prefix: str,
    target: str,
    slug: str,
    *,
    book_prefix: str = "",
) -> tuple[str, str] | None:
    """Resolve an exact Sphinx ``std`` domain ``(docname, node_id)`` when ``domaindata`` is available."""
    domaindata = getattr(env, "domaindata", None)
    std_data = domaindata.get("std") if isinstance(domaindata, dict) else None
    if not isinstance(std_data, dict):
        return None
    found_docs = getattr(env, "found_docs", set()) or set()
    std_objects = std_data.get("objects")
    std_labels = std_data.get("labels")
    has_index = isinstance(std_objects, dict) or isinstance(std_labels, dict)
    if not has_index:
        return None

    target_norm = (target or "").strip().lower()
    target_keys = {k for k in (slug, _ascii_slug(target)) if k}
    label_prefixes: list[str] = []
    if book_prefix:
        for bp in dict.fromkeys((book_prefix.lower(), _apparatus_slug(book_prefix), _ascii_slug(book_prefix))):
            if bp:
                label_prefixes.append(f"{bp}-{anchor_prefix}-")
    label_prefixes.append(f"{anchor_prefix}-")

    # Prioritize book-scoped explicit label anchors before global objects/rollup labels.
    for pref in label_prefixes:
        for label_map_name in ("labels", "anonlabels"):
            lbl_map = std_data.get(label_map_name)
            if not isinstance(lbl_map, dict):
                continue
            for cand in (slug, _ascii_slug(target)):
                if not cand:
                    continue
                exact_lbl = lbl_map.get(f"{pref}{cand}")
                if isinstance(exact_lbl, tuple) and len(exact_lbl) >= 2 and (not found_docs or exact_lbl[0] in found_docs):
                    return str(exact_lbl[0]), str(exact_lbl[1])
            best_stem = ""
            best_hit: tuple[str, str] | None = None
            for lbl_key, lbl_val in lbl_map.items():
                if not str(lbl_key).startswith(pref) or not isinstance(lbl_val, tuple) or len(lbl_val) < 2:
                    continue
                docname, node_id = str(lbl_val[0]), str(lbl_val[1])
                if found_docs and docname not in found_docs:
                    continue
                rest = str(lbl_key).removeprefix(pref)
                rest_keys = {k for k in (_apparatus_slug(rest), _ascii_slug(rest)) if k}
                if target_keys & rest_keys:
                    return docname, node_id
                if role_type == "cite":
                    for rk in rest_keys:
                        if any(tk.startswith(f"{rk}-") for tk in target_keys) and len(rk) > len(best_stem):
                            best_stem = rk
                            best_hit = (docname, node_id)
            if best_hit is not None:
                return best_hit

    if isinstance(std_objects, dict):
        exact = std_objects.get((role_type, target_norm))
        if isinstance(exact, tuple) and len(exact) >= 2 and (not found_docs or exact[0] in found_docs):
            return str(exact[0]), str(exact[1])
        pref = f"{anchor_prefix}-"
        for (obj_type, obj_name), obj_val in std_objects.items():
            if obj_type != role_type or not isinstance(obj_val, tuple) or len(obj_val) < 2:
                continue
            docname, node_id = str(obj_val[0]), str(obj_val[1])
            if found_docs and docname not in found_docs:
                continue
            stripped_id = node_id.removeprefix(pref)
            obj_keys = {
                _apparatus_slug(str(obj_name)),
                _ascii_slug(str(obj_name)),
                _apparatus_slug(stripped_id),
                _ascii_slug(stripped_id),
            }
            if target_keys & obj_keys:
                return docname, node_id

    return None


def _load_book_apparatus(env: Any, book_slug: str) -> dict[str, dict[str, Any]]:
    """Load and cache citations.json, persons.json, and glossary.json for a book if available."""
    cache_attr = "_photon_apparatus_cache"
    cache = getattr(env, cache_attr, None)
    if cache is None:
        cache = {}
        setattr(env, cache_attr, cache)
    if book_slug in cache:
        return cache[book_slug]

    registries: dict[str, dict[str, Any]] = {"cite": {}, "person": {}, "term": {}}
    srcdir = Path(getattr(env, "srcdir", "."))
    candidates = [
        srcdir.parent / "resources" / book_slug,
        srcdir.parent.parent / "resources" / srcdir.name,
        srcdir / book_slug,
        srcdir.parent / "resources",
    ]
    file_map = {"cite": "citations.json", "person": "persons.json", "term": "glossary.json"}
    for kind, fname in file_map.items():
        for base in candidates:
            fpath = base / fname
            if fpath.is_file():
                try:
                    registries[kind] = json.loads(fpath.read_text(encoding="utf-8"))
                except Exception:
                    pass
                break

    cache[book_slug] = registries
    return registries


def _resolve_apparatus_link(
    translator: Any, role_type: str, target: str
) -> tuple[str | None, str | None, str]:
    """Return (href, occ_id, title_text) for :cite:, :person:, or :term: nodes."""
    slug = _apparatus_slug(target)
    default_labels = {"cite": "Citation", "person": "Person", "term": "Term"}
    title_text = f"{default_labels.get(role_type, 'Ref')}: {target}"

    builder = getattr(translator, "builder", None)
    if builder is None:
        return None, None, title_text

    current_docname = getattr(builder, "current_docname", "") or ""
    env = getattr(builder, "env", None)
    found_docs = getattr(env, "found_docs", set()) if env is not None else set()
    is_epub = getattr(builder, "name", "") == "epub" or getattr(builder, "format", "") == "epub"

    first_seg = current_docname.split("/")[0] if "/" in current_docname else ""
    doc_targets = {"cite": "bibliography", "person": "persons", "term": "glossary"}
    anchor_prefixes = {"cite": "cite", "person": "person", "term": "term"}
    base_doc = doc_targets.get(role_type, "bibliography")
    anchor_prefix = anchor_prefixes.get(role_type, role_type)

    if role_type == "term" and re.match(r"^(?:G\.\d+|[IVX]+\.def\.\d+)$", target, re.IGNORECASE):
        href = _resolve_justification_href(translator, target)
        j_tip = _resolve_justification_tooltip(translator, target)
        if j_tip:
            title_text = j_tip
        occ_doc = getattr(translator, "_apparatus_occ_doc", None)
        if occ_doc != current_docname:
            translator._apparatus_occ_doc = current_docname
            translator._apparatus_occ_counts = {}
        counts: dict[tuple[str, str], int] = getattr(translator, "_apparatus_occ_counts", {})
        key_pair = (role_type, target)
        counts[key_pair] = counts.get(key_pair, 0) + 1
        occ_id = f"occ-{role_type}-{slug}-{counts[key_pair]}"
        return href, occ_id, html.unescape(title_text)

    target_doc = None
    std_matched_anchor: str | None = None
    record_dirs = {
        "person": ("people",),
        "cite": ("bibliography", "sources", "concordance"),
        "term": ("glossary",),
    }
    rec_dirs = record_dirs.get(role_type, ())
    ascii_slug = _ascii_slug(target)
    slug_cands = list(dict.fromkeys(s for s in (slug, ascii_slug) if s))
    matched_rec_dir = None
    for rdir in rec_dirs:
        for cand_slug in slug_cands:
            if first_seg and f"{first_seg}/{rdir}/{cand_slug}" in found_docs:
                target_doc = f"{first_seg}/{rdir}/{cand_slug}"
                matched_rec_dir = rdir
                break
            if f"{rdir}/{cand_slug}" in found_docs:
                target_doc = f"{rdir}/{cand_slug}"
                matched_rec_dir = rdir
                break
        if target_doc is not None:
            break

    # Prefix match for locus-qualified citations (e.g. `aristotle-anal-post-i-2` -> `bibliography/aristotle-anal-post`)
    if target_doc is None and role_type == "cite" and slug_cands:
        best_stem = ""
        best_doc = None
        best_dir = None
        prefixes = (f"{first_seg}/",) if first_seg else ()
        for rdir in rec_dirs:
            for cand_pref in (*prefixes, ""):
                prefix = f"{cand_pref}{rdir}/"
                for dn in found_docs:
                    if not dn.startswith(prefix):
                        continue
                    stem = dn[len(prefix) :]
                    if "/" in stem or stem == "index":
                        continue
                    stem_keys = list(dict.fromkeys(k for k in (stem, _ascii_slug(stem)) if k))
                    if any(cand.startswith(f"{sk}-") for cand in slug_cands for sk in stem_keys) and len(stem) > len(best_stem):
                        best_stem = stem
                        best_doc = dn
                        best_dir = rdir
        if best_doc is not None:
            target_doc = best_doc
            matched_rec_dir = best_dir

    # Match local record cards by citation_key, id, aliases, or ASCII-folded stem
    if target_doc is None and env is not None and rec_dirs:
        publish_cards = getattr(env, "publish_cards", None) or {}
        target_keys = set(slug_cands)
        prefixes = (f"{first_seg}/",) if first_seg else ()
        for rdir in rec_dirs:
            for cand_pref in (*prefixes, ""):
                prefix = f"{cand_pref}{rdir}/"
                for dn, card_obj in publish_cards.items():
                    if found_docs and dn not in found_docs:
                        continue
                    if not dn.startswith(prefix):
                        continue
                    stem = dn[len(prefix) :]
                    if "/" in stem or stem == "index":
                        continue
                    c_meta = getattr(card_obj, "meta", {}) or {}
                    c_bib = getattr(card_obj, "bib", {}) or {}
                    c_cands = [
                        stem,
                        getattr(card_obj, "id", ""),
                        str(c_bib.get("citation_key") or "") if isinstance(c_bib, dict) else "",
                        str(c_meta.get("citation_key") or "") if isinstance(c_meta, dict) else "",
                        str(c_meta.get("aliases") or "") if isinstance(c_meta, dict) else "",
                    ]
                    c_keys: set[str] = set()
                    for raw_k in c_cands:
                        for part in str(raw_k).split(","):
                            p_s = part.strip()
                            if p_s:
                                c_keys.add(_apparatus_slug(p_s))
                                c_keys.add(_ascii_slug(p_s))
                    if target_keys & c_keys:
                        target_doc = dn
                        matched_rec_dir = rdir
                        break
                if target_doc is not None:
                    break
            if target_doc is not None:
                break

    # Resolve explicit `.. _person-<slug>:` / `.. _cite-<slug>:` anchors before generic fallbacks
    if target_doc is None and env is not None:
        std_pre = _resolve_std_anchor(env, role_type, anchor_prefix, target, slug, book_prefix=first_seg)
        if std_pre is not None and (not found_docs or std_pre[0] in found_docs):
            target_doc, std_matched_anchor = std_pre
            doc_parts = target_doc.split("/")
            if len(doc_parts) >= 2 and doc_parts[-1] != "index" and any(d in rec_dirs for d in doc_parts[:-1]):
                matched_rec_dir = next(d for d in doc_parts[:-1] if d in rec_dirs)

    if target_doc is None:
        fallback_docs = {
            "person": (base_doc, "backmatter_people"),
            "cite": (base_doc, "backmatter_bibliography"),
            "term": (base_doc, "backmatter_glossary"),
        }.get(role_type, (base_doc,))
        for fb in fallback_docs:
            if first_seg and f"{first_seg}/{fb}" in found_docs:
                target_doc = f"{first_seg}/{fb}"
                break
            if fb in found_docs:
                target_doc = fb
                break
        if target_doc is None and not found_docs and first_seg:
            target_doc = f"{first_seg}/{base_doc}"

    href = None
    resolved_card = None

    if target_doc and hasattr(builder, "get_relative_uri"):
        try:
            rel_uri = builder.get_relative_uri(current_docname, target_doc)
            # Standalone per-entity record pages link directly to the page (no redundant fragment needed
            # unless it's a monolithic bibliography/persons/glossary page)
            if matched_rec_dir and target_doc.split("/")[-1] != "index":
                href = rel_uri
            elif std_matched_anchor:
                href = f"{rel_uri}#{std_matched_anchor}"
            else:
                std_match = _resolve_std_anchor(env, role_type, anchor_prefix, target, slug)
                if std_match is not None:
                    res_doc, res_id = std_match
                    res_uri = builder.get_relative_uri(current_docname, res_doc)
                    href = f"{res_uri}#{res_id}"
                else:
                    domaindata = getattr(env, "domaindata", None)
                    std_data = domaindata.get("std") if isinstance(domaindata, dict) else None
                    has_std_index = isinstance(std_data, dict) and (
                        isinstance(std_data.get("objects"), dict) or isinstance(std_data.get("labels"), dict)
                    )
                    if is_epub and has_std_index:
                        href = rel_uri
                    else:
                        href = f"{rel_uri}#{anchor_prefix}-{slug}"
        except Exception:
            href = None
        if env is not None:
            resolved_card = (getattr(env, "publish_cards", None) or {}).get(target_doc)

    # Cross-project Intersphinx / `cards.json` fallback is disabled inside EPUB so links stay in-book
    if href is None and env is not None and not is_epub:
        reg = getattr(builder, "_photon_card_registry", None)
        if reg is not None:
            try:
                remote_card = reg.resolve_by_role(role_type, target)
                if remote_card is not None:
                    resolved_card = remote_card
                    href = remote_card.url or remote_card.site_url or None
            except Exception:
                pass

    # Track per-page occurrence counter for back-link targets
    occ_doc = getattr(translator, "_apparatus_occ_doc", None)
    if occ_doc != current_docname:
        translator._apparatus_occ_doc = current_docname
        translator._apparatus_occ_counts = {}
    counts = getattr(translator, "_apparatus_occ_counts", {})
    key_pair = (role_type, target)
    counts[key_pair] = counts.get(key_pair, 0) + 1
    occ_id = f"occ-{role_type}-{slug}-{counts[key_pair]}"

    # Enrich tooltip title: prefer unified Card tooltip, falling back to legacy sidecar JSON
    if resolved_card is not None:
        tip = resolved_card.tooltip_text()
        if tip:
            title_text = tip
    elif env is not None:
        regs = _load_book_apparatus(env, first_seg or "default")
        entry = regs.get(role_type, {}).get(target)
        if isinstance(entry, dict):
            if role_type == "cite":
                author = entry.get("author", "")
                work = entry.get("work", "")
                locus = entry.get("locus", "")
                parts = [p for p in (author, work, f"({locus})" if locus else "") if p]
                if parts:
                    title_text = " — ".join(parts[:2]) + (f" {parts[2]}" if len(parts) > 2 else "")
            elif role_type == "person":
                name = entry.get("name", target)
                dates = entry.get("dates", "")
                role = entry.get("role", "")
                head = f"{name} ({dates})" if dates else name
                title_text = f"{head} — {role}" if role else head
            elif role_type == "term":
                hw = entry.get("headword", target)
                trans = entry.get("translation", "")
                defn = entry.get("definition", "")
                head = f"{hw} ({trans})" if trans and trans.lower() != hw.lower() else hw
                title_text = f"{head}: {defn}" if defn else head

    return href, occ_id, html.unescape(title_text)


def visit_cite_ref_node(self: Any, node: nodes.Element) -> None:
    """HTML visitor for cite_ref_node."""
    display = str(node.get("display", node.astext()))
    target = str(node.get("ref_target", ""))
    esc_target = html.escape(target, quote=True)
    inner_html = format_inline_emphasis_html(display)
    href, occ_id, title_text = _resolve_apparatus_link(self, "cite", target)
    esc_title = html.escape(title_text, quote=True)
    if href:
        id_attr = f' id="{html.escape(occ_id, quote=True)}"' if occ_id else ""
        self.body.append(
            f'<a class="citation-ref"{id_attr} href="{html.escape(href, quote=True)}" data-cite="{esc_target}" title="{esc_title}">{inner_html}</a>'
        )
    else:
        self.body.append(
            f'<span class="citation-ref" data-cite="{esc_target}" title="{esc_title}">{inner_html}</span>'
        )
    raise nodes.SkipNode


def depart_cite_ref_node(self: Any, node: nodes.Element) -> None:
    """HTML departure visitor for cite_ref_node."""


def visit_term_ref_node(self: Any, node: nodes.Element) -> None:
    """HTML visitor for term_ref_node."""
    display = str(node.get("display", node.astext()))
    target = str(node.get("ref_target", ""))
    esc_target = html.escape(target, quote=True)
    inner_html = format_inline_emphasis_html(display)
    href, occ_id, title_text = _resolve_apparatus_link(self, "term", target)
    esc_title = html.escape(title_text, quote=True)
    if href:
        id_attr = f' id="{html.escape(occ_id, quote=True)}"' if occ_id else ""
        self.body.append(
            f'<a class="term-ref glossary-term"{id_attr} href="{html.escape(href, quote=True)}" data-term="{esc_target}" title="{esc_title}">{inner_html}</a>'
        )
    else:
        self.body.append(
            f'<span class="glossary-term" data-term="{esc_target}" title="{esc_title}">{inner_html}</span>'
        )
    raise nodes.SkipNode


def depart_term_ref_node(self: Any, node: nodes.Element) -> None:
    """HTML departure visitor for term_ref_node."""


def visit_person_ref_node(self: Any, node: nodes.Element) -> None:
    """HTML visitor for person_ref_node."""
    display = str(node.get("display", node.astext()))
    target = str(node.get("ref_target", ""))
    esc_target = html.escape(target, quote=True)
    inner_html = format_inline_emphasis_html(display)
    href, occ_id, title_text = _resolve_apparatus_link(self, "person", target)
    esc_title = html.escape(title_text, quote=True)
    if href:
        id_attr = f' id="{html.escape(occ_id, quote=True)}"' if occ_id else ""
        self.body.append(
            f'<a class="person-ref"{id_attr} href="{html.escape(href, quote=True)}" data-person="{esc_target}" title="{esc_title}">{inner_html}</a>'
        )
    else:
        self.body.append(
            f'<span class="person-ref" data-person="{esc_target}" title="{esc_title}">{inner_html}</span>'
        )
    raise nodes.SkipNode


def depart_person_ref_node(self: Any, node: nodes.Element) -> None:
    """HTML departure visitor for person_ref_node."""


def cite_role(
    name: str,
    rawtext: str,
    text: str,
    lineno: int,
    inliner: Any,
    options: dict[str, Any] | None = None,
    content: list[str] | None = None,
) -> tuple[list[nodes.Node], list[nodes.system_message]]:
    """Role `:cite:` for bibliographic and locus citations."""
    restored = utils.unescape(text, restore_backslashes=True).strip()
    display, target = parse_display_target(restored)
    node = cite_ref_node(rawtext, display)
    node["display"] = display
    node["ref_target"] = target

    env = getattr(inliner.document.settings, "env", None)
    if env is not None and hasattr(env, "metadata") and hasattr(env, "docname"):
        doc_meta = env.metadata.setdefault(env.docname, {})
        cites = doc_meta.setdefault("citations", [])
        if target and target not in cites:
            cites.append(target)

    return [node], []


def term_role(
    name: str,
    rawtext: str,
    text: str,
    lineno: int,
    inliner: Any,
    options: dict[str, Any] | None = None,
    content: list[str] | None = None,
) -> tuple[list[nodes.Node], list[nodes.system_message]]:
    """Role `:term:` for glossary and foreign philosophical/mathematical terms."""
    restored = utils.unescape(text, restore_backslashes=True).strip()
    display, target = parse_display_target(restored)
    node = term_ref_node(rawtext, display)
    node["display"] = display
    node["ref_target"] = target

    env = getattr(inliner.document.settings, "env", None)
    if env is not None and hasattr(env, "metadata") and hasattr(env, "docname"):
        doc_meta = env.metadata.setdefault(env.docname, {})
        terms = doc_meta.setdefault("terms", [])
        if target and target not in terms:
            terms.append(target)

    return [node], []


def person_role(
    name: str,
    rawtext: str,
    text: str,
    lineno: int,
    inliner: Any,
    options: dict[str, Any] | None = None,
    content: list[str] | None = None,
) -> tuple[list[nodes.Node], list[nodes.system_message]]:
    """Role `:person:` for historical mathematicians, philosophers, and commentators."""
    restored = utils.unescape(text, restore_backslashes=True).strip()
    display, target = parse_display_target(restored)
    node = person_ref_node(rawtext, display)
    node["display"] = display
    node["ref_target"] = target

    env = getattr(inliner.document.settings, "env", None)
    if env is not None and hasattr(env, "metadata") and hasattr(env, "docname"):
        doc_meta = env.metadata.setdefault(env.docname, {})
        persons = doc_meta.setdefault("persons", [])
        if target and target not in persons:
            persons.append(target)

    return [node], []


def line_role(
    name: str,
    rawtext: str,
    text: str,
    lineno: int,
    inliner: Any,
    options: dict[str, Any] | None = None,
    content: list[str] | None = None,
) -> tuple[list[nodes.Node], list[nodes.system_message]]:
    """Role `:line:` for diplomatic line numbers."""
    line_num = utils.unescape(text, restore_backslashes=True).strip()
    node = line_num_node(rawtext, line_num)
    node["line_num"] = line_num
    return [node], []


def parse_eq_role_text(raw_content: str) -> tuple[str, str]:
    """Parse :eq: role content ``display <spec>`` into ``(display, spec)``.

    Handles specs that themselves contain angle brackets (such as ``< A B C >``), e.g.:
    - ``equal <0255.g1:[ A C ] = 0255.g1:[ A B ]>`` -> ``("equal", "0255.g1:[ A C ] = 0255.g1:[ A B ]")``
    - ``equal <0265.g1:< A B C > = 0265.g1:< A C B >>`` -> ``("equal", "0265.g1:< A B C > = 0265.g1:< A C B >")``
    """
    text = (raw_content or "").strip()
    if not text:
        return "", ""

    match = re.match(r"^([^<>]+?)\s+<(.+)>$", text)
    if match:
        display = match.group(1).strip()
        spec = match.group(2).strip()
        return display, spec

    return "", text


class eq_ref_node(nodes.Inline, nodes.TextElement):
    """Inline AST node for equality assertion references (:eq:)."""


def visit_eq_ref_node(self: Any, node: nodes.Element) -> None:
    """HTML visitor for eq_ref_node."""
    raw_spec = str(node.get("eq_spec", ""))
    spec = escape_data_ref_attr(raw_spec)
    display = str(node.get("display", node.astext()))
    if display:
        inner_html = format_inline_emphasis_html(display)
        eq_tooltip = re.sub(r"\b(?:\d{4}\.)?g\d+:\s*", "", raw_spec).strip()
        title_attr = f' title="{html.escape(eq_tooltip, quote=True)}"' if eq_tooltip else ""
        self.body.append(
            f'<span class="geom-eq-ref" data-assert-equal="{spec}"{title_attr}>{inner_html}</span>'
        )
    else:
        self.body.append(
            f'<span class="geom-eq-marker" data-assert-equal="{spec}" hidden></span>'
        )
    raise nodes.SkipNode


def depart_eq_ref_node(self: Any, node: nodes.Element) -> None:
    """HTML departure visitor for eq_ref_node."""


def eq_role(
    name: str,
    rawtext: str,
    text: str,
    lineno: int,
    inliner: Any,
    options: dict[str, Any] | None = None,
    content: list[str] | None = None,
) -> tuple[list[nodes.Node], list[nodes.system_message]]:
    """Role `:eq:` for interactive equality references wrapping 'equal' (or 'equilateral', etc.)."""
    restored = utils.unescape(text, restore_backslashes=True).strip()
    display, spec = parse_eq_role_text(restored)
    node = eq_ref_node(rawtext, display)
    node["display"] = display
    node["eq_spec"] = spec
    return [node], []


class coincide_ref_node(nodes.Inline, nodes.TextElement):
    """Inline AST node for coincidence/superposition references (:coincide:)."""


def visit_coincide_ref_node(self: Any, node: nodes.Element) -> None:
    """HTML visitor for coincide_ref_node."""
    raw_spec = str(node.get("coincide_spec", ""))
    spec = escape_data_ref_attr(raw_spec)
    display = str(node.get("display", node.astext()))
    if display:
        inner_html = format_inline_emphasis_html(display)
        co_tooltip = re.sub(r"\b(?:\d{4}\.)?g\d+:\s*", "", raw_spec).strip()
        title_attr = f' title="{html.escape(co_tooltip, quote=True)}"' if co_tooltip else ""
        self.body.append(
            f'<span class="geom-eq-ref geom-coincide-ref" data-assert-coincide="{spec}" data-assert-equal="{spec}"{title_attr}>{inner_html}</span>'
        )
    else:
        self.body.append(
            f'<span class="geom-eq-marker geom-coincide-marker" data-assert-coincide="{spec}" data-assert-equal="{spec}" hidden></span>'
        )
    raise nodes.SkipNode


def depart_coincide_ref_node(self: Any, node: nodes.Element) -> None:
    """HTML departure visitor for coincide_ref_node."""


def coincide_role(
    name: str,
    rawtext: str,
    text: str,
    lineno: int,
    inliner: Any,
    options: dict[str, Any] | None = None,
    content: list[str] | None = None,
) -> tuple[list[nodes.Node], list[nodes.system_message]]:
    """Role `:coincide:` for interactive coincidence/superposition references."""
    restored = utils.unescape(text, restore_backslashes=True).strip()
    display, spec = parse_eq_role_text(restored)
    node = coincide_ref_node(rawtext, display)
    node["display"] = display
    node["coincide_spec"] = spec
    return [node], []


class fn_ref_node(nodes.Inline, nodes.TextElement):
    """Inline AST node for geometric construction/theorem function references (:fn:)."""


class locus_node(nodes.Inline, nodes.TextElement):
    """Inline AST node for canonical paragraph/passage loci (:locus:, Purple Numbers, Bekker, Stephanus)."""


class margin_note_node(nodes.Inline, nodes.TextElement):
    """Inline AST node for right-margin marginalia / sidenotes (:margin:)."""


def visit_fn_ref_node(self: Any, node: nodes.Element) -> None:
    """HTML visitor for fn_ref_node."""
    display = str(node.get("display", node.astext()))
    target = str(node.get("ref_target", ""))
    esc_display = html.escape(display)
    esc_target = html.escape(target, quote=True)
    tooltip = _resolve_justification_tooltip(self, target) or target
    esc_title = html.escape(tooltip, quote=True)
    href = _resolve_justification_href(self, target)
    if href and not href.startswith("#"):
        esc_href = html.escape(href, quote=True)
        self.body.append(
            f'<a class="geom-fn" href="{esc_href}" '
            f'data-ref-target="{esc_target}" title="{esc_title}">{esc_display}</a>'
        )
    else:
        self.body.append(
            f'<span class="geom-fn geom-fn-def" '
            f'data-ref-target="{esc_target}" title="{esc_title}">{esc_display}</span>'
        )
    raise nodes.SkipNode


def depart_fn_ref_node(self: Any, node: nodes.Element) -> None:
    """HTML departure visitor for fn_ref_node."""


def fn_role(
    name: str,
    rawtext: str,
    text: str,
    lineno: int,
    inliner: Any,
    options: dict[str, Any] | None = None,
    content: list[str] | None = None,
) -> tuple[list[nodes.Node], list[nodes.system_message]]:
    """Role `:fn:` for composable construction/rule function calls linking to G-nodes."""
    restored = utils.unescape(text, restore_backslashes=True).strip()
    display, target = parse_display_target(restored)
    node = fn_ref_node(rawtext, display)
    node["display"] = display
    node["ref_target"] = target

    env = getattr(inliner.document.settings, "env", None)
    if env and target:
        docname = getattr(env, "docname", "") or ""
        doc_parts = set(docname.split("/"))
        if target not in doc_parts:
            record_dependency(env, target)

    return [node], []


def _locus_slug(label: str) -> str:
    """Create a deterministic HTML anchor slug for a canonical locus label."""
    slug = re.sub(r"[^a-z0-9]+", "-", (label or "").lower()).strip("-")
    return f"locus-{slug}" if slug else "locus"


def parse_locus_role_text(raw_content: str) -> tuple[str, str]:
    """Parse ``:locus:`` content ``display <anchor_id>`` or bare ``label`` into ``(display, anchor_id)``.

    Strips redundant outer square brackets from display text (e.g., ``[1a1]`` -> ``1a1``).
    """
    text = (raw_content or "").strip()
    if not text:
        return "", ""
    match = re.match(r"^(.+?)\s+<([^>]+)>$", text)
    if match:
        display = match.group(1).strip()
        anchor_id = match.group(2).strip().lstrip("#")
    else:
        display = text
        anchor_id = ""
    if display.startswith("[") and display.endswith("]") and len(display) > 2:
        display = display[1:-1].strip()
    if not anchor_id:
        anchor_id = _locus_slug(display)
    return display, anchor_id


def visit_locus_node(self: Any, node: nodes.Element) -> None:
    """HTML visitor for locus_node (floating canonical paragraph/passage locus)."""
    display = str(node.get("display") or node.astext()).strip()
    if not display:
        raise nodes.SkipNode
    anchor_id = str(node.get("anchor_id") or "").strip()
    own_id = bool(node.get("own_id", False))
    inline_anchor = bool(node.get("inline_anchor", False))
    title = str(node.get("title") or f"Canonical locus: {display}").strip()

    classes = ["margin-locus"]
    if inline_anchor:
        classes.append("is-inline-locus")
    for extra in node.get("classes", []):
        if extra and extra not in classes:
            classes.append(extra)
    cls_str = " ".join(classes)

    esc_disp = html.escape(display)
    esc_locus = html.escape(display, quote=True)
    esc_title = html.escape(title, quote=True)
    id_attr = f' id="{html.escape(anchor_id, quote=True)}"' if (own_id and anchor_id) else ""
    if anchor_id:
        esc_href = html.escape(f"#{anchor_id}", quote=True)
        self.body.append(
            f'<a class="{cls_str}"{id_attr} href="{esc_href}" '
            f'data-locus="{esc_locus}" title="{esc_title}">{esc_disp}</a>'
        )
    else:
        self.body.append(
            f'<span class="{cls_str}" data-locus="{esc_locus}" title="{esc_title}">{esc_disp}</span>'
        )
    raise nodes.SkipNode


def depart_locus_node(self: Any, node: nodes.Element) -> None:
    """HTML departure visitor for locus_node."""


def locus_role(
    name: str,
    rawtext: str,
    text: str,
    lineno: int,
    inliner: Any,
    options: dict[str, Any] | None = None,
    content: list[str] | None = None,
) -> tuple[list[nodes.Node], list[nodes.system_message]]:
    """Role ``:locus:`` for canonical paragraph/passage loci floated to the right margin."""
    restored = utils.unescape(text, restore_backslashes=True).strip()
    display, anchor_id = parse_locus_role_text(restored)
    node = locus_node(rawtext, display)
    node["display"] = display
    node["anchor_id"] = anchor_id
    node["own_id"] = True
    node["title"] = f"Canonical locus: {display}"
    return [node], []


_MARGIN_MARK_RE = re.compile(r"^([*†‡§#¶]|\[[a-z0-9]{1,3}\]|[0-9]{1,2}|[a-z])\s+<(.+)>$", re.DOTALL)
_MARGIN_WHOLE_XREF_RE = re.compile(r"^(.+?)\s+<([a-zA-Z][a-zA-Z0-9_.:/-]*)>$")
_INLINE_MARGIN_TOKEN_RE = re.compile(r"(``[^`\n]+``|\*\*[^*\n]+\*\*|\*[^*\n]+\*)")


def parse_margin_role_text(raw_content: str) -> tuple[str, str]:
    """Parse ``:margin:`` content into ``(marker, note_text)``.

    Supports optional short callout mark ``* <Note text>`` or ``† <Note text>``;
    otherwise returns ``("◦", text)``.
    """
    text = (raw_content or "").strip()
    if not text:
        return "◦", ""
    m = _MARGIN_MARK_RE.match(text)
    if m:
        return m.group(1).strip(), m.group(2).strip()
    return "◦", text


def _build_inline_margin_children(note_text: str, inliner: Any = None) -> list[nodes.Node]:
    """Parse lightweight inline emphasis (``**bold**``, ``*italic*``, ````code````) safely.

    Also supports whole-note Sphinx cross-references ``Display <target>`` (for example,
    ``:margin:`2. sexti. <euclid:vi.2>```) when running under Sphinx, falling back to
    clean display text in standalone Docutils previews.

    Honors backslash-escaped asterisks (``\\*``) as literal ``*`` so historical marginalia
    never emit Docutils unmatched-emphasis warnings.
    """
    if inliner is not None:
        m_xref = _MARGIN_WHOLE_XREF_RE.match(note_text.strip())
        if m_xref:
            display = m_xref.group(1).strip()
            target = m_xref.group(2).strip()
            env = getattr(getattr(inliner, "document", None), "settings", None)
            env = getattr(env, "env", None) if env is not None else None
            if env is not None:
                try:
                    from sphinx import addnodes

                    xref = addnodes.pending_xref(
                        "",
                        refdomain="std",
                        reftype="ref",
                        reftarget=target.lower(),
                        refexplicit=True,
                        refwarn=True,
                    )
                    inner = nodes.inline("", "", classes=["std", "std-ref"])
                    for child in _build_inline_margin_children(display, inliner=None):
                        inner += child
                    xref += inner
                    return [xref]
                except ImportError:
                    pass
            return _build_inline_margin_children(display, inliner=None)

    esc_star = "\x00STAR\x00"
    esc_tick = "\x00TICK\x00"
    prepped = note_text.replace("\\*", esc_star).replace("\\`", esc_tick)

    def _restore(s: str) -> str:
        return s.replace(esc_star, "*").replace(esc_tick, "`")

    out: list[nodes.Node] = []
    for part in _INLINE_MARGIN_TOKEN_RE.split(prepped):
        if not part:
            continue
        if len(part) >= 4 and part.startswith("``") and part.endswith("``"):
            out.append(nodes.literal("", _restore(part[2:-2])))
        elif len(part) >= 4 and part.startswith("**") and part.endswith("**"):
            out.append(nodes.strong("", _restore(part[2:-2])))
        elif len(part) >= 2 and part.startswith("*") and part.endswith("*"):
            out.append(nodes.emphasis("", _restore(part[1:-1])))
        else:
            out.append(nodes.Text(_restore(part)))
    return out


def visit_margin_note_node(self: Any, node: nodes.Element) -> None:
    """HTML visitor for inline ``:margin:`` marginalia."""
    builder = getattr(self, "builder", None)
    current_docname = getattr(builder, "current_docname", "") if builder is not None else ""
    if getattr(self, "_margin_note_doc", None) != current_docname:
        self._margin_note_doc = current_docname
        self._margin_note_seq = 0
    self._margin_note_seq = int(getattr(self, "_margin_note_seq", 0)) + 1
    note_id = f"mn-{self._margin_note_seq}"

    marker = str(node.get("marker") or "◦").strip() or "◦"
    is_custom_mark = marker != "◦"
    preview_raw = re.sub(r"\s+", " ", node.astext()).strip()
    if len(preview_raw) > 140:
        preview_raw = preview_raw[:137].rsplit(" ", 1)[0] + "…"
    esc_preview = html.escape(preview_raw or "Marginal note", quote=True)
    esc_marker = html.escape(marker)
    toggle_cls = "margin-toggle is-custom-mark" if is_custom_mark else "margin-toggle"

    self.body.append(
        f'<span class="margin-note-wrap" data-margin-id="{note_id}">'
        f'<button type="button" class="{toggle_cls}" aria-expanded="false" '
        f'aria-controls="{note_id}" aria-label="Toggle marginal note" '
        f'title="{esc_preview}">{esc_marker}</button>'
        f'<span class="margin-note" id="{note_id}" role="note">'
    )


def depart_margin_note_node(self: Any, node: nodes.Element) -> None:
    """HTML departure visitor for margin_note_node."""
    self.body.append("</span></span>")


def margin_role(
    name: str,
    rawtext: str,
    text: str,
    lineno: int,
    inliner: Any,
    options: dict[str, Any] | None = None,
    content: list[str] | None = None,
) -> tuple[list[nodes.Node], list[nodes.system_message]]:
    """Role ``:margin:`` for inline marginalia floated to the right margin."""
    restored = utils.unescape(text, restore_backslashes=True).strip()
    marker, note_text = parse_margin_role_text(restored)
    node = margin_note_node(rawtext)
    node["marker"] = marker
    for child in _build_inline_margin_children(note_text, inliner=inliner):
        node += child
    return [node], []


_ROLE_NODE_VISITORS = [
    (geom_ref_node, visit_geom_ref_node, depart_geom_ref_node),
    (just_ref_node, visit_just_ref_node, depart_just_ref_node),
    (line_num_node, visit_line_num_node, depart_line_num_node),
    (cite_ref_node, visit_cite_ref_node, depart_cite_ref_node),
    (term_ref_node, visit_term_ref_node, depart_term_ref_node),
    (person_ref_node, visit_person_ref_node, depart_person_ref_node),
    (eq_ref_node, visit_eq_ref_node, depart_eq_ref_node),
    (coincide_ref_node, visit_coincide_ref_node, depart_coincide_ref_node),
    (fn_ref_node, visit_fn_ref_node, depart_fn_ref_node),
    (locus_node, visit_locus_node, depart_locus_node),
    (margin_note_node, visit_margin_note_node, depart_margin_note_node),
]

_ROLES = {
    "g": g_role,
    "just": just_role,
    "line": line_role,
    "cite": cite_role,
    "term": term_role,
    "person": person_role,
    "eq": eq_role,
    "coincide": coincide_role,
    "fn": fn_role,
    "locus": locus_role,
    "margin": margin_role,
}


def register_standalone_roles() -> None:
    """Register roles and HTML node visitors with standalone Docutils."""
    for role_name, role_fn in _ROLES.items():
        roles.register_local_role(role_name, role_fn)
        roles.register_canonical_role(role_name, role_fn)

    for node_cls, visit_fn, depart_fn in _ROLE_NODE_VISITORS:
        for translator_cls in (BaseHTMLTranslator, HTML5Translator):
            setattr(translator_cls, f"visit_{node_cls.__name__}", visit_fn)
            setattr(translator_cls, f"depart_{node_cls.__name__}", depart_fn)


def setup(app: Any) -> dict[str, Any]:
    """Register geometry and scholarly roles and nodes with Sphinx."""
    register_standalone_roles()
    for node_cls, visit_fn, depart_fn in _ROLE_NODE_VISITORS:
        app.add_node(
            node_cls,
            html=(visit_fn, depart_fn),
            epub=(visit_fn, depart_fn),
            override=True,
        )
    for role_name, role_fn in _ROLES.items():
        if role_name == "term":
            # Override both top-level :term: and Sphinx's std:term domain role
            app.add_role(role_name, role_fn, override=True)
            app.add_role_to_domain("std", role_name, role_fn, override=True)
        else:
            app.add_role(role_name, role_fn, override=True)

    return {
        "version": "0.1",
        "parallel_read_safe": True,
        "parallel_write_safe": True,
    }
