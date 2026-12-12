"""Book Codex hierarchy, track, collection, apparatus, and folio-traceability compliance linter."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

_INFRA_DIRS = {
    ".git",
    ".doctrees",
    "_static",
    "_templates",
    "modules",
    "log",
    "about",
    "people",
    "usage",
    "demos",
    "studies",
    "sources",
    "bibliography",
    "concordance",
    "glossary",
    "tags",
    "categories",
    "types",
    "todos",
    "refs",
    "__pycache__",
}

_APPARATUS_FILES = ("bibliography.rst", "glossary.rst", "persons.rst", "people/index.rst")

_LEGACY_STEM_TRACK_RE = re.compile(
    r"^(.+)[-_](en|el|grc|la|de|fr|it|da|summary|notes|commentary)$"
)
_TRANSLATION_NOTES_RE = re.compile(r"^translation-notes-(.+)$")
_SPLIT_WORD_FOLIO_RE = re.compile(r"[A-Za-z\u00C0-\u024F\u0370-\u03FF]-\s*\n+\s*\.\.\s+folio::")
_DIRECTIVE_FOLIO_RE = re.compile(r"^\s*\.\.\s+folio::\s*(?:([\w.-]+):)?(\d{4})\b", re.MULTILINE)
_FOLIO_TOKEN_RE = re.compile(r"^(?:([\w.-]+):)?(\d{4})\b")
_LANG_TRACK_FILES = ("la.rst", "el.rst", "grc.rst", "de.rst", "fr.rst", "it.rst", "da.rst")

_CONTRIVED_OUTLINE_RE = re.compile(
    r"^(?:Proposition|Chapter|Section|Book)\s+Outline(?:\s*\([^)]*\))?\s*$",
    re.MULTILINE,
)
_BULLET_LINK_RE = re.compile(
    r"^\s*[-*]\s+.*?:(?:doc|ref):`([^`]+)`",
    re.MULTILINE,
)
_APPARATUS_LINK_TARGETS = {
    "bibliography",
    "sources",
    "concordance",
    "people",
    "persons",
    "glossary",
    "about",
    "log",
    "notes",
    "summary",
    "commentary",
}
_INLINE_ROLE_OR_CODE_RE = re.compile(
    r"``[^`]+``|:[A-Za-z0-9_+-]+:`[^`]+`|\.\.\s+[^\n]+"
)
_UNLINKED_EUCLID_RE = re.compile(
    r"(?:"
    r"\b(?:Euclid(?:'s)?|Euc\.|Elements|Elem\.)\s*(?:,\s*)?(?:Book\s+|Bk\.?\s+|B\.?\s+)?(?:[IVX]+|\d+)\s*[.,:]\s*(?:(?:Prop\.?|Pr\.?|Def\.?|Post\.?|Ax\.?|C\.\s*N\.?)\s*)?\d+\b"
    r"|\b(?:Euclid(?:'s)?|Euc\.|Elements|Elem\.)\s*,?\s*(?:Prop\.?|Pr\.?)\s*[IVX]+\.\s*\d+\b"
    r"|\(\s*(?:B\.|Bk\.|Book)\s*(?:[IVX]+|\d+)\.?\s*(?:pr\.|prop\.|def\.|post\.|ax\.)\s*\d+\.?\s*\)"
    r"|\(\s*(?:post|def|ax|c\.n)\.\s*\d+\.?\s*\)"
    r")",
    re.IGNORECASE,
)


def _is_historical_printed_toc(rel: str, meta: dict[str, str]) -> bool:
    """Return True when `rel` represents an authentic historical printed Table of Contents from the book."""
    low = rel.lower()
    if any(tok in low for tok in ("/contents/", "/table_of_contents/", "/toc/", "contents.rst")):
        return True
    if meta.get("type", "").strip().lower() in ("contents", "toc", "printed_toc"):
        return True
    return str(meta.get("historical_toc", "")).strip().lower() in ("true", "yes", "1")


def _has_contrived_toc_alongside_collection(rel: str, text: str, meta: dict[str, str]) -> bool:
    """Detect manual contrived Tables of Contents duplicating `.. collection::` on the same page."""
    if ".. collection::" not in text:
        return False
    if _is_historical_printed_toc(rel, meta):
        return False
    if rel.rsplit("/", 1)[-1] in ("notes.rst", "commentary.rst", "summary.rst"):
        return False
    if "toc-outline" in text or _CONTRIVED_OUTLINE_RE.search(text):
        return True

    # Count bullet items linking to non-apparatus targets
    non_apparatus_links = 0
    for m in _BULLET_LINK_RE.finditer(text):
        inner = m.group(1)
        m_tgt = re.search(r"<([^>]+)>", inner)
        tgt = (m_tgt.group(1) if m_tgt else inner).strip().strip("/").lower()
        base = tgt.removesuffix("/index").rsplit("/", 1)[-1]
        if base not in _APPARATUS_LINK_TARGETS and not tgt.startswith(("bibliography/", "sources/", "concordance/", "people/", "glossary/")):
            non_apparatus_links += 1
    if non_apparatus_links >= 4:
        return True

    return ".. list-table::" in text and len(re.findall(r":doc:`", text)) >= 4


def _find_unlinked_euclid_refs(text: str) -> list[str]:
    """Return plain-text Euclid references in `text` not already inside an RST role or directive."""
    cleaned = _INLINE_ROLE_OR_CODE_RE.sub(" ", text)
    # Strip frontmatter field-list lines and RST underlines
    body_lines = [
        ln for ln in cleaned.splitlines()
        if not ln.lstrip().startswith(":")
    ]
    body = "\n".join(body_lines)
    return [m.group(0).strip() for m in _UNLINKED_EUCLID_RE.finditer(body)]


def _extract_track_folios(text: str) -> tuple[set[str], set[str]]:
    """Extract ``(edition_prefixes, folio_ids)`` from ``:folios:``/``:folio:`` frontmatter and inline ``.. folio::``."""
    editions: set[str] = set()
    fids: set[str] = set()

    for ed, fid in _DIRECTIVE_FOLIO_RE.findall(text):
        if ed:
            editions.add(ed)
        fids.add(fid)

    meta = _peek_meta(text)
    raw_list = meta.get("folios", "")
    if raw_list:
        for tok in re.split(r"[,;]+", raw_list):
            m = _FOLIO_TOKEN_RE.match(tok.strip())
            if m:
                if m.group(1):
                    editions.add(m.group(1))
                fids.add(m.group(2))
    elif not fids and meta.get("folio"):
        m = _FOLIO_TOKEN_RE.match(meta["folio"].strip())
        if m:
            if m.group(1):
                editions.add(m.group(1))
            fids.add(m.group(2))

    return editions, fids


def _peek_meta(text: str) -> dict[str, str]:
    meta: dict[str, str] = {}
    for line in text.splitlines()[:35]:
        s = line.strip()
        if not s:
            continue
        if s.startswith(":") and ":" in s[1:]:
            k, v = s[1:].split(":", 1)
            meta[k.strip()] = v.strip()
        elif not s.startswith(".."):
            break
    return meta


@dataclass
class BookAuditReport:
    repo: str
    book_roots: list[str] = field(default_factory=list)
    non_english_first_tracks: list[dict[str, str]] = field(default_factory=list)
    legacy_track_filenames: list[str] = field(default_factory=list)
    nested_book_titles: list[str] = field(default_factory=list)
    duplicate_collection_toctree: list[str] = field(default_factory=list)
    contrived_toc_alongside_collection: list[str] = field(default_factory=list)
    duplicated_apparatus: list[str] = field(default_factory=list)
    redundant_track_lists_in_body: list[str] = field(default_factory=list)
    split_words_across_folios: list[str] = field(default_factory=list)
    track_folio_parity_mismatches: list[dict[str, Any]] = field(default_factory=list)
    non_book_embeds_in_tracks: list[str] = field(default_factory=list)
    missing_summaries: list[str] = field(default_factory=list)
    folio_layer_gaps: list[dict[str, Any]] = field(default_factory=list)
    unlinked_euclid_refs: list[dict[str, Any]] = field(default_factory=list)
    missing_card_excerpts: list[str] = field(default_factory=list)
    unaccounted_persons: list[dict[str, Any]] = field(default_factory=list)
    unaccounted_cites: list[dict[str, Any]] = field(default_factory=list)
    truncated_concordance_records: list[str] = field(default_factory=list)

    @property
    def issue_count(self) -> int:
        return (
            len(self.non_english_first_tracks)
            + len(self.legacy_track_filenames)
            + len(self.nested_book_titles)
            + len(self.duplicate_collection_toctree)
            + len(self.contrived_toc_alongside_collection)
            + len(self.duplicated_apparatus)
            + len(self.redundant_track_lists_in_body)
            + len(self.split_words_across_folios)
            + len(self.track_folio_parity_mismatches)
            + len(self.non_book_embeds_in_tracks)
        )

    @property
    def advisory_count(self) -> int:
        return len(self.missing_summaries) + len(self.folio_layer_gaps)

    @property
    def unlinked_euclid_ref_total(self) -> int:
        return sum(int(item.get("count", 0)) for item in self.unlinked_euclid_refs)

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["issue_count"] = self.issue_count
        payload["advisory_count"] = self.advisory_count
        payload["unlinked_euclid_ref_total"] = self.unlinked_euclid_ref_total
        return payload


def audit_repo_books(repo_root: Path) -> BookAuditReport:
    """Audit a repository's docsrc/ and resources/ against the canonical GEOMETOR Book Codex standard."""
    repo_root = Path(repo_root).resolve()
    report = BookAuditReport(repo=repo_root.name)
    docsrc = repo_root / "docsrc"
    if not docsrc.is_dir():
        return report

    # 1. Check apparatus duplication between docsrc root and book subdirectories
    root_app = {f for f in _APPARATUS_FILES if (docsrc / f).is_file()}
    v2_apparatus = False
    conc_meta_path = repo_root / "resources" / "concordance.json"
    if conc_meta_path.is_file():
        v2_apparatus = '"geometor.concordance.v2"' in conc_meta_path.read_text(encoding="utf-8", errors="ignore")
    for sub in sorted(docsrc.iterdir()):
        if not sub.is_dir() or sub.name.startswith(".") or sub.name in _INFRA_DIRS:
            continue
        for f in _APPARATUS_FILES:
            cand = sub / f
            if cand.is_file() and f in root_app:
                head = "\n".join(cand.read_text(encoding="utf-8", errors="ignore").splitlines()[:15])
                if ":assembled: true" in head or (v2_apparatus and f.endswith("/index.rst")):
                    continue
                report.duplicated_apparatus.append(f"{sub.name}/{f} (also at docsrc/{f})")

    conc_dir = docsrc / "concordance"
    if conc_dir.is_dir():
        for rec_rst in sorted(conc_dir.glob("*.rst")):
            if rec_rst.name == "index.rst":
                continue
            rec_txt = rec_rst.read_text(encoding="utf-8", errors="ignore")
            if re.search(r"…\s*$", rec_txt, re.MULTILINE):
                report.truncated_concordance_records.append(f"concordance/{rec_rst.name}")

    # 2. Discover :book_title: roots and inspect every RST file
    all_book_title_docs: list[str] = []
    rst_files = sorted(
        p
        for p in docsrc.rglob("*.rst")
        if not any(part.startswith(".") or part in _INFRA_DIRS for part in p.relative_to(docsrc).parts)
    )

    for p in rst_files:
        rel = p.relative_to(docsrc).as_posix()
        rel_no_ext = rel[:-4]
        try:
            text = p.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue

        meta = _peek_meta(text)
        stem = p.stem

        if "book_title" in meta and meta.get("type") != "book_title" and not stem.startswith("title-"):
            all_book_title_docs.append(rel_no_ext)

        # Non-English-first explicit :tracks:
        raw_tracks = meta.get("tracks", "")
        if raw_tracks and "|" in raw_tracks:
            labels = [seg.split(":", 1)[0].strip() for seg in raw_tracks.split("|") if ":" in seg]
            if "English" in labels and labels[0] != "English":
                report.non_english_first_tracks.append({"doc": rel_no_ext, "tracks": raw_tracks})

        # Legacy stem-based track filenames (e.g., prop_01-en, cap_01_it, translation-notes-caput-1)
        if _TRANSLATION_NOTES_RE.match(stem) or (
            _LEGACY_STEM_TRACK_RE.match(stem) and not stem.startswith("title-")
        ):
            report.legacy_track_filenames.append(rel_no_ext)

        # Redundant .. collection:: + .. toctree:: listing same local subdirs
        if ".. collection::" in text and ".. toctree::" in text:
            toc_matches = [
                m
                for m in re.findall(r"^\s+([\w.-]+/index)\s*$", text, re.MULTILINE)
                if m not in {"people/index", "sources/index", "bibliography/index", "concordance/index", "about/index", "log/index", "modules/index"}
            ]
            if toc_matches and ":docs:" not in text:
                report.duplicate_collection_toctree.append(rel_no_ext)

        # Contrived manual TOC duplicating .. collection:: (exempting authentic printed historical TOCs)
        if _has_contrived_toc_alongside_collection(rel, text, meta):
            report.contrived_toc_alongside_collection.append(rel_no_ext)

        # Plain-text Euclid references that should use canonical InterSphinx links to geometor/euclid
        if repo_root.name != "euclid":
            euclid_hits = _find_unlinked_euclid_refs(text)
            if euclid_hits:
                report.unlinked_euclid_refs.append(
                    {
                        "doc": rel_no_ext,
                        "count": len(euclid_hits),
                        "examples": euclid_hits[:3],
                    }
                )

        # Manual "Parallel Reading Tracks" heading duplicating header track switcher
        if re.search(r"^Parallel Reading Tracks\s*$", text, re.MULTILINE):
            report.redundant_track_lists_in_body.append(rel_no_ext)

        # Hyphenated word broken across `.. folio::` milestone
        if _SPLIT_WORD_FOLIO_RE.search(text):
            report.split_words_across_folios.append(rel_no_ext)

        # Embedded `<iframe` studio widgets inside primary book tracks (`index`, `la`, `el`, etc.)
        if (
            stem in ("index", "la", "el", "grc", "de", "fr", "it", "da")
            and (meta.get("layout") == "book" or "book_title" in meta)
            and "<iframe" in text.lower()
        ):
            report.non_book_embeds_in_tracks.append(rel_no_ext)

    # 3. Determine top-level vs nested :book_title: declarations
    all_book_title_docs.sort(key=lambda d: (d.count("/"), d))
    top_prefixes: list[str] = []
    for doc in all_book_title_docs:
        doc_dir = doc.removesuffix("/index")
        is_nested = any(doc_dir.startswith(pref + "/") for pref in top_prefixes if pref)
        if is_nested:
            report.nested_book_titles.append(doc)
        else:
            report.book_roots.append(doc)
            top_prefixes.append(doc_dir)

    # 4. Walk every folder inside discovered book subtrees for universal summary.rst & EN/original folio parity
    for book_root in report.book_roots:
        bdir = docsrc / (book_root.removesuffix("/index"))
        if not bdir.is_dir():
            continue
        all_dirs = [bdir] + sorted(
            d
            for d in bdir.rglob("*")
            if d.is_dir()
            and not any(part.startswith(".") or part in _INFRA_DIRS for part in d.relative_to(docsrc).parts)
        )
        for node_dir in all_dirs:
            idx_path = node_dir / "index.rst"
            if not idx_path.is_file():
                continue
            node_rel = node_dir.relative_to(docsrc).as_posix()
            if not (node_dir / "summary.rst").is_file():
                report.missing_summaries.append(node_rel)

            # Check EN vs. original-language folio provenance parity on leaf folders
            idx_text = idx_path.read_text(encoding="utf-8", errors="ignore")
            idx_meta = _peek_meta(idx_text)
            has_curated_excerpt = (
                any(
                    idx_meta.get(k)
                    for k in ("excerpt", "description", "card_description", "summary")
                )
                or ".. enunciation::" in idx_text
                or ".. summary::" in idx_text
            )
            if not has_curated_excerpt:
                report.missing_card_excerpts.append(node_rel)
            en_editions, en_folios = _extract_track_folios(idx_text)
            for lang_fn in _LANG_TRACK_FILES:
                lang_path = node_dir / lang_fn
                if not lang_path.is_file():
                    continue
                lang_text = lang_path.read_text(encoding="utf-8", errors="ignore")
                orig_editions, orig_folios = _extract_track_folios(lang_text)
                # Skip parity check when EN and original explicitly cite disjoint witness editions
                if en_editions and orig_editions and en_editions.isdisjoint(orig_editions):
                    continue
                if (en_folios or orig_folios) and en_folios != orig_folios:
                    report.track_folio_parity_mismatches.append(
                        {
                            "unit": node_rel,
                            "track": lang_fn[:-4],
                            "en_folios": sorted(en_folios),
                            "orig_folios": sorted(orig_folios),
                        }
                    )

    # 4b. Reference accountability when repo uses v2 source-first apparatus
    if v2_apparatus and report.book_roots:
        from .apparatus_assemble import (
            load_repo_apparatus_registry,
            scan_book_references,
        )

        for book_root in report.book_roots:
            b_slug = book_root.removesuffix("/index")
            b_path = docsrc / b_slug
            if not b_path.is_dir():
                continue
            b_reg = load_repo_apparatus_registry(repo_root, book_slug=b_slug)
            scan = scan_book_references(b_path, b_reg, book_slug=b_slug)
            for key, docs in scan["unaccounted_persons"].items():
                report.unaccounted_persons.append({"book": b_slug, "key": key, "docs": docs[:5]})
            for key, docs in scan["unaccounted_cites"].items():
                report.unaccounted_cites.append({"book": b_slug, "key": key, "docs": docs[:5]})

    # 5. Audit folio-layer traceability under resources/ for editions with 4-digit scans
    res_dir = repo_root / "resources"
    if res_dir.is_dir():
        from .folio_assemble import audit_edition_structure

        for ed_dir in sorted(res_dir.iterdir()):
            if not ed_dir.is_dir() or ed_dir.name.startswith(".") or ed_dir.name in ("pdfs", "sources"):
                continue
            has_scans = any(
                re.match(r"^\d{4}\.png$", p.name)
                for p in ed_dir.rglob("[0-9][0-9][0-9][0-9].png")
            )
            if not has_scans:
                continue
            st = audit_edition_structure(ed_dir)
            if not st["ok"]:
                report.folio_layer_gaps.append(
                    {
                        "edition": ed_dir.name,
                        "has_structure_map": st["has_structure_map"],
                        "total_scans": st["total_scans"],
                        "content_folios": st["content_folios"],
                        "unmapped_scans": len(st["unmapped_scans"]),
                        "missing_rst": len(st["missing_rst"]),
                        "stub_rst": len(st.get("stub_rst", [])),
                        "missing_notes": len(st["missing_notes"]),
                        "missing_graphic_json": len(st.get("missing_graphic_json", [])),
                        "missing_crops": len(st["missing_crops"]),
                        "missing_svgs": len(st["missing_svgs"]),
                    }
                )

    return report
