"""Tests for strict XML well-formedness in EPUB 3.3 helpers and card templates."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path
from types import SimpleNamespace

from jinja2 import Environment, FileSystemLoader
from photon_platform.publish.book import (
    _build_epub_chapter_nav_html,
    _enhance_epub_body_html,
    _sanitize_epub_xhtml,
)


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
        assert "_static/geometor-svg.css" not in names
        assert "_static/epub.css" in names
        assert "var(--" not in zf.read("_static/epub.css").decode("utf-8")

        ch1_xhtml = zf.read("ch1/index.xhtml").decode("utf-8")
        assert 'class="epub-breadcrumbs"' in ch1_xhtml
        assert 'class="epub-chapter-nav epub-chapter-nav-top"' in ch1_xhtml
        assert 'class="epub-chapter-nav epub-chapter-nav-bottom"' in ch1_xhtml
        assert ch1_xhtml.index("epub-chapter-nav-top") < ch1_xhtml.index("<h1")
        assert ch1_xhtml.index("<h1") < ch1_xhtml.index("epub-chapter-nav-bottom")
        assert 'class="epub-nav-next"' in ch1_xhtml
        assert 'title="Chapter II: Second"' in ch1_xhtml
        assert "Chapter II: Second" in ch1_xhtml
        assert "_static/css/geometor-svg.css" not in ch1_xhtml
        ET.fromstring(ch1_xhtml)
        ET.fromstring(zf.read("index.xhtml").decode("utf-8"))
        ET.fromstring(zf.read("ch2/index.xhtml").decode("utf-8"))

    from photon_platform.publish.epub_postprocess import validate_epub

    assert validate_epub(out_epub) == []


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
        assert "bibliography/index.xhtml" in names
        assert "bibliography/euclid-elements.xhtml" in names
        assert "people/index.xhtml" in names
        assert "people/euclid.xhtml" in names

        nav_xml = zf.read("nav.xhtml").decode("utf-8")
        assert "Glossary" in nav_xml
        assert "Bibliography" in nav_xml
        assert "Biographical Register" in nav_xml

        bib_xml = zf.read("bibliography/euclid-elements.xhtml").decode("utf-8")
        assert "Euclid" in bib_xml
        assert "Elements" in bib_xml
        assert "citation-formats-static" in bib_xml
        assert "onclick" not in bib_xml
        ET.fromstring(bib_xml)

        ppl_xml = zf.read("people/euclid.xhtml").decode("utf-8")
        assert "Author of the Elements." in ppl_xml
        assert "Occurrences in This Work" in ppl_xml
        assert "ch1/index.xhtml" in ppl_xml
        ET.fromstring(ppl_xml)
        ET.fromstring(zf.read("backmatter_glossary.xhtml").decode("utf-8"))

        ch1_xml = zf.read("ch1/index.xhtml").decode("utf-8")
        assert "../people/euclid.xhtml" in ch1_xml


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


def test_epub_css_styles_geom_ref_and_geom_label_bold_sans() -> None:
    """epub.css renders .geom-ref and .geom-label in upright bold sans-serif."""
    from pathlib import Path

    epub_css = (
        Path(__file__).resolve().parent.parent
        / "src"
        / "photon_platform"
        / "publish"
        / "themes"
        / "foundation"
        / "static"
        / "css"
        / "epub.css"
    ).read_text(encoding="utf-8")

    assert ".geom-ref," in epub_css
    assert ".geom-interactive-ref {" in epub_css
    assert 'font-family: "Fira Sans Condensed", "Fira Sans", "Liberation Sans", sans-serif;' in epub_css
    assert "font-weight: 700;" in epub_css
    assert "font-style: normal;" in epub_css
    assert "svg.euclid-graphic .geom-label," in epub_css
    assert "font-weight: 700;" in epub_css
    assert "font-style: normal;" in epub_css
    assert "--geom-" not in epub_css
    assert "var(" not in epub_css
    assert "flex-direction: row-reverse;" in epub_css
    assert "max-width: 4.6em;" in epub_css
    assert "color: inherit !important;" in epub_css
    assert "article.card p.card-subtitle {" in epub_css


def test_build_epub_google_play_books_compliance(tmp_path: Path) -> None:
    """build_epub produces zero strict EPUB 3 / Play Books spec violations."""
    import xml.etree.ElementTree as ET_std
    import zipfile
    from collections import Counter

    from photon_platform.publish.epub_postprocess import validate_epub
    from photon_platform.publish.publish import build_epub

    proj = tmp_path / "play_books_codex"
    (proj / ".git").mkdir(parents=True)
    docsrc = proj / "docsrc"
    ch1 = docsrc / "ch1"
    ch1.mkdir(parents=True)

    (docsrc / "conf.py").write_text(
        'project = "Play Books Codex"\n'
        'html_css_files = ["missing_web_only.css"]\n'
        'html_js_files = ["missing.js"]\n',
        encoding="utf-8",
    )

    svg_template = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 80" '
        'width="120" height="80" data-coord-space="pixel" role="img" aria-label="Triangle {tag}">\n'
        '  <style>svg[data-svg-scope="sc"] .geom-line {{ stroke: var(--geom-fg); }}</style>\n'
        '  <defs><marker id="geom-tick-1" viewBox="0 0 10 10"><path d="M0,0 L10,5 L0,10 z"/></marker></defs>\n'
        '  <g id="graphics" data-layer="graphics">\n'
        '    <path class="geom-line" data-ref="AB" d="M 10 60 L 110 20" marker-mid="url(#geom-tick-1)"/>\n'
        '    <circle data-ref="{tag}" cx="10" cy="60" r="3"/>\n'
        '  </g>\n'
        '</svg>\n'
    )
    (ch1 / "fig_a.svg").write_text(svg_template.format(tag="A"), encoding="utf-8")
    (ch1 / "fig_b.svg").write_text(svg_template.format(tag="B"), encoding="utf-8")

    (docsrc / "index.rst").write_text(
        ":layout: book\n"
        ":book_title: Play Books Codex\n"
        ":author: Tester\n\n"
        "Play Books Codex\n"
        "================\n\n"
        ".. collection::\n"
        "   :sort: order\n\n"
        ".. toctree::\n"
        "   :hidden:\n\n"
        "   ch1/index\n"
        "   ch1/sub\n\n"
        ".. toctree::\n"
        "   :hidden:\n\n"
        "   ch1/sub\n",
        encoding="utf-8",
    )
    (ch1 / "index.rst").write_text(
        ":layout: book\n"
        ":order: 1\n"
        ":excerpt: First chapter with multiple SVGs.\n\n"
        "Chapter I\n"
        "=========\n\n"
        ".. picture:: fig_a.svg\n"
        "   :alt: Triangle A\n"
        "   :caption: First figure.\n\n"
        ".. picture:: fig_b.svg\n"
        "   :alt: Triangle B\n"
        "   :caption: Second figure.\n\n"
        ".. toctree::\n"
        "   :hidden:\n\n"
        "   sub\n",
        encoding="utf-8",
    )
    (ch1 / "sub.rst").write_text(
        ":layout: book\n"
        ":order: 2\n"
        ":excerpt: Subchapter referenced by multiple toctrees.\n\n"
        "Subchapter\n"
        "==========\n\n"
        "Body text.\n",
        encoding="utf-8",
    )

    out_epub = tmp_path / "play_books.epub"
    built = build_epub(book=".", output=str(out_epub), repo=str(proj), quiet=True)
    assert built == [str(out_epub)]
    assert validate_epub(out_epub) == []

    with zipfile.ZipFile(out_epub) as zf:
        names = set(zf.namelist())
        assert "_static/styles.css" not in names
        assert "_static/print.css" not in names
        assert not any("missing_web_only.css" in n for n in names)

        opf_txt = zf.read("content.opf").decode("utf-8")
        assert "urn:uuid:" in opf_txt
        assert '<dc:identifier id="unknown">unknown</dc:identifier>' not in opf_txt

        opf_root = ET_std.fromstring(opf_txt)
        ns_opf = "{http://www.idpf.org/2007/opf}"
        manifest_items = {
            it.attrib["id"]: it.attrib
            for it in opf_root.findall(f".//{ns_opf}item")
        }
        ch1_items = [
            attrs for attrs in manifest_items.values() if attrs["href"] == "ch1/index.xhtml"
        ]
        assert len(ch1_items) == 1
        assert "svg" in ch1_items[0].get("properties", "").split()

        spine_refs = [
            ir.attrib["idref"] for ir in opf_root.findall(f".//{ns_opf}itemref")
        ]
        assert len(spine_refs) == len(set(spine_refs))

        ch1_xml = zf.read("ch1/index.xhtml").decode("utf-8")
        assert "missing_web_only.css" not in ch1_xml
        assert "missing.js" not in ch1_xml
        assert "geom-layer-graphics" in ch1_xml
        assert "geom-coord-pixel" in ch1_xml
        assert "svg0-geom-tick-1" in ch1_xml
        assert "svg1-geom-tick-1" in ch1_xml

        ch1_root = ET_std.fromstring(ch1_xml)
        all_ids = [el.attrib["id"] for el in ch1_root.iter() if "id" in el.attrib]
        assert not [k for k, v in Counter(all_ids).items() if v > 1]


def test_check_epub_and_cli_epub_check(tmp_path: Path) -> None:
    """publish epub-check and MCP publish_epub enforce EPUB 3 validation."""
    import json
    import zipfile

    from click.testing import CliRunner
    from photon_platform.publish.app import cli
    from photon_platform.publish.epub_postprocess import check_epub
    from photon_platform.publish.mcp_server import publish_epub

    proj = tmp_path / "gate_codex"
    (proj / ".git").mkdir(parents=True)
    docsrc = proj / "docsrc"
    ch1 = docsrc / "ch1"
    ch1.mkdir(parents=True)
    (docsrc / "conf.py").write_text('project = "Gate Codex"\n', encoding="utf-8")
    (ch1 / "fig.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 40" width="40" height="40">'
        '<circle cx="20" cy="20" r="10"/></svg>',
        encoding="utf-8",
    )
    (docsrc / "index.rst").write_text(
        ":layout: book\n"
        ":book_title: Gate Codex\n"
        ":author: Tester\n\n"
        "Gate Codex\n"
        "==========\n\n"
        ".. collection::\n",
        encoding="utf-8",
    )
    (ch1 / "index.rst").write_text(
        ":layout: book\n"
        ":order: 1\n\n"
        "Chapter I\n"
        "=========\n\n"
        ".. picture:: fig.svg\n"
        "   :alt: Circle\n",
        encoding="utf-8",
    )

    out_epub = tmp_path / "gate.epub"
    mcp_res = publish_epub(repo=str(proj), book=".", output=str(out_epub))
    assert mcp_res["ok"] is True
    assert mcp_res["built_epubs"] == [str(out_epub)]
    assert len(mcp_res["validations"]) == 1
    assert mcp_res["validations"][0]["ok"] is True

    runner = CliRunner()
    ok_res = runner.invoke(cli, ["epub-check", str(out_epub), "--no-epubcheck", "--json"])
    assert ok_res.exit_code == 0, ok_res.output
    payload = json.loads(ok_res.output)
    assert payload["ok"] is True
    assert payload["count"] == 1
    assert payload["epubs"][0]["errors"] == []

    # Corrupt a copy by duplicating a spine entry and stripping properties="svg"
    bad_epub = tmp_path / "bad.epub"
    with zipfile.ZipFile(out_epub, "r") as zin, zipfile.ZipFile(bad_epub, "w") as zout:
        for info in zin.infolist():
            data = zin.read(info.filename)
            if info.filename == "content.opf":
                txt = data.decode("utf-8")
                txt = txt.replace(' properties="svg"', "")
                txt = txt.replace("</spine>", '  <itemref idref="epub-1" />\n  </spine>')
                data = txt.encode("utf-8")
            if info.filename == "mimetype":
                m_info = zipfile.ZipInfo("mimetype")
                m_info.compress_type = zipfile.ZIP_STORED
                zout.writestr(m_info, data)
            else:
                zout.writestr(info.filename, data)

    bad_report = check_epub(bad_epub, use_epubcheck=False)
    assert bad_report["ok"] is False
    assert any("OPF-014" in err for err in bad_report["errors"])

    fail_res = runner.invoke(cli, ["epub-check", str(bad_epub), "--no-epubcheck", "--json"])
    assert fail_res.exit_code == 1
    bad_payload = json.loads(fail_res.output)
    assert bad_payload["ok"] is False


def test_epub_micro_svg_ns_card_meta_suppression_and_repo_exts(tmp_path: Path) -> None:
    """Verify SVG xmlns injection, is_epub card_footer suppression, and repo ext discovery."""
    from jinja2 import Environment, FileSystemLoader
    from photon_platform.publish.epub_postprocess import _sanitize_svg_fragment
    from photon_platform.publish.publish import _discover_repo_epub_extensions

    # 1. Namespace-less inline micro-SVG gets xmlns injected cleanly
    raw_micro = '<svg viewBox="0 0 18 18" class="byrne-glyph" role="img" aria-label="circle"><circle cx="9" cy="9" r="7"/></svg>'
    cleaned = _sanitize_svg_fragment(raw_micro, prefix="svg0")
    assert 'xmlns="http://www.w3.org/2000/svg"' in cleaned
    assert "aria-label" not in cleaned
    assert "role=" not in cleaned
    assert "<title>circle</title>" in cleaned

    # 2. card.html suppresses <footer class="card-footer"> (categories/tags) when is_epub=True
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
    rendered_epub = tmpl.render(
        article={
            "docname": "01/index",
            "title": "Section I",
            "categories": ["01-minimal-compass"],
            "tags": ["field-q-phi"],
        },
        pathto=lambda uri, resource=False: uri,
        is_epub=True,
    )
    assert "categories/" not in rendered_epub
    assert "tags/" not in rendered_epub
    assert "card-footer" not in rendered_epub

    # 3. _discover_repo_epub_extensions finds geometor/photon extensions and skips external ones
    docsrc = tmp_path / "docsrc"
    docsrc.mkdir()
    (docsrc / "conf.py").write_text(
        'extensions.append("geometor.byrne.sphinx_ext")\n'
        'extensions.extend(["geometor.kepler.sphinx_ext", "sphinx.ext.todo", "other.third_party"])\n',
        encoding="utf-8",
    )
    assert _discover_repo_epub_extensions(str(docsrc)) == [
        "geometor.byrne.sphinx_ext",
        "geometor.kepler.sphinx_ext",
    ]


def test_epub_svg_bakes_self_contained_presentation_attrs_for_play_books(tmp_path: Path) -> None:
    """SVG sanitization resolves var(--*), bakes class/<style> defaults, and keeps overlays hidden."""
    import zipfile

    from photon_platform.publish.epub_postprocess import (
        _sanitize_svg_fragment,
        finalize_epub,
        validate_epub,
    )
    from photon_platform.publish.publish import build_epub

    # 1. Dodecaedron-style SVG without explicit strokes or with var(--*) tokens
    strena_svg = (
        '<svg class="euclid-graphic" viewBox="0 0 560 440" width="560" height="440">'
        '<g id="elements">'
        '<path class="geom-line" d="M 10 10 L 100 10" fill="none" stroke-width="1.85" />'
        '<path class="geom-line" d="M 10 20 L 100 20" fill="none" stroke="var(--geom-muted, #64748b)" stroke-width="1.10" stroke-dasharray="4 4" />'
        '<path class="geom-line" d="M 10 30 L 100 30" fill="none" stroke="#10b981" stroke-width="1.90" />'
        '</g>'
        '<g id="highlights">'
        '<polygon class="geom-polygon" points="0,0 10,0 10,10" fill="var(--geom-accent, #d97706)" fill-opacity="0.18" stroke="none" />'
        '<path class="geom-line geom-overlay" d="M 0 0 L 50 50" />'
        '</g>'
        '<g id="points">'
        '<circle class="geom-point" cx="10" cy="10" r="3.1" />'
        '<circle class="geom-point" cx="100" cy="10" r="4.0" fill="var(--geom-accent, #d97706)" />'
        '</g>'
        '<g id="labels">'
        '<text class="geom-label" x="10" y="10" style="font-style: italic; font-size: 14px;">A</text>'
        '</g>'
        '</svg>'
    )
    cleaned = _sanitize_svg_fragment(strena_svg, prefix="svg0")
    assert "var(--" not in cleaned
    root = ET.fromstring(cleaned)
    paths = [el for el in root.iter() if el.tag.endswith("path")]
    assert paths[0].attrib.get("stroke") == "currentColor"
    assert paths[0].attrib.get("fill") == "none"
    assert paths[1].attrib.get("stroke") == "#64748b"
    assert paths[2].attrib.get("stroke") == "#10b981"
    overlay = paths[3]
    assert overlay.attrib.get("display") == "none"
    assert overlay.attrib.get("stroke") == "none"

    poly = next(el for el in root.iter() if el.tag.endswith("polygon"))
    assert poly.attrib.get("fill") == "#b47814"
    assert poly.attrib.get("fill-opacity") == "0.18"

    circles = [el for el in root.iter() if el.tag.endswith("circle")]
    assert circles[0].attrib.get("fill") == "currentColor"
    assert circles[1].attrib.get("fill") == "#b47814"

    lbl = next(el for el in root.iter() if el.tag.endswith("text"))
    assert lbl.attrib.get("fill") == "currentColor"
    assert lbl.attrib.get("stroke") == "none"
    assert lbl.attrib.get("font-weight") == "700"
    assert lbl.attrib.get("font-style") == "normal"
    assert lbl.attrib.get("font-size") == "14px"
    assert "style" not in lbl.attrib

    # 2. Embedded <style> with rgba() & scope selector -> baked and <style> removed
    divine_svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" class="euclid-graphic" data-svg-scope="s-abc" viewBox="0 0 100 100">'
        '<style>'
        'svg[data-svg-scope="s-abc"] .geom-polygon.poly-shape { fill: rgba(2, 132, 199, 0.12); stroke: #334155; stroke-width: 1.85 }'
        'svg[data-svg-scope="s-abc"] .geom-overlay { opacity: 0 }'
        'svg[data-svg-scope="s-abc"] .geom-label { fill: #1c1917; stroke: #fafaf9; stroke-width: 3.6px; stroke-opacity: 0.92; paint-order: stroke fill }'
        '</style>'
        '<polygon class="geom-polygon poly-shape" points="0,0 50,0 50,50" />'
        '<polygon class="geom-polygon" points="0,0 20,0 20,20" />'
        '<text class="geom-label" x="12" y="18">D</text>'
        '</svg>'
    )
    cleaned_divine = _sanitize_svg_fragment(divine_svg, prefix="svg0")
    assert "<style" not in cleaned_divine
    div_root = ET.fromstring(cleaned_divine)
    div_polys = [el for el in div_root.iter() if el.tag.endswith("polygon")]
    assert div_polys[0].attrib.get("fill") == "#0284c7"
    assert div_polys[0].attrib.get("fill-opacity") == "0.12"
    assert div_polys[0].attrib.get("stroke") == "#334155"
    assert div_polys[1].attrib.get("fill") == "none"
    assert div_polys[1].attrib.get("stroke") == "none"
    div_lbl = next(el for el in div_root.iter() if el.tag.endswith("text"))
    assert div_lbl.attrib.get("fill") == "#1c1917"
    assert div_lbl.attrib.get("stroke") == "none"
    assert "stroke-width" not in div_lbl.attrib
    assert "stroke-opacity" not in div_lbl.attrib

    # 3. Byrne micro-SVG gets explicit Chiswick color baked onto stroke
    byrne_svg = (
        '<svg viewBox="0 0 30 16" class="byrne-glyph">'
        '<line class="byrne-stroke-red" x1="1" y1="8" x2="29" y2="8" stroke-width="3.2" />'
        '</svg>'
    )
    cleaned_byrne = _sanitize_svg_fragment(byrne_svg, prefix="svg0")
    byrne_line = next(el for el in ET.fromstring(cleaned_byrne).iter() if el.tag.endswith("line"))
    assert byrne_line.attrib.get("stroke") == "#d92b2b"
    assert byrne_line.attrib.get("fill") == "none"

    # 4. End-to-end EPUB build + idempotent finalize_epub
    proj = tmp_path / "svg_bake_book"
    (proj / ".git").mkdir(parents=True)
    docsrc = proj / "docsrc"
    docsrc.mkdir()
    (docsrc / "conf.py").write_text('project = "SVG Bake"\n', encoding="utf-8")
    (docsrc / "fig.svg").write_text(strena_svg, encoding="utf-8")
    (docsrc / "index.rst").write_text(
        ":layout: book\n"
        ":book_title: SVG Bake Codex\n"
        ":author: Tester\n\n"
        "SVG Bake Codex\n"
        "==============\n\n"
        ".. image:: fig.svg\n",
        encoding="utf-8",
    )
    out_epub = tmp_path / "bake.epub"
    build_epub(book=".", output=str(out_epub), repo=str(proj), quiet=True, strict=True, use_epubcheck=False)
    assert validate_epub(out_epub) == []
    # Re-finalizing must stay clean & idempotent
    finalize_epub(out_epub)
    assert validate_epub(out_epub) == []
    with zipfile.ZipFile(out_epub) as zf:
        for member in zf.namelist():
            if member.endswith((".svg", ".css")):
                assert "var(--" not in zf.read(member).decode("utf-8", errors="replace")


def test_prerender_epub_math_svg_and_fallback(tmp_path: Path, monkeypatch: object) -> None:
    """Prerendered EPUB math outputs self-contained SVGs, valid OPF svg prop, and fixed tex2mathml fallback."""
    import zipfile

    from photon_platform.publish.book import _render_mathml_fallback
    from photon_platform.publish.epub_postprocess import validate_epub
    from photon_platform.publish.math_svg import render_math_to_svg
    from photon_platform.publish.publish import build_epub

    # 1. Direct render_math_to_svg tests (inline, Kepler Maraldi display, AMS aligned + mathfrak)
    inline_svg = render_math_to_svg(r"\sqrt{2}", inline=True)
    assert inline_svg is not None
    assert 'class="math-svg math-svg-inline"' in inline_svg
    assert 'fill="currentColor"' in inline_svg
    assert "<path" in inline_svg
    assert "<defs" not in inline_svg
    assert "<title>" in inline_svg
    for bad_tok in ("focusable", "role=", "data-", "aria-", "var(--"):
        assert bad_tok not in inline_svg
    ET.fromstring(inline_svg)

    maraldi_svg = render_math_to_svg(
        r"\cos\alpha_{\text{obtuse}} = \frac{3 + 3 - 8}{2 \cdot 3} = -\frac{1}{3} "
        r"\implies \alpha_{\text{obtuse}} = \arccos\!\left(-\frac{1}{3}\right) \approx 109^\circ 28' 16''",
        inline=False,
    )
    assert maraldi_svg is not None
    assert 'class="math-svg math-svg-block"' in maraldi_svg
    assert "<path" in maraldi_svg
    assert "<defs" not in maraldi_svg
    ET.fromstring(maraldi_svg)

    aligned_svg = render_math_to_svg(
        r"\begin{aligned} A &= B \\ C &\equiv D \pmod{\mathfrak{m}} \end{aligned}",
        inline=False,
    )
    assert aligned_svg is not None
    assert 'class="math-svg math-svg-block"' in aligned_svg
    assert "<path" in aligned_svg
    ET.fromstring(aligned_svg)

    # 1b. Nested-<svg> stretchy delimiters/bars preserve full outer+inner tags
    for stretchy_tex, is_inline in (
        (r"\left|\frac{a^2 + b^2}{c}\right|", False),
        (r"\overline{AB} = \sqrt{a^2 + b^2}", True),
    ):
        stretchy_svg = render_math_to_svg(stretchy_tex, inline=is_inline)
        assert stretchy_svg is not None
        assert stretchy_svg.count("<svg") == stretchy_svg.count("</svg>")
        for bad_tok in ("focusable", "role=", "data-", "aria-", "var(--"):
            assert bad_tok not in stretchy_svg
        ET.fromstring(stretchy_svg)

    # 2. End-to-end build_epub with inline :math: and .. math:: blocks
    proj = tmp_path / "math_epub_proj"
    (proj / ".git").mkdir(parents=True)
    docsrc = proj / "docsrc"
    docsrc.mkdir()
    (docsrc / "conf.py").write_text('project = "Prerendered Math"\n', encoding="utf-8")
    (docsrc / "index.rst").write_text(
        ":layout: book\n"
        ":book_title: Prerendered Math Codex\n"
        ":author: Tester\n\n"
        "Prerendered Math Codex\n"
        "======================\n\n"
        "Half-diagonal :math:`\\sqrt{2}` and edge :math:`\\sqrt{a^2 + b^2}`.\n\n"
        ".. math::\n\n"
        "   \\cos\\alpha_{\\text{obtuse}} = -\\frac{1}{3}\n",
        encoding="utf-8",
    )
    out_epub = tmp_path / "math.epub"
    build_epub(book=".", output=str(out_epub), repo=str(proj), quiet=True, strict=True, use_epubcheck=False)
    assert validate_epub(out_epub) == []

    with zipfile.ZipFile(out_epub) as zf:
        idx_xml = zf.read("index.xhtml").decode("utf-8")
        assert "math-fallback" not in idx_xml
        assert 'class="math-svg math-svg-inline"' in idx_xml
        assert 'class="math-svg math-svg-block"' in idx_xml
        opf_xml = zf.read("content.opf").decode("utf-8")
        assert 'href="index.xhtml"' in opf_xml
        assert 'properties="svg"' in opf_xml

    # 3. Fixed Docutils tex2mathml fallback works cleanly if SVG renderer returns None
    monkeypatch.setattr("photon_platform.publish.math_svg.render_math_to_svg", lambda *_a, **_kw: None)
    mml_inline = _render_mathml_fallback(r"\sqrt{2}", inline=True)
    assert mml_inline.startswith("<math ")
    assert 'display="block"' not in mml_inline
    mml_block = _render_mathml_fallback(r"\frac{1}{3}", inline=False)
    assert 'display="block"' in mml_block


def test_epub_cover_generation_and_opf_compliance(tmp_path: Path) -> None:
    """EPUB cover generator creates 1600x2560 RGB JPEGs and build_epub wires Play Books metadata."""
    import xml.etree.ElementTree as ET_std
    import zipfile

    from photon_platform.publish.epub_cover import (
        _PALETTES,
        COVER_HEIGHT,
        COVER_WIDTH,
        _prepare_dark_plate_raster,
        _prepare_svg_artwork,
        generate_epub_cover,
    )
    from photon_platform.publish.epub_postprocess import (
        check_epub,
        finalize_epub,
        validate_epub,
    )
    from photon_platform.publish.publish import build_epub
    from PIL import Image, ImageDraw

    docsrc = tmp_path / "docsrc"
    book_dir = docsrc / "codex"
    book_dir.mkdir(parents=True)

    # 1. dark-plate PNG woodcut cover (white-paper scan AND already-inverted black-ground plate)
    plate_png = book_dir / "woodcut.png"
    plate_im = Image.new("RGB", (320, 320), (255, 255, 255))
    pdraw = ImageDraw.Draw(plate_im)
    pdraw.ellipse([40, 40, 280, 280], outline=(10, 10, 10), width=6)
    pdraw.line([40, 160, 280, 160], fill=(10, 10, 10), width=4)
    plate_im.save(plate_png)

    inv_plate_png = book_dir / "woodcut_inverted.png"
    inv_im = Image.new("RGB", (320, 320), (0, 0, 0))
    idraw = ImageDraw.Draw(inv_im)
    idraw.ellipse([40, 40, 280, 280], outline=(245, 245, 245), width=6)
    idraw.line([40, 160, 280, 160], fill=(245, 245, 245), width=4)
    inv_im.save(inv_plate_png)

    dark_white_res = _prepare_dark_plate_raster(plate_png, 260, 260)
    dark_inv_res = _prepare_dark_plate_raster(inv_plate_png, 260, 260)
    assert dark_white_res is not None and dark_white_res.getpixel((dark_white_res.width // 2, dark_white_res.height // 2))[0] > 200
    assert dark_inv_res is not None and dark_inv_res.getpixel((5, 5))[3] == 0  # black background stays transparent

    cov_dark = generate_epub_cover(
        tmp_path / "cov_dark.jpg",
        repo_name="kepler",
        book_slug="strena_sexangula",
        docsrc_dir=docsrc,
        book_srcdir=book_dir,
        metadata={
            "book_title": "The Six-Cornered Snowflake",
            "book_subtitle": "Strena seu de Nive Sexangula",
            "author": "Johannes Kepler",
            "year": "1611",
            "media_style": "dark-plate",
            "card_image": "codex/woodcut_inverted.png",
        },
    )
    with Image.open(cov_dark) as im_dark:
        assert im_dark.size == (COVER_WIDTH, COVER_HEIGHT)
        assert im_dark.mode == "RGB"
        assert im_dark.getpixel((20, 20))[0] < 40  # Deep obsidian background
        assert im_dark.getpixel((COVER_WIDTH // 2 - 420, 1450))[0] < 40  # Outer plate margin stays obsidian

    # 2. Vector SVG covers (Blueprint Synthesis + Hilbert @media dark CSS polygon light cover)
    hero_svg = book_dir / "diagram.svg"
    hero_svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200" width="200" height="200">'
        '<circle cx="100" cy="100" r="80" fill="none" stroke="var(--geom-fg, #18181b)" stroke-width="3"/>'
        '<polygon points="100,20 170,150 30,150" fill="none" stroke="var(--geom-accent, #d97706)" stroke-width="3"/>'
        '</svg>',
        encoding="utf-8",
    )
    hilbert_svg = book_dir / "hilbert.svg"
    hilbert_svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200" width="200" height="200">'
        '<style>'
        ':root { --geom-fg: #18181b; --geom-poly-fill: #18181b; }'
        '@media (prefers-color-scheme: dark) { :root { --geom-fg: #e6e2da; } }'
        '.geom-polygon { fill: var(--geom-poly-fill); fill-opacity: 0.04; stroke: none; }'
        '.geom-line { stroke: var(--geom-fg); stroke-width: 2.0; fill: none; }'
        '</style>'
        '<polygon class="geom-polygon" points="20,170 180,170 100,30" />'
        '<path class="geom-line" d="M 20 170 L 180 170 L 100 30 Z" />'
        '</svg>',
        encoding="utf-8",
    )
    hilbert_art = _prepare_svg_artwork(
        hilbert_svg,
        800,
        800,
        palette={"name": "aldine", **_PALETTES["aldine"]},
    )
    assert hilbert_art is not None
    # Triangle interior must remain nearly transparent (not solid opaque black fill!)
    assert hilbert_art.getpixel((hilbert_art.width // 2, (hilbert_art.height * 2) // 3))[3] < 40
    cov_svg = generate_epub_cover(
        tmp_path / "cov_svg.jpg",
        repo_name="divine",
        book_slug="constructions",
        docsrc_dir=docsrc,
        book_srcdir=book_dir,
        metadata={
            "book_title": "Catalog of Golden Ratio Constructions",
            "author": "GEOMETOR",
            "year": "2024",
            "media_style": "vector",
            "card_image": "codex/diagram.svg",
        },
    )
    with Image.open(cov_svg) as im_svg:
        assert im_svg.size == (COVER_WIDTH, COVER_HEIGHT)
        assert im_svg.mode == "RGB"

    # 3. Typographic + Vesica emblem fallback (Aristotle Aldine Rag)
    cov_typo = generate_epub_cover(
        tmp_path / "cov_typo.jpg",
        repo_name="aristotle",
        book_slug="metaphysica",
        docsrc_dir=docsrc,
        book_srcdir=book_dir,
        metadata={
            "book_title": "Metaphysics",
            "book_subtitle": "Mathematical Intermediates & Intelligible Matter",
            "author": "Aristotle of Stagira",
            "year_label": "ca. 350 BCE",
        },
    )
    with Image.open(cov_typo) as im_typo:
        assert im_typo.size == (COVER_WIDTH, COVER_HEIGHT)
        assert im_typo.mode == "RGB"
        assert im_typo.getpixel((20, 20))[0] > 220  # Warm Aldine rag paper

    # 4. End-to-end build_epub wires cover.jpg, front-page medallion, landmarks, and OPF properties
    proj = tmp_path / "cover_codex_proj"
    (proj / ".git").mkdir(parents=True)
    c_docsrc = proj / "docsrc"
    (c_docsrc / "_static").mkdir(parents=True)
    med_im = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
    ImageDraw.Draw(med_im).ellipse([10, 10, 190, 190], fill=(20, 20, 24, 255), outline=(212, 175, 55, 255), width=4)
    med_im.save(c_docsrc / "_static" / "logo.png")
    (c_docsrc / "conf.py").write_text('project = "Cover Codex"\n', encoding="utf-8")
    (c_docsrc / "hero.svg").write_text(hero_svg.read_text(encoding="utf-8"), encoding="utf-8")
    (c_docsrc / "index.rst").write_text(
        ":layout: book\n"
        ":book_title: Foundations of Geometry\n"
        ":book_subtitle: Grundlagen der Geometrie\n"
        ":author: David Hilbert\n"
        ":year: 1899\n"
        ":card_image: hero.svg\n\n"
        "Foundations of Geometry\n"
        "=======================\n\n"
        "Point and line.\n",
        encoding="utf-8",
    )
    out_epub = tmp_path / "cover_codex.epub"
    build_epub(book=".", output=str(out_epub), repo=str(proj), quiet=True, strict=True, use_epubcheck=False)
    report = check_epub(out_epub, use_epubcheck=False)
    assert report["ok"] is True
    assert report["has_cover"] is True
    assert report["has_medallion"] is True
    assert report["has_landmarks"] is True
    assert report["cover_href"].endswith("cover.jpg")

    with zipfile.ZipFile(out_epub) as zf:
        assert "_static/cover.jpg" in zf.namelist()
        assert "_static/medallion.png" in zf.namelist()
        assert 'epub:type="cover"' in zf.read("epub-cover.xhtml").decode("utf-8")
        assert 'epub:type="landmarks"' in zf.read("nav.xhtml").decode("utf-8")
        idx_xml = zf.read("index.xhtml").decode("utf-8")
        assert '<figure class="epub-front-medallion"><img src="_static/medallion.png"' in idx_xml
        opf_root = ET_std.fromstring(zf.read("content.opf"))
        ns_opf = "{http://www.idpf.org/2007/opf}"
        cover_metas = [
            m.attrib.get("content", "")
            for m in opf_root.findall(f".//{ns_opf}meta")
            if m.attrib.get("name") == "cover"
        ]
        assert len(cover_metas) == 1
        cover_item_id = cover_metas[0]
        items = {it.attrib["id"]: it.attrib for it in opf_root.findall(f".//{ns_opf}item")}
        assert cover_item_id in items
        assert "cover-image" in items[cover_item_id].get("properties", "").split()
        spine_refs = [ir.attrib["idref"] for ir in opf_root.findall(f".//{ns_opf}itemref")]
        assert items[spine_refs[0]]["href"] == "epub-cover.xhtml"

    # 5. Strip properties="cover-image" -> finalize_epub restores it; invalid non-raster cover fails validate_epub
    stripped_epub = tmp_path / "stripped_cover.epub"
    with zipfile.ZipFile(out_epub, "r") as zin, zipfile.ZipFile(stripped_epub, "w") as zout:
        for info in zin.infolist():
            data = zin.read(info.filename)
            if info.filename == "content.opf":
                txt = data.decode("utf-8").replace(' properties="cover-image"', "")
                data = txt.encode("utf-8")
            if info.filename == "mimetype":
                m_info = zipfile.ZipInfo("mimetype")
                m_info.compress_type = zipfile.ZIP_STORED
                zout.writestr(m_info, data)
            else:
                zout.writestr(info.filename, data)

    errs = validate_epub(stripped_epub)
    assert any("missing properties='cover-image'" in e for e in errs)
    stats = finalize_epub(stripped_epub)
    assert stats["cover_props_added"] == 1
    assert validate_epub(stripped_epub) == []


def test_epub_strips_toctree_bullet_lists_preserving_nav_and_prose_lists(tmp_path: Path) -> None:
    """EPUB pages strip Sphinx toctree bullet lists/wrappers while preserving nav.xhtml and prose lists."""
    import zipfile

    from photon_platform.publish.epub_postprocess import (
        _strip_epub_toctree_lists,
        finalize_epub,
        validate_epub,
    )
    from photon_platform.publish.publish import build_epub

    # 1. Direct unit check on HTML fragment with bare toctree-l1, wrapper div, and genuine prose <ul>
    sample_html = (
        "<section>"
        "<ul><li>Real prose item<ul><li>Nested prose item</li></ul></li></ul>"
        '<section class="collection"><article class="card">Card</article></section>'
        '<ul><li class="toctree-l1"><a href="ch1/index.xhtml">Chapter I</a></li></ul>'
        '<div class="toctree-wrapper compound"><p class="caption">Back Matter</p>'
        '<ul><li class="toctree-l1"><a href="glossary.xhtml">Glossary</a></li></ul></div>'
        "</section>"
    )
    cleaned = _strip_epub_toctree_lists(sample_html)
    assert "Real prose item" in cleaned
    assert "Nested prose item" in cleaned
    assert "toctree-l1" not in cleaned
    assert "toctree-wrapper" not in cleaned

    # 2. End-to-end EPUB build with .. collection::, explicit .. toctree::, and prose bullets
    proj = tmp_path / "clean_toc_proj"
    (proj / ".git").mkdir(parents=True)
    docsrc = proj / "docsrc"
    (docsrc / "ch1").mkdir(parents=True)
    (docsrc / "ch2").mkdir(parents=True)
    (docsrc / "conf.py").write_text('project = "Clean ToC Codex"\n', encoding="utf-8")
    (docsrc / "glossary.rst").write_text(
        "Glossary\n========\n\n* **Point** — That which has no part.\n",
        encoding="utf-8",
    )
    (docsrc / "index.rst").write_text(
        ":layout: book\n"
        ":book_title: Clean ToC Codex\n"
        ":author: Tester\n\n"
        "Clean ToC Codex\n"
        "===============\n\n"
        "* Preserved editorial note item.\n\n"
        ".. collection::\n"
        "   :sort: order\n",
        encoding="utf-8",
    )
    (docsrc / "ch1" / "index.rst").write_text(
        ":layout: book\n:order: 1\n\nChapter I\n=========\n\nBody one.\n",
        encoding="utf-8",
    )
    (docsrc / "ch2" / "index.rst").write_text(
        ":layout: book\n:order: 2\n\nChapter II\n==========\n\nBody two.\n",
        encoding="utf-8",
    )

    out_epub = tmp_path / "clean_toc.epub"
    build_epub(book=".", output=str(out_epub), repo=str(proj), quiet=True, strict=True, use_epubcheck=False)
    assert validate_epub(out_epub) == []

    with zipfile.ZipFile(out_epub) as zf:
        idx_xml = zf.read("index.xhtml").decode("utf-8")
        assert 'class="collection' in idx_xml
        assert "Preserved editorial note item." in idx_xml
        for member in zf.namelist():
            if member.endswith(".xhtml") and member != "nav.xhtml":
                content = zf.read(member).decode("utf-8")
                assert "toctree-wrapper" not in content
                assert "toctree-l1" not in content
        nav_xml = zf.read("nav.xhtml").decode("utf-8")
        assert "Chapter I" in nav_xml
        assert "Chapter II" in nav_xml
        assert "Glossary" in nav_xml

    # 3. Validation rejects raw toctree-l1 if injected; finalize_epub strips it cleanly
    dirty_epub = tmp_path / "dirty_toc.epub"
    with zipfile.ZipFile(out_epub, "r") as zin, zipfile.ZipFile(dirty_epub, "w") as zout:
        for info in zin.infolist():
            data = zin.read(info.filename)
            if info.filename == "index.xhtml":
                txt = data.decode("utf-8").replace(
                    "</body>",
                    '<ul><li class="toctree-l1"><a href="ch1/index.xhtml">Chapter I</a></li></ul></body>',
                )
                data = txt.encode("utf-8")
            if info.filename == "mimetype":
                m_info = zipfile.ZipInfo("mimetype")
                m_info.compress_type = zipfile.ZIP_STORED
                zout.writestr(m_info, data)
            else:
                zout.writestr(info.filename, data)

    dirty_errs = validate_epub(dirty_epub)
    assert any("raw Sphinx toctree bullet list" in e for e in dirty_errs)
    finalize_epub(dirty_epub)
    assert validate_epub(dirty_epub) == []


def test_epub_svg_normalizes_and_validates_strict_ncname_ids(tmp_path: Path) -> None:
    """MathJax tags omit colons in IDs, _sanitize_svg_fragment normalizes NCNames, and validate_epub enforces it."""
    import zipfile

    from photon_platform.publish.epub_postprocess import (
        _sanitize_svg_fragment,
        finalize_epub,
        validate_epub,
    )
    from photon_platform.publish.math_svg import render_math_to_svg
    from photon_platform.publish.publish import build_epub

    # 1. render_math_to_svg with \tag{4} produces zero id="mjx-eqn:4"
    tagged_svg = render_math_to_svg(r"a + b = c \tag{4}", inline=False)
    assert tagged_svg is not None
    assert "mjx-eqn:" not in tagged_svg
    assert 'id="' not in tagged_svg
    ET.fromstring(tagged_svg)

    # 2. _sanitize_svg_fragment rewrites colon IDs and matching url(#...) refs into strict NCNames
    bad_svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
        '<defs><linearGradient id="grad:1"><stop offset="0%"/></linearGradient></defs>'
        '<g id="mjx-eqn:4" fill="url(#grad:1)"><rect width="10" height="10"/></g>'
        "</svg>"
    )
    cleaned_svg = _sanitize_svg_fragment(bad_svg, prefix="svg0")
    assert "mjx-eqn:4" not in cleaned_svg
    assert "grad:1" not in cleaned_svg
    assert 'id="svg0-mjx-eqn-4"' in cleaned_svg
    assert 'id="svg0-grad-1"' in cleaned_svg
    assert 'url(#svg0-grad-1)' in cleaned_svg
    ET.fromstring(cleaned_svg)

    # 3. validate_epub catches injected non-NCName SVG id and finalize_epub repairs it
    proj = tmp_path / "ncname_proj"
    (proj / ".git").mkdir(parents=True)
    docsrc = proj / "docsrc"
    docsrc.mkdir()
    (docsrc / "conf.py").write_text('project = "NCName Codex"\n', encoding="utf-8")
    (docsrc / "index.rst").write_text(
        ":layout: book\n:book_title: NCName Codex\n:author: Tester\n\n"
        "NCName Codex\n============\n\nEquation :math:`x = y`.\n",
        encoding="utf-8",
    )
    out_epub = tmp_path / "ncname.epub"
    build_epub(book=".", output=str(out_epub), repo=str(proj), quiet=True, strict=True, use_epubcheck=False)
    assert validate_epub(out_epub) == []

    bad_epub = tmp_path / "bad_ncname.epub"
    with zipfile.ZipFile(out_epub, "r") as zin, zipfile.ZipFile(bad_epub, "w") as zout:
        for info in zin.infolist():
            data = zin.read(info.filename)
            if info.filename == "index.xhtml":
                txt = data.decode("utf-8").replace(
                    "</svg>",
                    '<g id="svg0-mjx-eqn:4"/></svg>',
                    1,
                )
                data = txt.encode("utf-8")
            if info.filename == "mimetype":
                m_info = zipfile.ZipInfo("mimetype")
                m_info.compress_type = zipfile.ZIP_STORED
                zout.writestr(m_info, data)
            else:
                zout.writestr(info.filename, data)

    errs = validate_epub(bad_epub)
    assert any("non-NCName id='svg0-mjx-eqn:4'" in e for e in errs)
    finalize_epub(bad_epub)
    assert validate_epub(bad_epub) == []


def test_epub_chapter_nav_generic_buttons_and_unescaped_titles() -> None:
    """EPUB chapter nav uses compact Prev/Next labels with un-double-escaped hover titles."""
    app = SimpleNamespace(
        builder=_FakeBuilder(),
        env=SimpleNamespace(found_docs={"book/index", "book/ch1", "book/ch2", "book/ch3"}, metadata={}),
        config=SimpleNamespace(master_doc="index"),
    )
    book_ctx = {
        "book_root": "book/index",
        "prev": {
            "docname": "book/ch1",
            "title": "Book I — Demonstrative Science &amp; Axioms",
        },
        "next": {
            "docname": "book/ch3",
            "title": "Posterior Analytics I.2 — Episteme &amp; First Principles",
        },
    }
    html = _build_epub_chapter_nav_html(app, "book/ch2", book_ctx, position="top")
    assert ">&#8592; Prev</a>" in html
    assert ">Next &#8594;</a>" in html
    assert ">&#8592; Book I" not in html
    assert 'title="Book I — Demonstrative Science &amp; Axioms"' in html
    assert 'title="Posterior Analytics I.2 — Episteme &amp; First Principles"' in html
    assert "&amp;amp;" not in html


