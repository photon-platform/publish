"""Scholarly Bibliography formatting (Chicago, MLA, APA, BibTeX) and automated
bidirectional passage backlinks (`.. citation-formats::` and `.. backlinks::`).

Works directly from unified `Card` objects (local or inherited via `:card_ref:`)
and Sphinx's `:cite:`, `:person:`, and `:term:` inline role occurrences, grouping
parallel companion tracks (e.g., `LA · EN`, `EL · EN`) automatically.
"""

from __future__ import annotations

import html
import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from docutils import nodes

from .cards import Card, get_card_registry, resolve_document_card
from .directives.card import PendingBacklinks, PendingCitationFormats


def _slugify(val: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (val or "").lower()).strip("-")


def _bib_key(card: Card) -> str:
    explicit = str(card.bib.get("citation_key") or "").strip()
    if explicit:
        return explicit
    author_part = _slugify(card.author.split(",")[0].split()[-1]) if card.author else ""
    year_part = str(card.edition_year or card.year or "").strip().lstrip("-")
    title_words = [w for w in re.findall(r"[a-zA-Z0-9]+", card.title.lower()) if w not in ("the", "a", "an", "of", "de", "in")]
    title_part = title_words[0] if title_words else _slugify(card.docname)
    parts = [p for p in (author_part, year_part, title_part) if p]
    return "_".join(parts) or _slugify(card.id)


def _bib_entry_type(card: Card) -> str:
    wt = str(card.bib.get("work_type") or "").strip().lower()
    if wt in ("article", "journal", "paper"):
        return "article"
    if wt in ("incollection", "chapter", "inbook"):
        return "incollection"
    if wt in ("inproceedings", "conference"):
        return "inproceedings"
    if wt in ("phdthesis", "thesis", "dissertation"):
        return "phdthesis"
    if wt in ("misc", "manuscript", "web", "online"):
        return "misc"
    return "book"


def _effective_pub_year(card: Card) -> str:
    if card.edition_year not in (None, ""):
        return str(card.edition_year).strip()
    if card.year_display:
        return card.year_display
    if card.year_label:
        return card.year_label
    if card.year not in (None, ""):
        try:
            y = int(card.year)
            return f"{abs(y)} BCE" if y < 0 else str(y)
        except (TypeError, ValueError):
            return str(card.year)
    return "n.d."


def _orig_year_display(card: Card) -> str:
    if card.bib.get("orig_year"):
        return str(card.bib["orig_year"]).strip()
    if card.edition_year not in (None, "") and (card.year_display or card.year_label or card.year not in (None, "")):
        return card.year_display or card.year_label or (
            f"{abs(int(card.year))} BCE" if isinstance(card.year, int) and card.year < 0 else str(card.year)
        )
    return ""


def format_chicago(card: Card) -> str:
    """Format a Chicago Notes & Bibliography entry from `card`."""
    parts: list[str] = []
    if card.author:
        parts.append(f"{card.author.rstrip('.')}.")
    title_str = card.title.rstrip(".")
    if card.native_title and card.native_title.lower() != card.title.lower():
        title_str = f"{title_str} ({card.native_title})"
    parts.append(f"*{title_str}*.")

    editors = str(card.bib.get("editors") or card.bib.get("editor") or "").strip()
    translators = str(card.bib.get("translators") or card.bib.get("translator") or "").strip()
    if editors:
        parts.append(f"Edited by {editors.rstrip('.')}.")
    if translators:
        parts.append(f"Translated by {translators.rstrip('.')}.")

    place = str(card.bib.get("place") or "").strip()
    publisher = str(card.bib.get("publisher") or "").strip()
    pub_year = _effective_pub_year(card)
    pub_bits: list[str] = []
    if place and publisher:
        pub_bits.append(f"{place}: {publisher}")
    elif publisher:
        pub_bits.append(publisher)
    elif place:
        pub_bits.append(place)
    if pub_year:
        pub_bits.append(pub_year)
    if pub_bits:
        parts.append(", ".join(pub_bits) + ".")

    locus = str(card.bib.get("locus") or card.bib.get("pages") or "").strip()
    if locus:
        parts.append(f"{locus.rstrip('.')}.")

    doi = str(card.bib.get("doi") or "").strip()
    url = str(card.site_url or card.url or "").strip()
    if doi:
        parts.append(f"https://doi.org/{doi}.")
    elif url:
        parts.append(f"{url}.")

    return " ".join(parts)


