"""Post-processing and EPUB 3 validation for strict reader compatibility (Google Play Books, EPUBCheck)."""

from __future__ import annotations

import os
import posixpath
import re
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from typing import Any

SVG_NS = "http://www.w3.org/2000/svg"
XLINK_NS = "http://www.w3.org/1999/xlink"
XHTML_NS = "http://www.w3.org/1999/xhtml"
OPF_NS = "http://www.idpf.org/2007/opf"
DC_NS = "http://purl.org/dc/elements/1.1/"
EPUB_OPS_NS = "http://www.idpf.org/2007/ops"
NCX_NS = "http://www.daisy.org/z3986/2005/ncx/"

ET.register_namespace("", SVG_NS)
ET.register_namespace("xlink", XLINK_NS)

_XML_NCNAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_.-]*$")


def _to_xml_ncname(raw_id: str) -> str:
    """Normalize any raw ID into a strict XML NCName (disallowing colons/spaces)."""
    cleaned = re.sub(r"[^A-Za-z0-9_.-]", "-", raw_id.strip())
    if not cleaned:
        return "id"
    if not re.match(r"^[A-Za-z_]", cleaned):
        cleaned = f"id-{cleaned}"
    return cleaned


_DROP_CSS_PATHS: frozenset[str] = frozenset({
    "_static/styles.css",
    "_static/print.css",
    "_static/geometor-svg.css",
})

_EPUB_SVG_VAR_MAP: dict[str, str] = {
    # Adaptive reader foreground (works in Day / Sepia / Night themes)
    "--geom-fg": "currentColor",
    "--geom-primary": "currentColor",
    "--geom-text": "currentColor",
    "--geom-label": "currentColor",
    "--geom-point-fill": "currentColor",
    "--geom-point": "currentColor",
    "--geom-poly-fill": "currentColor",
    "--geom-stroke-primary": "currentColor",
    "--byrne-black": "currentColor",
    "--byrne-ink": "currentColor",
    "--byrne-fill-black": "currentColor",
    # Transparent / unboxed backgrounds and halos
    "--geom-bg": "none",
    "--geom-canvas-bg": "none",
    "--geom-point-stroke": "none",
    "--geom-label-halo": "none",
    "--byrne-paper": "none",
    "--byrne-halo": "none",
    # Concrete cross-theme colors
    "--geom-muted": "#64748b",
    "--geom-secondary": "#64748b",
    "--geom-carrier": "#64748b",
    "--geom-stroke-secondary": "#64748b",
    "--byrne-muted": "#64748b",
    "--geom-accent": "#b47814",
    "--geom-highlight": "#b47814",
    "--geom-golden": "#b47814",
    "--geom-accent-bg": "rgba(180, 120, 40, 0.16)",
    "--geom-accent-fill": "rgba(180, 120, 40, 0.16)",
    "--geom-assert": "#15803d",
    "--geom-given": "#15803d",
    "--geom-given-label": "#15803d",
    "--geom-segment": "#15803d",
    "--geom-polynomial": "#15803d",
    "--geom-assert-bg": "rgba(21, 128, 61, 0.14)",
    "--geom-coincide": "#0e7490",
    "--geom-select": "#0e7490",
    "--geom-hyper": "#2563eb",
    "--geom-rose": "#be123c",
    "--geom-line": "#57534e",
    "--geom-circle": "#a21caf",
    "--geom-guide": "#c2410c",
    "--geom-guide-label": "#c2410c",
    "--geom-polygon-stroke": "#3366cc",
    "--geom-section-active": "#3366cc",
    "--geom-polygon-fill": "rgba(51, 102, 204, 0.16)",
    "--geom-section-dim": "rgba(51, 102, 204, 0.18)",
    "--geom-golden-dim": "rgba(176, 127, 16, 0.22)",
    "--byrne-red": "#d92b2b",
    "--byrne-fill-red": "#d92b2b",
    "--byrne-blue": "#1c6ea4",
    "--byrne-fill-blue": "#1c6ea4",
    "--byrne-yellow": "#dca800",
    "--byrne-fill-yellow": "#dca800",
    "--geom-font-sans": "'Fira Sans Condensed', 'Fira Sans', sans-serif",
    "--geom-font-mono": "ui-monospace, monospace",
}

_ADAPTIVE_OR_TRANSPARENT_VARS: frozenset[str] = frozenset({
    "--geom-fg",
    "--geom-primary",
    "--geom-text",
    "--geom-label",
    "--geom-point-fill",
    "--geom-point",
    "--geom-poly-fill",
    "--geom-stroke-primary",
    "--byrne-black",
    "--byrne-ink",
    "--byrne-fill-black",
    "--geom-bg",
    "--geom-canvas-bg",
    "--geom-point-stroke",
    "--geom-label-halo",
    "--byrne-paper",
    "--byrne-halo",
})

_SVG_SHAPE_TAGS: frozenset[str] = frozenset({
    "path",
    "line",
    "circle",
    "ellipse",
    "rect",
    "polygon",
    "polyline",
    "text",
    "tspan",
})

_SVG_PRESENTATION_PROPS: frozenset[str] = frozenset({
    "fill",
    "fill-opacity",
    "stroke",
    "stroke-width",
    "stroke-linecap",
    "stroke-linejoin",
    "stroke-dasharray",
    "stroke-opacity",
    "opacity",
    "display",
    "visibility",
    "font-family",
    "font-size",
    "font-weight",
    "font-style",
    "text-anchor",
    "dominant-baseline",
})

_SVG_STROKE_CHECK_CLASSES: frozenset[str] = frozenset({
    "geom-line",
    "geom-bold",
    "geom-circle",
    "geom-circle-bold",
    "geom-arc",
    "geom-curve",
    "geom-ellipse",
    "geom-dashed",
    "geom-line-dashed",
    "geom-arc-dashed",
    "geom-dotted",
    "geom-arc-dotted",
    "geom-aux",
    "geom-tick",
    "geom-tick-mark",
    "geom-ang-arc",
    "geom-accent-line",
    "geom-assert-line",
    "byrne-stroke-red",
    "byrne-stroke-blue",
    "byrne-stroke-yellow",
    "byrne-stroke-black",
})

_URL_HASH_RE = re.compile(r'url\(\s*(["\']?)#([^)\s"\']+)\1\s*\)')
_CSS_URL_RE = re.compile(r'url\(\s*(["\']?)([^)"\']+)\1\s*\)')
_SVG_TAG_RE = re.compile(r"<(/?)svg\b([^>]*)>", flags=re.IGNORECASE | re.DOTALL)
_VIEWPORT_META_RE = re.compile(
    r"""<meta\b[^>]*\bname=["']viewport["'][^>]*/?>(?:\s*</meta>)?""",
    flags=re.IGNORECASE,
)
_LINK_TAG_RE = re.compile(
    r'<link\b([^>]*)/?>(?:\s*</link>)?',
    flags=re.IGNORECASE,
)
_SCRIPT_TAG_RE = re.compile(
    r'<script\b([^>]*)(?:>.*?</script>|/>)',
    flags=re.IGNORECASE | re.DOTALL,
)
_HEADING_ROLE_RE = re.compile(
    r"""<([A-Za-z][A-Za-z0-9:_-]*)\b([^>]*\brole=["']heading["'][^>]*)>""",
    flags=re.IGNORECASE,
)
_ATTR_RE = re.compile(r'([A-Za-z_:][A-Za-z0-9_.:-]*)\s*=\s*(?:"([^"]*)"|\'([^\']*)\')')


def _local_name(tag_or_attr: str) -> str:
    return tag_or_attr.split("}", 1)[-1]


def _append_class_token(elem: ET.Element, token: str) -> None:
    if not token:
        return
    tokens = elem.attrib.get("class", "").split()
    if token not in tokens:
        tokens.append(token)
        elem.attrib["class"] = " ".join(tokens)


def _rewrite_url_hashes(text: str, id_map: dict[str, str]) -> str:
    if not text or not id_map:
        return text

    def _repl(match: re.Match[str]) -> str:
        quote = match.group(1)
        old_id = match.group(2)
        new_id = id_map.get(old_id, old_id)
        return f"url({quote}#{new_id}{quote})"

    return _URL_HASH_RE.sub(_repl, text)


def _rewrite_svg_style_text(css_text: str, id_map: dict[str, str]) -> str:
    if not css_text:
        return css_text
    out = re.sub(
        r'svg\[data-svg-scope="([^"]+)"\]',
        r"svg.svg-scope-\1",
        css_text,
    )
    out = re.sub(
        r'\[data-coord-space="([A-Za-z0-9_-]+)"\]',
        r".geom-coord-\1",
        out,
    )
    out = re.sub(
        r'\[data-layer="([A-Za-z0-9_-]+)"\]',
        r".geom-layer-\1",
        out,
    )
    return _rewrite_url_hashes(out, id_map)


def _is_forbidden_svg_attr(attr_name: str) -> bool:
    local = _local_name(attr_name)
    return local.startswith(("data-", "aria-")) or local in {"role", "focusable"}


def _resolve_css_vars(
    value: str,
    var_map: dict[str, str],
    *,
    _depth: int = 0,
) -> str:
    """Resolve CSS var(--name, fallback) calls cleanly with balanced parentheses."""
    if not value or "var(" not in value or _depth > 8:
        return value

    out: list[str] = []
    idx = 0
    n = len(value)
    while idx < n:
        pos = value.find("var(", idx)
        if pos == -1:
            out.append(value[idx:])
            break
        out.append(value[idx:pos])
        depth = 1
        scan = pos + 4
        comma_at = -1
        while scan < n and depth > 0:
            ch = value[scan]
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    break
            elif ch == "," and depth == 1 and comma_at == -1:
                comma_at = scan
            scan += 1
        if depth != 0:
            out.append(value[pos:])
            break

        inner_start = pos + 4
        if comma_at != -1:
            var_name = value[inner_start:comma_at].strip()
            fallback = value[comma_at + 1 : scan].strip()
        else:
            var_name = value[inner_start:scan].strip()
            fallback = ""

        resolved = var_map.get(var_name)
        if resolved:
            out.append(_resolve_css_vars(resolved, var_map, _depth=_depth + 1))
        elif fallback:
            out.append(_resolve_css_vars(fallback, var_map, _depth=_depth + 1))
        else:
            out.append("currentColor")
        idx = scan + 1
    return "".join(out)


def _strip_at_blocks(css_text: str) -> str:
    """Strip CSS comments and @-rule brace blocks (such as @media dark mode)."""
    no_comments = re.sub(r"/\*.*?\*/", "", css_text, flags=re.DOTALL)
    out: list[str] = []
    i = 0
    n = len(no_comments)
    while i < n:
        if no_comments[i] == "@":
            semi = no_comments.find(";", i)
            brace = no_comments.find("{", i)
            if brace != -1 and (semi == -1 or brace < semi):
                depth = 1
                j = brace + 1
                while j < n and depth > 0:
                    if no_comments[j] == "{":
                        depth += 1
                    elif no_comments[j] == "}":
                        depth -= 1
                    j += 1
                i = j
                continue
            elif semi != -1:
                i = semi + 1
                continue
        out.append(no_comments[i])
        i += 1
    return "".join(out)


