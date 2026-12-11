"""Canonical SVG-to-scan comparison and visual diff engine for GEOMETOR folios.

Provides precision/recall pixel overlap scoring against archival paper crops,
structural `.euclid-graphic` conformance checks, and 3-panel visual comparison
composites (`Scan | SVG | Registered Diff`) for `publish folio-compare`.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps

from .epub_postprocess import _sanitize_svg_fragment

_GRAPHIC_STEM_RE = re.compile(r"^(\d{4})\.(g\d+)$")
_CANONICAL_LAYERS = ("graphics", "highlights", "elements", "points", "labels")

_LIGHT_MODE_VAR_FALLBACK = {
    "--geom-fg": "#18181b",
    "--geom-bg": "#ffffff",
    "--geom-accent": "#c88a1e",
    "--geom-assert": "#16a34a",
}


@dataclass(frozen=True)
class GraphicPair:
    """Matched `<NNNN>.g<k>.png` archival crop and `<NNNN>.g<k>.svg` vector."""

    edition: str
    folio: str
    graphic_id: str
    scan_png: Path
    svg_path: Path
    caption: str = ""
    graphic_type: str = "diagram"
    publish_png: bool = False
    diagram_bbox: tuple[int, int, int, int] | None = None
    white_point: int | None = None


@dataclass(frozen=True)
class ScanOnlyGraphic:
    """Archival crop `<NNNN>.g<k>.png` that has no paired `.svg` file yet."""

    edition: str
    folio: str
    graphic_id: str
    scan_png: Path
    caption: str = ""
    graphic_type: str = "diagram"
    publish_png: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "edition": self.edition,
            "folio": self.folio,
            "graphic_id": self.graphic_id,
            "scan_png": str(self.scan_png),
            "caption": self.caption,
            "type": self.graphic_type,
            "publish_png": self.publish_png,
        }


@dataclass
class CompareResult:
    """Comparison metrics and optional composite path for a single SVG/scan pair."""

    edition: str
    folio: str
    graphic_id: str
    scan_png: Path
    svg_path: Path
    width: int
    height: int
    svg_viewbox: tuple[float, float, float, float] | None
    aspect_diff_pct: float
    svg_on_scan_pct: float
    scan_covered_pct: float
    f1_score: float
    scan_ink_pixels: int
    svg_ink_pixels: int
    warnings: list[str]
    compare_png: Path | None = None
    caption: str = ""
    graphic_type: str = "diagram"
    diagram_bbox: tuple[int, int, int, int] | None = None

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["scan_png"] = str(self.scan_png)
        payload["svg_path"] = str(self.svg_path)
        payload["compare_png"] = str(self.compare_png) if self.compare_png else None
        payload["svg_viewbox"] = list(self.svg_viewbox) if self.svg_viewbox else None
        payload["diagram_bbox"] = list(self.diagram_bbox) if self.diagram_bbox else None
        return payload


def _parse_diagram_bbox(raw: Any) -> tuple[int, int, int, int] | None:
    if not isinstance(raw, (list, tuple)) or len(raw) != 4:
        return None
    try:
        vals = tuple(round(float(v)) for v in raw)
    except (TypeError, ValueError):
        return None
    if vals[2] <= 0 or vals[3] <= 0:
        return None
    return vals  # type: ignore[return-value]


def _parse_white_point(raw: Any) -> int | None:
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        val = round(float(raw))
        return val if 1 <= val <= 255 else None
    if isinstance(raw, (list, tuple)) and len(raw) == 3:
        try:
            r, g, b = (float(x) for x in raw)
        except (TypeError, ValueError):
            return None
        lum = round(0.299 * r + 0.587 * g + 0.114 * b)
        return lum if 1 <= lum <= 255 else None
    return None


def _load_folio_graphic_meta(json_path: Path) -> tuple[dict[str, dict[str, Any]], int | None]:
    """Load graphic entries keyed by id and optional folio-level white_point."""
    import json

    if not json_path.is_file():
        return {}, None
    try:
        data = json.loads(json_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}, None
    entries = data.get("graphics") or data.get("figures") or []
    out: dict[str, dict[str, Any]] = {}
    for item in entries:
        if isinstance(item, dict) and item.get("id"):
            out[str(item["id"])] = item
    return out, _parse_white_point(data.get("white_point"))


def discover_folio_graphics(
    repo_path: Path,
    edition: str | None = None,
    folio: str | None = None,
    graphic: str | None = None,
) -> tuple[list[GraphicPair], list[ScanOnlyGraphic]]:
    """Discover `.g<k>.png`/`.svg` pairs and scan-only crops across `resources/*/folios/`."""
    resources_dir = Path(repo_path).resolve() / "resources"
    if not resources_dir.is_dir():
        return [], []

    edition_dirs: list[Path] = []
    if edition:
        cand = resources_dir / edition
        if cand.is_dir() and (cand / "folios").is_dir():
            edition_dirs.append(cand)
    else:
        for cand in sorted(resources_dir.iterdir()):
            if cand.is_dir() and (cand / "folios").is_dir():
                edition_dirs.append(cand)

    pairs: list[GraphicPair] = []
    scan_only: list[ScanOnlyGraphic] = []

    for ed_dir in edition_dirs:
        ed_name = ed_dir.name
        folios_dir = ed_dir / "folios"
        meta_cache: dict[str, tuple[dict[str, dict[str, Any]], int | None]] = {}

        for png_path in sorted(folios_dir.glob("*.g*.png")):
            m = _GRAPHIC_STEM_RE.match(png_path.stem)
            if not m:
                continue
            folio_id, g_id = m.group(1), m.group(2)
            full_gid = f"{folio_id}.{g_id}"

            if folio and folio != folio_id:
                continue
            if graphic and graphic not in (full_gid, g_id):
                continue

            if folio_id not in meta_cache:
                meta_cache[folio_id] = _load_folio_graphic_meta(folios_dir / f"{folio_id}.json")
            folio_entries, folio_wp = meta_cache[folio_id]
            meta = folio_entries.get(g_id, {})
            caption = str(meta.get("caption") or meta.get("alt") or "")
            g_type = str(meta.get("type") or "diagram")
            pub_png = bool(meta.get("publish_png", False))
            diag_bbox = _parse_diagram_bbox(meta.get("diagram_bbox"))
            white_pt = _parse_white_point(meta.get("white_point")) or folio_wp

            svg_path = png_path.with_suffix(".svg")
            if svg_path.is_file():
                pairs.append(
                    GraphicPair(
                        edition=ed_name,
                        folio=folio_id,
                        graphic_id=full_gid,
                        scan_png=png_path,
                        svg_path=svg_path,
                        caption=caption,
                        graphic_type=g_type,
                        publish_png=pub_png,
                        diagram_bbox=diag_bbox,
                        white_point=white_pt,
                    )
                )
            else:
                scan_only.append(
                    ScanOnlyGraphic(
                        edition=ed_name,
                        folio=folio_id,
                        graphic_id=full_gid,
                        scan_png=png_path,
                        caption=caption,
                        graphic_type=g_type,
                        publish_png=pub_png,
                    )
                )

    return pairs, scan_only


def _parse_viewbox(svg_root: ET.Element) -> tuple[float, float, float, float] | None:
    vb = svg_root.attrib.get("viewBox", "").strip()
    if not vb:
        return None
    parts = [p for p in re.split(r"[\s,]+", vb) if p]
    if len(parts) != 4:
        return None
    try:
        vals = tuple(float(x) for x in parts)
    except ValueError:
        return None
    if vals[2] <= 0 or vals[3] <= 0:
        return None
    return vals  # type: ignore[return-value]


def inspect_svg_conformance(svg_text: str) -> tuple[tuple[float, float, float, float] | None, list[str]]:
    """Inspect SVG XML for canonical 5-layer structure, viewBox, and script/ID hygiene."""
    warnings: list[str] = []
    try:
        cleaned = re.sub(r"^\s*<\?xml[^>]*\?>\s*", "", svg_text)
        cleaned = re.sub(r"^\s*<!DOCTYPE[^>]*>\s*", "", cleaned)
        root = ET.fromstring(cleaned)
    except ET.ParseError as exc:
        return None, [f"XML parse error: {exc}"]

    viewbox = _parse_viewbox(root)
    if viewbox is None:
        warnings.append("missing or invalid viewBox")

    found_layers: set[str] = set()
    has_exec_script = False
    colon_ids: list[str] = []
    has_italic_label = False

    for elem in root.iter():
        local = elem.tag.split("}", 1)[-1]
        layer = elem.attrib.get("data-layer", "").strip()
        if layer:
            found_layers.add(layer)

        if local == "script":
            stype = elem.attrib.get("type", "").strip().lower()
            if stype != "application/json":
                has_exec_script = True

        el_id = elem.attrib.get("id", "")
        if ":" in el_id:
            colon_ids.append(el_id)

        cls_tokens = set(elem.attrib.get("class", "").split())
        if local in ("text", "tspan") or "geom-label" in cls_tokens:
            style_str = elem.attrib.get("style", "").lower()
            if (
                elem.attrib.get("font-style", "").strip().lower() == "italic"
                or "font-style:italic" in style_str.replace(" ", "")
            ) and "geom-label-roman" not in cls_tokens and "geom-label-italic" not in cls_tokens:
                has_italic_label = True

        if local == "style" and elem.text:
            css_compact = elem.text.lower().replace(" ", "")
            if ".geom-label{" in css_compact and "font-style:italic" in css_compact:
                has_italic_label = True

    missing_layers = [lyr for lyr in _CANONICAL_LAYERS if lyr not in found_layers]
    if missing_layers:
        warnings.append(f"missing data-layer: {', '.join(missing_layers)}")
    if has_exec_script:
        warnings.append("executable <script> inside SVG")
    if colon_ids:
        warnings.append(f"non-NCName colon id: {colon_ids[0]}")
    if has_italic_label:
        warnings.append("italic geometric labels (expected upright bold sans-serif)")

    return viewbox, warnings


def _prepare_light_svg(raw_svg: str) -> str:
    """Sanitize SVG with explicit light-mode print tokens so Inkscape matches paper ink."""
    # Ensure light-mode root tokens exist before baking so @media dark never triggers
    baked = _sanitize_svg_fragment(raw_svg, prefix="cmp")
    baked = baked.replace("currentColor", _LIGHT_MODE_VAR_FALLBACK["--geom-fg"])
    for var_name, hex_val in _LIGHT_MODE_VAR_FALLBACK.items():
        baked = re.sub(
            rf"var\(\s*{re.escape(var_name)}\s*(?:,[^)]+)?\)",
            hex_val,
            baked,
        )
    return baked


def render_svg_to_png(svg_path: Path, width: int, height: int, out_png: Path) -> None:
    """Rasterize an SVG onto a crisp white background at exact pixel `(width, height)`."""
    inkscape = shutil.which("inkscape")
    rsvg = shutil.which("rsvg-convert")
    if not inkscape and not rsvg:
        raise RuntimeError("Neither `inkscape` nor `rsvg-convert` is available to rasterize SVGs.")

    raw_svg = svg_path.read_text(encoding="utf-8", errors="ignore")
    baked_svg = _prepare_light_svg(raw_svg)
    out_png.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".svg", encoding="utf-8", delete=False
    ) as tmp:
        tmp.write(baked_svg)
        tmp_svg_path = Path(tmp.name)

    try:
        if inkscape:
            subprocess.run(
                [
                    inkscape,
                    str(tmp_svg_path),
                    "--export-type=png",
                    "--export-background=#ffffff",
                    "--export-background-opacity=1",
                    f"--export-width={width}",
                    f"--export-height={height}",
                    f"--export-filename={out_png}",
                ],
                check=True,
                capture_output=True,
            )
        else:
            subprocess.run(
                [
                    rsvg,
                    "-w",
                    str(width),
                    "-h",
                    str(height),
                    "-b",
                    "#ffffff",
                    "-o",
                    str(out_png),
                    str(tmp_svg_path),
                ],
                check=True,
                capture_output=True,
            )
    finally:
        tmp_svg_path.unlink(missing_ok=True)


def _is_dark_background(gray: Image.Image) -> bool:
    """Detect whether corner pixels are dark (already-inverted white-on-black plates)."""
    w, h = gray.size
    if w < 4 or h < 4:
        return False
    corners = (
        gray.getpixel((1, 1)),
        gray.getpixel((w - 2, 1)),
        gray.getpixel((1, h - 2)),
        gray.getpixel((w - 2, h - 2)),
    )
    return (sum(corners) / 4.0) < 80.0


def _load_font(size: int) -> ImageFont.ImageFont | ImageFont.FreeTypeFont:
    candidates = (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
    )
    for fp in candidates:
        if Path(fp).is_file():
            try:
                return ImageFont.truetype(fp, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def _compose_compare_sheet(
    scan_panel_rgb: Image.Image,
    svg_panel_rgb: Image.Image,
    diff_panel_rgb: Image.Image,
    header_text: str,
    legend_text: str,
    out_compare_png: Path,
) -> None:
    """Assemble the 3-panel visual diff composite `(Scan | SVG | Registered Diff)`."""
    orig_w, orig_h = scan_panel_rgb.size
    max_panel_w = 960
    if orig_w > max_panel_w:
        scale = max_panel_w / float(orig_w)
        panel_w = max_panel_w
        panel_h = max(1, round(orig_h * scale))
        resamp = Image.Resampling.LANCZOS
        p_scan = scan_panel_rgb.resize((panel_w, panel_h), resamp)
        p_svg = svg_panel_rgb.resize((panel_w, panel_h), resamp)
        p_diff = diff_panel_rgb.resize((panel_w, panel_h), resamp)
    else:
        panel_w, panel_h = orig_w, orig_h
        p_scan = scan_panel_rgb
        p_svg = svg_panel_rgb
        p_diff = diff_panel_rgb

    pad = 16
    gutter = 14
    header_h = 56
    label_h = 26
    total_w = max(960, pad * 2 + panel_w * 3 + gutter * 2)
    total_h = header_h + label_h + panel_h + pad

    canvas = Image.new("RGB", (total_w, total_h), (242, 240, 235))
    draw = ImageDraw.Draw(canvas)

    # Dark telemetry header banner
    draw.rectangle([0, 0, total_w, header_h], fill=(22, 24, 29))
    font_hdr = _load_font(15)
    font_sub = _load_font(12)
    draw.text((pad, 9), header_text, fill=(238, 232, 218), font=font_hdr)
    draw.text((pad, 32), legend_text, fill=(176, 182, 192), font=font_sub)

    titles = ("1. Archival Scan Crop", "2. Vector SVG (Light Print)", "3. Registered Overlay Diff")
    panels = (p_scan, p_svg, p_diff)
    used_w = pad * 2 + panel_w * 3 + gutter * 2
    x_offset = (total_w - used_w) // 2 + pad

    for idx, (title, panel) in enumerate(zip(titles, panels, strict=True)):
        px = x_offset + idx * (panel_w + gutter)
        py = header_h + label_h
        draw.text((px, header_h + 6), title, fill=(38, 40, 46), font=font_sub)
        draw.rectangle([px - 1, py - 1, px + panel_w, py + panel_h], outline=(180, 176, 168))
        canvas.paste(panel, (px, py))

    out_compare_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_compare_png, format="PNG", optimize=True)


def _estimate_paper_threshold(gray: Image.Image, white_point: int | None = None) -> int:
    """Derive adaptive ink threshold from 85th-percentile paper luminance (fallback white_point)."""
    hist = gray.histogram()
    total = sum(hist)
    paper_bg: int | None = None
    if total > 0:
        target = total * 0.85
        cum = 0
        for val, count in enumerate(hist[:256]):
            cum += count
            if cum >= target:
                paper_bg = val
                break
    if paper_bg is None or paper_bg <= 0:
        paper_bg = white_point if white_point is not None else 255
    return min(200, max(90, int(paper_bg * 0.80)))


def compare_svg_to_scan(
    scan_png: Path,
    svg_path: Path,
    *,
    edition: str = "",
    folio: str = "",
    graphic_id: str = "",
    caption: str = "",
    graphic_type: str = "diagram",
    diagram_bbox: tuple[int, int, int, int] | None = None,
    white_point: int | None = None,
    out_compare_png: Path | None = None,
    tolerance: int = 4,
) -> CompareResult:
    """Compare a single `.svg` against its `.png` scan crop using Pillow dilation overlap."""
    svg_text = svg_path.read_text(encoding="utf-8", errors="ignore")
    viewbox, warnings = inspect_svg_conformance(svg_text)

    with Image.open(scan_png) as scan_raw:
        if scan_raw.mode in ("RGBA", "LA") or "transparency" in scan_raw.info:
            rgba = scan_raw.convert("RGBA")
            bg = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
            scan_rgb = Image.alpha_composite(bg, rgba).convert("RGB")
        else:
            scan_rgb = scan_raw.convert("RGB")

    active_bbox: tuple[int, int, int, int] | None = None
    if diagram_bbox is not None:
        bx, by, bw, bh = diagram_bbox
        sw, sh = scan_rgb.size
        x0 = max(0, bx)
        y0 = max(0, by)
        x1 = min(sw, bx + bw)
        y1 = min(sh, by + bh)
        if x1 > x0 and y1 > y0:
            scan_rgb = scan_rgb.crop((x0, y0, x1, y1))
            active_bbox = (x0, y0, x1 - x0, y1 - y0)

    width, height = scan_rgb.size
    aspect_diff_pct = 0.0
    if viewbox is not None:
        scan_ar = width / float(height)
        svg_ar = viewbox[2] / float(viewbox[3])
        if scan_ar > 0:
            aspect_diff_pct = abs(svg_ar - scan_ar) / scan_ar * 100.0
        if aspect_diff_pct > 2.0:
            warnings.append(f"aspect delta {aspect_diff_pct:.1f}%")

    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
        tmp_svg_png = Path(tmp.name)

    try:
        render_svg_to_png(svg_path, width, height, tmp_svg_png)
        with Image.open(tmp_svg_png) as svg_raw:
            if svg_raw.mode in ("RGBA", "LA") or "transparency" in svg_raw.info:
                rgba = svg_raw.convert("RGBA")
                bg = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
                svg_rgb = Image.alpha_composite(bg, rgba).convert("RGB")
            else:
                svg_rgb = svg_raw.convert("RGB")
            if svg_rgb.size != (width, height):
                svg_rgb = svg_rgb.resize((width, height), Image.Resampling.LANCZOS)
    finally:
        tmp_svg_png.unlink(missing_ok=True)

    scan_gray = scan_rgb.convert("L")
    if _is_dark_background(scan_gray):
        scan_gray_for_mask = ImageOps.invert(scan_gray)
    else:
        scan_gray_for_mask = scan_gray
    svg_gray = svg_rgb.convert("L")

    scan_thresh = _estimate_paper_threshold(scan_gray_for_mask, white_point=white_point)
    scan_mask = scan_gray_for_mask.point(lambda p, t=scan_thresh: 255 if p < t else 0, mode="L")
    svg_mask = svg_gray.point(lambda p: 255 if p < 210 else 0, mode="L")

    if tolerance > 0:
        kernel = 2 * tolerance + 1
        scan_dil = scan_mask.filter(ImageFilter.MaxFilter(kernel))
        svg_dil = svg_mask.filter(ImageFilter.MaxFilter(kernel))
    else:
        scan_dil = scan_mask
        svg_dil = svg_mask

    scan_ink_pixels = int(scan_mask.histogram()[255])
    svg_ink_pixels = int(svg_mask.histogram()[255])

    matched_svg_mask = ImageChops.darker(svg_mask, scan_dil)
    matched_scan_mask = ImageChops.darker(scan_mask, svg_dil)
    matched_svg_cnt = int(matched_svg_mask.histogram()[255])
    matched_scan_cnt = int(matched_scan_mask.histogram()[255])

    svg_on_scan_pct = (
        100.0 * matched_svg_cnt / svg_ink_pixels
        if svg_ink_pixels > 0
        else (100.0 if scan_ink_pixels == 0 else 0.0)
    )
    scan_covered_pct = (
        100.0 * matched_scan_cnt / scan_ink_pixels
        if scan_ink_pixels > 0
        else (100.0 if svg_ink_pixels == 0 else 0.0)
    )
    f1_score = (
        2.0 * svg_on_scan_pct * scan_covered_pct / (svg_on_scan_pct + scan_covered_pct)
        if (svg_on_scan_pct + scan_covered_pct) > 0
        else 0.0
    )

    if out_compare_png is not None:
        svg_only_mask = ImageChops.subtract(svg_mask, scan_dil)
        scan_only_mask = ImageChops.subtract(scan_mask, svg_dil)
        matched_any_mask = ImageChops.lighter(matched_svg_mask, matched_scan_mask)

        diff_rgb = Image.new("RGB", (width, height), (255, 255, 255))
        blue_layer = Image.new("RGB", (width, height), (59, 130, 200))
        red_layer = Image.new("RGB", (width, height), (220, 38, 38))
        green_layer = Image.new("RGB", (width, height), (22, 130, 62))

        diff_rgb = Image.composite(blue_layer, diff_rgb, scan_only_mask)
        diff_rgb = Image.composite(red_layer, diff_rgb, svg_only_mask)
        diff_rgb = Image.composite(green_layer, diff_rgb, matched_any_mask)

        label_id = f"{edition} · {graphic_id}" if edition else (graphic_id or svg_path.stem)
        warn_str = f" | WARN: {'; '.join(warnings)}" if warnings else " | OK"
        hdr = (
            f"{label_id} ({width}x{height})  |  "
            f"SVG->Scan: {svg_on_scan_pct:.1f}%  |  "
            f"Scan->SVG: {scan_covered_pct:.1f}%  |  "
            f"F1: {f1_score:.1f}%{warn_str}"
        )
        legend = (
            f"Tolerance: ±{tolerance}px  |  Aspect Δ: {aspect_diff_pct:.1f}%  |  "
            "Overlay: Green = matched ink, Red = SVG-only (misaligned/extra), Blue = Scan-only (missing strokes/text)"
        )
        _compose_compare_sheet(
            scan_rgb,
            svg_rgb,
            diff_rgb,
            hdr,
            legend,
            out_compare_png,
        )

    return CompareResult(
        edition=edition or scan_png.parent.parent.name,
        folio=folio or scan_png.name.split(".", 1)[0],
        graphic_id=graphic_id or scan_png.stem,
        scan_png=scan_png,
        svg_path=svg_path,
        width=width,
        height=height,
        svg_viewbox=viewbox,
        aspect_diff_pct=round(aspect_diff_pct, 2),
        svg_on_scan_pct=round(svg_on_scan_pct, 2),
        scan_covered_pct=round(scan_covered_pct, 2),
        f1_score=round(f1_score, 2),
        scan_ink_pixels=scan_ink_pixels,
        svg_ink_pixels=svg_ink_pixels,
        warnings=warnings,
        compare_png=out_compare_png,
        caption=caption,
        graphic_type=graphic_type,
        diagram_bbox=active_bbox,
    )


def compare_repo_graphics(
    repo_path: Path,
    *,
    edition: str | None = None,
    folio: str | None = None,
    graphic: str | None = None,
    out_dir: Path | None = None,
    tolerance: int = 4,
    render_images: bool = True,
) -> dict[str, Any]:
    """Compare all matched `.g<k>.png`/`.svg` folio graphics in a repository."""
    repo_root = Path(repo_path).resolve()
    pairs, scan_only = discover_folio_graphics(
        repo_root,
        edition=edition,
        folio=folio,
        graphic=graphic,
    )

    if render_images and out_dir is None:
        out_dir = Path("/tmp/publish_folio_compare") / repo_root.name

    results: list[CompareResult] = []
    for pair in pairs:
        compare_png = (
            (out_dir / pair.edition / f"{pair.graphic_id}_compare.png")
            if render_images and out_dir is not None
            else None
        )
        res = compare_svg_to_scan(
            pair.scan_png,
            pair.svg_path,
            edition=pair.edition,
            folio=pair.folio,
            graphic_id=pair.graphic_id,
            caption=pair.caption,
            graphic_type=pair.graphic_type,
            diagram_bbox=pair.diagram_bbox,
            white_point=pair.white_point,
            out_compare_png=compare_png,
            tolerance=tolerance,
        )
        results.append(res)

    results.sort(key=lambda r: (r.f1_score, r.svg_on_scan_pct, r.edition, r.graphic_id))

    avg_f1 = (
        round(sum(r.f1_score for r in results) / len(results), 2)
        if results
        else 0.0
    )
    avg_precision = (
        round(sum(r.svg_on_scan_pct for r in results) / len(results), 2)
        if results
        else 0.0
    )
    avg_recall = (
        round(sum(r.scan_covered_pct for r in results) / len(results), 2)
        if results
        else 0.0
    )

    return {
        "ok": True,
        "repo": str(repo_root),
        "repo_name": repo_root.name,
        "tolerance": tolerance,
        "out_dir": str(out_dir) if render_images and out_dir is not None else None,
        "matched_count": len(results),
        "scan_only_count": len(scan_only),
        "avg_svg_on_scan_pct": avg_precision,
        "avg_scan_covered_pct": avg_recall,
        "avg_f1_score": avg_f1,
        "results": [r.to_dict() for r in results],
        "scan_only": [s.to_dict() for s in scan_only],
    }
