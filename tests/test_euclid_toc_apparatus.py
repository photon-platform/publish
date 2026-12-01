"""Tests for 3-way apparatus (:cite: in bibliography/sources/concordance), Euclid InterSphinx justifications, and contrived-TOC/Euclid audit rules."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from photon_platform.publish.bibliography import _infer_backlink_kind_and_slug
from photon_platform.publish.book_audit import audit_repo_books
from photon_platform.publish.directives.elements import (
    _get_current_book,
    _lookup_single_enunciation,
    _resolve_justification_href,
    infer_justification_target,
)
from photon_platform.publish.roles.geometry import _resolve_apparatus_link


def test_infer_justification_target_historical_euclid_forms() -> None:
    """`infer_justification_target` parses Byrne, Casey, Pacioli, and classical Euclid forms."""
    assert infer_justification_target("(B. 1. pr. 47.)") == "I.47"
    assert infer_justification_target("(B. 5. def. 5.)") == "V.def.5"
    assert infer_justification_target("(post. 3.)") == "I.post.3"
    assert infer_justification_target("(ax. 1.)") == "I.cn.1"
    assert infer_justification_target("Common Notion 2") == "I.cn.2"
    assert infer_justification_target("(def. 15.)", current_book="I") == "I.def.15"
    assert infer_justification_target("(pr. 5.)", current_book="III") == "III.5"
    assert infer_justification_target("Euclid I.47") == "I.47"
    assert infer_justification_target("Book VI, Prop. 4") == "VI.4"
    assert infer_justification_target("Data 12") == "D.12"
    assert infer_justification_target("I.Post.1") == "I.post.1"
    assert infer_justification_target("I.C.N.3") == "I.cn.3"


def test_get_current_book_hyphen_and_underscore() -> None:
    env_h = SimpleNamespace(docname="coloured_euclid/book-vi/04/index", metadata={})
    env_u = SimpleNamespace(docname="heath/volume_I/book_iii/prop_01/index", metadata={})
    assert _get_current_book(env_h) == "VI"
    assert _get_current_book(env_u) == "III"


def test_resolve_justification_href_explicit_euclid_prefix_beats_local() -> None:
    """Explicit `euclid:I.47` resolves directly in the `euclid` intersphinx inventory even if a local label exists."""
    std_domain = SimpleNamespace(
        anonlabels={"i.47": ("local_book/prop47", "i-47")},
        labels={},
    )
    euclid_item = SimpleNamespace(uri="https://geometor.github.io/euclid/heath/volume_I/book_i/propositions/47/index.html#i-47")
    env = SimpleNamespace(
        get_domain=lambda name: std_domain,
        intersphinx_named_inventory={"euclid": {"std:label": {"i.47": euclid_item}}},
        intersphinx_inventory={},
    )
    builder = SimpleNamespace(
        env=env,
        current_docname="coloured_euclid/book-i/47/index",
        get_relative_uri=lambda src, dst: "../../local_book/prop47.html",
    )
    translator = SimpleNamespace(builder=builder)

    # Without prefix: local label wins
    assert _resolve_justification_href(translator, "I.47") == "../../local_book/prop47.html#i-47"
    # With explicit `euclid:` prefix: intersphinx `euclid` wins
    assert _resolve_justification_href(translator, "euclid:I.47") == euclid_item.uri


def test_lookup_single_enunciation_strips_euclid_prefix_and_uses_canon_id(tmp_path: Path) -> None:
    euclid_dir = tmp_path / "euclid" / "resources" / "heath"
    euclid_dir.mkdir(parents=True)
    (euclid_dir / "enunciations.json").write_text(
        '{"I.47": "In right-angled triangles the square on the side subtending the right angle is equal to the squares on the sides containing the right angle."}',
        encoding="utf-8",
    )
    book_docsrc = tmp_path / "casey" / "docsrc"
    book_docsrc.mkdir(parents=True)
    env = SimpleNamespace(srcdir=str(book_docsrc), metadata={})

    tip = _lookup_single_enunciation(env, "sequel_to_euclid", "euclid:i.47")
    assert tip is not None
    assert tip.startswith("I.47: In right-angled triangles")


def test_cite_role_resolves_across_bibliography_sources_and_concordance() -> None:
    """`:cite:` resolves standalone records across bibliography/, sources/, and concordance/."""
    found_docs = {
        "bibliography/euclid-elements",
        "sources/casey-1888",
        "concordance/altshiller-court-1952",
    }
    env = SimpleNamespace(found_docs=found_docs, publish_cards={}, srcdir=".")
    builder = SimpleNamespace(
        current_docname="sequel_to_euclid/book_01/index",
        env=env,
        get_relative_uri=lambda src, dst: f"../../{dst}.html",
    )
    translator = SimpleNamespace(builder=builder)

    href_bib, _, _ = _resolve_apparatus_link(translator, "cite", "euclid:elements")
    href_src, _, _ = _resolve_apparatus_link(translator, "cite", "casey:1888")
    href_conc, _, _ = _resolve_apparatus_link(translator, "cite", "altshiller-court:1952")

    assert href_bib == "../../bibliography/euclid-elements.html"
    assert href_src == "../../sources/casey-1888.html"
    assert href_conc == "../../concordance/altshiller-court-1952.html"

    assert _infer_backlink_kind_and_slug("sources/casey-1888", {}, None) == ("cite", "casey-1888")
    assert _infer_backlink_kind_and_slug("concordance/altshiller-court-1952", {}, None) == (
        "cite",
        "altshiller-court-1952",
    )


def test_book_audit_contrived_toc_euclid_refs_and_infra_dirs(tmp_path: Path) -> None:
    """`audit_repo_books` ignores bibliography/concordance infra files, flags contrived TOCs (but not printed Contents), and counts unlinked Euclid refs."""
    docsrc = tmp_path / "docsrc"
    # Apparatus infra files with `-en` / `-la` suffix must NOT trigger legacy_track_filenames
    (docsrc / "bibliography").mkdir(parents=True)
    (docsrc / "bibliography" / "hilbert-1902-en.rst").write_text("Hilbert 1902\n============\n", encoding="utf-8")
    (docsrc / "concordance").mkdir(parents=True)
    (docsrc / "concordance" / "vallee-poussin-de-la.rst").write_text("VP\n==\n", encoding="utf-8")

    # Book root with contrived manual TOC + collection + unlinked Euclid ref
    book_dir = docsrc / "treatise"
    book_dir.mkdir(parents=True)
    (book_dir / "index.rst").write_text(
        ":layout: book\n:book_title: Sample Treatise\n:excerpt: Concise treatise overview.\n\n"
        "Sample Treatise\n===============\n\n"
        "Table of Contents\n-----------------\n\n"
        "* :doc:`Chapter I <ch01/index>`\n"
        "* :doc:`Chapter II <ch02/index>`\n"
        "* :doc:`Chapter III <ch03/index>`\n"
        "* :doc:`Chapter IV <ch04/index>`\n\n"
        ".. collection::\n   :sort: order\n\n"
        "By Euclid I.47 and (post. 1.) we conclude, whereas :ref:`Euclid I.1 <euclid:i.1>` is linked.\n",
        encoding="utf-8",
    )
    (book_dir / "summary.rst").write_text("Summary\n=======\n", encoding="utf-8")

    # Authentic historical printed Contents page MUST be exempt
    contents_dir = book_dir / "contents"
    contents_dir.mkdir()
    (contents_dir / "index.rst").write_text(
        ":layout: book\n:excerpt: Original printed table of contents.\n\n"
        "Contents\n========\n\n"
        "* :doc:`Chapter I <../ch01/index>`\n"
        "* :doc:`Chapter II <../ch02/index>`\n"
        "* :doc:`Chapter III <../ch03/index>`\n"
        "* :doc:`Chapter IV <../ch04/index>`\n\n"
        ".. collection::\n",
        encoding="utf-8",
    )
    (contents_dir / "summary.rst").write_text("Summary\n=======\n", encoding="utf-8")

    # Chapter missing curated :excerpt:
    ch1 = book_dir / "ch01"
    ch1.mkdir()
    (ch1 / "index.rst").write_text(
        ":layout: book\n\nChapter I\n=========\n\nJust body text.\n",
        encoding="utf-8",
    )
    (ch1 / "summary.rst").write_text("Summary\n=======\n", encoding="utf-8")

    rep = audit_repo_books(tmp_path)
    assert rep.legacy_track_filenames == []
    assert rep.contrived_toc_alongside_collection == ["treatise/index"]
    assert rep.unlinked_euclid_ref_total == 2  # `Euclid I.47` and `(post. 1.)`, NOT `:ref:`Euclid I.1``
    assert rep.missing_card_excerpts == ["treatise/ch01"]
