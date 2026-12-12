"""Source-first apparatus assembler for GEOMETOR Book Codices.

Implements a three-tier accountability pipeline across repositories:

1. **Common Source Registry (``resources/``)** — Canonical person, author-cited
   bibliography, and contemporary/subsequent concordance definitions stored once
   per repository (with optional per-book overrides in ``resources/<book>/``).
2. **Book-Scoped Registers (``docsrc/<book>/{people,bibliography,concordance}/``)** —
   Self-contained per-book record pages emitted strictly for the entities cited
   or scoped to that book, giving standalone Web and EPUB 3 editions complete
   clickable back-matter hubs.
3. **Website Top-Level Rollup (``docsrc/{people,bibliography,concordance}/``)** —
   Union directory across every book in the repository linking into each book's
   record pages as well as outbound sister GEOMETOR editions.
"""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from typing import Any

from .bibliography import _load_shelf_catalog_data
from .directives.collection import parse_year_sort_value

CONCORDANCE_SCHEMA_VERSION = "geometor.concordance.v2"
APPARATUS_DIR_NAMES = frozenset({"people", "bibliography", "concordance", "sources"})
_ROLE_PATTERN = re.compile(r":(person|cite):`([^`\n]+)`")


def _slug(raw: str) -> str:
    """Return a canonical kebab-case identifier."""
    return re.sub(r"[^a-z0-9]+", "-", (raw or "").lower()).strip("-")


def _ascii_fold_slug(raw: str) -> str:
    """Return an ASCII-folded kebab-case identifier."""
    folded = unicodedata.normalize("NFKD", raw or "").encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "-", folded.lower()).strip("-")


def _single_line(text: str) -> str:
    """Collapse internal newlines and repeated whitespace into a single trimmed line."""
    return re.sub(r"\s+", " ", (text or "")).strip()


