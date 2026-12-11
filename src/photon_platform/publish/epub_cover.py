"""Deterministic GEOMETOR Press EPUB 3 cover generator (`1600×2560` RGB JPEG).

Synthesizes publication-grade e-reader cover artwork aligned with the three
GEOMETOR Press lookbook archetypes (`nocturnal`, `aldine`, `blueprint`) directly
from a Book Codex's frontmatter metadata and hero `:card_image:`, or fits an
explicit `:cover_image:` override when provided.
"""

from __future__ import annotations

import math
import re
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont, ImageOps

COVER_WIDTH = 1600
COVER_HEIGHT = 2560
_COVER_MAX_BYTES = 4_500_000

_SERIES_CATALOG: dict[str, tuple[str, str]] = {
    "fontes": ("Classics", "#b8860b"),
    "noetica": ("Foundations", "#8b3a3a"),
    "synthesis": ("Constructions", "#2b5b84"),
    "natura": ("Nature", "#2e6f40"),
    "architectura": ("Systems", "#5a4fcf"),
}

_REPO_SERIES: dict[str, str] = {
    # Fontes Geometrici
    "apollonius": "fontes",
    "archimedes": "fontes",
    "byrne": "fontes",
    "ceva": "fontes",
    "cusa": "fontes",
    "durer": "fontes",
    "euclid": "fontes",
    "fibonacci": "fontes",
    "heron": "fontes",
    "kepler": "fontes",
    "menelaus": "fontes",
    "nicomachus": "fontes",
    "pacioli": "fontes",
    "pappus": "fontes",
    "pascal": "fontes",
    "piero": "fontes",
    "ptolemy": "fontes",
    # Bibliotheca Noetica
    "aquinas": "noetica",
    "aristotle": "noetica",
    "bertrand-russell": "noetica",
    "hilbert": "noetica",
    "hoenen": "noetica",
    "klein": "noetica",
    "pasch": "noetica",
    "plato": "noetica",
    "poincare": "noetica",
    "proclus": "noetica",
    "staudt": "noetica",
    # Synthesis & Constructio
    "altshiller-court": "synthesis",
    "casey": "synthesis",
    "divine": "synthesis",
    "elements": "synthesis",
    "etc": "synthesis",
    "euler": "synthesis",
    "feuerbach": "synthesis",
    "fundamentals": "synthesis",
    "gibert": "synthesis",
    "heptadecagon": "synthesis",
    "huntley": "synthesis",
    "knott": "synthesis",
    "lemoine": "synthesis",
    "levels": "synthesis",
    "livio": "synthesis",
    "mascheroni": "synthesis",
    "petersen": "synthesis",
    "polyhedra": "synthesis",
    "posamentier": "synthesis",
    "steiner": "synthesis",
    "trees": "synthesis",
    "wildberger": "synthesis",
    # Morphogenesis & Natura
    "haeckel": "natura",
    "hambidge": "natura",
    "kayser": "natura",
    "kepes": "natura",
    "phyllotaxis": "natura",
    "thompson": "natura",
    "turing": "natura",
    "walter-russell": "natura",
}

_PALETTES: dict[str, dict[str, Any]] = {
    "nocturnal": {
        "dark": True,
        "bg": (20, 21, 25),
        "border_outer": (196, 162, 82),
        "border_inner": (162, 132, 64),
        "kicker": (208, 174, 92),
        "title": (232, 202, 122),
        "subtitle": (216, 207, 191),
        "divider": (182, 149, 74),
        "author": (208, 198, 178),
        "imprint": (212, 179, 98),
        "emblem_primary": (235, 228, 214),
        "emblem_accent": (218, 182, 96),
    },
    "aldine": {
        "dark": False,
        "bg": (245, 240, 229),
        "border_outer": (43, 39, 35),
        "border_inner": (74, 67, 60),
        "kicker": (139, 58, 58),
        "title": (24, 22, 20),
        "subtitle": (61, 56, 50),
        "divider": (146, 134, 118),
        "author": (38, 35, 32),
        "imprint": (38, 35, 32),
        "emblem_primary": (28, 26, 24),
        "emblem_accent": (139, 58, 58),
    },
    "blueprint": {
        "dark": True,
        "bg": (18, 30, 40),
        "border_outer": (199, 167, 91),
        "border_inner": (120, 148, 168),
        "kicker": (212, 182, 106),
        "title": (240, 232, 216),
        "subtitle": (185, 202, 216),
        "divider": (186, 156, 86),
        "author": (214, 206, 190),
        "imprint": (223, 212, 190),
        "emblem_primary": (236, 229, 214),
        "emblem_accent": (125, 188, 226),
    },
}

