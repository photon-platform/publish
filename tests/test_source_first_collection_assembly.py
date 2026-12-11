"""Tests for always-on source assembly during publish.build and declarative collection container building."""

from __future__ import annotations

import json
from pathlib import Path

from photon_platform.publish import publish
from photon_platform.publish.book_audit import audit_repo_books
from photon_platform.publish.folio_assemble import (
    assemble_collection_containers,
    assemble_repo,
    render_collection_container_rst,
    sync_collection_containers,
)


def test_render_and_sync_collection_containers_idempotent(tmp_path: Path) -> None:
    """`render_collection_container_rst` and `sync_collection_containers` generate clean, idempotent .. collection:: containers."""
    book_dir = tmp_path / "docsrc" / "treatise"
    containers = [
        {
            "path": "",
            "type": "book",
            "navigation": "header",
            "order": 1,
            "nav_title": "Sample Treatise",
            "book_title": "Sample Treatise",
            "author": "David Hilbert",
            "year": 1899,
            "tracks": "English: index | Summary: summary",
            "excerpt": "Concise axiomatic foundation of geometry.",
            "card_image": "treatise/ch01/0012.g1.svg",
            "media_style": "vector",
            "anchors": ["sample-treatise-index"],
            "title": "Sample Treatise",
            "rubric": "Editio Princeps (1899)",
            "title_page_lines": ["**Author:** David Hilbert", "|", "**Year:** 1899"],
            "epigraph": {"quote": "All knowledge begins with intuition.", "attribution": "Immanuel Kant"},
            "collection_heading": "Chapters",
            "collection": {"sort": "order"},
        },
        {
            "path": "ch01",
            "type": "chapter",
            "canonical_id": "Chapter I",
            "order": 1,
            "excerpt": "The five groups of geometric axioms.",
            "card_image": "0012.g1.svg",
            "media_style": "vector",
            "anchors": ["sample-ch01"],
            "title": "Chapter I",
            "subtitle": "The Five Groups of Axioms",
            "intro": "Introduces incidence, order, parallels, congruence, and continuity.",
        },
    ]

    first = sync_collection_containers(book_dir, containers, write=True)
    assert len(first) == 2
    assert all(r["changed"] and r["written"] for r in first)

    root_rst = (book_dir / "index.rst").read_text(encoding="utf-8")
    assert ":layout: book" in root_rst
    assert ":type: book" in root_rst
    assert ":excerpt: Concise axiomatic foundation of geometry." in root_rst
    assert ".. collection::\n   :sort: order" in root_rst
    assert "   | |" not in root_rst
    assert "\n   |\n" in root_rst
    assert "toc-outline" not in root_rst

    ch01_rst = (book_dir / "ch01" / "index.rst").read_text(encoding="utf-8")
    assert ":canonical_id: Chapter I" in ch01_rst
    assert ":subtitle: The Five Groups of Axioms" in ch01_rst

    # Second pass must be 100% idempotent (0 writes)
    second = sync_collection_containers(book_dir, containers, write=True)
    assert all(not r["changed"] and not r["written"] for r in second)

    # Audit confirms 0 contrived TOC issues and 0 missing excerpts on generated containers
    (book_dir / "summary.rst").write_text("Summary\n=======\n", encoding="utf-8")
    (book_dir / "ch01" / "summary.rst").write_text("Summary\n=======\n", encoding="utf-8")
    rep = audit_repo_books(tmp_path)
    assert rep.contrived_toc_alongside_collection == []
    assert rep.missing_card_excerpts == []


def test_render_collection_container_requires_title() -> None:
    try:
        render_collection_container_rst({"path": "ch01"})
    except ValueError as exc:
        assert "title" in str(exc)
    else:
        raise AssertionError("Expected ValueError when title is missing")


def test_assemble_repo_syncs_declarative_structure_map_collections(tmp_path: Path) -> None:
    """`assemble_repo` automatically syncs `structure_map.json['collections']` alongside a repo assembler."""
    ed_dir = tmp_path / "resources" / "codex"
    ed_dir.mkdir(parents=True)
    smap = {
        "edition": "codex",
        "book_docsrc": "codex",
        "collections": [
            {
                "path": "",
                "type": "book",
                "book_title": "Codex Demo",
                "title": "Codex Demo",
                "excerpt": "Declarative book root generated during assemble.",
            }
        ],
        "folios": {},
    }
    (ed_dir / "structure_map.json").write_text(json.dumps(smap), encoding="utf-8")

    asm_dir = tmp_path / "src" / "demo"
    asm_dir.mkdir(parents=True)
    (asm_dir / "assemble.py").write_text(
        "EDITION_SLUG = 'codex'\n"
        "def assemble_edition(repo_root, write=True):\n"
        "    return {'edition': 'codex', 'audit': {'ok': True}, 'units': []}\n",
        encoding="utf-8",
    )

    res = assemble_repo(tmp_path, check=False)
    assert res["ok"] is True
    assert res["editions"][0]["collections_count"] == 1
    assert (tmp_path / "docsrc" / "codex" / "index.rst").is_file()

    # Check mode sees 0 diffs
    chk = assemble_repo(tmp_path, check=True)
    assert chk["editions"][0]["collections"][0]["changed"] is False

    # Direct helper works identically
    direct = assemble_collection_containers(ed_dir, tmp_path / "docsrc" / "codex", write=False)
    assert len(direct) == 1
    assert direct[0]["changed"] is False


