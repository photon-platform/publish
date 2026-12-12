"""Source commit & toolchain provenance helpers for GEOMETOR / PHOTON publications."""

from __future__ import annotations

import os
import re
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from . import __version__ as PUBLISH_VERSION

_VERSION_RE = re.compile(r"""^__version__\s*=\s*["']([^"']+)["']""", re.MULTILINE)
_PYPROJECT_VER_RE = re.compile(r"""^version\s*=\s*["']([^"']+)["']""", re.MULTILINE)
_PYPROJECT_NAME_RE = re.compile(r"""^name\s*=\s*["']([^"']+)["']""", re.MULTILINE)


def _detect_package_and_version(repo_root: Path) -> tuple[str, str]:
    """Detect Python dot-namespace package name and version string."""
    src_dir = repo_root / "src"
    if src_dir.is_dir():
        for init_py in sorted(src_dir.glob("*/*/__init__.py")):
            ns = init_py.parent.parent.name
            pkg = init_py.parent.name
            txt = init_py.read_text(encoding="utf-8", errors="ignore")
            m = _VERSION_RE.search(txt)
            if m:
                return f"{ns}.{pkg}", m.group(1).strip()

        for init_py in sorted(src_dir.glob("*/__init__.py")):
            pkg = init_py.parent.name
            txt = init_py.read_text(encoding="utf-8", errors="ignore")
            m = _VERSION_RE.search(txt)
            if m:
                return pkg, m.group(1).strip()

    pyp = repo_root / "pyproject.toml"
    if pyp.is_file():
        txt = pyp.read_text(encoding="utf-8", errors="ignore")
        m_name = _PYPROJECT_NAME_RE.search(txt)
        m_ver = _PYPROJECT_VER_RE.search(txt)
        raw_name = m_name.group(1).strip() if m_name else repo_root.name
        dot_name = raw_name.replace("-", ".", 1) if "-" in raw_name else raw_name
        return dot_name, (m_ver.group(1).strip() if m_ver else "0.0.0")

    parent_ns = repo_root.parent.name.replace("-", "_")
    return f"{parent_ns}.{repo_root.name}", "0.0.0"


def _run_git(repo_root: Path, *args: str) -> tuple[int, str]:
    proc = subprocess.run(
        ["git", "-C", os.fspath(repo_root), *args],
        capture_output=True,
        text=True,
        check=False,
    )
    return proc.returncode, proc.stdout.strip()


def _detect_org(repo_root: Path) -> str:
    rc, remote = _run_git(repo_root, "remote", "get-url", "origin")
    if rc == 0 and remote:
        m = re.search(r"[:/]([^/:]+)/[^/]+?(?:\.git)?$", remote)
        if m:
            return m.group(1)
    return repo_root.parent.name


def get_repo_source_provenance(
    repo_root: Path | str,
    *,
    force: bool = False,
) -> dict[str, Any]:
    """Collect commit, tag, and package version provenance for ``repo_root``.

    Raises:
        RuntimeError: If ``repo_root`` is inside a git repository with uncommitted
            changes and ``force`` is False.
    """
    root = Path(repo_root).expanduser().resolve()
    package_name, source_version = _detect_package_and_version(root)

    rc_wt, out_wt = _run_git(root, "rev-parse", "--is-inside-work-tree")
    is_git_repo = rc_wt == 0 and out_wt.lower() == "true"

    short_sha = ""
    full_sha = ""
    git_tag = ""
    dirty_files: list[str] = []
    dirty = False

    if is_git_repo:
        rc_s, short_sha = _run_git(root, "rev-parse", "--short", "HEAD")
        if rc_s != 0:
            short_sha = ""
        rc_f, full_sha = _run_git(root, "rev-parse", "HEAD")
        if rc_f != 0:
            full_sha = ""
        rc_t, git_tag = _run_git(root, "describe", "--tags", "--exact-match", "HEAD")
        if rc_t != 0:
            git_tag = ""
        rc_st, st_out = _run_git(root, "status", "--porcelain")
        if rc_st == 0 and st_out:
            dirty_files = [ln for ln in st_out.splitlines() if ln.strip()]
            dirty = len(dirty_files) > 0

        if dirty and not force:
            raise RuntimeError(
                f"Source repository '{package_name}' ({root.name}) has {len(dirty_files)} "
                f"uncommitted change(s) — roll up (commit & tag) first before minting a release, "
                f"or pass --force for an iteration test build."
            )

    org = _detect_org(root)
    repo_name = root.name
    sha_token = f"{short_sha}-dirty" if (short_sha and dirty) else (short_sha or ("dirty" if dirty else ""))
    source_label = (
        f"{package_name} v{source_version} ({sha_token})"
        if sha_token
        else f"{package_name} v{source_version}"
    )
    toolchain_label = f"photon_platform.publish v{PUBLISH_VERSION}"
    built_at = datetime.now(UTC).strftime("%Y-%m-%d")
    source_tree_url = f"https://github.com/{org}/{repo_name}/tree/{full_sha}" if (org and full_sha) else ""

    meta_string = (
        f"source={source_label}; toolchain={toolchain_label}; "
        f"clean={'false' if dirty else 'true'}; built={built_at}"
    )

    return {
        "org": org,
        "repo": repo_name,
        "package_name": package_name,
        "source_version": source_version,
        "is_git_repo": is_git_repo,
        "git_sha": short_sha,
        "git_full_sha": full_sha,
        "git_tag": git_tag,
        "dirty": dirty,
        "dirty_count": len(dirty_files),
        "publish_version": PUBLISH_VERSION,
        "source_label": source_label,
        "toolchain_label": toolchain_label,
        "built_at": built_at,
        "source_tree_url": source_tree_url,
        "meta_string": meta_string,
    }


def parse_provenance_meta_string(raw: str) -> dict[str, str]:
    """Parse ``geometor:build-provenance`` OPF content back into structured fields."""
    out: dict[str, str] = {}
    for part in (raw or "").split(";"):
        if "=" in part:
            k, v = part.split("=", 1)
            k_s, v_s = k.strip(), v.strip()
            if k_s:
                out[k_s] = v_s
    return out