def format_mla(card: Card) -> str:
    """Format an MLA 9th-edition citation entry from `card`."""
    parts: list[str] = []
    if card.author:
        parts.append(f"{card.author.rstrip('.')}.")
    parts.append(f"*{card.title.rstrip('.')}*.")

    editors = str(card.bib.get("editors") or card.bib.get("editor") or "").strip()
    translators = str(card.bib.get("translators") or card.bib.get("translator") or "").strip()
    if editors:
        parts.append(f"Edited by {editors.rstrip(',')},")
    if translators:
        parts.append(f"Translated by {translators.rstrip(',')},")

    publisher = str(card.bib.get("publisher") or "").strip()
    pub_year = _effective_pub_year(card)
    tail = [b for b in (publisher, pub_year) if b]
    if tail:
        parts.append(", ".join(tail) + ".")

    url = str(card.site_url or card.url or "").strip()
    if url:
        parts.append(f"{url}.")
    return " ".join(parts)


def format_apa(card: Card) -> str:
    """Format an APA 7th-edition citation entry from `card`."""
    parts: list[str] = []
    pub_year = _effective_pub_year(card)
    if card.author:
        parts.append(f"{card.author.rstrip('.')} ({pub_year}).")
    else:
        parts.append(f"({pub_year}).")

    editors = str(card.bib.get("editors") or card.bib.get("editor") or "").strip()
    translators = str(card.bib.get("translators") or card.bib.get("translator") or "").strip()
    qualifiers: list[str] = []
    if editors:
        qualifiers.append(f"{editors}, Ed.")
    if translators:
        qualifiers.append(f"{translators}, Trans.")
    qual_str = f" ({'; '.join(qualifiers)})" if qualifiers else ""
    parts.append(f"*{card.title.rstrip('.')}*{qual_str}.")

    publisher = str(card.bib.get("publisher") or "").strip()
    if publisher:
        parts.append(f"{publisher.rstrip('.')}.")

    orig = _orig_year_display(card)
    if orig and orig != pub_year:
        parts.append(f"(Original work composed {orig}).")

    doi = str(card.bib.get("doi") or "").strip()
    url = str(card.site_url or card.url or "").strip()
    if doi:
        parts.append(f"https://doi.org/{doi}")
    elif url:
        parts.append(url)
    return " ".join(parts)


def format_bibtex(card: Card) -> str:
    """Format a standards-compliant BibTeX entry from `card`."""
    entry_type = _bib_entry_type(card)
    key = _bib_key(card)
    fields: list[tuple[str, str]] = []

    if card.author:
        fields.append(("author", card.author))
    title_val = card.title
    if card.native_title and card.native_title.lower() != card.title.lower():
        title_val = f"{card.title} ({card.native_title})"
    fields.append(("title", title_val))

    editors = str(card.bib.get("editors") or card.bib.get("editor") or "").strip()
    if editors:
        fields.append(("editor", editors))
    translators = str(card.bib.get("translators") or card.bib.get("translator") or "").strip()
    if translators:
        fields.append(("translator", translators))

    if card.edition_year not in (None, ""):
        fields.append(("year", str(card.edition_year)))
        if card.year not in (None, ""):
            fields.append(("origdate", str(card.year)))
    elif card.year not in (None, ""):
        fields.append(("year", str(card.year)))
    elif card.year_label:
        fields.append(("year", card.year_label))

    for bib_k, out_k in (
        ("journal", "journal"),
        ("booktitle", "booktitle"),
        ("series", "series"),
        ("volume", "volume"),
        ("issue", "number"),
        ("pages", "pages"),
        ("publisher", "publisher"),
        ("place", "address"),
        ("isbn", "isbn"),
        ("doi", "doi"),
    ):
        val = str(card.bib.get(bib_k) or "").strip()
        if val:
            fields.append((out_k, val))

    url = str(card.site_url or card.url or "").strip()
    if url:
        fields.append(("url", url))

    lines = [f"@{entry_type}{{{key},"]
    for idx, (fk, fv) in enumerate(fields):
        comma = "," if idx < len(fields) - 1 else ""
        lines.append(f"  {fk:<10} = {{{fv}}}{comma}")
    lines.append("}")
    return "\n".join(lines)


def format_all_citations(card: Card) -> dict[str, str]:
    return {
        "chicago": format_chicago(card),
        "mla": format_mla(card),
        "apa": format_apa(card),
        "bibtex": format_bibtex(card),
    }


def _md_italics_to_html(text: str) -> str:
    esc = html.escape(text)
    return re.sub(r"\*([^*]+)\*", r"<em>\1</em>", esc)