_FONT_CANDIDATES: dict[str, tuple[str, ...]] = {
    "display_bold": (
        "/usr/share/fonts/truetype/noto/NotoSerif-Bold.ttf",
        "/usr/share/fonts/opentype/urw-base35/P052-Bold.otf",
        "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
    ),
    "serif_bold": (
        "/usr/share/fonts/truetype/noto/NotoSerif-Bold.ttf",
        "/usr/share/fonts/opentype/urw-base35/P052-Bold.otf",
        "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
    ),
    "serif_italic": (
        "/usr/share/fonts/truetype/noto/NotoSerif-Italic.ttf",
        "/usr/share/fonts/opentype/urw-base35/P052-Italic.otf",
        "/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Italic.ttf",
    ),
    "serif_regular": (
        "/usr/share/fonts/truetype/noto/NotoSerif-Regular.ttf",
        "/usr/share/fonts/opentype/urw-base35/P052-Roman.otf",
        "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
    ),
}


def _hex_to_rgb(color: str) -> tuple[int, int, int] | None:
    cleaned = color.strip().lstrip("#")
    if len(cleaned) == 6:
        try:
            return (
                int(cleaned[0:2], 16),
                int(cleaned[2:4], 16),
                int(cleaned[4:6], 16),
            )
        except ValueError:
            return None
    return None


