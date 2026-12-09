"""Tests for strict XML well-formedness in EPUB 3.3 helpers and card templates."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path
from types import SimpleNamespace

from jinja2 import Environment, FileSystemLoader
from photon_platform.publish.book import _enhance_epub_body_html, _sanitize_epub_xhtml


class _FakeBuilder:
    def get_relative_uri(self, from_doc: str, to_doc: str) -> str:
        return f"{to_doc}.xhtml"


def test_sanitize_epub_xhtml_fixes_entities_and_bare_amps() -> None:
    """_sanitize_epub_xhtml converts HTML5 entities, bare amps, and unclosed void tags."""
    raw = (
        "<div><h1>Book V & The Right Triangle</h1>"
        "<p>A &middot; B &nbsp; C &copy; 2026 &rarr; &amp; &lt;tag&gt;</p>"
        '<picture><source srcset="a.webp" type="image/webp"><img src="a.png" alt="x"></picture>'
        "<br><hr>"
        "<script>//<![CDATA[\nif (a && b) {}\n//]]></script></div>"
    )
    cleaned = _sanitize_epub_xhtml(raw)
    assert "&middot;" not in cleaned
    assert "&nbsp;" not in cleaned
    assert "&rarr;" not in cleaned
    assert "a && b" in cleaned
    root = ET.fromstring(cleaned)
    assert "Book V & The Right Triangle" in (root.find("h1").text or "")


def test_enhance_epub_body_html_tracks_bar_strict_xml() -> None:
    """Injected EPUB tracks bar parses cleanly under ElementTree without entities."""
    app = SimpleNamespace(
        builder=_FakeBuilder(),
        env=SimpleNamespace(found_docs={"book/index", "book/ch1", "book/ch1-la"}, metadata={}, domains={}),
        config=SimpleNamespace(master_doc="index"),
    )
    book_ctx = {
        "book_root": "book/index",
        "book_tracks": [
            {"key": "en", "label": "English", "docname": "book/ch1", "active": True},
            {"key": "la", "label": "Latin", "docname": "book/ch1-la", "active": False},
        ],
    }
    html_in = '<section><h1>Section 1 & Remarks</h1><p>Content &middot; item</p></section>'
    out = _enhance_epub_body_html(app, "book/ch1", html_in, book_ctx)
    assert "&middot;" not in out
    ET.fromstring(out)


def test_card_template_renders_strict_xml_with_ampersands() -> None:
    """components/card.html escapes titles/tracks and avoids &middot;/&rarr;."""
    themes_dir = (
        Path(__file__).resolve().parents[1]
        / "src"
        / "photon_platform"
        / "publish"
        / "themes"
        / "foundation"
    )
    env = Environment(loader=FileSystemLoader(str(themes_dir)))
    tmpl = env.get_template("components/card.html")
    rendered = tmpl.render(
        article={
            "id": "kepler/harmonices",
            "docname": "harmonices_mundi/index",
            "type": "book",
            "title": "Book V & Epistola",
            "native_title": "Harmonices & Opera",
            "author": "Johannes Kepler & Co.",
            "year_display": "1619",
            "series": "Fontes & Natura",
            "languages": ["Latin", "English"],
            "topics": ["nature"],
            "excerpt_text": "<p>Harmonic ratio &amp; tiling.</p>",
            "companion_tracks": [
                {"docname": "harmonices_mundi/index", "label": "English"},
                {"docname": "harmonices_mundi/title-la", "label": "Latin & Notes"},
            ],
            "highlights": [
                {"docname": "harmonices_mundi/liber_i/index", "title": "Book I & Figures"}
            ],
        },
        pathto=lambda uri, resource=False: uri,
        is_hero=False,
        is_directory=True,
    )
    assert "&middot;" not in rendered
    assert "&rarr;" not in rendered
    ET.fromstring(rendered)


def test_build_epub_preserves_collection_nav_breadcrumbs_and_svg_css(tmp_path: Path) -> None:
    """build_epub populates multi-entry nav.xhtml from .. collection::, breadcrumbs, prev/next, and SVG CSS."""
    import zipfile

    from photon_platform.publish.publish import build_epub

    proj = tmp_path / "book_proj"
    (proj / ".git").mkdir(parents=True)
    docsrc = proj / "docsrc"
    (docsrc / "ch1").mkdir(parents=True)
    (docsrc / "ch2").mkdir(parents=True)
    (docsrc / "conf.py").write_text('project = "Test Book"\n', encoding="utf-8")
    (docsrc / "index.rst").write_text(
        ":layout: book\n"
        ":book_title: Collection Navigation Codex\n"
        ":author: Tester\n\n"
        "Collection Navigation Codex\n"
        "===========================\n\n"
        ".. collection::\n"
        "   :sort: order\n",
        encoding="utf-8",
    )
    (docsrc / "ch1" / "index.rst").write_text(
        ":layout: book\n"
        ":order: 1\n"
        ":excerpt: First chapter summary.\n\n"
        "Chapter I: First\n"
        "================\n\n"
        "Opening paragraph.\n",
        encoding="utf-8",
    )
    (docsrc / "ch2" / "index.rst").write_text(
        ":layout: book\n"
        ":order: 2\n"
        ":excerpt: Second chapter summary.\n\n"
        "Chapter II: Second\n"
        "==================\n\n"
        "Closing paragraph.\n",
        encoding="utf-8",
    )

    out_epub = tmp_path / "out.epub"
    built = build_epub(book=".", output=str(out_epub), repo=str(proj), quiet=True)
    assert built == [str(out_epub)]
    assert out_epub.is_file()

    with zipfile.ZipFile(out_epub) as zf:
        names = set(zf.namelist())
        nav_xml = zf.read("nav.xhtml").decode("utf-8")
        assert nav_xml.count("<li") >= 3
        assert "Chapter I: First" in nav_xml
        assert "Chapter II: Second" in nav_xml
        assert "geometor-svg.css" in " ".join(names)

        ch1_xhtml = zf.read("ch1/index.xhtml").decode("utf-8")
        assert 'class="epub-breadcrumbs"' in ch1_xhtml
        assert 'class="epub-chapter-nav"' in ch1_xhtml
        assert "Chapter II: Second" in ch1_xhtml
        assert "_static/css/geometor-svg.css" not in ch1_xhtml
        ET.fromstring(ch1_xhtml)
        ET.fromstring(zf.read("index.xhtml").decode("utf-8"))
        ET.fromstring(zf.read("ch2/index.xhtml").decode("utf-8"))


def test_sanitize_epub_xhtml_escapes_bare_lt() -> None:
    """_sanitize_epub_xhtml escapes bare less-than comparisons while preserving CDATA and tags."""
    raw = (
        "<div><p>Angle (< 360°) and x<5 or y<=10 but <span>ok</span>.</p>"
        "<script>//<![CDATA[\nif (a < 10) {}\n//]]></script></div>"
    )
    cleaned = _sanitize_epub_xhtml(raw)
    assert "(&lt; 360°)" in cleaned
    assert "x&lt;5" in cleaned
    assert "y&lt;=10" in cleaned
    assert "<span>ok</span>" in cleaned
    assert "if (a < 10)" in cleaned
    ET.fromstring(cleaned)


def test_subtitle_metadata_injects_in_epub_outline_and_html_context(tmp_path: Path) -> None:
    """First-class :subtitle: renders below <h1> without leaking from parent to child pages."""
    import zipfile

    from photon_platform.publish.book import (
        build_book_outline_tree,
        setup_book_page_context,
    )
    from photon_platform.publish.publish import build_epub

    proj = tmp_path / "proj"
    (proj / ".git").mkdir(parents=True)
    docsrc = proj / "docsrc"
    (docsrc / "ch1").mkdir(parents=True)
    (docsrc / "ch1" / "sec1").mkdir(parents=True)
    (docsrc / "conf.py").write_text('project = "Subtitle Codex"\n', encoding="utf-8")
    (docsrc / "index.rst").write_text(
        ":layout: book\n"
        ":book_title: Subtitle Codex\n"
        ":author: Author\n\n"
        "Subtitle Codex\n"
        "==============\n\n"
        ".. collection::\n\n",
        encoding="utf-8",
    )
    (docsrc / "ch1" / "index.rst").write_text(
        ":layout: book\n"
        ":order: 1\n"
        ":subtitle: Parent Subtitle Should Not Leak\n\n"
        "Chapter I\n"
        "=========\n\n"
        "Parent body.\n\n"
        ".. collection::\n\n",
        encoding="utf-8",
    )
    (docsrc / "ch1" / "sec1" / "index.rst").write_text(
        ":layout: book\n"
        ":order: 1\n\n"
        "Section One\n"
        "===========\n\n"
        "Child body without subtitle.\n",
        encoding="utf-8",
    )

    out_epub = tmp_path / "sub.epub"
    build_epub(book=".", output=str(out_epub), repo=str(proj), quiet=True)
    with zipfile.ZipFile(out_epub) as zf:
        ch1_xml = zf.read("ch1/index.xhtml").decode("utf-8")
        sec1_xml = zf.read("ch1/sec1/index.xhtml").decode("utf-8")
        assert '<p class="book-page-subtitle">Parent Subtitle Should Not Leak</p>' in ch1_xml
        assert "Parent Subtitle Should Not Leak" not in sec1_xml
        ET.fromstring(ch1_xml)
        ET.fromstring(sec1_xml)

    # Also verify HTML page context + build_book_outline_tree on ch1/index
    fake_env = SimpleNamespace(
        metadata={
            "index": {"layout": "book", "book_title": "Subtitle Codex"},
            "ch1/index": {"layout": "book", "subtitle": "Parent Subtitle Should Not Leak"},
            "ch1/sec1/index": {"layout": "book"},
        },
        titles={
            "index": SimpleNamespace(astext=lambda: "Subtitle Codex"),
            "ch1/index": SimpleNamespace(astext=lambda: "Chapter I"),
            "ch1/sec1/index": SimpleNamespace(astext=lambda: "Section One"),
        },
        toctree_includes={"index": ["ch1/index"], "ch1/index": ["ch1/sec1/index"]},
        found_docs={"index", "ch1/index", "ch1/sec1/index"},
        config=SimpleNamespace(project="Subtitle Codex", root_doc="index", master_doc="index"),
        photon_publish_cards={},
    )
    outline = build_book_outline_tree(fake_env, "index")
    assert outline[0]["subtitle"] == "Parent Subtitle Should Not Leak"
    assert outline[0]["children"][0]["subtitle"] == ""

    fake_app = SimpleNamespace(
        env=fake_env,
        config=fake_env.config,
        builder=SimpleNamespace(name="html", get_relative_uri=lambda a, b: b),
    )
    ctx_ch1 = {"body": "<h1>Chapter I</h1>\n<p>Body</p>"}
    setup_book_page_context(fake_app, "ch1/index", "page.html", ctx_ch1, None)
    assert '<p class="book-page-subtitle">Parent Subtitle Should Not Leak</p>' in ctx_ch1["body"]

    ctx_sec1 = {"body": "<h1>Section One</h1>\n<p>Child</p>"}
    setup_book_page_context(fake_app, "ch1/sec1/index", "page.html", ctx_sec1, None)
    assert "book-page-subtitle" not in ctx_sec1["body"]


def test_build_epub_stages_glossary_bibliography_and_bios(tmp_path: Path) -> None:
    """build_epub injects static Glossary & Index, Bibliography, and Biographical Register."""
    import zipfile

    from photon_platform.publish.publish import build_epub

    proj = tmp_path / "apparatus_epub_proj"
    (proj / ".git").mkdir(parents=True)
    docsrc = proj / "docsrc"
    book = docsrc / "codex"
    (book / "ch1").mkdir(parents=True)
    (docsrc / "bibliography").mkdir(parents=True)
    (book / "people").mkdir(parents=True)

    (docsrc / "conf.py").write_text('project = "Apparatus Codex"\n', encoding="utf-8")
    (docsrc / "glossary.rst").write_text(
        ":navigation: header\n:order: 16\n\n.. _glossary:\n\nGlossary\n========\n\n"
        ".. _term-quadrance:\n\n* **quadrance** — Squared length of a segment.\n",
        encoding="utf-8",
    )
    (docsrc / "bibliography" / "euclid-elements.rst").write_text(
        ":type: reference\n:author: Euclid\n:year: -300\n:year_label: ca. 300 BCE\n"
        ":description: Foundational treatise.\n\n.. _cite-euclid-elements:\n\n"
        "Elements\n========\n\n.. citation-formats::\n\n.. backlinks::\n",
        encoding="utf-8",
    )
    (book / "people" / "euclid.rst").write_text(
        ":type: person\n:lifespan: fl. 300 BCE\n:excerpt: Alexandrian geometer.\n\n"
        ".. _person-euclid:\n\nEuclid\n======\n\nAuthor of the Elements.\n",
        encoding="utf-8",
    )
    (book / "index.rst").write_text(
        ":layout: book\n:book_title: Apparatus Codex\n:author: Tester\n\n"
        "Apparatus Codex\n===============\n\n.. toctree::\n   :maxdepth: 1\n\n   ch1/index\n",
        encoding="utf-8",
    )
    (book / "ch1" / "index.rst").write_text(
        ":layout: book\n:order: 1\n\nChapter I\n=========\n\nSee :term:`quadrance` in :person:`Euclid`.\n",
        encoding="utf-8",
    )

    out_epub = tmp_path / "codex.epub"
    built = build_epub(book="codex", output=str(out_epub), repo=str(proj), quiet=True)
    assert built == [str(out_epub)]
    assert out_epub.is_file()

    with zipfile.ZipFile(out_epub) as zf:
        names = set(zf.namelist())
        assert "backmatter_glossary.xhtml" in names
        assert "backmatter_bibliography.xhtml" in names
        assert "backmatter_people.xhtml" in names

        nav_xml = zf.read("nav.xhtml").decode("utf-8")
        assert "Glossary" in nav_xml
        assert "Bibliography" in nav_xml
        assert "Biographical Register" in nav_xml

        bib_xml = zf.read("backmatter_bibliography.xhtml").decode("utf-8")
        assert "Euclid" in bib_xml
        assert "Elements" in bib_xml
        assert "citation-formats" not in bib_xml
        ET.fromstring(bib_xml)

        ppl_xml = zf.read("backmatter_people.xhtml").decode("utf-8")
        assert "Author of the Elements." in ppl_xml
        ET.fromstring(ppl_xml)
        ET.fromstring(zf.read("backmatter_glossary.xhtml").decode("utf-8"))


def test_build_epub_skips_webp_and_emits_core_img(tmp_path: Path) -> None:
    """EPUB builds omit non-core WebP variants/thumbnails and emit core <img> markup."""
    import zipfile

    from photon_platform.publish.publish import build_epub
    from PIL import Image

    proj = tmp_path / "epub_raster_proj"
    (proj / ".git").mkdir(parents=True)
    docsrc = proj / "docsrc"
    ch1 = docsrc / "ch1"
    ch1.mkdir(parents=True)
    (docsrc / "conf.py").write_text('project = "Raster Codex"\n', encoding="utf-8")
    Image.new("RGB", (1200, 900), color=(40, 80, 120)).save(ch1 / "plate.png", format="PNG")

    (docsrc / "index.rst").write_text(
        ":layout: book\n"
        ":book_title: Raster Codex\n"
        ":author: Tester\n\n"
        "Raster Codex\n"
        "============\n\n"
        ".. collection::\n",
        encoding="utf-8",
    )
    (ch1 / "index.rst").write_text(
        ":layout: book\n"
        ":order: 1\n\n"
        "Chapter I\n"
        "=========\n\n"
        ".. picture:: plate.png\n"
        "   :alt: Sample plate\n"
        "   :caption: Archival raster figure.\n",
        encoding="utf-8",
    )

    out_epub = tmp_path / "raster.epub"
    built = build_epub(book=".", output=str(out_epub), repo=str(proj), quiet=True)
    assert built == [str(out_epub)]
    assert out_epub.is_file()

    with zipfile.ZipFile(out_epub) as zf:
        names = zf.namelist()
        assert not [n for n in names if n.lower().endswith(".webp")]
        assert any(n.endswith("plate.png") for n in names)

        ch1_xml = zf.read("ch1/index.xhtml").decode("utf-8")
        assert "<picture>" not in ch1_xml
        assert "image/webp" not in ch1_xml
        assert '<img src="plate.png" alt="Sample plate"' in ch1_xml
        ET.fromstring(ch1_xml)

        for name in names:
            if name.endswith((".xhtml", ".html")):
                ET.fromstring(zf.read(name).decode("utf-8"))