_DARK_OR_INTERACTIVE_SELECTOR_RE = re.compile(
    r"(?::hover|\.hover|:active|:focus|\btheme=dark\b|data-theme|\.dark\b"
    r"|\.light-theme\b|\.geom-highlight-active\b|\.geom-assert-active\b"
    r"|\.geom-coincide-active\b|\.geom-step-hidden\b|\.geom-step-ghost\b"
    r"|\.geom-ancestor-dim\b|\.is-panning\b|\.hide-)"
)


def _split_css_declarations(decl_block: str) -> dict[str, str]:
    """Parse key:value pairs while preserving colons inside parens/quotes."""
    decls: dict[str, str] = {}
    parts: list[str] = []
    cur: list[str] = []
    paren_depth = 0
    in_quote: str | None = None
    for ch in decl_block:
        if in_quote:
            cur.append(ch)
            if ch == in_quote:
                in_quote = None
            continue
        if ch in ("'", '"'):
            in_quote = ch
            cur.append(ch)
        elif ch == "(":
            paren_depth += 1
            cur.append(ch)
        elif ch == ")":
            paren_depth = max(0, paren_depth - 1)
            cur.append(ch)
        elif ch == ";" and paren_depth == 0:
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    if cur:
        parts.append("".join(cur))

    for raw in parts:
        if ":" not in raw:
            continue
        key, val = raw.split(":", 1)
        prop = key.strip().lower()
        clean_val = re.sub(r"\s*!important\s*$", "", val.strip(), flags=re.IGNORECASE)
        if prop:
            decls[prop] = clean_val
    return decls


def _harvest_svg_var_map(css_text: str) -> dict[str, str]:
    """Merge safe non-dark custom property definitions from an SVG <style> block."""
    var_map = dict(_EPUB_SVG_VAR_MAP)
    top_css = _strip_at_blocks(css_text)
    for sel_raw, body in re.findall(r"([^{}]+)\{([^{}]*)\}", top_css, flags=re.DOTALL):
        if _DARK_OR_INTERACTIVE_SELECTOR_RE.search(sel_raw):
            continue
        for prop, val in _split_css_declarations(body).items():
            if prop.startswith("--") and prop not in _ADAPTIVE_OR_TRANSPARENT_VARS:
                var_map[prop] = val
    return var_map


def _parse_rgb_channel(tok: str) -> int:
    tok = tok.strip()
    if tok.endswith("%"):
        return max(0, min(255, round(float(tok[:-1]) * 2.55)))
    return max(0, min(255, round(float(tok))))


def _normalize_svg_color(
    prop: str,
    val: str,
) -> tuple[str, str | None, str | None]:
    """Normalize CSS color into SVG 1.1 color + optional opacity attribute."""
    cleaned = val.strip()
    if not cleaned:
        return cleaned, None, None
    if cleaned.lower() == "transparent":
        return "none", None, None

    m_rgba = re.fullmatch(
        r"rgba\(\s*([^,]+)\s*,\s*([^,]+)\s*,\s*([^,]+)\s*,\s*([^)]+)\s*\)",
        cleaned,
        flags=re.IGNORECASE,
    )
    if m_rgba:
        try:
            r = _parse_rgb_channel(m_rgba.group(1))
            g = _parse_rgb_channel(m_rgba.group(2))
            b = _parse_rgb_channel(m_rgba.group(3))
            alpha_tok = m_rgba.group(4).strip()
            alpha = (
                float(alpha_tok[:-1]) / 100.0
                if alpha_tok.endswith("%")
                else float(alpha_tok)
            )
            alpha = max(0.0, min(1.0, alpha))
            hex_color = f"#{r:02x}{g:02x}{b:02x}"
            if prop == "fill":
                return hex_color, "fill-opacity", f"{alpha:.4g}"
            if prop == "stroke":
                return hex_color, "stroke-opacity", f"{alpha:.4g}"
            return hex_color, None, None
        except ValueError:
            return cleaned, None, None

    m_rgb = re.fullmatch(
        r"rgb\(\s*([^,]+)\s*,\s*([^,]+)\s*,\s*([^)]+)\s*\)",
        cleaned,
        flags=re.IGNORECASE,
    )
    if m_rgb:
        try:
            r = _parse_rgb_channel(m_rgb.group(1))
            g = _parse_rgb_channel(m_rgb.group(2))
            b = _parse_rgb_channel(m_rgb.group(3))
            return f"#{r:02x}{g:02x}{b:02x}", None, None
        except ValueError:
            return cleaned, None, None

    return cleaned, None, None


def _match_simple_selector(elem: ET.Element, token: str, *, is_root: bool = False) -> bool:
    """Match a simple selector with optional tag, #id, .classes, and :not(...)."""
    if not token:
        return False
    work = token.strip()
    if work == ":root":
        return is_root

    negations = re.findall(r":not\(([^)]+)\)", work)
    work = re.sub(r":not\([^)]+\)", "", work).strip()

    # Unsupported pseudo-classes/attributes fail closed so hover/state rules do not leak.
    if ":" in work or "[" in work or "]" in work:
        return False

    for neg in negations:
        if _match_simple_selector(elem, neg.strip(), is_root=is_root):
            return False

    tag_match = re.match(r"^([A-Za-z_*][A-Za-z0-9_-]*)", work)
    if tag_match:
        sel_tag = tag_match.group(1)
        if sel_tag != "*" and _local_name(elem.tag) != sel_tag:
            return False
        work = work[tag_match.end() :]

    elem_id = elem.attrib.get("id", "")
    for id_req in re.findall(r"#([A-Za-z0-9_-]+)", work):
        if elem_id != id_req:
            return False
    work = re.sub(r"#[A-Za-z0-9_-]+", "", work)

    elem_classes = set(elem.attrib.get("class", "").split())
    for cls_req in re.findall(r"\.([A-Za-z0-9_-]+)", work):
        if cls_req not in elem_classes:
            return False
    work = re.sub(r"\.[A-Za-z0-9_-]+", "", work)

    return work == ""


def _selector_specificity(chain: list[tuple[str, str]]) -> tuple[int, int, int]:
    ids = 0
    classes = 0
    tags = 0
    for _comb, part in chain:
        clean = re.sub(r":not\([^)]+\)", "", part)
        ids += len(re.findall(r"#[A-Za-z0-9_-]+", clean))
        classes += len(re.findall(r"\.[A-Za-z0-9_-]+", clean))
        if clean.startswith(":root"):
            classes += 1
        elif re.match(r"^[A-Za-z_][A-Za-z0-9_-]*", clean):
            tags += 1
    return (ids, classes, tags)


def _parse_selector_chain(selector: str) -> list[tuple[str, str]] | None:
    """Parse descendant / direct-child selector into [(combinator, simple_selector)]."""
    norm = re.sub(r"\s*>\s*", " > ", selector.strip())
    raw_tokens = norm.split()
    if not raw_tokens or raw_tokens[0] == ">" or raw_tokens[-1] == ">":
        return None
    chain: list[tuple[str, str]] = []
    comb = ""
    for tok in raw_tokens:
        if tok == ">":
            comb = ">"
            continue
        if tok.startswith(("::", "[")) or (":" in tok and not tok.startswith(":not(") and tok != ":root"):
            return None
        chain.append((comb if chain else "", tok))
        comb = " "
    return chain


def _selector_matches(
    chain: list[tuple[str, str]],
    elem: ET.Element,
    ancestors: list[ET.Element],
    root: ET.Element,
) -> bool:
    if not chain:
        return False
    if not _match_simple_selector(elem, chain[-1][1], is_root=(elem is root)):
        return False

    pos = len(ancestors) - 1
    idx = len(chain) - 2
    while idx >= 0:
        comb = chain[idx + 1][0]
        target_sel = chain[idx][1]
        if comb == ">":
            if pos < 0:
                return False
            anc = ancestors[pos]
            if not _match_simple_selector(anc, target_sel, is_root=(anc is root)):
                return False
            pos -= 1
        else:
            matched = False
            while pos >= 0:
                anc = ancestors[pos]
                pos -= 1
                if _match_simple_selector(anc, target_sel, is_root=(anc is root)):
                    matched = True
                    break
            if not matched:
                return False
        idx -= 1
    return True


def _rewrite_selector_ids(selector: str, id_map: dict[str, str]) -> str:
    if not id_map or "#" not in selector:
        return selector

    def _repl(match: re.Match[str]) -> str:
        old_id = match.group(1)
        return f"#{id_map.get(old_id, old_id)}"

    return re.sub(r"#([A-Za-z_][A-Za-z0-9_-]*)", _repl, selector)


def _parse_svg_style_rules(
    css_text: str,
    var_map: dict[str, str],
    id_map: dict[str, str] | None = None,
) -> list[tuple[tuple[int, int, int, int], list[tuple[str, str]], dict[str, str]]]:
    """Extract static presentation-attribute rules from an SVG <style> block."""
    top_css = _strip_at_blocks(css_text)
    rules: list[tuple[tuple[int, int, int, int], list[tuple[str, str]], dict[str, str]]] = []
    order = 0
    for sel_block, decl_raw in re.findall(r"([^{}]+)\{([^{}]*)\}", top_css, flags=re.DOTALL):
        decls_all = _split_css_declarations(decl_raw)
        pres_props: dict[str, str] = {}
        for prop, val in decls_all.items():
            if prop in _SVG_PRESENTATION_PROPS:
                resolved = _resolve_css_vars(val, var_map)
                norm_val, op_prop, op_val = _normalize_svg_color(prop, resolved)
                pres_props[prop] = norm_val
                if op_prop and op_val and op_prop not in decls_all:
                    pres_props[op_prop] = op_val
        if not pres_props:
            continue

        for raw_sel in sel_block.split(","):
            sel = raw_sel.strip()
            if not sel or _DARK_OR_INTERACTIVE_SELECTOR_RE.search(sel):
                continue
            if id_map:
                sel = _rewrite_selector_ids(sel, id_map)
            chain = _parse_selector_chain(sel)
            if not chain:
                continue
            spec = _selector_specificity(chain)
            rules.append(((*spec, order), chain, pres_props))
            order += 1

    rules.sort(key=lambda item: item[0])
    return rules


def _has_layer_ancestor(ancestors: list[ET.Element], layer: str) -> bool:
    cls_tok = f"geom-layer-{layer}"
    id_suffix = f"-{layer}"
    for anc in ancestors:
        if cls_tok in anc.attrib.get("class", "").split():
            return True
        aid = anc.attrib.get("id", "")
        if aid == layer or aid.endswith(id_suffix):
            return True
    return False