def _load_json_dict(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _extract_year_fields(rec: dict[str, Any]) -> tuple[int | None, str]:
    raw_year = rec.get("year")
    raw_label = str(rec.get("year_label") or "").strip()
    if raw_year is None and raw_label:
        raw_year = raw_label
    parsed = parse_year_sort_value(raw_year)
    if parsed is None and raw_year is not None:
        m = re.search(r"(-?\d{1,4})", str(raw_year))
        if m:
            parsed = int(m.group(1))
    label = raw_label or (str(parsed) if parsed is not None else "")
    return parsed, label


def _extract_repo_from_url(url: str) -> str:
    m = re.search(r"geometor\.github\.io/([A-Za-z0-9_.-]+)|github\.com/geometor/([A-Za-z0-9_.-]+)", url or "", re.IGNORECASE)
    return (m.group(1) or m.group(2) or "").lower() if m else ""


def _resolve_card_ref(rec: dict[str, Any], shelf_entries: dict[str, dict[str, Any]]) -> str:
    explicit = str(rec.get("card_ref") or "").strip()
    if explicit:
        return explicit
    sister_repo = str(rec.get("sister_repo") or "").strip().lower()
    if not sister_repo:
        sister_repo = _extract_repo_from_url(str(rec.get("site_url") or ""))
    if not sister_repo:
        for locus in rec.get("target_loci") or ():
            if isinstance(locus, dict) and locus.get("repo"):
                sister_repo = str(locus["repo"]).strip().lower()
                break
    if not sister_repo:
        return ""
    shelf_item = shelf_entries.get(sister_repo)
    if isinstance(shelf_item, dict):
        works = shelf_item.get("works") or []
        if isinstance(works, list) and works and isinstance(works[0], dict):
            w_path = str(works[0].get("path") or works[0].get("slug") or "").strip().strip("/")
            if w_path:
                doc_target = w_path if w_path.endswith("/index") else f"{w_path}/index"
                return f"{sister_repo}:{doc_target}"
    return ""


def _index_aliases(entries: dict[str, dict[str, Any]], slug: str, rec: dict[str, Any], extra: list[str], lookup: dict[str, str]) -> None:
    candidates = [slug, *extra]
    for raw_k in candidates:
        if not raw_k:
            continue
        for k in (_slug(raw_k), _ascii_fold_slug(raw_k)):
            if k and k not in lookup:
                lookup[k] = slug
    entries[slug] = rec


def load_repo_apparatus_registry(repo_root: Path, book_slug: str | None = None) -> dict[str, Any]:
    """Load merged common + optional book-scoped registries under ``resources/``.

    Bibliography entries stay strictly scoped to works cited by the author;
    concordance entries hold contemporary or subsequent cross-corpus dialogue.
    """
    res_dir = repo_root / "resources"
    docsrc_dir = repo_root / "docsrc"
    _, shelf_entries = _load_shelf_catalog_data(docsrc_dir)

    raw_persons = dict(_load_json_dict(res_dir / "persons.json"))
    raw_citations = dict(_load_json_dict(res_dir / "citations.json"))
    raw_conc = dict(_load_json_dict(res_dir / "concordance.json"))

    if book_slug:
        bdir = res_dir / book_slug
        if not raw_persons:
            raw_persons.update(_load_json_dict(bdir / "persons.json"))
        if not raw_citations:
            raw_citations.update(_load_json_dict(bdir / "citations.json"))
        b_conc = _load_json_dict(bdir / "concordance.json")
        if b_conc:
            for k in ("works", "propositions"):
                if k in b_conc and isinstance(b_conc[k], list):
                    raw_conc[k] = [*raw_conc.get(k, []), *b_conc[k]]

    persons: dict[str, dict[str, Any]] = {}
    person_lookup: dict[str, str] = {}
    for raw_key, val in raw_persons.items():
        if not isinstance(val, dict):
            continue
        slug = _ascii_fold_slug(raw_key) or _slug(raw_key)
        aliases = [raw_key, str(val.get("name") or ""), *(val.get("aliases") or [])]
        rec = dict(val)
        rec["slug"] = slug
        rec["card_ref"] = _resolve_card_ref(rec, shelf_entries)
        _index_aliases(persons, slug, rec, aliases, person_lookup)

    bibliography: dict[str, dict[str, Any]] = {}
    bib_lookup: dict[str, str] = {}
    concordance: dict[str, dict[str, Any]] = {}
    conc_lookup: dict[str, str] = {}

    for raw_key, val in raw_citations.items():
        if not isinstance(val, dict):
            continue
        reg = str(val.get("register") or "bibliography").strip().lower()
        slug = _ascii_fold_slug(str(val.get("slug") or raw_key)) or _slug(raw_key)
        cit_key = str(val.get("citation_key") or raw_key).strip()
        aliases = [raw_key, cit_key, str(val.get("work") or ""), str(val.get("title") or ""), *(val.get("aliases") or [])]
        rec = dict(val)
        rec["slug"] = slug
        rec["citation_key"] = cit_key
        rec["card_ref"] = _resolve_card_ref(rec, shelf_entries)
        if reg == "concordance":
            _index_aliases(concordance, slug, rec, aliases, conc_lookup)
        else:
            _index_aliases(bibliography, slug, rec, aliases, bib_lookup)

    raw_works = raw_conc.get("works") if isinstance(raw_conc.get("works"), list) else []
    for item in raw_works:
        if not isinstance(item, dict):
            continue
        raw_id = str(item.get("slug") or item.get("citation_key") or "").strip()
        if not raw_id:
            continue
        slug = _ascii_fold_slug(raw_id) or _slug(raw_id)
        cit_key = str(item.get("citation_key") or slug.replace("-", "_")).strip()
        aliases = [raw_id, cit_key, *(item.get("aliases") or [])]
        rec = dict(item)
        rec["slug"] = slug
        rec["citation_key"] = cit_key
        rec["card_ref"] = _resolve_card_ref(rec, shelf_entries)
        _index_aliases(concordance, slug, rec, aliases, conc_lookup)

    propositions = raw_conc.get("propositions") if isinstance(raw_conc.get("propositions"), list) else []
    return {
        "schema_version": str(raw_conc.get("schema_version") or ""),
        "persons": persons,
        "person_lookup": person_lookup,
        "bibliography": bibliography,
        "bib_lookup": bib_lookup,
        "concordance": concordance,
        "conc_lookup": conc_lookup,
        "propositions": [p for p in propositions if isinstance(p, dict)],
    }


def _match_lookup(raw_target: str, lookup: dict[str, str], *, allow_prefix: bool = False) -> str | None:
    for cand in dict.fromkeys((_slug(raw_target), _ascii_fold_slug(raw_target))):
        if not cand:
            continue
        if cand in lookup:
            return lookup[cand]
    if allow_prefix:
        cands = [c for c in dict.fromkeys((_slug(raw_target), _ascii_fold_slug(raw_target))) if c]
        best_stem = ""
        best_slug: str | None = None
        for key, canonical_slug in lookup.items():
            if any(c.startswith(f"{key}-") for c in cands) and len(key) > len(best_stem):
                best_stem = key
                best_slug = canonical_slug
        return best_slug
    return None


def scan_book_references(book_dir: Path, registry: dict[str, Any], *, book_slug: str = "") -> dict[str, Any]:
    """Scan all non-apparatus RST files in ``book_dir`` for reference accountability."""
    referenced_persons: dict[str, list[str]] = {}
    referenced_cites: dict[str, list[str]] = {}
    matched_persons: set[str] = set()
    matched_bib: set[str] = set()
    matched_concordance: set[str] = set()
    unaccounted_persons: dict[str, list[str]] = {}
    unaccounted_cites: dict[str, list[str]] = {}

    if book_dir.is_dir():
        for rst_file in sorted(book_dir.rglob("*.rst")):
            rel_parts = rst_file.relative_to(book_dir).parts
            if any(part.startswith(".") or part in APPARATUS_DIR_NAMES for part in rel_parts):
                continue
            rel_doc = rst_file.relative_to(book_dir).as_posix()
            text = rst_file.read_text(encoding="utf-8", errors="ignore")
            for role_name, inner in _ROLE_PATTERN.findall(text):
                m_t = re.search(r"<([^>]+)>\s*$", inner.strip())
                raw_target = (m_t.group(1) if m_t else inner).strip()
                if not raw_target:
                    continue
                if role_name == "person":
                    referenced_persons.setdefault(raw_target, [])
                    if rel_doc not in referenced_persons[raw_target]:
                        referenced_persons[raw_target].append(rel_doc)
                    hit = _match_lookup(raw_target, registry["person_lookup"], allow_prefix=False)
                    if hit:
                        matched_persons.add(hit)
                    else:
                        unaccounted_persons.setdefault(raw_target, [])
                        if rel_doc not in unaccounted_persons[raw_target]:
                            unaccounted_persons[raw_target].append(rel_doc)
                else:
                    referenced_cites.setdefault(raw_target, [])
                    if rel_doc not in referenced_cites[raw_target]:
                        referenced_cites[raw_target].append(rel_doc)
                    bib_hit = _match_lookup(raw_target, registry["bib_lookup"], allow_prefix=True)
                    conc_hit = _match_lookup(raw_target, registry["conc_lookup"], allow_prefix=True)
                    if bib_hit:
                        matched_bib.add(bib_hit)
                    if conc_hit:
                        matched_concordance.add(conc_hit)
                    if not bib_hit and not conc_hit:
                        unaccounted_cites.setdefault(raw_target, [])
                        if rel_doc not in unaccounted_cites[raw_target]:
                            unaccounted_cites[raw_target].append(rel_doc)

    # Also include records explicitly scoped to this book via `"books": [...]`
    if book_slug:
        for slug, rec in registry["persons"].items():
            if book_slug in (rec.get("books") or ()):
                matched_persons.add(slug)
        for slug, rec in registry["bibliography"].items():
            if book_slug in (rec.get("books") or ()):
                matched_bib.add(slug)
        for slug, rec in registry["concordance"].items():
            if book_slug in (rec.get("books") or ()):
                matched_concordance.add(slug)

    return {
        "referenced_persons": referenced_persons,
        "referenced_cites": referenced_cites,
        "matched_persons": sorted(matched_persons),
        "matched_bib": sorted(matched_bib),
        "matched_concordance": sorted(matched_concordance),
        "unaccounted_persons": {k: v for k, v in sorted(unaccounted_persons.items())},
        "unaccounted_cites": {k: v for k, v in sorted(unaccounted_cites.items())},
    }


def _render_person_rst(
    slug: str,
    rec: dict[str, Any],
    *,
    anchor_prefix: str = "",
    book_slug: str = "",
    appears_in_books: list[tuple[str, str]] | None = None,
) -> str:
    name = str(rec.get("name") or slug.replace("-", " ").title()).strip()
    dates = str(rec.get("dates") or "").strip()
    role = _single_line(str(rec.get("role") or ""))
    bio = str(rec.get("bio") or "").strip()
    site_url = str(rec.get("site_url") or "").strip()
    github_url = str(rec.get("github_url") or "").strip()
    card_ref = str(rec.get("card_ref") or "").strip()
    book_notes = rec.get("book_notes") if isinstance(rec.get("book_notes"), dict) else {}
    book_note = str(book_notes.get(book_slug) or "").strip() if book_slug else ""

    death_year = rec.get("death_year")
    if death_year is None and dates:
        m_d = re.findall(r"(\d{3,4})\s*(BCE|BC)?", dates, re.IGNORECASE)
        if m_d:
            yr_num = int(m_d[-1][0])
            death_year = -yr_num if m_d[-1][1] else yr_num
    death_label = str(rec.get("death_label") or "").strip()
    if not death_label and dates:
        death_label = re.split(r"[–—-]", dates)[-1].strip()

    lines = [":type: person", ":assembled: true"]
    if book_slug:
        lines.append(":layout: book")
    if death_year is not None:
        lines.append(f":death_year: {death_year}")
    if death_label:
        lines.append(f":death_label: {death_label}")
    if dates:
        lines.append(f":lifespan: {dates}")
    if card_ref:
        lines.append(f":card_ref: {card_ref}")
    if site_url:
        lines.append(f":site_url: {site_url}")
    if github_url:
        lines.append(f":github_url: {github_url}")
    excerpt_txt = _single_line(str(rec.get("excerpt") or role or bio))
    if excerpt_txt:
        lines.append(f":excerpt: {excerpt_txt}")

    title_line = name
    underline = "=" * max(len(title_line), 4)
    seen_anchors: set[str] = {slug}
    lines.extend(["", f".. _{anchor_prefix}person-{slug}:"])
    for alias in rec.get("aliases") or ():
        alias_str = str(alias).strip()
        a_slug = _ascii_fold_slug(alias_str)
        if a_slug and a_slug not in seen_anchors and " " not in alias_str:
            seen_anchors.add(a_slug)
            lines.append(f".. _{anchor_prefix}person-{a_slug}:")
    lines.extend(["", title_line, underline, ""])

    if role:
        lines.extend([f"*{role}*", ""])
    if bio:
        lines.extend([bio, ""])
    if book_note and book_note != bio:
        lines.extend([book_note, ""])
    if appears_in_books:
        book_links = ", ".join(f":doc:`{b_title} </{b_slug}/people/{slug}>`" for b_slug, b_title in appears_in_books)
        lines.extend([f"* **In This Edition**: {book_links}", ""])
    if site_url:
        lines.append(f"* **GEOMETOR Website**: `{name} <{site_url}>`_")
    if github_url:
        lines.append(f"* **GitHub Repository**: `{github_url} <{github_url}>`_")
    if site_url or github_url:
        lines.append("")

    lines.extend([".. backlinks::", ""])
    return "\n".join(lines).rstrip() + "\n"


def _format_target_locus_rst(item: Any) -> str:
    if isinstance(item, str):
        return item.strip()
    if not isinstance(item, dict):
        return ""
    repo = str(item.get("repo") or "").strip().lower()
    doc = str(item.get("doc") or "index").strip().lstrip("/")
    anchor = str(item.get("anchor") or "").strip()
    label = str(item.get("label") or item.get("locus") or f"{repo}:{doc}").strip()
    note = str(item.get("note") or "").strip()
    if repo and anchor:
        link = f":external+{repo}:ref:`{label} <{anchor}>`"
    elif repo:
        link = f":external+{repo}:doc:`{label} <{doc}>`"
    else:
        link = label
    return f"{link} — {note}" if note else link


def _render_work_rst(
    slug: str,
    rec: dict[str, Any],
    *,
    register: str,
    anchor_prefix: str = "",
    book_slug: str = "",
    appears_in_books: list[tuple[str, str]] | None = None,
) -> str:
    author = str(rec.get("author") or "").strip()
    title = str(rec.get("title") or rec.get("work") or slug.replace("-", " ").title()).strip()
    cit_key = str(rec.get("citation_key") or slug.replace("-", "_")).strip()
    year_int, year_label = _extract_year_fields(rec)
    edition_year = rec.get("edition_year")
    place = str(rec.get("place") or "").strip()
    publisher = str(rec.get("publisher") or "").strip()
    locus = str(rec.get("locus") or "").strip()
    card_ref = str(rec.get("card_ref") or "").strip()
    site_url = str(rec.get("site_url") or "").strip()

    era = str(rec.get("relation_era") or "").strip().lower()
    if register == "bibliography":
        kinds = "Authorial Reference"
    elif era == "contemporary":
        kinds = "Contemporary Dialogue"
    else:
        kinds = "Subsequent Lineage"

    book_notes = rec.get("book_notes") if isinstance(rec.get("book_notes"), dict) else {}
    book_note = str(book_notes.get(book_slug) or "").strip() if book_slug else ""
    why_text = (book_note or str(rec.get("why") or rec.get("context") or "")).strip()
    desc = _single_line(
        str(rec.get("description") or "")
        or (f"{author} ({year_label}) — {title}. {why_text}".strip() if author and year_label else f"{title}. {why_text}".strip())
    )

    lines = [":type: reference", ":assembled: true"]
    if book_slug:
        lines.append(":layout: book")
    if year_int is not None:
        lines.append(f":year: {year_int}")
    if year_label:
        lines.append(f":year_label: {year_label}")
    if edition_year is not None:
        lines.append(f":edition_year: {edition_year}")
    if author:
        lines.append(f":author: {author}")
    if place:
        lines.append(f":place: {place}")
    if publisher:
        lines.append(f":publisher: {publisher}")
    if card_ref:
        lines.append(f":card_ref: {card_ref}")
    if site_url:
        lines.append(f":site_url: {site_url}")
    lines.append(f":kinds: {kinds}")
    lines.append(f":citation_key: {cit_key}")
    if desc:
        lines.append(f":description: {desc}")

    heading = f"{author} ({year_label}) — {title}" if author and year_label else (f"{author} — {title}" if author else title)
    underline = "=" * max(len(heading), 4)

    seen_anchors: set[str] = {slug}
    anchors = [f".. _{anchor_prefix}cite-{slug}:"]
    for alias in (cit_key, *(rec.get("aliases") or ())):
        alias_str = str(alias).strip()
        a_slug = _ascii_fold_slug(alias_str)
        if a_slug and a_slug not in seen_anchors and " " not in alias_str:
            seen_anchors.add(a_slug)
            anchors.append(f".. _{anchor_prefix}cite-{a_slug}:")

    lines.extend(["", *anchors, "", heading, underline, ""])
    if author:
        lines.append(f"**Author:** {author}  ")
    lines.append(f"**Citation Key:** ``{cit_key}``  ")
    if locus:
        lines.append(f"**Publication / Locus:** {locus}")
    elif place or publisher:
        imprint = ", ".join(p for p in (place, publisher) if p)
        lines.append(f"**Imprint:** {imprint}")
    lines.append("")

    if why_text:
        lines.extend([why_text, ""])

    loci = [_format_target_locus_rst(it) for it in (rec.get("target_loci") or ())]
    loci = [entry for entry in loci if entry]
    if loci:
        lines.append("**Cross-Corpus Loci:**")
        lines.append("")
        for entry in loci:
            lines.append(f"* {entry}")
        lines.append("")

    if appears_in_books:
        book_links = ", ".join(f":doc:`{b_title} </{b_slug}/{register}/{slug}>`" for b_slug, b_title in appears_in_books)
        lines.extend([f"* **In This Edition**: {book_links}", ""])

    lines.extend([".. citation-formats::", "", ".. backlinks::", ""])
    return "\n".join(lines).rstrip() + "\n"


def _render_proposition_concordance_rst(rows: list[dict[str, Any]]) -> list[str]:
    """Render compact <=4-column overview plus detailed blocks (EPUB & PDF safe)."""
    if not rows:
        return []
    out = [
        "Proposition & Invariant Concordance",
        "-----------------------------------",
        "",
        ".. list-table:: Cross-Corpus Proposition Overview",
        "   :header-rows: 1",
        "   :widths: 20 35 25 20",
        "",
        "   * - Locus",
        "     - Proposition / Topic",
        "     - Sister Works",
        "     - Constructive Basis",
    ]
    for row in rows:
        locus = _single_line(str(row.get("locus_label") or row.get("locus") or row.get("id") or ""))
        topic = _single_line(str(row.get("title") or row.get("topic") or ""))
        loci_links = []
        for sl in row.get("sister_links") or ():
            if isinstance(sl, dict) and sl.get("repo"):
                repo = str(sl["repo"]).strip()
                doc = str(sl.get("doc") or "index").strip()
                lbl = _single_line(str(sl.get("locus") or repo))
                loci_links.append(f":external+{repo}:doc:`{lbl} <{doc}>`")
            elif isinstance(sl, str):
                loci_links.append(sl)
        sisters_str = "; ".join(loci_links) or "—"
        basis = _single_line(str(row.get("algebraic_field") or row.get("basis") or "—"))
        out.extend([
            f"   * - {locus}",
            f"     - {topic}",
            f"     - {sisters_str}",
            f"     - {basis}",
        ])
    out.append("")
    for row in rows:
        summary = str(row.get("summary") or "").strip()
        if not summary:
            continue
        title = _single_line(str(row.get("title") or row.get("topic") or row.get("id") or ""))
        locus = _single_line(str(row.get("locus_label") or row.get("locus") or ""))
        head = f"{locus} — {title}" if locus else title
        out.extend([head, "^" * max(len(head), 4), "", summary, ""])
    return out


def _render_register_index_rst(
    register: str,
    *,
    book_slug: str = "",
    book_title: str = "",
    propositions: list[dict[str, Any]] | None = None,
) -> str:
    anchor_pref = f"{book_slug}-" if book_slug else ""
    if register == "people":
        title = "Biographical Register" if book_slug else "People"
        nav_title = "People"
        rubric = (
            f"Geometers, Astronomers, Translators & Authorities in {book_title}"
            if book_slug
            else "Searchable Prosopographical Directory"
        )
        intro = (
            "Persons named or referenced across this volume. Every record links directly from "
            "the reading text and lists occurrences in this book alongside its place in the "
            "GEOMETOR Library."
        )
        directive = ".. people-directory::\n   :sort: death_year"
        order = "10"
        anchor = f"{anchor_pref}persons"
    elif register == "bibliography":
        title = "Bibliography"
        nav_title = "Bibliography"
        rubric = "Authorial Sources & Works Cited"
        intro = (
            "Works directly cited or invoked by the author himself in this treatise. "
            "For contemporary or subsequent commentaries engaging with this work, see "
            ":doc:`Concordance <../concordance/index>`."
        )
        directive = ".. reference-directory::\n   :sort: year"
        order = "12"
        anchor = f"{anchor_pref}bibliography"
    else:
        title = "Concordance"
        nav_title = "Concordance"
        rubric = "Contemporary & Subsequent Cross-Corpus Dialogue"
        intro = (
            "Contemporary treatises and subsequent commentaries, proofs, and extensions "
            "engaging with this work across the GEOMETOR Library—explaining who wrote about "
            "this book, where the text resides, and why."
        )
        directive = ".. reference-directory::\n   :sort: year"
        order = "14"
        anchor = f"{anchor_pref}concordance"

    lines: list[str] = [":assembled: true"]
    if book_slug:
        lines.extend([":layout: book", ":type: apparatus", f":title: {title}", f":nav_title: {nav_title}", f":breadcrumb_title: {title}"])
    else:
        lines.extend([":navigation: header", f":order: {order}", f":nav_title: {nav_title}", f":breadcrumb_title: {title}"])

    lines.extend(["", f".. _{anchor}:", "", title, "=" * max(len(title), 4), "", f".. rubric:: {rubric}", "", intro, ""])
    if register == "concordance" and propositions:
        lines.extend(_render_proposition_concordance_rst(propositions))
        lines.extend(["Works in Dialogue", "------------------", ""])
    lines.extend([directive, ""])
    return "\n".join(lines).rstrip() + "\n"


def _write_if_changed(path: Path, content: str, *, write: bool) -> bool:
    existing = path.read_text(encoding="utf-8", errors="ignore") if path.is_file() else None
    if existing == content:
        return False
    if write:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    return True


def _prune_stale_assembled(dir_path: Path, keep_names: set[str], *, write: bool) -> list[str]:
    pruned: list[str] = []
    if not dir_path.is_dir():
        return pruned
    for p in sorted(dir_path.glob("*.rst")):
        if p.name in keep_names:
            continue
        head = "\n".join(p.read_text(encoding="utf-8", errors="ignore").splitlines()[:25])
        if ":assembled: true" in head:
            pruned.append(p.name)
            if write:
                p.unlink()
    return pruned


def _sync_book_root_toctree(book_dir: Path, registers: list[str], *, write: bool) -> bool:
    idx_path = book_dir / "index.rst"
    if not idx_path.is_file():
        return False
    orig = idx_path.read_text(encoding="utf-8", errors="ignore")
    needed = [f"{reg}/index" for reg in registers]
    existing_lines = {ln.strip() for ln in orig.splitlines()}
    missing = [entry for entry in needed if entry not in existing_lines]
    if not missing:
        return False

    hidden_m = re.search(r"(\.\.\s+toctree::\s*\n(?:[ \t]+:[^\n]+\n)*)", orig)
    updated = orig
    # Prefer appending to a trailing Back Matter / hidden toctree if present
    hidden_matches = list(re.finditer(r"(\.\.\s+toctree::\s*\n[ \t]+:hidden:[^\n]*\n(?:[ \t]+:[^\n]+\n)*)", orig))
    if hidden_matches:
        m_last = hidden_matches[-1]
        # Find end of this toctree block
        lines = orig.splitlines()
        start_idx = orig[: m_last.end()].count("\n")
        end_idx = start_idx
        while end_idx < len(lines) and (not lines[end_idx].strip() or lines[end_idx].startswith(("   ", "\t"))):
            end_idx += 1
        while end_idx > start_idx and not lines[end_idx - 1].strip():
            end_idx -= 1
        new_lines = [*lines[:end_idx], *(f"   {e}" for e in missing), *lines[end_idx:]]
        updated = "\n".join(new_lines).rstrip() + "\n"
    elif hidden_m:
        append_block = "\n.. toctree::\n   :hidden:\n   :maxdepth: 1\n   :caption: Back Matter\n\n" + "\n".join(f"   {e}" for e in missing) + "\n"
        updated = orig.rstrip() + "\n" + append_block
    else:
        append_block = "\n.. toctree::\n   :hidden:\n   :maxdepth: 1\n   :caption: Back Matter\n\n" + "\n".join(f"   {e}" for e in missing) + "\n"
        updated = orig.rstrip() + "\n" + append_block

    if updated != orig:
        if write:
            idx_path.write_text(updated, encoding="utf-8")
        return True
    return False


def _discover_book_roots(docsrc_dir: Path) -> list[tuple[str, str]]:
    """Return sorted ``(book_slug, book_title)`` pairs for top-level `:book_title:` books."""
    if not docsrc_dir.is_dir():
        return []
    found: list[tuple[str, str]] = []
    for idx_path in sorted(docsrc_dir.iterdir()):
        if not idx_path.is_dir() or idx_path.name.startswith(".") or idx_path.name in {"people", "bibliography", "concordance", "sources", "about", "log", "modules", "usage", "demos", "studies", "todos", "_static", "_templates"}:
            continue
        root_rst = idx_path / "index.rst"
        if not root_rst.is_file():
            continue
        head = "\n".join(root_rst.read_text(encoding="utf-8", errors="ignore").splitlines()[:35])
        if ":book_title:" not in head and ":layout: book" not in head:
            continue
        m_t = re.search(r"^:book_title:\s*(.+)$", head, re.MULTILINE)
        m_n = re.search(r"^:nav_title:\s*(.+)$", head, re.MULTILINE)
        b_title = (m_t or m_n).group(1).strip() if (m_t or m_n) else idx_path.name.replace("_", " ").title()
        found.append((idx_path.name, b_title))
    return found


def assemble_book_apparatus(
    repo_root: Path | str,
    book_slug: str,
    book_title: str = "",
    *,
    registry: dict[str, Any] | None = None,
    write: bool = True,
) -> dict[str, Any]:
    """Assemble book-scoped ``people/``, ``bibliography/``, and ``concordance/`` inside ``docsrc/<book>/``."""
    root = Path(repo_root).expanduser().resolve()
    docsrc = root / "docsrc"
    book_dir = docsrc / book_slug
    reg = registry if registry is not None else load_repo_apparatus_registry(root, book_slug=book_slug)
    if not book_title:
        for bs, bt in _discover_book_roots(docsrc):
            if bs == book_slug:
                book_title = bt
                break
        if not book_title:
            book_title = book_slug.replace("_", " ").title()

    scan = scan_book_references(book_dir, reg, book_slug=book_slug)
    diffs: list[str] = []
    emitted_registers: list[str] = []

    book_props = [
        p
        for p in reg["propositions"]
        if not p.get("book") or str(p.get("book")) == book_slug
    ]

    reg_specs = (
        ("people", scan["matched_persons"], reg["persons"]),
        ("bibliography", scan["matched_bib"], reg["bibliography"]),
        ("concordance", scan["matched_concordance"], reg["concordance"]),
    )

    for reg_name, slugs, store in reg_specs:
        target_dir = book_dir / reg_name
        if not slugs and not (reg_name == "concordance" and book_props):
            for p_name in _prune_stale_assembled(target_dir, set(), write=write):
                diffs.append(f"prune:{book_slug}/{reg_name}/{p_name}")
            continue
        emitted_registers.append(reg_name)
        keep: set[str] = {"index.rst"}
        idx_content = _render_register_index_rst(
            reg_name,
            book_slug=book_slug,
            book_title=book_title,
            propositions=book_props if reg_name == "concordance" else None,
        )
        if _write_if_changed(target_dir / "index.rst", idx_content, write=write):
            diffs.append(f"{book_slug}/{reg_name}/index.rst")

        for slug in slugs:
            rec = store.get(slug)
            if not rec:
                continue
            fname = f"{slug}.rst"
            keep.add(fname)
            if reg_name == "people":
                rst_txt = _render_person_rst(slug, rec, anchor_prefix=f"{book_slug}-", book_slug=book_slug)
            else:
                rst_txt = _render_work_rst(
                    slug,
                    rec,
                    register=reg_name,
                    anchor_prefix=f"{book_slug}-",
                    book_slug=book_slug,
                )
            if _write_if_changed(target_dir / fname, rst_txt, write=write):
                diffs.append(f"{book_slug}/{reg_name}/{fname}")

        for p_name in _prune_stale_assembled(target_dir, keep, write=write):
            diffs.append(f"prune:{book_slug}/{reg_name}/{p_name}")

    if emitted_registers and _sync_book_root_toctree(book_dir, emitted_registers, write=write):
        diffs.append(f"{book_slug}/index.rst")

    return {
        "book": book_slug,
        "book_title": book_title,
        "registers": emitted_registers,
        "matched": {
            "people": scan["matched_persons"],
            "bibliography": scan["matched_bib"],
            "concordance": scan["matched_concordance"],
        },
        "counts": {
            "people": len(scan["matched_persons"]),
            "bibliography": len(scan["matched_bib"]),
            "concordance": len(scan["matched_concordance"]),
            "propositions": len(book_props),
        },
        "unaccounted_persons": scan["unaccounted_persons"],
        "unaccounted_cites": scan["unaccounted_cites"],
        "diffs": diffs,
    }


def assemble_repo_apparatus(
    repo_root: Path | str,
    *,
    book_slugs: list[str] | None = None,
    write: bool = True,
) -> dict[str, Any]:
    """Assemble book-scoped registers for every book and emit the top-level site union rollup."""
    root = Path(repo_root).expanduser().resolve()
    docsrc = root / "docsrc"
    discovered = _discover_book_roots(docsrc)
    if book_slugs:
        wanted = set(book_slugs)
        targets = [(bs, bt) for bs, bt in discovered if bs in wanted]
    else:
        targets = discovered

    base_reg = load_repo_apparatus_registry(root)
    per_book: list[dict[str, Any]] = []
    diffs: list[str] = []

    union_people: dict[str, list[tuple[str, str]]] = {}
    union_bib: dict[str, list[tuple[str, str]]] = {}
    union_conc: dict[str, list[tuple[str, str]]] = {}
    merged_stores = {
        "people": dict(base_reg["persons"]),
        "bibliography": dict(base_reg["bibliography"]),
        "concordance": dict(base_reg["concordance"]),
    }

    for b_slug, b_title in targets:
        book_reg = load_repo_apparatus_registry(root, book_slug=b_slug)
        merged_stores["people"].update(book_reg["persons"])
        merged_stores["bibliography"].update(book_reg["bibliography"])
        merged_stores["concordance"].update(book_reg["concordance"])

        res = assemble_book_apparatus(root, b_slug, b_title, registry=book_reg, write=write)
        per_book.append(res)
        diffs.extend(res["diffs"])

        matched = res["matched"]
        for s in matched["people"]:
            union_people.setdefault(s, []).append((b_slug, b_title))
        for s in matched["bibliography"]:
            union_bib.setdefault(s, []).append((b_slug, b_title))
        for s in matched["concordance"]:
            union_conc.setdefault(s, []).append((b_slug, b_title))

    rollup_specs = (
        ("people", union_people, merged_stores["people"]),
        ("bibliography", union_bib, merged_stores["bibliography"]),
        ("concordance", union_conc, merged_stores["concordance"]),
    )
    for reg_name, union_map, store in rollup_specs:
        top_dir = docsrc / reg_name
        if not union_map and not (reg_name == "concordance" and base_reg["propositions"]):
            for p_name in _prune_stale_assembled(top_dir, set(), write=write):
                diffs.append(f"prune:{reg_name}/{p_name}")
            continue
        keep: set[str] = {"index.rst"}
        idx_content = _render_register_index_rst(
            reg_name,
            propositions=base_reg["propositions"] if reg_name == "concordance" else None,
        )
        if _write_if_changed(top_dir / "index.rst", idx_content, write=write):
            diffs.append(f"{reg_name}/index.rst")

        for slug, books_list in sorted(union_map.items()):
            rec = store.get(slug)
            if not rec:
                continue
            fname = f"{slug}.rst"
            keep.add(fname)
            if reg_name == "people":
                txt = _render_person_rst(slug, rec, anchor_prefix="", appears_in_books=books_list)
            else:
                txt = _render_work_rst(
                    slug,
                    rec,
                    register=reg_name,
                    anchor_prefix="",
                    appears_in_books=books_list,
                )
            if _write_if_changed(top_dir / fname, txt, write=write):
                diffs.append(f"{reg_name}/{fname}")

        for p_name in _prune_stale_assembled(top_dir, keep, write=write):
            diffs.append(f"prune:{reg_name}/{p_name}")

    return {
        "ok": len(diffs) == 0 if not write else True,
        "books": per_book,
        "rollup_counts": {
            "people": len(union_people),
            "bibliography": len(union_bib),
            "concordance": len(union_conc),
        },
        "diffs": diffs,
    }
