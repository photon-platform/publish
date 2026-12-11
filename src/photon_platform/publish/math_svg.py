"""Offline LaTeX math prerendering into self-contained EPUB 3 SVG 1.1."""

from __future__ import annotations

import atexit
import hashlib
import html
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import xml.etree.ElementTree as ET
from pathlib import Path

SVG_NS = "http://www.w3.org/2000/svg"
_WORKER_SCRIPT = (
    Path(__file__).resolve().parents[3] / "tools" / "mathjax" / "render_math_svg.cjs"
)
_CACHE_DIR = Path(tempfile.gettempdir()) / "photon-publish-math-svg-cache"
_MEMORY_CACHE: dict[tuple[str, bool], str] = {}
_CACHE_LOCK = threading.Lock()
_WORKER_LOCK = threading.Lock()
_WORKER_PROC: subprocess.Popen[str] | None = None
_FORBIDDEN_ATTR_PREFIXES = ("data-", "aria-")
_FORBIDDEN_ATTR_NAMES = frozenset({"role", "focusable"})


def shutdown_math_svg_worker() -> None:
    """Terminate the persistent Node.js MathJax SVG worker if running."""
    global _WORKER_PROC
    with _WORKER_LOCK:
        proc = _WORKER_PROC
        _WORKER_PROC = None
    if proc is None:
        return
    try:
        if proc.stdin is not None:
            proc.stdin.close()
        proc.wait(timeout=2.0)
    except (OSError, subprocess.SubprocessError):
        proc.kill()


atexit.register(shutdown_math_svg_worker)


def _ensure_worker_available() -> str | None:
    node_bin = shutil.which("node")
    if not node_bin:
        return None
    if not _WORKER_SCRIPT.is_file():
        return None
    if not (_WORKER_SCRIPT.parent / "node_modules" / "mathjax-full").is_dir():
        return None
    return node_bin