def _canonical_svg_defaults(
    elem: ET.Element,
    ancestors: list[ET.Element],
    *,
    is_math_space: bool,
) -> dict[str, str]:
    """Compute canonical presentation-attribute fallbacks for GEOMETOR / Byrne SVG classes."""
    tag = _local_name(elem.tag)
    classes = set(elem.attrib.get("class", "").split())
    props: dict[str, str] = {}

    if tag in _SVG_SHAPE_TAGS:
        # 1. Explorer math-space (.geometor-svg without pixel coord-space)
        if is_math_space:
            if _has_layer_ancestor(ancestors, "graphics"):
                if tag == "polyline" and "segment" in classes:
                    props.update({
                        "stroke": "#15803d",
                        "fill": "none",
                        "stroke-width": "6",
                        "stroke-linecap": "round",
                    })
                elif tag in ("polyline", "path") and "section" in classes:
                    props.update({
                        "stroke": "#b07f10" if "golden" in classes else "#3366cc",
                        "stroke-opacity": "0.22" if "golden" in classes else "0.18",
                        "fill": "none",
                        "stroke-width": "6",
                    })
                elif tag == "polyline":
                    props.update({
                        "stroke": "#3366cc",
                        "fill": "none",
                        "stroke-width": "6",
                        "stroke-linecap": "round",
                        "stroke-linejoin": "round",
                    })
                elif tag == "path" and "segment" in classes:
                    props.update({
                        "stroke": "#15803d",
                        "fill": "none",
                        "stroke-width": "6",
                        "stroke-linecap": "round",
                    })
                elif tag == "polygon":
                    props.update({
                        "stroke": "#3366cc",
                        "fill": "#3366cc",
                        "fill-opacity": "0.16",
                        "stroke-width": "6",
                        "stroke-linejoin": "round",
                    })
                elif tag == "path" and "wedge" in classes:
                    props.update({
                        "stroke": "#b47814",
                        "fill": "#b47814",
                        "fill-opacity": "0.16",
                        "stroke-width": "2",
                    })
            elif _has_layer_ancestor(ancestors, "elements"):
                if tag == "line" or (tag == "path" and "line" in classes):
                    props.update({
                        "fill": "none",
                        "stroke": "#57534e",
                        "stroke-width": "2",
                        "stroke-linecap": "round",
                    })
                elif tag == "circle" or (tag == "path" and "arc" in classes):
                    props.update({
                        "fill": "none",
                        "stroke": "#a21caf",
                        "stroke-width": "2",
                    })
                elif tag == "polyline" and "polynomial" in classes:
                    props.update({
                        "stroke": "#15803d",
                        "fill": "none",
                        "stroke-width": "2",
                    })
                if "golden" in classes:
                    props["stroke"] = "#b07f10"
                if "guide" in classes:
                    props["stroke"] = "#c2410c"
                    props["stroke-dasharray"] = "2, 4"
                if "bisector" in classes:
                    props["stroke-dasharray"] = "8, 4, 2, 4"
            elif _has_layer_ancestor(ancestors, "points"):
                if tag == "circle":
                    props.update({"fill": "currentColor", "stroke": "none"})
                    if "given" in classes:
                        props["fill"] = "#15803d"
                    elif "guide" in classes:
                        props["fill"] = "#c2410c"
            elif _has_layer_ancestor(ancestors, "labels") and tag == "text":
                props.update({
                    "fill": "currentColor",
                    "stroke": "none",
                    "font-weight": "600",
                })
                if "given-label" in classes:
                    props["fill"] = "#15803d"
                elif "guide-label" in classes:
                    props["fill"] = "#c2410c"
                elif "target-label" in classes:
                    props["fill"] = "#b07f10"

        # 2. Archival / Corpus .geom-* base defaults -> modifiers
        if classes & {
            "geom-line",
            "geom-segment",
            "geom-seg",
            "geom-primary",
            "geom-derived",
            "geom-construction",
            "geom-sub",
        }:
            props.update({
                "stroke": "currentColor",
                "fill": "none",
                "stroke-width": "1.8",
                "stroke-linecap": "round",
                "stroke-linejoin": "round",
            })

        if "geom-bold" in classes:
            props.update({
                "stroke": "currentColor",
                "fill": "none",
                "stroke-width": "2.4",
                "stroke-linecap": "round",
                "stroke-linejoin": "round",
            })

        if classes & {"geom-circle", "geom-arc", "geom-curve", "geom-ellipse"}:
            props.update({
                "stroke": "currentColor",
                "fill": "none",
                "stroke-width": "1.8",
                "stroke-linecap": "round",
                "stroke-linejoin": "round",
            })

        if "geom-circle-bold" in classes:
            props.update({
                "stroke": "currentColor",
                "fill": "none",
                "stroke-width": "2.4",
                "stroke-linecap": "round",
                "stroke-linejoin": "round",
            })

        if classes & {"geom-dashed", "geom-line-dashed", "geom-arc-dashed", "geom-aux", "poly-hidden"}:
            props.update({
                "stroke": "#64748b",
                "fill": "none",
                "stroke-width": "1.4",
                "stroke-dasharray": "5, 3.5",
                "stroke-linecap": "round",
                "stroke-linejoin": "round",
            })

        if classes & {"geom-dotted", "geom-arc-dotted"}:
            props.update({
                "stroke": "#64748b",
                "fill": "none",
                "stroke-width": "1.4",
                "stroke-dasharray": "2, 3.5",
                "stroke-linecap": "round",
                "stroke-linejoin": "round",
            })

        if classes & {"geom-tick", "geom-hatch"}:
            props.update({
                "stroke": "currentColor",
                "fill": "none",
                "stroke-width": "1.4",
                "stroke-linecap": "round",
            })

        if classes & {"geom-tick-mark", "geom-ang-arc"}:
            props.update({
                "stroke": "#15803d",
                "fill": "none",
                "stroke-width": "1.8",
                "stroke-linecap": "round",
            })

        if "geom-accent-line" in classes:
            props.update({
                "stroke": "#b47814",
                "fill": "none",
                "stroke-width": "2.1",
                "stroke-linecap": "round",
            })

        if "geom-assert-line" in classes:
            props.update({
                "stroke": "#15803d",
                "fill": "none",
                "stroke-width": "2.1",
                "stroke-linecap": "round",
            })

        if classes & {"geom-polygon", "geom-polygon-secondary", "geom-polygon-gnomon"}:
            props.setdefault("fill", "none")
            props.setdefault("stroke", "none")

        if classes & {"geom-polygon-stroked", "poly-stroke"}:
            props.update({
                "fill": "none",
                "stroke": "currentColor",
                "stroke-width": "1.8",
            })

        if "wedge" in classes and not _has_layer_ancestor(ancestors, "graphics"):
            props.update({
                "fill": "#b47814",
                "fill-opacity": "0.16",
                "stroke": "none",
            })

        if "svg-bg" in classes:
            props.update({"fill": "none", "stroke": "none"})

        if classes & {"geom-point", "geom-dot"}:
            props.update({"fill": "currentColor", "stroke": "none"})

        if classes & {"geom-point-accent", "golden-point"}:
            props.update({"fill": "#b47814", "stroke": "none"})

        if classes & {"geom-point-assert", "given-point"}:
            props.update({"fill": "#15803d", "stroke": "none"})

        if "geom-point-halo" in classes:
            props.update({"fill": "none", "stroke": "none"})

        if classes & {"geom-label", "geom-label-roman", "geom-label-sm", "geom-label-sub"}:
            lbl_font = (
                "'DejaVu Sans', 'Noto Sans Symbols', 'Fira Sans', sans-serif"
                if "geom-glyph" in classes
                else "'Fira Sans Condensed', 'Fira Sans', 'Liberation Sans', sans-serif"
            )
            props.update({
                "fill": "currentColor",
                "stroke": "none",
                "font-family": lbl_font,
                "font-weight": "700",
                "font-style": "normal",
            })

        # 3. Byrne Chiswick Press color classes
        has_byrne_fill = any(c.startswith("byrne-fill-") for c in classes)
        if "byrne-stroke-red" in classes:
            props["stroke"] = "#d92b2b"
            if not has_byrne_fill:
                props["fill"] = "none"
        elif "byrne-stroke-blue" in classes:
            props["stroke"] = "#1c6ea4"
            if not has_byrne_fill:
                props["fill"] = "none"
        elif "byrne-stroke-yellow" in classes:
            props["stroke"] = "#dca800"
            if not has_byrne_fill:
                props["fill"] = "none"
        elif "byrne-stroke-black" in classes:
            props["stroke"] = "currentColor"
            if not has_byrne_fill:
                props["fill"] = "none"

        if "byrne-fill-red" in classes:
            props["fill"] = "#d92b2b"
        elif "byrne-fill-blue" in classes:
            props["fill"] = "#1c6ea4"
        elif "byrne-fill-yellow" in classes:
            props["fill"] = "#dca800"
        elif "byrne-fill-black" in classes:
            props["fill"] = "currentColor"
        elif "byrne-fill-none" in classes:
            props["fill"] = "none"

        if "byrne-dotted" in classes:
            props["stroke-dasharray"] = "2, 3"
        elif "byrne-dashed" in classes:
            props["stroke-dasharray"] = "5, 3.5"
        if "byrne-thick" in classes:
            props["stroke-width"] = "2.8"

        if classes & {"byrne-op-text", "byrne-caption", "byrne-mult"}:
            props.update({"fill": "currentColor", "stroke": "none"})

    # Overlays & hidden labels stay hidden even on groups (<g class="geom-overlay">).
    if classes & {"geom-overlay", "dense-label", "geom-step-hidden"}:
        props.update({
            "display": "none",
            "opacity": "0",
            "fill": "none",
            "stroke": "none",
        })

    return props