def render_citation_formats_html(card: Card, *, title: str = "Cite This Work", extra_class: str = "") -> str:
    """Render interactive Chicago / MLA / APA / BibTeX tabs for a detail record."""
    formats = format_all_citations(card)
    box_id = f"cit-{_slugify(card.id or card.title)}"
    order = (("chicago", "Chicago"), ("mla", "MLA"), ("apa", "APA"), ("bibtex", "BibTeX"))

    buttons = []
    panels = []
    for idx, (key, label) in enumerate(order):
        active = " is-active" if idx == 0 else ""
        buttons.append(
            f'<button type="button" class="citation-tab{active}" data-cit-tab="{key}" '
            f'onclick="(function(b){{var box=b.closest(\'.citation-formats-box\');'
            f'box.querySelectorAll(\'.citation-tab\').forEach(function(x){{x.classList.remove(\'is-active\')}});'
            f'box.querySelectorAll(\'.citation-format-panel\').forEach(function(p){{p.classList.remove(\'is-active\')}});'
            f'b.classList.add(\'is-active\');'
            f'box.querySelector(\'[data-cit-panel=&quot;{key}&quot;]\').classList.add(\'is-active\');'
            f'}})(this)">{label}</button>'
        )
        if key == "bibtex":
            body = f"<pre>{html.escape(formats[key])}</pre>"
        else:
            body = f"<p>{_md_italics_to_html(formats[key])}</p>"
        panels.append(f'<div class="citation-format-panel{active}" data-cit-panel="{key}">{body}</div>')

    cls = f"citation-formats-box {html.escape(extra_class)}".strip()
    return (
        f'<section class="{cls}" id="{html.escape(box_id)}">'
        f'<h3 class="citation-formats-heading">{html.escape(title)}</h3>'
        f'<div class="citation-format-tabs">{"".join(buttons)}</div>'
        f'{"".join(panels)}'
        f"</section>"
    )


def render_static_citation_formats_html(card: Card, *, title: str = "Cite This Work", extra_class: str = "") -> str:
    """Render script-free Chicago + BibTeX citation box safe for strict EPUB 3 XHTML."""
    formats = format_all_citations(card)
    box_id = f"cit-{_slugify(card.id or card.title)}"
    cls = f"citation-formats-box citation-formats-static {html.escape(extra_class)}".strip()
    return (
        f'<section class="{cls}" id="{html.escape(box_id)}">'
        f'<h3 class="citation-formats-heading">{html.escape(title)}</h3>'
        f'<div class="citation-format-panel is-active">'
        f'<p class="citation-static-entry"><strong>Chicago:</strong> {_md_italics_to_html(formats["chicago"])}</p>'
        f'<pre class="citation-static-bib">{html.escape(formats["bibtex"])}</pre>'
        f"</div>"
        f"</section>"
    )


# ---------------------------------------------------------------------------
# Automated Bidirectional Passage Backlinks (Hoenen-Style Track Grouping)
# ---------------------------------------------------------------------------

TRACK_SUFFIX_RE = re.compile(r"-(en|la|el|grc|de|fr|it|da|summary|notes|commentary)$", re.IGNORECASE)


@dataclass
class RoleOccurrence:
    role_type: str  # 'person' | 'cite' | 'term'
    target: str
    slug: str
    docname: str
    doc_title: str
    section_title: str
    base_group: str  # e.g. 'caput-1/caput-1' so 'caput-1/caput-1' & 'caput-1/caput-1-en' pair cleanly
    track_label: str  # 'LA', 'EN', 'EL', or ''
    occ_id: str
    index_in_doc: int


BARE_TRACK_STEMS = {
    "index": "EN",
    "en": "EN",
    "la": "LA",
    "el": "EL",
    "grc": "EL",
    "de": "DE",
    "fr": "FR",
    "it": "IT",
    "da": "DA",
    "summary": "Summary",
    "notes": "Notes",
    "commentary": "Commentary",
}


def _infer_track_and_group(docname: str, meta: dict[str, Any]) -> tuple[str, str]:
    """Return `(base_group, track_label)` so parallel tracks pair cleanly
    for both legacy `<stem>-en` and folder-per-unit `<unit>/index` + `<unit>/la` layouts."""
    if "/" in docname:
        parent_dir, leaf = docname.rsplit("/", 1)
        leaf_low = leaf.lower()
        if leaf_low in BARE_TRACK_STEMS:
            lang = str(meta.get("lang") or meta.get("language") or "").strip().upper()
            label = lang if (leaf_low == "index" and lang and len(lang) <= 3) else BARE_TRACK_STEMS[leaf_low]
            return parent_dir, label

    stem = docname
    m = TRACK_SUFFIX_RE.search(stem)
    if m:
        suffix = m.group(1).lower()
        base_group = stem[: m.start()]
        label = suffix.upper() if len(suffix) <= 3 else suffix.title()
        return base_group, label

    lang = str(meta.get("lang") or meta.get("language") or meta.get("track") or "").strip()
    if lang:
        return stem, lang.upper() if len(lang) <= 3 else lang.title()
    return stem, ""


def _nearest_section_title(node: nodes.Node, fallback: str) -> str:
    cur = getattr(node, "parent", None)
    while cur is not None:
        if isinstance(cur, nodes.section):
            for child in cur.children:
                if isinstance(child, nodes.title):
                    return child.astext().strip()
        cur = getattr(cur, "parent", None)
    return fallback


