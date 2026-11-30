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
    duplicated_apparatus: list[str] = field(default_factory=list)
    redundant_track_lists_in_body: list[str] = field(default_factory=list)
    split_words_across_folios: list[str] = field(default_factory=list)
    track_folio_parity_mismatches: list[dict[str, Any]] = field(default_factory=list)
    non_book_embeds_in_tracks: list[str] = field(default_factory=list)
    missing_summaries: list[str] = field(default_factory=list)
    folio_layer_gaps: list[dict[str, Any]] = field(default_factory=list)

    @property
    def issue_count(self) -> int:
        return (
            len(self.non_english_first_tracks)
            + len(self.legacy_track_filenames)
            + len(self.nested_book_titles)
            + len(self.duplicate_collection_toctree)
            + len(self.duplicated_apparatus)
            + len(self.redundant_track_lists_in_body)
            + len(self.split_words_across_folios)
            + len(self.track_folio_parity_mismatches)
            + len(self.non_book_embeds_in_tracks)
        )

    @property
    def advisory_count(self) -> int:
        return len(self.missing_summaries) + len(self.folio_layer_gaps)

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["issue_count"] = self.issue_count
        payload["advisory_count"] = self.advisory_count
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
    for sub in sorted(docsrc.iterdir()):
        if not sub.is_dir() or sub.name.startswith(".") or sub.name in _INFRA_DIRS:
            continue
        for f in _APPARATUS_FILES:
            if (sub / f).is_file() and f in root_app:
                report.duplicated_apparatus.append(f"{sub.name}/{f} (also at docsrc/{f})")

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
                if m not in {"people/index", "sources/index", "about/index", "log/index", "modules/index"}
            ]
            if toc_matches and ":docs:" not in text:
                report.duplicate_collection_toctree.append(rel_no_ext)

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
                        "missing_notes": len(st["missing_notes"]),
                        "missing_crops": len(st["missing_crops"]),
                        "missing_svgs": len(st["missing_svgs"]),
                    }
                )

    return report