def _sanitize_svg_fragment(svg_text: str, prefix: str) -> str:
    """Clean an inline or standalone SVG subtree and bake EPUB-safe SVG 1.1 attrs."""
    ET.register_namespace("", SVG_NS)
    ET.register_namespace("xlink", XLINK_NS)

    cleaned_in = re.sub(r"^\s*<\?xml[^>]*\?>\s*", "", svg_text)
    cleaned_in = re.sub(r"^\s*<!DOCTYPE[^>]*>\s*", "", cleaned_in)
    m_svg_open = re.match(r"^\s*<svg\b([^>]*)>", cleaned_in, flags=re.DOTALL)
    if m_svg_open and "xmlns=" not in m_svg_open.group(1):
        cleaned_in = (
            cleaned_in[: m_svg_open.start()]
            + f'<svg xmlns="{SVG_NS}"{m_svg_open.group(1)}>'
            + cleaned_in[m_svg_open.end() :]
        )
    root = ET.fromstring(cleaned_in)

    # Preserve root metadata hooks as CSS classes / <title> before stripping data-*/aria-*/role.
    scope_val = root.attrib.get("data-svg-scope", "").strip()
    if scope_val:
        _append_class_token(root, f"svg-scope-{scope_val}")

    coord_space = root.attrib.get("data-coord-space", "").strip()
    if coord_space:
        _append_class_token(root, f"geom-coord-{coord_space}")

    aria_label = root.attrib.get("aria-label", "").strip()
    if aria_label:
        has_title = any(
            _local_name(child.tag) == "title" for child in root
        )
        if not has_title:
            title_el = ET.Element(f"{{{SVG_NS}}}title")
            title_el.text = aria_label
            title_el.tail = "\n"
            root.insert(0, title_el)

    # First pass: promote data-layer to class, collect <style> CSS, and build prefixed ID map.
    id_map: dict[str, str] = {}
    used_new_ids: set[str] = set()
    style_chunks: list[str] = []
    style_parents: list[tuple[ET.Element, ET.Element]] = []
    for parent in root.iter():
        layer_val = parent.attrib.get("data-layer", "").strip()
        if layer_val:
            _append_class_token(parent, f"geom-layer-{layer_val}")
        old_id = parent.attrib.get("id")
        if old_id:
            norm_id = _to_xml_ncname(old_id)
            base_id = norm_id if norm_id.startswith(f"{prefix}-") else f"{prefix}-{norm_id}"
            cand_id = base_id
            suffix_n = 2
            while cand_id in used_new_ids:
                cand_id = f"{base_id}-{suffix_n}"
                suffix_n += 1
            used_new_ids.add(cand_id)
            id_map[old_id] = cand_id
        for child in list(parent):
            if _local_name(child.tag) == "style":
                if child.text:
                    style_chunks.append(_rewrite_svg_style_text(child.text, id_map))
                style_parents.append((parent, child))

    combined_css = "\n".join(style_chunks)
    var_map = _harvest_svg_var_map(combined_css) if combined_css else dict(_EPUB_SVG_VAR_MAP)
    style_rules = _parse_svg_style_rules(combined_css, var_map, id_map) if combined_css else []

    # Remove <style> elements so broken Play Books CSS sanitization cannot override attributes.
    for parent, style_el in style_parents:
        try:
            parent.remove(style_el)
        except ValueError:
            pass

    root_classes = set(root.attrib.get("class", "").split())
    is_math_svg = "math-svg" in root_classes
    is_math_space = (
        not is_math_svg
        and "geometor-svg" in root_classes
        and "geom-coord-pixel" not in root_classes
    )

    def _walk_and_bake(elem: ET.Element, ancestors: list[ET.Element]) -> None:
        old_id = elem.attrib.get("id")
        if old_id and old_id in id_map:
            elem.attrib["id"] = id_map[old_id]

        for attr_key in list(elem.attrib.keys()):
            val = elem.attrib[attr_key]
            local = _local_name(attr_key)
            if attr_key in ("href", f"{{{XLINK_NS}}}href") and val.startswith("#"):
                target = val[1:]
                if target in id_map:
                    elem.attrib[attr_key] = f"#{id_map[target]}"
            elif "url(" in val:
                elem.attrib[attr_key] = _rewrite_url_hashes(val, id_map)

            if _is_forbidden_svg_attr(attr_key) and local != "xmlns":
                del elem.attrib[attr_key]

        if is_math_svg:
            for child in list(elem):
                _walk_and_bake(child, [*ancestors, elem])
            return

        elem_classes = set(elem.attrib.get("class", "").split())

        # Priority 1: Canonical class / Explorer-layer defaults
        baked_defaults = _canonical_svg_defaults(
            elem, ancestors, is_math_space=is_math_space
        )

        # Priority 2: Embedded <style> rules matched against rewritten classes & IDs
        style_matched: dict[str, str] = {}
        for _key, chain, props in style_rules:
            if _selector_matches(chain, elem, ancestors, root):
                style_matched.update(props)

        # Priority 3: Element's own explicit presentation attributes & inline style="..."
        explicit_attrs: dict[str, str] = {}
        for prop in _SVG_PRESENTATION_PROPS:
            if prop in elem.attrib:
                raw_val = _resolve_css_vars(elem.attrib[prop], var_map)
                norm_val, op_prop, op_val = _normalize_svg_color(prop, raw_val)
                explicit_attrs[prop] = norm_val
                if op_prop and op_val and op_prop not in elem.attrib:
                    explicit_attrs[op_prop] = op_val

        inline_style_raw = elem.attrib.get("style", "")
        inline_pres: dict[str, str] = {}
        remaining_style_parts: list[str] = []
        if inline_style_raw:
            for sprop, sval in _split_css_declarations(inline_style_raw).items():
                resolved_val = _resolve_css_vars(sval, var_map)
                if sprop in _SVG_PRESENTATION_PROPS:
                    norm_val, op_prop, op_val = _normalize_svg_color(sprop, resolved_val)
                    inline_pres[sprop] = norm_val
                    if op_prop and op_val:
                        inline_pres.setdefault(op_prop, op_val)
                elif sprop == "background-color":
                    if resolved_val.lower() not in ("none", "transparent"):
                        remaining_style_parts.append(f"{sprop}: {resolved_val}")
                elif not sprop.startswith("--") and not sprop.startswith("transition"):
                    remaining_style_parts.append(f"{sprop}: {resolved_val}")

        merged: dict[str, str] = {}
        merged.update(baked_defaults)
        merged.update(style_matched)
        merged.update(explicit_attrs)
        merged.update(inline_pres)

        # Keep labels strictly upright bold sans-serif without thick stroke halos that obscure SVG 1.1 text.
        if elem_classes & {"geom-label", "geom-label-roman", "geom-label-sm", "geom-label-sub"}:
            if "geom-glyph" in elem_classes:
                merged.setdefault(
                    "font-family",
                    "'DejaVu Sans', 'Noto Sans Symbols', 'Fira Sans', sans-serif",
                )
            else:
                merged["font-family"] = (
                    "'Fira Sans Condensed', 'Fira Sans', 'Liberation Sans', sans-serif"
                )
            merged["font-weight"] = "700"
            merged["font-style"] = "normal"
            merged["stroke"] = "none"
            for halo_prop in ("stroke-width", "stroke-opacity", "paint-order"):
                merged.pop(halo_prop, None)
                elem.attrib.pop(halo_prop, None)

        if elem_classes & {"geom-overlay", "dense-label", "geom-step-hidden"}:
            merged["display"] = "none"
            merged["opacity"] = "0"
            merged["fill"] = "none"
            merged["stroke"] = "none"

        # Resolve any non-presentation attribute containing var(...)
        for attr_key in list(elem.attrib.keys()):
            if "var(" in elem.attrib[attr_key]:
                elem.attrib[attr_key] = _resolve_css_vars(elem.attrib[attr_key], var_map)

        for prop, val in merged.items():
            if val:
                elem.attrib[prop] = val

        if remaining_style_parts:
            elem.attrib["style"] = "; ".join(remaining_style_parts)
        elif "style" in elem.attrib:
            del elem.attrib["style"]

        next_ancestors = [*ancestors, elem]
        for child in list(elem):
            _walk_and_bake(child, next_ancestors)

    _walk_and_bake(root, [])
    return ET.tostring(root, encoding="unicode")


def _sanitize_epub_stylesheet_css(css_text: str) -> str:
    """Ensure EPUB stylesheets carry zero CSS variables or var() SVG overrides."""
    out = _rewrite_epub_svg_css(css_text)
    if "--geom-" not in out and "var(" not in out:
        return out
    # Drop legacy Section 9 / custom-property SVG rules that override element attrs.
    out = re.sub(
        r"svg\.euclid-graphic[\s\S]*?(?=/\* -+\s*10\.|\Z)",
        (
            "svg.euclid-graphic, .geometor-svg {\n"
            "  color: inherit;\n"
            '  font-family: "Fira Sans Condensed", "Fira Sans", sans-serif;\n'
            "  background-color: transparent;\n"
            "  max-width: 100%;\n"
            "  height: auto;\n"
            "}\n"
            "svg.euclid-graphic .geom-overlay, .geometor-svg .geom-overlay {\n"
            "  display: none;\n"
            "}\n\n"
        ),
        out,
        count=1,
    )
    out = re.sub(r"[^;\n{}]*--geom-[^;\n{}]+;?", "", out)
    out = _resolve_css_vars(out, _EPUB_SVG_VAR_MAP)
    return out


def _rewrite_epub_svg_css(css_text: str) -> str:
    """Rewrite SVG CSS selectors from data-* attributes to EPUB-safe classes."""
    out = re.sub(
        r'\[data-coord-space="([A-Za-z0-9_-]+)"\]',
        r".geom-coord-\1",
        css_text,
    )
    out = re.sub(
        r'\[data-layer="([A-Za-z0-9_-]+)"\]',
        r".geom-layer-\1",
        out,
    )
    return out


def _parse_tag_attrs(attr_str: str) -> dict[str, str]:
    attrs: dict[str, str] = {}
    for m in _ATTR_RE.finditer(attr_str):
        attrs[m.group(1)] = m.group(2) if m.group(2) is not None else (m.group(3) or "")
    return attrs


def _resolve_archive_rel(doc_href: str, rel_url: str) -> str | None:
    if not rel_url:
        return None
    stripped = rel_url.strip()
    if stripped.startswith(("http:", "https:", "//", "mailto:", "data:", "#")):
        return None
    target = stripped.split("#", 1)[0]
    if not target:
        return None
    base = posixpath.dirname(doc_href)
    return posixpath.normpath(posixpath.join(base, target))


def _ensure_html_lang(xhtml_text: str) -> str:
    m = re.search(r"<html\b([^>]*)>", xhtml_text, flags=re.IGNORECASE)
    if not m:
        return xhtml_text
    attrs_raw = m.group(1)
    attrs = _parse_tag_attrs(attrs_raw)
    additions: list[str] = []
    if "lang" not in attrs:
        additions.append('lang="en"')
    if "xml:lang" not in attrs:
        additions.append('xml:lang="en"')
    if not additions:
        return xhtml_text
    new_open = f"<html{attrs_raw} {' '.join(additions)}>"
    return xhtml_text[: m.start()] + new_open + xhtml_text[m.end() :]


def _collapse_viewport_metas(xhtml_text: str) -> str:
    seen = False

    def _repl(match: re.Match[str]) -> str:
        nonlocal seen
        if not seen:
            seen = True
            return '<meta name="viewport" content="width=device-width, initial-scale=1.0" />'
        return ""

    return _VIEWPORT_META_RE.sub(_repl, xhtml_text)