def _extract_occurrences_from_doctree(
    doctree: nodes.document,
    docname: str,
    doc_title: str,
    doc_meta: dict[str, Any],
) -> list[RoleOccurrence]:
    """Extract all `:cite:`, `:person:`, `:term:` occurrences from an in-memory doctree."""
    from .roles.geometry import cite_ref_node, person_ref_node, term_ref_node

    base_group, track_label = _infer_track_and_group(docname, doc_meta)
    per_doc_counts: dict[tuple[str, str], int] = {}
    out: list[RoleOccurrence] = []
    node_types = (
        ("cite", cite_ref_node),
        ("person", person_ref_node),
        ("term", term_ref_node),
    )
    for role_type, cls in node_types:
        for n in doctree.findall(cls):
            target = str(n.get("ref_target") or "").strip()
            if not target:
                continue
            slug = _slugify(target)
            pair = (role_type, target)
            per_doc_counts[pair] = per_doc_counts.get(pair, 0) + 1
            idx_in_doc = per_doc_counts[pair]
            occ_id = f"occ-{role_type}-{slug}-{idx_in_doc}"
            sec_title = _nearest_section_title(n, doc_title)
            out.append(
                RoleOccurrence(
                    role_type=role_type,
                    target=target,
                    slug=slug,
                    docname=docname,
                    doc_title=doc_title,
                    section_title=sec_title,
                    base_group=base_group,
                    track_label=track_label,
                    occ_id=occ_id,
                    index_in_doc=idx_in_doc,
                )
            )
    return out


def record_doc_apparatus_occurrences(app: Any, doctree: nodes.document) -> None:
    """Record role occurrences during `doctree-read` while the doctree is already in memory."""
    env = app.env
    docname = getattr(env, "docname", "")
    if not docname:
        return
    if not hasattr(env, "publish_doc_occurrences"):
        env.publish_doc_occurrences = {}

    title_node = (getattr(env, "titles", {}) or {}).get(docname)
    if title_node is None:
        title_node = doctree.next_node(nodes.title)
    doc_title = title_node.astext().strip() if title_node is not None else docname.split("/")[-1]
    doc_meta = (getattr(env, "metadata", {}) or {}).get(docname, {}) or {}

    occs = _extract_occurrences_from_doctree(doctree, docname, doc_title, doc_meta)
    if occs:
        env.publish_doc_occurrences[docname] = occs
    else:
        env.publish_doc_occurrences.pop(docname, None)


def purge_doc_apparatus_occurrences(app: Any, env: Any, docname: str) -> None:
    """Remove cached role occurrences when a document is re-read or deleted."""
    store = getattr(env, "publish_doc_occurrences", None)
    if isinstance(store, dict):
        store.pop(docname, None)


def merge_doc_apparatus_occurrences(app: Any, env: Any, docnames: list[str], other: Any) -> None:
    """Merge per-document role occurrences from parallel read workers."""
    if not hasattr(env, "publish_doc_occurrences"):
        env.publish_doc_occurrences = {}
    other_store = getattr(other, "publish_doc_occurrences", None) or {}
    for dn in docnames:
        if dn in other_store:
            env.publish_doc_occurrences[dn] = other_store[dn]
        else:
            env.publish_doc_occurrences.pop(dn, None)


def collect_apparatus_occurrences(app: Any, env: Any) -> None:
    """Aggregate recorded role occurrences on `env-updated` with zero doctree unpickling."""
    index: dict[tuple[str, str], list[RoleOccurrence]] = defaultdict(list)
    per_doc = getattr(env, "publish_doc_occurrences", None)

    if isinstance(per_doc, dict):
        found = getattr(env, "found_docs", None)
        for docname in sorted(per_doc.keys()):
            if found is not None and docname not in found:
                continue
            title_node = (getattr(env, "titles", {}) or {}).get(docname)
            doc_title = title_node.astext().strip() if title_node is not None else None
            doc_meta = (getattr(env, "metadata", {}) or {}).get(docname, {}) or {}
            base_group, track_label = _infer_track_and_group(docname, doc_meta)
            for occ in per_doc[docname]:
                if doc_title:
                    occ.doc_title = doc_title
                occ.base_group = base_group
                occ.track_label = track_label
                index[(occ.role_type, occ.slug)].append(occ)
    else:
        # Fallback for direct/synthetic calls where doctree-read did not run
        for docname in sorted(getattr(env, "found_docs", set()) or ()):
            try:
                doctree = env.get_doctree(docname)
            except (OSError, KeyError, AttributeError, ValueError):
                continue
            title_node = (getattr(env, "titles", {}) or {}).get(docname)
            doc_title = title_node.astext().strip() if title_node is not None else docname.split("/")[-1]
            doc_meta = (getattr(env, "metadata", {}) or {}).get(docname, {}) or {}
            for occ in _extract_occurrences_from_doctree(doctree, docname, doc_title, doc_meta):
                index[(occ.role_type, occ.slug)].append(occ)

    env.publish_apparatus_backlinks = dict(index)


