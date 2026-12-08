"""Tests for responsive table wrapping, CSS containment, compact provenance colophon, and content auditor."""

from __future__ import annotations

from pathlib import Path

from docutils import nodes
from photon_platform.publish.book import _wrap_content_tables
from photon_platform.publish.content_audit import audit_content_hygiene
from photon_platform.publish.folio_assemble import FolioRecord, render_provenance_table


def _make_table(cols: int, classes: list[str] | None = None) -> nodes.table:
    tbl = nodes.table()
    if classes:
        tbl["classes"].extend(classes)
    tg = nodes.tgroup(cols=cols)
    tbl += tg
    return tbl


def test_wrap_content_tables_standard_wide_and_skip() -> None:
    doc = nodes.document("", None)
    sec = nodes.section()
    doc += sec

    # Standard 3-col table -> .table-wrap
    t_std = _make_table(3)
    sec += t_std

    # Wide 6-col table -> .table-wrap.table-wrap--wide
    t_wide = _make_table(6)
    sec += t_wide

    # Explicit :class: wide-table on 4-col table -> .table-wrap.table-wrap--wide
    t_opt_wide = _make_table(4, classes=["wide-table"])
    sec += t_opt_wide

    # Utility autosummary table -> NOT wrapped
    t_auto = _make_table(2, classes=["autosummary"])
    sec += t_auto

    # Table inside blockquote (not top-level section) -> wrapped without --wide
    bq = nodes.block_quote()
    t_nested_bq = _make_table(6)
    bq += t_nested_bq
    sec += bq

    _wrap_content_tables(doc)

    # Idempotent second run
    _wrap_content_tables(doc)

    assert "table-wrap" in t_std.parent["classes"]
    assert "table-wrap--wide" not in t_std.parent["classes"]

    assert "table-wrap" in t_wide.parent["classes"]
    assert "table-wrap--wide" in t_wide.parent["classes"]

    assert "table-wrap" in t_opt_wide.parent["classes"]
    assert "table-wrap--wide" in t_opt_wide.parent["classes"]

    assert t_auto.parent is sec

    assert "table-wrap" in t_nested_bq.parent["classes"]
    assert "table-wrap--wide" not in t_nested_bq.parent["classes"]


def test_compiled_styles_css_table_containment_and_spec_list() -> None:
    css_path = (
        Path(__file__).resolve().parents[1]
        / "src"
        / "photon_platform"
        / "publish"
        / "themes"
        / "foundation"
        / "static"
        / "css"
        / "styles.css"
    )
    css = css_path.read_text(encoding="utf-8")

    # Old flush-left !important margin override is gone
    assert "margin: 1.75rem 0 !important;" not in css
    assert "margin: 2rem 0 2.5rem !important;" not in css

    # New responsive container, wide table, spec-list, and provenance colophon exist
    assert ".book-content .table-wrap" in css
    assert ".book-content .table-wrap.table-wrap--wide" in css
    assert ".book-content .spec-list" in css
    assert ".book-content .provenance-colophon" in css
    assert "margin-bottom: 0 !important;" in css


def test_render_provenance_table_emits_compact_colophon(tmp_path: Path) -> None:
    fdir = tmp_path / "resources" / "book" / "folios"
    fdir.mkdir(parents=True)
    png = fdir / "0010.png"
    png.write_bytes(b"\x89PNG\r\n\x1a\n")
    rec = FolioRecord(
        folio_id="0010",
        rst_path=None,
        png_path=png,
        notes_path=None,
        json_path=None,
        page="12",
    )

    out = render_provenance_table(
        [rec],
        repo_root=tmp_path,
        gh_org="geometor",
        gh_repo="demo",
        unit_rel_docsrc="book/ch_01",
    )
    assert ".. list-table::" not in out
    assert ".. container:: provenance-colophon" in out
    assert "Folio ``0010`` (p. 12)" in out
    assert "https://github.com/geometor/demo/tree/main/resources/book/folios" in out
    assert "https://github.com/geometor/demo/tree/main/docsrc/book/ch_01" in out