def _strip_missing_head_assets(
    xhtml_text: str, doc_href: str, valid_names: set[str]
) -> str:
    def _clean_link(match: re.Match[str]) -> str:
        attrs = _parse_tag_attrs(match.group(1))
        href = attrs.get("href", "")
        resolved = _resolve_archive_rel(doc_href, href)
        if resolved is not None and resolved not in valid_names:
            return ""
        return match.group(0)

    def _clean_script(match: re.Match[str]) -> str:
        attrs = _parse_tag_attrs(match.group(1))
        src = attrs.get("src", "")
        resolved = _resolve_archive_rel(doc_href, src)
        if resolved is not None and resolved not in valid_names:
            return ""
        return match.group(0)

    out = _LINK_TAG_RE.sub(_clean_link, xhtml_text)
    out = _SCRIPT_TAG_RE.sub(_clean_script, out)
    return out


def _add_missing_heading_aria_levels(xhtml_text: str) -> str:
    def _repl(match: re.Match[str]) -> str:
        tag = match.group(1)
        attrs_raw = match.group(2)
        if re.search(r'\baria-level\s*=', attrs_raw, flags=re.IGNORECASE):
            return match.group(0)
        if attrs_raw.rstrip().endswith("/"):
            inner = attrs_raw.rstrip()[:-1].rstrip()
            return f'<{tag}{inner} aria-level="2" />'
        return f'<{tag}{attrs_raw} aria-level="2">'

    return _HEADING_ROLE_RE.sub(_repl, xhtml_text)


def _dedupe_remaining_ids(xhtml_text: str) -> str:
    root = ET.fromstring(xhtml_text.encode("utf-8"))
    counts: Counter[str] = Counter()
    for elem in root.iter():
        eid = elem.attrib.get("id")
        if eid is not None:
            counts[eid] += 1
    dups = {eid for eid, cnt in counts.items() if cnt > 1}
    if not dups:
        return xhtml_text

    seen: Counter[str] = Counter()

    def _repl_id(match: re.Match[str]) -> str:
        quote = match.group(1)
        val = match.group(2)
        if val not in dups:
            return match.group(0)
        seen[val] += 1
        if seen[val] == 1:
            return match.group(0)
        return f'id={quote}{val}-dup{seen[val]}{quote}'

    return re.sub(r'\bid\s*=\s*(["\'])([^"\']+)\1', _repl_id, xhtml_text)


def _sub_outermost_svgs(
    xhtml_text: str,
    repl_fn: Any,
) -> str:
    """Replace each outermost <svg>...</svg> block cleanly even when SVGs nest."""
    parts: list[str] = []
    pos = 0
    depth = 0
    block_start = -1
    for m in _SVG_TAG_RE.finditer(xhtml_text):
        is_close = m.group(1) == "/"
        is_self_closing = not is_close and m.group(2).rstrip().endswith("/")
        if not is_close:
            if depth == 0:
                block_start = m.start()
                if block_start > pos:
                    parts.append(xhtml_text[pos:block_start])
            if not is_self_closing:
                depth += 1
            elif depth == 0:
                parts.append(repl_fn(xhtml_text[block_start : m.end()]))
                pos = m.end()
                block_start = -1
        elif depth > 0:
            depth -= 1
            if depth == 0 and block_start != -1:
                parts.append(repl_fn(xhtml_text[block_start : m.end()]))
                pos = m.end()
                block_start = -1
    if depth > 0 and block_start != -1:
        parts.append(xhtml_text[block_start:])
    elif pos < len(xhtml_text):
        parts.append(xhtml_text[pos:])
    return "".join(parts)


_TOCTREE_DIV_TAG_RE = re.compile(r"<(/?)div\b([^>]*)>", flags=re.IGNORECASE)
_TOCTREE_WRAPPER_CLS_RE = re.compile(
    r'\bclass\s*=\s*(?:"[^"]*\btoctree-wrapper\b[^"]*"|\'[^\']*\btoctree-wrapper\b[^\']*\')',
    flags=re.IGNORECASE,
)
_TOCTREE_UL_TAG_RE = re.compile(r"<(/?)ul\b[^>]*>", flags=re.IGNORECASE)
_TOCTREE_LI_CLS_RE = re.compile(
    r'<li\b[^>]*\bclass\s*=\s*(?:"[^"]*\btoctree-l\d+\b[^"]*"|\'[^\']*\btoctree-l\d+\b[^\']*\')',
    flags=re.IGNORECASE,
)


def _strip_balanced_toctree_divs(html_text: str) -> str:
    """Remove every `<div class="...toctree-wrapper...">...</div>` block safely."""
    if "toctree-wrapper" not in html_text:
        return html_text
    parts: list[str] = []
    pos = 0
    skip_depth = 0
    for m in _TOCTREE_DIV_TAG_RE.finditer(html_text):
        is_close = m.group(1) == "/"
        if skip_depth == 0:
            if not is_close and _TOCTREE_WRAPPER_CLS_RE.search(m.group(2)):
                parts.append(html_text[pos : m.start()])
                skip_depth = 1
        elif not is_close:
            skip_depth += 1
        else:
            skip_depth -= 1
            if skip_depth == 0:
                pos = m.end()
    if skip_depth == 0 and pos < len(html_text):
        parts.append(html_text[pos:])
    elif skip_depth > 0:
        return html_text
    return "".join(parts)


def _strip_epub_toctree_lists(xhtml_text: str) -> str:
    """Strip Sphinx rendered `toctree-wrapper` blocks and bare `toctree-l*` lists from EPUB XHTML."""
    out = _strip_balanced_toctree_divs(xhtml_text)
    if "toctree-l" not in out:
        return out
    parts: list[str] = []
    pos = 0
    depth = 0
    block_start = -1
    for m in _TOCTREE_UL_TAG_RE.finditer(out):
        is_close = m.group(1) == "/"
        if not is_close:
            if depth == 0:
                block_start = m.start()
            depth += 1
        elif depth > 0:
            depth -= 1
            if depth == 0 and block_start != -1:
                block = out[block_start : m.end()]
                if _TOCTREE_LI_CLS_RE.search(block):
                    parts.append(out[pos:block_start])
                    pos = m.end()
                block_start = -1
    if pos < len(out):
        parts.append(out[pos:])
    return "".join(parts)


def _sanitize_epub_xhtml_doc(
    xhtml_text: str,
    doc_href: str,
    valid_names: set[str],
    *,
    is_nav: bool = False,
) -> tuple[str, int]:
    """Sanitize an XHTML spine/content document without touching non-SVG namespaces."""
    out = _ensure_html_lang(xhtml_text)
    out = _collapse_viewport_metas(out)
    out = _strip_missing_head_assets(out, doc_href, valid_names)
    if not is_nav:
        out = _add_missing_heading_aria_levels(out)
        out = _strip_epub_toctree_lists(out)

    svg_count = 0
    if not is_nav and "<svg" in out:

        def _repl_svg(svg_fragment: str) -> str:
            nonlocal svg_count
            cleaned_svg = _sanitize_svg_fragment(
                svg_fragment, prefix=f"svg{svg_count}"
            )
            svg_count += 1
            return cleaned_svg

        out = _sub_outermost_svgs(out, _repl_svg)

    if doc_href == "epub-cover.xhtml" and 'class="epub-cover"' in out and 'epub:type="cover"' not in out:
        out = out.replace('<div class="epub-cover">', '<div class="epub-cover" epub:type="cover">', 1)

    if is_nav and 'epub:type="landmarks"' not in out and "</body>" in out:
        landmark_items: list[str] = []
        if "epub-cover.xhtml" in valid_names:
            landmark_items.append('        <li><a epub:type="cover" href="epub-cover.xhtml">Cover</a></li>')
        if "index.xhtml" in valid_names:
            landmark_items.append('        <li><a epub:type="toc" href="index.xhtml">Table of Contents</a></li>')
            landmark_items.append('        <li><a epub:type="bodymatter" href="index.xhtml">Start Reading</a></li>')
        if landmark_items:
            landmarks_nav = (
                '    <nav epub:type="landmarks" hidden="hidden">\n'
                '      <h2>Landmarks</h2>\n'
                '      <ol>\n'
                + "\n".join(landmark_items)
                + "\n      </ol>\n"
                "    </nav>\n"
            )
            out = out.replace("</body>", f"{landmarks_nav}  </body>", 1)

    out = _dedupe_remaining_ids(out)
    # Final parse guard so malformed XML fails fast at build time.
    ET.fromstring(out.encode("utf-8"))
    return out, svg_count