def _infer_backlink_kind_and_slug(docname: str, meta: dict[str, Any], card: Card | None) -> tuple[str, str]:
    """Infer `(role_type, slug)` from a detail record's path, `:type:`, or Sphinx labels."""
    entity_type = str(meta.get("type") or (card.type if card else "")).strip().lower()
    stem = docname.rsplit("/", 1)[-1]
    if stem == "index" and "/" in docname:
        stem = docname.rsplit("/", 2)[-2]

    if entity_type == "person" or "/people/" in f"/{docname}":
        return "person", _slugify(stem)
    if (
        entity_type in ("reference", "source", "source_record", "concordance", "book", "book_record")
        or "/bibliography/" in f"/{docname}"
        or "/sources/" in f"/{docname}"
        or "/concordance/" in f"/{docname}"
    ):
        return "cite", _slugify(stem)
    if entity_type == "term" or "/glossary/" in f"/{docname}":
        return "term", _slugify(stem)

    if card:
        for lbl in card.labels:
            for pref in ("person-", "cite-", "term-"):
                if lbl.startswith(pref):
                    return pref[:-1], lbl[len(pref) :]
    return "cite", _slugify(stem)


def _resolve_default_english_doc(
    base_group: str,
    occs: list[RoleOccurrence],
    env: Any = None,
) -> tuple[str, str, str]:
    """Resolve `(target_docname, anchor_id, display_title)` pointing cleanly to the
    English (default) page for `base_group`, regardless of which companion track cited it."""
    found_docs = getattr(env, "found_docs", None) if env is not None else None
    titles = getattr(env, "titles", None) if env is not None else None

    def _title_for(dn: str, fallback: str) -> str:
        if isinstance(titles, dict) and dn in titles and titles[dn] is not None:
            t = titles[dn].astext().strip()
            if t:
                return t
        return fallback

    # 1. Prefer an occurrence already on the explicit English track (`EN` or `*/index`)
    en_occ: RoleOccurrence | None = None
    for o in occs:
        if o.track_label == "EN":
            en_occ = o
            break
    if en_occ is None:
        for o in occs:
            if o.docname.endswith("/index"):
                en_occ = o
                break
    if en_occ is not None:
        # Verify an explicit `-en` sibling isn't preferred when `en_occ` is bare
        return en_occ.docname, en_occ.occ_id, _title_for(en_occ.docname, en_occ.doc_title)

    # 2. Citation appeared only in a non-English/auxiliary track (LA, EL, DE, Notes, Summary):
    #    resolve the section's English (default) page via `env.found_docs`
    if isinstance(found_docs, set) and base_group:
        for cand in (f"{base_group}/index", f"{base_group}-en", base_group):
            if cand in found_docs:
                match = next((o for o in occs if o.docname == cand), None)
                anchor = match.occ_id if match is not None else ""
                return cand, anchor, _title_for(cand, occs[0].doc_title)

    # 3. Standalone page with no companion tracks
    primary = occs[0]
    return primary.docname, primary.occ_id, _title_for(primary.docname, primary.doc_title)


def _book_prefix_for_doc(docname: str, env: Any) -> str:
    """Return concise book title prefix when `docname` sits inside a multi-book repo."""
    if env is None or "/" not in docname:
        return ""
    top = docname.split("/", 1)[0]
    book_root = f"{top}/index"
    if docname == book_root:
        return ""
    meta = (getattr(env, "metadata", None) or {}).get(book_root) or {}
    if meta.get("layout") != "book" and meta.get("type") != "book" and not meta.get("book_title"):
        return ""
    raw = str(meta.get("nav_title") or meta.get("book_title") or "").strip()
    if raw:
        return raw
    titles = getattr(env, "titles", None) or {}
    if book_root in titles and titles[book_root] is not None:
        return titles[book_root].astext().strip()
    return ""


def render_backlinks_html(
    builder: Any,
    fromdocname: str,
    occurrences: list[RoleOccurrence],
    *,
    env: Any = None,
    title: str = "Occurrences in This Work",
    extra_class: str = "",
) -> str:
    """Render clean per-section passage backlinks, always linking to the English (default) page."""
    if not occurrences:
        return ""

    # Deduplicate by logical text section (`base_group`) so each citing section appears once
    grouped: dict[str, list[RoleOccurrence]] = defaultdict(list)
    order_groups: list[str] = []
    for occ in occurrences:
        bg = occ.base_group or occ.docname
        if bg not in grouped:
            order_groups.append(bg)
        grouped[bg].append(occ)

    rows: list[str] = []
    seen_targets: set[str] = set()
    for bg in order_groups:
        occs = grouped[bg]
        target_doc, anchor_id, display_title = _resolve_default_english_doc(bg, occs, env=env)
        if target_doc in seen_targets:
            continue
        seen_targets.add(target_doc)

        book_prefix = _book_prefix_for_doc(target_doc, env)
        label = display_title
        if book_prefix and book_prefix.lower() not in label.lower():
            label = f"{book_prefix} — {label}"

        href = builder.get_relative_uri(fromdocname, target_doc)
        if anchor_id:
            href = f"{href}#{anchor_id}"
        rows.append(
            f'<li><a href="{html.escape(href, quote=True)}">{html.escape(label)}</a></li>'
        )

    if not rows:
        return ""
    cls = f"backlinks-box {html.escape(extra_class)}".strip()
    count = len(rows)
    return (
        f'<section class="{cls}">'
        f'<h3 class="backlinks-heading">{html.escape(title)} ({count})</h3>'
        f'<ul class="backlinks-chapter-list">{"".join(rows)}</ul>'
        f"</section>"
    )


