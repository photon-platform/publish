"""Tests for incremental navigation invalidation, mtime-gated autoapi, and publish MCP server."""

from __future__ import annotations

import io
from pathlib import Path
from types import SimpleNamespace

from photon_platform.publish import __version__
from photon_platform.publish.directives.collection import (
    _scan_root_navigation_items,
    check_root_navigation_outdated,
    inject_root_navigation,
)
from photon_platform.publish.mcp_server import (
    handle_rpc_request,
    read_rpc_message,
    write_rpc_message,
)
from photon_platform.publish.publish import _should_regenerate_autoapi


def test_incremental_root_navigation_invalidation(tmp_path: Path) -> None:
    docsrc = tmp_path / "docsrc"
    docsrc.mkdir()
    (docsrc / "index.rst").write_text("Home\n====\n", encoding="utf-8")
    mission = docsrc / "mission.rst"
    mission.write_text(":navigation: header\n:order: 10\n\nMission\n=======\n", encoding="utf-8")

    env = SimpleNamespace(srcdir=str(docsrc), found_docs={"index", "mission"})
    app = SimpleNamespace(
        builder=SimpleNamespace(name="html"),
        config=SimpleNamespace(master_doc="index"),
        env=env,
    )

    src = ["Home\n====\n"]
    inject_root_navigation(app, "index", src)
    assert "mission" in src[0]

    # Unchanged nav -> master_doc is NOT outdated
    assert check_root_navigation_outdated(app, env, set(), set(), set()) == []

    # Remove mission.rst and add about.rst -> master_doc IS marked outdated
    mission.unlink()
    (docsrc / "about.rst").write_text(
        ":navigation: header\n:order: 10\n:nav_title: About\n\nAbout\n=====\n",
        encoding="utf-8",
    )
    assert check_root_navigation_outdated(app, env, {"about"}, set(), {"mission"}) == ["index"]
    hdr, _ = _scan_root_navigation_items(str(docsrc), "index")
    assert [d["docname"] for d in hdr] == ["about"]


def test_autoapi_mtime_gate(tmp_path: Path) -> None:
    src_pkg = tmp_path / "src" / "pkg"
    src_pkg.mkdir(parents=True)
    py_file = src_pkg / "mod.py"
    py_file.write_text("x = 1\n", encoding="utf-8")

    api_dir = tmp_path / "docsrc" / "modules" / "api"
    assert _should_regenerate_autoapi(str(tmp_path), str(api_dir), clean=False) is True

    api_dir.mkdir(parents=True)
    rst_file = api_dir / "index.rst"
    rst_file.write_text("API\n===\n", encoding="utf-8")

    # API rst newer than or equal to py_file -> skip regeneration
    import os

    os.utime(py_file, (1000.0, 1000.0))
    os.utime(rst_file, (2000.0, 2000.0))
    assert _should_regenerate_autoapi(str(tmp_path), str(api_dir), clean=False) is False
    assert _should_regenerate_autoapi(str(tmp_path), str(api_dir), clean=True) is True

    # Touch py_file newer -> regenerate
    os.utime(py_file, (3000.0, 3000.0))
    assert _should_regenerate_autoapi(str(tmp_path), str(api_dir), clean=False) is True