def _start_worker(node_bin: str) -> subprocess.Popen[str]:
    return subprocess.Popen(
        [node_bin, str(_WORKER_SCRIPT)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        bufsize=1,
    )


def _render_with_mathjax(tex: str, *, inline: bool) -> str | None:
    global _WORKER_PROC
    node_bin = _ensure_worker_available()
    if node_bin is None:
        return None

    payload = json.dumps({"tex": tex, "display": not inline}) + "\n"
    with _WORKER_LOCK:
        for _attempt in range(2):
            if _WORKER_PROC is None or _WORKER_PROC.poll() is not None:
                _WORKER_PROC = _start_worker(node_bin)
            proc = _WORKER_PROC
            if proc.stdin is None or proc.stdout is None:
                _WORKER_PROC = None
                continue
            try:
                proc.stdin.write(payload)
                proc.stdin.flush()
                raw_line = proc.stdout.readline()
            except OSError:
                try:
                    proc.kill()
                except OSError:
                    pass
                _WORKER_PROC = None
                continue

            if not raw_line:
                try:
                    proc.kill()
                except OSError:
                    pass
                _WORKER_PROC = None
                continue

            try:
                resp = json.loads(raw_line)
            except json.JSONDecodeError:
                return None
            if resp.get("ok") and isinstance(resp.get("svg"), str):
                return resp["svg"]
            return None
    return None


def _strip_id_attrs_for_matplotlib(svg_bytes: bytes, raw_tex: str, *, inline: bool) -> str | None:
    try:
        ET.register_namespace("", SVG_NS)
        root = ET.fromstring(svg_bytes.decode("utf-8"))
    except (UnicodeDecodeError, ET.ParseError):
        return None

    root.attrib["xmlns"] = SVG_NS
    cls = "math-svg math-svg-inline" if inline else "math-svg math-svg-block"
    root.attrib["class"] = cls

    w_pt = re.sub(r"(?:pt|px)$", "", root.attrib.get("width", "").strip())
    h_pt = re.sub(r"(?:pt|px)$", "", root.attrib.get("height", "").strip())
    try:
        if w_pt and h_pt:
            w_val = float(w_pt)
            h_val = float(h_pt)
            root.attrib["width"] = f"{max(w_val / 6.0, 0.5):.3f}ex"
            root.attrib["height"] = f"{max(h_val / 6.0, 0.5):.3f}ex"
    except ValueError:
        pass

    root.attrib["style"] = "vertical-align: -0.25ex;" if inline else "vertical-align: 0;"

    for elem in list(root.iter()):
        for child in list(elem):
            if (child.tag.endswith("}rect") or child.tag == "rect") and "#ffffff" in child.attrib.get("style", ""):
                elem.remove(child)
        for ak in list(elem.attrib.keys()):
            local = ak.split("}", 1)[-1]
            if local.startswith(_FORBIDDEN_ATTR_PREFIXES) or local in _FORBIDDEN_ATTR_NAMES:
                del elem.attrib[ak]
        if elem.tag.endswith("}path") or elem.tag == "path":
            elem.attrib["fill"] = "currentColor"
            elem.attrib.pop("style", None)
        if elem is not root and "id" in elem.attrib:
            del elem.attrib["id"]

    if not any((ch.tag.split("}", 1)[-1] == "title") for ch in root):
        title_el = ET.Element(f"{{{SVG_NS}}}title")
        title_el.text = raw_tex
        root.insert(0, title_el)

    return ET.tostring(root, encoding="unicode")


def _render_with_matplotlib(tex: str, *, inline: bool) -> str | None:
    """Offline pure-Python SVG math fallback via Matplotlib STIX mathtext paths."""
    if not tex or "\\" in tex and re.search(r"\\begin\{|\\text\{", tex):
        return None
    old_mpl_dir = os.environ.get("MPLCONFIGDIR")
    if not old_mpl_dir:
        mpl_tmp = Path(tempfile.gettempdir()) / "photon-publish-mpl"
        try:
            mpl_tmp.mkdir(parents=True, exist_ok=True)
            os.environ["MPLCONFIGDIR"] = str(mpl_tmp)
        except OSError:
            pass
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib.mathtext import math_to_image
    except ImportError:
        return None

    expr = tex.strip()
    if not (expr.startswith("$") and expr.endswith("$")):
        expr = f"${expr}$"

    buf = io.BytesIO()
    old_fonttype = plt.rcParams.get("svg.fonttype", "path")
    old_fontset = plt.rcParams.get("mathtext.fontset", "dejavusans")
    try:
        plt.rcParams["svg.fonttype"] = "path"
        plt.rcParams["mathtext.fontset"] = "stix"
        math_to_image(expr, buf, dpi=144, format="svg", prop=None)
    except (ValueError, RuntimeError, OSError):
        return None
    finally:
        plt.rcParams["svg.fonttype"] = old_fonttype
        plt.rcParams["mathtext.fontset"] = old_fontset

    return _strip_id_attrs_for_matplotlib(buf.getvalue(), tex, inline=inline)


def _disk_cache_path(tex: str, inline: bool) -> Path:
    mode = "inline" if inline else "block"
    digest = hashlib.sha256(f"v3|{mode}|{tex}".encode()).hexdigest()
    return _CACHE_DIR / f"{digest}.svg"


def _is_valid_svg_xml(svg_text: str | None) -> bool:
    if not svg_text or not svg_text.startswith("<svg"):
        return False
    try:
        ET.fromstring(svg_text.encode("utf-8"))
        return True
    except ET.ParseError:
        return False


def render_math_to_svg(latex_str: str, *, inline: bool = True) -> str | None:
    """Prerender a LaTeX math string into a self-contained EPUB 3 SVG 1.1 element."""
    cleaned = html.unescape((latex_str or "").strip())
    if not cleaned:
        return None

    cache_key = (cleaned, bool(inline))
    with _CACHE_LOCK:
        cached = _MEMORY_CACHE.get(cache_key)
    if cached is not None:
        return cached

    cache_file = _disk_cache_path(cleaned, bool(inline))
    try:
        if cache_file.is_file():
            svg_txt = cache_file.read_text(encoding="utf-8")
            if _is_valid_svg_xml(svg_txt):
                with _CACHE_LOCK:
                    _MEMORY_CACHE[cache_key] = svg_txt
                return svg_txt
    except OSError:
        pass

    svg_out = _render_with_mathjax(cleaned, inline=inline)
    if not _is_valid_svg_xml(svg_out):
        svg_out = _render_with_matplotlib(cleaned, inline=inline)
    if not _is_valid_svg_xml(svg_out) or svg_out is None:
        return None

    with _CACHE_LOCK:
        _MEMORY_CACHE[cache_key] = svg_out
    try:
        _CACHE_DIR.mkdir(parents=True, exist_ok=True)
        cache_file.write_text(svg_out, encoding="utf-8")
    except OSError:
        pass
    return svg_out