def _load_shelf_catalog_data(srcdir: Path) -> tuple[dict[str, str], dict[str, dict[str, Any]]]:
    """Load GEOMETOR Press `shelf.yaml` series titles and repo entries if available nearby."""
    entries: dict[str, dict[str, Any]] = {}
    series_titles: dict[str, str] = {}
    resolved = srcdir.resolve()
    shelf_path: Path | None = None
    for anc in (resolved, *resolved.parents):
        for rel in ("press/resources/shelf.yaml", "geometor/press/resources/shelf.yaml"):
            cand = anc / rel
            if cand.is_file():
                shelf_path = cand
                break
        if shelf_path is not None:
            break
    if shelf_path is None:
        return series_titles, entries
    try:
        import yaml

        raw = yaml.safe_load(shelf_path.read_text(encoding="utf-8", errors="ignore")) or {}
        for skey, sdata in (raw.get("series") or {}).items():
            if isinstance(sdata, dict) and sdata.get("title"):
                series_titles[str(skey)] = str(sdata["title"])
        for item in raw.get("catalog") or []:
            if not isinstance(item, dict) or not item.get("repo"):
                continue
            repo_key = str(item["repo"]).strip().lower()
            entries[repo_key] = item
    except (OSError, ValueError, KeyError, TypeError):
        return {}, {}
    return series_titles, entries


def _is_entity_record_doc(fromdocname: str, doc_meta: dict[str, Any]) -> bool:
    """Return True when `fromdocname` is an individual person or citation record page."""
    if not fromdocname or fromdocname.endswith("/index") or fromdocname == "index":
        return False
    norm = f"/{fromdocname.strip('/')}"
    if any(seg in norm for seg in ("/people/", "/bibliography/", "/sources/", "/concordance/")):
        return True
    return str(doc_meta.get("type") or "").strip().lower() in {
        "person",
        "reference",
        "source",
        "source_record",
    }


def _collect_entity_backlinks(
    env: Any,
    backlink_index: dict[tuple[str, str], list[RoleOccurrence]],
    fromdocname: str,
    doc_meta: dict[str, Any],
    card: Card | None,
    *,
    kind: str = "auto",
    raw_key: str = "",
) -> list[RoleOccurrence]:
    """Gather all non-self `RoleOccurrence` items targeting an entity record page."""
    if kind == "auto" or not raw_key:
        inferred_kind, inferred_slug = _infer_backlink_kind_and_slug(fromdocname, doc_meta, card)
        if kind == "auto":
            kind = inferred_kind
        slug = _slugify(raw_key) if raw_key else inferred_slug
    else:
        slug = _slugify(raw_key)

    candidate_slugs: list[str] = []
    if slug:
        candidate_slugs.append(slug)
    if card and not raw_key:
        pref = f"{kind}-"
        for lbl in card.labels:
            if lbl.startswith(pref):
                s2 = _slugify(lbl[len(pref) :])
                if s2 and s2 not in candidate_slugs:
                    candidate_slugs.append(s2)

    occs: list[RoleOccurrence] = []
    for cslug in candidate_slugs:
        occs.extend(backlink_index.get((kind, cslug), []))
        # Also match locus-qualified citations (e.g. `aristotle:anal-post:I.2` for work `aristotle-anal-post`)
        if kind == "cite" and cslug:
            prefix = f"{cslug}-"
            for (rk, rslug), rlist in sorted(backlink_index.items()):
                if rk == "cite" and rslug.startswith(prefix):
                    occs.extend(rlist)

    # When viewing a book-scoped apparatus record (`<book>/{people,bibliography,concordance,sources}/<slug>`),
    # scope backlinks strictly to pages inside `<book>/`; top-level rollup records keep all occurrences.
    parts = fromdocname.split("/")
    book_scope_prefix = ""
    if len(parts) >= 3 and parts[1] in {"people", "bibliography", "concordance", "sources"}:
        book_scope_prefix = f"{parts[0]}/"

    filtered = [
        o
        for o in occs
        if o.docname != fromdocname and (not book_scope_prefix or o.docname.startswith(book_scope_prefix))
    ]
    return filtered


