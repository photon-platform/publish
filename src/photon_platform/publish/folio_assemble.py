"""Reusable folio-to-codex assembly, de-pagination, and scholarly provenance primitives.

Operates on vetted per-folio assets under ``resources/<edition>/`` (``structure_map.json``,
``<NNNN>.png``, ``<NNNN>.rst``, ``<NNNN>.notes.rst``, ``<NNNN>.json``, ``<NNNN>.g<k>.{png,svg}``)
and compiles clean, de-paginated multi-track Book Codex RST sources under ``docsrc/<edition>/``.
"""

from __future__ import annotations

import json
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import quote

NON_CONTENT_FOLIO_KINDS: frozenset[str] = frozenset(
    {"blank", "archive_boilerplate", "bound_with"}
)

_HEADING_UNDERLINE_RE = re.compile(r"^[=\-~^\"+#*`]{3,}$")
_FOOTNOTE_START_RE = re.compile(r"^\.\.\s+\[#")
_DIRECTIVE_START_RE = re.compile(r"^\.\.\s+[a-zA-Z0-9_-]+::")
_LIST_ITEM_RE = re.compile(r"^(?:[-*+]|\d+[.)]|[a-zA-Z][.)])\s+")
_HYPHEN_ITALIC_END_RE = re.compile(r"-\*\s*$")
_HYPHEN_END_RE = re.compile(r"-\s*$")
_TERMINAL_PUNCT_RE = re.compile(r"[.?!:]$")
_TRAILING_CLOSERS_RE = re.compile(r"(\s*\[#[^\]]+\]_|\*|\)|\]|»|\"|\u201d)+\s*$")


@dataclass
class FolioGraphic:
    """Single figure entry declared in ``<NNNN>.json``."""

    id: str
    file: str
    svg_file: str
    bbox: list[int] = field(default_factory=list)
    kind: str = "diagram"
    caption: str = ""
    png_exists: bool = False
    svg_exists: bool = False


@dataclass
class FolioRecord:
    """Parsed per-folio transcription, metadata, notes, and graphics manifest."""

    folio_id: str
    rst_path: Path | None
    png_path: Path | None
    notes_path: Path | None
    json_path: Path | None
    page: str = ""
    book: str = ""
    section: str = ""
    title: str = ""
    language: str = "la"
    status: str = "ok"
    unit: str = ""
    kind: str = "body"
    signature: str = ""
    frontmatter: dict[str, str] = field(default_factory=dict)
    body_blocks: list[str] = field(default_factory=list)
    footnote_blocks: list[str] = field(default_factory=list)
    graphics: list[FolioGraphic] = field(default_factory=list)


def is_heading_block(block: str) -> bool:
    """Return True if ``block`` is a 2-line (or overlined 3-line) RST heading."""
    lines = [ln.rstrip() for ln in block.strip().splitlines() if ln.strip()]
    if len(lines) == 2 and _HEADING_UNDERLINE_RE.match(lines[1].strip()):
        return True
    return bool(len(lines) == 3 and _HEADING_UNDERLINE_RE.match(lines[0].strip()) and _HEADING_UNDERLINE_RE.match(lines[2].strip()))


def is_blockquote(block: str) -> bool:
    """Return True if every non-empty line in ``block`` is indented by >= 3 spaces."""
    lines = [ln for ln in block.splitlines() if ln.strip()]
    return bool(lines) and all(ln.startswith("   ") for ln in lines)


def is_structural_block(block: str) -> bool:
    """Return True if ``block`` is a heading, directive, table, transition, or list item."""
    stripped = block.strip()
    if not stripped:
        return True
    if is_heading_block(stripped):
        return True
    if stripped in ("* * *", "----") or re.match(r"^-{4,}$", stripped):
        return True
    first = stripped.splitlines()[0].lstrip()
    if _DIRECTIVE_START_RE.match(first):
        return True
    if first.startswith(("| ", "+-", ".. _", ".. [")):
        return True
    return bool(_LIST_ITEM_RE.match(first))