def _update_opf_xml(
    opf_text: str,
    valid_names: set[str],
    xhtml_docs: dict[str, str],
) -> tuple[str, dict[str, int]]:
    """Surgically update manifest item properties/drops and deduplicate spine itemrefs."""
    removed_ids: set[str] = set()
    kept_ids: set[str] = set()
    stats = {
        "manifest_items_dropped": 0,
        "svg_props_added": 0,
        "mathml_props_added": 0,
        "scripted_props_added": 0,
        "cover_props_added": 0,
        "spine_deduped": 0,
    }

    raster_cover_types = {"image/jpeg", "image/png", "image/gif", "image/webp"}
    cover_href_candidates = {
        "_static/cover.jpg",
        "_static/cover.png",
        "cover.jpg",
        "cover.png",
    }
    meta_cover_id = ""
    try:
        parsed_opf = ET.fromstring(opf_text.encode("utf-8"))
        for meta_el in parsed_opf.iter():
            if _local_name(meta_el.tag) == "meta" and meta_el.attrib.get("name") == "cover":
                meta_cover_id = (meta_el.attrib.get("content") or "").strip()
                if meta_cover_id:
                    break
    except ET.ParseError:
        meta_cover_id = ""

    resolved_cover_id = ""
    item_re = re.compile(r"<item\b([^>]*?)(/?)>", flags=re.DOTALL)

    def _update_item(match: re.Match[str]) -> str:
        nonlocal resolved_cover_id
        attrs_raw = match.group(1)
        slash = match.group(2) or " /"
        attrs = _parse_tag_attrs(attrs_raw)
        iid = attrs.get("id", "")
        href = attrs.get("href", "")
        mt = attrs.get("media-type", "")

        if href not in valid_names:
            if iid:
                removed_ids.add(iid)
            stats["manifest_items_dropped"] += 1
            return ""

        if iid:
            kept_ids.add(iid)

        if mt in raster_cover_types:
            existing_props = attrs.get("properties", "").split()
            is_cover_item = (
                (meta_cover_id and iid == meta_cover_id)
                or href in cover_href_candidates
                or "cover-image" in existing_props
            )
            if is_cover_item:
                resolved_cover_id = resolved_cover_id or iid
                if "cover-image" not in existing_props:
                    existing_props.append("cover-image")
                    stats["cover_props_added"] += 1
                    new_attrs_raw = re.sub(
                        r'\s*\bproperties\s*=\s*(?:"[^"]*"|\'[^\']*\')',
                        "",
                        attrs_raw,
                    ).rstrip()
                    slash_suffix = " /" if "/" in slash else ""
                    return f'<item{new_attrs_raw} properties="{" ".join(existing_props)}"{slash_suffix}>'
            return match.group(0)

        if mt != "application/xhtml+xml":
            return match.group(0)

        doc_text = xhtml_docs.get(href, "")
        existing_props = [
            tok
            for tok in attrs.get("properties", "").split()
            if tok not in ("svg", "mathml", "scripted")
        ]
        if "<svg" in doc_text:
            existing_props.append("svg")
            stats["svg_props_added"] += 1
        if "<math" in doc_text:
            existing_props.append("mathml")
            stats["mathml_props_added"] += 1
        if "<script" in doc_text:
            existing_props.append("scripted")
            stats["scripted_props_added"] += 1

        new_attrs_raw = re.sub(
            r'\s*\bproperties\s*=\s*(?:"[^"]*"|\'[^\']*\')',
            "",
            attrs_raw,
        ).rstrip()
        if existing_props:
            new_attrs_raw = f'{new_attrs_raw} properties="{" ".join(existing_props)}"'
        slash_suffix = " /" if "/" in slash else ""
        return f"<item{new_attrs_raw}{slash_suffix}>"

    out = item_re.sub(_update_item, opf_text)

    if resolved_cover_id and not meta_cover_id:
        out = re.sub(
            r"([ \t]*</metadata>)",
            f'    <meta name="cover" content="{resolved_cover_id}"/>\n\\1',
            out,
            count=1,
        )

    spine_re = re.compile(r"(<spine\b[^>]*>)(.*?)(</spine>)", flags=re.DOTALL)
    itemref_re = re.compile(r"<itemref\b([^>]*?)/?>", flags=re.DOTALL)

    def _dedupe_spine(match: re.Match[str]) -> str:
        open_tag, body, close_tag = match.group(1), match.group(2), match.group(3)
        seen_idrefs: set[str] = set()
        kept_lines: list[str] = []
        for ir_match in itemref_re.finditer(body):
            ir_attrs = _parse_tag_attrs(ir_match.group(1))
            idref = ir_attrs.get("idref", "")
            if not idref or idref in removed_ids or (kept_ids and idref not in kept_ids):
                stats["spine_deduped"] += 1
                continue
            if idref in seen_idrefs:
                stats["spine_deduped"] += 1
                continue
            seen_idrefs.add(idref)
            kept_lines.append(f"    {ir_match.group(0).strip()}")
        inner = "\n" + "\n".join(kept_lines) + "\n  " if kept_lines else "\n  "
        return f"{open_tag}{inner}{close_tag}"

    out = spine_re.sub(_dedupe_spine, out, count=1)
    # Remove empty lines left by dropped manifest items.
    out = re.sub(r"\n[ \t]*\n(?=[ \t]*<item\b|\s*</manifest>)", "\n", out)
    ET.fromstring(out.encode("utf-8"))
    return out, stats


def _inject_opf_provenance(opf_text: str, provenance: dict[str, Any]) -> str:
    """Insert EPUB 3 source commit and toolchain provenance into OPF ``<metadata>``."""
    from html import escape as _esc

    extra_lines: list[str] = []
    tree_url = str(provenance.get("source_tree_url") or "").strip()
    src_ver = str(provenance.get("source_version") or "").strip()
    meta_str = str(provenance.get("meta_string") or "").strip()

    if tree_url and f">{tree_url}</dc:source>" not in opf_text:
        extra_lines.append(f"    <dc:source>{_esc(tree_url)}</dc:source>")
    if src_ver and 'property="schema:version"' not in opf_text:
        extra_lines.append(f'    <meta property="schema:version">{_esc(src_ver)}</meta>')
    if meta_str:
        opf_text = re.sub(
            r'\s*<meta\b[^>]*name=["\']geometor:build-provenance["\'][^>]*/>\s*\n?',
            "\n",
            opf_text,
        )
        extra_lines.append(f'    <meta name="geometor:build-provenance" content="{_esc(meta_str)}"/>')

    if not extra_lines:
        return opf_text
    block = "\n".join(extra_lines) + "\n"
    return re.sub(r"([ \t]*</metadata>)", rf"{block}\1", opf_text, count=1)


def _stamp_epub_colophon(index_xhtml: str, provenance: dict[str, Any]) -> str:
    """Append or refresh a subtle source-provenance colophon line on ``index.xhtml``."""
    from html import escape as _esc

    src_lbl = str(provenance.get("source_label") or "").strip()
    tool_lbl = str(provenance.get("toolchain_label") or "").strip()
    built_at = str(provenance.get("built_at") or "").strip()
    if not src_lbl:
        return index_xhtml

    bits = ["GEOMETOR Press", _esc(src_lbl)]
    if tool_lbl:
        bits.append(_esc(tool_lbl))
    if built_at:
        bits.append(_esc(built_at))
    colophon = (
        '<aside class="epub-edition-colophon" aria-label="Edition Source Provenance">'
        f'<p>{" · ".join(bits)}</p></aside>'
    )
    cleaned = re.sub(
        r'<aside\b[^>]*class=["\']epub-edition-colophon["\'][^>]*>.*?</aside>',
        "",
        index_xhtml,
        flags=re.DOTALL,
    )
    if "</body>" in cleaned:
        return cleaned.replace("</body>", f"{colophon}</body>", 1)
    return cleaned + colophon


