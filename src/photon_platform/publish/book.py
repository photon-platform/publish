"""Book subtree inheritance and multi-track context injection for the 'Website in a Website' Codex layout."""

from __future__ import annotations

import html
import os
import re
from typing import Any

try:
    from docutils import nodes
except ImportError:  # pragma: no cover
    nodes = None  # type: ignore

try:
    from photon_platform.publish.directives.collection import peek_metadata
except ImportError:  # pragma: no cover
    def peek_metadata(filepath: str) -> dict[str, str]:
        """Peek at the beginning of an RST file to extract top field-list metadata."""
        meta: dict[str, str] = {}
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                head = f.read(2048)
                for line in head.split("\n")[:25]:
                    line = line.strip()
                    if not line:
                        continue
                    if line.startswith(":") and ":" in line[1:]:
                        parts = line[1:].split(":", 1)
                        if len(parts) == 2:
                            meta[parts[0].strip()] = parts[1].strip()
                    elif not line.startswith("..") and len(line) > 0:
                        break
        except Exception:
            pass
        return meta



def _get_doc_metadata(env: Any, docname: str) -> dict[str, Any]:
    """Retrieve metadata for a docname from env.metadata with peek_metadata fallback."""
    meta: dict[str, Any] = {}
    if hasattr(env, "metadata") and docname in env.metadata:
        meta.update(env.metadata[docname])

    srcdir = getattr(env, "srcdir", None)
    if srcdir:
        rst_path = os.path.join(str(srcdir), f"{docname}.rst")
        if os.path.exists(rst_path):
            early = peek_metadata(rst_path)
            for k, v in early.items():
                meta.setdefault(k, v)
    return meta


def _get_doc_title(env: Any, docname: str, meta: dict[str, Any] | None = None) -> str:
    """Retrieve a clean title string for a docname."""
    if meta:
        if meta.get("book_title"):
            return str(meta["book_title"]).strip()
        if meta.get("title"):
            return str(meta["title"]).strip()
    titles = getattr(env, "titles", {})
    if docname in titles and titles[docname] is not None:
        return titles[docname].astext().strip()
    return docname


_TRACK_SUFFIX_PATTERNS: list[tuple[str, str, str]] = [
    (r"^translation-notes-(.+)$", "notes", "Notes"),
    (r"^(.+)[._-]proposition$", "proposition", "Proposition"),
    (r"^(.+)[._-]pseudocode$", "pseudocode", "Pseudocode"),
    (r"^(.+)[._-]video$", "video", "Video"),
    (r"^(.+)[._-]code$", "code", "Code"),
    (r"^(.+)[._-]lines$", "lines", "Lines"),
    (r"^(.+)[._-]relations$", "relations", "Relations"),
    (r"^(.+)[._-]heath$", "heath", "Heath"),
    (r"^(.+)[._-]en$", "en", "English"),
    (r"^(.+)[._-]el$", "el", "Greek"),
    (r"^(.+)[._-]grc$", "el", "Greek"),
    (r"^(.+)[._-]la$", "la", "Latin"),
    (r"^(.+)[._-]de$", "de", "German"),
    (r"^(.+)[._-]fr$", "fr", "French"),
    (r"^(.+)[._-]it$", "it", "Italian"),
    (r"^(.+)[._-]da$", "da", "Danish"),
    (r"^(.+)[._-]commentary$", "commentary", "Commentary"),
    (r"^(.+)[._-]summary$", "summary", "Summary"),
    (r"^(.+)[._-]notes$", "notes", "Notes"),
    (r"^(.+)[._-]folio$", "folio", "Folio"),
]


def _extract_unit_stem(basename: str, doc_dir: str) -> str:
    """Determine the shared unit stem for track sibling discovery."""
    for pattern, _key, _label in _TRACK_SUFFIX_PATTERNS:
        m = re.match(pattern, basename)
        if m:
            return m.group(1)
    if basename in {
        "index",
        "proposition",
        "pseudocode",
        "video",
        "code",
        "lines",
        "relations",
        "heath",
        "commentary",
        "summary",
        "notes",
        "folio",
        "en",
        "el",
        "grc",
        "la",
        "de",
        "fr",
        "it",
        "da",
    }:
        return os.path.basename(doc_dir) if doc_dir else basename
    return basename


def detect_companion_tracks(env: Any, pagename: str) -> list[dict[str, Any]]:
    """Detect companion tracks for ``pagename`` in ``env.found_docs``.

    Supports:

    - Elements 2.0 tracks: ``index`` (Pseudocode), ``video`` (Video), ``code`` (Code), ``heath`` (Heath)
    - Euclid tracks: ``index`` / ``proposition``, ``commentary``, ``notes``, ``folio``
      or ``<pagename>.commentary``, ``<pagename>.notes``
    - Multilingual tracks: ``<stem>_en`` / ``-en``, ``-el`` (Greek), ``-la`` (Latin),
      ``-de`` (German), ``-fr`` (French), ``-it`` (Italian), ``-da`` (Danish),
      ``-summary``, ``-notes``
    - Hoenen tracks: ``<stem>`` (Latin), ``<stem>-en``, ``<stem>-summary``, ``translation-notes-<stem>``
    """
    found_docs: set[str] = set(getattr(env, "found_docs", set()))
    if not found_docs:
        return []

    doc_dir = os.path.dirname(pagename)
    basename = os.path.basename(pagename)
    stem = _extract_unit_stem(basename, doc_dir)

    def _qual(local_name: str) -> str:
        return f"{doc_dir}/{local_name}" if doc_dir else local_name

    # Explicit frontmatter tracks declaration: e.g. `:tracks: English: index | Latin: la | Summary: summary | Notes: notes`
    page_meta = _get_doc_metadata(env, pagename)
    raw_tracks = page_meta.get("tracks")
    if not raw_tracks and basename != "index" and doc_dir:
        parent_idx_meta = _get_doc_metadata(env, f"{doc_dir}/index")
        if parent_idx_meta.get("type") not in ("book", "book_title") and "book_title" not in parent_idx_meta:
            raw_tracks = parent_idx_meta.get("tracks")
    if raw_tracks and isinstance(raw_tracks, str):
        parsed_tracks: list[dict[str, Any]] = []
        for segment in raw_tracks.split("|"):
            if ":" in segment:
                lbl, doc_target = segment.split(":", 1)
                clean_lbl = lbl.strip()
                clean_target = doc_target.strip()
                target_doc = _qual(clean_target) if not clean_target.startswith("/") else clean_target.lstrip("/")
                if target_doc in found_docs:
                    parsed_tracks.append(
                        {
                            "key": clean_target,
                            "label": clean_lbl,
                            "docname": target_doc,
                            "active": target_doc == pagename,
                        }
                    )
        if len(parsed_tracks) > 1:
            return parsed_tracks

    # Determine if bare `<stem>` is the Latin/original primary track (e.g. Hoenen `caput-1/caput-1`)
    has_hyphen_or_under_en = _qual(f"{stem}-en") in found_docs or _qual(f"{stem}_en") in found_docs
    has_separate_en = has_hyphen_or_under_en or _qual(f"{stem}.en") in found_docs or _qual("en") in found_docs
    has_elements_siblings = (
        any(_qual(name) in found_docs for name in ("heath", f"{stem}.heath"))
        or os.path.basename(doc_dir).startswith("G.")
    )
    has_proposition_siblings = any(
        _qual(name) in found_docs
        for name in ("commentary", f"{stem}.commentary", f"{stem}_commentary", f"{stem}-commentary")
    )
    has_bare_lang_siblings = any(
        _qual(lang) in found_docs for lang in ("el", "grc", "la", "de", "fr", "it", "da")
    )
    has_title_lang_siblings = any(
        _qual(f"title-{lang}") in found_docs for lang in ("el", "grc", "la", "de", "fr", "it", "da")
    )
    has_summary_or_notes = any(
        _qual(name) in found_docs for name in ("summary", "notes")
    )

    is_unit_dir = not doc_dir or stem == os.path.basename(doc_dir)
    index_meta = _get_doc_metadata(env, _qual("index")) if _qual("index") in found_docs else {}
    index_type = str(index_meta.get("type", "")).strip().lower()
    has_child_subdirs = bool(
        doc_dir
        and any(
            d.startswith(f"{doc_dir}/") and "/" in d[len(doc_dir) + 1 :]
            for d in found_docs
        )
    )
    is_container_index = (
        index_type in _CONTAINER_TYPES
        or "book_title" in index_meta
        or has_child_subdirs
    )

    is_book_title_dir = (
        index_type in ("book", "book_title")
        or "book_title" in index_meta
    )
    is_book_title_page = (
        page_meta.get("type") in ("book", "book_title")
        or "book_title" in page_meta
        or basename.startswith("title-")
        or (is_book_title_dir and basename in ("index", "summary", "notes", "commentary"))
    )
    # Book Title Page auto-detection: `index` + `title-<lang>` (+ optional `summary`, `notes`)
    if is_book_title_page and has_title_lang_siblings and _qual("index") in found_docs:
        title_tracks: list[dict[str, Any]] = [
            {
                "key": "en",
                "label": "English",
                "docname": _qual("index"),
                "active": _qual("index") == pagename,
            }
        ]
        for lang_code, lang_label in (
            ("el", "Greek"),
            ("grc", "Greek"),
            ("la", "Latin"),
            ("de", "German"),
            ("fr", "French"),
            ("it", "Italian"),
            ("da", "Danish"),
        ):
            cand = _qual(f"title-{lang_code}")
            if cand in found_docs:
                title_tracks.append(
                    {
                        "key": "el" if lang_code == "grc" else lang_code,
                        "label": lang_label,
                        "docname": cand,
                        "active": cand == pagename,
                    }
                )
        for aux_key, aux_label in (
            ("commentary", "Commentary"),
            ("summary", "Summary"),
            ("notes", "Notes"),
        ):
            cand = _qual(aux_key)
            if cand in found_docs:
                title_tracks.append(
                    {
                        "key": aux_key,
                        "label": aux_label,
                        "docname": cand,
                        "active": cand == pagename,
                    }
                )
        if len(title_tracks) > 1:
            return title_tracks

    # Determine canonical key & label for `index` in a folder-per-unit directory
    if has_elements_siblings:
        index_key, index_label = "proposition", "Pseudocode"
    elif has_proposition_siblings:
        index_key, index_label = "proposition", "Proposition"
    elif (has_bare_lang_siblings or (has_summary_or_notes and not is_container_index)) and not has_separate_en:
        index_key, index_label = "en", "English"
    else:
        index_key, index_label = "proposition", "Overview"

    def _cands(stemmed: list[str], bare: list[str]) -> list[str]:
        return stemmed + (bare if is_unit_dir else [])

    candidate_specs: list[tuple[str, str, list[str]]] = [
        (
            index_key,
            index_label,
            _cands(
                [_qual(f"{stem}.proposition")],
                [_qual("index"), _qual("pseudocode"), _qual("proposition")],
            ),
        ),
        (
            "lines",
            "Lines",
            _cands(
                [_qual(f"{stem}.lines"), _qual(f"{stem}_lines"), _qual(f"{stem}-lines")],
                [_qual("lines")],
            ),
        ),
        (
            "relations",
            "Relations",
            _cands(
                [_qual(f"{stem}.relations"), _qual(f"{stem}_relations"), _qual(f"{stem}-relations")],
                [_qual("relations")],
            ),
        ),
        (
            "video",
            "Video",
            _cands(
                [_qual(f"{stem}.video"), _qual(f"{stem}_video"), _qual(f"{stem}-video")],
                [_qual("video")],
            ),
        ),
        (
            "code",
            "Code",
            _cands(
                [_qual(f"{stem}.code"), _qual(f"{stem}_code"), _qual(f"{stem}-code")],
                [_qual("code")],
            ),
        ),
        (
            "heath",
            "Heath",
            _cands(
                [_qual(f"{stem}.heath"), _qual(f"{stem}_heath"), _qual(f"{stem}-heath")],
                [_qual("heath")],
            ),
        ),
        # English ALWAYS precedes original-language tracks (including legacy bare-stem Latin in Hoenen)
        (
            "en",
            "English",
            _cands(
                [_qual(f"{stem}.en"), _qual(f"{stem}_en"), _qual(f"{stem}-en")],
                [_qual("en")],
            ),
        ),
        (
            "la",
            "Latin",
            [_qual(stem)] if has_hyphen_or_under_en and stem != "index" else [],
        ),
        (
            "el",
            "Greek",
            _cands(
                [
                    _qual(f"{stem}.el"),
                    _qual(f"{stem}_el"),
                    _qual(f"{stem}-el"),
                    _qual(f"{stem}.grc"),
                    _qual(f"{stem}_grc"),
                    _qual(f"{stem}-grc"),
                ],
                [_qual("el"), _qual("grc")],
            ),
        ),
        (
            "la",
            "Latin",
            _cands(
                [_qual(f"{stem}.la"), _qual(f"{stem}_la"), _qual(f"{stem}-la")],
                [_qual("la")],
            ),
        ),
        (
            "de",
            "German",
            _cands(
                [_qual(f"{stem}.de"), _qual(f"{stem}_de"), _qual(f"{stem}-de")],
                [_qual("de")],
            ),
        ),
        (
            "fr",
            "French",
            _cands(
                [_qual(f"{stem}.fr"), _qual(f"{stem}_fr"), _qual(f"{stem}-fr")],
                [_qual("fr")],
            ),
        ),
        (
            "it",
            "Italian",
            _cands(
                [_qual(f"{stem}.it"), _qual(f"{stem}_it"), _qual(f"{stem}-it")],
                [_qual("it")],
            ),
        ),
        (
            "da",
            "Danish",
            _cands(
                [_qual(f"{stem}.da"), _qual(f"{stem}_da"), _qual(f"{stem}-da")],
                [_qual("da")],
            ),
        ),
        (
            "townsend",
            "Townsend (1902)",
            _cands(
                [_qual(f"{stem}.townsend"), _qual(f"{stem}_townsend"), _qual(f"{stem}-townsend")],
                [_qual("townsend")],
            ),
        ),
        (
            "commentary",
            "Commentary",
            _cands(
                [
                    _qual(f"{stem}.commentary"),
                    _qual(f"{stem}_commentary"),
                    _qual(f"{stem}-commentary"),
                ],
                [_qual("commentary")],
            ),
        ),
        (
            "summary",
            "Summary",
            _cands(
                [_qual(f"{stem}.summary"), _qual(f"{stem}_summary"), _qual(f"{stem}-summary")],
                [_qual("summary")],
            ),
        ),
        (
            "notes",
            "Notes",
            _cands(
                [
                    _qual(f"{stem}.notes"),
                    _qual(f"{stem}_notes"),
                    _qual(f"{stem}-notes"),
                    _qual(f"translation-notes-{stem}"),
                ],
                [_qual("notes")],
            ),
        ),
        (
            "folio",
            "Folio",
            _cands(
                [_qual(f"{stem}.folio"), _qual(f"{stem}_folio"), _qual(f"{stem}-folio")],
                [_qual("folio")],
            ),
        ),
    ]

    tracks: list[dict[str, Any]] = []
    seen_docs: set[str] = set()

    for track_key, default_label, doc_candidates in candidate_specs:
        for cand in doc_candidates:
            if cand in found_docs and cand not in seen_docs:
                seen_docs.add(cand)
                tracks.append(
                    {
                        "key": track_key,
                        "label": default_label,
                        "docname": cand,
                        "active": cand == pagename,
                    }
                )
                break

    # If only 1 track (e.g., just `index` with no companion tracks), do not render a multi-track switcher
    if len(tracks) < 2:
        return []

    # If `index` is in tracks alongside language tracks (like Pacioli cap_04/index + _en/_it/_de/_notes),
    # keep it labeled "Overview" or "Proposition" appropriately.
    return tracks


