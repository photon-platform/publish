"""Reusable folio-to-codex assembly, de-pagination, and scholarly provenance primitives.

Operates on vetted per-folio assets under ``resources/<edition>/`` (``structure_map.json``,
``<NNNN>.png``, ``<NNNN>.rst``, ``<NNNN>.notes.rst``, ``<NNNN>.json``, ``<NNNN>.g<k>.{png,svg}``)
and compiles clean, de-paginated multi-track Book Codex RST sources under ``docsrc/<edition>/``.
"""

from __future__ import annotations

import importlib.util
import inspect
import json
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import quote

NON_CONTENT_FOLIO_KINDS: frozenset[str] = frozenset(
    {"blank", "archive_boilerplate", "bound_with"}
)
ARTWORK_GRAPHIC_KINDS: frozenset[str] = frozenset(
    {
        "artwork",
        "engraving",
        "frontispiece",
        "ornament",
        "plate",
        "plate_sheet",
        "portrait",
        "score",
        "title_page",
        "woodcut",
    }
)
NON_INVERT_GRAPHIC_KINDS: frozenset[str] = frozenset(
    {"color_plate", "photograph", "portrait"}
)

_HEADING_UNDERLINE_RE = re.compile(r"^[=\-~^\"+#*`]{3,}$")
_FOOTNOTE_START_RE = re.compile(r"^\.\.\s+\[#")
_DIRECTIVE_START_RE = re.compile(r"^\.\.\s+[a-zA-Z0-9_-]+::")
_PICTURE_DIRECTIVE_RE = re.compile(r"^\.\.\s+(?:picture|image|figure)::\s*(\S+)")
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
    publish_png: bool = False
    invert_png: bool = True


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
        kind = str(entry.get("type") or "diagram").strip().lower()
        png_exists = (parent / png_name).is_file()
        svg_exists = (parent / svg_name).is_file()
        raw_publish = entry.get("publish_png")
        if isinstance(raw_publish, bool):
            publish_png = raw_publish
        else:
            publish_png = (kind in ARTWORK_GRAPHIC_KINDS) or (not svg_exists)
        raw_invert = entry.get("invert_png")
        if isinstance(raw_invert, bool):
            invert_png = raw_invert
        else:
            invert_png = kind not in NON_INVERT_GRAPHIC_KINDS
        result.append(
            FolioGraphic(
                id=gid,
                file=png_name,
                svg_file=svg_name,
                bbox=bbox,
                kind=kind,
                caption=str(entry.get("caption") or ""),
                png_exists=png_exists,
                svg_exists=svg_exists,
                publish_png=publish_png,
                invert_png=invert_png,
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


def _superseded_png_names(folios: list[FolioRecord]) -> set[str]:
    """Return PNG filenames that are superseded by calibrated SVGs and not curated for ``docsrc/``."""
    return {
        gfx.file
        for rec in folios
        for gfx in rec.graphics
        if gfx.svg_exists and not gfx.publish_png
    }


def _block_is_superseded_png_picture(block: str, superseded_pngs: set[str]) -> bool:
    """Return True if ``block`` is a ``.. picture::``/``image::``/``figure::`` targeting a superseded PNG."""
    if not superseded_pngs:
        return False
    first_line = block.strip().splitlines()[0].strip() if block.strip() else ""
    match = _PICTURE_DIRECTIVE_RE.match(first_line)
    if not match:
        return False
    target_name = Path(match.group(1)).name
    return target_name in superseded_pngs


def strip_superseded_png_pictures(
    rst_text: str,
    folios: list[FolioRecord],
) -> str:
    """Remove ``.. picture::`` blocks for routine diagram PNGs superseded by calibrated SVGs."""
    superseded = _superseded_png_names(folios)
    if not superseded:
        return rst_text

    lines = rst_text.splitlines()
    out: list[str] = []
    idx = 0
    n = len(lines)
    while idx < n:
        stripped = lines[idx].strip()
        match = _PICTURE_DIRECTIVE_RE.match(stripped)
        if match and Path(match.group(1)).name in superseded:
            base_indent = len(lines[idx]) - len(lines[idx].lstrip(" "))
            idx += 1
            while idx < n:
                nxt = lines[idx]
                if not nxt.strip():
                    # Consume blank lines immediately inside/after the skipped directive block
                    look = idx + 1
                    while look < n and not lines[look].strip():
                        look += 1
                    if look < n and (len(lines[look]) - len(lines[look].lstrip(" "))) > base_indent:
                        idx += 1
                        continue
                    idx = look
                    break
                if (len(nxt) - len(nxt.lstrip(" "))) > base_indent:
                    idx += 1
                    continue
                break
            continue
        out.append(lines[idx])
        idx += 1

    # Collapse accidental 3+ consecutive blank lines left behind by removed blocks
    cleaned = re.sub(r"\n{3,}", "\n\n", "\n".join(out)).rstrip() + "\n"
    return cleaned


def _histogram_quantile(hist: list[int], q: float) -> int:
    """Return the grayscale level (0..255) at quantile ``q`` in ``[0.0, 1.0]``."""
    total = sum(hist)
    if total <= 0:
        return 128
    target = max(1, int(total * q))
    acc = 0
    for level, count in enumerate(hist):
        acc += count
        if acc >= target:
            return level
    return 255


def _border_luma_median(gray: Any) -> float:
    """Estimate median border luminance of a grayscale Pillow image to detect polarity."""
    w, h = gray.size
    if w == 0 or h == 0:
        return 255.0
    bw = max(1, min(16, w // 12))
    bh = max(1, min(16, h // 12))
    strips = [
        gray.crop((0, 0, w, bh)),
        gray.crop((0, h - bh, w, h)),
        gray.crop((0, 0, bw, h)),
        gray.crop((w - bw, 0, w, h)),
    ]
    combined = [0] * 256
    for strip in strips:
        sh = strip.histogram()
        for i in range(256):
            combined[i] += sh[i]
    return float(_histogram_quantile(combined, 0.50))


def invert_archival_plate(
    src_png: Path,
    dst_png: Path,
    *,
    paper_margin: int = 22,
    gamma: float = 0.90,
) -> bool:
    """Convert an archival black-ink-on-paper plate into crisp white-on-black PNG for dark themes.

    Leaves already-dark images untouched (returning ``False``) to guarantee idempotence and
    prevent accidental double-inversion.
    """
    from PIL import Image

    dst_png.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(src_png) as im:
        gray = im.convert("L")
        border_med = _border_luma_median(gray)
        if border_med < 90.0:
            shutil.copy2(src_png, dst_png)
            return False

        hist = gray.histogram()
        q75 = _histogram_quantile(hist, 0.75)
        paper_est = max(border_med, float(q75))
        paper_cut = max(145.0, min(232.0, paper_est - paper_margin))
        ink_floor = float(min(70, _histogram_quantile(hist, 0.02)))
        span = max(32.0, paper_cut - ink_floor)

        lut: list[int] = []
        for v in range(256):
            if v >= paper_cut:
                lut.append(0)
            elif v <= ink_floor:
                lut.append(255)
            else:
                t = (paper_cut - v) / span
                lut.append(min(255, max(0, round(255.0 * (t**gamma)))))

        inverted = gray.point(lut, mode="L")
        inverted.save(dst_png, format="PNG", optimize=True)
        return True


def matte_dark_portrait(
    src_png: Path,
    dst_png: Path,
    *,
    corner_threshold: int = 215,
) -> bool:
    """Preserve a tonal portrait's natural polarity while turning bright exterior corners transparent.

    Flood-fills only bright background pixels connected to the four outer corners so interior
    highlights (e.g. a face or collar inside an oval medallion) remain completely untouched.
    """
    from collections import deque

    from PIL import Image

    dst_png.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(src_png) as im:
        rgba = im.convert("RGBA")
        gray = im.convert("L")
        w, h = rgba.size
        if w == 0 or h == 0:
            shutil.copy2(src_png, dst_png)
            return False

        gpx = gray.load()
        rpx = rgba.load()
        visited = bytearray(w * h)
        queue: deque[tuple[int, int]] = deque()

        for sx, sy in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
            if gpx[sx, sy] >= corner_threshold:
                idx = sy * w + sx
                if not visited[idx]:
                    visited[idx] = 1
                    queue.append((sx, sy))

        if not queue:
            shutil.copy2(src_png, dst_png)
            return False

        while queue:
            x, y = queue.popleft()
            r, g, b, _a = rpx[x, y]
            rpx[x, y] = (r, g, b, 0)
            for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                if 0 <= nx < w and 0 <= ny < h:
                    nidx = ny * w + nx
                    if not visited[nidx] and gpx[nx, ny] >= corner_threshold:
                        visited[nidx] = 1
                        queue.append((nx, ny))

        rgba.save(dst_png, format="PNG", optimize=True)
        return True


def parse_folio_list_field(raw: str) -> list[str]:
    """Parse a comma- or semicolon-separated ``:folios:`` frontmatter field into ordered unique IDs."""
    out: list[str] = []
    seen: set[str] = set()
    for part in re.split(r"[,;]+", raw or ""):
        fid = part.strip()
        if fid and fid not in seen:
            seen.add(fid)
            out.append(fid)
    return out


_INLINE_FOLIO_BLOCK_RE = re.compile(r"^\.\.\s+folio::\s*(.+?)\s*$")
_FRONTMATTER_LINE_RE = re.compile(r"^:([a-zA-Z0-9_-]+):\s*(.*)$")


def migrate_inline_folios_to_frontmatter(
    rst_text: str,
    *,
    edition_slug: str = "",
    explicit_folios: list[str] | None = None,
) -> str:
    """Remove inline ``.. folio::`` directives from RST body, heal split hyphens/paragraphs, and record ``:folios:`` in frontmatter.

    If ``explicit_folios`` is supplied, it becomes the authoritative ordered ``:folios:`` list;
    otherwise, source folios are collected in order from existing ``:folios:`` / ``:folio:``
    frontmatter and inline ``.. folio::`` directives.
    """
    lines = rst_text.splitlines()
    fm_lines: list[str] = []
    fm_order: list[str] = []
    fm_map: dict[str, str] = {}
    idx = 0
    while idx < len(lines):
        stripped = lines[idx].strip()
        if not stripped:
            idx += 1
            if fm_lines:
                break
            continue
        m_fm = _FRONTMATTER_LINE_RE.match(stripped)
        if m_fm:
            k, v = m_fm.group(1), m_fm.group(2).strip()
            fm_lines.append(lines[idx])
            if k not in fm_map:
                fm_order.append(k)
            fm_map[k] = v
            idx += 1
            continue
        break

    while idx < len(lines) and not lines[idx].strip():
        idx += 1

    body_text = "\n".join(lines[idx:])
    raw_blocks = [b.rstrip() for b in re.split(r"\n\s*\n", body_text.strip()) if b.strip()] if body_text.strip() else []

    inline_folios: list[str] = []
    out_blocks: list[str] = []
    saw_folio_break = False

    def _qualify(fid: str) -> str:
        clean = fid.strip()
        if edition_slug and clean and ":" not in clean:
            return f"{edition_slug}:{clean}"
        return clean

    for block in raw_blocks:
        b_lines = block.splitlines()
        first_stripped = b_lines[0].strip() if b_lines else ""
        m_dir = _INLINE_FOLIO_BLOCK_RE.match(first_stripped)
        if m_dir:
            # Verify all remaining lines in this block are directive options (indented `:key: val`)
            rest_lines = [ln for ln in b_lines[1:] if ln.strip()]
            if all(ln.startswith((" ", "\t")) and ln.lstrip().startswith(":") for ln in rest_lines):
                fid = _qualify(m_dir.group(1))
                if fid and fid not in inline_folios:
                    inline_folios.append(fid)
                saw_folio_break = True
                continue
        if saw_folio_break and first_stripped == ".." and len(b_lines) == 1:
            # Drop legacy empty-comment separator that only existed after `.. folio::` before a blockquote
            continue
        if saw_folio_break and out_blocks and should_merge_folio_boundary(out_blocks[-1], block):
            out_blocks[-1] = join_across_folio_boundary(out_blocks[-1], block)
        else:
            out_blocks.append(block)
        saw_folio_break = False

    # Build canonical ordered source folio list
    merged_folios: list[str] = []
    seen_fids: set[str] = set()

    def _add_fid(raw_id: str) -> None:
        fid = _qualify(raw_id)
        if fid and fid not in seen_fids:
            seen_fids.add(fid)
            merged_folios.append(fid)

    if explicit_folios is not None:
        for fid in explicit_folios:
            _add_fid(fid)
    else:
        for fid in parse_folio_list_field(fm_map.get("folios", "")):
            _add_fid(fid)
        for fid in inline_folios:
            _add_fid(fid)
        if not merged_folios and fm_map.get("folio"):
            _add_fid(fm_map["folio"])

    if merged_folios:
        fm_map["folio"] = merged_folios[0]
        if "folio" not in fm_order:
            fm_order.append("folio")
        fm_map["folios"] = ", ".join(merged_folios)
        if "folios" not in fm_order:
            folio_idx = fm_order.index("folio")
            fm_order.insert(folio_idx + 1, "folios")

    new_fm = "\n".join(f":{k}: {fm_map[k]}" for k in fm_order) if fm_order else ""
    new_body = "\n\n".join(out_blocks)
    if new_fm and new_body:
        return f"{new_fm}\n\n{new_body}\n"
    if new_fm:
        return f"{new_fm}\n"
    return f"{new_body}\n" if new_body else ""


def _norm_title_cmp(text: str) -> str:
    """Normalize heading or rubric text for duplicate leading-line detection."""
    cleaned = re.sub(r"[*_`]+", "", text or "")
    return re.sub(r"[^a-z0-9\u00c0-\u024f]+", " ", cleaned.lower()).strip()


def assemble_unit_folios(
    folios: list[FolioRecord],
    *,
    edition_slug: str,
    heading: str,
    subtitle: str = "",
    canonical_id: str = "",
    order: int | None = None,
    track_type: str = "la",
    rst_class: str = "latin-source",
    anchor: str = "",
    skip_leading_headings: bool = True,
    strip_superseded_pngs: bool = True,
    emit_inline_folios: bool = False,
) -> str:
    """Deterministically compile ordered ``FolioRecord`` instances into a single de-paginated RST unit.

    Cross-folio split words and mid-sentence breaks are healed into seamless unbroken prose.
    Source folio provenance is emitted in frontmatter (``:folio:`` and ``:folios:``) for the
    Book Codex bottom navigation bar, omitting inline ``.. folio::`` body breaks by default.
    """
    if not folios:
        raise ValueError("Cannot assemble unit from an empty list of folios")

    ordered_refs: list[str] = []
    seen_refs: set[str] = set()
    for rec in folios:
        ref = f"{edition_slug}:{rec.folio_id}" if edition_slug else rec.folio_id
        if ref not in seen_refs:
            seen_refs.add(ref)
            ordered_refs.append(ref)

    header_lines: list[str] = []
    if track_type:
        header_lines.append(f":type: {track_type}")
    header_lines.append(":layout: book")
    if subtitle:
        header_lines.append(f":subtitle: {subtitle}")
    if canonical_id:
        header_lines.append(f":canonical_id: {canonical_id}")
    if order is not None:
        header_lines.append(f":order: {order}")
    header_lines.append(f":folio: {ordered_refs[0]}")
    header_lines.append(f":folios: {', '.join(ordered_refs)}")

    out_blocks: list[str] = ["\n".join(header_lines)]
    if anchor:
        out_blocks.append(f".. _{anchor}:")

    underline = "=" * max(3, len(heading))
    out_blocks.append(f"{heading}\n{underline}")

    assembled_body: list[str] = []
    pending_milestones: list[str] = []
    all_footnotes: list[str] = []
    class_emitted = False
    superseded_pngs = _superseded_png_names(folios) if strip_superseded_pngs else set()

    for f_idx, rec in enumerate(folios):
        blocks = [
            b for b in rec.body_blocks if not _block_is_superseded_png_picture(b, superseded_pngs)
        ]
        all_footnotes.extend(rec.footnote_blocks)

        if f_idx == 0 and skip_leading_headings:
            cmp_targets = {t for t in (_norm_title_cmp(heading), _norm_title_cmp(subtitle)) if t}
            while blocks:
                first_blk = blocks[0].strip()
                if is_heading_block(first_blk):
                    blocks.pop(0)
                    continue
                if "\n" not in first_blk and re.fullmatch(
                    r"(?:\*\*[^*]+\*\*|\*[^*]+\*)[.\s]*",
                    first_blk,
                ):
                    if _norm_title_cmp(first_blk) in cmp_targets:
                        blocks.pop(0)
                        continue
                break

        milestone = format_folio_directive(edition_slug, rec.folio_id, rec.page) if emit_inline_folios else ""

        if not blocks:
            if emit_inline_folios:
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
            if emit_inline_folios:
                pending_milestones.append(milestone)
            continue

        # Flush any queued milestones from absorbed middle folios plus this folio's milestone
        if emit_inline_folios:
            if pending_milestones:
                assembled_body.extend(pending_milestones)
                pending_milestones.clear()
            assembled_body.append(milestone)
        if not class_emitted and rst_class:
            assembled_body.append(f".. rst-class:: {rst_class}")
            class_emitted = True

        # Separate an immediately following indented block quote from a contentless
        # ``.. folio::`` directive using docutils' empty comment (only needed when inline milestones exist).
        if emit_inline_folios and blocks and is_blockquote(blocks[0]):
            assembled_body.append("..")

        assembled_body.extend(blocks)

    if emit_inline_folios and pending_milestones:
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
    *,
    invert_art_pngs: bool = True,
    prune_superseded_pngs: bool = True,
) -> dict[str, list[str]]:
    """Sync calibrated SVGs and curated archival artwork PNGs into ``unit_dir``.

    Routine geometric construction PNGs (``publish_png=False`` with an existing ``.svg``) are
    omitted from ``unit_dir`` (and pruned if previously copied), while curated artwork plates
    (``publish_png=True``) are automatically inverted white-on-black (or corner-matted for tonal
    portraits) when written into ``docsrc/``.
    """
    unit_dir.mkdir(parents=True, exist_ok=True)
    copied: list[str] = []
    inverted_pngs: list[str] = []
    pruned_pngs: list[str] = []
    missing_png: list[str] = []
    missing_svg: list[str] = []

    for rec in folios:
        if not rec.json_path:
            continue
        src_dir = rec.json_path.parent
        for gfx in rec.graphics:
            src_svg = src_dir / gfx.svg_file
            if gfx.svg_file and src_svg.is_file():
                shutil.copy2(src_svg, unit_dir / gfx.svg_file)
                copied.append(gfx.svg_file)
            elif gfx.kind in ("diagram", "geometric"):
                missing_svg.append(f"{rec.folio_id}:{gfx.svg_file}")

            src_png = src_dir / gfx.file
            dst_png = unit_dir / gfx.file
            if gfx.publish_png:
                if src_png.is_file():
                    if invert_art_pngs and gfx.invert_png:
                        did_inv = invert_archival_plate(src_png, dst_png)
                        if did_inv:
                            inverted_pngs.append(gfx.file)
                    elif gfx.kind == "portrait":
                        matte_dark_portrait(src_png, dst_png)
                    else:
                        shutil.copy2(src_png, dst_png)
                    copied.append(gfx.file)
                else:
                    missing_png.append(f"{rec.folio_id}:{gfx.file}")
            elif prune_superseded_pngs and dst_png.is_file():
                dst_png.unlink()
                pruned_pngs.append(gfx.file)

    return {
        "copied": copied,
        "inverted_png": inverted_pngs,
        "pruned_png": pruned_pngs,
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
    """Generate a compact, zero-table archival provenance colophon linking to GitHub witness files.

    Individual 300-DPI scan links are rendered in the bottom navigation bar
    (``nav.book-footer-folios``); this colophon keeps ``notes.rst`` clean while
    preserving direct editorial auditability on GitHub.
    """
    repo_root = repo_root.resolve()
    folio_ids = [rec.folio_id for rec in folios if rec.folio_id]
    pages = [rec.page for rec in folios if rec.page]

    parts: list[str] = []
    if folio_ids:
        if len(folio_ids) == 1:
            span = f"Folio ``{folio_ids[0]}``"
        else:
            span = f"Folios ``{folio_ids[0]}``–``{folio_ids[-1]}``"
        if pages:
            page_span = f"p. {pages[0]}" if len(pages) == 1 or pages[0] == pages[-1] else f"pp. {pages[0]}–{pages[-1]}"
            span = f"{span} ({page_span})"
        parts.append(span)

    folio_dir_rel = ""
    for rec in folios:
        for candidate in (rec.png_path, rec.rst_path, rec.notes_path):
            if candidate is not None:
                try:
                    folio_dir_rel = candidate.resolve().parent.relative_to(repo_root).as_posix()
                    break
                except ValueError:
                    continue
        if folio_dir_rel:
            break

    if folio_dir_rel:
        tree_url = f"https://github.com/{gh_org}/{gh_repo}/tree/{gh_branch}/{quote(folio_dir_rel, safe='/')}"
        parts.append(f"`Inspect witness scans & transcriptions on GitHub <{tree_url}>`_")

    if unit_rel_docsrc:
        unit_clean = unit_rel_docsrc.strip("/")
        unit_url = f"https://github.com/{gh_org}/{gh_repo}/tree/{gh_branch}/{quote(f'docsrc/{unit_clean}', safe='/')}"
        parts.append(f"`Edit this unit <{unit_url}>`_")

    if not parts:
        return ""

    return (
        ".. container:: provenance-colophon\n\n"
        f"   **Archival Provenance:** {' · '.join(parts)}.\n"
    )


render_provenance_colophon = render_provenance_table


_NON_BOOK_DIRS = {
    "about",
    "bibliography",
    "concordance",
    "demos",
    "glossary",
    "log",
    "modules",
    "people",
    "refs",
    "sources",
    "studies",
    "todos",
    "usage",
}

_TRACK_STEM_ORDER = (
    ("index", "EN"),
    ("la", "LA"),
    ("el", "EL"),
    ("grc", "EL"),
    ("de", "DE"),
    ("fr", "FR"),
    ("it", "IT"),
    ("da", "DA"),
    ("summary", "Summary"),
    ("notes", "Notes"),
)


def _peek_rst_meta(rst_path: Path) -> dict[str, str]:
    meta: dict[str, str] = {}
    if not rst_path.is_file():
        return meta
    for ln in rst_path.read_text(encoding="utf-8", errors="ignore").splitlines()[:40]:
        if not ln.strip():
            if meta:
                break
            continue
        m = re.match(r"^:([a-zA-Z0-9_-]+):\s*(.*)$", ln)
        if m:
            meta[m.group(1)] = m.group(2).strip()
        elif meta:
            break
    return meta


def _peek_rst_title(rst_path: Path) -> str:
    """Return the first RST H1 title from ``rst_path``, or empty string."""
    if not rst_path.is_file():
        return ""
    lines = rst_path.read_text(encoding="utf-8", errors="ignore").splitlines()[:80]
    for i, ln in enumerate(lines[:-1]):
        s = ln.strip()
        nxt = lines[i + 1].strip()
        if s and not s.startswith((":", "..")) and nxt and len(nxt) >= len(s) and set(nxt) <= {"=", "-", "~"}:
            return s
    return ""


def collect_repo_stats(repo_root: str | Path) -> dict[str, Any]:
    """Deterministically collect per-book and apparatus statistics across a repository."""
    root = Path(repo_root).expanduser().resolve()
    docsrc = root / "docsrc"
    resources = root / "resources"

    books: list[dict[str, Any]] = []
    if docsrc.is_dir():
        for sub in sorted(docsrc.iterdir()):
            if not sub.is_dir() or sub.name.startswith(("_", ".")) or sub.name in _NON_BOOK_DIRS:
                continue
            idx = sub / "index.rst"
            if not idx.is_file():
                continue
            meta = _peek_rst_meta(idx)
            if meta.get("layout") != "book" and meta.get("type") != "book" and not meta.get("book_title"):
                continue

            title = (
                meta.get("book_title")
                or meta.get("nav_title")
                or _peek_rst_title(idx)
                or sub.name.replace("_", " ").title()
            )
            year_raw = meta.get("year") or ""
            year_disp = meta.get("year_label") or year_raw or "—"
            try:
                year_sort = int(re.findall(r"-?\d+", year_raw)[0]) if year_raw else 9999
            except (IndexError, ValueError):
                year_sort = 9999

            # Count scanned folios & breakdown under resources/<book>/
            folios = 0
            folio_kinds: dict[str, int] = {}
            transcribed_folios = 0
            ed_res = resources / sub.name
            if ed_res.is_dir():
                smap = ed_res / "structure_map.json"
                fmap = ed_res / "folio_map.json"
                if smap.is_file():
                    try:
                        sd = json.loads(smap.read_text(encoding="utf-8"))
                        if isinstance(sd, dict) and isinstance(sd.get("folios"), dict):
                            folios = len(sd["folios"])
                            for info in sd["folios"].values():
                                if isinstance(info, dict):
                                    k = str(info.get("kind") or "body")
                                    folio_kinds[k] = folio_kinds.get(k, 0) + 1
                    except (OSError, json.JSONDecodeError):
                        pass
                if not folios and fmap.is_file():
                    try:
                        fd = json.loads(fmap.read_text(encoding="utf-8"))
                        folios = len(fd.get("folios", fd)) if isinstance(fd, dict) else len(fd)
                    except (OSError, json.JSONDecodeError):
                        pass
                if not folios:
                    folios = sum(
                        1
                        for p in ed_res.rglob("[0-9][0-9][0-9][0-9].png")
                        if re.match(r"^\d{4}\.png$", p.name)
                    )
                transcribed_folios = sum(
                    1
                    for p in ed_res.rglob("[0-9][0-9][0-9][0-9].rst")
                    if re.match(r"^\d{4}\.rst$", p.name)
                )

            # Count leaf units, tracks, canonical ID span, graphics, and inline semantic bindings
            rst_files = list(sub.rglob("*.rst"))
            sub_indices = [p for p in rst_files if p.name == "index.rst" and p != idx]
            leaf_units = [
                p
                for p in sub_indices
                if not any(
                    c.is_dir() and (c / "index.rst").is_file()
                    for c in p.parent.iterdir()
                )
            ]
            units = len(leaf_units) if leaf_units else 1
            if sub_indices:
                stems = {p.stem.lower() for p in rst_files if p.parent != sub}
            else:
                stems = {p.stem.lower() for p in rst_files}
            tracks = [lbl for st, lbl in _TRACK_STEM_ORDER if st in stems]
            if not tracks:
                tracks = ["EN"]

            # Ordered canonical IDs from leaf units (or book root for single-unit works)
            def _order_key(p: Path, _root: Path = sub) -> tuple[Any, ...]:
                rel_parts = p.relative_to(_root).parent.parts
                key_parts: list[Any] = []
                cur = _root
                for part in rel_parts:
                    cur = cur / part
                    pm = _peek_rst_meta(cur / "index.rst")
                    ord_raw = pm.get("order", "")
                    try:
                        ord_num = float(ord_raw)
                    except ValueError:
                        ord_num = 1e9
                    key_parts.append((ord_num, part))
                return tuple(key_parts)

            cid_sources = sorted(leaf_units, key=_order_key) if leaf_units else [idx]
            canonical_ids: list[str] = []
            for up in cid_sources:
                cid = _peek_rst_meta(up).get("canonical_id", "").strip()
                if cid:
                    canonical_ids.append(cid)

            svgs = sum(1 for _ in sub.rglob("*.svg"))
            plates = sum(1 for p in sub.rglob("*") if p.is_file() and p.suffix.lower() in (".png", ".jpg", ".jpeg"))
            bindings = 0
            for rf in rst_files:
                txt = rf.read_text(encoding="utf-8", errors="ignore")
                bindings += len(re.findall(r":(?:g|eq|just):`[^`]+`", txt))

            books.append(
                {
                    "slug": sub.name,
                    "title": title,
                    "year_sort": year_sort,
                    "year_display": year_disp,
                    "folios": folios,
                    "folio_kinds": folio_kinds,
                    "transcribed_folios": transcribed_folios,
                    "units": units,
                    "canonical_first": canonical_ids[0] if canonical_ids else "",
                    "canonical_last": canonical_ids[-1] if canonical_ids else "",
                    "canonical_count": len(canonical_ids),
                    "tracks": tracks,
                    "svgs": svgs,
                    "plates": plates,
                    "bindings": bindings,
                }
            )
    books.sort(key=lambda b: (b["year_sort"], b["title"].lower()))

    def _dir_records(rel: str) -> int:
        d = docsrc / rel
        if not d.is_dir():
            return 0
        return sum(1 for p in d.rglob("*.rst") if p.name != "index.rst")

    apparatus = {
        "people": _dir_records("people"),
        "sources": _dir_records("sources"),
        "bibliography": _dir_records("bibliography"),
        "concordance": _dir_records("concordance"),
        "glossary": _dir_records("glossary"),
    }
    return {"books": books, "apparatus": apparatus}


def _render_book_coverage_lines(book: dict[str, Any]) -> list[str]:
    """Render concise folio-breakdown and canonical-ID range lines derived from live assembly data."""
    out: list[str] = []
    fk = book.get("folio_kinds") or {}
    if fk:
        parts: list[str] = []
        for key, label in (
            ("body", "body"),
            ("frontmatter", "frontmatter"),
            ("backmatter", "backmatter"),
            ("bound_with", "bound-with"),
        ):
            if fk.get(key):
                parts.append(f"{fk[key]} {label}")
        other_non_content = fk.get("blank", 0) + fk.get("archive_boilerplate", 0)
        if other_non_content:
            parts.append(f"{other_non_content} blank/archive")
        for k, v in sorted(fk.items()):
            if k not in {"body", "frontmatter", "backmatter", "bound_with", "blank", "archive_boilerplate"} and v:
                parts.append(f"{v} {k.replace('_', ' ')}")
        tx = int(book.get("transcribed_folios") or 0)
        suffix = f" ({tx} transcribed)" if tx else ""
        if parts:
            out.append("**Folio Breakdown:** " + " · ".join(parts) + suffix)
    c_first = str(book.get("canonical_first") or "").strip()
    c_last = str(book.get("canonical_last") or "").strip()
    c_count = int(book.get("canonical_count") or 0)
    if c_first:
        if c_last and c_last != c_first:
            out.append(f"**Canonical IDs:** ``{c_first}`` … ``{c_last}`` ({c_count} units)")
        else:
            out.append(f"**Canonical IDs:** ``{c_first}``")
    return out


def render_book_stats_rst(book: dict[str, Any]) -> str:
    """Render a compact per-book assembly metrics table (`docsrc/sources/<book>/_stats.rst.inc`)."""
    lines = [
        ".. Generated automatically by `publish assemble`. Do not edit by hand.",
        "",
        ".. list-table:: Assembly Metrics",
        "   :header-rows: 1",
        "   :widths: 14 14 14 22 12 12 12",
        "",
        "   * - Year",
        "     - Folios",
        "     - Units",
        "     - Tracks",
        "     - Vectors",
        "     - Plates",
        "     - Bindings",
        f"   * - {book['year_display']}",
        f"     - {book['folios'] or '—'}",
        f"     - {book['units'] or '—'}",
        f"     - {' · '.join(book['tracks'])}",
        f"     - {book['svgs'] or '—'}",
        f"     - {book['plates'] or '—'}",
        f"     - {book['bindings'] or '—'}",
        "",
    ]
    cov = _render_book_coverage_lines(book)
    if cov:
        for ln in cov:
            lines.append(ln)
            lines.append("")
    return "\n".join(lines)


def render_repo_stats_rst(stats: dict[str, Any]) -> str:
    """Render a compact, include-ready RST stats table (`docsrc/sources/_stats.rst.inc`)."""
    books = stats.get("books") or []
    apparatus = stats.get("apparatus") or {}
    lines: list[str] = [
        ".. Generated automatically by `publish assemble`. Do not edit by hand.",
        "",
    ]
    if books:
        lines.extend(
            [
                ".. list-table:: Edition Assembly Metrics",
                "   :header-rows: 1",
                "   :widths: 30 10 10 9 15 9 9 8",
                "",
                "   * - Work",
                "     - Year",
                "     - Folios",
                "     - Units",
                "     - Tracks",
                "     - Vectors",
                "     - Plates",
                "     - Bindings",
            ]
        )
        tot_f = tot_u = tot_s = tot_p = tot_b = 0
        for b in books:
            tot_f += int(b["folios"])
            tot_u += int(b["units"])
            tot_s += int(b["svgs"])
            tot_p += int(b["plates"])
            tot_b += int(b["bindings"])
            lines.extend(
                [
                    f"   * - :doc:`{b['title']} </{b['slug']}/index>`",
                    f"     - {b['year_display']}",
                    f"     - {b['folios'] or '—'}",
                    f"     - {b['units'] or '—'}",
                    f"     - {' · '.join(b['tracks'])}",
                    f"     - {b['svgs'] or '—'}",
                    f"     - {b['plates'] or '—'}",
                    f"     - {b['bindings'] or '—'}",
                ]
            )
        if len(books) > 1:
            lines.extend(
                [
                    "   * - **Total**",
                    "     - —",
                    f"     - **{tot_f or '—'}**",
                    f"     - **{tot_u or '—'}**",
                    "     - —",
                    f"     - **{tot_s or '—'}**",
                    f"     - **{tot_p or '—'}**",
                    f"     - **{tot_b or '—'}**",
                ]
            )
        lines.append("")
        if len(books) == 1:
            for ln in _render_book_coverage_lines(books[0]):
                lines.append(ln)
                lines.append("")

    app_bits = [
        f":doc:`{label} </{key}/index>` ({apparatus[key]})"
        for key, label in (
            ("sources", "Sources"),
            ("bibliography", "Bibliography"),
            ("people", "People"),
            ("concordance", "Concordance"),
            ("glossary", "Glossary"),
        )
        if apparatus.get(key)
    ]
    if app_bits:
        lines.append("**Apparatus Registry:** " + " · ".join(app_bits))
        lines.append("")

    return "\n".join(lines)


def emit_repo_stats_rst(repo_root: str | Path, *, write: bool = True) -> dict[str, Any]:
    """Compute and write ``docsrc/sources/_stats.rst.inc`` and per-book
    ``docsrc/sources/<book>/_stats.rst.inc`` fragments for ``.. include::``."""
    root = Path(repo_root).expanduser().resolve()
    stats = collect_repo_stats(root)
    rst_text = render_repo_stats_rst(stats)
    sources_dir = root / "docsrc" / "sources"
    out_path = sources_dir / "_stats.rst.inc"
    changed = False
    written_paths: list[str] = []
    if write and sources_dir.is_dir():
        prev = out_path.read_text(encoding="utf-8") if out_path.is_file() else ""
        if prev != rst_text:
            out_path.write_text(rst_text, encoding="utf-8")
            changed = True
        written_paths.append(out_path.relative_to(root).as_posix())
        for book in stats.get("books") or []:
            book_src_dir = sources_dir / str(book["slug"])
            if book_src_dir.is_dir():
                b_out = book_src_dir / "_stats.rst.inc"
                b_rst = render_book_stats_rst(book)
                b_prev = b_out.read_text(encoding="utf-8") if b_out.is_file() else ""
                if b_prev != b_rst:
                    b_out.write_text(b_rst, encoding="utf-8")
                    changed = True
                written_paths.append(b_out.relative_to(root).as_posix())
    return {
        "path": str(out_path.relative_to(root).as_posix()),
        "paths": written_paths,
        "changed": changed,
        "stats": stats,
    }


_STUB_SKIP_DIRECTIVES = (
    ".. rubric::",
    ".. picture::",
    ".. figure::",
    ".. image::",
    ".. unit-break::",
    ".. _",
)


def _is_stub_folio_rst(rst_path: Path) -> bool:
    """Return True if a body folio ``<NNNN>.rst`` lacks real transcribed prose/math."""
    try:
        text = rst_path.read_text(encoding="utf-8")
    except OSError:
        return True
    _, body_blocks, fn_blocks = parse_rst_frontmatter_and_blocks(text)
    prose_chars = 0
    for blk in (*body_blocks, *fn_blocks):
        s = blk.strip()
        if not s or is_heading_block(s):
            continue
        if s.startswith(_STUB_SKIP_DIRECTIVES):
            continue
        prose_chars += len(re.sub(r"\s+", "", s))
    return prose_chars == 0


def audit_edition_structure(edition_dir: Path) -> dict[str, Any]:
    """Audit scan coverage, ``structure_map.json`` completeness, folio transcriptions, notes, and graphics."""
    edition_dir = edition_dir.resolve()
    disk_scans = sorted(
        p for p in edition_dir.rglob("[0-9][0-9][0-9][0-9].png") if re.match(r"^\d{4}\.png$", p.name)
    )
    scan_map = {p.stem: p for p in disk_scans}

    smap = load_structure_map(edition_dir)
    raw_folios = smap.get("folios", {}) if isinstance(smap, dict) else {}
    has_canonical_smap = (edition_dir / "structure_map.json").is_file() and isinstance(raw_folios, dict)
    mapped_folios: dict[str, Any] = raw_folios if isinstance(raw_folios, dict) else {}

    unmapped_scans = sorted(fid for fid in scan_map if fid not in mapped_folios)
    missing_scans = sorted(fid for fid in mapped_folios if fid not in scan_map)

    content_folios: list[str] = []
    non_content_folios: list[str] = []
    missing_rst: list[str] = []
    stub_rst: list[str] = []
    missing_notes: list[str] = []
    missing_graphic_json: list[str] = []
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
        rst_path = parent / f"{fid}.rst"
        if not rst_path.is_file():
            missing_rst.append(fid)
        elif kind == "body" and _is_stub_folio_rst(rst_path):
            stub_rst.append(fid)
        if not (parent / f"{fid}.notes.rst").is_file():
            missing_notes.append(fid)
        json_path = parent / f"{fid}.json"
        if json_path.is_file():
            for gfx in load_folio_graphics(json_path, fid):
                total_graphics += 1
                if not gfx.png_exists:
                    missing_crops.append(f"{fid}:{gfx.file}")
                if not gfx.svg_exists and gfx.kind in ("diagram", "geometric"):
                    missing_svgs.append(f"{fid}:{gfx.svg_file}")
        elif any(parent.glob(f"{fid}.g*.png")):
            missing_graphic_json.append(fid)

    return {
        "edition": edition_dir.name,
        "has_structure_map": has_canonical_smap,
        "total_scans": len(scan_map),
        "content_folios": len(content_folios),
        "non_content_folios": len(non_content_folios),
        "unmapped_scans": unmapped_scans,
        "missing_scans": missing_scans,
        "missing_rst": missing_rst,
        "stub_rst": stub_rst,
        "missing_notes": missing_notes,
        "missing_graphic_json": missing_graphic_json,
        "total_graphics": total_graphics,
        "missing_crops": missing_crops,
        "missing_svgs": missing_svgs,
        "ok": (
            has_canonical_smap
            and not unmapped_scans
            and not missing_scans
            and not missing_rst
            and not stub_rst
            and not missing_notes
            and not missing_graphic_json
            and not missing_crops
        ),
    }


_CONTAINER_META_ORDER: tuple[str, ...] = (
    "layout",
    "type",
    "canonical_id",
    "navigation",
    "order",
    "nav_title",
    "breadcrumb_title",
    "title",
    "subtitle",
    "book_title",
    "book_subtitle",
    "author",
    "series",
    "publisher",
    "location",
    "year",
    "year_label",
    "edition_year",
    "languages",
    "tracks",
    "folios",
    "folio",
    "page",
    "kicker",
    "description",
    "excerpt",
    "card_image",
    "featured_image",
    "media_style",
    "featured",
)


def render_collection_container_rst(spec: dict[str, Any]) -> str:
    """Render a canonical Book Codex ``.. collection::`` container page from a declarative spec.

    Generates clean frontmatter, optional Sphinx anchors, heading, rubric, title-page metadata,
    epigraph, introductory prose, and a ``.. collection::`` directive (never a contrived manual
    bullet TOC). Driven directly from ``structure_map.json["collections"]`` or an assembler's
    declarative container registry so collection building is always part of source assembly.
    """
    title = str(spec.get("title") or "").strip()
    if not title:
        raise ValueError("Collection container spec requires a non-empty 'title'")

    # Merge explicit `meta` dict with recognized top-level frontmatter fields
    meta: dict[str, Any] = {}
    raw_meta = spec.get("meta")
    if isinstance(raw_meta, dict):
        meta.update(raw_meta)
    for k in _CONTAINER_META_ORDER:
        if k in spec and k not in meta and spec[k] not in (None, ""):
            meta[k] = spec[k]
    meta.setdefault("layout", "book")

    lines: list[str] = []
    emitted: set[str] = set()
    for k in _CONTAINER_META_ORDER:
        val = meta.get(k)
        if val not in (None, ""):
            lines.append(f":{k}: {str(val).strip()}")
            emitted.add(k)
    for k, val in meta.items():
        if k not in emitted and val not in (None, ""):
            lines.append(f":{k}: {str(val).strip()}")

    lines.append("")

    anchors = spec.get("anchors") or []
    if isinstance(anchors, str):
        anchors = [anchors]
    for anc in anchors:
        clean_anc = str(anc).strip().lstrip("_").rstrip(":")
        if clean_anc:
            lines.append(f".. _{clean_anc}:")
    if anchors:
        lines.append("")

    lines.append(title)
    lines.append("=" * len(title))
    lines.append("")

    rubric = str(spec.get("rubric") or "").strip()
    if rubric:
        lines.append(f".. rubric:: {rubric}")
        lines.append("")

    tp_lines = spec.get("title_page_lines") or []
    if tp_lines:
        lines.append(".. container:: title-page")
        lines.append("")
        for tp in tp_lines:
            tp_str = str(tp).strip()
            if tp_str == "|":
                lines.append("   |")
            elif tp_str:
                prefix = "" if tp_str.startswith("| ") else "| "
                lines.append(f"   {prefix}{tp_str}")
        lines.append("")

    epigraph = spec.get("epigraph")
    if isinstance(epigraph, dict):
        quote_lines = epigraph.get("quotes") or (
            [epigraph["quote"]] if epigraph.get("quote") else []
        )
        attribution = str(epigraph.get("attribution") or "").strip()
        if quote_lines or attribution:
            lines.append(".. epigraph::")
            lines.append("")
            for ql in quote_lines:
                for sub in str(ql).splitlines():
                    lines.append(f"   {sub}" if sub.strip() else "")
                lines.append("")
            if attribution:
                lines.append(f"   — {attribution.lstrip('—- ')}")
                lines.append("")
    elif isinstance(epigraph, (list, tuple)) and epigraph:
        lines.append(".. epigraph::")
        lines.append("")
        for el in epigraph:
            lines.append(f"   {el}" if str(el).strip() else "")
        lines.append("")

    intro = spec.get("intro")
    if isinstance(intro, str) and intro.strip():
        lines.append(intro.strip())
        lines.append("")
    elif isinstance(intro, (list, tuple)):
        for para in intro:
            p_str = str(para).strip()
            if p_str:
                lines.append(p_str)
                lines.append("")

    if spec.get("separator_before_collection", bool(tp_lines or epigraph)):
        lines.append("----")
        lines.append("")

    coll_heading = str(spec.get("collection_heading") or "").strip()
    if coll_heading:
        lines.append(coll_heading)
        lines.append("-" * len(coll_heading))
        lines.append("")

    coll_opts = spec.get("collection")
    if coll_opts is None:
        coll_opts = {"sort": "order"}
    if isinstance(coll_opts, dict):
        lines.append(".. collection::")
        for opt_k, opt_v in coll_opts.items():
            if opt_k == "docs" and isinstance(opt_v, (list, tuple)):
                lines.append(f"   :docs: {', '.join(str(x) for x in opt_v)}")
            elif isinstance(opt_v, bool):
                if opt_v:
                    lines.append(f"   :{opt_k}:")
            elif opt_v not in (None, ""):
                lines.append(f"   :{opt_k}: {opt_v}")
        lines.append("")

    for extra in spec.get("extra_blocks") or []:
        ex_str = str(extra).strip()
        if ex_str:
            lines.append(ex_str)
            lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def sync_collection_containers(
    book_docsrc_dir: Path,
    containers: list[dict[str, Any]],
    *,
    write: bool = True,
) -> list[dict[str, Any]]:
    """Deterministically generate/check all ``.. collection::`` container ``index.rst`` pages."""
    results: list[dict[str, Any]] = []
    for spec in containers:
        rel_dir = str(spec.get("path") or "").strip().strip("/")
        if rel_dir in ("", ".", "index"):
            target_path = book_docsrc_dir / "index.rst"
            rel_label = "index.rst"
        elif rel_dir.endswith(".rst"):
            target_path = book_docsrc_dir / rel_dir
            rel_label = rel_dir
        else:
            target_path = book_docsrc_dir / rel_dir / "index.rst"
            rel_label = f"{rel_dir}/index.rst"

        rendered = render_collection_container_rst(spec)
        existing = target_path.read_text(encoding="utf-8") if target_path.is_file() else None
        changed = existing != rendered
        written = False
        if write and changed:
            target_path.parent.mkdir(parents=True, exist_ok=True)
            target_path.write_text(rendered, encoding="utf-8")
            written = True
        results.append(
            {
                "path": rel_label,
                "target": str(target_path),
                "changed": changed,
                "written": written,
            }
        )
    return results


def assemble_collection_containers(
    edition_dir: Path,
    book_docsrc_dir: Path,
    *,
    write: bool = True,
) -> list[dict[str, Any]]:
    """Read ``collections`` (or ``containers``) from ``structure_map.json`` and sync container pages."""
    smap = load_structure_map(edition_dir)
    containers = smap.get("collections") or smap.get("containers") or []
    if not isinstance(containers, list) or not containers:
        return []
    return sync_collection_containers(book_docsrc_dir, containers, write=write)


def _sync_declarative_collections_if_present(
    root: Path,
    ed_slug: str,
    ed_result: dict[str, Any],
    *,
    write: bool,
) -> None:
    """Sync ``structure_map.json["collections"]`` automatically if the repo assembler did not already."""
    if "collections" in ed_result:
        return
    ed_dir = root / "resources" / ed_slug
    if not ed_dir.is_dir():
        return
    smap = load_structure_map(ed_dir)
    containers = smap.get("collections") or smap.get("containers")
    if not isinstance(containers, list) or not containers:
        return
    book_rel = str(smap.get("book_docsrc") or ed_slug).strip().strip("/")
    book_dir = root / "docsrc" / book_rel
    synced = sync_collection_containers(book_dir, containers, write=write)
    ed_result["collections"] = synced
    ed_result["collections_count"] = len(synced)


def _json_safe(value: Any) -> Any:
    """Recursively convert ``Path``/tuple/set values into JSON-serializable primitives."""
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_json_safe(v) for v in value]
    return value


def discover_repo_assembler(repo_root: Path) -> Path | None:
    """Locate a repository's ``src/<ns>/<pkg>/assemble.py`` module if present."""
    src_dir = repo_root / "src"
    if not src_dir.is_dir():
        return None
    candidates = sorted(
        p
        for p in src_dir.rglob("assemble.py")
        if "__pycache__" not in p.parts
        and not any(part.startswith(".") for part in p.relative_to(src_dir).parts)
    )
    return candidates[0] if candidates else None


def discover_resource_editions(repo_root: Path) -> list[Path]:
    """Discover edition directories under ``resources/`` containing folio scans or ``structure_map.json``."""
    res_dir = repo_root / "resources"
    if not res_dir.is_dir():
        return []
    editions: list[Path] = []
    for child in sorted(res_dir.iterdir()):
        if not child.is_dir() or child.name.startswith("."):
            continue
        has_smap = (child / "structure_map.json").is_file()
        has_scans = any(
            re.match(r"^\d{4}\.png$", p.name) for p in child.rglob("[0-9][0-9][0-9][0-9].png")
        )
        if has_smap or has_scans:
            editions.append(child)
    return editions


def _load_assembler_module(assembler_path: Path, src_dir: Path) -> Any:
    """Load ``assembler_path`` cleanly with ``src_dir`` on ``sys.path``."""
    rel_parts = assembler_path.relative_to(src_dir).with_suffix("").parts
    mod_name = ".".join(rel_parts) if rel_parts else f"_publish_assembler_{assembler_path.stem}"
    sys.modules.pop(mod_name, None)
    spec = importlib.util.spec_from_file_location(mod_name, assembler_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Could not create module spec for {assembler_path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


def _normalize_edition_result(raw: dict[str, Any], fallback_edition: str) -> dict[str, Any]:
    """Normalize a repo assembler's return dictionary into a consistent JSON-safe summary."""
    data = _json_safe(raw)
    edition_name = str(data.get("edition") or fallback_edition)
    audit = data.get("audit") if isinstance(data.get("audit"), dict) else {}
    units = data.get("units") if isinstance(data.get("units"), list) else []
    normalized = dict(data)
    normalized["edition"] = edition_name
    normalized["audit"] = audit
    normalized["units_count"] = len(units)
    normalized["units"] = units
    return normalized


def _run_assemble_in_repo_venv(
    root: Path,
    *,
    edition: str | None = None,
    check: bool = False,
    notes_only: bool = False,
) -> dict[str, Any] | None:
    """Delegate ``assemble_repo`` to ``<repo>/.venv/bin/python`` when the repo imports extra deps."""
    venv_dir = root / ".venv"
    venv_python = venv_dir / "bin" / "python"
    if not venv_python.is_file():
        return None
    if Path(sys.prefix).resolve() == venv_dir.resolve():
        return None

    publish_src = str(Path(__file__).resolve().parents[2])
    repo_src = str(root / "src")
    env = dict(os.environ)
    existing_pp = env.get("PYTHONPATH", "")
    parts = [p for p in (publish_src, repo_src, existing_pp) if p]
    env["PYTHONPATH"] = os.pathsep.join(parts)

    runner = (
        "import json, sys; "
        "from photon_platform.publish.folio_assemble import assemble_repo; "
        "args = json.loads(sys.argv[1]); "
        "res = assemble_repo(args['repo'], edition=args['edition'], "
        "check=args['check'], notes_only=args['notes_only'], _allow_venv_fallback=False); "
        "print(json.dumps(res))"
    )
    payload = json.dumps(
        {
            "repo": str(root),
            "edition": edition,
            "check": check,
            "notes_only": notes_only,
        }
    )
    proc = subprocess.run(
        [str(venv_python), "-c", runner, payload],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    if proc.returncode != 0:
        err_msg = (proc.stderr or proc.stdout or "").strip()
        return {
            "ok": False,
            "repo": str(root),
            "repo_name": root.name,
            "mode": "check" if check else "assembled",
            "assembler": None,
            "editions": [],
            "error": f"Repo .venv assembler failed (exit {proc.returncode}): {err_msg}",
        }
    lines = [ln for ln in proc.stdout.splitlines() if ln.strip()]
    if not lines:
        return None
    return json.loads(lines[-1])


def assemble_repo(
    repo_root: Path | str,
    *,
    edition: str | None = None,
    check: bool = False,
    notes_only: bool = False,
    emit_stats: bool = False,
    _allow_venv_fallback: bool = True,
) -> dict[str, Any]:
    """Run a repository's auditable folio-to-codex assembler (or structural audit fallback).

    Discovers ``src/**/assemble.py`` inside ``repo_root`` and invokes its ``assemble_edition``
    entry point (handling both multi-edition repositories defining ``EDITIONS`` such as
    ``geometor/kepler`` and single-edition repositories defining ``EDITION_SLUG``). If no
    assembler module exists yet, falls back to auditing every ``resources/<edition>/`` scan tree.
    """
    root = Path(repo_root).expanduser().resolve()
    if not root.is_dir():
        return {
            "ok": False,
            "repo": str(root),
            "repo_name": root.name,
            "mode": "error",
            "assembler": None,
            "editions": [],
            "error": f"Repository directory not found: {root}",
        }

    assembler_path = discover_repo_assembler(root)
    if assembler_path is None:
        edition_dirs = discover_resource_editions(root)
        if edition:
            edition_dirs = [d for d in edition_dirs if d.name == edition]
            if not edition_dirs:
                return {
                    "ok": False,
                    "repo": str(root),
                    "repo_name": root.name,
                    "mode": "audit_only",
                    "assembler": None,
                    "editions": [],
                    "error": f"Edition {edition!r} not found under {root / 'resources'}",
                }
        if not edition_dirs:
            return {
                "ok": False,
                "repo": str(root),
                "repo_name": root.name,
                "mode": "audit_only",
                "assembler": None,
                "editions": [],
                "error": f"No assembler module or resources/<edition>/ scans found in {root}",
            }
        editions_out = [
            {
                "edition": ed_dir.name,
                "audit": audit_edition_structure(ed_dir),
                "units_count": 0,
                "units": [],
            }
            for ed_dir in edition_dirs
        ]
        stats_info = emit_repo_stats_rst(root, write=not check) if emit_stats else {"path": None, "paths": []}
        return {
            "ok": all(bool(item["audit"].get("ok")) for item in editions_out),
            "repo": str(root),
            "repo_name": root.name,
            "mode": "audit_only",
            "assembler": None,
            "editions": editions_out,
            "stats_include": stats_info["path"],
            "stats_includes": stats_info["paths"],
        }

    src_dir = root / "src"
    src_str = str(src_dir)
    added_to_path = src_str not in sys.path
    if added_to_path:
        sys.path.insert(0, src_str)

    rel_assembler = assembler_path.relative_to(root).as_posix()
    mode = "check" if check else "assembled"
    try:
        try:
            mod = _load_assembler_module(assembler_path, src_dir)
        except ModuleNotFoundError:
            if _allow_venv_fallback:
                delegated = _run_assemble_in_repo_venv(
                    root,
                    edition=edition,
                    check=check,
                    notes_only=notes_only,
                )
                if delegated is not None:
                    return delegated
            raise
        assemble_fn = getattr(mod, "assemble_edition", None)
        if not callable(assemble_fn):
            return {
                "ok": False,
                "repo": str(root),
                "repo_name": root.name,
                "mode": mode,
                "assembler": rel_assembler,
                "editions": [],
                "error": f"Assembler {rel_assembler} does not expose a callable assemble_edition()",
            }

        sig = inspect.signature(assemble_fn)
        params = sig.parameters
        editions_map = getattr(mod, "EDITIONS", None)
        is_multi_edition = isinstance(editions_map, dict) or (
            "edition_slug" in params or "edition" in params
        )

        editions_out: list[dict[str, Any]] = []
        if is_multi_edition:
            available = sorted(editions_map.keys()) if isinstance(editions_map, dict) else []
            if edition:
                if available and edition not in available:
                    return {
                        "ok": False,
                        "repo": str(root),
                        "repo_name": root.name,
                        "mode": mode,
                        "assembler": rel_assembler,
                        "editions": [],
                        "error": (
                            f"Unknown edition {edition!r}; registered editions: "
                            f"{', '.join(available)}"
                        ),
                    }
                targets = [edition]
            else:
                targets = available
            if not targets:
                return {
                    "ok": False,
                    "repo": str(root),
                    "repo_name": root.name,
                    "mode": mode,
                    "assembler": rel_assembler,
                    "editions": [],
                    "error": f"No editions registered in {rel_assembler}",
                }

            for ed_slug in targets:
                kwargs: dict[str, Any] = {}
                if "repo_root" in params:
                    kwargs["repo_root"] = root
                if "write" in params:
                    kwargs["write"] = not check
                elif "check" in params:
                    kwargs["check"] = check
                if notes_only:
                    if "notes_only" in params:
                        kwargs["notes_only"] = True
                    elif "write_la" in params:
                        kwargs["write_la"] = False
                res = assemble_fn(ed_slug, **kwargs)
                norm = _normalize_edition_result(res, ed_slug)
                _sync_declarative_collections_if_present(root, ed_slug, norm, write=not check)
                editions_out.append(norm)
        else:
            registered_slug = str(getattr(mod, "EDITION_SLUG", "") or "")
            if edition and registered_slug and edition != registered_slug:
                return {
                    "ok": False,
                    "repo": str(root),
                    "repo_name": root.name,
                    "mode": mode,
                    "assembler": rel_assembler,
                    "editions": [],
                    "error": (
                        f"Unknown edition {edition!r}; repository registers {registered_slug!r}"
                    ),
                }
            kwargs = {}
            if "write" in params:
                kwargs["write"] = not check
            elif "check" in params:
                kwargs["check"] = check
            if notes_only:
                if "notes_only" in params:
                    kwargs["notes_only"] = True
                elif "write_la" in params:
                    kwargs["write_la"] = False
            if "repo_root" in params:
                res = assemble_fn(repo_root=root, **kwargs)
            else:
                res = assemble_fn(root, **kwargs)
            eff_slug = registered_slug or root.name
            norm = _normalize_edition_result(res, eff_slug)
            _sync_declarative_collections_if_present(root, eff_slug, norm, write=not check)
            editions_out.append(norm)

        apparatus_out: dict[str, Any] | None = None
        conc_json_path = root / "resources" / "concordance.json"
        if conc_json_path.is_file():
            try:
                conc_meta = json.loads(conc_json_path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                conc_meta = {}
            if isinstance(conc_meta, dict) and conc_meta.get("schema_version") == "geometor.concordance.v2":
                from .apparatus_assemble import assemble_repo_apparatus

                apparatus_out = assemble_repo_apparatus(root, write=not check)

        all_ok = bool(editions_out) and all(
            bool(item.get("audit", {}).get("ok"))
            and bool(item.get("ok", True))
            and not item.get("diffs")
            and (not check or not any(c.get("changed") for c in item.get("collections", [])))
            for item in editions_out
        )
        if apparatus_out is not None and check and apparatus_out.get("diffs"):
            all_ok = False
        stats_info = emit_repo_stats_rst(root, write=not check) if emit_stats else {"path": None, "paths": []}
        result_payload: dict[str, Any] = {
            "ok": all_ok,
            "repo": str(root),
            "repo_name": root.name,
            "mode": mode,
            "assembler": rel_assembler,
            "editions": editions_out,
            "stats_include": stats_info["path"],
            "stats_includes": stats_info["paths"],
        }
        if apparatus_out is not None:
            result_payload["apparatus"] = apparatus_out
        return result_payload
    finally:
        if added_to_path and src_str in sys.path:
            sys.path.remove(src_str)