def finalize_epub(
    epub_path: str | Path,
    *,
    provenance: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Post-process an EPUB 3 archive for strict EPUBCheck / Google Play Books compliance."""
    path = Path(epub_path)
    entries: dict[str, bytes] = {}
    with zipfile.ZipFile(path, "r") as zf:
        for info in zf.infolist():
            entries[info.filename] = zf.read(info.filename)

    css_dropped: list[str] = []
    for drop_name in sorted(_DROP_CSS_PATHS):
        if drop_name in entries:
            del entries[drop_name]
            css_dropped.append(drop_name)

    valid_names = set(entries.keys())

    if "_static/epub.css" in entries:
        epub_css = entries["_static/epub.css"].decode("utf-8", errors="replace")
        entries["_static/epub.css"] = _sanitize_epub_stylesheet_css(epub_css).encode("utf-8")

    standalone_svgs_sanitized = 0
    for name in sorted(valid_names):
        if name.lower().endswith(".svg"):
            svg_txt = entries[name].decode("utf-8", errors="replace")
            entries[name] = _sanitize_svg_fragment(svg_txt, prefix="svg0").encode("utf-8")
            standalone_svgs_sanitized += 1

    # Detect nav href from OPF if available (usually nav.xhtml).
    nav_hrefs: set[str] = {"nav.xhtml"}
    if "content.opf" in entries:
        opf_root = ET.fromstring(entries["content.opf"])
        for it in opf_root.findall(f".//{{{OPF_NS}}}item"):
            if "nav" in it.attrib.get("properties", "").split():
                nav_hrefs.add(it.attrib.get("href", ""))

    inline_svgs_sanitized = 0
    xhtml_docs: dict[str, str] = {}
    for name in sorted(valid_names):
        if name.lower().endswith(".xhtml"):
            raw_txt = entries[name].decode("utf-8", errors="replace")
            cleaned_txt, count = _sanitize_epub_xhtml_doc(
                raw_txt,
                name,
                valid_names,
                is_nav=(name in nav_hrefs),
            )
            inline_svgs_sanitized += count
            if provenance and name == "index.xhtml":
                cleaned_txt = _stamp_epub_colophon(cleaned_txt, provenance)
            xhtml_docs[name] = cleaned_txt
            entries[name] = cleaned_txt.encode("utf-8")

    opf_stats: dict[str, int] = {}
    if "content.opf" in entries:
        opf_txt = entries["content.opf"].decode("utf-8", errors="replace")
        updated_opf, opf_stats = _update_opf_xml(opf_txt, valid_names, xhtml_docs)
        if provenance:
            updated_opf = _inject_opf_provenance(updated_opf, provenance)
        entries["content.opf"] = updated_opf.encode("utf-8")

        if "toc.ncx" in entries:
            opf_parsed = ET.fromstring(entries["content.opf"])
            uid_attr = opf_parsed.attrib.get("unique-identifier", "")
            uid_val = ""
            for ident in opf_parsed.findall(f".//{{{DC_NS}}}identifier"):
                if not uid_attr or ident.attrib.get("id") == uid_attr:
                    uid_val = (ident.text or "").strip()
                    if uid_val:
                        break
            if uid_val:
                ncx_txt = entries["toc.ncx"].decode("utf-8", errors="replace")
                ncx_txt = re.sub(
                    r'(<meta\b[^>]*\bname=["\']dtb:uid["\'][^>]*\bcontent=)(["\'])[^"\']*\2',
                    rf'\1"{uid_val}"',
                    ncx_txt,
                )
                ncx_txt = re.sub(
                    r'(<meta\b[^>]*\bcontent=)(["\'])[^"\']*\2([^>]*\bname=["\']dtb:uid["\'])',
                    rf'\1"{uid_val}"\3',
                    ncx_txt,
                )
                entries["toc.ncx"] = ncx_txt.encode("utf-8")

    # Atomically rewrite ZIP with EPUB OCF-compliant `mimetype` first and uncompressed.
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{path.stem}_", suffix=".epub.tmp", dir=str(path.parent)
    )
    os.close(fd)
    try:
        with zipfile.ZipFile(tmp_name, "w") as out_zf:
            mime_info = zipfile.ZipInfo("mimetype")
            mime_info.compress_type = zipfile.ZIP_STORED
            mime_info.extra = b""
            out_zf.writestr(mime_info, b"application/epub+zip")

            ordered_rest: list[str] = []
            for priority in ("META-INF/container.xml", "content.opf"):
                if priority in entries:
                    ordered_rest.append(priority)
            for name in sorted(entries.keys()):
                if name not in ("mimetype", "META-INF/container.xml", "content.opf"):
                    ordered_rest.append(name)

            for name in ordered_rest:
                info = zipfile.ZipInfo(name)
                info.compress_type = zipfile.ZIP_DEFLATED
                out_zf.writestr(info, entries[name])
        os.replace(tmp_name, path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise

    return {
        "css_dropped": css_dropped,
        "standalone_svgs_sanitized": standalone_svgs_sanitized,
        "inline_svgs_sanitized": inline_svgs_sanitized,
        **opf_stats,
    }


def _validate_svg_element_compliance(
    elem: ET.Element,
    local_tag: str,
    prefix: str,
    errors: list[str],
    *,
    is_standalone: bool = False,
) -> None:
    if is_standalone and local_tag == "script":
        errors.append(f"SVG: standalone {prefix} contains <script>")
    eid = elem.attrib.get("id")
    if eid is not None and not _XML_NCNAME_RE.match(eid):
        errors.append(f"RSC-005: {prefix} <{local_tag}> has non-NCName id='{eid}'")
    for ak, av in elem.attrib.items():
        if _is_forbidden_svg_attr(ak):
            code = "SVG" if is_standalone else "RSC-005"
            kind = "" if is_standalone else "inline SVG element "
            errors.append(
                f"{code}: {prefix} {kind}<{local_tag}> has forbidden attr '{_local_name(ak)}'"
            )
        if "var(--" in av:
            errors.append(
                f"SVG: {prefix} <{local_tag}> attr '{ak}' contains unresolved var(--"
            )
    if local_tag == "style":
        if elem.attrib.get("type") != "text/css":
            code = "SVG" if is_standalone else "RSC-005"
            errors.append(f"{code}: {prefix} <style> missing type='text/css'")
        if elem.text and "var(--" in elem.text:
            errors.append(f"SVG: {prefix} <style> contains unresolved var(--")

    elem_classes = set(elem.attrib.get("class", "").split())
    if "geom-overlay" in elem_classes and elem.attrib.get("display") != "none":
        errors.append(f"SVG: {prefix} .geom-overlay <{local_tag}> missing display='none'")
    if (
        local_tag in ("path", "line", "circle", "ellipse", "polyline")
        and (elem_classes & _SVG_STROKE_CHECK_CLASSES)
        and "geom-overlay" not in elem_classes
        and "dense-label" not in elem_classes
        and "geom-step-hidden" not in elem_classes
        and elem.attrib.get("display") != "none"
        and "stroke" not in elem.attrib
    ):
        errors.append(
            f"SVG: {prefix} <{local_tag}> ({elem.attrib.get('class', '')}) missing explicit stroke"
        )


def validate_epub(epub_path: str | Path) -> list[str]:
    """Validate an EPUB 3 archive against strict structural and Play Books rules."""
    errors: list[str] = []
    path = Path(epub_path)
    if not path.is_file():
        return [f"EPUB file not found: {path}"]

    with zipfile.ZipFile(path, "r") as zf:
        infos = zf.infolist()
        if not infos:
            return ["EPUB archive is empty"]

        first = infos[0]
        if first.filename != "mimetype":
            errors.append(f"OCF: first zip entry is '{first.filename}', expected 'mimetype'")
        if first.compress_type != zipfile.ZIP_STORED:
            errors.append("OCF: 'mimetype' must use ZIP_STORED (uncompressed)")
        if first.extra:
            errors.append("OCF: 'mimetype' must have empty extra field")
        try:
            mime_bytes = zf.read("mimetype")
            if mime_bytes != b"application/epub+zip":
                errors.append(f"OCF: 'mimetype' bytes invalid: {mime_bytes!r}")
        except KeyError:
            errors.append("OCF: 'mimetype' missing")

        names = set(zf.namelist())
        if "META-INF/container.xml" not in names:
            errors.append("OCF: missing META-INF/container.xml")
            return errors
        opf_path = "content.opf"
        try:
            container = ET.fromstring(zf.read("META-INF/container.xml"))
            rf = container.find(".//{urn:oasis:names:tc:opendocument:xmlns:container}rootfile")
            if rf is None:
                errors.append("OCF: missing <rootfile> in META-INF/container.xml")
            else:
                opf_path = rf.attrib.get("full-path", "content.opf")
                if opf_path not in names:
                    errors.append(f"OCF: rootfile '{opf_path}' missing in archive")
        except ET.ParseError as exc:
            errors.append(f"OCF: invalid XML in META-INF/container.xml: {exc}")
            return errors
        if opf_path not in names:
            return errors
        try:
            opf = ET.fromstring(zf.read(opf_path))
        except ET.ParseError as exc:
            errors.append(f"OPF: invalid XML in {opf_path}: {exc}")
            return errors
        # Check unique-identifier & dcterms:modified
        uid_attr = opf.attrib.get("unique-identifier", "")
        uid_value = ""
        dc_identifiers = opf.findall(f".//{{{DC_NS}}}identifier")
        matching_uid = [
            el for el in dc_identifiers if el.attrib.get("id") == uid_attr
        ]
        if not uid_attr or not matching_uid:
            errors.append(f"OPF: unique-identifier='{uid_attr}' does not resolve to any dc:identifier")
        else:
            uid_value = (matching_uid[0].text or "").strip()
            if not uid_value or uid_value.lower() == "unknown":
                errors.append(f"OPF: primary dc:identifier is placeholder/empty: {uid_value!r}")

        modified_ok = False
        for meta in opf.findall(f".//{{{OPF_NS}}}meta"):
            if meta.attrib.get("property") == "dcterms:modified":
                txt = (meta.text or "").strip()
                if re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", txt):
                    modified_ok = True
        if not modified_ok:
            errors.append("OPF: missing or malformed dcterms:modified (YYYY-MM-DDTHH:MM:SSZ)")

        # Manifest checks
        manifest = opf.find(f"{{{OPF_NS}}}manifest")
        if manifest is None:
            errors.append("OPF: missing <manifest>")
            return errors
        items: dict[str, tuple[str, str, set[str]]] = {}
        seen_ids: list[str] = []
        seen_hrefs: list[str] = []
        nav_hrefs: list[str] = []
        for it in manifest.findall(f"{{{OPF_NS}}}item"):
            iid = it.attrib.get("id", "")
            href = it.attrib.get("href", "")
            mt = it.attrib.get("media-type", "")
            props = set(it.attrib.get("properties", "").split())
            seen_ids.append(iid)
            seen_hrefs.append(href)
            items[iid] = (href, mt, props)
            if "nav" in props:
                nav_hrefs.append(href)
            if href not in names:
                errors.append(f"OPF: manifested href missing from archive: {href}")

        for dup_id, cnt in Counter(seen_ids).items():
            if cnt > 1:
                errors.append(f"OPF: duplicate manifest item id '{dup_id}' ({cnt}x)")
        for dup_href, cnt in Counter(seen_hrefs).items():
            if cnt > 1:
                errors.append(f"OPF: duplicate manifest item href '{dup_href}' ({cnt}x)")

        allowed_unmanifested = {"mimetype", opf_path}
        for name in sorted(names):
            if name in allowed_unmanifested or name.startswith("META-INF/"):
                continue
            if name not in seen_hrefs:
                errors.append(f"OPF: unmanifested archive file: {name}")

        # Cover image consistency checks (EPUB 3 properties="cover-image" & EPUB 2 <meta name="cover">)
        raster_cover_types = {"image/jpeg", "image/png", "image/gif", "image/webp"}
        for meta in opf.findall(f".//{{{OPF_NS}}}meta"):
            if meta.attrib.get("name") == "cover":
                cid = (meta.attrib.get("content") or "").strip()
                if not cid or cid not in items:
                    errors.append(f"OPF: <meta name='cover'> references missing manifest item '{cid}'")
                else:
                    c_href, c_mt, c_props = items[cid]
                    if c_mt not in raster_cover_types:
                        errors.append(
                            f"OPF: cover item '{cid}' ({c_href}) must use a raster image media-type, got '{c_mt}'"
                        )
                    if "cover-image" not in c_props:
                        errors.append(
                            f"OPF: cover item '{cid}' ({c_href}) missing properties='cover-image'"
                        )
        for iid, (href, mt, props) in items.items():
            if "cover-image" in props and mt not in raster_cover_types:
                errors.append(
                    f"OPF: cover-image item '{iid}' ({href}) has non-raster media-type '{mt}'"
                )

        # Spine checks
        spine = opf.find(f"{{{OPF_NS}}}spine")
        if spine is None:
            errors.append("OPF: missing <spine>")
        else:
            idrefs = [ir.attrib.get("idref", "") for ir in spine.findall(f"{{{OPF_NS}}}itemref")]
            if not idrefs:
                errors.append("OPF: <spine> is empty")
            for dup_ref, cnt in Counter(idrefs).items():
                if cnt > 1:
                    errors.append(f"OPF-034: duplicate spine itemref '{dup_ref}' ({cnt}x)")
            for ref in idrefs:
                if ref not in items:
                    errors.append(f"OPF: spine itemref '{ref}' missing from manifest")

        # Parse XHTML files & collect all element IDs
        file_ids: dict[str, set[str]] = {}
        xhtml_items = [
            (iid, href, props)
            for iid, (href, mt, props) in items.items()
            if mt == "application/xhtml+xml" and href in names
        ]
        for _iid, href, props in xhtml_items:
            raw_bytes = zf.read(href)
            try:
                root = ET.fromstring(raw_bytes)
            except ET.ParseError as exc:
                errors.append(f"RSC-005: invalid XML in {href}: {exc}")
                continue

            ids: list[str] = []
            vp_count = 0
            has_svg = False
            has_mathml = False
            is_nav_doc = href in nav_hrefs
            flagged_toctree = False
            for elem in root.iter():
                tag_ns = elem.tag.split("}", 1)[0][1:] if elem.tag.startswith("{") else ""
                local_tag = _local_name(elem.tag)
                eid = elem.attrib.get("id")
                if eid is not None:
                    ids.append(eid)
                    if (not eid or any(ch.isspace() for ch in eid)) and tag_ns != SVG_NS and local_tag != "svg":
                        errors.append(f"RSC-005: {href} <{local_tag}> has invalid id='{eid}'")
                if not is_nav_doc and not flagged_toctree:
                    elem_cls = set(elem.attrib.get("class", "").split())
                    if "toctree-wrapper" in elem_cls or "toctree-l1" in elem_cls:
                        errors.append(f"XHTML: {href} contains raw Sphinx toctree bullet list")
                        flagged_toctree = True
                if local_tag == "meta" and elem.attrib.get("name", "").lower() == "viewport":
                    vp_count += 1
                if elem.attrib.get("role") == "heading" and "aria-level" not in elem.attrib:
                    errors.append(f"RSC-005: {href} has role='heading' without aria-level")
                if tag_ns == SVG_NS or local_tag == "svg":
                    has_svg = True
                    _validate_svg_element_compliance(
                        elem, local_tag, href, errors, is_standalone=False
                    )
                if tag_ns == "http://www.w3.org/1998/Math/MathML" or local_tag == "math":
                    has_mathml = True

            for dup_eid, cnt in Counter(ids).items():
                if cnt > 1:
                    errors.append(f"RSC-005: duplicate id='{dup_eid}' in {href} ({cnt}x)")
            file_ids[href] = set(ids)

            if vp_count > 1:
                errors.append(f"XHTML: {href} has {vp_count} viewport <meta> tags")
            if has_svg and "svg" not in props:
                errors.append(f"OPF-014: {href} contains <svg> without manifest properties='svg'")
            if not has_svg and "svg" in props:
                errors.append(f"OPF-014: {href} declares properties='svg' without <svg>")
            if has_mathml and "mathml" not in props:
                errors.append(f"OPF-014: {href} contains <math> without manifest properties='mathml'")
            if not has_mathml and "mathml" in props:
                errors.append(f"OPF-014: {href} declares properties='mathml' without <math>")

            # Check relative links, img/script srcs, and fragment targets
            for elem in root.iter():
                for attr in ("href", "src"):
                    val = elem.attrib.get(attr)
                    if not val or val.startswith(("http:", "https:", "//", "mailto:", "data:")):
                        continue
                    if "#" in val:
                        path_part, frag = val.split("#", 1)
                    else:
                        path_part, frag = val, ""
                    target = (
                        href
                        if not path_part
                        else posixpath.normpath(posixpath.join(posixpath.dirname(href), path_part))
                    )
                    if path_part and target not in names:
                        errors.append(f"RSC-007: {href} references missing resource '{val}' -> '{target}'")
                    elif frag and target in file_ids and frag not in file_ids[target]:
                        errors.append(f"RSC-012: {href} references missing fragment '{val}' in '{target}'")

        # nav.xhtml checks
        if not nav_hrefs:
            errors.append("OPF: no manifest item with properties='nav'")
        for nav_href in nav_hrefs:
            if nav_href not in names:
                continue
            try:
                nav_root = ET.fromstring(zf.read(nav_href))
                has_toc_nav = any(
                    _local_name(el.tag) == "nav"
                    and el.attrib.get(f"{{{EPUB_OPS_NS}}}type") == "toc"
                    for el in nav_root.iter()
                )
                if not has_toc_nav:
                    errors.append(f"NAV: {nav_href} missing <nav epub:type='toc'>")
            except ET.ParseError as exc:
                errors.append(f"NAV: invalid XML in {nav_href}: {exc}")

        # toc.ncx checks
        if "toc.ncx" in names:
            try:
                ncx = ET.fromstring(zf.read("toc.ncx"))
                dtb_uid = ""
                for m in ncx.findall(f".//{{{NCX_NS}}}meta"):
                    if m.attrib.get("name") == "dtb:uid":
                        dtb_uid = (m.attrib.get("content") or "").strip()
                if uid_value and dtb_uid != uid_value:
                    errors.append(f"NCX: dtb:uid ({dtb_uid!r}) != OPF dc:identifier ({uid_value!r})")
                np_ids: list[str] = []
                for np_el in ncx.findall(f".//{{{NCX_NS}}}navPoint"):
                    np_ids.append(np_el.attrib.get("id", ""))
                    c_el = np_el.find(f"{{{NCX_NS}}}content")
                    if c_el is not None:
                        src = c_el.attrib.get("src", "")
                        t = src.split("#", 1)[0]
                        if t not in names:
                            errors.append(f"NCX: missing content src '{t}'")
                for dup_np, cnt in Counter(np_ids).items():
                    if cnt > 1:
                        errors.append(f"NCX: duplicate navPoint id '{dup_np}' ({cnt}x)")
            except ET.ParseError as exc:
                errors.append(f"NCX: invalid XML in toc.ncx: {exc}")

        # Standalone SVG checks
        for name in sorted(names):
            if name.lower().endswith(".svg"):
                try:
                    svg_root = ET.fromstring(zf.read(name))
                    for elem in svg_root.iter():
                        _validate_svg_element_compliance(
                            elem, _local_name(elem.tag), name, errors, is_standalone=True
                        )
                except ET.ParseError as exc:
                    errors.append(f"SVG: invalid XML in {name}: {exc}")

        # CSS url() and CSS variable checks
        for name in sorted(names):
            if name.lower().endswith(".css"):
                css_txt = zf.read(name).decode("utf-8", errors="replace")
                if "var(--" in css_txt:
                    errors.append(f"CSS: {name} contains unresolved var(--")
                for m in _CSS_URL_RE.finditer(css_txt):
                    ref = m.group(2).strip()
                    resolved = _resolve_archive_rel(name, ref)
                    if resolved is not None and resolved not in names:
                        errors.append(f"RSC-007: CSS {name} references missing asset '{ref}' -> '{resolved}'")

    return errors


def _discover_epubcheck_cmd(epub_path: Path) -> tuple[list[str], str] | None:
    """Locate W3C epubcheck (EPUBCHECK_JAR, binary on PATH, or ~/.local/share/epubcheck)."""
    env_jar = os.environ.get("EPUBCHECK_JAR", "").strip()
    if env_jar:
        jar_path = Path(env_jar).expanduser()
        java_bin = shutil.which("java")
        if jar_path.is_file() and java_bin:
            return [java_bin, "-jar", str(jar_path), str(epub_path)], f"java -jar {jar_path}"

    epubcheck_bin = shutil.which("epubcheck")
    if epubcheck_bin:
        return [epubcheck_bin, str(epub_path)], epubcheck_bin

    user_jar = Path.home() / ".local" / "share" / "epubcheck" / "epubcheck.jar"
    java_bin = shutil.which("java")
    if user_jar.is_file() and java_bin:
        return [java_bin, "-jar", str(user_jar), str(epub_path)], f"java -jar {user_jar}"

    return None


def run_epubcheck(epub_path: str | Path) -> dict[str, Any]:
    """Run external W3C epubcheck if available on the system."""
    path = Path(epub_path).resolve()
    discovered = _discover_epubcheck_cmd(path)
    if discovered is None:
        return {
            "available": False,
            "ok": True,
            "tool": None,
            "errors": [],
            "warnings": [],
        }

    cmd, tool_desc = discovered
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    combined = "\n".join(part for part in (proc.stdout, proc.stderr) if part)
    errors: list[str] = []
    warnings: list[str] = []
    for raw_line in combined.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if "FATAL(" in line or "ERROR(" in line:
            errors.append(line)
        elif "WARNING(" in line:
            warnings.append(line)

    if proc.returncode != 0 and not errors:
        errors.append(f"epubcheck exited with code {proc.returncode}")

    return {
        "available": True,
        "ok": proc.returncode == 0 and len(errors) == 0,
        "tool": tool_desc,
        "errors": errors,
        "warnings": warnings,
    }


def _extract_epub_summary(path: Path) -> dict[str, Any]:
    """Extract lightweight OPF/archive metadata for structured validation reports."""
    summary: dict[str, Any] = {
        "size_bytes": path.stat().st_size if path.is_file() else 0,
        "identifier": "",
        "title": "",
        "language": "",
        "spine_count": 0,
        "xhtml_count": 0,
        "svg_pages": 0,
        "has_cover": False,
        "cover_href": "",
        "has_landmarks": False,
        "has_medallion": False,
    }
    if not path.is_file():
        return summary

    try:
        with zipfile.ZipFile(path, "r") as zf:
            names = set(zf.namelist())
            summary["xhtml_count"] = sum(1 for n in names if n.lower().endswith(".xhtml"))
            if "META-INF/container.xml" not in names:
                return summary
            container = ET.fromstring(zf.read("META-INF/container.xml"))
            rf = container.find(".//{urn:oasis:names:tc:opendocument:xmlns:container}rootfile")
            opf_path = rf.attrib.get("full-path", "content.opf") if rf is not None else "content.opf"
            if opf_path not in names:
                return summary

            opf = ET.fromstring(zf.read(opf_path))
            uid_attr = opf.attrib.get("unique-identifier", "")
            for el in opf.findall(f".//{{{DC_NS}}}identifier"):
                if not uid_attr or el.attrib.get("id") == uid_attr:
                    txt = (el.text or "").strip()
                    if txt:
                        summary["identifier"] = txt
                        break
            summary["title"] = (opf.findtext(f".//{{{DC_NS}}}title") or "").strip()
            summary["language"] = (opf.findtext(f".//{{{DC_NS}}}language") or "").strip()
            summary["spine_count"] = len(opf.findall(f".//{{{OPF_NS}}}spine/{{{OPF_NS}}}itemref"))
            manifest_items = opf.findall(f".//{{{OPF_NS}}}manifest/{{{OPF_NS}}}item")
            summary["svg_pages"] = sum(
                1
                for it in manifest_items
                if "svg" in it.attrib.get("properties", "").split()
            )
            cover_href = next(
                (
                    it.attrib.get("href", "")
                    for it in manifest_items
                    if "cover-image" in it.attrib.get("properties", "").split()
                ),
                "",
            )
            summary["has_cover"] = bool(cover_href)
            summary["cover_href"] = cover_href
            summary["has_medallion"] = "_static/medallion.png" in names
            nav_href = next(
                (
                    it.attrib.get("href", "")
                    for it in manifest_items
                    if "nav" in it.attrib.get("properties", "").split()
                ),
                "nav.xhtml",
            )
            if nav_href in names:
                nav_txt = zf.read(nav_href).decode("utf-8", errors="ignore")
                summary["has_landmarks"] = 'epub:type="landmarks"' in nav_txt

            from .provenance import parse_provenance_meta_string

            prov_dict: dict[str, str] = {}
            for meta_el in opf.findall(f".//{{{OPF_NS}}}metadata/{{{OPF_NS}}}meta"):
                if meta_el.attrib.get("name") == "geometor:build-provenance":
                    prov_dict = parse_provenance_meta_string(meta_el.attrib.get("content", ""))
                elif meta_el.attrib.get("property") == "schema:version" and (meta_el.text or "").strip():
                    prov_dict.setdefault("schema_version", (meta_el.text or "").strip())
            dc_src = (opf.findtext(f".//{{{DC_NS}}}source") or "").strip()
            if dc_src:
                prov_dict["source_tree_url"] = dc_src
            summary["provenance"] = prov_dict
    except (zipfile.BadZipFile, ET.ParseError, OSError):
        pass

    return summary


def check_epub(epub_path: str | Path, *, use_epubcheck: bool = True) -> dict[str, Any]:
    """Run built-in strict EPUB 3 validation plus optional W3C epubcheck."""
    path = Path(epub_path).resolve()
    builtin_errors = validate_epub(path)
    epubcheck_res = (
        run_epubcheck(path)
        if use_epubcheck
        else {
            "available": False,
            "ok": True,
            "tool": None,
            "errors": [],
            "warnings": [],
        }
    )
    summary = _extract_epub_summary(path)
    ok = len(builtin_errors) == 0 and (
        not epubcheck_res["available"] or bool(epubcheck_res["ok"])
    )
    return {
        "ok": ok,
        "path": str(path),
        "name": path.name,
        **summary,
        "errors": builtin_errors,
        "epubcheck": epubcheck_res,
    }


def collect_epub_paths(targets: Sequence[str | Path]) -> list[Path]:
    """Expand explicit files and directories into sorted unique resolved .epub paths."""
    found: list[Path] = []
    seen: set[Path] = set()
    for raw in targets:
        target = Path(raw).expanduser().resolve()
        if target.is_file():
            if target.suffix.lower() == ".epub" and target not in seen:
                seen.add(target)
                found.append(target)
        elif target.is_dir():
            for cand in sorted(target.rglob("*.epub")):
                if ".epub_build" in cand.parts:
                    continue
                resolved = cand.resolve()
                if resolved not in seen:
                    seen.add(resolved)
                    found.append(resolved)
    return found