def _render_library_locator_html(
    app: Any,
    fromdocname: str,
    card: Card | None,
    doc_meta: dict[str, Any],
    *,
    doctree: nodes.document | None = None,
) -> str:
    """Render an 'In the GEOMETOR Library' InterSphinx/edition locator block for entity pages."""
    srcdir = Path(getattr(app.env, "srcdir", ".") or ".")
    series_titles, shelf_entries = _load_shelf_catalog_data(srcdir)
    current_repo = srcdir.resolve().parent.name.lower()

    matched_repos: list[str] = []
    site_url = str(doc_meta.get("site_url") or (card.site_url if card else "") or "").strip()
    card_ref = str(doc_meta.get("card_ref") or "").strip()

    def _add_repo(repo_slug: str) -> None:
        r = repo_slug.strip().lower()
        if r and r != current_repo and r not in matched_repos:
            matched_repos.append(r)

    if ":" in card_ref:
        _add_repo(card_ref.split(":", 1)[0])
    for url_str in (site_url, str(doc_meta.get("github_url") or "")):
        m_u = re.search(r"geometor\.github\.io/([A-Za-z0-9_.-]+)|github\.com/geometor/([A-Za-z0-9_.-]+)", url_str, re.IGNORECASE)
        if m_u:
            _add_repo(m_u.group(1) or m_u.group(2) or "")

    stem = fromdocname.rsplit("/", 1)[-1].lower()
    head = re.split(r"[-:_]", stem, maxsplit=1)[0]
    if stem in shelf_entries:
        _add_repo(stem)
    elif head in shelf_entries:
        _add_repo(head)

    # Also harvest explicit InterSphinx external links already resolved in the record's doctree
    cited_loci: list[tuple[str, str]] = []
    seen_hrefs: set[str] = set()
    if doctree is not None:
        for ref_node in doctree.findall(nodes.reference):
            refuri = str(ref_node.get("refuri") or "").strip()
            if not refuri.startswith(("http://", "https://")):
                continue
            m_ext = re.search(r"geometor\.github\.io/([A-Za-z0-9_.-]+)/(.*)", refuri, re.IGNORECASE)
            if m_ext:
                ext_repo = m_ext.group(1).lower()
                _add_repo(ext_repo)
                if m_ext.group(2).strip("/") and refuri not in seen_hrefs:
                    seen_hrefs.add(refuri)
                    lbl = ref_node.astext().strip() or m_ext.group(2)
                    cited_loci.append((lbl, refuri))

    if not matched_repos and not (site_url.startswith(("http://", "https://")) and f"/{current_repo}/" not in site_url):
        return ""

    items_html: list[str] = []
    mapping = getattr(app.config, "intersphinx_mapping", None) or {}
    for repo_slug in matched_repos:
        entry = shelf_entries.get(repo_slug) or {}
        ser_key = str(entry.get("series") or "").strip()
        ser_title = series_titles.get(ser_key, "GEOMETOR Press")
        works = entry.get("works") or []
        work_title = str(works[0].get("title")) if works and isinstance(works[0], dict) and works[0].get("title") else repo_slug.title()
        work_year = str(works[0].get("year")) if works and isinstance(works[0], dict) and works[0].get("year") else ""

        mapped_val = mapping.get(repo_slug)
        base_url = mapped_val[0] if isinstance(mapped_val, (tuple, list)) and mapped_val else ""
        if not base_url:
            base_url = f"https://geometor.github.io/{repo_slug}/"
        if card and card.url and card.url.startswith(("http://", "https://")) and f"/{repo_slug}/" in card.url:
            target_url = card.url
        elif site_url.startswith(("http://", "https://")) and f"/{repo_slug}/" in site_url:
            target_url = site_url
        else:
            target_url = base_url

        yr_html = f' <span class="library-year">({html.escape(work_year)})</span>' if work_year else ""
        items_html.append(
            f'<p class="library-locator-item">'
            f'<span class="library-series">{html.escape(ser_title)}</span> &#8212; '
            f'<strong>{html.escape(work_title)}</strong>{yr_html} '
            f'&#183; <a class="library-link" href="{html.escape(target_url, quote=True)}">Open Edition in GEOMETOR Press &#8599;</a>'
            f"</p>"
        )

    if not items_html and site_url.startswith(("http://", "https://")):
        items_html.append(
            f'<p class="library-locator-item">'
            f'<a class="library-link" href="{html.escape(site_url, quote=True)}">Open Edition in GEOMETOR Press &#8599;</a>'
            f"</p>"
        )

    if not items_html:
        return ""

    loci_html = ""
    if cited_loci:
        loci_links = ", ".join(
            f'<a class="library-locus-link" href="{html.escape(u, quote=True)}">{html.escape(l)}</a>'
            for l, u in cited_loci[:8]
        )
        loci_html = f'<p class="library-locator-loci"><strong>Cited Loci:</strong> {loci_links}</p>'

    return (
        '<section class="geometor-library-locator">'
        '<h3 class="library-locator-heading">In the GEOMETOR Library</h3>'
        f'{"".join(items_html)}'
        f"{loci_html}"
        "</section>"
    )


