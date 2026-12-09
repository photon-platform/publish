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
    assert ":folio: strena:0025" in assembled
    assert ":folios: strena:0025, strena:0026" in assembled
    assert ".. folio::" not in assembled
    assert "sexangula forma in coelo." in assembled
    assert "sex-\n" not in assembled
    assert "Secundus paragraphus incipit hic." in assembled

    # Legacy inline-milestone mode remains opt-in
    assembled_inline = assemble_unit_folios(
        [r1, r2],
        edition_slug="strena",
        heading="Section I",
        canonical_id="§ 1",
        order=1,
        anchor="strena-sec-01-la",
        emit_inline_folios=True,
    )
    assert ".. folio:: strena:0025\n   :page: p. 3" in assembled_inline
    assert ".. folio:: strena:0026\n   :page: p. 4" in assembled_inline
    assert assembled_inline.index("sexangula forma") < assembled_inline.index(".. folio:: strena:0026")
    assert assembled_inline.index(".. folio:: strena:0026") < assembled_inline.index("Secundus paragraphus")

    prov = render_provenance_table(
        [r1, r2],
        repo_root=tmp_path,
        gh_org="geometor",
        gh_repo="kepler",
        unit_rel_docsrc="strena/sec_01",
    )
    assert ".. list-table::" not in prov
    assert ".. container:: provenance-colophon" in prov
    assert "Folios ``0025``–``0026`` (pp. 3–4)" in prov
    assert "https://github.com/geometor/kepler/tree/main/resources/strena/folios" in prov
    assert "https://github.com/geometor/kepler/tree/main/docsrc/strena/sec_01" in prov


def test_assemble_three_folio_spanning_paragraph(tmp_path: Path) -> None:
    """A single paragraph spanning 3+ folios heals every boundary into unbroken prose with :folios: frontmatter."""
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
    assert ":folio: book:0001" in compiled
    assert ":folios: book:0001, book:0002, book:0003" in compiled
    assert ".. folio::" not in compiled
    assert "nec unquam media pagina demonstravit." in compiled
    assert "Secundus paragraphus." in compiled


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
        emit_inline_folios=True,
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


