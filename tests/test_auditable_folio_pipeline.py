"""Unit tests for the Auditable Folio-to-Codex pipeline upgrades in photon-platform/publish."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

from photon_platform.publish.book import detect_companion_tracks
from photon_platform.publish.book_audit import audit_repo_books
from photon_platform.publish.folio_assemble import (
    assemble_unit_folios,
    audit_edition_structure,
    join_across_folio_boundary,
    parse_folio_rst,
    render_provenance_table,
    should_merge_folio_boundary,
)
from photon_platform.publish.folio_review.scanner import (
    FolioScanner,
    discover_edition_root,
)


def test_book_title_page_auto_detects_summary_and_notes_from_any_sibling() -> None:
    """Book Title Pages (`index` + `title-la` + `summary` + `notes`) expose all 4 tracks from every sibling."""
    env = SimpleNamespace(
        found_docs={
            "strena/index",
            "strena/title-la",
            "strena/summary",
            "strena/notes",
            "strena/sec_01/index",
            "strena/bibliography",
        },
        metadata={
            "strena/index": {"layout": "book", "book_title": "The Six-Cornered Snowflake", "type": "book"},
            "strena/title-la": {"layout": "book", "type": "book_title"},
            "strena/summary": {"layout": "book", "type": "summary"},
            "strena/notes": {"layout": "book", "type": "notes"},
        },
    )

    for page, active_key in (
        ("strena/index", "en"),
        ("strena/title-la", "la"),
        ("strena/summary", "summary"),
        ("strena/notes", "notes"),
    ):
        tracks = detect_companion_tracks(env, page)
        assert [(t["key"], t["label"], t["active"]) for t in tracks] == [
            ("en", "English", active_key == "en"),
            ("la", "Latin", active_key == "la"),
            ("summary", "Summary", active_key == "summary"),
            ("notes", "Notes", active_key == "notes"),
        ]

    # Non-track apparatus siblings must NOT inherit title-page tracks
    assert detect_companion_tracks(env, "strena/bibliography") == []


def test_container_node_auto_detects_overview_and_summary() -> None:
    """Sub-book containers with child subdirectories label `index` as Overview alongside Summary."""
    env = SimpleNamespace(
        found_docs={
            "harmonices/liber_i/index",
            "harmonices/liber_i/summary",
            "harmonices/liber_i/notes",
            "harmonices/liber_i/def_01/index",
        },
        metadata={
            "harmonices/liber_i/index": {"layout": "book", "order": "1"},
            "harmonices/liber_i/summary": {"layout": "book", "type": "summary"},
        },
    )
    tracks = detect_companion_tracks(env, "harmonices/liber_i/summary")
    assert [(t["key"], t["label"], t["active"]) for t in tracks] == [
        ("proposition", "Overview", False),
        ("summary", "Summary", True),
        ("notes", "Notes", False),
    ]


def test_multi_book_resources_discovery_and_structure_map(tmp_path: Path) -> None:
    """`discover_edition_root` preserves multi-book `resources/` roots and `FolioScanner` respects `structure_map.json`."""
    res = tmp_path / "resources"
    for book in ("book_a", "book_b"):
        fdir = res / book / "folios"
        fdir.mkdir(parents=True)
        for fid in ("0001", "0002", "0003"):
            (fdir / f"{fid}.png").write_bytes(b"\x89PNG\r\n\x1a\n")

    # Classify 0001 as boilerplate, 0002 as transcribed body, 0003 as untranscribed body
    (res / "book_a" / "structure_map.json").write_text(
        json.dumps(
            {
                "edition": "book_a",
                "folios": {
                    "0001": {"kind": "archive_boilerplate", "note": "IA stamp"},
                    "0002": {"kind": "body", "page": "1", "section": "01_ch1", "title": "Chapter I"},
                    "0003": {"kind": "body", "page": "2", "section": "01_ch1", "title": "Chapter I"},
                },
            }
        ),
        encoding="utf-8",
    )
    (res / "book_a" / "folios" / "0002.rst").write_text(
        ":folio: 0002\n:page: 1\n:section: 01_ch1\n:title: Chapter I\n\nText.\n",
        encoding="utf-8",
    )
    (res / "book_a" / "folios" / "0002.notes.rst").write_text(
        "Notes\n=====\n\nVerified.\n",
        encoding="utf-8",
    )

    assert discover_edition_root(tmp_path) == res
    assert discover_edition_root(res) == res
    assert discover_edition_root(res / "book_a") == res / "book_a"

    scanner = FolioScanner(root_dir=res)
    assert [v["name"] for v in scanner.volumes] == ["book_a", "book_b"]
    stats = scanner.get_summary_stats()
    assert stats["total_folios"] == 6
    assert stats["content_folios"] == 5
    assert stats["non_content_folios"] == 1
    assert stats["volumes"]["book_a"]["first_folio"] == "0002"
    assert stats["volumes"]["book_a"]["content_folios"] == 2
    assert stats["volumes"]["book_a"]["transcribed_count"] == 1


def test_folio_assemble_heals_hyphens_and_emits_clean_milestones(tmp_path: Path) -> None:
    """`assemble_unit_folios` heals split hyphenations & mid-sentence breaks without slicing words."""
    fdir = tmp_path / "resources" / "strena" / "folios"
    fdir.mkdir(parents=True)
    (fdir / "0025.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    (fdir / "0026.png").write_bytes(b"\x89PNG\r\n\x1a\n")

    (fdir / "0025.rst").write_text(
        ":folio: 0025\n:page: 3\n:signature: A2r\n\n"
        "Caput I\n=======\n\n"
        "Quaeritur enim cur nix cadat sex-\n",
        encoding="utf-8",
    )
    (fdir / "0025.notes.rst").write_text("Notes 0025\n==========\n", encoding="utf-8")
    (fdir / "0026.rst").write_text(
        ":folio: 0026\n:page: 4\n:signature: A2v\n\n"
        "angula forma in coelo.\n\n"
        "Secundus paragraphus incipit hic.\n",
        encoding="utf-8",
    )
    (fdir / "0026.notes.rst").write_text("Notes 0026\n==========\n", encoding="utf-8")

    r1 = parse_folio_rst(fdir / "0025.rst")
    r2 = parse_folio_rst(fdir / "0026.rst")
    assert should_merge_folio_boundary("Quaeritur sex-", "angula.")
    assert join_across_folio_boundary("Quaeritur sex-", "angula.") == "Quaeritur sexangula."

    assembled = assemble_unit_folios(
        [r1, r2],
        edition_slug="strena",
        heading="Section I",
        canonical_id="§ 1",
        order=1,
        anchor="strena-sec-01-la",
    )
    assert "sexangula forma in coelo." in assembled
    assert "sex-\n" not in assembled
    assert ".. folio:: strena:0025\n   :page: p. 3" in assembled
    assert ".. folio:: strena:0026\n   :page: p. 4" in assembled
    assert assembled.index("sexangula forma") < assembled.index(".. folio:: strena:0026")
    assert assembled.index(".. folio:: strena:0026") < assembled.index("Secundus paragraphus")

    prov = render_provenance_table(
        [r1, r2],
        repo_root=tmp_path,
        gh_org="geometor",
        gh_repo="kepler",
        unit_rel_docsrc="strena/sec_01",
    )
    assert "resources/strena/folios/0025.png" in prov
    assert "resources/strena/folios/0025.rst" in prov
    assert "resources/strena/folios/0025.notes.rst" in prov


def test_assemble_three_folio_spanning_paragraph(tmp_path: Path) -> None:
    """A single paragraph spanning 3+ folios heals every boundary before flushing milestones."""
    fdir = tmp_path / "resources" / "book" / "folios"
    fdir.mkdir(parents=True)
    (fdir / "0001.rst").write_text(
        ":folio: 0001\n:page: 1\n\nIncipit sententia nec\n", encoding="utf-8"
    )
    (fdir / "0002.rst").write_text(
        ":folio: 0002\n:page: 2\n\nunquam media pagina de-\n", encoding="utf-8"
    )
    (fdir / "0003.rst").write_text(
        ":folio: 0003\n:page: 3\n\nmonstravit.\n\nSecundus paragraphus.\n", encoding="utf-8"
    )
    recs = [parse_folio_rst(fdir / f"{i:04d}.rst") for i in (1, 2, 3)]
    compiled = assemble_unit_folios(recs, edition_slug="book", heading="Caput I")
    assert "nec unquam media pagina demonstravit." in compiled
    assert compiled.index("demonstravit.") < compiled.index(".. folio:: book:0002")
    assert compiled.index(".. folio:: book:0002") < compiled.index(".. folio:: book:0003")
    assert compiled.index(".. folio:: book:0003") < compiled.index("Secundus paragraphus.")


def test_audit_edition_structure_and_book_audit_checks(tmp_path: Path) -> None:
    """`audit_repo_books` flags split folio words, EN/LA parity drift, iframe embeds, missing summaries, and folio gaps."""
    docsrc = tmp_path / "docsrc" / "treatise"
    unit = docsrc / "ch_01"
    unit.mkdir(parents=True)
    (docsrc / "index.rst").write_text(
        ":layout: book\n:book_title: Treatise\n\nTreatise\n========\n\n.. raw:: html\n\n   <iframe src='x'></iframe>\n",
        encoding="utf-8",
    )
    (unit / "index.rst").write_text(
        ":layout: book\n\nCh 1\n====\n\n.. folio:: treatise:0001\n\nWord bro-\n\n.. folio:: treatise:0002\n\nken.\n",
        encoding="utf-8",
    )
    (unit / "la.rst").write_text(
        ":type: la\n:layout: book\n\nCap 1\n=====\n\n.. folio:: treatise:0001\n\nVerbum.\n",
        encoding="utf-8",
    )

    fdir = tmp_path / "resources" / "treatise" / "folios"
    fdir.mkdir(parents=True)
    (fdir / "0001.png").write_bytes(b"\x89PNG\r\n\x1a\n")

    ed_audit = audit_edition_structure(tmp_path / "resources" / "treatise")
    assert ed_audit["ok"] is False
    assert ed_audit["has_structure_map"] is False
    assert ed_audit["missing_rst"] == ["0001"]

    rep = audit_repo_books(tmp_path)
    assert "treatise/ch_01/index" in rep.split_words_across_folios
    assert "treatise/index" in rep.non_book_embeds_in_tracks
    assert len(rep.track_folio_parity_mismatches) == 1
    assert "treatise" in rep.missing_summaries
    assert "treatise/ch_01" in rep.missing_summaries
    assert len(rep.folio_layer_gaps) == 1


def test_per_book_dashboards_and_book_scoped_neighbors(tmp_path: Path) -> None:
    """Multi-book roots render a Books Hub at `/`, dedicated `/book/<vol>` dashboards, and book-scoped neighbors."""
    from photon_platform.publish.folio_review.app import create_app

    res = tmp_path / "resources"
    for book in ("book_a", "book_b"):
        fdir = res / book / "folios"
        fdir.mkdir(parents=True)
        for fid in ("0001", "0002", "0003"):
            (fdir / f"{fid}.png").write_bytes(b"\x89PNG\r\n\x1a\n")

    (res / "book_a" / "structure_map.json").write_text(
        json.dumps(
            {
                "edition": "book_a",
                "folios": {
                    "0001": {"kind": "blank", "note": "Front flyleaf"},
                    "0002": {"kind": "body", "page": "1", "section": "01_ch1", "title": "Chapter I"},
                    "0003": {"kind": "body", "page": "2", "section": "01_ch1", "title": "Chapter I"},
                },
            }
        ),
        encoding="utf-8",
    )
    (res / "book_a" / "folios" / "0002.rst").write_text(
        ":folio: 0002\n:page: 1\n:section: 01_ch1\n:title: Chapter I\n\nBody.\n",
        encoding="utf-8",
    )
    (res / "book_a" / "folios" / "0002.notes.rst").write_text("Notes\n=====\n", encoding="utf-8")

    app = create_app(root_dir=res)
    client = app.test_client()
    scanner = app.config["SCANNER"]

    # Neighbors stay strictly inside book_a (never jump to book_b!)
    p2, n2 = scanner.get_neighbors("book_a", "0002", content_only=True)
    assert p2 is None
    assert n2 is not None and n2["key"] == "book_a:0003"
    p3, n3 = scanner.get_neighbors("book_a", "0003", content_only=True)
    assert p3 is not None and p3["key"] == "book_a:0002"
    assert n3 is None

    # Related files list surfaces sibling files on disk
    detail = scanner.get_folio_detail("book_a", "0002")
    assert detail is not None
    assert [f["name"] for f in detail["related_files"]] == ["0002.png", "0002.rst", "0002.notes.rst"]

    # `/` renders Books Hub; `/?volume=book_a` redirects to `/book/book_a`
    r_hub = client.get("/")
    assert r_hub.status_code == 200
    assert b"/book/book_a" in r_hub.data and b"/book/book_b" in r_hub.data

    r_redir = client.get("/?volume=book_a")
    assert r_redir.status_code == 302
    assert r_redir.headers["Location"].endswith("/book/book_a")

    r_book = client.get("/book/book_a")
    assert r_book.status_code == 200
    assert b"Show non-content (1)" in r_book.data

    # API filters non-content cleanly when requested
    api_content = client.get("/api/folios?volume=book_a&include_non_content=0").get_json()
    assert [f["folio"] for f in api_content["folios"]] == ["0002", "0003"]
    api_all = client.get("/api/folios?volume=book_a&include_non_content=1").get_json()
    assert [f["folio"] for f in api_all["folios"]] == ["0001", "0002", "0003"]


def test_assemble_separates_blockquote_following_folio_directive(tmp_path: Path) -> None:
    """An indented block quote immediately after ``.. folio::`` gets an empty ``..`` separator."""
    f1 = tmp_path / "0001.rst"
    f2 = tmp_path / "0002.rst"
    f1.write_text(":folio: 0001\n:page: 1\n\nIntroductory sentence continuing to\n", encoding="utf-8")
    f2.write_text(
        ":folio: 0002\n:page: 2\n\nits conclusion:\n\n   Indented equation or verse line.\n",
        encoding="utf-8",
    )
    recs = [parse_folio_rst(f1), parse_folio_rst(f2)]
    out = assemble_unit_folios(
        recs,
        edition_slug="demo",
        heading="Demo",
        canonical_id="I",
        order=1,
        track_type="la",
    )
    assert ".. folio:: demo:0002\n   :page: p. 2\n\n..\n\n   Indented equation or verse line." in out


def test_assemble_repo_single_multi_edition_and_cli(tmp_path: Path) -> None:
    """`assemble_repo` and `publish assemble` CLI handle single-edition and multi-edition assemblers."""
    from click.testing import CliRunner

    from photon_platform.publish.app import cli
    from photon_platform.publish.folio_assemble import assemble_repo

    # 1. Single-edition repo
    single = tmp_path / "single_repo"
    (single / "src" / "demo_pkg").mkdir(parents=True)
    (single / "src" / "demo_pkg" / "assemble.py").write_text(
        "from pathlib import Path\n"
        "EDITION_SLUG = 'vol_one'\n"
        "def assemble_edition(repo_root=None, *, write=True):\n"
        "    return {\n"
        "        'edition': EDITION_SLUG,\n"
        "        'audit': {'ok': True, 'content_folios': 2, 'total_scans': 2, 'total_graphics': 0},\n"
        "        'units': [{'unit_id': 'u1', 'written': write}],\n"
        "    }\n",
        encoding="utf-8",
    )
    res_single = assemble_repo(single, check=True)
    assert res_single["ok"] is True
    assert res_single["mode"] == "check"
    assert res_single["editions"][0]["edition"] == "vol_one"
    assert res_single["editions"][0]["units"][0]["written"] is False

    # 2. Multi-edition repo
    multi = tmp_path / "multi_repo"
    (multi / "src" / "demo_multi").mkdir(parents=True)
    (multi / "src" / "demo_multi" / "assemble.py").write_text(
        "EDITIONS = {'book_a': object(), 'book_b': object()}\n"
        "def assemble_edition(edition_slug, *, repo_root=None, write=True):\n"
        "    return {\n"
        "        'edition': edition_slug,\n"
        "        'audit': {'ok': True, 'content_folios': 3, 'total_scans': 4, 'total_graphics': 1},\n"
        "        'units': [{'unit_id': f'{edition_slug}/u1', 'written': write}],\n"
        "    }\n",
        encoding="utf-8",
    )
    res_all = assemble_repo(multi, check=False)
    assert res_all["ok"] is True
    assert [e["edition"] for e in res_all["editions"]] == ["book_a", "book_b"]
    assert res_all["editions"][0]["units"][0]["written"] is True

    res_one = assemble_repo(multi, edition="book_b", check=True)
    assert res_one["ok"] is True
    assert [e["edition"] for e in res_one["editions"]] == ["book_b"]

    res_bad = assemble_repo(multi, edition="missing", check=True)
    assert res_bad["ok"] is False
    assert "Unknown edition" in res_bad["error"]

    # 3. Click CLI end-to-end
    runner = CliRunner()
    cli_res = runner.invoke(cli, ["assemble", "--repo", str(multi), "--check", "--json"])
    assert cli_res.exit_code == 0, cli_res.output
    parsed = json.loads(cli_res.output)
    assert parsed["ok"] is True
    assert len(parsed["editions"]) == 2