def _clean_rst_text(raw: str) -> str:
    """Strip inline RST markup from frontmatter strings for clean cover typography."""
    text = (raw or "").strip()
    if not text:
        return ""
    text = re.sub(r":[A-Za-z0-9_+-]+:`([^`<]+?)(?:\s*<[^>]+>)?`", r"\1", text)
    text = re.sub(r"``([^`]+)``", r"\1", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    text = re.sub(r"\*([^*]+)\*", r"\1", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _load_font(kind: str, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in _FONT_CANDIDATES.get(kind, ()):
        if Path(path).is_file():
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def _text_size(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
) -> tuple[int, int]:
    bbox = draw.textbbox((0, 0), text, font=font)
    return int(bbox[2] - bbox[0]), int(bbox[3] - bbox[1])


def _measure_tracked_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    tracking: int,
) -> int:
    if not text:
        return 0
    total = 0
    for idx, ch in enumerate(text):
        w = int(draw.textlength(ch, font=font))
        total += w
        if idx < len(text) - 1:
            total += tracking
    return total


def _draw_tracked_centered(
    draw: ImageDraw.ImageDraw,
    center_x: int,
    y: int,
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    fill: tuple[int, int, int],
    tracking: int = 4,
) -> int:
    total_w = _measure_tracked_text(draw, text, font, tracking)
    cur_x = float(center_x - total_w / 2.0)
    for idx, ch in enumerate(text):
        draw.text((cur_x, y), ch, font=font, fill=fill)
        cur_x += draw.textlength(ch, font=font)
        if idx < len(text) - 1:
            cur_x += tracking
    _, h = _text_size(draw, text, font)
    return h


def _wrap_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    max_width: int,
    *,
    max_lines: int = 4,
    tracking: int = 0,
) -> list[str]:
    words = text.split()
    if not words:
        return []

    def _width(cand: str) -> int:
        if tracking > 0:
            return _measure_tracked_text(draw, cand, font, tracking)
        return _text_size(draw, cand, font)[0]

    lines: list[str] = []
    cur: list[str] = []
    for word in words:
        trial = " ".join([*cur, word])
        if cur and _width(trial) > max_width:
            lines.append(" ".join(cur))
            cur = [word]
            if len(lines) == max_lines - 1:
                continue
        else:
            cur.append(word)
    if cur:
        lines.append(" ".join(cur))

    if len(lines) > max_lines:
        kept = lines[: max_lines - 1]
        tail = " ".join(lines[max_lines - 1 :])
        while tail and _width(tail + "…") > max_width and " " in tail:
            tail = tail.rsplit(" ", 1)[0]
        kept.append(f"{tail}…" if len(lines) > max_lines else tail)
        lines = kept

    # Rebalance two lines if the second line is a tiny orphan word
    if len(lines) == 2 and len(lines[1].split()) == 1 and len(lines[0].split()) >= 3:
        w0 = lines[0].split()
        cand_a = " ".join(w0[:-1])
        cand_b = f"{w0[-1]} {lines[1]}"
        if _width(cand_a) <= max_width and _width(cand_b) <= max_width:
            lines = [cand_a, cand_b]

    return lines


def _resolve_series(repo_name: str, metadata: dict[str, Any]) -> tuple[str, str, str]:
    raw_series = str(metadata.get("series") or "").strip().lower()
    if raw_series in _SERIES_CATALOG:
        title, accent = _SERIES_CATALOG[raw_series]
        return raw_series, title, accent

    repo_key = repo_name.strip().lower()
    series_key = _REPO_SERIES.get(repo_key, "fontes")
    title, accent = _SERIES_CATALOG.get(series_key, ("Fontes Geometrici", "#b8860b"))
    return series_key, title, accent


def _select_palette(
    repo_name: str,
    series_key: str,
    series_accent: str,
    metadata: dict[str, Any],
) -> dict[str, Any]:
    explicit = str(metadata.get("cover_theme") or "").strip().lower()
    media_style = str(metadata.get("media_style") or "").strip().lower()
    repo_key = repo_name.strip().lower()

    if explicit in _PALETTES:
        theme = explicit
    elif media_style == "dark-plate":
        theme = "nocturnal"
    elif (
        media_style in ("matted-plate", "plate")
        or repo_key in ("byrne", "haeckel")
        or series_key == "noetica"
    ):
        theme = "aldine"
    elif series_key == "synthesis":
        theme = "blueprint"
    else:
        theme = "nocturnal"

    palette = dict(_PALETTES[theme])
    palette["name"] = theme
    accent_rgb = _hex_to_rgb(series_accent)
    if not palette["dark"] and accent_rgb is not None:
        palette["kicker"] = accent_rgb
        palette["emblem_accent"] = accent_rgb
    return palette


def _resolve_asset_path(
    raw_ref: str,
    docsrc_dir: Path,
    book_srcdir: Path,
) -> Path | None:
    ref = (raw_ref or "").strip()
    if not ref or ref.startswith(("http://", "https://", "data:")):
        return None
    rel = ref.lstrip("/")
    candidates = [
        docsrc_dir / rel,
        book_srcdir / rel,
        docsrc_dir / "_static" / rel,
        book_srcdir / "_static" / rel,
    ]
    raw_path = Path(ref)
    if raw_path.is_absolute():
        candidates.insert(0, raw_path)
    for cand in candidates:
        if cand.is_file():
            return cand.resolve()
    return None


def _trim_transparent_margin(im: Image.Image) -> Image.Image:
    rgba = im.convert("RGBA")
    bbox = rgba.getbbox()
    return rgba.crop(bbox) if bbox else rgba


def _trim_white_margin(im: Image.Image, *, lum_thresh: int = 246) -> Image.Image:
    rgba = im.convert("RGBA")
    w, h = rgba.size
    px = rgba.load()
    min_x, min_y = w, h
    max_x, max_y = -1, -1
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a < 12:
                continue
            lum = (r * 299 + g * 587 + b * 114) // 1000
            if lum < lum_thresh:
                min_x = min(min_x, x)
                max_x = max(max_x, x)
                min_y = min(min_y, y)
                max_y = max(max_y, y)
    if max_x >= min_x and max_y >= min_y:
        return rgba.crop((min_x, min_y, max_x + 1, max_y + 1))
    return rgba


def _trim_dark_margin(im: Image.Image, *, lum_thresh: int = 24) -> Image.Image:
    rgba = im.convert("RGBA")
    w, h = rgba.size
    px = rgba.load()
    min_x, min_y = w, h
    max_x, max_y = -1, -1
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a < 12:
                continue
            lum = (r * 299 + g * 587 + b * 114) // 1000
            if lum > lum_thresh:
                min_x = min(min_x, x)
                max_x = max(max_x, x)
                min_y = min(min_y, y)
                max_y = max(max_y, y)
    if max_x >= min_x and max_y >= min_y:
        return rgba.crop((min_x, min_y, max_x + 1, max_y + 1))
    return rgba


def _border_luminance(im: Image.Image) -> int:
    """Return median luminance along the outer perimeter of an RGBA image."""
    rgba = im.convert("RGBA")
    w, h = rgba.size
    if w == 0 or h == 0:
        return 255
    samples: list[int] = []
    step_x = max(1, w // 8)
    step_y = max(1, h // 8)
    for x in range(0, w, step_x):
        for y in (0, max(0, h - 1)):
            r, g, b, a = rgba.getpixel((x, y))
            if a >= 20:
                samples.append((r * 299 + g * 587 + b * 114) // 1000)
    for y in range(0, h, step_y):
        for x in (0, max(0, w - 1)):
            r, g, b, a = rgba.getpixel((x, y))
            if a >= 20:
                samples.append((r * 299 + g * 587 + b * 114) // 1000)
    if not samples:
        return 0
    samples.sort()
    return samples[len(samples) // 2]


def _prepare_dark_plate_raster(asset_path: Path, box_w: int, box_h: int) -> Image.Image | None:
    """Render archival woodcuts/copperplates as luminous ivory ink directly on obsidian."""
    try:
        raw = Image.open(asset_path).convert("RGBA")
    except OSError:
        return None

    border_lum = _border_luminance(raw)
    if border_lum < 80:
        # Already inverted archival dark-plate (white/ivory ink on black background)
        trimmed = _trim_dark_margin(raw, lum_thresh=24)
        trimmed.thumbnail((box_w, box_h), Image.Resampling.LANCZOS)
        w, h = trimmed.size
        px = trimmed.load()
        for y in range(h):
            for x in range(w):
                r, g, b, a = px[x, y]
                if a < 10:
                    px[x, y] = (0, 0, 0, 0)
                    continue
                lum = (r * 299 + g * 587 + b * 114) // 1000
                if lum <= 20:
                    px[x, y] = (0, 0, 0, 0)
                else:
                    strength = min(1.0, max(0.0, (lum - 18) / 185.0))
                    ink_alpha = int((strength**0.82) * 255)
                    px[x, y] = (240, 232, 214, (ink_alpha * a) // 255)
        return _trim_transparent_margin(trimmed)

    # Traditional black-ink-on-white-paper scan: strip white ground, lift ink to ivory
    trimmed = _trim_white_margin(raw)
    trimmed.thumbnail((box_w, box_h), Image.Resampling.LANCZOS)
    w, h = trimmed.size
    px = trimmed.load()
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a < 10:
                px[x, y] = (0, 0, 0, 0)
                continue
            lum = (r * 299 + g * 587 + b * 114) // 1000
            if lum >= 228:
                px[x, y] = (0, 0, 0, 0)
            else:
                ink_strength = min(1.0, max(0.0, (228 - lum) / 170.0))
                ink_alpha = int((ink_strength**0.82) * 255)
                px[x, y] = (239, 230, 212, (ink_alpha * a) // 255)
    return _trim_transparent_margin(trimmed)


def _prepare_light_plate_raster(
    asset_path: Path,
    box_w: int,
    box_h: int,
    *,
    mat_border: tuple[int, int, int] | None = None,
) -> Image.Image | None:
    """Prepare polychrome diagrams (Byrne) or full-color plates (Haeckel) for Aldine rag."""
    try:
        raw = Image.open(asset_path).convert("RGBA")
    except OSError:
        return None

    w0, h0 = raw.size
    corners = [
        raw.getpixel((0, 0)),
        raw.getpixel((max(0, w0 - 1), 0)),
        raw.getpixel((0, max(0, h0 - 1))),
        raw.getpixel((max(0, w0 - 1), max(0, h0 - 1))),
    ]
    light_corners = sum(
        1
        for r, g, b, a in corners
        if a < 20 or ((r * 299 + g * 587 + b * 114) // 1000 >= 232 and (max(r, g, b) - min(r, g, b)) < 20)
    )

    if light_corners >= 3:
        # Polychrome figure on white paper: trim margin and key neutral white to transparent
        trimmed = _trim_white_margin(raw)
        trimmed.thumbnail((box_w, box_h), Image.Resampling.LANCZOS)
        w, h = trimmed.size
        px = trimmed.load()
        for y in range(h):
            for x in range(w):
                r, g, b, a = px[x, y]
                if a < 10:
                    continue
                lum = (r * 299 + g * 587 + b * 114) // 1000
                spread = max(r, g, b) - min(r, g, b)
                if lum >= 242 and spread < 18:
                    px[x, y] = (r, g, b, 0)
        return _trim_transparent_margin(trimmed)

    # Full-bleed color plate (e.g., Haeckel Kunstformen): frame neatly with thin rule
    framed = raw.copy()
    framed.thumbnail((box_w - 28, box_h - 28), Image.Resampling.LANCZOS)
    if mat_border is None:
        return framed
    pad = 12
    out = Image.new("RGBA", (framed.width + pad * 2, framed.height + pad * 2), (0, 0, 0, 0))
    draw = ImageDraw.Draw(out)
    draw.rectangle(
        [0, 0, out.width - 1, out.height - 1],
        outline=(*mat_border, 180),
        width=2,
    )
    out.alpha_composite(framed, dest=(pad, pad))
    return out


def _prepare_svg_artwork(
    asset_path: Path,
    box_w: int,
    box_h: int,
    *,
    palette: dict[str, Any],
) -> Image.Image | None:
    """Bake CSS into SVG 1.1 attributes and rasterize cleanly for dark or light covers."""
    inkscape = shutil.which("inkscape")
    if not inkscape:
        return None

    from .epub_postprocess import _sanitize_svg_fragment

    raw_svg = asset_path.read_text(encoding="utf-8", errors="ignore")
    dark = bool(palette["dark"])
    accent_hex = (
        "#d9b65c"
        if palette["name"] == "nocturnal"
        else ("#6fb7e0" if palette["name"] == "blueprint" else "#8b3a3a")
    )
    primary_hex = "#ebe4d8" if dark else "#1c1917"
    halo_hex = "#121e28" if palette["name"] == "blueprint" else ("#141519" if dark else "#f5f0e5")

    # Resolve all SVG CSS rules/variables/specificity cleanly before Inkscape sees the SVG
    baked_svg = _sanitize_svg_fragment(raw_svg, prefix="cov")
    baked_svg = baked_svg.replace("currentColor", primary_hex)

    neutral_dark_hexes = {"#18181b", "#1c1917", "#111827", "#0f172a", "#000000", "#000", "#222222", "#333333"}
    try:
        ET.register_namespace("", "http://www.w3.org/2000/svg")
        root = ET.fromstring(baked_svg)
        for elem in root.iter():
            local = elem.tag.split("}", 1)[-1]
            cls_tokens = set(elem.attrib.get("class", "").split())
            if local in ("text", "tspan") or "geom-label" in cls_tokens or "geom-label-roman" in cls_tokens:
                elem.attrib["fill"] = primary_hex
                elem.attrib["stroke"] = "none"
            if dark:
                for attr in ("stroke", "fill"):
                    val = elem.attrib.get(attr, "").strip().lower()
                    if val in neutral_dark_hexes:
                        elem.attrib[attr] = primary_hex
                    elif val == "#b47814":
                        elem.attrib[attr] = accent_hex
                if cls_tokens & {"geom-point", "Point", "geom-dot"}:
                    elem.attrib["fill"] = accent_hex
                    elem.attrib["stroke"] = halo_hex
            if local == "polygon" and "geom-polygon" in cls_tokens:
                fill_val = elem.attrib.get("fill", "").strip().lower()
                if fill_val and fill_val != "none":
                    try:
                        cur_op = float(elem.attrib.get("fill-opacity", "1.0"))
                    except ValueError:
                        cur_op = 1.0
                    if cur_op > 0.14 or "fill-opacity" not in elem.attrib:
                        elem.attrib["fill-opacity"] = "0.08" if dark else "0.05"
        svg_txt = ET.tostring(root, encoding="unicode")
    except ET.ParseError:
        svg_txt = baked_svg

    with tempfile.TemporaryDirectory() as tmpd:
        tmp_svg = Path(tmpd) / "cover_art.svg"
        tmp_png = Path(tmpd) / "cover_art.png"
        tmp_svg.write_text(svg_txt, encoding="utf-8")
        proc = subprocess.run(
            [
                inkscape,
                str(tmp_svg),
                "--export-type=png",
                f"--export-filename={tmp_png}",
                "--export-width=2000",
            ],
            capture_output=True,
            timeout=20,
            check=False,
        )
        if proc.returncode != 0 or not tmp_png.is_file():
            return None
        try:
            im = Image.open(tmp_png).convert("RGBA")
        except OSError:
            return None

    trimmed = _trim_transparent_margin(im)
    trimmed.thumbnail((box_w, box_h), Image.Resampling.LANCZOS)

    if dark:
        w, h = trimmed.size
        px = trimmed.load()
        for y in range(h):
            for x in range(w):
                r, g, b, a = px[x, y]
                if a < 10:
                    continue
                lum = (r * 299 + g * 587 + b * 114) // 1000
                spread = max(r, g, b) - min(r, g, b)
                if spread < 38 and lum < 135:
                    lift = 236 - int(lum * 0.25)
                    px[x, y] = (lift, max(0, lift - 7), max(0, lift - 20), a)

    return trimmed


def _render_vesica_phi_emblem(
    size: int,
    *,
    primary: tuple[int, int, int],
    accent: tuple[int, int, int],
) -> Image.Image:
    """Render a crisp 2x-supersampled Vesica-to-Phi geometric emblem fallback."""
    scale = 2
    s = size * scale
    canvas = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)

    cx = s // 2
    cy = s // 2
    r = int(s * 0.23)
    left_c = (cx - r // 2, cy)
    right_c = (cx + r // 2, cy)

    lw_main = 5
    lw_thin = 3

    # Subtle outer circumcircle and golden ratio divider lines
    outer_r = int(r * 1.62)
    draw.ellipse(
        [cx - outer_r, cy - outer_r, cx + outer_r, cy + outer_r],
        outline=(*primary, 95),
        width=lw_thin,
    )
    draw.line([(cx - outer_r, cy), (cx + outer_r, cy)], fill=(*primary, 85), width=lw_thin)
    draw.line([(cx, cy - outer_r), (cx, cy + outer_r)], fill=(*primary, 85), width=lw_thin)

    # Twin intersecting Vesica Piscis circles
    for ocx, ocy in (left_c, right_c):
        draw.ellipse(
            [ocx - r, ocy - r, ocx + r, ocy + r],
            outline=(*primary, 235),
            width=lw_main,
        )

    # Inscribed Vesica vertical axis & equilateral diamond / triangle
    h_tri = round(r * math.sqrt(3) / 2.0)
    top_v = (cx, cy - h_tri)
    bot_v = (cx, cy + h_tri)
    draw.polygon(
        [left_c, top_v, right_c, bot_v],
        outline=(*accent, 230),
        width=lw_main,
    )
    draw.line([top_v, bot_v], fill=(*accent, 210), width=lw_thin)

    # Golden extension chord & vertex dots
    phi_dx = round(r * (math.sqrt(5) - 1) / 2.0)
    draw.rectangle(
        [cx - phi_dx, cy - h_tri // 2, cx + phi_dx, cy + h_tri // 2],
        outline=(*accent, 145),
        width=lw_thin,
    )
    for px_pt, py_pt in (left_c, right_c, top_v, bot_v, (cx, cy)):
        pr = 7
        draw.ellipse(
            [px_pt - pr, py_pt - pr, px_pt + pr, py_pt + pr],
            fill=(*accent, 255),
        )

    return canvas.resize((size, size), Image.Resampling.LANCZOS)


def _draw_vesica_imprint_mark(
    canvas: Image.Image,
    center_x: int,
    center_y: int,
    *,
    color: tuple[int, int, int],
) -> None:
    """Draw the twin intersecting circles GEOMETOR Press imprint mark."""
    scale = 2
    w = 180 * scale
    h = 96 * scale
    mark = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(mark)
    cy = h // 2
    r = 34 * scale
    dx = 19 * scale
    for ocx in (w // 2 - dx, w // 2 + dx):
        draw.ellipse(
            [ocx - r, cy - r, ocx + r, cy + r],
            outline=(*color, 235),
            width=5,
        )
    small = mark.resize((180, 96), Image.Resampling.LANCZOS)
    canvas.alpha_composite(small, dest=(center_x - 90, center_y - 48))


def _save_cover_jpeg(canvas: Image.Image, output_path: Path) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    rgb = canvas.convert("RGB")
    for q in (92, 86, 80, 74):
        rgb.save(output_path, format="JPEG", quality=q, optimize=True, progressive=False)
        if output_path.stat().st_size <= _COVER_MAX_BYTES:
            return output_path
    return output_path


def generate_epub_cover(
    output_path: Path,
    *,
    repo_name: str,
    book_slug: str,
    docsrc_dir: Path,
    book_srcdir: Path,
    metadata: dict[str, Any],
) -> Path:
    """Generate a `1600×2560` RGB JPEG cover image for an EPUB 3 Book Codex."""
    # Explicit cover override when supplied and valid
    override_ref = str(metadata.get("cover_image") or "").strip()
    if override_ref:
        override_path = _resolve_asset_path(override_ref, docsrc_dir, book_srcdir)
        if override_path is not None and override_path.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"):
            try:
                loaded = Image.open(override_path).convert("RGB")
                fitted = ImageOps.fit(
                    loaded,
                    (COVER_WIDTH, COVER_HEIGHT),
                    method=Image.Resampling.LANCZOS,
                )
                output_path.parent.mkdir(parents=True, exist_ok=True)
                fitted.save(output_path, format="JPEG", quality=92, optimize=True, progressive=False)
                return output_path
            except OSError:
                pass

    from .directives.collection import format_year_display

    series_key, series_title, series_accent = _resolve_series(repo_name, metadata)
    palette = _select_palette(repo_name, series_key, series_accent, metadata)

    title_raw = _clean_rst_text(
        str(metadata.get("book_title") or metadata.get("title") or book_slug.replace("_", " ").title())
    )
    subtitle_raw = _clean_rst_text(
        str(metadata.get("book_subtitle") or metadata.get("subtitle") or "")
    )
    author_raw = _clean_rst_text(str(metadata.get("author") or "GEOMETOR"))
    year_str = _clean_rst_text(format_year_display(metadata.get("year"), metadata.get("year_label")))

    # Avoid duplicating title inside subtitle or repeating author awkwardly
    if subtitle_raw.lower() == title_raw.lower():
        subtitle_raw = ""

    canvas = Image.new("RGBA", (COVER_WIDTH, COVER_HEIGHT), (*palette["bg"], 255))
    draw = ImageDraw.Draw(canvas)

    # Architectural double frame
    draw.rectangle(
        [68, 68, COVER_WIDTH - 69, COVER_HEIGHT - 69],
        outline=(*palette["border_outer"], 255),
        width=3,
    )
    draw.rectangle(
        [86, 86, COVER_WIDTH - 87, COVER_HEIGHT - 87],
        outline=(*palette["border_inner"], 220),
        width=2,
    )

    center_x = COVER_WIDTH // 2
    max_text_w = 1240

    # 1. Series Kicker
    font_kicker = _load_font("serif_regular", 32)
    cur_y = 166
    _draw_tracked_centered(
        draw,
        center_x,
        cur_y,
        series_title.upper(),
        font_kicker,
        palette["kicker"],
        tracking=6,
    )
    cur_y += 96

    # 2. Book Title (Display Serif Bold, uppercase for lapidary archival dignity)
    display_title = title_raw.upper()
    tlen = len(display_title)
    if tlen <= 26:
        title_pt = 94
    elif tlen <= 44:
        title_pt = 80
    elif tlen <= 64:
        title_pt = 68
    else:
        title_pt = 58
    font_title = _load_font("display_bold", title_pt)
    title_lines = _wrap_text(draw, display_title, font_title, max_text_w, max_lines=4, tracking=2)
    line_step = int(title_pt * 1.18)
    for line in title_lines:
        _draw_tracked_centered(
            draw,
            center_x,
            cur_y,
            line,
            font_title,
            palette["title"],
            tracking=2,
        )
        cur_y += line_step

    # 3. Subtitle (Italic Serif)
    if subtitle_raw:
        cur_y += 18
        sub_pt = 42 if len(subtitle_raw) <= 64 else 36
        font_sub = _load_font("serif_italic", sub_pt)
        sub_lines = _wrap_text(draw, subtitle_raw, font_sub, max_text_w - 60, max_lines=2)
        for sline in sub_lines:
            sw, _ = _text_size(draw, sline, font_sub)
            draw.text((center_x - sw // 2, cur_y), sline, font=font_sub, fill=palette["subtitle"])
            cur_y += int(sub_pt * 1.28)

    # Subtle rule divider between title block and author credit
    cur_y += 24
    draw.line([(center_x - 110, cur_y), (center_x + 110, cur_y)], fill=(*palette["divider"], 210), width=2)
    cur_y += 28

    # 4. Author · Year
    credit = f"{author_raw.upper()}  ·  {year_str.upper()}" if year_str else author_raw.upper()
    credit_pt = 34 if len(credit) <= 38 else 28
    font_author = _load_font("serif_regular", credit_pt)
    credit_lines = _wrap_text(draw, credit, font_author, max_text_w, max_lines=2, tracking=3)
    for cline in credit_lines:
        ch = _draw_tracked_centered(
            draw,
            center_x,
            cur_y,
            cline,
            font_author,
            palette["author"],
            tracking=3,
        )
        cur_y += ch + 14

    # 5. Hero Artwork Zone (strictly between header bottom and footer colophon)
    art_top = max(cur_y + 42, 740)
    art_bottom = 2135
    art_box_w = 1140
    art_box_h = max(480, art_bottom - art_top)

    artwork: Image.Image | None = None
    card_image_ref = str(metadata.get("card_image") or "").strip()
    media_style = str(metadata.get("media_style") or "").strip().lower()
    asset_path = _resolve_asset_path(card_image_ref, docsrc_dir, book_srcdir)

    if asset_path is not None:
        suf = asset_path.suffix.lower()
        if suf == ".svg":
            artwork = _prepare_svg_artwork(asset_path, art_box_w, art_box_h, palette=palette)
        elif suf in (".png", ".jpg", ".jpeg", ".webp"):
            if media_style == "dark-plate" or palette["dark"]:
                artwork = _prepare_dark_plate_raster(asset_path, art_box_w, art_box_h)
            else:
                artwork = _prepare_light_plate_raster(
                    asset_path,
                    art_box_w,
                    art_box_h,
                    mat_border=palette["border_inner"],
                )

    if artwork is None:
        emblem_sz = min(760, art_box_h - 40)
        artwork = _render_vesica_phi_emblem(
            emblem_sz,
            primary=palette["emblem_primary"],
            accent=palette["emblem_accent"],
        )

    if artwork is not None:
        ax = center_x - artwork.width // 2
        ay = art_top + max(0, (art_box_h - artwork.height) // 2)
        canvas.alpha_composite(artwork, dest=(ax, ay))

    # 6. Footer Colophon: Vesica Piscis + GEOMETOR PRESS
    _draw_vesica_imprint_mark(canvas, center_x, 2232, color=palette["imprint"])
    font_imprint = _load_font("serif_regular", 28)
    _draw_tracked_centered(
        draw,
        center_x,
        2316,
        "GEOMETOR PRESS",
        font_imprint,
        palette["imprint"],
        tracking=8,
    )

    return _save_cover_jpeg(canvas, output_path)