def parse_rst_frontmatter_and_blocks(
    text: str,
) -> tuple[dict[str, str], list[str], list[str]]:
    """Split a folio ``.rst`` file into ``(frontmatter, body_blocks, footnote_blocks)``."""
    lines = text.splitlines()
    frontmatter: dict[str, str] = {}
    idx = 0
    while idx < len(lines):
        stripped = lines[idx].strip()
        if not stripped:
            idx += 1
            if frontmatter:
                break
            continue
        if stripped.startswith(":") and ":" in stripped[1:]:
            key, val = stripped[1:].split(":", 1)
            frontmatter[key.strip()] = val.strip()
            idx += 1
            continue
        break

    while idx < len(lines) and not lines[idx].strip():
        idx += 1

    body_lines: list[str] = []
    fn_lines: list[str] = []
    in_footnotes = False
    for line in lines[idx:]:
        if _FOOTNOTE_START_RE.match(line):
            in_footnotes = True
        if in_footnotes:
            fn_lines.append(line)
        else:
            body_lines.append(line)

    body_str = "\n".join(body_lines).strip()
    body_blocks = [b.rstrip() for b in re.split(r"\n\s*\n", body_str) if b.strip()]

    fn_str = "\n".join(fn_lines).strip()
    fn_blocks: list[str] = []
    if fn_str:
        matches = list(re.finditer(r"(?m)^\.\.\s+\[#[^\]]+\]\s+", fn_str))
        for pos, match in enumerate(matches):
            start = match.start()
            end = matches[pos + 1].start() if pos + 1 < len(matches) else len(fn_str)
            fn_blocks.append(fn_str[start:end].strip())

    return frontmatter, body_blocks, fn_blocks