def process_bibliography_nodes(app: Any, doctree: nodes.document, fromdocname: str) -> None:
    """Resolve `PendingCitationFormats` and `PendingBacklinks` nodes on `doctree-resolved`."""
    env = app.env
    builder = app.builder
    registry = get_card_registry(app)
    cached_cards = getattr(env, "publish_cards", None) or {}
    backlink_index: dict[tuple[str, str], list[RoleOccurrence]] = (
        getattr(env, "publish_apparatus_backlinks", None) or {}
    )
    is_epub = getattr(builder, "name", "") == "epub" or getattr(builder, "format", "") == "epub"
    doc_meta = (getattr(env, "metadata", {}) or {}).get(fromdocname, {}) or {}
    page_card = cached_cards.get(fromdocname)

    for node in list(doctree.findall(PendingCitationFormats)):
        address = str(node.get("address") or "").strip()
        options = node.get("options") or {}
        if address:
            card = registry.resolve(address, fromdocname=fromdocname)
        else:
            card = page_card or resolve_document_card(
                env, builder, fromdocname, doctree=doctree, registry=registry
            )
        if card is None:
            node.replace_self([])
            continue
        if is_epub:
            html_out = render_static_citation_formats_html(
                card,
                title=options.get("title") or "Cite This Work",
                extra_class=options.get("class") or "",
            )
        else:
            html_out = render_citation_formats_html(
                card,
                title=options.get("title") or "Cite This Work",
                extra_class=options.get("class") or "",
            )
        node.replace_self(nodes.raw("", html_out, format="html"))

    backlink_nodes = list(doctree.findall(PendingBacklinks))
    for node in backlink_nodes:
        options = node.get("options") or {}
        raw_key = str(node.get("key") or "").strip()
        kind = str(node.get("kind") or "auto").strip().lower()
        occs = _collect_entity_backlinks(
            env,
            backlink_index,
            fromdocname,
            doc_meta,
            page_card,
            kind=kind,
            raw_key=raw_key,
        )
        if not occs:
            node.replace_self([])
            continue
        html_out = render_backlinks_html(
            builder,
            fromdocname,
            occs,
            env=env,
            title=options.get("title") or "Occurrences in This Work",
            extra_class=options.get("class") or "",
        )
        node.replace_self(nodes.raw("", html_out, format="html"))

    if _is_entity_record_doc(fromdocname, doc_meta):
        target_parent: nodes.Element = next(
            (c for c in reversed(doctree.children) if isinstance(c, nodes.section)),
            doctree,
        )
        if not backlink_nodes:
            auto_occs = _collect_entity_backlinks(env, backlink_index, fromdocname, doc_meta, page_card)
            if auto_occs:
                auto_html = render_backlinks_html(
                    builder,
                    fromdocname,
                    auto_occs,
                    env=env,
                    title="Occurrences in This Work",
                )
                if auto_html:
                    target_parent.append(nodes.raw("", auto_html, format="html"))
        lib_html = _render_library_locator_html(
            app,
            fromdocname,
            page_card,
            doc_meta,
            doctree=doctree,
        )
        if lib_html:
            target_parent.append(nodes.raw("", lib_html, format="html"))


def emit_bibliography_bib(app: Any, exception: Exception | None) -> None:
    """Export `docs/bibliography.bib` when the build contains bibliographic work records."""
    if exception is not None:
        return
    builder = getattr(app, "builder", None)
    if builder is None or getattr(builder, "format", "") != "html":
        return

    cards: dict[str, Card] = getattr(app.env, "publish_cards", None) or {}
    bib_cards = [
        c
        for c in cards.values()
        if c.type in ("reference", "book", "book_record", "source", "source_record", "concordance")
    ]
    if not bib_cards:
        return

    entries = [format_bibtex(c) for c in sorted(bib_cards, key=lambda x: (x.year_sort or 9999, x.title))]
    out_file = Path(app.outdir) / "bibliography.bib"
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text("\n\n".join(entries) + "\n", encoding="utf-8")


def setup(app: Any) -> dict[str, Any]:
    app.connect("doctree-read", record_doc_apparatus_occurrences)
    app.connect("env-purge-doc", purge_doc_apparatus_occurrences)
    app.connect("env-merge-info", merge_doc_apparatus_occurrences)
    app.connect("env-updated", collect_apparatus_occurrences)
    app.connect("doctree-resolved", process_bibliography_nodes)
    app.connect("build-finished", emit_bibliography_bib)
    return {
        "version": "0.1",
        "parallel_read_safe": True,
        "parallel_write_safe": True,
    }