def test_audit_content_hygiene_detects_all_issue_classes(tmp_path: Path) -> None:
    docs = tmp_path / "docs"
    (docs / "sources").mkdir(parents=True)
    (docs / "book").mkdir(parents=True)

    # 1. Clean page with wrapped data table -> zero issues
    (docs / "studies.html").write_text(
        '<div class="content body book-content" role="main">'
        '<div class="table-wrap"><table class="docutils"><thead><tr><th>Angle</th><th>Chord</th></tr></thead>'
        "<tbody><tr><td>30°</td><td>0;31,25</td></tr></tbody></table></div>"
        "</div>",
        encoding="utf-8",
    )

    # 2. Sources page with unwrapped assembly metrics table + collection + process leak
    (docs / "sources" / "index.html").write_text(
        '<div class="content body book-content" role="main">'
        "<p>Compiled via publish assemble from resources/shelf.json.</p>"
        '<table class="docutils"><caption>Edition Assembly Metrics</caption>'
        "<thead><tr><th>Work</th><th>Year</th><th>Folios</th><th>Units</th><th>Tracks</th><th>Vectors</th><th>Plates</th><th>Bindings</th></tr></thead>"
        '<tbody><tr><td><a href="../book/index.html">Book</a></td><td>1600</td><td>10</td><td>2</td><td>EN</td><td>0</td><td>0</td><td>5</td></tr></tbody></table>'
        '<div class="directory-section"><a href="../book/index.html">Book</a></div>'
        "</div>",
        encoding="utf-8",
    )

    # 3. Notes page with legacy Folio Audit Trail table
    (docs / "book" / "notes.html").write_text(
        '<div class="content body book-content" role="main">'
        "<h2>Folio Audit Trail &amp; Scholarly Provenance</h2>"
        '<div class="table-wrap"><table class="docutils"><thead><tr><th>Folio</th><th>Page</th><th>Signature</th><th>Source Witness &amp; Decision Log (GitHub)</th></tr></thead>'
        "<tbody><tr><td>0001</td><td>1</td><td>—</td><td>Scan</td></tr></tbody></table></div>"
        "</div>",
        encoding="utf-8",
    )

    # 4. Summary page with redundant 1-row Chapter Conspectus
    (docs / "book" / "summary.html").write_text(
        '<div class="content body book-content" role="main">'
        "<h2>Chapter Conspectus</h2>"
        '<div class="table-wrap"><table class="docutils"><thead><tr><th>Treatise &amp; Chapter</th><th>Bekker Span</th><th>Tracks</th></tr></thead>'
        "<tbody><tr><td>APo I.1</td><td>71a</td><td>English · Greek</td></tr></tbody></table></div>"
        "</div>",
        encoding="utf-8",
    )

    # 5. Manual nav index table with >=4 internal links and no collection
    (docs / "book" / "index.html").write_text(
        '<div class="content body book-content" role="main">'
        "<h2>Table of Contents</h2>"
        '<div class="table-wrap"><table class="docutils"><thead><tr><th>Unit</th><th>Link</th></tr></thead>'
        '<tbody>'
        '<tr><td>1</td><td><a href="u1/index.html">U1</a></td></tr>'
        '<tr><td>2</td><td><a href="u2/index.html">U2</a></td></tr>'
        '<tr><td>3</td><td><a href="u3/index.html">U3</a></td></tr>'
        '<tr><td>4</td><td><a href="u4/index.html">U4</a></td></tr>'
        "</tbody></table></div>"
        "</div>",
        encoding="utf-8",
    )

    report = audit_content_hygiene(tmp_path)
    assert not report.ok
    assert len(report.unwrapped_tables) == 1
    assert len(report.tables_duplicating_collection) == 1
    assert len(report.folio_audit_tables) == 1
    assert len(report.redundant_single_row_conspectus) == 1
    assert len(report.manual_index_tables) == 1
    assert len(report.internal_process_leakage) == 1
    assert "publish_cli" in report.internal_process_leakage[0]["signals"]
    assert "shelf_json" in report.internal_process_leakage[0]["signals"]