_CONTAINER_PREFIX_WORDS = (
    "volume ",
    "vol. ",
    "book ",
    "liber ",
    "part ",
    "pars ",
    "tractatus ",
    "caput ",
    "chapter ",
    "ch. ",
    "prologue ",
    "section ",
    "sec. ",
    "teil ",
    "abschnitt ",
)

_CONTAINER_TYPES = {
    "volume",
    "book",
    "liber",
    "part",
    "pars",
    "tractatus",
    "caput",
    "chapter",
    "prologue",
    "section",
}


def _shorten_container_crumb_label(raw_title: str, meta: dict[str, Any] | None = None) -> str:
    """Shorten container headings ('Volume I: Intro...', 'Book I — Triangles') for breadcrumbs."""
    if meta:
        explicit = str(meta.get("breadcrumb_title") or meta.get("nav_title") or "").strip()
        if explicit:
            return explicit.rstrip(".")
    label = (raw_title or "").strip().rstrip(".")
    low = label.lower()
    mtype = str((meta or {}).get("type") or "").strip().lower()
    if mtype in _CONTAINER_TYPES or low.startswith(_CONTAINER_PREFIX_WORDS):
        label = re.split(r"(?:\s*[:\u2014]\s*|\s+\u2013\s+)", label, maxsplit=1)[0].strip()
    return label


def _shorten_book_home_label(book_title: str) -> str:
    """Produce a concise Book Home label for inner-page breadcrumbs."""
    cleaned = (book_title or "").strip().rstrip(".")
    if not cleaned:
        return ""
    if "euclid" in cleaned.lower() and "elements" in cleaned.lower():
        return "Elements"
    short = re.split(r"(?:\s*[:\u2014]\s*|\s+\u2013\s+)", cleaned, maxsplit=1)[0].strip()
    return short


def _shorten_leaf_crumb_label(raw_title: str) -> str:
    """Produce a clean, concise terminal breadcrumb label for a leaf unit or section page."""
    cleaned = re.sub(r"<[^>]+>", "", (raw_title or "")).strip().rstrip(".")
    if not cleaned:
        return ""
    short = re.split(r"(?:\s*[:\u2014]\s*|\s+\u2013\s+)", cleaned, maxsplit=1)[0].strip()
    if len(short) > 48:
        short = short[:45].rsplit(" ", 1)[0] + "…"
    return short