def test_inverted_art_plates_superseded_diagram_stripping_and_portrait_matte(tmp_path: Path) -> None:
    """`sync_unit_graphics` inverts curated artworks, mattes portraits, and prunes superseded diagram PNGs."""
    from photon_platform.publish.folio_assemble import (
        invert_archival_plate,
        matte_dark_portrait,
        strip_superseded_png_pictures,
        sync_unit_graphics,
    )
    from PIL import Image

    fdir = tmp_path / "resources" / "ed" / "folios"
    fdir.mkdir(parents=True)
    unit_dir = tmp_path / "docsrc" / "ed" / "sec_01"
    unit_dir.mkdir(parents=True)

    # Create white-paper + black-ink line-art PNGs
    def make_line_art(path: Path) -> None:
        img = Image.new("L", (40, 40), color=235)
        for x in range(10, 30):
            img.putpixel((x, 20), 15)
        img.save(path)

    # Create dark oval portrait with white outer corners
    def make_portrait(path: Path) -> None:
        img = Image.new("L", (40, 40), color=245)
        for y in range(6, 34):
            for x in range(6, 34):
                if (x - 20) ** 2 + (y - 20) ** 2 <= 13**2:
                    img.putpixel((x, y), 30 if (x - 20) ** 2 + (y - 20) ** 2 > 5**2 else 170)
        img.save(path)

    make_line_art(fdir / "0001.g1.png")  # routine geometric diagram (has SVG)
    (fdir / "0001.g1.svg").write_text("<svg/>", encoding="utf-8")
    make_line_art(fdir / "0001.g2.png")  # curated copperplate artwork
    (fdir / "0001.g2.svg").write_text("<svg/>", encoding="utf-8")
    make_portrait(fdir / "0001.g3.png")  # tonal portrait (non-inverted, corner-matted)

    (fdir / "0001.json").write_text(
        json.dumps(
            {
                "folio": "0001",
                "graphics": [
                    {"id": "g1", "file": "0001.g1.png", "svg_file": "0001.g1.svg", "type": "diagram"},
                    {"id": "g2", "file": "0001.g2.png", "svg_file": "0001.g2.svg", "type": "plate"},
                    {"id": "g3", "file": "0001.g3.png", "svg_file": "", "type": "portrait"},
                ],
            }
        ),
        encoding="utf-8",
    )
    (fdir / "0001.rst").write_text(
        ":folio: 0001\n:page: 1\n\n"
        ".. picture:: 0001.g1.png\n   :alt: Old bitmap\n\n"
        ".. picture:: 0001.g1.svg\n   :alt: Vector diagram\n\n"
        ".. picture:: 0001.g2.png\n   :alt: Copperplate\n\n"
        ".. picture:: 0001.g3.png\n   :alt: Portrait\n\n"
        "Body text.\n",
        encoding="utf-8",
    )
    # Seed a stale superseded diagram PNG in unit_dir to confirm pruning
    (unit_dir / "0001.g1.png").write_bytes(b"stale")

    rec = parse_folio_rst(fdir / "0001.rst")
    assert [g.publish_png for g in rec.graphics] == [False, True, True]
    assert [g.invert_png for g in rec.graphics] == [True, True, False]

    # Assembly strips superseded 0001.g1.png picture while keeping g1.svg, g2.png, g3.png
    compiled = assemble_unit_folios([rec], edition_slug="ed", heading="Sec 1")
    assert "0001.g1.png" not in compiled
    assert ".. picture:: 0001.g1.svg" in compiled
    assert ".. picture:: 0001.g2.png" in compiled
    assert ".. picture:: 0001.g3.png" in compiled

    en_cleaned = strip_superseded_png_pictures(
        "Title\n=====\n\n.. picture:: 0001.g1.png\n   :alt: Old\n\n.. picture:: 0001.g1.svg\n   :alt: Vec\n",
        [rec],
    )
    assert "0001.g1.png" not in en_cleaned
    assert ".. picture:: 0001.g1.svg" in en_cleaned

    synced = sync_unit_graphics([rec], unit_dir)
    assert not (unit_dir / "0001.g1.png").exists()
    assert "0001.g1.png" in synced["pruned_png"]
    assert (unit_dir / "0001.g1.svg").is_file()
    assert "0001.g2.png" in synced["inverted_png"]

    # Verify g2.png is now white-on-black (corner=0, ink line=255) and idempotent on re-inversion
    with Image.open(unit_dir / "0001.g2.png") as inv_im:
        assert inv_im.getpixel((0, 0)) == 0
        assert inv_im.getpixel((20, 20)) >= 240
    assert invert_archival_plate(unit_dir / "0001.g2.png", tmp_path / "reinv.png") is False

    # Verify g3.png preserved natural portrait center and turned outer corners transparent
    with Image.open(unit_dir / "0001.g3.png") as p_im:
        assert p_im.mode == "RGBA"
        assert p_im.getpixel((0, 0))[3] == 0
        assert p_im.getpixel((20, 20))[3] == 255
        assert p_im.getpixel((20, 20))[0] >= 150
    assert matte_dark_portrait(fdir / "0001.g3.png", tmp_path / "p2.png") is True


def test_list_structure_map_guard_and_disjoint_multiwitness_parity(tmp_path: Path) -> None:
    """Legacy list-shaped structure_map.json does not crash, and distinct EN/orig witness editions skip parity errors."""
    res_ed = tmp_path / "resources" / "legacy_ed"
    fdir = res_ed / "folios"
    fdir.mkdir(parents=True)
    (fdir / "0001.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    (res_ed / "structure_map.json").write_text(
        json.dumps({"work": "Legacy", "folios": [{"id": "0001"}]}),
        encoding="utf-8",
    )
    st = audit_edition_structure(res_ed)
    assert st["has_structure_map"] is False
    assert st["ok"] is False
    assert st["unmapped_scans"] == ["0001"]

    unit = tmp_path / "docsrc" / "treatise" / "ch_01"
    unit.mkdir(parents=True)
    (tmp_path / "docsrc" / "treatise" / "index.rst").write_text(
        ":layout: book\n:book_title: Multi\n\nMulti\n=====\n", encoding="utf-8"
    )
    (tmp_path / "docsrc" / "treatise" / "summary.rst").write_text(":layout: book\n\nSum\n===\n", encoding="utf-8")
    (unit / "index.rst").write_text(
        ":layout: book\n\nCh 1\n====\n\n.. folio:: dooge_1926:0197\n\nEnglish.\n", encoding="utf-8"
    )
    (unit / "el.rst").write_text(
        ":type: el\n:layout: book\n\nΚεφ 1\n=====\n\n.. folio:: hoche_1866:0019\n\nGreek.\n", encoding="utf-8"
    )
    (unit / "summary.rst").write_text(":layout: book\n\nSum\n===\n", encoding="utf-8")

    rep = audit_repo_books(tmp_path)
    assert rep.track_folio_parity_mismatches == []