def load_folio_graphics(json_path: Path, folio_id: str) -> list[FolioGraphic]:
    """Read graphics manifest entries from ``<NNNN>.json`` if present."""
    if not json_path.is_file():
        return []
    try:
        data = json.loads(json_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []

    parent = json_path.parent
    result: list[FolioGraphic] = []
    for entry in data.get("graphics", []):
        gid = str(entry.get("id") or "g1")
        png_name = str(entry.get("file") or f"{folio_id}.{gid}.png")
        svg_name = str(entry.get("svg_file") or f"{folio_id}.{gid}.svg")
        bbox_raw = entry.get("bbox") or []
        bbox = [int(v) for v in bbox_raw] if isinstance(bbox_raw, list) else []
        result.append(
            FolioGraphic(
                id=gid,
                file=png_name,
                svg_file=svg_name,
                bbox=bbox,
                kind=str(entry.get("type") or "diagram"),
                caption=str(entry.get("caption") or ""),
                png_exists=(parent / png_name).is_file(),
                svg_exists=(parent / svg_name).is_file(),
            )
        )
    return result


def load_structure_map(edition_dir: Path) -> dict[str, Any]:
    """Load ``structure_map.json`` from ``edition_dir`` if present."""
    sm_path = edition_dir / "structure_map.json"
    if not sm_path.is_file():
        return {}
    return json.loads(sm_path.read_text(encoding="utf-8"))


def parse_folio_rst(
    rst_path: Path,
    *,
    structure_entry: dict[str, Any] | None = None,
) -> FolioRecord:
    """Parse a single ``<NNNN>.rst`` folio transcription and discover sibling assets."""
    folio_id = rst_path.stem
    parent = rst_path.parent
    text = rst_path.read_text(encoding="utf-8")
    fm, body_blocks, fn_blocks = parse_rst_frontmatter_and_blocks(text)
    smap = structure_entry or {}

    png_path = parent / f"{folio_id}.png"
    notes_path = parent / f"{folio_id}.notes.rst"
    json_path = parent / f"{folio_id}.json"

    return FolioRecord(
        folio_id=folio_id,
        rst_path=rst_path,
        png_path=png_path if png_path.is_file() else None,
        notes_path=notes_path if notes_path.is_file() else None,
        json_path=json_path if json_path.is_file() else None,
        page=str(fm.get("page") or smap.get("page") or ""),
        book=str(fm.get("book") or smap.get("book") or ""),
        section=str(fm.get("section") or smap.get("section") or ""),
        title=str(fm.get("title") or smap.get("title") or f"Folio {folio_id}"),
        language=str(fm.get("language") or smap.get("language") or "la"),
        status=str(fm.get("status") or "ok"),
        unit=str(fm.get("unit") or smap.get("unit") or ""),
        kind=str(fm.get("kind") or smap.get("kind") or "body"),
        signature=str(fm.get("signature") or smap.get("signature") or ""),
        frontmatter=fm,
        body_blocks=body_blocks,
        footnote_blocks=fn_blocks,
        graphics=load_folio_graphics(json_path, folio_id),
    )


def should_merge_folio_boundary(prev_block: str, next_block: str) -> bool:
    """Return True if ``prev_block`` (end of folio N) continues directly into ``next_block`` (start of folio N+1)."""
    if is_structural_block(prev_block) or is_structural_block(next_block):
        return False
    if is_blockquote(prev_block) != is_blockquote(next_block):
        return False

    # Case 1: Hyphenated word broken across page boundary
    if _HYPHEN_ITALIC_END_RE.search(prev_block) or _HYPHEN_END_RE.search(prev_block):
        return True

    # Case 2: Sentence does not end with terminal punctuation
    tail = _TRAILING_CLOSERS_RE.sub("", prev_block.strip())
    return bool(tail and not _TERMINAL_PUNCT_RE.search(tail))


def join_across_folio_boundary(prev_block: str, next_block: str) -> str:
    """Merge ``prev_block`` and ``next_block`` cleanly across a folio page break."""
    bq_both = is_blockquote(prev_block) and is_blockquote(next_block)
    next_clean = next_block.lstrip() if bq_both else next_block.strip()

    # Italicized hyphenated split: "...word-*" + "*continuation..."
    if _HYPHEN_ITALIC_END_RE.search(prev_block) and next_clean.startswith("*"):
        return _HYPHEN_ITALIC_END_RE.sub("", prev_block) + next_clean[1:]

    # Standard hyphenated split: "...word-" + "continuation..."
    if _HYPHEN_END_RE.search(prev_block):
        return _HYPHEN_END_RE.sub("", prev_block) + next_clean

    return prev_block.rstrip() + " " + next_clean


def format_folio_directive(edition_slug: str, folio_id: str, page: str = "") -> str:
    """Render a clean ``.. folio::`` directive block."""
    ref = f"{edition_slug}:{folio_id}" if edition_slug else folio_id
    lines = [f".. folio:: {ref}"]
    if page:
        page_label = page if page.startswith(("p.", "pp.", "[", "Tab", "Fol")) else f"p. {page}"
        lines.append(f"   :page: {page_label}")
    return "\n".join(lines)


def assemble_unit_folios(
    folios: list[FolioRecord],
    *,
    edition_slug: str,
    heading: str,
    canonical_id: str = "",
    order: int | None = None,
    track_type: str = "la",
    rst_class: str = "latin-source",
    anchor: str = "",
    skip_leading_headings: bool = True,
) -> str:
    """Deterministically compile ordered ``FolioRecord`` instances into a single de-paginated RST unit.

    Cross-folio split words and mid-sentence breaks are healed before emitting ``.. folio::``
    milestones, so a ``.. folio::`` block directive never fractures a word or paragraph.
    """
    if not folios:
        raise ValueError("Cannot assemble unit from an empty list of folios")

    first = folios[0]
    header_lines: list[str] = []
    if track_type:
        header_lines.append(f":type: {track_type}")
    header_lines.append(":layout: book")
    if canonical_id:
        header_lines.append(f":canonical_id: {canonical_id}")
    if order is not None:
        header_lines.append(f":order: {order}")
    first_ref = f"{edition_slug}:{first.folio_id}" if edition_slug else first.folio_id
    header_lines.append(f":folio: {first_ref}")

    out_blocks: list[str] = ["\n".join(header_lines)]
    if anchor:
        out_blocks.append(f".. _{anchor}:")

    underline = "=" * max(3, len(heading))
    out_blocks.append(f"{heading}\n{underline}")

    assembled_body: list[str] = []
    pending_milestones: list[str] = []
    all_footnotes: list[str] = []
    class_emitted = False

    for f_idx, rec in enumerate(folios):
        blocks = list(rec.body_blocks)
        all_footnotes.extend(rec.footnote_blocks)

        if f_idx == 0 and skip_leading_headings:
            while blocks and is_heading_block(blocks[0]):
                blocks.pop(0)

        milestone = format_folio_directive(edition_slug, rec.folio_id, rec.page)

        if not blocks:
            if pending_milestones:
                assembled_body.extend(pending_milestones)
                pending_milestones.clear()
            assembled_body.append(milestone)
            continue

        merged_first = False
        if assembled_body and should_merge_folio_boundary(assembled_body[-1], blocks[0]):
            assembled_body[-1] = join_across_folio_boundary(assembled_body[-1], blocks[0])
            blocks = blocks[1:]
            merged_first = True

        # If this entire folio was absorbed into an ongoing paragraph (no fresh blocks left),
        # hold its milestone until the paragraph finishes (so 3+ folio paragraphs still merge!).
        if merged_first and not blocks:
            pending_milestones.append(milestone)
            continue

        # Flush any queued milestones from absorbed middle folios plus this folio's milestone
        if pending_milestones:
            assembled_body.extend(pending_milestones)
            pending_milestones.clear()
        assembled_body.append(milestone)
        if not class_emitted and rst_class:
            assembled_body.append(f".. rst-class:: {rst_class}")
            class_emitted = True

        # Separate an immediately following indented block quote from the
        # contentless ``.. folio::`` directive using docutils' empty comment.
        if blocks and is_blockquote(blocks[0]):
            assembled_body.append("..")

        assembled_body.extend(blocks)

    if pending_milestones:
        assembled_body.extend(pending_milestones)
        pending_milestones.clear()

    out_blocks.extend(assembled_body)

    if all_footnotes:
        out_blocks.append("----")
        out_blocks.extend(all_footnotes)

    return "\n\n".join(out_blocks).rstrip() + "\n"


def sync_unit_graphics(
    folios: list[FolioRecord],
    unit_dir: Path,
) -> dict[str, list[str]]:
    """Copy cropped PNGs and calibrated SVGs referenced by ``folios`` into ``unit_dir``."""
    unit_dir.mkdir(parents=True, exist_ok=True)
    copied: list[str] = []
    missing_png: list[str] = []
    missing_svg: list[str] = []

    for rec in folios:
        if not rec.json_path:
            continue
        src_dir = rec.json_path.parent
        for gfx in rec.graphics:
            src_png = src_dir / gfx.file
            if src_png.is_file():
                shutil.copy2(src_png, unit_dir / gfx.file)
                copied.append(gfx.file)
            else:
                missing_png.append(f"{rec.folio_id}:{gfx.file}")

            src_svg = src_dir / gfx.svg_file
            if src_svg.is_file():
                shutil.copy2(src_svg, unit_dir / gfx.svg_file)
                copied.append(gfx.svg_file)
            elif gfx.kind in ("diagram", "plate", "geometric", "table"):
                missing_svg.append(f"{rec.folio_id}:{gfx.svg_file}")

    return {
        "copied": copied,
        "missing_png": missing_png,
        "missing_svg": missing_svg,
    }


def _github_blob_url(gh_org: str, gh_repo: str, gh_branch: str, rel_posix: str) -> str:
    quoted = "/".join(quote(seg) for seg in rel_posix.lstrip("/").split("/"))
    return f"https://github.com/{gh_org}/{gh_repo}/blob/{gh_branch}/{quoted}"


def _github_raw_url(gh_org: str, gh_repo: str, gh_branch: str, rel_posix: str) -> str:
    quoted = "/".join(quote(seg) for seg in rel_posix.lstrip("/").split("/"))
    return f"https://raw.githubusercontent.com/{gh_org}/{gh_repo}/{gh_branch}/{quoted}"


def render_provenance_table(
    folios: list[FolioRecord],
    *,
    repo_root: Path,
    gh_org: str,
    gh_repo: str,
    gh_branch: str = "main",
    unit_rel_docsrc: str = "",
) -> str:
    """Generate a scholar-auditable RST provenance table linking every folio to GitHub scan, RST, and notes."""
    repo_root = repo_root.resolve()
    lines = [
        "Folio Audit Trail & Scholarly Provenance",
        "----------------------------------------",
        "",
        ("Every paragraph and figure in this section is compiled directly from visually vetted per-folio transcriptions. "
        "Scholars can inspect the original 300-DPI scan, diplomatic transcription, and philological decision log for each folio below, "
        "or propose refinements directly via a GitHub Pull Request:"),
        "",
        ".. list-table:: Primary-Source Folio Traceability",
        "   :header-rows: 1",
        "   :widths: 14 14 14 58",
        "",
        "   * - Folio",
        "     - Printed Page",
        "     - Signature",
        "     - Source Witness & Decision Log (GitHub)",
    ]

    for rec in folios:
        links: list[str] = []
        if rec.png_path and rec.png_path.is_file():
            rel = rec.png_path.resolve().relative_to(repo_root).as_posix()
            links.append(f"`Scan (.png) <{_github_raw_url(gh_org, gh_repo, gh_branch, rel)}>`_")
        if rec.rst_path and rec.rst_path.is_file():
            rel = rec.rst_path.resolve().relative_to(repo_root).as_posix()
            links.append(f"`Transcription (.rst) <{_github_blob_url(gh_org, gh_repo, gh_branch, rel)}>`_")
        if rec.notes_path and rec.notes_path.is_file():
            rel = rec.notes_path.resolve().relative_to(repo_root).as_posix()
            links.append(f"`Folio Notes (.notes.rst) <{_github_blob_url(gh_org, gh_repo, gh_branch, rel)}>`_")
        if rec.json_path and rec.json_path.is_file():
            rel = rec.json_path.resolve().relative_to(repo_root).as_posix()
            links.append(f"`Graphics (.json) <{_github_blob_url(gh_org, gh_repo, gh_branch, rel)}>`_")

        page_disp = rec.page or "—"
        sig_disp = rec.signature or "—"
        links_cell = " · ".join(links) if links else "—"

        lines.extend(
            [
                f"   * - ``{rec.folio_id}``",
                f"     - {page_disp}",
                f"     - {sig_disp}",
                f"     - {links_cell}",
            ]
        )

    if unit_rel_docsrc:
        unit_url = _github_blob_url(gh_org, gh_repo, gh_branch, f"docsrc/{unit_rel_docsrc.strip('/')}")
        lines.extend(
            [
                "",
                f"* **Contribute or Audit on GitHub**: Browse or edit this unit's files at `{unit_rel_docsrc} <{unit_url}>`_.",
            ]
        )

    return "\n".join(lines) + "\n"


def audit_edition_structure(edition_dir: Path) -> dict[str, Any]:
    """Audit scan coverage, ``structure_map.json`` completeness, folio transcriptions, notes, and graphics."""
    edition_dir = edition_dir.resolve()
    disk_scans = sorted(
        p for p in edition_dir.rglob("[0-9][0-9][0-9][0-9].png") if re.match(r"^\d{4}\.png$", p.name)
    )
    scan_map = {p.stem: p for p in disk_scans}

    smap = load_structure_map(edition_dir)
    mapped_folios: dict[str, Any] = smap.get("folios", {}) if isinstance(smap, dict) else {}

    unmapped_scans = sorted(fid for fid in scan_map if fid not in mapped_folios)
    missing_scans = sorted(fid for fid in mapped_folios if fid not in scan_map)

    content_folios: list[str] = []
    non_content_folios: list[str] = []
    missing_rst: list[str] = []
    missing_notes: list[str] = []
    missing_crops: list[str] = []
    missing_svgs: list[str] = []
    total_graphics = 0

    for fid, png_path in sorted(scan_map.items()):
        entry = mapped_folios.get(fid, {})
        kind = str(entry.get("kind") or "body")
        if kind in NON_CONTENT_FOLIO_KINDS:
            non_content_folios.append(fid)
            continue
        content_folios.append(fid)
        parent = png_path.parent
        if not (parent / f"{fid}.rst").is_file():
            missing_rst.append(fid)
        if not (parent / f"{fid}.notes.rst").is_file():
            missing_notes.append(fid)
        json_path = parent / f"{fid}.json"
        if json_path.is_file():
            for gfx in load_folio_graphics(json_path, fid):
                total_graphics += 1
                if not gfx.png_exists:
                    missing_crops.append(f"{fid}:{gfx.file}")
                if not gfx.svg_exists and gfx.kind in ("diagram", "plate", "geometric"):
                    missing_svgs.append(f"{fid}:{gfx.svg_file}")

    return {
        "edition": edition_dir.name,
        "has_structure_map": (edition_dir / "structure_map.json").is_file(),
        "total_scans": len(scan_map),
        "content_folios": len(content_folios),
        "non_content_folios": len(non_content_folios),
        "unmapped_scans": unmapped_scans,
        "missing_scans": missing_scans,
        "missing_rst": missing_rst,
        "missing_notes": missing_notes,
        "total_graphics": total_graphics,
        "missing_crops": missing_crops,
        "missing_svgs": missing_svgs,
        "ok": (
            (edition_dir / "structure_map.json").is_file()
            and not unmapped_scans
            and not missing_scans
            and not missing_rst
            and not missing_notes
            and not missing_crops
        ),
    }