def test_publish_build_keeps_assembly_separate(tmp_path: Path, monkeypatch) -> None:
    """`publish.build` stays strictly Sphinx-only and never auto-invokes `assemble_repo`; run `publish assemble` separately."""
    (tmp_path / ".git").mkdir()
    docsrc = tmp_path / "docsrc"
    docsrc.mkdir()
    (docsrc / "conf.py").write_text("project = 'Demo'\n", encoding="utf-8")
    (docsrc / "index.rst").write_text("Demo\n====\n", encoding="utf-8")

    marker = tmp_path / "assembled_marker.txt"
    asm_dir = tmp_path / "src" / "demo"
    asm_dir.mkdir(parents=True)
    (asm_dir / "assemble.py").write_text(
        "from pathlib import Path\n"
        "EDITION_SLUG = 'demo'\n"
        "def assemble_edition(repo_root, write=True):\n"
        "    if write:\n"
        "        (Path(repo_root) / 'assembled_marker.txt').write_text('assembled', encoding='utf-8')\n"
        "    return {'edition': 'demo', 'audit': {'ok': True}, 'units': [{'unit': 'u1'}]}\n",
        encoding="utf-8",
    )

    monkeypatch.setattr(publish, "build_sass", lambda force=False, quiet=False: None)

    class _FakeSphinx:
        def __init__(self, *args, **kwargs):
            self.kwargs = kwargs

        def build(self, force_all=False):
            pass

    monkeypatch.setattr(publish, "Sphinx", _FakeSphinx)

    # 1. `publish.build` does NOT run assemble_edition automatically
    res_build = publish.build(repo=str(tmp_path), quiet=True)
    assert res_build["ok"] is True
    assert "assembled" not in res_build
    assert not marker.exists()

    # 2. Explicit `assemble_repo` builds from source when invoked separately
    res_asm = assemble_repo(tmp_path, check=False)
    assert res_asm["ok"] is True
    assert marker.read_text(encoding="utf-8") == "assembled"


def test_assemble_repo_forwards_check_and_flags_collection_drift(tmp_path: Path) -> None:
    """`assemble_repo(check=True)` forwards `check=True` to check-style assemblers and fails on collection drift."""
    ed_dir = tmp_path / "resources" / "codex"
    ed_dir.mkdir(parents=True)
    smap = {
        "edition": "codex",
        "book_docsrc": "codex",
        "collections": [
            {"path": "", "type": "book", "book_title": "Check Demo", "title": "Check Demo", "excerpt": "Demo."}
        ],
        "folios": {},
    }
    (ed_dir / "structure_map.json").write_text(json.dumps(smap), encoding="utf-8")

    asm_dir = tmp_path / "src" / "demo"
    asm_dir.mkdir(parents=True)
    (asm_dir / "assemble.py").write_text(
        "EDITION_SLUG = 'codex'\n"
        "def assemble_edition(repo_root=None, *, check=False, notes_only=False):\n"
        "    return {'edition': 'codex', 'ok': True, 'audit': {'ok': True}, 'units': [], 'saw_check': check}\n",
        encoding="utf-8",
    )

    # Check before writing: collection file missing -> changed=True -> overall ok=False
    chk_before = assemble_repo(tmp_path, check=True)
    assert chk_before["editions"][0]["saw_check"] is True
    assert chk_before["editions"][0]["collections"][0]["changed"] is True
    assert chk_before["ok"] is False
    assert not (tmp_path / "docsrc" / "codex" / "index.rst").exists()

    # Assemble -> writes container -> subsequent check passes cleanly
    asm = assemble_repo(tmp_path, check=False)
    assert asm["ok"] is True
    assert asm["editions"][0]["saw_check"] is False
    assert (tmp_path / "docsrc" / "codex" / "index.rst").is_file()

    chk_after = assemble_repo(tmp_path, check=True)
    assert chk_after["ok"] is True
    assert chk_after["editions"][0]["collections"][0]["changed"] is False


def test_audit_edition_structure_flags_stub_folio_and_missing_graphic_json(tmp_path: Path) -> None:
    """Stub body folios (heading/rubric/picture only) and unmanifested graphics fail audit."""
    from photon_platform.publish.folio_assemble import audit_edition_structure

    ed = tmp_path / "resources" / "codex"
    fdir = ed / "folios"
    fdir.mkdir(parents=True)
    (ed / "structure_map.json").write_text(
        json.dumps(
            {
                "edition": "codex",
                "folios": {
                    "0001": {"kind": "body", "page": "1"},
                    "0002": {"kind": "body", "page": "2"},
                },
            }
        ),
        encoding="utf-8",
    )
    for fid in ("0001", "0002"):
        (fdir / f"{fid}.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        (fdir / f"{fid}.notes.rst").write_text(f"Notes {fid}\n==========\n", encoding="utf-8")

    # 0001 is a metadata/picture stub (zero prose)
    (fdir / "0001.rst").write_text(
        ":folio: 0001\n:page: 1\n\nFolio 0001\n==========\n\n.. rubric:: § 1\n\n.. picture:: 0001.g1.svg\n   :alt: Fig 1\n",
        encoding="utf-8",
    )
    # 0002 has real prose, plus a cropped raster graphic lacking 0002.json
    (fdir / "0002.rst").write_text(
        ":folio: 0002\n:page: 2\n\nComplete diplomatic text of page two.\n",
        encoding="utf-8",
    )
    (fdir / "0002.g1.png").write_bytes(b"\x89PNG\r\n\x1a\n")

    st = audit_edition_structure(ed)
    assert st["ok"] is False
    assert st["stub_rst"] == ["0001"]
    assert st["missing_graphic_json"] == ["0002"]