def test_footer_folio_links_migration_and_auditing(tmp_path: Path) -> None:
    """Inline folios migrate cleanly to `:folios:` with hyphen healing, render in footer nav, and pass audits."""
    from docutils import nodes
    from photon_platform.publish.book import resolve_book_context
    from photon_platform.publish.directives.elements import folio_node
    from photon_platform.publish.folio_assemble import (
        migrate_inline_folios_to_frontmatter,
    )
    from photon_platform.publish.folio_links import audit_repo_folio_links

    # 1. Migration removes inline .. folio:: directives, heals split hyphenations & paragraphs, records :folios:
    legacy_rst = (
        ":layout: book\n"
        ":folio: 0001\n\n"
        "Chapter I\n"
        "=========\n\n"
        ".. folio:: 0001\n"
        "   :page: 1\n\n"
        "A sentence with a hyphen-\n\n"
        ".. folio:: 0002\n"
        "   :page: 2\n\n"
        "ated word and mid-sentence\n\n"
        ".. folio:: 0003\n"
        "   :page: 3\n\n"
        "continuation.\n\n"
        "..\n\n"
        "   Indented quotation block.\n"
    )
    migrated = migrate_inline_folios_to_frontmatter(legacy_rst)
    assert ":folio: 0001" in migrated
    assert ":folios: 0001, 0002, 0003" in migrated
    assert ".. folio::" not in migrated
    assert "A sentence with a hyphenated word and mid-sentence continuation." in migrated
    assert "   Indented quotation block." in migrated

    # 2. Build tiny mock repo with scans, structure_map.json, and :folios: frontmatter
    res_dir = tmp_path / "resources" / "treatise"
    fdir = res_dir / "folios"
    fdir.mkdir(parents=True)
    for fid in ("0001", "0002", "0003"):
        (fdir / f"{fid}.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    (res_dir / "structure_map.json").write_text(
        json.dumps(
            {
                "edition": "treatise",
                "folios": {
                    "0001": {"kind": "body", "page": "1"},
                    "0002": {"kind": "body", "page": "2"},
                    "0003": {"kind": "body", "page": "3"},
                },
            }
        ),
        encoding="utf-8",
    )

    unit = tmp_path / "docsrc" / "treatise" / "ch_01"
    unit.mkdir(parents=True)
    (tmp_path / "docsrc" / "treatise" / "index.rst").write_text(
        ":layout: book\n:book_title: Treatise\n\nTreatise\n========\n",
        encoding="utf-8",
    )
    (tmp_path / "docsrc" / "treatise" / "summary.rst").write_text(":layout: book\n\nSum\n===\n", encoding="utf-8")
    (unit / "index.rst").write_text(migrated, encoding="utf-8")
    (unit / "la.rst").write_text(
        ":type: la\n:layout: book\n:folio: 0001\n:folios: 0001, 0002, 0003\n\nCaput I\n=======\n\nTextus.\n",
        encoding="utf-8",
    )
    (unit / "summary.rst").write_text(":layout: book\n\nSum\n===\n", encoding="utf-8")

    # 3. `resolve_book_context` populates `book_folios` (all 3 resolved URLs + structure_map page tooltips)
    env = SimpleNamespace(
        srcdir=str(tmp_path / "docsrc"),
        config=SimpleNamespace(
            master_doc="index",
            org="geometor",
            repo="demo",
            folio_base_url="",
            html_context={"github_user": "geometor", "github_repo": "demo", "github_version": "main"},
        ),
        found_docs={"index", "treatise/index", "treatise/ch_01/index", "treatise/ch_01/la", "treatise/ch_01/summary"},
        metadata={
            "treatise/index": {"layout": "book", "book_title": "Treatise"},
            "treatise/ch_01/index": {"layout": "book", "folio": "0001", "folios": "0001, 0002, 0003"},
            "treatise/ch_01/summary": {"layout": "book"},
        },
        titles={"treatise/index": nodes.title(text="Treatise"), "treatise/ch_01/index": nodes.title(text="Ch I")},
    )
    ctx = resolve_book_context(env, "treatise/ch_01/index")
    assert [bf["label"] for bf in ctx["book_folios"]] == ["0001", "0002", "0003"]
    assert all(bf["url"].endswith(f"/{bf['label']}.png") for bf in ctx["book_folios"])
    assert "p. 2" in ctx["book_folios"][1]["title"]

    # Companion summary track inherits unit's `:folios:` cleanly
    ctx_sum = resolve_book_context(env, "treatise/ch_01/summary")
    assert [bf["label"] for bf in ctx_sum["book_folios"]] == ["0001", "0002", "0003"]

    # Legacy doctree folio_nodes are moved to footer (in_footer=True) and collected cleanly
    dt = nodes.document("", nodes.title(text="Legacy"))
    fn1 = folio_node()
    fn1["folio_id"] = "0001"
    fn1["page"] = "1"
    fn2 = folio_node()
    fn2["folio_id"] = "0002"
    fn2["page"] = "2"
    dt += fn1
    dt += fn2
    env.metadata["treatise/ch_01/legacy"] = {"layout": "book"}
    ctx_leg = resolve_book_context(env, "treatise/ch_01/legacy", doctree=dt)
    assert fn1.get("in_footer") is True and fn2.get("in_footer") is True
    assert [bf["label"] for bf in ctx_leg["book_folios"]] == ["0001", "0002"]

    # 4. `audit_repo_folio_links` resolves all :folios: entries (0 directives, 6 badges = 3 EN + 3 LA)
    fl_rep = audit_repo_folio_links(tmp_path)
    assert fl_rep.directives_total == 0
    assert fl_rep.badges_total == 6
    assert fl_rep.badges_resolved == 6
    assert fl_rep.unresolved_badges == []

    # 5. `audit_repo_books` checks EN/LA parity via `:folios:` with zero mismatches
    book_rep = audit_repo_books(tmp_path)
    assert book_rep.track_folio_parity_mismatches == []
    assert book_rep.split_words_across_folios == []

    # And catches parity drift when LA omits a folio from `:folios:`
    (unit / "la.rst").write_text(
        ":type: la\n:layout: book\n:folio: 0001\n:folios: 0001, 0002\n\nCaput I\n=======\n\nTextus.\n",
        encoding="utf-8",
    )
    book_rep_drift = audit_repo_books(tmp_path)
    assert len(book_rep_drift.track_folio_parity_mismatches) == 1
    assert book_rep_drift.track_folio_parity_mismatches[0]["en_folios"] == ["0001", "0002", "0003"]
    assert book_rep_drift.track_folio_parity_mismatches[0]["orig_folios"] == ["0001", "0002"]


