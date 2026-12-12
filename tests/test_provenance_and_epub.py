"""Tests for source commit/tag provenance stamping, clean-tree guard, and EPUB OPF/colophon."""

from __future__ import annotations

import subprocess
import zipfile
from pathlib import Path

import pytest
from click.testing import CliRunner
from photon_platform.publish.app import cli
from photon_platform.publish.epub_postprocess import check_epub
from photon_platform.publish.provenance import get_repo_source_provenance
from photon_platform.publish.publish import build_epub


def _init_git_repo(root: Path) -> str:
    (root / "src" / "geometor" / "demo_codex").mkdir(parents=True, exist_ok=True)
    (root / "src" / "geometor" / "demo_codex" / "__init__.py").write_text(
        '"""Demo codex package."""\n__version__ = "0.1.0"\n',
        encoding="utf-8",
    )
    docsrc = root / "docsrc"
    (docsrc / "_static").mkdir(parents=True, exist_ok=True)
    (docsrc / "conf.py").write_text(
        'project = "Demo Codex"\nextensions = []\nmaster_doc = "index"\n',
        encoding="utf-8",
    )
    book_dir = docsrc / "codex_book"
    book_dir.mkdir(parents=True, exist_ok=True)
    (book_dir / "index.rst").write_text(
        ":layout: book\n:book_title: Demo Codex\n:author: Euclid\n\nDemo Codex\n==========\n",
        encoding="utf-8",
    )

    subprocess.run(["git", "-C", str(root), "init"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(root), "config", "user.email", "test@geometor.org"], check=True)
    subprocess.run(["git", "-C", str(root), "config", "user.name", "Tester"], check=True)
    subprocess.run(["git", "-C", str(root), "add", "."], check=True)
    subprocess.run(["git", "-C", str(root), "commit", "-m", "init"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(root), "tag", "v0.1.0"], check=True)
    sha = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "--short", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    return sha


def test_provenance_detects_clean_tagged_repo_and_alerts_on_dirty(tmp_path: Path) -> None:
    """Dirty git repos raise RuntimeError unless force=True; clean repos report tag & SHA."""
    sha = _init_git_repo(tmp_path)

    clean = get_repo_source_provenance(tmp_path)
    assert clean["package_name"] == "geometor.demo_codex"
    assert clean["source_version"] == "0.1.0"
    assert clean["git_sha"] == sha
    assert clean["git_tag"] == "v0.1.0"
    assert clean["dirty"] is False
    assert clean["source_label"] == f"geometor.demo_codex v0.1.0 ({sha})"
    assert clean["toolchain_label"].startswith("photon_platform.publish v")

    # Dirty change triggers rollup alert
    (tmp_path / "docsrc" / "codex_book" / "index.rst").write_text(
        ":layout: book\n:book_title: Demo Codex\n:author: Euclid\n\nDemo Codex Edited\n=================\n",
        encoding="utf-8",
    )
    with pytest.raises(RuntimeError, match="uncommitted change"):
        get_repo_source_provenance(tmp_path)

    forced = get_repo_source_provenance(tmp_path, force=True)
    assert forced["dirty"] is True
    assert forced["source_label"] == f"geometor.demo_codex v0.1.0 ({sha}-dirty)"


def test_build_epub_stamps_opf_and_colophon_and_cli_blocks_dirty(tmp_path: Path) -> None:
    """Clean tagged build stamps EPUB OPF + index.xhtml; dirty CLI build alerts cleanly."""
    sha = _init_git_repo(tmp_path)
    out_epub = tmp_path / "out" / "codex_book.epub"

    built = build_epub(
        book="codex_book",
        output=str(out_epub),
        repo=str(tmp_path),
        quiet=True,
        strict=True,
        use_epubcheck=False,
    )
    assert built == [str(out_epub)]
    report = check_epub(out_epub, use_epubcheck=False)
    assert report["ok"] is True
    prov = report["provenance"]
    assert prov["source"] == f"geometor.demo_codex v0.1.0 ({sha})"
    assert prov["clean"] == "true"
    assert prov["toolchain"].startswith("photon_platform.publish v")

    with zipfile.ZipFile(out_epub, "r") as zf:
        idx_xhtml = zf.read("index.xhtml").decode("utf-8", errors="ignore")
        assert "epub-edition-colophon" in idx_xhtml
        assert f"geometor.demo_codex v0.1.0 ({sha})" in idx_xhtml

    # Make working tree dirty -> CLI epub refuses without --force
    (tmp_path / "README.txt").write_text("uncommitted iteration\n", encoding="utf-8")
    runner = CliRunner()
    res_blocked = runner.invoke(
        cli,
        ["epub", "--repo", str(tmp_path), "--book", "codex_book", "--no-epubcheck"],
    )
    assert res_blocked.exit_code != 0
    assert "uncommitted change" in res_blocked.output

    # With --force it builds and stamps -dirty
    res_forced = runner.invoke(
        cli,
        [
            "epub",
            "--repo",
            str(tmp_path),
            "--book",
            "codex_book",
            "--output",
            str(out_epub),
            "--no-epubcheck",
            "--force",
            "--json",
        ],
    )
    assert res_forced.exit_code == 0, res_forced.output
    forced_report = check_epub(out_epub, use_epubcheck=False)
    assert forced_report["provenance"]["source"] == f"geometor.demo_codex v0.1.0 ({sha}-dirty)"
    assert forced_report["provenance"]["clean"] == "false"
