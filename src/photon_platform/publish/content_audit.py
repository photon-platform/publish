"""Rendered-HTML and RST content hygiene auditor for tables, collections, and process leakage."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

# Tooling & platform repositories where discussing CLI commands/pipelines IS the content.
_TOOLING_REPOS = frozenset(
    {
        "publish",
        "clerk",
        "studio",
        "capture",
        "formulator",
        "codes",
        "model",
        "explorer",
        "ingetrazo",
        "maker",
        "groove",
        "chordulator",
        "seer",
        "seer_navigator",
        "seer_sessions",
    }
)

_SKIP_HTML_FILES = frozenset({"search.html", "genindex.html", "py-modindex.html"})
_SKIP_PROCESS_PREFIXES = ("log/", "todos/", "modules/", "usage/", "changelog", "tags/", "categories/", "types/")
_MANUAL_INDEX_SKIP_SUBSTRINGS = (
    "concordance",
    "notes.html",
    "commentary.html",
    "/contents/",
    "/inhalt/",
    "comparative_table",
    "catalog/",
    "principles/",
    "syntax/",
    "opus/",
    "foundations/compare",
    "spreadsheets/",
    "benchmarks.html",
    "puzzles.html",
)

_INTERNAL_PROCESS_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("stage_tag", re.compile(r"\bstage_[1-5]_[a-z_]+\b", re.IGNORECASE)),
    ("shelf_json", re.compile(r"\bresources/shelf\.(?:json|yaml)\b", re.IGNORECASE)),
    ("structure_map", re.compile(r"\bstructure_map\.json\b", re.IGNORECASE)),
    ("provenance_json", re.compile(r"\bresources/provenance\.json\b", re.IGNORECASE)),
    ("mirror_dir", re.compile(r"\bresources/mirror/", re.IGNORECASE)),
    ("harvester_py", re.compile(r"\bharvester\.py\b", re.IGNORECASE)),
    ("publish_cli", re.compile(r"\bpublish\s+(?:assemble|folio-ingest|folio-links|audit-book)\b", re.IGNORECASE)),
    ("clerk_cli", re.compile(r"\bclerk\s+(?:gather|init|curate|doctor)\b", re.IGNORECASE)),
    ("docsrc_path", re.compile(r"\bdocsrc/", re.IGNORECASE)),
    ("mcp_call", re.compile(r"\bcall_mcp_tool\s*\(", re.IGNORECASE)),
)


@dataclass
class ContentHygieneReport:
    """Structured content & table hygiene report for a single repository."""

    repo: str
    scanned_html: int = 0
    scanned_tables: int = 0
    unwrapped_tables: list[dict[str, Any]] = field(default_factory=list)
    tables_duplicating_collection: list[dict[str, Any]] = field(default_factory=list)
    manual_index_tables: list[dict[str, Any]] = field(default_factory=list)
    redundant_single_row_conspectus: list[dict[str, Any]] = field(default_factory=list)
    folio_audit_tables: list[str] = field(default_factory=list)
    internal_process_leakage: list[dict[str, Any]] = field(default_factory=list)

    @property
    def issue_count(self) -> int:
        return (
            len(self.unwrapped_tables)
            + len(self.tables_duplicating_collection)
            + len(self.manual_index_tables)
            + len(self.redundant_single_row_conspectus)
            + len(self.folio_audit_tables)
            + len(self.internal_process_leakage)
        )

    @property
    def ok(self) -> bool:
        return self.issue_count == 0

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["issue_count"] = self.issue_count
        payload["ok"] = self.ok
        return payload


class _RenderedPageParser(HTMLParser):
    """Lightweight stdlib HTML inspector targeting `.book-content` / `[role=main]`."""

    def __init__(self) -> None:
        super().__init__()
        self.in_main = False
        self.depth = 0
        self.text_chunks: list[str] = []

        self.listing_kinds: set[str] = set()
        self.listing_hrefs: set[str] = set()
        self._listing_depth = 0
        self._wrap_depth = 0

        self._last_heading = ""
        self._in_heading = False
        self._heading_buf: list[str] = []

        self.tables: list[dict[str, Any]] = []
        self._table_stack: list[dict[str, Any]] = []
        self._in_thead = False
        self._in_tr = False
        self._in_cell = False
        self._in_caption = False
        self._caption_buf: list[str] = []
        self._cell_buf: list[str] = []
        self._curr_row: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        ad = dict(attrs)
        cls = set((ad.get("class") or "").split())

        if not self.in_main:
            if tag == "div" and ("book-content" in cls or ("content" in cls and ad.get("role") == "main")):
                self.in_main = True
                self.depth = 1
            return

        self.depth += 1

        if (tag == "div" and "table-wrap" in cls) or self._wrap_depth > 0:
            self._wrap_depth += 1

        listing_hit = cls & {
            "collection",
            "directory-section",
            "collection-directory-grid",
            "home-book-hero",
        }
        if listing_hit and self._listing_depth == 0:
            self.listing_kinds |= listing_hit
            self._listing_depth = 1
        elif self._listing_depth > 0:
            self._listing_depth += 1

        if tag in ("h2", "h3", "h4") and not self._table_stack:
            self._in_heading = True
            self._heading_buf = []

        if tag == "a" and ad.get("href"):
            href = ad["href"].split("#")[0]
            if href and not href.startswith(("http://", "https://", "mailto:", "javascript:")):
                if self._listing_depth > 0:
                    self.listing_hrefs.add(href)
                if self._table_stack:
                    self._table_stack[-1]["internal_links"].append(href)

        if tag == "table":
            self._table_stack.append(
                {
                    "classes": sorted(cls),
                    "wrapped": self._wrap_depth > 0,
                    "nested": bool(self._table_stack),
                    "heading": self._last_heading,
                    "caption": "",
                    "headers": [],
                    "rows": [],
                    "internal_links": [],
                }
            )
        elif self._table_stack:
            if tag == "caption":
                self._in_caption = True
                self._caption_buf = []
            elif tag == "thead":
                self._in_thead = True
            elif tag == "tr":
                self._in_tr = True
                self._curr_row = []
            elif tag in ("th", "td"):
                self._in_cell = True
                self._cell_buf = []

    def handle_endtag(self, tag: str) -> None:
        if not self.in_main:
            return

        if tag in ("h2", "h3", "h4") and self._in_heading:
            self._in_heading = False
            self._last_heading = re.sub(r"\s+", " ", "".join(self._heading_buf)).replace("¶", "").strip()

        if self._table_stack:
            tbl = self._table_stack[-1]
            if tag == "caption" and self._in_caption:
                self._in_caption = False
                tbl["caption"] = re.sub(r"\s+", " ", "".join(self._caption_buf)).replace("¶", "").strip()
            elif tag in ("th", "td") and self._in_cell:
                self._in_cell = False
                self._curr_row.append(re.sub(r"\s+", " ", "".join(self._cell_buf)).strip())
            elif tag == "tr" and self._in_tr:
                self._in_tr = False
                if self._in_thead and not tbl["headers"]:
                    tbl["headers"] = self._curr_row
                else:
                    tbl["rows"].append(self._curr_row)
            elif tag == "thead":
                self._in_thead = False
            elif tag == "table":
                finished = self._table_stack.pop()
                if not finished["nested"]:
                    self.tables.append(finished)

        if self._listing_depth > 0:
            self._listing_depth -= 1
        if self._wrap_depth > 0:
            self._wrap_depth -= 1

        self.depth -= 1
        if self.depth <= 0:
            self.in_main = False

    def handle_data(self, data: str) -> None:
        if not self.in_main:
            return
        self.text_chunks.append(data)
        if self._in_heading:
            self._heading_buf.append(data)
        if self._in_caption:
            self._caption_buf.append(data)
        if self._in_cell:
            self._cell_buf.append(data)


def _is_utility_table(tbl: dict[str, Any]) -> bool:
    cls = set(tbl["classes"])
    return bool(cls & {"autosummary", "field-list", "footnote", "citation"})


def _is_assembly_metrics_table(tbl: dict[str, Any]) -> bool:
    hdrs = [h.strip().lower() for h in tbl["headers"]]
    cap = tbl["caption"].lower()
    return (
        "assembly metrics" in cap
        or hdrs == ["work", "year", "folios", "units", "tracks", "vectors", "plates", "bindings"]
        or hdrs == ["year", "folios", "units", "tracks", "vectors", "plates", "bindings"]
    )


def _is_folio_audit_table(tbl: dict[str, Any]) -> bool:
    hdrs = [h.strip().lower() for h in tbl["headers"]]
    hdr_str = " | ".join(hdrs)
    heading = tbl["heading"].lower()
    return (
        "folio audit trail" in heading
        or "archival folio provenance" in heading
        or (
            "folio" in hdrs
            and any(tok in hdr_str for tok in ("github", "internet archive", "decision log"))
        )
    )


def _is_redundant_conspectus_table(tbl: dict[str, Any]) -> bool:
    heading = tbl["heading"].lower()
    hdrs = [h.strip().lower() for h in tbl["headers"]]
    if len(tbl["rows"]) > 2:
        return False
    return (
        heading in ("chapter conspectus", "stephanus overview")
        and "tracks" in hdrs
    )


def audit_content_hygiene(repo_root: Path | str) -> ContentHygieneReport:
    """Audit rendered HTML under ``docs/`` for table layout, redundancy, and process leakage."""
    root = Path(repo_root).expanduser().resolve()
    report = ContentHygieneReport(repo=root.name)
    docs_dir = root / "docs"
    if not docs_dir.is_dir():
        return report

    is_tooling_repo = root.name.lower() in _TOOLING_REPOS

    for html_file in sorted(docs_dir.rglob("*.html")):
        rel = html_file.relative_to(docs_dir).as_posix()
        if rel in _SKIP_HTML_FILES or rel.startswith("_"):
            continue
        report.scanned_html += 1
        try:
            raw = html_file.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue

        parser = _RenderedPageParser()
        parser.feed(raw)

        # 1. Inspect every non-utility content table
        for tbl in parser.tables:
            if _is_utility_table(tbl):
                continue
            report.scanned_tables += 1

            if not tbl["wrapped"]:
                report.unwrapped_tables.append(
                    {
                        "page": rel,
                        "heading": tbl["heading"],
                        "headers": tbl["headers"],
                    }
                )

            if _is_folio_audit_table(tbl):
                if rel not in report.folio_audit_tables:
                    report.folio_audit_tables.append(rel)
                continue

            if _is_redundant_conspectus_table(tbl):
                report.redundant_single_row_conspectus.append(
                    {
                        "page": rel,
                        "heading": tbl["heading"],
                        "rows": len(tbl["rows"]),
                    }
                )

            tlinks = set(tbl["internal_links"])
            shared = sorted(tlinks & parser.listing_hrefs)
            if _is_assembly_metrics_table(tbl) or (
                parser.listing_kinds
                and (shared or (rel.startswith("sources/") and len(tbl["rows"]) >= 1))
            ):
                report.tables_duplicating_collection.append(
                    {
                        "page": rel,
                        "heading": tbl["heading"] or tbl["caption"],
                        "headers": tbl["headers"],
                        "shared_links": shared[:5],
                    }
                )
            elif (
                not parser.listing_kinds
                and len(tlinks) >= 4
                and not any(tok in rel for tok in _MANUAL_INDEX_SKIP_SUBSTRINGS)
                and not rel.startswith(_SKIP_PROCESS_PREFIXES)
            ):
                report.manual_index_tables.append(
                    {
                        "page": rel,
                        "heading": tbl["heading"] or tbl["caption"],
                        "headers": tbl["headers"],
                        "internal_links": len(tlinks),
                        "rows": len(tbl["rows"]),
                    }
                )

        # 2. Check internal process / dev-plumbing leakage on public content pages
        if not is_tooling_repo and not rel.startswith(_SKIP_PROCESS_PREFIXES):
            body_text = " ".join(parser.text_chunks)
            hits: list[str] = []
            for label, pat in _INTERNAL_PROCESS_PATTERNS:
                if pat.search(body_text):
                    hits.append(label)
            if hits:
                report.internal_process_leakage.append(
                    {
                        "page": rel,
                        "signals": hits,
                    }
                )

    return report