def test_emit_repo_stats_rst_root_and_per_book_includes(tmp_path: Path) -> None:
    """`emit_repo_stats_rst` generates deterministic root and per-book `_stats.rst.inc` tables."""
    from photon_platform.publish.folio_assemble import (
        collect_repo_stats,
        emit_repo_stats_rst,
    )

    # Multi-book repo with nested container (book_a), single-unit letter (letter_b), and per-book sources folders
    docsrc = tmp_path / "docsrc"
    res = tmp_path / "resources"

    # book_a: 2 leaf units inside part_1 container, 3 folios in structure_map, 1 SVG, 1 plate, 2 bindings
    part1 = docsrc / "book_a" / "part_1"
    for idx_i, u in enumerate(("unit_1", "unit_2"), start=1):
        (part1 / u).mkdir(parents=True)
        (part1 / u / "index.rst").write_text(
            f":layout: book\n:order: {idx_i}\n:canonical_id: Prop. {idx_i}\n\nUnit\n====\n\nPoint :g:`A` and :eq:`e1`.\n",
            encoding="utf-8",
        )
        (part1 / u / "la.rst").write_text(":type: la\n:layout: book\n\nCaput\n=====\n\nTextus.\n", encoding="utf-8")
        (part1 / u / "summary.rst").write_text(":layout: book\n\nSum\n===\n", encoding="utf-8")
        (part1 / u / "notes.rst").write_text(":layout: book\n\nNotes\n=====\n", encoding="utf-8")
    (part1 / "index.rst").write_text(":layout: book\n\nPart I\n======\n", encoding="utf-8")
    (docsrc / "book_a" / "index.rst").write_text(
        ":layout: book\n:book_title: Treatise Alpha\n:year: 1596\n\nTreatise Alpha\n==============\n",
        encoding="utf-8",
    )
    (part1 / "unit_1" / "0001.g1.svg").write_text("<svg/>", encoding="utf-8")
    (part1 / "unit_1" / "0002.g1.png").write_bytes(b"\x89PNG\r\n\x1a\n")

    (res / "book_a").mkdir(parents=True)
    (res / "book_a" / "structure_map.json").write_text(
        json.dumps(
            {
                "edition": "book_a",
                "folios": {
                    "0001": {"kind": "frontmatter"},
                    "0002": {"kind": "body"},
                    "0003": {"kind": "blank"},
                },
            }
        ),
        encoding="utf-8",
    )

    # letter_b: single-unit work without child directories
    (docsrc / "letter_b").mkdir(parents=True)
    (docsrc / "letter_b" / "index.rst").write_text(
        ":layout: book\n:year: 1597\n\nLetter Beta\n===========\n\nSegment :g:`OA`.\n",
        encoding="utf-8",
    )
    (docsrc / "letter_b" / "la.rst").write_text(":type: la\n:layout: book\n\nEpistola\n========\n", encoding="utf-8")

    # Apparatus: sources (with book_a subfolder + 2 witness records) & bibliography (1 record)
    (docsrc / "sources" / "book_a").mkdir(parents=True)
    (docsrc / "sources" / "index.rst").write_text("Sources\n=======\n", encoding="utf-8")
    (docsrc / "sources" / "book_a" / "index.rst").write_text("Alpha Sources\n=============\n", encoding="utf-8")
    (docsrc / "sources" / "book_a" / "w1.rst").write_text("Witness 1\n=========\n", encoding="utf-8")
    (docsrc / "sources" / "book_a" / "w2.rst").write_text("Witness 2\n=========\n", encoding="utf-8")
    (docsrc / "bibliography").mkdir(parents=True)
    (docsrc / "bibliography" / "index.rst").write_text("Bib\n===\n", encoding="utf-8")
    (docsrc / "bibliography" / "euclid.rst").write_text("Euclid\n======\n", encoding="utf-8")

    stats = collect_repo_stats(tmp_path)
    assert [b["slug"] for b in stats["books"]] == ["book_a", "letter_b"]
    ba, lb = stats["books"]
    assert ba["units"] == 2  # excludes part_1 container
    assert ba["folios"] == 3
    assert ba["tracks"] == ["EN", "LA", "Summary", "Notes"]
    assert ba["svgs"] == 1
    assert ba["plates"] == 1
    assert ba["bindings"] == 4
    assert lb["title"] == "Letter Beta"
    assert lb["units"] == 1
    assert lb["tracks"] == ["EN", "LA"]
    assert stats["apparatus"]["sources"] == 2
    assert stats["apparatus"]["bibliography"] == 1

    emitted = emit_repo_stats_rst(tmp_path, write=True)
    assert emitted["changed"] is True
    assert emitted["paths"] == [
        "docsrc/sources/_stats.rst.inc",
        "docsrc/sources/book_a/_stats.rst.inc",
    ]

    root_inc = (docsrc / "sources" / "_stats.rst.inc").read_text(encoding="utf-8")
    assert ":doc:`Treatise Alpha </book_a/index>`" in root_inc
    assert ":doc:`Letter Beta </letter_b/index>`" in root_inc
    assert "**Total**" in root_inc
    assert ":doc:`Sources </sources/index>` (2)" in root_inc

    book_inc = (docsrc / "sources" / "book_a" / "_stats.rst.inc").read_text(encoding="utf-8")
    assert ".. list-table:: Assembly Metrics" in book_inc
    assert "EN · LA · Summary · Notes" in book_inc
    assert "**Folio Breakdown:** 1 body · 1 frontmatter · 1 blank/archive" in book_inc
    assert "**Canonical IDs:** ``Prop. 1`` … ``Prop. 2`` (2 units)" in book_inc

    # Second run is idempotent (changed=False)
    emitted2 = emit_repo_stats_rst(tmp_path, write=True)
    assert emitted2["changed"] is False


def test_assemble_unit_folios_emits_subtitle_and_strips_duplicate_leads(tmp_path: Path) -> None:
    """assemble_unit_folios emits :subtitle: and pops duplicate bold/italic title/subtitle leads."""
    from photon_platform.publish.folio_assemble import FolioRecord, assemble_unit_folios

    f_path = tmp_path / "0010.rst"
    f_path.write_text("dummy", encoding="utf-8")
    rec = FolioRecord(
        folio_id="0010",
        rst_path=f_path,
        png_path=None,
        notes_path=None,
        json_path=None,
        page="10",
        body_blocks=[
            "Caput I\n=======",
            "**CAPUT I.**",
            "*De causis consonantiarum.*",
            "Actual opening sentence of the chapter.",
        ],
    )
    out = assemble_unit_folios(
        [rec],
        edition_slug="harmonices_mundi",
        heading="Caput I",
        subtitle="De causis consonantiarum",
        canonical_id="I",
        order=1,
        skip_leading_headings=True,
    )
    assert ":subtitle: De causis consonantiarum\n" in out
    assert "**CAPUT I.**" not in out
    assert "*De causis consonantiarum.*" not in out
    assert "Actual opening sentence of the chapter." in out
