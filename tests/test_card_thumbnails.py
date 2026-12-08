"""Tests for build-time WebP card/hero thumbnails, SVG inline caps, and color-plate cards."""

from __future__ import annotations

import json
from pathlib import Path

import photon_platform.publish as publish_pkg
from photon_platform.publish.cards import _read_inline_svg
from photon_platform.publish.directives.card import render_card_html
from photon_platform.publish.images.processor import ImageProcessor
from PIL import Image
from sphinx.application import Sphinx
from sphinx.util.docutils import docutils_namespace


def _themes_dir() -> str:
    return str(Path(publish_pkg.__file__).resolve().parent / "themes")


def test_process_card_image_portrait_and_cache(tmp_path: Path) -> None:
    """Verify 480w/960w WebP variants preserve portrait aspect ratio and never upscale."""
    srcdir = tmp_path / "docsrc"
    outdir = tmp_path / "docs"
    doctreedir = tmp_path / ".doctrees"
    srcdir.mkdir()
    doctreedir.mkdir()

    class _DummyApp:
        def __init__(self) -> None:
            self.srcdir = str(srcdir)
            self.outdir = str(outdir)
            self.doctreedir = str(doctreedir)

    portrait = srcdir / "plate.png"
    Image.new("RGB", (1200, 1800), (140, 80, 50)).save(portrait)

    app = _DummyApp()
    proc = ImageProcessor(app)
    res = proc.process_card_image(portrait)
    assert res is not None
    assert res["thumb"].startswith("_thumbs/plate_thumb_") and res["thumb"].endswith(".webp")
    assert res["hero"].startswith("_thumbs/plate_hero_") and res["hero"].endswith(".webp")
    assert res["thumb_width"] == 480
    assert res["thumb_height"] == 720
    assert res["hero_width"] == 960
    assert res["hero_height"] == 1440
    assert (outdir / res["thumb"]).is_file()
    assert (outdir / res["hero"]).is_file()

    # Small image should never upscale
    small = srcdir / "small.png"
    Image.new("RGBA", (200, 100), (20, 40, 60, 128)).save(small)
    small_res = proc.process_card_image(small)
    assert small_res is not None
    assert (small_res["thumb_width"], small_res["thumb_height"]) == (200, 100)
    assert (small_res["hero_width"], small_res["hero_height"]) == (200, 100)


def test_read_inline_svg_caps_oversized_thumbnails(tmp_path: Path) -> None:
    """SVGs over 48 KB are skipped for inline thumbnail embedding and fall back to <img src>."""
    small_svg = tmp_path / "small.svg"
    small_svg.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><circle cx="5" cy="5" r="4"/></svg>')
    assert _read_inline_svg(small_svg, as_thumbnail=True)

    big_svg = tmp_path / "big.svg"
    pad = '<circle cx="1" cy="1" r="1"/>' * 2500
    big_svg.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10">{pad}</svg>')
    assert big_svg.stat().st_size > 49_152
    assert _read_inline_svg(big_svg, as_thumbnail=True) == ""
    assert _read_inline_svg(big_svg, as_thumbnail=False)


def test_sphinx_card_thumbnails_manifest_and_html(tmp_path: Path) -> None:
    """Verify full Sphinx build emits WebP card thumbs, width/height attrs, and color-plate class."""
    srcdir = tmp_path / "haeckel" / "docsrc"
    outdir = tmp_path / "haeckel" / "docs"
    doctreedir = tmp_path / "haeckel" / ".doctrees"
    (srcdir / "book" / "plate_01").mkdir(parents=True)

    plate_jpg = srcdir / "book" / "plate_01" / "0001.g1.jpg"
    Image.new("RGB", (1150, 1650), (30, 110, 90)).save(plate_jpg, quality=90)

    (srcdir / "conf.py").write_text(
        f"""
org = "geometor"
repo = "haeckel"
project = "Haeckel"
html_baseurl = "https://geometor.github.io/haeckel"
extensions = [
    "photon_platform.publish.cards",
    "photon_platform.publish.directives.card",
    "photon_platform.publish.directives.collection",
]
html_theme = "foundation"
html_theme_path = [{_themes_dir()!r}]
""",
        encoding="utf-8",
    )

    (srcdir / "index.rst").write_text(
        """\
Haeckel
=======

.. card:: book/index
   :layout: hero

.. toctree::
   :hidden:

   book/index
""",
        encoding="utf-8",
    )

    (srcdir / "book" / "index.rst").write_text(
        """\
:type: book
:card_image: plate_01/0001.g1.jpg
:media_style: plate

Kunstformen
===========

.. collection::
""",
        encoding="utf-8",
    )

    (srcdir / "book" / "plate_01" / "index.rst").write_text(
        """\
:card_image: 0001.g1.jpg
:media_style: color-plate

Plate I
=======

Radiolaria plate.
""",
        encoding="utf-8",
    )

    with docutils_namespace():
        app = Sphinx(
            srcdir=str(srcdir),
            confdir=str(srcdir),
            outdir=str(outdir),
            doctreedir=str(doctreedir),
            buildername="html",
            warningiserror=False,
        )
        app.build()

        card = app.env.publish_cards["book/plate_01/index"]
        banner_html = render_card_html(app.builder, "book/index", card, variant="banner")
        assert card.image_hero in banner_html

    manifest = json.loads((outdir / "cards.json").read_text(encoding="utf-8"))
    book_entry = manifest["cards"]["book/index"]
    assert "_thumbs/0001_g1_thumb_" in book_entry["image_thumb"]
    assert book_entry["image_thumb_width"] == 480
    assert book_entry["image_thumb_height"] == 689
    assert "_thumbs/0001_g1_hero_" in book_entry["image_hero"]
    assert book_entry["image_hero_width"] == 960
    assert book_entry["image_hero_height"] == 1377

    home_html = (outdir / "index.html").read_text(encoding="utf-8")
    assert "_thumbs/0001_g1_hero_" in home_html
    assert 'width="960" height="1377"' in home_html
    assert 'fetchpriority="high"' in home_html
    assert "card-media--color-plate" in home_html

    book_html = (outdir / "book" / "index.html").read_text(encoding="utf-8")
    assert "_thumbs/0001_g1_thumb_" in book_html
    assert 'width="480" height="689"' in book_html
    assert 'loading="lazy" decoding="async"' in book_html
    assert "card-media--color-plate" in book_html
