"""Unit tests for companion track detection, EPUB track bar labels, and :nav_title: navigation."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from docutils import nodes
from photon_platform.publish.book import (
    _build_epub_tracks_bar_html,
    detect_companion_tracks,
)
from photon_platform.publish.directives.collection import build_nav_links


def test_detect_greek_and_french_companion_tracks() -> None:
    """Greek (-el) and French (-fr) tracks resolve with English labels in companion switcher."""
    env = SimpleNamespace(
        found_docs={
            "loci_mathematici/unit-01/unit-01-en",
            "loci_mathematici/unit-01/unit-01-el",
            "loci_mathematici/unit-01/unit-01-summary",
            "loci_mathematici/unit-01/unit-01-notes",
            "science_and_hypothesis/part-1/part-1-en",
            "science_and_hypothesis/part-1/part-1-fr",
            "science_and_hypothesis/part-1/part-1-summary",
        }
    )

    gr_tracks = detect_companion_tracks(env, "loci_mathematici/unit-01/unit-01-el")
    assert [(t["key"], t["label"], t["active"]) for t in gr_tracks] == [
        ("en", "English", False),
        ("el", "Greek", True),
        ("summary", "Summary", False),
        ("notes", "Notes", False),
    ]

    fr_tracks = detect_companion_tracks(env, "science_and_hypothesis/part-1/part-1-fr")
    assert [(t["key"], t["label"], t["active"]) for t in fr_tracks] == [
        ("en", "English", False),
        ("fr", "French", True),
        ("summary", "Summary", False),
    ]


def test_epub_track_bar_english_defaults_and_hoenen_override() -> None:
    """EPUB track bar defaults to English ('Contents', 'People') and honors Hoenen overrides."""
    builder = SimpleNamespace(get_relative_uri=lambda _src, dst: f"../{dst}.xhtml")
    env = SimpleNamespace(
        found_docs={
            "grundlagen/index",
            "grundlagen/ch1-en",
            "grundlagen/persons",
            "grundlagen/bibliography",
        },
        metadata={"grundlagen/index": {}},
    )
    app = SimpleNamespace(builder=builder, env=env, config=SimpleNamespace(master_doc="index"))
    html_default = _build_epub_tracks_bar_html(
        app,
        "grundlagen/ch1-en",
        {"book_root": "grundlagen/index", "book_tracks": []},
    )
    assert ">Contents<" in html_default
    assert ">People<" in html_default
    assert "Conspectus" not in html_default

    env.metadata["grundlagen/index"] = {
        "toc_label": "Conspectus",
        "persons_label": "Index Nominum",
    }
    html_hoenen = _build_epub_tracks_bar_html(
        app,
        "grundlagen/ch1-en",
        {"book_root": "grundlagen/index", "book_tracks": []},
    )
    assert ">Conspectus<" in html_hoenen
    assert ">Index Nominum<" in html_hoenen


def test_nav_title_override_and_deterministic_sorting() -> None:
    """:nav_title: overrides full document H1 in header_nav_list while preserving sort order."""
    env = SimpleNamespace(
        found_docs={"book/index", "persons", "mission/index"},
        metadata={
            "book/index": {
                "navigation": "header",
                "order": "1",
                "nav_title": "Foundations of Geometry",
            },
            "persons": {"navigation": "header", "order": "5", "nav_title": "People"},
            "mission/index": {"navigation": "header", "order": "10"},
        },
        titles={
            "book/index": nodes.title(text="GRUNDLAGEN DER GEOMETRIE — FULL TREATISE TITLE"),
            "persons": nodes.title(text="Biographical Register of Geometers"),
            "mission/index": nodes.title(text="Mission"),
        },
    )
    app = SimpleNamespace(env=env)
    context: dict = {"meta": {}}
    build_nav_links(app, "index", "page.html", context, None)
    assert [(item["docname"], item["title"]) for item in context["header_nav_list"]] == [
        ("book/index", "Foundations of Geometry"),
        ("persons", "People"),
        ("mission/index", "Mission"),
    ]


def test_book_title_page_tracks_no_bleed_and_page_labels() -> None:
    """Book Title Page :tracks: stay on index/title-la and page_meta overrides utility labels."""
    builder = SimpleNamespace(get_relative_uri=lambda _src, dst: f"../{dst}.xhtml")
    env = SimpleNamespace(
        found_docs={
            "treatise/index",
            "treatise/title-la",
            "treatise/bibliography",
            "treatise/persons",
        },
        metadata={
            "treatise/index": {
                "type": "book",
                "tracks": "English: index | Latin: title-la",
            },
            "treatise/title-la": {
                "type": "book_title",
                "tracks": "English: index | Latin: title-la",
                "toc_label": "Conspectus",
                "persons_label": "Index Nominum",
            },
            "treatise/bibliography": {},
        },
    )
    assert [(t["label"], t["active"]) for t in detect_companion_tracks(env, "treatise/index")] == [
        ("English", True),
        ("Latin", False),
    ]
    assert detect_companion_tracks(env, "treatise/bibliography") == []

    app = SimpleNamespace(builder=builder, env=env, config=SimpleNamespace(master_doc="index"))
    html_la = _build_epub_tracks_bar_html(
        app,
        "treatise/title-la",
        {"book_root": "treatise/index", "book_tracks": []},
    )
    assert ">Conspectus<" in html_la
    assert ">Index Nominum<" in html_la


def test_etc_multitrack_and_mathjax_unification() -> None:
    from pathlib import Path

    from photon_platform.publish.book import _update_book_prev_next

    found = {
        "centers/c-00001-00019/x-00001/index",
        "centers/c-00001-00019/x-00001/lines",
        "centers/c-00001-00019/x-00001/relations",
        "centers/c-00001-00019/x-00001/notes",
        "centers/c-00001-00019/x-00001/code",
        "centers/c-00001-00019/x-00002/index",
        "centers/c-00001-00019/x-00002/lines",
        "centers/c-00001-00019/x-00002/relations",
        "centers/c-00001-00019/x-00002/notes",
        "centers/c-00001-00019/x-00002/code",
    }
    env = SimpleNamespace(
        found_docs=found,
        metadata={
            "centers/c-00001-00019/x-00001/index": {
                "tracks": "Overview: index | Lines: lines | Relations: relations | Notes: notes | Code: code"
            },
            "centers/c-00001-00019/x-00002/index": {
                "tracks": "Overview: index | Lines: lines | Relations: relations | Notes: notes | Code: code"
            },
        },
        titles={doc: SimpleNamespace(astext=lambda d=doc: d) for doc in found},
    )
    tracks = detect_companion_tracks(env, "centers/c-00001-00019/x-00001/lines")
    assert [(t["key"], t["label"], t["active"]) for t in tracks] == [
        ("index", "Overview", False),
        ("lines", "Lines", True),
        ("relations", "Relations", False),
        ("notes", "Notes", False),
        ("code", "Code", False),
    ]

    # Verify track-preserving Prev/Next steps from X_1/lines -> X_2/lines
    relations = {
        "centers/c-00001-00019/x-00001/index": [None, None, "centers/c-00001-00019/x-00001/lines"],
        "centers/c-00001-00019/x-00001/lines": [
            "centers/c-00001-00019/x-00001/index",
            "centers/c-00001-00019/x-00001/index",
            "centers/c-00001-00019/x-00002/index",
        ],
        "centers/c-00001-00019/x-00002/index": [
            None,
            "centers/c-00001-00019/x-00001/lines",
            "centers/c-00001-00019/x-00002/lines",
        ],
    }
    builder = SimpleNamespace(
        relations=relations,
        get_relative_uri=lambda from_doc, to_doc: f"{to_doc}.html",
    )
    app = SimpleNamespace(builder=builder, env=env)
    ctx = {"prev": None, "next": None}
    _update_book_prev_next(app, "centers/c-00001-00019/x-00001/lines", ctx)
    assert ctx["next"]["link"].endswith("x-00002/lines.html")

    # Verify MathJax v4 standardization (no KaTeX in foundation layout or folio_review base)
    pkg_root = Path(__file__).resolve().parents[1] / "src" / "photon_platform" / "publish"
    layout_html = (pkg_root / "themes" / "foundation" / "layout.html").read_text(encoding="utf-8")
    assert "katex" not in layout_html.lower()
    folio_base = (pkg_root / "folio_review" / "templates" / "base.html").read_text(encoding="utf-8")
    assert "katex" not in folio_base.lower()
    assert "mathjax@4/tex-mml-chtml.js" in folio_base
    card_html = (pkg_root / "themes" / "foundation" / "components" / "card.html").read_text(encoding="utf-8")
    assert 'loading="lazy"' in card_html


def test_book_cover_masthead_and_subtitle_dedup(tmp_path: Path) -> None:
    """Book root pages get a single clean masthead without duplicate H1/rubric or raw witness dump."""
    from jinja2 import Environment, FileSystemLoader
    from photon_platform.publish.book import (
        _clean_book_subtitle,
        setup_book_page_context,
    )

    assert (
        _clean_book_subtitle(
            "Grundlagen der Geometrie — David Hilbert (1899)",
            author="David Hilbert",
            year="1899",
        )
        == "Grundlagen der Geometrie"
    )
    assert (
        _clean_book_subtitle(
            "Solutio facilis problematum (1765 / 1767)",
            author="Leonhard Euler",
            year="1765",
        )
        == "Solutio facilis problematum"
    )

    srcdir = tmp_path / "docsrc"
    (srcdir / "grundlagen").mkdir(parents=True)
    (srcdir / "grundlagen" / "hero.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><circle cx="50" cy="50" r="40"/></svg>',
        encoding="utf-8",
    )

    found = {
        "grundlagen/index",
        "grundlagen/title-de",
        "grundlagen/intro/index",
        "grundlagen/glossary",
        "grundlagen/people/index",
        "bibliography/index",
    }
    env = SimpleNamespace(
        srcdir=str(srcdir),
        found_docs=found,
        metadata={
            "grundlagen/index": {
                "layout": "book",
                "book_title": "Foundations of Geometry",
                "book_subtitle": "Grundlagen der Geometrie — David Hilbert (1899)",
                "author": "David Hilbert",
                "year": "1899",
                "publisher": "B. G. Teubner, Leipzig",
                "excerpt": "Hilbert's five axiom groups for Euclidean geometry.",
                "kicker": "Editio Princeps · 1899",
                "card_image": "grundlagen/hero.svg",
                "media_style": "vector",
                "tracks": "English: index | German (1899): title-de",
            },
            "grundlagen/intro/index": {"layout": "book", "order": "1"},
        },
        titles={
            "grundlagen/index": nodes.title(text="Foundations of Geometry"),
            "grundlagen/intro/index": nodes.title(text="Introduction"),
        },
        toctree_includes={"grundlagen/index": ["grundlagen/intro/index"]},
        config=SimpleNamespace(project="Hilbert", root_doc="index", master_doc="index"),
    )
    builder = SimpleNamespace(
        name="html",
        relations={
            "other_book/final": [None, None, "grundlagen/index"],
            "grundlagen/index": [None, "other_book/final", "grundlagen/intro/index"],
            "grundlagen/intro/index": [None, "grundlagen/index", None],
        },
        get_relative_uri=lambda _from, to: f"{to}.html",
    )
    app = SimpleNamespace(env=env, builder=builder, config=env.config, outdir=None)
    raw_body = (
        '<section id="foundations-of-geometry"><h1>Foundations of Geometry</h1>'
        '<p class="rubric"><em>Grundlagen der Geometrie</em> — David Hilbert (1899)</p>'
        '<div class="title-page docutils container"><div class="line-block"><div class="line">Witness detail</div></div></div>'
        '<p>Opening synopsis.</p></section>'
    )
    ctx: dict = {
        "body": raw_body,
        "meta": {},
        "pathto": lambda target, *_args: str(target),
        "pagename": "grundlagen/index",
        "master_doc": "index",
    }
    tpl = setup_book_page_context(app, "grundlagen/index", "page.html", ctx, None)
    assert tpl == "book_layout.html"
    assert ctx["prev"] is None
    assert ctx["next"]["link"] == "grundlagen/intro/index.html"
    assert ctx["book_cover"]["subtitle"] == "Grundlagen der Geometrie"
    assert ctx["book_cover"]["image_svg"]
    assert len(ctx["book_cover"]["apparatus"]) >= 3
    assert "<h1>Foundations of Geometry</h1>" not in ctx["body"]
    assert '<p class="rubric">' not in ctx["body"]
    assert '<details class="book-witness-dossier">' in ctx["body"]

    pkg_root = Path(__file__).resolve().parents[1] / "src" / "photon_platform" / "publish"
    theme_dir = pkg_root / "themes" / "foundation"
    jenv = Environment(loader=FileSystemLoader(str(theme_dir)))
    rendered = jenv.get_template("components/book_cover_masthead.html").render(**ctx)
    assert '<h1 class="book-cover-title">Foundations of Geometry</h1>' in rendered
    assert "Start Reading &rarr;" in rendered
    assert "Full Outline (1 unit)" in rendered
    assert "Glossary" in rendered


def test_shorten_crumb_labels_preserves_unspaced_ranges() -> None:
    from photon_platform.publish.book import (
        _shorten_book_home_label,
        _shorten_leaf_crumb_label,
    )

    assert _shorten_leaf_crumb_label("§§ 1–9") == "§§ 1–9"
    assert _shorten_leaf_crumb_label("Books I–V") == "Books I–V"
    assert _shorten_leaf_crumb_label("Book I – Triangles") == "Book I"
    assert _shorten_book_home_label("Harmonices Mundi: 1619") == "Harmonices Mundi"




