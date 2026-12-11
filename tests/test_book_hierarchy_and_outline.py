"""Tests for English-first auto-tracks, auxiliary skipping, auto companion toctree, book outline, and audit-book."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from docutils import nodes
from photon_platform.publish.book import (
    _is_auxiliary_track_doc,
    build_book_outline_tree,
    detect_companion_tracks,
    discover_book_roots,
    inject_companion_tracks_toctree,
    resolve_book_context,
)
from photon_platform.publish.book_audit import audit_repo_books


def test_folder_per_unit_bare_tracks_auto_detect_english_first() -> None:
    """Folder-per-unit `index` + bare `la`/`de`/`el`/`fr`/`it` + `summary`/`notes` auto-detects English first."""
    env = SimpleNamespace(
        found_docs={
            "grundlagen/chapter_01/sec_01/index",
            "grundlagen/chapter_01/sec_01/de",
            "grundlagen/chapter_01/sec_01/summary",
            "grundlagen/chapter_01/sec_01/notes",
        },
        metadata={
            "grundlagen/chapter_01/sec_01/index": {"layout": "book", "order": "1"},
        },
    )
    tracks = detect_companion_tracks(env, "grundlagen/chapter_01/sec_01/de")
    assert [(t["key"], t["label"], t["active"]) for t in tracks] == [
        ("en", "English", False),
        ("de", "German", True),
        ("summary", "Summary", False),
        ("notes", "Notes", False),
    ]


def test_legacy_hoenen_bare_stem_puts_english_before_latin() -> None:
    """Legacy `<stem>` (Latin) + `<stem>-en` (English) auto-detects English first, Latin second."""
    env = SimpleNamespace(
        found_docs={
            "de_noetica_geometriae/caput-1/caput-1",
            "de_noetica_geometriae/caput-1/caput-1-en",
            "de_noetica_geometriae/caput-1/caput-1-summary",
            "de_noetica_geometriae/caput-1/translation-notes-caput-1",
        },
        metadata={},
    )
    tracks = detect_companion_tracks(env, "de_noetica_geometriae/caput-1/caput-1-en")
    assert [(t["key"], t["label"], t["active"]) for t in tracks] == [
        ("en", "English", True),
        ("la", "Latin", False),
        ("summary", "Summary", False),
        ("notes", "Notes", False),
    ]
    assert _is_auxiliary_track_doc(env, "de_noetica_geometriae/caput-1/caput-1") is True
    assert _is_auxiliary_track_doc(env, "de_noetica_geometriae/caput-1/caput-1-en") is False


def test_book_title_page_auto_detects_title_lang_without_explicit_tracks() -> None:
    """Book root `index` + `title-la` auto-detects English | Latin without manual `:tracks:`."""
    env = SimpleNamespace(
        found_docs={"treatise/index", "treatise/title-la"},
        metadata={"treatise/index": {"layout": "book", "book_title": "Treatise", "type": "book"}},
    )
    tracks = detect_companion_tracks(env, "treatise/index")
    assert [(t["key"], t["label"], t["active"]) for t in tracks] == [
        ("en", "English", True),
        ("la", "Latin", False),
    ]


def test_greek_french_danish_and_title_pages_marked_auxiliary() -> None:
    """Greek (`el`/`grc`), French (`fr`), Danish (`da`), and `title-*` are skipped by Prev/Next."""
    env = SimpleNamespace(found_docs=set(), metadata={})
    for doc in (
        "book/ch1/el",
        "book/ch1/grc",
        "book/ch1/fr",
        "book/ch1/da",
        "book/ch1/ch1-el",
        "book/ch1/ch1-fr",
        "book/title-el",
        "book/title-la",
    ):
        assert _is_auxiliary_track_doc(env, doc) is True, doc


def test_outermost_book_title_not_overwritten_by_nested_subbook() -> None:
    """A sub-book accidentally declaring `:book_title:` does not clobber the parent book title."""
    env = SimpleNamespace(
        found_docs={
            "synagoge/index",
            "synagoge/book_07/index",
            "synagoge/book_07/prop_01/index",
        },
        metadata={
            "synagoge/index": {"layout": "book", "book_title": "Mathematical Collection"},
            "synagoge/book_07/index": {"layout": "book", "book_title": "Book VII"},
            "synagoge/book_07/prop_01/index": {},
        },
        titles={},
    )
    ctx = resolve_book_context(env, "synagoge/book_07/prop_01/index")
    assert ctx["book_root"] == "synagoge/index"
    assert ctx["book_title"] == "Mathematical Collection"
    assert discover_book_roots(env) == ["synagoge/index"]


def test_inject_companion_tracks_toctree(tmp_path: Path) -> None:
    """`inject_companion_tracks_toctree` appends missing bare companion tracks to book `index.rst`."""
    unit = tmp_path / "book" / "sec_01"
    unit.mkdir(parents=True)
    (tmp_path / "book" / "index.rst").write_text(":layout: book\n:book_title: Demo\n", encoding="utf-8")
    (unit / "index.rst").write_text("Section 1\n=========\n\nBody.\n", encoding="utf-8")
    (unit / "de.rst").write_text("Deutsch\n=======\n", encoding="utf-8")
    (unit / "summary.rst").write_text("Summary\n=======\n", encoding="utf-8")
    (unit / "notes.rst").write_text("Notes\n=====\n", encoding="utf-8")

    app = SimpleNamespace(env=SimpleNamespace(srcdir=str(tmp_path)))
    src = ["Section 1\n=========\n\nBody.\n"]
    inject_companion_tracks_toctree(app, "book/sec_01/index", src)
    assert ".. toctree::" in src[0]
    assert "   de\n" in src[0]
    assert "   summary\n" in src[0]
    assert "   notes\n" in src[0]


def test_build_book_outline_tree_skips_auxiliary_and_apparatus() -> None:
    """`build_book_outline_tree` produces a clean English nested tree with inline companion tracks."""
    found = {
        "book/index",
        "book/title-la",
        "book/bibliography",
        "book/ch_01/index",
        "book/ch_01/summary",
        "book/ch_01/sec_01/index",
        "book/ch_01/sec_01/la",
        "book/ch_01/sec_01/summary",
        "book/ch_01/sec_01/notes",
    }
    env = SimpleNamespace(
        found_docs=found,
        toctree_includes={
            "book/index": ["book/ch_01/index", "book/bibliography", "book/title-la"],
            "book/ch_01/index": ["book/ch_01/sec_01/index", "book/ch_01/summary"],
            "book/ch_01/sec_01/index": [
                "book/ch_01/sec_01/la",
                "book/ch_01/sec_01/summary",
                "book/ch_01/sec_01/notes",
            ],
        },
        metadata={
            "book/index": {"layout": "book", "book_title": "Demo Book", "type": "book"},
            "book/ch_01/index": {"type": "chapter", "title": "Chapter I"},
            "book/ch_01/sec_01/index": {"title": "Section 1", "canonical_id": "§ 1"},
        },
        titles={
            "book/index": nodes.title(text="Demo Book"),
            "book/ch_01/index": nodes.title(text="Chapter I"),
            "book/ch_01/sec_01/index": nodes.title(text="Section 1"),
        },
    )
    tree = build_book_outline_tree(env, "book/index")
    assert len(tree) == 1
    assert tree[0]["docname"] == "book/ch_01/index"
    assert len(tree[0]["children"]) == 1
    leaf = tree[0]["children"][0]
    assert leaf["docname"] == "book/ch_01/sec_01/index"
    assert [t["label"] for t in leaf["tracks"]] == ["English", "Latin", "Summary", "Notes"]


def test_audit_repo_books_flags_violations(tmp_path: Path) -> None:
    """`audit_repo_books` flags non-English-first tracks, legacy filenames, nested book_title, and dup apparatus."""
    docsrc = tmp_path / "docsrc"
    (docsrc / "bibliography.rst").parent.mkdir(parents=True)
    (docsrc / "bibliography.rst").write_text("Bib\n===\n", encoding="utf-8")
    book = docsrc / "treatise"
    (book / "sub").mkdir(parents=True)
    (book / "index.rst").write_text(":layout: book\n:book_title: Treatise\n", encoding="utf-8")
    (book / "bibliography.rst").write_text("Bib\n===\n", encoding="utf-8")
    (book / "sub" / "index.rst").write_text(
        ":layout: book\n:book_title: Sub\n\n.. collection::\n\n.. toctree::\n   :hidden:\n\n   u1/index\n",
        encoding="utf-8",
    )
    (book / "sub" / "prop_01-en.rst").write_text(
        ":tracks: Latin: prop_01-la | English: prop_01-en\n\nProp 1\n======\n\nParallel Reading Tracks\n-----------------------\n",
        encoding="utf-8",
    )

    rep = audit_repo_books(tmp_path)
    assert rep.book_roots == ["treatise/index"]
    assert len(rep.non_english_first_tracks) == 1
    assert "treatise/sub/prop_01-en" in rep.legacy_track_filenames
    assert "treatise/sub/index" in rep.nested_book_titles
    assert "treatise/sub/index" in rep.duplicate_collection_toctree
    assert any("bibliography.rst" in d for d in rep.duplicated_apparatus)
    assert "treatise/sub/prop_01-en" in rep.redundant_track_lists_in_body


def test_cards_and_outlines_omit_per_item_track_clutter() -> None:
    """Unit cards and outline templates render cleanly without excerpt-tracks or card-tag language pills."""
    from jinja2 import Environment, FileSystemLoader
    from photon_platform.publish.book import _render_outline_nodes_html

    theme_dir = Path("/home/phi/PROJECTS/photon-platform/publish/src/photon_platform/publish/themes/foundation")
    jenv = Environment(loader=FileSystemLoader(str(theme_dir)))

    card_html = jenv.get_template("components/card.html").render(
        article={
            "id": "book/sec_01",
            "docname": "book/sec_01/index",
            "type": "section",
            "title": "Epistle Dedicatory",
            "excerpt_text": "<p>To the Illustrious Estates.</p>",
            "languages": ["English", "Latin"],
            "companion_tracks": [
                {"docname": "book/sec_01/index", "label": "English"},
                {"docname": "book/sec_01/la", "label": "Latin"},
            ],
        },
        pathto=lambda uri, resource=False: uri,
        is_hero=False,
        is_directory=False,
    )
    assert "excerpt-tracks" not in card_html
    assert "card-tag" not in card_html
    assert "card-listing-footer" not in card_html
    # Visible card content must omit track/language strings (only data-attributes retain facets for portal search)
    inner_html = card_html.split('<div class="content card-inner">', 1)[1]
    assert "English" not in inner_html
    assert "Latin" not in inner_html

    outline_html = jenv.get_template("collection/outline.html").render(
        collection={
            "title": "",
            "class": "",
            "articles": [
                {
                    "docname": "book/sec_01/index",
                    "title": "Section 1",
                    "companion_tracks": [
                        {"docname": "book/sec_01/index", "label": "English"},
                        {"docname": "book/sec_01/la", "label": "Latin"},
                    ],
                    "children": [],
                }
            ],
            "tree": None,
        },
        pathto=lambda uri, resource=False: uri,
    )
    assert "excerpt-tracks" not in outline_html
    assert "Latin" not in outline_html

    fake_builder = SimpleNamespace(get_relative_uri=lambda src, dst: dst + ".html")
    nav_outline = _render_outline_nodes_html(
        fake_builder,
        "book/index",
        [
            {
                "docname": "book/sec_01/index",
                "title": "Section 1",
                "subtitle": "",
                "canonical_id": "§ 1",
                "folio": "0010",
                "tracks": [{"key": "en", "label": "English", "docname": "book/sec_01/index"}],
                "children": [],
            }
        ],
    )
    assert "excerpt-tracks" not in nav_outline


def test_collection_directive_track_resolution_and_no_dup_toctree(tmp_path: Path) -> None:
    """Track-specific `.. collection::` maps children to sibling `<track>` with fallback and omits duplicate toctree."""
    from photon_platform.publish.directives.collection import (
        CollectionDirective,
        PendingCollection,
    )
    from sphinx.addnodes import toctree as sphinx_toctree

    docsrc = tmp_path / "docsrc"
    for rel in ("book/ch_01/sec_01", "book/ch_01/sec_02"):
        (docsrc / rel).mkdir(parents=True)
    (docsrc / "book/ch_01/index.rst").write_text(":layout: book\n\nChapter I\n=========\n", encoding="utf-8")
    (docsrc / "book/ch_01/la.rst").write_text(":layout: book\n\nCaput I\n=======\n", encoding="utf-8")
    (docsrc / "book/ch_01/sec_01/index.rst").write_text(":order: 1\n\nS1\n==\n", encoding="utf-8")
    (docsrc / "book/ch_01/sec_01/la.rst").write_text("S1 LA\n=====\n", encoding="utf-8")
    (docsrc / "book/ch_01/sec_02/index.rst").write_text(":order: 2\n\nS2\n==\n", encoding="utf-8")

    def _run(docname: str, options: dict) -> list:
        env = SimpleNamespace(
            srcdir=str(docsrc),
            docname=docname,
            metadata={},
            app=SimpleNamespace(builder=SimpleNamespace(name="html")),
        )
        inst = CollectionDirective.__new__(CollectionDirective)
        inst.options = options
        inst.content = []
        inst.state = SimpleNamespace(document=SimpleNamespace(settings=SimpleNamespace(env=env)))
        return CollectionDirective.run(inst)

    # Auto-detected from `la.rst` basename
    res_la = _run("book/ch_01/la", {"sort": "order"})
    assert len(res_la) == 1 and isinstance(res_la[0], PendingCollection)
    assert not any(isinstance(n, sphinx_toctree) for n in res_la)
    assert res_la[0]["docnames"] == ["book/ch_01/sec_01/la", "book/ch_01/sec_02/index"]

    # Explicit `:track: la` option (e.g., on `title-la.rst` or named page)
    res_exp = _run("book/ch_01/index", {"sort": "order", "track": "la"})
    assert len(res_exp) == 1 and isinstance(res_exp[0], PendingCollection)
    assert res_exp[0]["docnames"] == ["book/ch_01/sec_01/la", "book/ch_01/sec_02/index"]


def test_breadcrumbs_stay_on_active_language_track() -> None:
    """Container and book-root breadcrumbs resolve to matching sibling `<track>` pages when available."""
    from photon_platform.publish.book import resolve_page_breadcrumbs

    env = SimpleNamespace(
        config=SimpleNamespace(master_doc="index"),
        found_docs={
            "index",
            "harmonices_mundi/index",
            "harmonices_mundi/title-la",
            "harmonices_mundi/liber_i/index",
            "harmonices_mundi/liber_i/la",
            "harmonices_mundi/liber_i/prop_01/index",
            "harmonices_mundi/liber_i/prop_01/la",
        },
        metadata={
            "harmonices_mundi/index": {"layout": "book", "book_title": "The Harmony of the World", "breadcrumb_title": "Harmony"},
            "harmonices_mundi/title-la": {"layout": "book", "breadcrumb_title": "Harmonices Mundi"},
            "harmonices_mundi/liber_i/index": {"layout": "book", "title": "Book I"},
            "harmonices_mundi/liber_i/la": {"layout": "book", "title": "Liber I"},
            "harmonices_mundi/liber_i/prop_01/index": {"layout": "book", "canonical_id": "I.Prop. I", "title": "Proposition I"},
            "harmonices_mundi/liber_i/prop_01/la": {"layout": "book", "canonical_id": "I.Prop. I", "title": "Propositio I"},
        },
        titles={},
    )
    ctx = {
        "is_book_page": True,
        "book_root": "harmonices_mundi/index",
        "book_title": "The Harmony of the World",
        "book_short_title": "Harmony",
        "canonical_id": "I.Prop. I",
        "book_breadcrumbs": [{"docname": "harmonices_mundi/liber_i/index", "title": "Book I"}],
        "book_tracks": [
            {"key": "en", "label": "English", "docname": "harmonices_mundi/liber_i/prop_01/index"},
            {"key": "la", "label": "Latin", "docname": "harmonices_mundi/liber_i/prop_01/la"},
        ],
    }
    res = resolve_page_breadcrumbs(SimpleNamespace(), env, "harmonices_mundi/liber_i/prop_01/la", ctx)
    crumbs = res["page_breadcrumbs"]
    assert crumbs[0]["docname"] == "harmonices_mundi/title-la"
    assert crumbs[0]["title"] == "Harmonices Mundi"
    assert crumbs[1]["docname"] == "harmonices_mundi/liber_i/la"
    assert crumbs[1]["title"] == "Liber I"