def test_mcp_rpc_protocol_and_tools_list() -> None:
    init = handle_rpc_request({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    assert init is not None
    assert init["result"]["serverInfo"] == {"name": "photon-publish", "version": __version__}

    tlist = handle_rpc_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    assert tlist is not None
    names = {t["name"] for t in tlist["result"]["tools"]}
    assert {
        "publish_build",
        "publish_build_batch",
        "publish_clean",
        "publish_epub",
        "publish_folio_links",
        "publish_audit_book",
        "publish_assemble",
    }.issubset(names)

    # Verify Content-Length framing round-trip
    buf = io.BytesIO()
    write_rpc_message(buf, init, mode="framed")
    buf.seek(0)
    decoded, mode = read_rpc_message(buf)
    assert mode == "framed"
    assert decoded == init


def test_elements_reload_no_recursion_and_clean_headings() -> None:
    """Reloading directives.elements repeatedly must never wrap _fixed_* recursively."""
    import importlib

    from docutils.core import publish_parts

    from photon_platform.publish.directives import elements

    elements.install_fixed_section_levels()
    for _ in range(3):
        importlib.reload(elements)
        elements.install_fixed_section_levels()

    rst = "Chapter Title\n=============\n\nSection Heading\n---------------\n\nBody text.\n"
    parts = publish_parts(rst, writer="html5")
    body = parts["html_body"]
    assert "Chapter Title" in body
    assert "Section Heading" in body


def test_mcp_publish_build_clean_twice_after_module_reload(tmp_path: Path) -> None:
    """Repeated warm MCP builds after reloading elements.py emit 0 RecursionErrors and 0 add_node warnings."""
    import importlib

    from photon_platform.publish import mcp_server
    from photon_platform.publish.directives import elements

    docsrc = tmp_path / "docsrc"
    docsrc.mkdir()
    (docsrc / "conf.py").write_text(
        'project = "MCP Test"\n'
        'html_theme = "alabaster"\n'
        'extensions = [\n'
        '    "photon_platform.publish.directives.elements",\n'
        '    "photon_platform.publish.directives.collection",\n'
        '    "photon_platform.publish.directives.card",\n'
        '    "photon_platform.publish.roles.geometry",\n'
        '    "photon_platform.publish.book",\n'
        '    "photon_platform.publish.cards",\n'
        ']\n',
        encoding="utf-8",
    )
    (docsrc / "index.rst").write_text(
        "Home Title\n==========\n\nSubsection\n----------\n\nHello MCP.\n",
        encoding="utf-8",
    )

    res1 = mcp_server.publish_build(repo=str(tmp_path), clean=True, jobs=1)
    assert res1["ok"] is True
    assert res1["warnings_count"] == 0, res1["warnings"]

    # Simulate hot-reload of directives.elements in a warm MCP server
    importlib.reload(elements)

    res2 = mcp_server.publish_build(repo=str(tmp_path), clean=True, jobs=1)
    assert res2["ok"] is True
    assert res2["warnings_count"] == 0, res2["warnings"]


def test_mcp_publish_audit_book_and_assemble_rpc(tmp_path: Path) -> None:
    """MCP tools publish_audit_book and publish_assemble return structured JSON summaries."""
    import json

    book_dir = tmp_path / "docsrc" / "treatise"
    unit_dir = book_dir / "sec_01"
    unit_dir.mkdir(parents=True)
    (book_dir / "index.rst").write_text(
        ":layout: book\n:book_title: Demo Book\n\nDemo Book\n=========\n",
        encoding="utf-8",
    )
    (book_dir / "summary.rst").write_text(":layout: book\n:type: summary\n\nSummary\n=======\n", encoding="utf-8")
    (unit_dir / "index.rst").write_text(
        ":layout: book\n\nSec 1\n=====\n\n.. folio:: treatise:0001\n\nText.\n",
        encoding="utf-8",
    )
    (unit_dir / "summary.rst").write_text(":layout: book\n:type: summary\n\nSummary\n=======\n", encoding="utf-8")

    fdir = tmp_path / "resources" / "treatise" / "folios"
    fdir.mkdir(parents=True)
    (fdir / "0001.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    (fdir / "0001.rst").write_text(":folio: 0001\n:page: 1\n\nText.\n", encoding="utf-8")
    (fdir / "0001.notes.rst").write_text("Notes\n=====\n", encoding="utf-8")
    (tmp_path / "resources" / "treatise" / "structure_map.json").write_text(
        json.dumps({"edition": "treatise", "folios": {"0001": {"kind": "body", "page": "1"}}}),
        encoding="utf-8",
    )

    resp_audit = handle_rpc_request(
        {
            "jsonrpc": "2.0",
            "id": 10,
            "method": "tools/call",
            "params": {
                "name": "publish_audit_book",
                "arguments": {"repo": str(tmp_path), "strict": True},
            },
        }
    )
    assert resp_audit is not None
    assert resp_audit["result"]["isError"] is False
    audit_payload = json.loads(resp_audit["result"]["content"][0]["text"])
    assert audit_payload["ok"] is True
    assert audit_payload["issue_count"] == 0
    assert audit_payload["advisory_count"] == 0

    resp_asm = handle_rpc_request(
        {
            "jsonrpc": "2.0",
            "id": 11,
            "method": "tools/call",
            "params": {
                "name": "publish_assemble",
                "arguments": {"repo": str(tmp_path), "check": True},
            },
        }
    )
    assert resp_asm is not None
    assert resp_asm["result"]["isError"] is False
    asm_payload = json.loads(resp_asm["result"]["content"][0]["text"])
    assert asm_payload["ok"] is True
    assert asm_payload["mode"] == "audit_only"
    assert asm_payload["editions"][0]["edition"] == "treatise"
    assert asm_payload["editions"][0]["audit"]["ok"] is True