def _load_structure_map_pages(env: Any) -> dict[tuple[str, str], str]:
    """Load and cache ``(edition_slug_or_empty, folio_id) -> printed_page`` from ``resources/*/structure_map.json``."""
    import json as _json
    from pathlib import Path as _Path

    cache_attr = "_photon_structure_map_pages_cache"
    if env is not None:
        cached = getattr(env, cache_attr, None)
        if isinstance(cached, dict):
            return cached

    pages: dict[tuple[str, str], str] = {}
    srcdir = getattr(env, "srcdir", None) if env is not None else None
    if srcdir:
        res_dir = _Path(str(srcdir)).resolve().parent / "resources"
        if res_dir.is_dir():
            for smap_path in sorted(res_dir.glob("*/structure_map.json")):
                ed_slug = smap_path.parent.name.lower()
                try:
                    raw = _json.loads(smap_path.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    continue
                folios_dict = raw.get("folios") if isinstance(raw, dict) else None
                if not isinstance(folios_dict, dict):
                    continue
                for fid, entry in folios_dict.items():
                    if not isinstance(entry, dict):
                        continue
                    pg = str(entry.get("page") or "").strip()
                    if pg:
                        pages[(ed_slug, str(fid).strip())] = pg
                        pages.setdefault(("", str(fid).strip()), pg)

    if env is not None:
        try:
            setattr(env, cache_attr, pages)
        except Exception:
            pass
    return pages


def _build_book_folios(
    env: Any,
    pagename: str,
    *,
    page_meta: dict[str, Any],
    unit_index_meta: dict[str, Any],
    doctree_folios: list[dict[str, str]],
    lead_folio: str,
    lead_page: str,
) -> list[dict[str, str]]:
    """Build ordered, deduplicated source folio link records for the Book Codex bottom navigation bar."""
    from .directives.elements import format_folio_display
    from .folio_links import resolve_folio_url

    raw_entries: list[tuple[str, str, str]] = []
    seen_ids: set[str] = set()

    def _add(fid: str, pg: str = "", explicit_url: str = "") -> None:
        clean_id = (fid or "").strip()
        if not clean_id or clean_id in seen_ids:
            return
        seen_ids.add(clean_id)
        raw_entries.append((clean_id, (pg or "").strip(), (explicit_url or "").strip()))

    # 1. Explicit frontmatter `:folios:` on this page
    own_folios_str = str(page_meta.get("folios") or "").strip()
    if own_folios_str:
        for tok in re.split(r"[,;]+", own_folios_str):
            _add(tok)

    # 2. Any folio_node entries collected from this page's own doctree
    collected = list(doctree_folios)
    if not collected and isinstance(page_meta.get("_collected_folios"), list):
        collected = list(page_meta["_collected_folios"])
    for item in collected:
        _add(
            str(item.get("id") or ""),
            str(item.get("page") or ""),
            str(item.get("url") or ""),
        )

    # 3. Companion tracks (summary/notes) inherit sibling unit `index.rst` `:folios:` when they declare none of their own
    if not raw_entries:
        unit_folios_str = str(unit_index_meta.get("folios") or "").strip()
        if unit_folios_str:
            for tok in re.split(r"[,;]+", unit_folios_str):
                _add(tok)

    # 4. Fallback to singular `:folio:` when neither `:folios:` nor doctree folio nodes were present
    if not raw_entries and lead_folio:
        _add(lead_folio, lead_page)

    if not raw_entries:
        return []

    smap_pages = _load_structure_map_pages(env)
    doc_first_seg = pagename.split("/", 1)[0].lower() if "/" in pagename else ""

    results: list[dict[str, str]] = []
    for fid, pg, explicit_url in raw_entries:
        if ":" in fid:
            ed_pref, bare_fid = fid.rsplit(":", 1)
            ed_key = ed_pref.strip().lower()
            short_fid = bare_fid.strip()
        else:
            ed_key = doc_first_seg
            short_fid = fid
        short_fid = re.sub(r"^(?:folio|fol\.|f\.)\s+", "", short_fid, flags=re.IGNORECASE).strip()

        resolved_pg = (
            pg
            or smap_pages.get((ed_key, short_fid), "")
            or smap_pages.get(("", short_fid), "")
            or (lead_page if fid == lead_folio and len(raw_entries) == 1 else "")
        )
        url = explicit_url or resolve_folio_url(env, pagename, fid) or ""
        _lbl, title_base = format_folio_display(fid, resolved_pg, masthead=False)
        suffix = (
            " PNG"
            if url.lower().endswith(".png")
            else (" JPG" if url.lower().endswith((".jpg", ".jpeg")) else "")
        )
        results.append(
            {
                "id": fid,
                "label": short_fid or fid,
                "page": resolved_pg,
                "url": url,
                "title": title_base + suffix,
            }
        )
    return results


def resolve_book_context(
    env: Any,
    pagename: str,
    doctree: nodes.document | None = None,
) -> dict[str, Any]:
    """Resolve book subtree inheritance and companion tracks for `pagename`."""
    master_doc = getattr(getattr(env, "config", None), "master_doc", "index")
    parts = pagename.split("/")

    # Build ordered list of ancestor index docnames from root to current directory
    ancestor_docnames: list[str] = [master_doc]
    for i in range(1, len(parts)):
        prefix = "/".join(parts[:i])
        for cand in (f"{prefix}/index", prefix):
            if cand not in ancestor_docnames:
                ancestor_docnames.append(cand)
    if pagename not in ancestor_docnames:
        ancestor_docnames.append(pagename)

    book_root: str | None = None
    book_meta: dict[str, Any] = {}
    is_book_page = False

    for anc in ancestor_docnames:
        meta = _get_doc_metadata(env, anc)
        if meta.get("layout") == "book" or "book_title" in meta:
            is_book_page = True
            if book_root is None:
                book_root = anc
            # Preserve outermost book-level configuration (never let sub-books override book_title)
            for k in ("book_title", "book_subtitle", "book_theme", "author"):
                if meta.get(k):
                    book_meta.setdefault(k, meta[k])
            if meta.get("title"):
                book_meta["title"] = meta["title"]

    if not is_book_page:
        return {"is_book_page": False}

    # If the page itself declared :layout: book without an ancestor book_root having book_title,
    # check master_doc or parent index for book title/author fallback
    if book_root == pagename and len(parts) > 1:
        parent_idx = f"{'/'.join(parts[:-1])}/index"
        parent_meta = _get_doc_metadata(env, parent_idx)
        root_meta = _get_doc_metadata(env, master_doc)
        if parent_meta.get("book_title") or parent_meta.get("layout") == "book":
            book_root = parent_idx
            for k, v in parent_meta.items():
                book_meta.setdefault(k, v)
        elif root_meta.get("title") or root_meta.get("book_title"):
            book_root = master_doc
            for k, v in root_meta.items():
                book_meta.setdefault(k, v)

    if not book_root:
        book_root = master_doc

    root_doc_meta = _get_doc_metadata(env, book_root)
    book_title = (
        book_meta.get("book_title")
        or root_doc_meta.get("book_title")
        or root_doc_meta.get("title")
        or _get_doc_title(env, book_root, root_doc_meta)
    )
    book_subtitle = (
        book_meta.get("book_subtitle")
        or root_doc_meta.get("book_subtitle")
        or root_doc_meta.get("author")
        or book_meta.get("author")
        or ""
    )
    book_theme = book_meta.get("book_theme") or root_doc_meta.get("book_theme") or "classical-serif"

    # Page-specific metadata (with fallback to unit index.rst in the same directory)
    page_meta = _get_doc_metadata(env, pagename)
    doc_dir = os.path.dirname(pagename)
    unit_index_meta: dict[str, Any] = {}
    if doc_dir and os.path.basename(pagename) != "index":
        unit_index_meta = _get_doc_metadata(env, f"{doc_dir}/index")

    folio = str(page_meta.get("folio") or unit_index_meta.get("folio") or "").strip()
    page_num = str(page_meta.get("page") or unit_index_meta.get("page") or "").strip()

    # Collect ALL folio_node elements on Book Codex pages and move them to the bottom nav bar
    doctree_folios: list[dict[str, str]] = []
    if doctree is not None and nodes is not None and hasattr(doctree, "findall"):
        for el in doctree.findall(nodes.Element):
            if el.__class__.__name__ == "folio_node":
                el_fid = str(el.get("folio_id") or "").strip()
                el_pg = str(el.get("page") or "").strip()
                el_url = str(el.get("url") or "").strip()
                if el_fid:
                    doctree_folios.append({"id": el_fid, "page": el_pg, "url": el_url})
                    if not folio:
                        folio = el_fid
                        if not page_num and el_pg:
                            page_num = el_pg
                    if folio and el_fid == folio:
                        el["in_masthead"] = True
                el["in_footer"] = True

    if not folio:
        folios_meta_raw = str(page_meta.get("folios") or unit_index_meta.get("folios") or "").strip()
        if folios_meta_raw:
            first_tok = re.split(r"[,;]+", folios_meta_raw, maxsplit=1)[0].strip()
            if first_tok:
                folio = first_tok

    canonical_id = str(
        page_meta.get("canonical_id") or unit_index_meta.get("canonical_id") or ""
    ).strip()
    original_id = str(
        page_meta.get("original_id") or unit_index_meta.get("original_id") or ""
    ).strip()
    book_num = str(page_meta.get("book") or unit_index_meta.get("book") or "").strip()
    volume = str(page_meta.get("volume") or unit_index_meta.get("volume") or "").strip()

    tracks = detect_companion_tracks(env, pagename)

    # Build hierarchical breadcrumbs between book_root and the current unit
    found_docs: set[str] = set(getattr(env, "found_docs", set()))
    unit_doc = pagename
    if (
        doc_dir
        and os.path.basename(pagename) != "index"
        and _extract_unit_stem(os.path.basename(pagename), doc_dir) == os.path.basename(doc_dir)
    ):
        cand_unit_idx = f"{doc_dir}/index"
        if (
            _is_auxiliary_track_doc(env, pagename)
            or any(tr.get("docname") == cand_unit_idx for tr in tracks)
        ) and (not found_docs or cand_unit_idx in found_docs):
            unit_doc = cand_unit_idx

    crumb_docnames: list[str] = []
    seen_crumb_dirs: set[str] = set()
    after_root = False
    for anc in ancestor_docnames:
        if anc == book_root:
            after_root = True
            continue
        if not after_root:
            continue
        if anc == unit_doc or anc == pagename:
            break
        exists = (
            (anc in found_docs)
            if found_docs
            else (bool(_get_doc_metadata(env, anc)) or anc in getattr(env, "titles", {}))
        )
        if not exists:
            continue
        anc_dir = os.path.dirname(anc) if os.path.basename(anc) == "index" else anc
        if anc_dir in seen_crumb_dirs:
            continue
        seen_crumb_dirs.add(anc_dir)
        crumb_docnames.append(anc)

    book_breadcrumbs: list[dict[str, str]] = []
    prev_crumb_label = ""
    for anc in crumb_docnames:
        anc_meta = _get_doc_metadata(env, anc)
        raw_label = _shorten_container_crumb_label(
            _get_doc_title(env, anc, anc_meta), anc_meta
        )
        if prev_crumb_label and raw_label.lower().startswith(prev_crumb_label.lower()):
            trimmed = re.sub(
                r"^[.:\-\u2013\u2014\s]+", "", raw_label[len(prev_crumb_label) :]
            ).strip()
            if trimmed:
                raw_label = trimmed
        prev_crumb_label = raw_label
        book_breadcrumbs.append({"docname": anc, "title": raw_label})

    if doctree is not None and nodes is not None and hasattr(doctree, "findall"):
        for node in list(doctree.findall(nodes.container)):
            if "track-nav" in node.get("classes", []) and node.parent is not None:
                node.parent.remove(node)

    from .folio_links import resolve_folio_url

    book_folios = _build_book_folios(
        env,
        pagename,
        page_meta=page_meta,
        unit_index_meta=unit_index_meta,
        doctree_folios=doctree_folios,
        lead_folio=folio,
        lead_page=page_num,
    )
    folio_url = (
        (book_folios[0]["url"] if book_folios and book_folios[0]["id"] == folio else "")
        or (resolve_folio_url(env, pagename, folio) if folio else None)
    )
    book_short_title = (
        str(root_doc_meta.get("breadcrumb_title") or root_doc_meta.get("nav_title") or "").strip()
        or _shorten_book_home_label(str(book_title or ""))
    )

    book_dir = os.path.dirname(book_root)
    outline_doc = f"{book_dir}/outline" if book_dir else "outline"
    outline_data_js = f"{book_dir}/outline-data.js" if book_dir else "outline-data.js"

    page_subtitle = str(page_meta.get("subtitle") or "").strip()

    return {
        "is_book_page": True,
        "book_root": book_root,
        "book_title": book_title,
        "book_short_title": book_short_title,
        "book_subtitle": book_subtitle,
        "page_subtitle": page_subtitle,
        "book_theme": book_theme,
        "book_outline_doc": outline_doc,
        "book_outline_data_js": outline_data_js,
        "folio": folio,
        "folio_url": folio_url or "",
        "book_folios": book_folios,
        "page": page_num,
        "canonical_id": canonical_id,
        "original_id": original_id,
        "book": book_num,
        "volume": volume,
        "book_tracks": tracks,
        "book_breadcrumbs": book_breadcrumbs,
    }


def _render_mathml_fallback(latex_str: str, inline: bool = True) -> str:
    """Prerender LaTeX math as self-contained SVG, with fixed MathML/HTML fallback."""
    cleaned = (latex_str or "").strip()
    if not cleaned:
        return ""

    from .math_svg import render_math_to_svg

    svg_math = render_math_to_svg(cleaned, inline=inline)
    if svg_math:
        return svg_math

    try:
        from docutils.utils.math.latex2mathml import tex2mathml

        return tex2mathml(cleaned, as_block=not inline)
    except (ValueError, SyntaxError, NotImplementedError, TypeError, KeyError, ImportError):
        import html as _html

        # Clean fallback if both SVG and tex2mathml encounter an unsupported macro
        fallback = (
            cleaned.replace(r"\times", "×")
            .replace(r"\dots", "…")
            .replace(r"\pi", "π")
            .replace(r"\alpha", "α")
            .replace(r"\beta", "β")
            .replace(r"\gamma", "γ")
            .replace(r"\propto", "∝")
            .replace(r"\leftrightarrow", "↔")
            .replace(r"\to", "→")
            .replace(r"\neq", "≠")
            .replace(r"^\circ", "°")
            .replace(r"\quad", " ")
        )
        fallback = re.sub(r"\\text\{([^}]*)\}", r"\1", fallback)
        tag = "span" if inline else "div"
        return f'<{tag} class="math-fallback"><em>{_html.escape(fallback)}</em></{tag}>'


def filter_epub_book_sources(app: Any, docname: str, source: list[str]) -> None:
    """Clean up non-book editorial references in source RST when building an EPUB."""
    if getattr(getattr(app, "builder", None), "name", "") != "epub" or not source:
        return

    text = source[0]

    # Strip excluded project/editorial pages from the book index toctree and body,
    # and unhide toctrees so Epub3Builder populates nav.xhtml and toc.ncx.
    if docname == "index" or docname.endswith("/index"):
        text = re.sub(
            r"^\* :ref:`[^`]*<(?:agent-chronicle|scan-inventory)>`\s*$\n?",
            "",
            text,
            flags=re.MULTILINE,
        )
        text = re.sub(r"^[ \t]+(?:agent-chronicle|scan-inventory)\s*$\n?", "", text, flags=re.MULTILINE)
        text = re.sub(r"^[ \t]+:hidden:\s*$\n?", "", text, flags=re.MULTILINE)
        text = text.replace(
            "Apparatus & Editorial Documentation\n-----------------------------------",
            "Critical Apparatus\n------------------",
        )
        text = text.replace(":caption: Apparatus & Editorial", ":caption: Critical Apparatus")

    # Strip benchmark 3.1 draft notes from translation notes
    if "translation-notes-" in docname:
        text = re.sub(
            r"\.\. note::\n+\s+For reference and comparative benchmarking[^\n]*\n+",
            "",
            text,
        )

    # Fix empty bold marker and trailing transitions in apparatus files
    text = text.replace("* **** (", "* **op.** (")
    text = re.sub(r"\n+----+\s*$", "\n", text)

    source[0] = text


_LEADING_BRACKET_TAG_RE = re.compile(r"^\[([^\[\]]{1,34})\]$")
_NON_LOCUS_BRACKET_RE = re.compile(
    r"^(?:in the margin|marginalis|sic\b|note\b|ed\.|fig\.|tab\.|plate\b|p\.|pp\.)",
    re.IGNORECASE,
)
_BEKKER_ID_RE = re.compile(r"^bekker-(?:el-)?(\d+[ab]\d*)(?:-.*)?$", re.IGNORECASE)
_STEPHANUS_ID_RE = re.compile(
    r"^stephanus-(?:el-)?(?:[a-z0-9-]+-)?(\d+[a-e](?:\d+)?)$", re.IGNORECASE
)
_INLINE_BEKKER_RE = re.compile(r"\[(\d{3,4}[ab])\]")
_EXCLUDED_LOCUS_ANCESTORS = ("table", "footnote", "admonition", "list_item", "entry")


def _parse_classical_sort_key(code: str) -> tuple[int, str, int]:
    """Return numeric sort key ``(page, col_or_sec, line)`` for Bekker/Stephanus codes."""
    m = re.match(r"^(\d+)([a-z])(\d*)$", code.lower())
    if not m:
        return (0, code.lower(), 0)
    return (int(m.group(1)), m.group(2), int(m.group(3)) if m.group(3) else 0)


def _format_classical_locus_group(
    entries: list[tuple[str, str]],
    kind: str,
) -> tuple[str, str, str]:
    """Collapse a paragraph's Bekker/Stephanus target list into ``(display, primary_id, tooltip)``."""
    # Sort numerically in canonical pagination order and deduplicate by code
    dedup: dict[str, str] = {}
    for code, tid in sorted(entries, key=lambda pair: _parse_classical_sort_key(pair[0])):
        dedup.setdefault(code.lower(), tid)

    codes = list(dedup.keys())
    label_prefix = "Bekker" if kind == "bekker" else "Stephanus"

    if len(codes) == 1:
        c = codes[0]
        return c, dedup[c], f"{label_prefix} {c}"

    # Group by (page, col/sec)
    parsed = [(c, _parse_classical_sort_key(c)) for c in codes]
    col_keys = {(p, col) for _, (p, col, _) in parsed}

    if len(col_keys) == 1:
        page_num, col_let = next(iter(col_keys))
        bare = f"{page_num}{col_let}"
        specific = [c for c in codes if c != bare]
        if len(specific) == 1:
            # Bare column + single line anchor (e.g., 76a + 76a31 -> 76a31)
            c = specific[0]
            return c, dedup[c], f"{label_prefix} {c}"
        if bare in dedup:
            # Bare column + multiple line anchors (e.g., 76b + 76b9..76b41 -> 76b)
            return bare, dedup[bare], f"{label_prefix} {bare} ({', '.join(specific)})"
        # Multiple line anchors in same column -> 76b9–41
        first_c, last_c = codes[0], codes[-1]
        last_line = _parse_classical_sort_key(last_c)[2]
        disp = f"{first_c}\u2013{last_line}" if last_line else f"{first_c}\u2013{last_c}"
        return disp, dedup[first_c], f"{label_prefix} {', '.join(codes)}"

    # Multiple columns / Stephanus sections (e.g., 509e + 510a -> 509e–510a; 510c + 510d -> 510c–d)
    first_c, last_c = codes[0], codes[-1]
    p1, _col1, _l1 = _parse_classical_sort_key(first_c)
    p2, col2, l2 = _parse_classical_sort_key(last_c)
    if p1 == p2 and not l2:
        disp = f"{first_c}\u2013{col2}"
    else:
        disp = f"{first_c}\u2013{last_c}"
    return disp, dedup[first_c], f"{label_prefix} {', '.join(codes)}"


def _has_excluded_locus_ancestor(node: Any) -> bool:
    cur = getattr(node, "parent", None)
    while cur is not None:
        if getattr(cur, "tagname", "") in _EXCLUDED_LOCUS_ANCESTORS:
            return True
        cur = getattr(cur, "parent", None)
    return False


def _collect_paragraph_target_ids(para: Any) -> list[str]:
    """Collect IDs attached directly to ``para`` plus any immediately preceding empty target siblings."""
    ids: list[str] = []
    parent = getattr(para, "parent", None)
    if parent is not None:
        try:
            idx = parent.index(para)
        except ValueError:
            idx = -1
        look = idx - 1
        preceding: list[str] = []
        while look >= 0:
            sib = parent[look]
            if isinstance(sib, nodes.target) and not sib.children and sib.get("ids"):
                preceding = list(sib["ids"]) + preceding
                look -= 1
            else:
                break
        ids.extend(preceding)
    # Docutils prepends successive `.. _label:` targets to para["ids"]; reverse restores source order
    p_ids = list(para.get("ids", []))
    for tid in reversed(p_ids):
        if tid not in ids:
            ids.append(tid)
    return ids


def promote_book_margin_loci(
    doctree: Any,
    doc_meta: dict[str, Any] | None = None,
) -> dict[str, bool]:
    """Promote canonical paragraph tags and Bekker/Stephanus anchors into right-margin ``locus_node`` nodes.

    Returns ``{"has_margin_rail": bool, "has_margin_notes": bool}`` reflecting all right-margin
    apparatus items present in ``doctree`` (canonical loci, marginal justifications, and marginalia).
    """
    if nodes is None or doctree is None or not hasattr(doctree, "findall"):
        return {"has_margin_rail": False, "has_margin_notes": False}

    from .roles.geometry import _locus_slug, locus_node

    used_ids: set[str] = set()
    for el in doctree.findall(nodes.Element):
        for eid in el.get("ids", []):
            used_ids.add(str(eid))

    def _alloc_id(base: str) -> str:
        cand = base
        suffix = 2
        while cand in used_ids:
            cand = f"{base}-{suffix}"
            suffix += 1
        used_ids.add(cand)
        return cand

    meta = doc_meta or {}
    folio_hint = f"{meta.get('folio', '')} {meta.get('folios', '')}".lower()
    is_bekker_doc = "bekker" in folio_hint

    for para in list(doctree.findall(nodes.paragraph)):
        if _has_excluded_locus_ancestor(para):
            continue
        if not isinstance(para.parent, (nodes.section, nodes.document, nodes.container)):
            continue
        if not para.children:
            continue

        # 0. Normalize explicit leading `:locus:` role
        first_child = para.children[0]
        if isinstance(first_child, locus_node):
            if "has-margin-locus" not in para["classes"]:
                para["classes"].append("has-margin-locus")
            p_ids = list(para.get("ids", []))
            if p_ids:
                if not first_child.get("anchor_id") or first_child.get("anchor_id") == _locus_slug(
                    str(first_child.get("display") or "")
                ):
                    first_child["anchor_id"] = p_ids[0]
                first_child["own_id"] = first_child.get("anchor_id") not in p_ids
            elif first_child.get("anchor_id"):
                aid = _alloc_id(str(first_child["anchor_id"]))
                para["ids"].append(aid)
                first_child["anchor_id"] = aid
                first_child["own_id"] = False
            continue

        # Skip paragraphs that already have a locus_node inside
        if any(isinstance(c, locus_node) for c in para.children):
            continue

        # 1. Auto-promote leading `**[tag]**` (Engelbart Purple Numbers, Aquinas Summa/Commentary)
        if isinstance(first_child, nodes.strong) and len(para.children) >= 2:
            raw_strong = first_child.astext().strip()
            m_tag = _LEADING_BRACKET_TAG_RE.match(raw_strong)
            if m_tag:
                inner = m_tag.group(1).strip()
                has_body = any(c.astext().strip() for c in para.children[1:])
                if (
                    inner
                    and has_body
                    and "\u00b7" not in inner
                    and not _NON_LOCUS_BRACKET_RE.match(inner)
                ):
                    all_tids = _collect_paragraph_target_ids(para)
                    if all_tids:
                        anchor_id = all_tids[0]
                    else:
                        anchor_id = _alloc_id(_locus_slug(inner))
                        para["ids"].append(anchor_id)
                    lnode = locus_node("", inner)
                    lnode["display"] = inner
                    lnode["anchor_id"] = anchor_id
                    lnode["own_id"] = False
                    lnode["title"] = f"Canonical locus: {inner}"
                    para.replace(first_child, lnode)
                    # Trim single leading space on immediately following Text node
                    if len(para.children) > 1 and isinstance(para.children[1], nodes.Text):
                        nxt_txt = str(para.children[1])
                        if nxt_txt.startswith(" "):
                            para.replace(para.children[1], nodes.Text(nxt_txt[1:]))
                    if "has-margin-locus" not in para["classes"]:
                        para["classes"].append("has-margin-locus")
                    continue

        # 2. Auto-promote Aristotle `.. _bekker-...:` and Plato `.. _stephanus-...:` paragraph anchors
        target_ids = _collect_paragraph_target_ids(para)
        if target_ids:
            bekker_hits: list[tuple[str, str]] = []
            stephanus_hits: list[tuple[str, str]] = []
            for tid in target_ids:
                mb = _BEKKER_ID_RE.match(tid)
                if mb:
                    bekker_hits.append((mb.group(1), tid))
                    is_bekker_doc = True
                    continue
                ms = _STEPHANUS_ID_RE.match(tid)
                if ms:
                    stephanus_hits.append((ms.group(1), tid))

            if bekker_hits or stephanus_hits:
                if bekker_hits:
                    disp, primary_id, tooltip = _format_classical_locus_group(bekker_hits, "bekker")
                else:
                    disp, primary_id, tooltip = _format_classical_locus_group(
                        stephanus_hits, "stephanus"
                    )
                lnode = locus_node("", disp)
                lnode["display"] = disp
                lnode["anchor_id"] = primary_id
                lnode["own_id"] = False
                lnode["title"] = tooltip
                para.insert(0, lnode)
                if "has-margin-locus" not in para["classes"]:
                    para["classes"].append("has-margin-locus")

    # 3. Promote inline Bekker column markers like `[1016b]` in Aristotle Greek tracks
    if is_bekker_doc:
        for para in list(doctree.findall(nodes.paragraph)):
            if _has_excluded_locus_ancestor(para):
                continue
            if not isinstance(para.parent, (nodes.section, nodes.document, nodes.container)):
                continue
            for tnode in list(para.children):
                if not isinstance(tnode, nodes.Text):
                    continue
                raw_s = str(tnode)
                if "[" not in raw_s or not _INLINE_BEKKER_RE.search(raw_s):
                    continue
                rebuilt: list[Any] = []
                pos = 0
                for m in _INLINE_BEKKER_RE.finditer(raw_s):
                    before = raw_s[pos : m.start()]
                    if before:
                        rebuilt.append(nodes.Text(before))
                    code = m.group(1).lower()
                    aid = _alloc_id(f"bekker-inline-{code}")
                    lnode = locus_node("", code)
                    lnode["display"] = code
                    lnode["anchor_id"] = aid
                    lnode["own_id"] = True
                    lnode["inline_anchor"] = True
                    lnode["title"] = f"Bekker {code}"
                    rebuilt.append(lnode)
                    pos = m.end()
                    # Avoid double spaces left behind after stripping `[1016b]`
                    if before.endswith(" ") and pos < len(raw_s) and raw_s[pos] == " ":
                        pos += 1
                if pos < len(raw_s):
                    rebuilt.append(nodes.Text(raw_s[pos:]))
                if rebuilt:
                    para.replace(tnode, rebuilt)

    return detect_margin_rail_flags(doctree)


def detect_margin_rail_flags(doctree: Any) -> dict[str, bool]:
    """Inspect a resolved doctree and return ``has_margin_rail`` / ``has_margin_notes`` flags."""
    has_rail = False
    has_notes = False
    if nodes is None or doctree is None or not hasattr(doctree, "findall"):
        return {"has_margin_rail": False, "has_margin_notes": False}

    for el in doctree.findall(nodes.Element):
        cls_name = el.__class__.__name__
        if cls_name in ("margin_note_node", "margin_block_node"):
            has_rail = True
            has_notes = True
        elif cls_name == "locus_node" or (
            cls_name in ("assertion_node", "subclause_node")
            and el.get("justification_display")
        ):
            has_rail = True
        elif cls_name == "just_ref_node":
            disp = str(el.get("display") or el.astext()).strip()
            if disp.startswith("[") and disp.endswith("]") and not _has_excluded_locus_ancestor(el):
                has_rail = True
    return {"has_margin_rail": has_rail, "has_margin_notes": has_notes}


def _wrap_content_tables(doctree: Any) -> None:
    """Wrap Docutils content tables in a centered, responsive `.table-wrap` container."""
    if nodes is None or doctree is None or not hasattr(doctree, "findall"):
        return
    skip_classes = {"autosummary", "field-list", "footnote", "citation"}
    for tbl in list(doctree.findall(nodes.table)):
        tbl_classes = set(tbl.get("classes") or [])
        if tbl_classes & skip_classes:
            continue
        parent = tbl.parent
        if parent is None:
            continue
        if "table-wrap" in (parent.get("classes") or []):
            continue
        # Never wrap nested tables inside another table
        anc = parent
        nested_in_table = False
        while anc is not None:
            if isinstance(anc, nodes.table):
                nested_in_table = True
                break
            anc = anc.parent
        if nested_in_table:
            continue

        tgroups = list(tbl.findall(nodes.tgroup))
        cols = int(tgroups[0].get("cols", 0)) if tgroups else 0
        wrap_classes = ["table-wrap"]
        top_level_parent = isinstance(parent, (nodes.section, nodes.document))
        if top_level_parent and (cols >= 6 or "wide-table" in tbl_classes):
            wrap_classes.append("table-wrap--wide")

        wrapper = nodes.container(classes=wrap_classes)
        parent.replace(tbl, wrapper)
        wrapper.append(tbl)


def resolve_book_doctree(app: Any, doctree: Any, fromdocname: str) -> None:
    """Consolidate footnote targets, promote right-margin loci, and apply EPUB 3 doctree transforms."""
    if nodes is None or doctree is None:
        return

    # 1. Consolidate standalone target nodes immediately preceding footnote nodes
    # so Docutils groups all chapter footnotes into a single <aside class="footnote-list">
    for fn_node in list(doctree.findall(nodes.footnote)):
        parent = fn_node.parent
        if parent is None:
            continue
        idx = parent.index(fn_node)
        if idx > 0:
            prev = parent[idx - 1]
            if isinstance(prev, nodes.target) and not prev.children and prev.get("ids"):
                for tid in prev["ids"]:
                    if tid not in fn_node["ids"]:
                        fn_node["ids"].append(tid)
                parent.remove(prev)

    # Collect all folio_node elements for the bottom navigation bar and suppress inline visual pills
    env = getattr(app, "env", None)
    doc_meta: dict[str, Any] = {}
    if env is not None and hasattr(doctree, "findall"):
        doc_meta = env.metadata.setdefault(fromdocname, {}) if hasattr(env, "metadata") else {}
        fm_folio = str(doc_meta.get("folio") or "").strip()
        collected_folios: list[dict[str, str]] = []
        seen_fids: set[str] = set()
        for el in doctree.findall(nodes.Element):
            if el.__class__.__name__ == "folio_node":
                el_fid = str(el.get("folio_id") or "").strip()
                el_pg = str(el.get("page") or "").strip()
                el_url = str(el.get("url") or "").strip()
                if el_fid and el_fid not in seen_fids:
                    seen_fids.add(el_fid)
                    collected_folios.append({"id": el_fid, "page": el_pg, "url": el_url})
                    if not fm_folio:
                        fm_folio = el_fid
                        doc_meta["folio"] = el_fid
                        if el_pg and not doc_meta.get("page"):
                            doc_meta["page"] = el_pg
                if fm_folio and el_fid == fm_folio:
                    el["in_masthead"] = True
                el["in_footer"] = True
        if collected_folios:
            doc_meta["_collected_folios"] = collected_folios

        # Promote canonical paragraph tags (`**[1a1]**`, Bekker/Stephanus anchors) on `:layout: book` pages
        book_ctx_check = resolve_book_context(env, fromdocname)
        if book_ctx_check.get("is_book_page"):
            rail_flags = promote_book_margin_loci(doctree, doc_meta=doc_meta)
            doc_meta["_has_margin_rail"] = rail_flags["has_margin_rail"]
            doc_meta["_has_margin_notes"] = rail_flags["has_margin_notes"]

    if getattr(getattr(app, "builder", None), "name", "") != "epub":
        _wrap_content_tables(doctree)
        return

    # 2. Rewrite relative .html concordance back-links to .xhtml and mark internal=True
    for ref_node in list(doctree.findall(nodes.reference)):
        refuri = ref_node.get("refuri", "")
        if refuri and not refuri.startswith(("http://", "https://", "mailto:", "ftp://", "data:")):
            if ".html" in refuri:
                ref_node["refuri"] = re.sub(r"\.html(?=#|$)", ".xhtml", refuri)
            ref_node["internal"] = True

    # 3. Convert inline and display math nodes to prerendered SVG (with fixed MathML fallback)
    if hasattr(nodes, "math"):
        for math_node in list(doctree.findall(nodes.math)):
            if math_node.parent is not None:
                rendered = _render_mathml_fallback(math_node.astext(), inline=True)
                raw_node = nodes.raw("", rendered, format="html")
                math_node.parent.replace(math_node, raw_node)

    if hasattr(nodes, "math_block"):
        import html as _html

        for mb_node in list(doctree.findall(nodes.math_block)):
            if mb_node.parent is not None:
                rendered = _render_mathml_fallback(mb_node.astext(), inline=False)
                block_ids = [str(bid) for bid in mb_node.get("ids", []) if bid]
                id_attr = f' id="{_html.escape(block_ids[0], quote=True)}"' if block_ids else ""
                extra_anchors = "".join(
                    f'<span id="{_html.escape(bid, quote=True)}"></span>'
                    for bid in block_ids[1:]
                )
                raw_node = nodes.raw(
                    "",
                    f'<div class="math-block"{id_attr}>{extra_anchors}{rendered}</div>\n',
                    format="html",
                )
                mb_node.parent.replace(mb_node, raw_node)


def resolve_epub_missing_reference(app: Any, env: Any, node: Any, contnode: Any) -> Any | None:
    """Gracefully degrade excluded website references (e.g. ``about-*``) to plain text in EPUB builds."""
    if getattr(getattr(app, "builder", None), "name", "") == "epub":
        return contnode
    return None


def _build_epub_tracks_bar_html(
    app: Any,
    pagename: str,
    book_ctx: dict[str, Any],
) -> str:
    """Build an in-page Track & Apparatus navigation bar for EPUB 3 pages."""
    import html as _html

    builder = getattr(app, "builder", None)
    if builder is None or not hasattr(builder, "get_relative_uri"):
        return ""

    env = getattr(app, "env", None)
    found_docs: set[str] = set(getattr(env, "found_docs", set())) if env else set()
    book_root = book_ctx.get("book_root") or getattr(app.config, "master_doc", "index")

    if pagename == book_root:
        return ""

    tracks = book_ctx.get("book_tracks", [])
    parts_html: list[str] = []

    if tracks:
        track_items: list[str] = []
        for tr in tracks:
            label = _html.escape(str(tr["label"]))
            if tr.get("active"):
                track_items.append(
                    f'<strong class="book-track-item is-active" aria-current="page">{label}</strong>'
                )
            else:
                rel_uri = _html.escape(builder.get_relative_uri(pagename, tr["docname"]), quote=True)
                track_items.append(f'<a class="book-track-item" href="{rel_uri}">{label}</a>')
        parts_html.append(' <span class="book-track-sep">·</span> '.join(track_items))

    # Add Contents & Apparatus quick links (English default, metadata-overridable e.g. for Hoenen)
    book_prefix = os.path.dirname(book_root)
    def _qual_book(name: str) -> str:
        return f"{book_prefix}/{name}" if book_prefix else name

    root_meta = getattr(env, "metadata", {}).get(book_root, {}) if env else {}
    page_meta = getattr(env, "metadata", {}).get(pagename, {}) if env else {}
    toc_label = _html.escape(str(page_meta.get("toc_label") or root_meta.get("toc_label") or "Contents"))
    persons_label = _html.escape(str(page_meta.get("persons_label") or root_meta.get("persons_label") or "People"))
    bib_label = _html.escape(str(page_meta.get("bibliography_label") or root_meta.get("bibliography_label") or "Bibliography"))
    glossary_label = _html.escape(str(page_meta.get("glossary_label") or root_meta.get("glossary_label") or "Glossary"))

    util_links: list[str] = []
    if book_root in found_docs and pagename != book_root:
        toc_uri = _html.escape(builder.get_relative_uri(pagename, book_root), quote=True)
        util_links.append(f'<a class="book-track-item book-util-link" href="{toc_uri}">{toc_label}</a>')

    for app_doc, app_label in (
        ("bibliography", bib_label),
        (("people/index", "persons"), persons_label),
        ("glossary", glossary_label),
    ):
        cands = app_doc if isinstance(app_doc, tuple) else (app_doc,)
        cand = None
        for doc_opt in cands:
            q_opt = _qual_book(doc_opt)
            if q_opt in found_docs:
                cand = q_opt
                break
            if doc_opt in found_docs:
                cand = doc_opt
                break
        if cand:
            if pagename == cand:
                util_links.append(
                    f'<strong class="book-track-item is-active" aria-current="page">{app_label}</strong>'
                )
            else:
                app_uri = _html.escape(builder.get_relative_uri(pagename, cand), quote=True)
                util_links.append(f'<a class="book-track-item book-util-link" href="{app_uri}">{app_label}</a>')

    if util_links:
        parts_html.append(' <span class="book-track-sep">·</span> '.join(util_links))

    if not parts_html:
        return ""

    inner = ' <span class="book-track-divider">|</span> '.join(parts_html)
    return f'<nav class="book-tracks-nav epub-tracks-nav" aria-label="Edition Tracks">{inner}</nav>\n'


_NAMED_ENTITY_RE = re.compile(r"&(?!amp;|lt;|gt;|quot;|apos;)([A-Za-z][A-Za-z0-9]+);")
_BARE_AMP_RE = re.compile(r"&(?!amp;|lt;|gt;|quot;|apos;|#[0-9]+;|#x[0-9a-fA-F]+;)")
_BARE_LT_RE = re.compile(r"<(?=\s|\d|=)")
_VOID_TAG_RE = re.compile(
    r"<(source|img|br|hr|meta|link|input|wbr)\b([^>]*?)(?<!/)>",
    flags=re.IGNORECASE,
)
_CDATA_RE = re.compile(r"(<!\[CDATA\[.*?\]\]>)", flags=re.DOTALL)


def _sanitize_epub_xhtml(html_str: str) -> str:
    """Convert HTML5 entities, bare ampersands, bare less-than signs, and unclosed void tags for strict XHTML."""
    import html.entities

    def _repl_entity(m: re.Match[str]) -> str:
        val = html.entities.html5.get(f"{m.group(1)};")
        if val is None:
            return m.group(0)
        return val.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    def _clean_segment(seg: str) -> str:
        out = _NAMED_ENTITY_RE.sub(_repl_entity, seg)
        out = _BARE_AMP_RE.sub("&amp;", out)
        out = _BARE_LT_RE.sub("&lt;", out)
        return _VOID_TAG_RE.sub(r"<\1\2 />", out)

    parts = _CDATA_RE.split(html_str)
    return "".join(
        p if p.startswith("<![CDATA[") else _clean_segment(p) for p in parts
    )


def _build_epub_breadcrumbs_html(
    app: Any,
    pagename: str,
    book_ctx: dict[str, Any],
) -> str:
    """Build top-of-chapter breadcrumb navigation for EPUB 3 pages."""
    import html as _html

    builder = getattr(app, "builder", None)
    if builder is None or not hasattr(builder, "get_relative_uri"):
        return ""
    book_root = book_ctx.get("book_root") or getattr(getattr(app, "config", None), "master_doc", "index")
    if pagename == book_root:
        return ""

    crumbs = list(book_ctx.get("page_breadcrumbs") or book_ctx.get("book_breadcrumbs") or [])
    if not crumbs:
        return ""

    parts: list[str] = []
    for c in crumbs:
        title = _html.escape(str(c.get("title") or "").strip())
        docname = c.get("docname")
        if not title:
            continue
        if c.get("is_current") or not docname or docname == pagename:
            parts.append(f'<span class="epub-crumb is-current">{title}</span>')
        else:
            href = _html.escape(builder.get_relative_uri(pagename, docname), quote=True)
            parts.append(f'<a class="epub-crumb" href="{href}">{title}</a>')
    if not parts:
        return ""
    inner = ' <span class="epub-crumb-sep" aria-hidden="true">›</span> '.join(parts)
    return f'<nav class="epub-breadcrumbs" aria-label="Breadcrumb">{inner}</nav>\n'


def _build_epub_chapter_nav_html(
    app: Any,
    pagename: str,
    book_ctx: dict[str, Any],
    *,
    position: str = "bottom",
) -> str:
    """Build previous / contents / next sequential navigation bar for EPUB 3 pages."""
    import html as _html

    builder = getattr(app, "builder", None)
    if builder is None or not hasattr(builder, "get_relative_uri"):
        return ""
    env = getattr(app, "env", None)
    found_docs: set[str] = set(getattr(env, "found_docs", set())) if env else set()
    book_root = book_ctx.get("book_root") or getattr(getattr(app, "config", None), "master_doc", "index")

    def _resolve_rel(item: Any) -> tuple[str, str] | None:
        if not isinstance(item, dict):
            return None
        raw_title = str(item.get("title") or "").strip()
        plain_title = _html.unescape(re.sub(r"<[^>]+>", "", raw_title)).strip()
        title = _html.escape(plain_title, quote=True)
        if not title:
            return None
        if item.get("link"):
            return (_html.escape(str(item["link"]), quote=True), title)
        if item.get("docname"):
            return (_html.escape(builder.get_relative_uri(pagename, str(item["docname"])), quote=True), title)
        return None

    prev_pair = _resolve_rel(book_ctx.get("prev") or book_ctx.get("book_prev"))
    next_pair = _resolve_rel(book_ctx.get("next") or book_ctx.get("book_next"))

    has_contents = pagename != book_root and book_root in found_docs
    if not prev_pair and not has_contents and not next_pair:
        return ""

    links: list[str] = []
    if prev_pair:
        links.append(
            f'<a class="epub-nav-prev" rel="prev" href="{prev_pair[0]}" '
            f'title="{prev_pair[1]}" aria-label="Previous: {prev_pair[1]}">&#8592; Prev</a>'
        )
    else:
        links.append('<span class="epub-nav-spacer" aria-hidden="true"></span>')

    if has_contents:
        root_meta = getattr(env, "metadata", {}).get(book_root, {}) if env else {}
        toc_lbl = _html.escape(str(root_meta.get("toc_label") or "Contents"))
        root_href = _html.escape(builder.get_relative_uri(pagename, book_root), quote=True)
        links.append(f'<a class="epub-nav-contents" href="{root_href}">{toc_lbl}</a>')

    if next_pair:
        links.append(
            f'<a class="epub-nav-next" rel="next" href="{next_pair[0]}" '
            f'title="{next_pair[1]}" aria-label="Next: {next_pair[1]}">Next &#8594;</a>'
        )
    else:
        links.append('<span class="epub-nav-spacer" aria-hidden="true"></span>')

    pos_cls = "epub-chapter-nav-top" if position == "top" else "epub-chapter-nav-bottom"
    aria_lbl = "Top Chapter Navigation" if position == "top" else "Chapter Navigation"
    return f'\n<nav class="epub-chapter-nav {pos_cls}" aria-label="{aria_lbl}">{" ".join(links)}</nav>\n'


def _inject_page_subtitle_html(body_html: str, page_subtitle: str) -> str:
    """Insert ``<p class="book-page-subtitle">`` directly after the first ``</h1>``."""
    import html as _html

    sub = (page_subtitle or "").strip()
    if not sub or 'class="book-page-subtitle"' in body_html:
        return body_html
    sub_tag = f'<p class="book-page-subtitle">{_html.escape(sub)}</p>'

    def _norm(s: str) -> str:
        plain = re.sub(r"<[^>]+>", "", s or "")
        return re.sub(r"[^a-z0-9\u00c0-\u024f]+", " ", plain.lower()).strip()

    rubric_m = re.search(
        r"(</h1>\s*)(<p\s+class=[\"']rubric[\"'][^>]*>(.*?)</p>)",
        body_html,
        flags=re.DOTALL,
    )
    if rubric_m and _norm(_html.unescape(rubric_m.group(3))) == _norm(sub):
        start, end = rubric_m.span(2)
        return f"{body_html[:start]}{sub_tag}{body_html[end:]}"

    if "</h1>" in body_html:
        return body_html.replace("</h1>", f"</h1>\n{sub_tag}", 1)
    return f"{sub_tag}\n{body_html}"


_SUBTITLE_AUTHOR_TAIL_RE = re.compile(
    r"\s*(?:[—–-]|\u2014)\s*(?:Sir\s+|Fra\s+|Prof\.\s+|Dr\.\s+)?[A-Z\u00c0-\u024f][^\n]{1,60}"
    r"(?:\([^)]*\d{4}[^)]*\))?\s*$"
)
_SUBTITLE_YEAR_TAIL_RE = re.compile(
    r"\s*\([^)]*\b(?:1[4-9]\d{2}|20\d{2})\b[^)]*\)\s*$"
)


def _clean_book_subtitle(subtitle: str, author: str = "", year: str = "") -> str:
    """Strip redundant trailing author and publication-year clauses from book subtitles."""
    cleaned = re.sub(r"\s+", " ", (subtitle or "")).strip()
    if not cleaned:
        return ""

    author_tokens = [
        t.lower()
        for t in re.findall(r"[A-Za-z\u00c0-\u024f]{3,}", author or "")
        if t.lower() not in {"sir", "fra", "prof", "von", "van", "the", "and"}
    ]
    year_digits = re.findall(r"\d{3,4}", year or "")

    # Strip trailing parenthetical year only when it duplicates the known edition year
    if year_digits:
        m_yr = _SUBTITLE_YEAR_TAIL_RE.search(cleaned)
        if m_yr and any(y in m_yr.group(0) for y in year_digits):
            cand = cleaned[: m_yr.start()].strip(" —–-")
            if len(cand) >= 4:
                cleaned = cand

    # Strip trailing "— Author (...)" when it names the author or a companion translator already credited
    m_au = _SUBTITLE_AUTHOR_TAIL_RE.search(cleaned)
    if m_au:
        tail_low = m_au.group(0).lower()
        if (author_tokens and any(tok in tail_low for tok in author_tokens)) or (
            year_digits and any(y in tail_low for y in year_digits)
        ):
            cand = cleaned[: m_au.start()].strip(" —–-")
            if len(cand) >= 4:
                cleaned = cand

    if year_digits:
        m_yr2 = _SUBTITLE_YEAR_TAIL_RE.search(cleaned)
        if m_yr2 and any(y in m_yr2.group(0) for y in year_digits):
            cand = cleaned[: m_yr2.start()].strip(" —–-")
            if len(cand) >= 4:
                cleaned = cand

    return cleaned


def _extract_balanced_div_span(html_str: str, class_token: str) -> tuple[int, int, str] | None:
    """Locate the first `<div class="...class_token...">...</div>` accounting for nested divs."""
    open_m = re.search(
        rf'<div\b[^>]*\bclass="[^"]*(?<![-\w]){re.escape(class_token)}(?![-\w])[^"]*"[^>]*>',
        html_str,
        flags=re.IGNORECASE,
    )
    if not open_m:
        return None
    start = open_m.start()
    content_start = open_m.end()
    depth = 1
    tag_re = re.compile(r"<(/?)div\b[^>]*>", flags=re.IGNORECASE)
    for m in tag_re.finditer(html_str, content_start):
        if m.group(1) == "/":
            depth -= 1
            if depth == 0:
                return (start, m.end(), html_str[content_start : m.start()])
        else:
            depth += 1
    return None


def _build_book_cover_context(
    app: Any,
    pagename: str,
    book_ctx: dict[str, Any],
    context: dict[str, Any],
) -> dict[str, Any] | None:
    """Assemble structured cover metadata, visual plate/SVG, and guide links for a book root."""
    builder = getattr(app, "builder", None)
    if builder is None or getattr(builder, "name", "") == "epub":
        return None
    book_root = str(book_ctx.get("book_root") or "")
    if not book_root or pagename != book_root or context.get("is_outline_page"):
        return None

    env = getattr(app, "env", None)
    if env is None:
        return None

    from .directives.collection import format_year_display
    from .images.directive import prepare_inline_svg

    root_meta = _get_doc_metadata(env, book_root)
    title = str(
        book_ctx.get("book_title")
        or root_meta.get("book_title")
        or root_meta.get("title")
        or _get_doc_title(env, book_root, root_meta)
        or ""
    ).strip()
    author = str(root_meta.get("author") or "").strip()
    year = str(format_year_display(root_meta.get("year"), root_meta.get("year_label")) or "").strip()
    subtitle = _clean_book_subtitle(
        str(book_ctx.get("book_subtitle") or root_meta.get("book_subtitle") or ""),
        author=author,
        year=year,
    )
    publisher = str(root_meta.get("publisher") or "").strip()
    location = str(root_meta.get("location") or "").strip()
    languages = str(root_meta.get("languages") or "").strip()
    kicker = str(root_meta.get("kicker") or "").strip()
    synopsis = str(root_meta.get("excerpt") or root_meta.get("description") or "").strip()
    media_style = str(root_meta.get("media_style") or "").strip()

    # Representative visual from :card_image: or :featured_image:
    image_svg = ""
    image_src = ""
    image_alt = str(root_meta.get("featured_image_alt") or title).strip()
    img_width: int | None = None
    img_height: int | None = None

    raw_img = str(root_meta.get("card_image") or root_meta.get("featured_image") or "").strip().lstrip("/")
    srcdir = getattr(env, "srcdir", None)
    book_dir = os.path.dirname(book_root)
    if raw_img and srcdir:
        from pathlib import Path

        src_root = Path(str(srcdir))
        cands = [src_root / raw_img]
        slug_prefix = f"{src_root.name}/"
        if raw_img.startswith(slug_prefix):
            cands.append(src_root / raw_img[len(slug_prefix) :])
        if book_dir:
            cands.append(src_root / book_dir / raw_img)
        disk_img = next((c for c in cands if c.is_file()), None)
        if disk_img is not None:
            if disk_img.suffix.lower() == ".svg":
                if disk_img.stat().st_size <= 98_304:
                    image_svg = prepare_inline_svg(disk_img, as_thumbnail=False) or ""
                if not image_svg:
                    image_src = disk_img.relative_to(src_root).as_posix()
            else:
                if getattr(app, "outdir", None):
                    from .images.processor import ImageProcessor

                    thumbs = ImageProcessor(app).process_card_image(disk_img)
                    if thumbs and thumbs.get("hero"):
                        image_src = str(thumbs["hero"])
                        img_width = thumbs.get("hero_width")
                        img_height = thumbs.get("hero_height")
                if not image_src:
                    image_src = disk_img.relative_to(src_root).as_posix()

    # Navigation CTAs: Start Reading + Full Outline
    start_reading: dict[str, str] | None = None
    ctx_next = context.get("next")
    if isinstance(ctx_next, dict) and ctx_next.get("link"):
        start_reading = {
            "href": str(ctx_next["link"]),
            "title": str(ctx_next.get("title") or "Begin Reading"),
        }

    outline_url = ""
    outline_count = 0
    outline_doc = str(book_ctx.get("book_outline_doc") or "")
    outlines_cache = getattr(env, "_photon_book_outlines", None)
    tree = outlines_cache.get(book_root) if isinstance(outlines_cache, dict) else None
    if tree is None:
        tree = build_book_outline_tree(env, book_root)
    if tree:
        outline_count = _count_outline_nodes(tree)
        if not start_reading and tree[0].get("docname") and hasattr(builder, "get_relative_uri"):
            start_reading = {
                "href": builder.get_relative_uri(pagename, str(tree[0]["docname"])),
                "title": str(tree[0].get("title") or "Begin Reading"),
            }
    if (context.get("book_has_outline") or book_ctx.get("book_has_outline")) and outline_doc and hasattr(builder, "get_relative_uri"):
        outline_url = builder.get_relative_uri(pagename, outline_doc)

    # Scholarly apparatus docs present in found_docs
    found_docs: set[str] = set(getattr(env, "found_docs", set()))
    apparatus: list[dict[str, str]] = []
    if hasattr(builder, "get_relative_uri"):
        def _pick_doc(cands: tuple[str, ...]) -> str:
            for c in cands:
                if book_dir and f"{book_dir}/{c}" in found_docs:
                    return f"{book_dir}/{c}"
                if c in found_docs:
                    return c
            return ""

        spec_items = (
            ("Glossary", ("glossary",)),
            ("Bibliography", ("bibliography/index", "bibliography")),
            ("People", ("people/index", "persons")),
            ("Sources", ("sources/index", *( (f"sources/{book_dir}/index",) if book_dir else () ))),
        )
        for lbl, cands in spec_items:
            found_doc = _pick_doc(cands)
            if found_doc:
                apparatus.append(
                    {
                        "label": lbl,
                        "href": builder.get_relative_uri(pagename, found_doc),
                    }
                )

    return {
        "title": title,
        "subtitle": subtitle,
        "author": author,
        "year": year,
        "publisher": publisher,
        "location": location,
        "languages": languages,
        "kicker": kicker,
        "synopsis": synopsis,
        "media_style": media_style,
        "image_svg": image_svg,
        "image_src": image_src,
        "image_alt": image_alt,
        "image_width": img_width,
        "image_height": img_height,
        "start_reading": start_reading,
        "outline_url": outline_url,
        "outline_count": outline_count,
        "tracks": [t for t in (book_ctx.get("book_tracks") or []) if isinstance(t, dict)],
        "apparatus": apparatus,
    }


def _clean_book_root_body_html(body_html: str, book_cover: dict[str, Any]) -> str:
    """Remove duplicate title/rubric above the masthead and fold raw witness cards cleanly."""
    if not body_html:
        return body_html

    def _norm(s: str) -> str:
        plain = re.sub(r"<[^>]+>", "", s or "")
        return re.sub(r"[^a-z0-9\u00c0-\u024f]+", " ", plain.lower()).strip()

    # 1. Strip the first <h1>...</h1> (now displayed semantically in .book-cover-masthead)
    out = re.sub(r"\s*<h1\b[^>]*>.*?</h1>", "", body_html, count=1, flags=re.DOTALL)

    # 2. Strip a leading <p class="rubric"> directly under the book root when it duplicates header metadata
    ref_tokens = {
        _norm(str(book_cover.get("title") or "")),
        _norm(str(book_cover.get("subtitle") or "")),
        _norm(str(book_cover.get("author") or "")),
    }
    ref_tokens.discard("")
    rub_m = re.search(
        r'(?:^|<section\b[^>]*>(?:\s*<span\b[^>]*></span>)*)\s*(<p\s+class="rubric"[^>]*>(.*?)</p>)',
        out,
        flags=re.DOTALL,
    )
    if rub_m:
        rub_norm = _norm(rub_m.group(2))
        if rub_norm and any(tok and (tok in rub_norm or rub_norm in tok) for tok in ref_tokens):
            start, end = rub_m.span(1)
            out = f"{out[:start]}{out[end:]}"

    # 3. Collapse the archival `.title-page` container into a discreet disclosure block
    span = _extract_balanced_div_span(out, "title-page")
    if span is not None:
        s_idx, e_idx, inner = span
        disclosure = (
            '<details class="book-witness-dossier">'
            "<summary>Archival Witness &amp; Edition Details</summary>"
            f'<div class="book-witness-body">{inner}</div>'
            "</details>"
        )
        out = f"{out[:s_idx]}{disclosure}{out[e_idx:]}"

    return out


def _enhance_epub_body_html(
    app: Any,
    pagename: str,
    body_html: str,
    book_ctx: dict[str, Any],
) -> str:
    """Enhance rendered HTML body for EPUB 3 / Thorium Reader."""
    if not body_html:
        return body_html

    # 1. Add epub:type="noteref" and epub:type="footnote" for Thorium Reader pop-up footnotes
    body_html = re.sub(
        r'(<a\b[^>]*\bclass="[^"]*(?<![-\w])footnote-reference(?![-\w])[^"]*"[^>]*)(?<!epub:type="noteref")>',
        r'\1 epub:type="noteref">',
        body_html,
    )
    body_html = re.sub(
        r'(<aside\b[^>]*\bclass="[^"]*(?<![-\w])footnote(?![-\w])[^"]*"[^>]*)(?<!epub:type="footnote")>',
        r'\1 epub:type="footnote">',
        body_html,
    )

    # 2. Inject section-level [LA] <-> [EN] counterpart links on matching headings
    builder = getattr(app, "builder", None)
    tracks = book_ctx.get("book_tracks", [])
    track_map = {tr["key"]: tr["docname"] for tr in tracks}
    active_keys = [tr["key"] for tr in tracks if tr.get("active")]
    active_key = active_keys[0] if active_keys else None

    if (
        builder is not None
        and hasattr(builder, "get_relative_uri")
        and active_key in ("en", "la")
        and "en" in track_map
        and "la" in track_map
    ):
        counterpart_key = "la" if active_key == "en" else "en"
        counterpart_label = "Latin" if active_key == "en" else "English"
        counterpart_title = "Read this section in Latin" if active_key == "en" else "Read this section in English"
        counterpart_uri = builder.get_relative_uri(pagename, track_map[counterpart_key])

        std_domain = app.env.domains.get("std") if hasattr(app.env, "domains") else None
        known_labels = set()
        if std_domain is not None:
            known_labels.update(getattr(std_domain, "anonlabels", {}).keys())
            known_labels.update(getattr(std_domain, "labels", {}).keys())

        sec_pattern = re.compile(
            r'(<span id="((?:caput-\d+|appendix)-'
            + active_key
            + r'-s[^"]+)"></span>\s*<h([2-6])[^>]*>)(.*?)(</h\3>)',
            flags=re.DOTALL,
        )

        def _add_sec_counterpart(m: re.Match) -> str:
            prefix_html, sec_id, _hlevel, heading_inner, close_tag = (
                m.group(1),
                m.group(2),
                m.group(3),
                m.group(4),
                m.group(5),
            )
            target_sec_id = re.sub(
                rf"^((?:caput-\d+|appendix))-{active_key}-(s.+)$",
                rf"\1-{counterpart_key}-\2",
                sec_id,
            )
            if known_labels and target_sec_id not in known_labels:
                return m.group(0)
            href = f"{counterpart_uri}#{target_sec_id}"
            badge = (
                f' <a class="section-track-link" href="{href}" '
                f'title="{counterpart_title}">[{counterpart_label}]</a>'
            )
            return f"{prefix_html}{heading_inner}{badge}{close_tag}"

        body_html = sec_pattern.sub(_add_sec_counterpart, body_html)

    # 3. Inject top breadcrumb bar + top Prev/Contents/Next nav bar, front-page medallion, page subtitle, and in-page Track bar
    crumbs_html = _build_epub_breadcrumbs_html(app, pagename, book_ctx)
    top_nav_html = _build_epub_chapter_nav_html(app, pagename, book_ctx, position="top")
    top_chrome = f"{crumbs_html}{top_nav_html}"
    if top_chrome:
        if "<h1" in body_html:
            body_html = re.sub(r"(<h1\b)", top_chrome.replace("\\", "\\\\") + r"\1", body_html, count=1)
        else:
            body_html = top_chrome + body_html

    if pagename == "index" and 'class="epub-front-medallion"' not in body_html:
        static_paths = getattr(getattr(app, "config", None), "html_static_path", ()) or ()
        has_medallion = any(
            os.path.isfile(os.path.join(sp, "medallion.png"))
            for sp in static_paths
            if sp
        )
        if has_medallion:
            med_alt = html.escape(
                str(book_ctx.get("book_author") or book_ctx.get("book_title") or "Author Medallion")
            )
            med_html = (
                f'<figure class="epub-front-medallion">'
                f'<img src="_static/medallion.png" alt="{med_alt}" />'
                f'</figure>\n'
            )
            if "<h1" in body_html:
                body_html = re.sub(r"(<h1\b)", med_html.replace("\\", "\\\\") + r"\1", body_html, count=1)
            else:
                body_html = med_html + body_html

    body_html = _inject_page_subtitle_html(body_html, str(book_ctx.get("page_subtitle") or ""))

    tracks_bar = _build_epub_tracks_bar_html(app, pagename, book_ctx)
    if tracks_bar:
        if '<p class="book-page-subtitle">' in body_html:
            body_html = re.sub(
                r'(<p class="book-page-subtitle">.*?</p>\s*)',
                r"\1" + tracks_bar.replace("\\", "\\\\"),
                body_html,
                count=1,
                flags=re.DOTALL,
            )
        elif '<p class="rubric">' in body_html:
            body_html = re.sub(
                r'(<p class="rubric">.*?</p>\s*)',
                r"\1" + tracks_bar.replace("\\", "\\\\"),
                body_html,
                count=1,
                flags=re.DOTALL,
            )
        elif "</h1>" in body_html:
            body_html = body_html.replace("</h1>", "</h1>\n" + tracks_bar, 1)
        else:
            body_html = tracks_bar + body_html

    # 4. Strip raw Sphinx rendered toctree bullet lists & append sequential Prev / Contents / Next footer
    from .epub_postprocess import _strip_epub_toctree_lists

    body_html = _strip_epub_toctree_lists(body_html)
    chapter_nav = _build_epub_chapter_nav_html(app, pagename, book_ctx, position="bottom")
    if chapter_nav:
        stripped_body = body_html.rstrip()
        if stripped_body.endswith("</section>"):
            cut = body_html.rfind("</section>")
            body_html = f"{body_html[:cut]}{chapter_nav}{body_html[cut:]}"
        else:
            body_html = body_html + chapter_nav

    return _sanitize_epub_xhtml(body_html)


_AUX_TRACK_BASENAMES: set[str] = {
    "video",
    "code",
    "lines",
    "relations",
    "heath",
    "commentary",
    "summary",
    "notes",
    "folio",
    "el",
    "grc",
    "la",
    "de",
    "fr",
    "it",
    "da",
    "townsend",
    "book_title",
}

_AUX_TRACK_PATTERNS: list[re.Pattern[str]] = [
    re.compile(
        r"^.+[._-](?:video|code|lines|relations|heath|commentary|summary|notes|folio|el|grc|la|de|fr|it|da|townsend)$"
    ),
    re.compile(r"^translation-notes-.+$"),
    re.compile(r"^title-(?:el|grc|la|de|fr|it|da)$"),
]

_COMPANION_AUTO_TOCTREE_STEMS: tuple[str, ...] = (
    "el",
    "grc",
    "la",
    "de",
    "fr",
    "it",
    "da",
    "townsend",
    "summary",
    "notes",
    "commentary",
    "folio",
    "title-el",
    "title-grc",
    "title-la",
    "title-de",
    "title-fr",
    "title-it",
    "title-da",
)

_OUTLINE_SKIP_BASENAMES: set[str] = {
    "bibliography",
    "glossary",
    "persons",
    "concordance",
    "agent-chronicle",
    "scan-inventory",
    "outline",
}


def _is_auxiliary_track_doc(env: Any, docname: str) -> bool:
    """Return True if `docname` is an auxiliary companion track (e.g., commentary, notes, summary, folio,
    or secondary language track) that should be skipped by sequential Prev/Next book navigation.
    """
    basename = os.path.basename(docname)
    if basename in _AUX_TRACK_BASENAMES:
        return True
    for pat in _AUX_TRACK_PATTERNS:
        if pat.match(basename):
            return True
    meta = _get_doc_metadata(env, docname)
    if str(meta.get("type", "")).strip().lower() in (_AUX_TRACK_BASENAMES | {"greek", "translation"}):
        return True
    # Legacy bare-stem original track (e.g., Hoenen `caput-1/caput-1` when `caput-1/caput-1-en` exists)
    found_docs: set[str] = set(getattr(env, "found_docs", set()))
    if found_docs and basename != "index":
        doc_dir = os.path.dirname(docname)
        en_hyphen = f"{doc_dir}/{basename}-en" if doc_dir else f"{basename}-en"
        en_under = f"{doc_dir}/{basename}_en" if doc_dir else f"{basename}_en"
        if en_hyphen in found_docs or en_under in found_docs:
            return True
    return False


def _update_book_prev_next(app: Any, pagename: str, context: dict[str, Any]) -> None:
    """Adjust `prev` and `next` links in `context` so sequential navigation steps through
    primary book elements and preserves the active companion track when available.
    """
    builder = getattr(app, "builder", None)
    env = getattr(app, "env", None)
    if builder is None or env is None:
        return
    relations: dict[str, list[str | None]] | None = getattr(builder, "relations", None)
    if not relations or not isinstance(relations, dict):
        return

    cur_tracks = detect_companion_tracks(env, pagename)
    active_track_key: str | None = None
    for tr in cur_tracks:
        if tr.get("active") or tr.get("docname") == pagename:
            active_track_key = tr.get("key")
            break

    start_doc = pagename
    if _is_auxiliary_track_doc(env, pagename):
        resolved_primary: str | None = None
        for tr in cur_tracks:
            cand_doc = tr.get("docname")
            if cand_doc and cand_doc in relations and not _is_auxiliary_track_doc(env, cand_doc):
                resolved_primary = cand_doc
                break
        if resolved_primary:
            start_doc = resolved_primary
        else:
            doc_dir = os.path.dirname(pagename)
            cand_index = f"{doc_dir}/index" if doc_dir else "index"
            if cand_index in relations and not _is_auxiliary_track_doc(env, cand_index):
                start_doc = cand_index

    if start_doc not in relations:
        return

    def _find_non_aux(initial_doc: str | None, direction_idx: int) -> str | None:
        cur = initial_doc
        visited: set[str] = {start_doc}
        while cur and cur not in visited:
            visited.add(cur)
            if not _is_auxiliary_track_doc(env, cur):
                return cur
            rel = relations.get(cur)
            cur = rel[direction_idx] if rel and len(rel) > direction_idx else None
        return None

    cur_basename = os.path.basename(pagename)
    found_docs: set[str] = set(getattr(env, "found_docs", set()))

    def _make_link(target_doc: str | None) -> dict[str, str] | None:
        if not target_doc:
            return None
        link_doc = target_doc
        if active_track_key:
            target_tracks = detect_companion_tracks(env, target_doc)
            for tr in target_tracks:
                if tr.get("key") == active_track_key and tr.get("docname") in found_docs:
                    link_doc = tr["docname"]
                    break
        if (
            link_doc == target_doc
            and cur_basename in ("video", "code", "heath", "lines", "relations", "notes")
            and os.path.basename(target_doc) == "index"
        ):
            target_dir = os.path.dirname(target_doc)
            cand_track = f"{target_dir}/{cur_basename}" if target_dir else cur_basename
            if cand_track in found_docs:
                link_doc = cand_track
        try:
            link = builder.get_relative_uri(pagename, link_doc)
        except Exception:
            return None
        titles = getattr(env, "titles", {})
        title_str = ""
        if target_doc in titles and titles[target_doc] is not None and hasattr(builder, "render_partial"):
            try:
                title_str = builder.render_partial(titles[target_doc]).get("title", "")
            except Exception:
                title_str = ""
        if not title_str:
            title_str = _get_doc_title(env, target_doc, _get_doc_metadata(env, target_doc))
        import html as _html
        title_str = _html.unescape(re.sub(r"<[^>]+>", "", str(title_str or ""))).strip()
        return {"link": link, "title": title_str}

    start_rel = relations[start_doc]
    prev_doc = _find_non_aux(start_rel[1] if len(start_rel) > 1 else None, 1)
    next_doc = _find_non_aux(start_rel[2] if len(start_rel) > 2 else None, 2)

    book_root = str(context.get("book_root") or "")
    book_dir = os.path.dirname(book_root) if book_root else ""

    def _same_book(doc: str | None) -> bool:
        if not doc or not book_dir:
            return bool(doc)
        return doc == book_root or doc.startswith(f"{book_dir}/")

    if book_root and pagename == book_root:
        context["prev"] = None
        context["next"] = _make_link(next_doc) if _same_book(next_doc) else None
        return

    context["prev"] = _make_link(prev_doc) if _same_book(prev_doc) else None
    context["next"] = _make_link(next_doc) if _same_book(next_doc) else None


def resolve_page_breadcrumbs(
    app: Any,
    env: Any,
    pagename: str,
    context: dict[str, Any],
) -> dict[str, Any]:
    """Build unified section/book-anchored `page_breadcrumbs` and separate `provenance_badges` across all page types."""
    master_doc = getattr(getattr(env, "config", None), "master_doc", "index")
    if pagename == master_doc:
        return {
            "page_breadcrumbs": [],
            "provenance_badges": [],
            "section_root_doc": master_doc,
            "section_root_title": "",
        }

    found_docs: set[str] = set(getattr(env, "found_docs", set()))
    is_book = bool(context.get("is_book_page"))
    crumbs: list[dict[str, Any]] = []
    badges: list[dict[str, Any]] = []
    section_root_doc = master_doc
    section_root_title = ""

    # Gather relation-based ancestor chain from Sphinx `collect_relations` (excluding master_doc)
    rel_ancestors: list[str] = []
    if hasattr(env, "collect_relations"):
        try:
            relations = env.collect_relations()
            cur_p = relations.get(pagename, [None])[0] if pagename in relations else None
            seen_rel: set[str] = set()
            while cur_p and cur_p != master_doc and cur_p not in seen_rel:
                seen_rel.add(cur_p)
                rel_ancestors.append(cur_p)
                cur_p = relations.get(cur_p, [None])[0] if cur_p in relations else None
            rel_ancestors.reverse()
        except Exception:
            rel_ancestors = []

    if is_book:
        book_root = str(context.get("book_root") or master_doc)
        section_root_doc = book_root
        book_full_title = str(context.get("book_title") or "").strip()
        book_short = str(context.get("book_short_title") or _shorten_book_home_label(book_full_title)).strip()
        section_root_title = book_short or book_full_title

        _page_base = os.path.basename(pagename)
        _lang_track = ""
        if _page_base in ("la", "de", "el", "grc", "fr", "it", "da", "townsend"):
            _lang_track = _page_base
        elif _page_base.startswith("title-") and len(_page_base) > 6:
            _lang_track = _page_base[6:]

        def _track_container_doc(base_doc: str, *, is_root: bool = False) -> str:
            if not _lang_track or not found_docs:
                return base_doc
            bdir = os.path.dirname(base_doc) if os.path.basename(base_doc) == "index" else base_doc
            cands: list[str] = []
            if is_root:
                cands.append(f"{bdir}/{_lang_track}" if bdir else _lang_track)
                cands.append(f"{bdir}/title-{_lang_track}" if bdir else f"title-{_lang_track}")
            elif os.path.basename(base_doc) == "index":
                cands.append(f"{bdir}/{_lang_track}" if bdir else _lang_track)
            for cand in cands:
                if cand in found_docs:
                    return cand
            return base_doc

        active_book_root = _track_container_doc(book_root, is_root=True)
        if active_book_root != book_root:
            section_root_doc = active_book_root
            ab_meta = _get_doc_metadata(env, active_book_root)
            ab_short = str(ab_meta.get("breadcrumb_title") or "").strip()
            if ab_short:
                section_root_title = ab_short
                book_short = ab_short

        if pagename == book_root or (active_book_root != book_root and pagename == active_book_root):
            # Book Title Page itself: single plain section-root crumb (no self-link)
            crumbs.append(
                {
                    "docname": pagename,
                    "title": book_full_title or book_short,
                    "is_current": True,
                    "link_when_current": False,
                }
            )
        else:
            # 1. Book Home anchor link (stays on active language track when available)
            crumbs.append(
                {
                    "docname": active_book_root,
                    "title": book_short or book_full_title,
                    "is_current": False,
                }
            )

            # 2. Intermediate container crumbs (merging book_breadcrumbs + relation ancestors after book_root)
            existing_crumbs = list(context.get("book_breadcrumbs") or [])
            seen_dirs: set[str] = {
                os.path.dirname(book_root) if os.path.basename(book_root) == "index" else book_root
            }
            doc_dir = os.path.dirname(pagename)
            tracks = list(context.get("book_tracks") or [])

            # Determine primary reading doc for current unit (always prefer English / index first)
            primary_track_doc = pagename
            if tracks:
                preferred = next(
                    (
                        t["docname"]
                        for t in tracks
                        if t.get("key") in ("index", "en", "proposition")
                        or str(t.get("label", "")).strip().lower() == "english"
                    ),
                    next(
                        (
                            t["docname"]
                            for t in tracks
                            if t.get("key") in ("la", "el", "de", "it", "fr", "da")
                        ),
                        tracks[0]["docname"],
                    ),
                )
                primary_track_doc = preferred

            unit_dir_key = (
                doc_dir
                if (
                    doc_dir
                    and (
                        os.path.basename(pagename) == "index"
                        or bool(tracks)
                        or _extract_unit_stem(os.path.basename(pagename), doc_dir) == os.path.basename(doc_dir)
                    )
                )
                else pagename
            )

            # Add relation ancestors that sit below book_root and above current unit
            merged_anc_docs: list[str] = [c["docname"] for c in existing_crumbs if c.get("docname")]
            for ranc in rel_ancestors:
                if ranc == book_root or ranc == pagename or ranc == primary_track_doc:
                    continue
                if book_root != master_doc:
                    bprefix = book_root[:-5] if book_root.endswith("/index") else f"{book_root}/"
                    if not ranc.startswith(bprefix):
                        continue
                rdir = os.path.dirname(ranc) if os.path.basename(ranc) == "index" else ranc
                if rdir == unit_dir_key:
                    continue
                if ranc not in merged_anc_docs:
                    # Insert in path-length order
                    merged_anc_docs.append(ranc)

            merged_anc_docs.sort(key=lambda d: (d.count("/"), len(d)))

            prev_label = (book_short or book_full_title).lower()
            for anc_doc in merged_anc_docs:
                anc_dir = os.path.dirname(anc_doc) if os.path.basename(anc_doc) == "index" else anc_doc
                if anc_dir in seen_dirs or anc_dir == unit_dir_key:
                    continue
                seen_dirs.add(anc_dir)
                resolved_anc = _track_container_doc(anc_doc)
                anc_meta = _get_doc_metadata(env, resolved_anc)
                lbl = _shorten_container_crumb_label(_get_doc_title(env, resolved_anc, anc_meta), anc_meta)
                if prev_label and lbl.lower().startswith(prev_label):
                    trimmed = re.sub(r"^[.:\-\u2013\u2014\s]+", "", lbl[len(prev_label) :]).strip()
                    if trimmed:
                        lbl = trimmed
                prev_label = lbl.lower()
                crumbs.append({"docname": resolved_anc, "title": lbl, "is_current": False})

            # 3. Terminal current unit crumb (always present; links back to primary_track_doc when on an auxiliary track)
            page_meta = _get_doc_metadata(env, pagename)
            prim_meta = _get_doc_metadata(env, primary_track_doc)
            raw_cid = str(context.get("canonical_id") or "").strip()
            clean_cid = re.sub(
                r"[._-](?:commentary|notes|summary|folio)$", "", raw_cid, flags=re.IGNORECASE
            ).strip()

            unit_label = (
                str(page_meta.get("breadcrumb_title") or prim_meta.get("breadcrumb_title") or "").strip()
                or clean_cid
                or _shorten_container_crumb_label(
                    _get_doc_title(env, primary_track_doc, prim_meta), prim_meta
                )
            )
            unit_label = _shorten_leaf_crumb_label(unit_label)
            is_companion_view = bool(tracks) and pagename != primary_track_doc
            if unit_label:
                crumbs.append(
                    {
                        "docname": primary_track_doc if is_companion_view else pagename,
                        "title": unit_label,
                        "is_current": True,
                        "link_when_current": is_companion_view,
                    }
                )
    else:
        # Non-book pages (About, People, Usage, Modules, Log, Demos, etc.)
        parts = pagename.split("/")
        anc_candidates: list[str] = []
        for i in range(1, len(parts)):
            prefix = "/".join(parts[:i])
            for cand in (f"{prefix}/index", prefix):
                if cand != pagename and (not found_docs or cand in found_docs) and cand not in anc_candidates:
                    anc_candidates.append(cand)
        for ranc in rel_ancestors:
            if ranc != pagename and ranc not in anc_candidates:
                anc_candidates.append(ranc)
        anc_candidates.sort(key=lambda d: (d.count("/"), len(d)))

        seen_nonbook_dirs: set[str] = set()
        for anc_doc in anc_candidates:
            anc_dir = os.path.dirname(anc_doc) if os.path.basename(anc_doc) == "index" else anc_doc
            if anc_dir in seen_nonbook_dirs:
                continue
            seen_nonbook_dirs.add(anc_dir)
            anc_meta = _get_doc_metadata(env, anc_doc)
            lbl = _shorten_container_crumb_label(_get_doc_title(env, anc_doc, anc_meta), anc_meta)
            crumbs.append({"docname": anc_doc, "title": lbl, "is_current": False})

        cur_meta = _get_doc_metadata(env, pagename)
        cur_raw = (
            str(cur_meta.get("breadcrumb_title") or cur_meta.get("nav_title") or "").strip()
            or _get_doc_title(env, pagename, cur_meta)
        )
        cur_lbl = _shorten_leaf_crumb_label(cur_raw)
        if cur_lbl:
            crumbs.append(
                {
                    "docname": pagename,
                    "title": cur_lbl,
                    "is_current": True,
                    "link_when_current": False,
                }
            )

        if crumbs:
            section_root_doc = str(crumbs[0].get("docname") or pagename)
            section_root_title = str(crumbs[0].get("title") or "")

    # Separate provenance badges (never mixed into breadcrumb `/` trail)
    canonical_id = str(context.get("canonical_id") or "").strip()
    clean_cid = re.sub(
        r"[._-](?:commentary|notes|summary|folio)$", "", canonical_id, flags=re.IGNORECASE
    ).strip()
    original_id = str(context.get("original_id") or "").strip()
    terminal_title = crumbs[-1]["title"] if crumbs else ""
    if original_id and original_id not in {canonical_id, clean_cid, terminal_title}:
        badges.append({"label": original_id, "cls": "folio-badge", "url": ""})

    # Source folio links live exclusively in the bottom navigation bar
    # (``nav.book-footer-folios`` via ``book_folios``), not in the top header bar.

    if not is_book:
        meta = context.get("meta") or _get_doc_metadata(env, pagename)
        meta_date = str((meta or {}).get("date") or "").strip()
        if meta_date and pagename.startswith("log/") and pagename != "log/index":
            badges.append({"label": meta_date, "cls": "canonical-badge", "url": ""})

    return {
        "page_breadcrumbs": crumbs,
        "provenance_badges": badges,
        "section_root_doc": section_root_doc,
        "section_root_title": section_root_title,
    }


def _is_book_subtree_source(srcdir: str, docname: str, source_text: str) -> bool:
    """Return True if `docname` declares `:layout: book` / `:book_title:` or inherits it from an ancestor."""
    head_lines = source_text.splitlines()[:30]
    for line in head_lines:
        s = line.strip()
        if s.startswith(":layout:") and s.split(":", 2)[2].strip() == "book":
            return True
        if s.startswith(":book_title:"):
            return True
    parts = docname.split("/")
    for i in range(1, len(parts)):
        anc = "/".join(parts[:i]) + "/index.rst"
        anc_path = os.path.join(srcdir, anc)
        if os.path.isfile(anc_path):
            m = peek_metadata(anc_path)
            if m.get("layout") == "book" or "book_title" in m:
                return True
    root_idx = os.path.join(srcdir, "index.rst")
    if os.path.isfile(root_idx):
        m = peek_metadata(root_idx)
        if m.get("layout") == "book" or "book_title" in m:
            return True
    return False


def inject_companion_tracks_toctree(app: Any, docname: str, source: list[str]) -> None:
    """Automatically register bare sibling companion tracks into a hidden toctree on book `index.rst` files.

    Eliminates manual hidden `.. toctree::` boilerplate for `la.rst`, `el.rst`, `de.rst`,
    `fr.rst`, `it.rst`, `da.rst`, `summary.rst`, `notes.rst`, `commentary.rst`, `folio.rst`,
    and `title-<lang>.rst` files inside `:layout: book` directories.
    """
    if not source or (docname != "index" and not docname.endswith("/index")):
        return
    env = getattr(app, "env", None)
    srcdir = getattr(env, "srcdir", None) if env is not None else None
    if not srcdir:
        return
    text = source[0]
    if not _is_book_subtree_source(str(srcdir), docname, text):
        return

    doc_dir = os.path.dirname(docname)
    abs_dir = os.path.join(str(srcdir), doc_dir) if doc_dir else str(srcdir)
    if not os.path.isdir(abs_dir):
        return

    # Collect existing toctree entries already listed in this file
    existing_entries: set[str] = set()
    in_toc = False
    toc_indent = 0
    for line in text.splitlines():
        m_toc = re.match(r"^(\s*)\.\.\s+toctree::", line)
        if m_toc:
            in_toc = True
            toc_indent = len(m_toc.group(1))
            continue
        if in_toc:
            s = line.strip()
            if not s:
                continue
            cur_indent = len(line) - len(line.lstrip())
            if cur_indent <= toc_indent:
                in_toc = False
                continue
            if not s.startswith(":"):
                existing_entries.add(s.lstrip("/"))

    missing: list[str] = []
    for stem in _COMPANION_AUTO_TOCTREE_STEMS:
        if os.path.isfile(os.path.join(abs_dir, f"{stem}.rst")) and stem not in existing_entries:
            missing.append(stem)

    if missing:
        block = "\n\n.. toctree::\n   :hidden:\n\n" + "".join(f"   {m}\n" for m in missing)
        source[0] = text.rstrip() + block


def discover_book_roots(env: Any) -> list[str]:
    """Return sorted outermost Book Root docnames in `env.found_docs`."""
    found_docs: set[str] = set(getattr(env, "found_docs", set()))
    candidates: list[str] = []
    for doc in sorted(found_docs):
        if os.path.basename(doc).startswith("title-"):
            continue
        meta = _get_doc_metadata(env, doc)
        if meta.get("type") == "book_title":
            continue
        if "book_title" in meta or (meta.get("layout") == "book" and meta.get("type") == "book"):
            candidates.append(doc)

    # Sort shallowest first so outermost book roots suppress accidental nested :book_title: pages
    candidates.sort(key=lambda d: (d.count("/"), d))
    roots: list[str] = []
    root_prefixes: list[str] = []
    for doc in candidates:
        doc_dir = doc.removesuffix("/index")
        if any(doc_dir.startswith(pref + "/") for pref in root_prefixes if pref):
            continue
        roots.append(doc)
        root_prefixes.append(doc_dir)
    return roots


def _is_outline_skip_doc(env: Any, docname: str, book_root: str) -> bool:
    """Return True if `docname` should be excluded from a book's structural reading outline."""
    if docname == book_root:
        return True
    if _is_auxiliary_track_doc(env, docname):
        return True
    base = os.path.basename(docname)
    if base in _OUTLINE_SKIP_BASENAMES:
        return True
    if docname.endswith("/people/index") or docname == "people/index":
        return True
    meta = _get_doc_metadata(env, docname)
    if str(meta.get("type", "")).strip().lower() in {"apparatus", "person", "source_record", "log"}:
        return True
    return False


def build_book_outline_tree(env: Any, book_root: str) -> list[dict[str, Any]]:
    """Build a recursive structural outline tree starting from `book_root` via Sphinx toctree_includes."""
    toctree_includes: dict[str, list[str]] = getattr(env, "toctree_includes", {}) or {}
    found_docs: set[str] = set(getattr(env, "found_docs", set()))
    visited: set[str] = {book_root}

    book_dir = os.path.dirname(book_root)
    book_prefix = f"{book_dir}/" if book_dir else ""

    def _walk(parent_doc: str, depth: int = 0) -> list[dict[str, Any]]:
        if depth > 8:
            return []
        raw_children = list(toctree_includes.get(parent_doc, []))
        nodes_out: list[dict[str, Any]] = []
        for child in raw_children:
            if child in visited:
                continue
            if found_docs and child not in found_docs:
                continue
            if book_prefix and not child.startswith(book_prefix):
                continue
            if _is_outline_skip_doc(env, child, book_root):
                continue
            visited.add(child)
            cmeta = _get_doc_metadata(env, child)
            ctitle = _get_doc_title(env, child, cmeta)
            ctracks = [
                {
                    "key": t["key"],
                    "label": t["label"],
                    "docname": t["docname"],
                    "title": _get_doc_title(env, t["docname"], _get_doc_metadata(env, t["docname"])),
                }
                for t in detect_companion_tracks(env, child)
            ]
            children = _walk(child, depth + 1)
            nodes_out.append(
                {
                    "docname": child,
                    "title": ctitle,
                    "subtitle": str(cmeta.get("subtitle") or "").strip(),
                    "canonical_id": str(cmeta.get("canonical_id") or "").strip(),
                    "folio": str(cmeta.get("folio") or "").strip(),
                    "tracks": ctracks,
                    "children": children,
                }
            )
        return nodes_out

    return _walk(book_root, 0)


def _count_outline_nodes(tree: list[dict[str, Any]]) -> int:
    total = 0
    for item in tree:
        total += 1 + _count_outline_nodes(item.get("children", []))
    return total


def _render_outline_nodes_html(
    builder: Any,
    fromdocname: str,
    tree: list[dict[str, Any]],
    depth: int = 0,
) -> str:
    """Render a recursive Book Outline tree as clean semantic nested HTML."""
    import html as _html

    if not tree:
        return ""
    cls = "book-outline-list" if depth == 0 else "book-outline-sublist"
    parts: list[str] = [f'<ul class="{cls}" data-depth="{depth}">']
    for item in tree:
        docname = item["docname"]
        raw_title = str(item.get("title") or docname)
        raw_sub = str(item.get("subtitle") or "").strip()
        title = _html.escape(raw_title)
        href = _html.escape(builder.get_relative_uri(fromdocname, docname), quote=True)
        children = item.get("children") or []
        folio = str(item.get("folio") or "").strip()
        search_txt = _html.escape(
            f"{raw_title} {raw_sub} {item.get('canonical_id', '')} {folio}".lower(),
            quote=True,
        )

        has_kids = bool(children)
        li_cls = "book-outline-item has-children" if has_kids else "book-outline-item is-leaf"
        parts.append(f'<li class="{li_cls}" data-docname="{_html.escape(docname, quote=True)}" data-search="{search_txt}">')
        parts.append('<div class="book-outline-row">')
        if has_kids:
            parts.append('<button type="button" class="book-outline-toggle" aria-expanded="true" aria-label="Toggle section">&#9662;</button>')
        else:
            parts.append('<span class="book-outline-dot" aria-hidden="true">·</span>')
        parts.append(f'<a class="book-outline-title" href="{href}">{title}</a>')
        if raw_sub and raw_sub.lower() != raw_title.lower():
            parts.append(f'<span class="book-outline-subtitle"> — {_html.escape(raw_sub)}</span>')
        parts.append("</div>")
        if has_kids:
            parts.append(_render_outline_nodes_html(builder, fromdocname, children, depth + 1))
        parts.append("</li>")
    parts.append("</ul>")
    return "\n".join(parts)


if nodes is not None:
    class PendingBookOutline(nodes.General, nodes.Element):
        """Placeholder resolved on `doctree-resolved` into a full nested Book Outline."""
else:  # pragma: no cover
    class PendingBookOutline:  # type: ignore[no-redef]
        pass


try:
    from docutils.parsers.rst import directives as _rst_directives
    from sphinx.util.docutils import SphinxDirective

    class BookOutlineDirective(SphinxDirective):
        """Directive `.. book-outline::` embedding the full nested outline of the current book."""

        has_content = False
        option_spec = {
            "title": _rst_directives.unchanged,
        }

        def run(self) -> list[Any]:
            node = PendingBookOutline()
            node["title"] = self.options.get("title", "")
            return [node]
except ImportError:  # pragma: no cover
    BookOutlineDirective = None  # type: ignore[assignment,misc]


def _resolve_book_outline_nodes(app: Any, doctree: Any, fromdocname: str) -> None:
    """Replace `.. book-outline::` placeholder nodes with rendered nested HTML outlines."""
    if nodes is None or doctree is None:
        return
    pending = list(doctree.findall(PendingBookOutline))
    if not pending:
        return
    book_ctx = resolve_book_context(app.env, fromdocname)
    book_root = book_ctx.get("book_root") or getattr(app.config, "master_doc", "index")
    tree = build_book_outline_tree(app.env, book_root)
    html_list = _render_outline_nodes_html(app.builder, fromdocname, tree)
    for node in pending:
        title = str(node.get("title") or "").strip()
        heading = f"<h2>{title}</h2>\n" if title else ""
        wrapped = f'<section class="book-outline-embedded">{heading}{html_list}</section>'
        node.replace_self(nodes.raw("", wrapped, format="html"))


def generate_book_outline_pages(app: Any) -> Any:
    """Dynamically generate `<book>/outline.html` and `<book>/outline-data.js` for every Book Codex."""
    import json

    builder = getattr(app, "builder", None)
    if builder is None or getattr(builder, "name", "") == "epub":
        return

    env = app.env
    found_docs: set[str] = set(getattr(env, "found_docs", set()))
    outdir = getattr(builder, "outdir", None)
    roots = discover_book_roots(env)
    cache: dict[str, list[dict[str, Any]]] = {}

    for book_root in roots:
        tree = build_book_outline_tree(env, book_root)
        if not tree:
            continue
        cache[book_root] = tree
        book_dir = os.path.dirname(book_root)
        outline_doc = f"{book_dir}/outline" if book_dir else "outline"
        root_meta = _get_doc_metadata(env, book_root)
        book_title = (
            root_meta.get("book_title")
            or root_meta.get("title")
            or _get_doc_title(env, book_root, root_meta)
        )
        book_short = (
            str(root_meta.get("breadcrumb_title") or root_meta.get("nav_title") or "").strip()
            or _shorten_book_home_label(str(book_title))
        )
        book_subtitle = str(root_meta.get("book_subtitle") or root_meta.get("author") or "").strip()

        # 1. Write lightweight cached outline-data.js for instant client-side Outline Drawer (works over file:// & https://)
        if outdir:
            js_rel = f"{book_dir}/outline-data.js" if book_dir else "outline-data.js"
            js_path = os.path.join(str(outdir), js_rel)
            os.makedirs(os.path.dirname(js_path), exist_ok=True)
            payload = {
                "book_root": book_root,
                "book_title": str(book_title),
                "book_short_title": book_short,
                "outline_doc": outline_doc,
                "total_units": _count_outline_nodes(tree),
                "tree": tree,
            }
            try:
                with open(js_path, "w", encoding="utf-8") as fh:
                    fh.write(
                        "window.PHOTON_BOOK_OUTLINE = "
                        + json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
                        + ";\n"
                    )
            except OSError:
                pass

        # 2. Emit standalone full-page <book>/outline.html unless author already wrote outline.rst
        if outline_doc in found_docs:
            continue

        outline_html = _render_outline_nodes_html(builder, outline_doc, tree)
        context = {
            "title": f"Outline — {book_short or book_title}",
            "is_book_page": True,
            "is_outline_page": True,
            "book_root": book_root,
            "book_title": str(book_title),
            "book_short_title": book_short,
            "book_subtitle": book_subtitle,
            "book_theme": str(root_meta.get("book_theme") or "classical-serif"),
            "book_outline_doc": outline_doc,
            "book_outline_data_js": f"{book_dir}/outline-data.js" if book_dir else "outline-data.js",
            "book_has_outline": True,
            "outline_total_units": _count_outline_nodes(tree),
            "outline_html": outline_html,
            "page_breadcrumbs": [
                {"docname": book_root, "title": book_short or str(book_title), "is_current": False},
                {"docname": outline_doc, "title": "Outline", "is_current": True, "link_when_current": False},
            ],
            "provenance_badges": [],
        }
        yield (outline_doc, context, "book_outline.html")

    env._photon_book_outlines = cache


def setup_book_page_context(
    app: Any,
    pagename: str,
    templatename: str,
    context: dict[str, Any],
    doctree: nodes.document | None,
) -> str | None:
    """Sphinx `html-page-context` hook to inject Book Codex, breadcrumbs, and social `<head>` context."""
    # Preserve pre-built context on generated Book Outline pages
    if context.get("is_outline_page"):
        from .social_meta import build_social_and_title_context

        context.update(build_social_and_title_context(app, pagename, context, doctree))
        return None

    book_ctx = resolve_book_context(app.env, pagename, doctree=doctree)
    context.update(book_ctx)
    if book_ctx.get("is_book_page"):
        rail_flags = detect_margin_rail_flags(doctree)
        page_meta = getattr(app.env, "metadata", {}).get(pagename, {}) if getattr(app, "env", None) else {}
        context["has_margin_rail"] = bool(rail_flags["has_margin_rail"] or page_meta.get("_has_margin_rail"))
        context["has_margin_notes"] = bool(rail_flags["has_margin_notes"] or page_meta.get("_has_margin_notes"))
        _update_book_prev_next(app, pagename, context)
        book_root = book_ctx.get("book_root")
        outlines_cache = getattr(app.env, "_photon_book_outlines", None)
        if isinstance(outlines_cache, dict) and book_root:
            context["book_has_outline"] = book_root in outlines_cache
        elif book_root:
            context["book_has_outline"] = bool(build_book_outline_tree(app.env, book_root))
    crumb_ctx = resolve_page_breadcrumbs(app, app.env, pagename, context)
    context.update(crumb_ctx)

    if getattr(getattr(app, "builder", None), "name", "") == "epub":
        context["script_files"] = []
        css_files = context.get("css_files")
        if isinstance(css_files, list):
            normalized_css: list[Any] = []
            for css_item in css_files:
                item_str = getattr(css_item, "filename", css_item)
                if isinstance(item_str, str) and item_str.endswith("css/geometor-svg.css"):
                    repl = item_str.replace("css/geometor-svg.css", "geometor-svg.css")
                    if repl not in normalized_css:
                        normalized_css.append(repl)
                elif css_item not in normalized_css:
                    normalized_css.append(css_item)
            context["css_files"] = normalized_css
        if "body" in context and isinstance(context["body"], str):
            context["body"] = _enhance_epub_body_html(app, pagename, context["body"], context)
        return None

    from .social_meta import build_social_and_title_context

    social_ctx = build_social_and_title_context(app, pagename, context, doctree)
    context.update(social_ctx)

    book_cover = _build_book_cover_context(app, pagename, book_ctx, context)
    if book_cover:
        context["book_cover"] = book_cover
        if book_cover.get("subtitle"):
            context["book_subtitle"] = book_cover["subtitle"]
        if isinstance(context.get("body"), str):
            context["body"] = _clean_book_root_body_html(context["body"], book_cover)
    elif book_ctx.get("is_book_page") and isinstance(context.get("body"), str):
        context["body"] = _inject_page_subtitle_html(
            context["body"],
            str(book_ctx.get("page_subtitle") or ""),
        )

    if book_ctx.get("is_book_page") and templatename == "page.html":
        return "book_layout.html"
    return None


def _register_epub_graphviz(app: Any) -> None:
    """Ensure Sphinx graphviz and html-registered custom nodes render via HTML5Translator in EPUB 3 builds."""
    if getattr(getattr(app, "builder", None), "name", "") != "epub":
        return
    try:
        from sphinx.ext.graphviz import graphviz, html_visit_graphviz

        app.add_node(graphviz, override=True, epub=(html_visit_graphviz, None))
    except ImportError:
        pass

    handlers = getattr(getattr(app, "registry", None), "translation_handlers", None)
    if isinstance(handlers, dict):
        html_handlers = handlers.get("html") or {}
        epub_handlers = handlers.setdefault("epub", {})
        for node_name, pair in html_handlers.items():
            epub_handlers.setdefault(node_name, pair)


def setup(app: Any) -> dict[str, Any]:
    """Register the book subtree inheritance, full-book outline, and EPUB 3 hooks with Sphinx."""
    if nodes is not None:
        app.add_node(PendingBookOutline, override=True)
    if BookOutlineDirective is not None:
        app.add_directive("book-outline", BookOutlineDirective, override=True)
    app.connect("builder-inited", _register_epub_graphviz)
    app.connect("source-read", filter_epub_book_sources)
    app.connect("source-read", inject_companion_tracks_toctree)
    app.connect("doctree-resolved", resolve_book_doctree)
    app.connect("doctree-resolved", _resolve_book_outline_nodes)
    app.connect("missing-reference", resolve_epub_missing_reference)
    app.connect("html-collect-pages", generate_book_outline_pages)
    app.connect("html-page-context", setup_book_page_context)
    app.add_js_file("js/book_outline.js")
    return {
        "version": "0.1",
        "parallel_read_safe": True,
        "parallel_write_safe": True,
    }
