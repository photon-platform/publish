"""Core publishing functions.
"""
from __future__ import annotations

import ast
import contextlib
import functools
import http.server
import io
import os
import re
import shutil
import socket
import socketserver
import subprocess
import sys
import time
import unicodedata
import uuid
import webbrowser
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import click
import sass
from docutils.parsers.rst import roles as docutils_roles
from sphinx.application import Sphinx
from sphinx.util.docutils import (
    additional_nodes,
    docutils_namespace,
    patch_docutils,
    unregister_node,
)


def _reset_leaked_sphinx_nodes() -> None:
    """Unregister any Sphinx nodes left behind by prior in-process Sphinx runs."""
    for node in list(additional_nodes):
        unregister_node(node)
        additional_nodes.discard(node)


@contextlib.contextmanager
def _isolated_sphinx_docutils(conf_dir: str) -> Iterator[None]:
    """Isolate Docutils node, directive, and role registries across warm in-process builds."""
    saved_role_registry = dict(docutils_roles._role_registry)
    saved_roles = dict(docutils_roles._roles)
    docutils_roles._role_registry.pop("eq", None)
    docutils_roles._roles.pop("eq", None)
    _reset_leaked_sphinx_nodes()
    try:
        with patch_docutils(conf_dir), docutils_namespace():
            yield
    finally:
        docutils_roles._role_registry.clear()
        docutils_roles._role_registry.update(saved_role_registry)
        docutils_roles._roles.clear()
        docutils_roles._roles.update(saved_roles)


class _ChDir:
    """Context manager to temporarily switch working directory."""

    def __init__(self, new_path: str) -> None:
        self.new_path = os.path.abspath(os.path.expanduser(new_path))
        self.saved_path = os.getcwd()

    def __enter__(self) -> str:
        os.chdir(self.new_path)
        return self.new_path

    def __exit__(self, etype: object, evalue: object, traceback: object) -> None:
        os.chdir(self.saved_path)


def find_git_root(start_dir: str | None = None) -> str | None:
    """Find the git repository root from start_dir (or current working directory)."""
    target = os.path.abspath(os.path.expanduser(start_dir)) if start_dir else None
    if target and os.path.isdir(os.path.join(target, ".git")):
        return target
    try:
        cmd = ["git"]
        if target:
            cmd.extend(["-C", target])
        cmd.extend(["rev-parse", "--show-toplevel"])
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        return result.stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return target if (target and os.path.isdir(os.path.join(target, "docsrc"))) else None


def _latest_mtime_in_tree(directory: str, suffix: str) -> float:
    latest = 0.0
    if not os.path.isdir(directory):
        return latest
    for root, dirs, files in os.walk(directory):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d != "__pycache__"]
        for fname in files:
            if fname.endswith(suffix):
                try:
                    mt = os.path.getmtime(os.path.join(root, fname))
                    latest = max(latest, mt)
                except OSError:
                    pass
    return latest


def _earliest_mtime_in_tree(directory: str, suffix: str) -> tuple[int, float]:
    count = 0
    earliest = float("inf")
    if not os.path.isdir(directory):
        return 0, 0.0
    for root, dirs, files in os.walk(directory):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for fname in files:
            if fname.endswith(suffix):
                count += 1
                try:
                    mt = os.path.getmtime(os.path.join(root, fname))
                    earliest = min(earliest, mt)
                except OSError:
                    pass
    return count, (earliest if count > 0 else 0.0)


def _should_regenerate_autoapi(project_root: str, api_dir: str, clean: bool) -> bool:
    """Return True only when clean=True, api_dir is missing/empty, or Python sources are newer."""
    if clean or not os.path.isdir(api_dir):
        return True
    rst_count, min_api_mtime = _earliest_mtime_in_tree(api_dir, ".rst")
    if rst_count == 0:
        return True
    src_root = os.path.join(project_root, "src")
    if not os.path.isdir(src_root):
        return False
    max_py_mtime = _latest_mtime_in_tree(src_root, ".py")
    return max_py_mtime > min_api_mtime


def build_sass(force: bool = False, quiet: bool = False) -> None:
    """Compile SASS files for themes only when .scss sources are newer than compiled .css."""
    base_dir = os.path.dirname(__file__)
    themes_dir = os.path.join(base_dir, "themes")
    if not os.path.isdir(themes_dir):
        return

    for theme_name in sorted(os.listdir(themes_dir)):
        theme_path = os.path.join(themes_dir, theme_name)
        if not os.path.isdir(theme_path):
            continue
        scss_dir = os.path.join(theme_path, "static", "scss")
        css_dir = os.path.join(theme_path, "static", "css")
        if not os.path.isdir(scss_dir):
            continue

        latest_scss = _latest_mtime_in_tree(theme_path, ".scss")
        for filename in sorted(os.listdir(scss_dir)):
            if filename.endswith(".scss") and not filename.startswith("_"):
                scss_file = os.path.join(scss_dir, filename)
                css_file = os.path.join(css_dir, filename.replace(".scss", ".css"))
                if not force and os.path.isfile(css_file):
                    try:
                        if os.path.getmtime(css_file) >= latest_scss:
                            continue
                    except OSError:
                        pass
                if not quiet:
                    click.echo(f"Compiling {filename} for theme: {theme_name}")
                try:
                    os.makedirs(css_dir, exist_ok=True)
                    compiled = sass.compile(filename=scss_file, output_style="expanded")
                    with open(css_file, "w", encoding="utf-8") as f:
                        f.write(compiled)
                except OSError as exc:
                    if not quiet:
                        click.echo(f"  Skipping read-only CSS write for {filename}: {exc}", err=True)
                except sass.CompileError as exc:
                    if not quiet:
                        click.echo(f"  Error compiling {filename}: {exc}", err=True)


def build(
    repo: str | None = None,
    clean: bool = False,
    jobs: int | None = None,
    quiet: bool = False,
) -> dict[str, Any]:
    """Build the Sphinx HTML documentation (incremental by default; full wipe when clean=True).

    Assembly from ``resources/`` is kept strictly separate via ``publish assemble``.
    """
    t0 = time.perf_counter()
    project_root = find_git_root(repo)
    if not project_root:
        msg = f"Error: Not a git repository or valid project path: {repo or os.getcwd()}"
        if not quiet:
            click.echo(msg, err=True)
        return {"ok": False, "repo": repo or os.getcwd(), "error": msg}

    src_dir = os.path.join(project_root, "docsrc")
    if not os.path.isdir(src_dir):
        msg = f"Error: 'docsrc' directory not found in project root: {project_root}"
        if not quiet:
            click.echo(msg, err=True)
        return {"ok": False, "repo": project_root, "error": msg}

    build_sass(force=clean, quiet=quiet)

    mode = "clean" if clean else "incremental"
    parallel = jobs if (jobs is not None and jobs >= 1) else min(os.cpu_count() or 1, 8)
    if not quiet:
        click.echo(f"Starting Sphinx build ({mode}, jobs={parallel}) for: {project_root}")

    conf_dir = src_dir
    build_dir = os.path.join(project_root, "docs")
    doctree_dir = os.path.join(build_dir, ".doctrees")
    api_dir = os.path.join(src_dir, "modules", "api")

    if clean and os.path.exists(doctree_dir):
        shutil.rmtree(doctree_dir)

    os.makedirs(build_dir, exist_ok=True)
    os.makedirs(doctree_dir, exist_ok=True)

    regen_autoapi = _should_regenerate_autoapi(project_root, api_dir, clean=clean)
    confoverrides: dict[str, Any] = {}
    if regen_autoapi:
        if os.path.exists(api_dir):
            shutil.rmtree(api_dir)
    else:
        confoverrides["autoapi_generate_api_docs"] = False

    status_stream = io.StringIO() if quiet else sys.stdout
    warning_buf = io.StringIO()

    with _ChDir(project_root):
        sys.modules.pop("photon_platform.publish.global_conf", None)
        with _isolated_sphinx_docutils(conf_dir):
            app = Sphinx(
                srcdir=src_dir,
                confdir=conf_dir,
                outdir=build_dir,
                doctreedir=doctree_dir,
                buildername="html",
                confoverrides=confoverrides,
                status=status_stream,
                warning=warning_buf,
                freshenv=clean,
                warningiserror=False,
                parallel=parallel,
            )
            app.build(force_all=clean)

    import re
    ansi_re = re.compile(r"\x1b\[[0-9;]*m")
    raw_warnings = [ansi_re.sub("", ln).strip() for ln in warning_buf.getvalue().splitlines() if ln.strip()]
    if raw_warnings and not quiet:
        for w in raw_warnings:
            click.echo(w, err=True)

    elapsed = round(time.perf_counter() - t0, 2)
    if not quiet:
        click.echo(f"Sphinx build completed in {elapsed:.2f}s ({len(raw_warnings)} warnings).")

    return {
        "ok": True,
        "repo": project_root,
        "mode": mode,
        "jobs": parallel,
        "autoapi_regenerated": regen_autoapi,
        "elapsed_s": elapsed,
        "warnings_count": len(raw_warnings),
        "warnings": raw_warnings[:25],
    }


def clean(repo: str | None = None, quiet: bool = False) -> dict[str, Any]:
    """Remove the docs/ build directory and generated autoapi files."""
    project_root = find_git_root(repo)
    if not project_root:
        msg = "Error: Not a git repository. Cannot determine project root."
        if not quiet:
            click.echo(msg, err=True)
        return {"ok": False, "error": msg}

    api_dir = os.path.join(project_root, "docsrc", "modules", "api")
    if os.path.exists(api_dir):
        shutil.rmtree(api_dir)

    build_dir = os.path.join(project_root, "docs")
    removed = False
    if os.path.exists(build_dir):
        shutil.rmtree(build_dir)
        removed = True
        if not quiet:
            click.echo(f"Removed build directory: {build_dir}")
    elif not quiet:
        click.echo("Build directory not found.")
    return {"ok": True, "repo": project_root, "removed": removed}


def test(port: int = 8000) -> None:
    """Build and serve the documentation locally."""
    project_root = find_git_root()
    if not project_root:
        click.echo("Error: Not a git repository. Cannot determine project root.", err=True)
        return

    build(repo=project_root)

    build_dir = os.path.join(project_root, "docs")

    if not os.path.isdir(build_dir):
        click.echo("Build failed. 'docs' directory not found. Aborting test server.", err=True)
        return

    with _ChDir(build_dir):
        Handler = http.server.SimpleHTTPRequestHandler
        socketserver.TCPServer.allow_reuse_address = True
        httpd = socketserver.TCPServer(("", port), Handler)

        click.echo(f"Serving documentation on http://localhost:{port}")
        click.echo("Press Ctrl+C to stop the server.")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            click.echo("Stopping server...")
        finally:
            httpd.server_close()

    clean(repo=project_root)


class _DocsHTTPServer(http.server.ThreadingHTTPServer):
    """Multi-threaded static HTTP server with instant Ctrl+C teardown."""

    allow_reuse_address = True
    daemon_threads = True


CHROME_CANDIDATES: tuple[str, ...] = (
    "google-chrome",
    "google-chrome-stable",
    "/usr/bin/google-chrome",
    "/usr/bin/google-chrome-stable",
    "/opt/google/chrome/google-chrome",
    "chromium",
    "chromium-browser",
    "/usr/bin/chromium",
    "/usr/bin/chromium-browser",
)


def _is_port_in_use(port: int, host: str = "127.0.0.1") -> bool:
    """Return True if any local service is actively listening on or holding ``port``."""
    v4_targets = ["127.0.0.1"]
    if host not in ("", "0.0.0.0", "127.0.0.1", "localhost", "::", "::1"):
        v4_targets.append(host)
    for addr in v4_targets:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
            probe.settimeout(0.05)
            if probe.connect_ex((addr, port)) == 0:
                return True

    if socket.has_ipv6:
        try:
            with socket.socket(socket.AF_INET6, socket.SOCK_STREAM) as probe6:
                probe6.settimeout(0.05)
                if probe6.connect_ex(("::1", port)) == 0:
                    return True
        except OSError:
            pass

    bind_host = "" if host in ("0.0.0.0", "") else ("127.0.0.1" if host == "localhost" else host)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as binder:
        binder.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            binder.bind((bind_host, port))
        except OSError:
            return True
    return False


def find_open_port(start_port: int = 8000, host: str = "127.0.0.1", max_tries: int = 100) -> int:
    """Find the first open TCP port at or after ``start_port``."""
    for candidate in range(start_port, start_port + max_tries):
        if not _is_port_in_use(candidate, host=host):
            return candidate
    msg = f"No open TCP port found in range {start_port}..{start_port + max_tries - 1}"
    raise RuntimeError(msg)


def launch_chrome(url: str) -> str | None:
    """Launch ``url`` in Google Chrome (or Chromium / system browser fallback)."""
    env_browser = os.environ.get("PUBLISH_BROWSER", "").strip()
    candidates = (env_browser, *CHROME_CANDIDATES) if env_browser else CHROME_CANDIDATES

    for candidate in candidates:
        resolved = shutil.which(candidate)
        if not resolved and os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            resolved = candidate
        if resolved:
            subprocess.Popen(
                [resolved, url],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            return resolved

    if sys.platform == "darwin" and shutil.which("open"):
        subprocess.Popen(
            ["open", "-a", "Google Chrome", url],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        return "Google Chrome"

    if shutil.which("flatpak"):
        chk = subprocess.run(
            ["flatpak", "info", "com.google.Chrome"],
            capture_output=True,
            check=False,
        )
        if chk.returncode == 0:
            subprocess.Popen(
                ["flatpak", "run", "com.google.Chrome", url],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            return "flatpak:com.google.Chrome"

    if webbrowser.open(url):
        return "webbrowser"
    return None


def serve(
    repo: str | None = None,
    host: str = "127.0.0.1",
    port: int = 8000,
    build_first: bool = False,
    open_browser: bool = True,
) -> None:
    """Serve built documentation on the first open port >= ``port`` and open Chrome."""
    project_root = find_git_root(repo)
    if not project_root:
        click.echo(f"Error: Not a git repository or valid project path: {repo or os.getcwd()}", err=True)
        return

    build_dir = os.path.join(project_root, "docs")
    index_html = os.path.join(build_dir, "index.html")
    if build_first or not os.path.isfile(index_html):
        res = build(repo=project_root)
        if not res.get("ok") or not os.path.isdir(build_dir):
            click.echo("Build failed. 'docs' directory not found. Aborting server.", err=True)
            return

    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=build_dir)
    bind_host = "127.0.0.1" if host == "localhost" else host

    httpd: _DocsHTTPServer | None = None
    chosen_port = port
    for candidate in range(find_open_port(start_port=port, host=bind_host), port + 100):
        if _is_port_in_use(candidate, host=bind_host):
            continue
        try:
            httpd = _DocsHTTPServer((bind_host, candidate), handler)
            chosen_port = candidate
            break
        except OSError:
            continue

    if httpd is None:
        click.echo(f"Error: Could not bind any open port starting from {port}.", err=True)
        return

    if chosen_port != port:
        click.echo(f"Port {port} is busy; using open port {chosen_port}.")

    display_host = "localhost" if bind_host in ("127.0.0.1", "", "0.0.0.0") else bind_host
    url = f"http://{display_host}:{chosen_port}"
    click.echo(f"Serving {build_dir} at {url}")

    if open_browser:
        launched = launch_chrome(url)
        if launched:
            click.echo(f"Launched browser ({os.path.basename(launched)}).")

    click.echo("Press Ctrl+C to stop the server.")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        click.echo("\nStopping server...")
    finally:
        httpd.server_close()


_NON_BOOK_DISCOVERY_DIRS: frozenset[str] = frozenset({
    "about",
    "usage",
    "log",
    "modules",
    "demos",
    "todos",
})


def discover_books(docsrc_dir: str) -> list[dict[str, str]]:
    """Discover book subtrees (marked with :layout: book or :book_title:) inside docsrc."""
    from .directives.collection import peek_metadata

    books: list[dict[str, str]] = []
    if not os.path.isdir(docsrc_dir):
        return books

    for entry in sorted(os.listdir(docsrc_dir)):
        if entry.startswith((".", "_")) or entry in _NON_BOOK_DISCOVERY_DIRS:
            continue
        sub_path = os.path.join(docsrc_dir, entry)
        idx_rst = os.path.join(sub_path, "index.rst")
        if os.path.isdir(sub_path) and os.path.isfile(idx_rst):
            meta = peek_metadata(idx_rst)
            if meta.get("layout") == "book" or "book_title" in meta:
                books.append({"slug": entry, "srcdir": sub_path, "index_rst": idx_rst, **meta})

    if not books:
        root_idx = os.path.join(docsrc_dir, "index.rst")
        if os.path.isfile(root_idx):
            meta = peek_metadata(root_idx)
            if meta.get("layout") == "book" or "book_title" in meta:
                slug = os.path.basename(os.path.dirname(docsrc_dir))
                books.append({"slug": slug, "srcdir": docsrc_dir, "index_rst": root_idx, **meta})

    return books


def _split_rst_meta_and_body(lines: list[str]) -> tuple[dict[str, str], list[str]]:
    """Split leading RST ``:key: value`` metadata fields from body lines."""
    meta: dict[str, str] = {}
    last_key: str | None = None
    body_start = 0
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if not stripped:
            if meta:
                body_start = idx + 1
                break
            continue
        m = re.match(r"^:([A-Za-z0-9_.-]+):\s*(.*)$", line)
        if m:
            last_key = m.group(1).strip()
            meta[last_key] = m.group(2).strip()
            body_start = idx + 1
            continue
        if last_key and line.startswith((" ", "\t")) and stripped:
            meta[last_key] = f"{meta[last_key]} {stripped}".strip()
            body_start = idx + 1
            continue
        body_start = idx
        break
    return meta, lines[body_start:]


def _extract_static_apparatus_record(rst_path: Path) -> tuple[dict[str, str], str, str, str]:
    """Extract clean metadata, title, anchor, and static prose from an apparatus RST file."""
    lines = rst_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    meta, body = _split_rst_meta_and_body(lines)
    title = ""
    anchor = ""
    prose: list[str] = []
    i = 0
    seen_title = False
    while i < len(body):
        ln = body[i]
        s = ln.strip()
        if not s:
            if prose and prose[-1] != "":
                prose.append("")
            i += 1
            continue
        m_a = re.match(r"^\.\.\s+_([A-Za-z0-9_.:-]+):\s*$", s)
        if m_a and not seen_title:
            anchor = m_a.group(1)
            i += 1
            continue
        if not seen_title and i + 1 < len(body) and re.fullmatch(r"={3,}", body[i + 1].strip()):
            title = s
            seen_title = True
            i += 2
            continue
        if re.fullmatch(r"[-=~`^]{3,}", s):
            seen_title = True
            i += 1
            continue
        if s.startswith(".. summary::"):
            i += 1
            while i < len(body) and (not body[i].strip() or body[i].startswith((" ", "\t"))):
                b = body[i].strip()
                if b:
                    prose.append(b)
                i += 1
            continue
        if s.startswith((".. citation-formats::", ".. backlinks::", ".. people-directory::", ".. reference-directory::")):
            i += 1
            while i < len(body) and (not body[i].strip() or body[i].startswith((" ", "\t"))):
                i += 1
            continue
        if re.match(r"^\*\s+\*\*(?:GEOMETOR Website|GitHub Repository|Directory|Primary Codices)\*\*:", s):
            i += 1
            continue
        prose.append(ln.rstrip())
        i += 1
    if not title:
        title = meta.get("title") or rst_path.stem.replace("-", " ").title()
    body_text = "\n".join(prose).strip()
    return meta, title, anchor, body_text


def _sanitize_epub_glossary_rst(
    glossary_src: Path,
    book_slug: str,
    *,
    fallback_anchor: str = "_backmatter-glossary",
) -> str:
    """Convert a project or book ``glossary.rst`` into a self-contained static EPUB RST chapter."""
    raw = glossary_src.read_text(encoding="utf-8", errors="ignore")
    lines = raw.splitlines()
    _, body = _split_rst_meta_and_body(lines)

    out_lines: list[str] = []
    skip_heading = False
    for ln in body:
        s = ln.strip()
        if s.startswith("**Occurrences:**"):
            continue
        if s.startswith((".. people-directory::", ".. reference-directory::", ".. backlinks::", ".. collection::")):
            skip_heading = True
            continue
        if skip_heading:
            if not s or ln.startswith((" ", "\t")):
                continue
            skip_heading = False
        # Rewrite absolute book links like </de_divina_proportione/compendio/cap_48/index>
        if book_slug and book_slug != ".":
            ln = ln.replace(f"</{book_slug}/", "<")
        out_lines.append(ln)

    body_txt = "\n".join(out_lines).strip()
    if not re.search(r"={3,}", body_txt[:400]):
        body_txt = f".. {fallback_anchor}:\n\nGlossary & Index\n================\n\n{body_txt}"

    header = (
        ":layout: book\n"
        ":type: apparatus\n"
        ":title: Glossary & Index\n"
        ":breadcrumb_title: Glossary & Index\n\n"
    )
    return header + body_txt + "\n"


def _compile_static_bib_rst(bib_dir: Path | None, bib_file: Path | None) -> str | None:
    """Compile bibliography records or single-file ``bibliography.rst`` into clean static RST."""
    entries: list[tuple[str, str, str]] = []
    if bib_dir is not None and bib_dir.is_dir():
        for p in sorted(bib_dir.glob("*.rst")):
            if p.name == "index.rst":
                continue
            meta, title, anchor, body_txt = _extract_static_apparatus_record(p)
            author = meta.get("author", "").strip()
            year = meta.get("year_label", "").strip() or meta.get("year", "").strip()
            place = meta.get("place", "").strip()
            publisher = meta.get("publisher", "").strip()
            desc = meta.get("description", "").strip()
            target_anc = anchor or f"cite-{p.stem}"
            head_parts = [p_part for p_part in (author, f"({year})" if year else "") if p_part]
            heading = f"{' '.join(head_parts)} — {title}" if head_parts else title
            imprint_bits = [b for b in (place, publisher) if b]
            imprint_line = f"**Imprint:** {', '.join(imprint_bits)}" if imprint_bits else ""
            detail = body_txt or desc
            block_parts = [f".. _{target_anc}:", "", heading, "-" * max(len(heading), 4)]
            if imprint_line:
                block_parts.extend(["", imprint_line])
            if detail:
                block_parts.extend(["", detail])
            entries.append((author.lower() or title.lower(), str(year or ""), "\n".join(block_parts)))
        entries.sort(key=lambda item: (item[0], item[1]))
    elif bib_file is not None and bib_file.is_file():
        _, body = _split_rst_meta_and_body(bib_file.read_text(encoding="utf-8", errors="ignore").splitlines())
        body_clean = "\n".join(
            ln for ln in body if not ln.strip().startswith((".. reference-directory::", ".. backlinks::", ".. citation-formats::"))
        ).strip()
        if body_clean:
            return (
                ":layout: book\n:type: apparatus\n:title: Bibliography\n:breadcrumb_title: Bibliography\n\n"
                + body_clean
                + "\n"
            )
        return None
    if not entries:
        return None
    body_joined = "\n\n".join(item[2] for item in entries)
    return (
        ":layout: book\n"
        ":type: apparatus\n"
        ":title: Bibliography\n"
        ":breadcrumb_title: Bibliography\n\n"
        ".. _backmatter-bibliography:\n\n"
        "Bibliography\n"
        "============\n\n"
        ".. rubric:: Primary Sources, Critical Editions & Authorities Cited\n\n"
        f"{body_joined}\n"
    )


def _compile_static_people_rst(ppl_dir: Path | None, ppl_file: Path | None) -> str | None:
    """Compile ``people/*.rst`` records or single-file ``persons.rst`` into clean static RST."""
    entries: list[tuple[str, str]] = []
    if ppl_dir is not None and ppl_dir.is_dir():
        for p in sorted(ppl_dir.glob("*.rst")):
            if p.name == "index.rst":
                continue
            meta, name, anchor, body_txt = _extract_static_apparatus_record(p)
            lifespan = meta.get("lifespan", "").strip() or meta.get("death_label", "").strip()
            excerpt = meta.get("excerpt", "").strip()
            target_anc = anchor or f"person-{p.stem}"
            heading = f"{name} ({lifespan})" if lifespan and lifespan not in name else name
            detail = body_txt or excerpt
            block_parts = [f".. _{target_anc}:", "", heading, "-" * max(len(heading), 4)]
            if detail:
                block_parts.extend(["", detail])
            entries.append((name.lower(), "\n".join(block_parts)))
        entries.sort(key=lambda item: item[0])
    elif ppl_file is not None and ppl_file.is_file():
        _, body = _split_rst_meta_and_body(ppl_file.read_text(encoding="utf-8", errors="ignore").splitlines())
        body_clean = "\n".join(
            ln for ln in body if not ln.strip().startswith((".. people-directory::", ".. backlinks::"))
        ).strip()
        if body_clean:
            return (
                ":layout: book\n:type: apparatus\n:title: Biographical Register\n:breadcrumb_title: Biographical Register\n\n"
                + body_clean
                + "\n"
            )
        return None
    if not entries:
        return None
    body_joined = "\n\n".join(item[1] for item in entries)
    return (
        ":layout: book\n"
        ":type: apparatus\n"
        ":title: Biographical Register\n"
        ":breadcrumb_title: Biographical Register\n\n"
        ".. _backmatter-people:\n\n"
        "Biographical Register\n"
        "=====================\n\n"
        ".. rubric:: Geometers, Astronomers, Translators & Editors\n\n"
        f"{body_joined}\n"
    )


def _hardlink_or_copy_tree(
    src: Path,
    dst: Path,
    *,
    skip_names: set[str],
    copy_names: set[str],
) -> None:
    """Populate ``dst`` with real dirs and hardlinked/copied files from ``src``."""
    dst.mkdir(parents=True, exist_ok=True)
    for item in sorted(src.iterdir()):
        if item.name in skip_names:
            continue
        target = dst / item.name
        if item.is_dir():
            _hardlink_or_copy_tree(
                item,
                target,
                skip_names={".epub_build", ".archive", ".docs"},
                copy_names=set(),
            )
        elif item.is_file():
            if item.name in copy_names:
                shutil.copy2(item, target)
            else:
                try:
                    os.link(item, target)
                except OSError:
                    shutil.copy2(item, target)


def _ascii_fold_slug(raw: str) -> str:
    """Return an ASCII-folded kebab-case slug matching accented names/citations."""
    folded = unicodedata.normalize("NFKD", raw or "").encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "-", folded.lower()).strip("-")


def _collect_book_apparatus_slugs(book_srcdir: Path) -> tuple[set[str], set[str]]:
    """Collect normalized ``:person:`` and ``:cite:`` slugs referenced anywhere in ``book_srcdir``."""
    person_slugs: set[str] = set()
    cite_slugs: set[str] = set()
    if not book_srcdir.is_dir():
        return person_slugs, cite_slugs
    for rst_file in book_srcdir.rglob("*.rst"):
        if ".epub_build" in rst_file.parts:
            continue
        txt = rst_file.read_text(encoding="utf-8", errors="ignore")
        for role_name, bucket in (("person", person_slugs), ("cite", cite_slugs)):
            for m in re.finditer(rf":{role_name}:`([^`\n]+)`", txt):
                inner = m.group(1).strip()
                tm = re.search(r"<([^>]+)>\s*$", inner)
                raw = tm.group(1) if tm else inner
                slug = re.sub(r"[^a-z0-9]+", "-", raw.lower()).strip("-")
                if slug:
                    bucket.add(slug)
                ascii_slug = _ascii_fold_slug(raw)
                if ascii_slug:
                    bucket.add(ascii_slug)
    return person_slugs, cite_slugs


def _harvest_record_match_keys(rst_path: Path, meta: dict[str, str], role_prefix: str) -> set[str]:
    """Collect raw and ASCII-folded slugs, anchors, citation keys, and aliases for an entity RST."""
    raw_candidates: list[str] = [rst_path.stem]
    for fld in ("citation_key", "canonical_id", "aliases", "alt_names"):
        val = str(meta.get(fld) or "").strip()
        if val:
            raw_candidates.extend(part.strip() for part in val.split(",") if part.strip())
    txt = rst_path.read_text(encoding="utf-8", errors="ignore")
    for m in re.finditer(r"^\.\.\s+_([A-Za-z0-9_.:-]+):\s*$", txt, flags=re.MULTILINE):
        anc = m.group(1).strip()
        raw_candidates.append(anc.removeprefix(f"{role_prefix}-"))
    keys: set[str] = set()
    for cand in raw_candidates:
        s1 = re.sub(r"[^a-z0-9]+", "-", cand.lower()).strip("-")
        s2 = _ascii_fold_slug(cand)
        if s1:
            keys.add(s1)
        if s2:
            keys.add(s2)
    return keys


def _stage_epub_entity_dir(
    src_dir: Path | None,
    dst_dir: Path,
    *,
    role_prefix: str,
    title: str,
    rubric: str,
    anchor: str,
    referenced_slugs: set[str],
    book_scoped: bool,
    require_referenced: bool = False,
) -> bool:
    """Stage per-entity ``people/`` or ``bibliography/`` RST records into EPUB with a real toctree."""
    if src_dir is None or not src_dir.is_dir():
        return False
    all_records = [p for p in sorted(src_dir.glob("*.rst")) if p.name != "index.rst"]
    if not all_records:
        return False

    selected: list[Path] = []
    if (book_scoped or not referenced_slugs) and not require_referenced:
        selected = all_records
    else:
        for p in all_records:
            meta, _, _, _ = _extract_static_apparatus_record(p)
            keys = _harvest_record_match_keys(p, meta, role_prefix)
            if any(
                r in keys or any(r.startswith(f"{k}-") for k in keys)
                for r in referenced_slugs
            ):
                selected.append(p)
        if not selected:
            if require_referenced:
                return False
            selected = all_records

    dst_dir.mkdir(parents=True, exist_ok=True)
    stems: list[str] = []
    b_prefix = re.escape(src_dir.parent.name) if book_scoped else ""
    for p in selected:
        raw_txt = p.read_text(encoding="utf-8", errors="ignore")
        cleaned_lines = [
            ln
            for ln in raw_txt.splitlines()
            if not re.match(r"^\s*\*See also .*:doc:", ln)
        ]
        if b_prefix:
            cleaned_lines = [
                re.sub(rf"^(\.\.\s+_){b_prefix}-((?:person|cite)-[^:]+:\s*)$", r"\1\2", ln)
                for ln in cleaned_lines
            ]
        (dst_dir / p.name).write_text("\n".join(cleaned_lines).rstrip() + "\n", encoding="utf-8")
        stems.append(p.stem)

    toc_entries = "\n".join(f"   {stem}" for stem in stems)
    underline = "=" * max(len(title), 4)
    index_rst = (
        ":layout: book\n"
        ":type: apparatus\n"
        f":title: {title}\n"
        f":breadcrumb_title: {title}\n\n"
        f".. _{anchor}:\n\n"
        f"{title}\n"
        f"{underline}\n\n"
        f".. rubric:: {rubric}\n\n"
        ".. toctree::\n"
        "   :maxdepth: 1\n\n"
        f"{toc_entries}\n"
    )
    (dst_dir / "index.rst").write_text(index_rst, encoding="utf-8")
    return True


def _stage_epub_backmatter(
    docsrc_dir: Path,
    book_srcdir: Path,
    epub_src_dir: Path,
    book_slug: str,
) -> list[str]:
    """Stage ``epub_src_dir`` with hardlinked tree and static Back Matter (Glossary, Bib, Bios)."""
    _hardlink_or_copy_tree(
        book_srcdir,
        epub_src_dir,
        skip_names={".epub_build", ".archive", ".docs", "conf.py", "people", "bibliography", "concordance", "sources"},
        copy_names={"index.rst", "glossary.rst"},
    )
    if book_srcdir != docsrc_dir and (docsrc_dir / "_static").is_dir():
        _hardlink_or_copy_tree(
            docsrc_dir / "_static",
            epub_src_dir.parent / "_static",
            skip_names=set(),
            copy_names=set(),
        )
    if (docsrc_dir.parent / "resources").is_dir():
        res_link = epub_src_dir.parent / "resources"
        if not res_link.exists() and not res_link.is_symlink():
            os.symlink(docsrc_dir.parent / "resources", res_link)

    idx_path = epub_src_dir / "index.rst"
    idx_text = idx_path.read_text(encoding="utf-8", errors="ignore") if idx_path.is_file() else ""
    existing_toc_refs = {line.strip() for line in idx_text.splitlines()}
    backmatter_entries: list[str] = []
    ref_persons, ref_cites = _collect_book_apparatus_slugs(book_srcdir)

    # 1. Glossary & Index
    glossary_src = next(
        (c for c in (book_srcdir / "glossary.rst", docsrc_dir / "glossary.rst") if c.is_file()),
        None,
    )
    if glossary_src is not None:
        cleaned_glossary = _sanitize_epub_glossary_rst(glossary_src, book_slug)
        if "glossary" in existing_toc_refs and (book_srcdir / "glossary.rst").is_file():
            dst_g = epub_src_dir / "glossary.rst"
            if dst_g.exists() or dst_g.is_symlink():
                dst_g.unlink()
            dst_g.write_text(cleaned_glossary, encoding="utf-8")
        else:
            if (book_srcdir / "glossary.rst").is_file():
                dst_g = epub_src_dir / "glossary.rst"
                if dst_g.exists() or dst_g.is_symlink():
                    dst_g.unlink()
                dst_g.write_text(cleaned_glossary, encoding="utf-8")
                backmatter_entries.append("glossary")
            else:
                (epub_src_dir / "backmatter_glossary.rst").write_text(cleaned_glossary, encoding="utf-8")
                backmatter_entries.append("backmatter_glossary")

    # 2. Bibliography (prefer book-bound per-entity directory so :cite: links stay inside EPUB)
    bib_dir = next(
        (c for c in (book_srcdir / "bibliography", docsrc_dir / "bibliography") if c.is_dir()),
        None,
    )
    bib_file = next(
        (c for c in (book_srcdir / "bibliography.rst", docsrc_dir / "bibliography.rst") if c.is_file()),
        None,
    )
    bib_staged = _stage_epub_entity_dir(
        bib_dir,
        epub_src_dir / "bibliography",
        role_prefix="cite",
        title="Bibliography",
        rubric="Primary Sources, Critical Editions & Authorities Cited",
        anchor="backmatter-bibliography",
        referenced_slugs=ref_cites,
        book_scoped=(bib_dir is not None and bib_dir.parent == book_srcdir),
    )
    if bib_staged:
        if "bibliography/index" not in existing_toc_refs and "bibliography" not in existing_toc_refs:
            backmatter_entries.append("bibliography/index")
    else:
        bib_rst = _compile_static_bib_rst(None, bib_file)
        if bib_rst and "backmatter_bibliography" not in existing_toc_refs:
            (epub_src_dir / "backmatter_bibliography.rst").write_text(bib_rst, encoding="utf-8")
            backmatter_entries.append("backmatter_bibliography")

    # 3. Biographical Register (prefer book-bound per-entity directory so :person: links stay inside EPUB)
    ppl_dir = next(
        (c for c in (book_srcdir / "people", docsrc_dir / "people") if c.is_dir()),
        None,
    )
    ppl_file = next(
        (c for c in (book_srcdir / "persons.rst", docsrc_dir / "persons.rst") if c.is_file()),
        None,
    )
    ppl_staged = _stage_epub_entity_dir(
        ppl_dir,
        epub_src_dir / "people",
        role_prefix="person",
        title="Biographical Register",
        rubric="Geometers, Astronomers, Translators & Editors",
        anchor="backmatter-people",
        referenced_slugs=ref_persons,
        book_scoped=(ppl_dir is not None and ppl_dir.parent == book_srcdir),
    )
    if ppl_staged:
        if "people/index" not in existing_toc_refs and "people" not in existing_toc_refs:
            backmatter_entries.append("people/index")
    else:
        ppl_rst = _compile_static_people_rst(None, ppl_file)
        if ppl_rst and "backmatter_people" not in existing_toc_refs:
            (epub_src_dir / "backmatter_people.rst").write_text(ppl_rst, encoding="utf-8")
            backmatter_entries.append("backmatter_people")

    # 4. Subsequent Lineage (concordance/) & Primary Sources (sources/) when referenced by :cite:
    for rec_dir_name, role_pref, rec_title, rec_rubric, rec_anchor in (
        (
            "concordance",
            "cite",
            "Subsequent Lineage",
            "Later Commentaries, Extensions & Reception Cited in This Work",
            "backmatter-lineage",
        ),
        (
            "sources",
            "cite",
            "Archival Sources",
            "Primary Witness Inventories Cited in This Work",
            "backmatter-sources",
        ),
    ):
        cand_dir = next(
            (c for c in (book_srcdir / rec_dir_name, docsrc_dir / rec_dir_name) if c.is_dir()),
            None,
        )
        is_local = cand_dir is not None and cand_dir.parent == book_srcdir
        staged = _stage_epub_entity_dir(
            cand_dir,
            epub_src_dir / rec_dir_name,
            role_prefix=role_pref,
            title=rec_title,
            rubric=rec_rubric,
            anchor=rec_anchor,
            referenced_slugs=ref_cites,
            book_scoped=is_local,
            require_referenced=not is_local,
        )
        entry_doc = f"{rec_dir_name}/index"
        if staged and entry_doc not in existing_toc_refs:
            backmatter_entries.append(entry_doc)

    if backmatter_entries and idx_path.is_file():
        toc_block = (
            "\n\n.. toctree::\n"
            "   :maxdepth: 1\n"
            "   :caption: Back Matter\n\n"
            + "\n".join(f"   {entry}" for entry in backmatter_entries)
            + "\n"
        )
        idx_path.write_text(idx_text.rstrip() + toc_block, encoding="utf-8")

    return backmatter_entries


_REPO_EPUB_EXT_PREFIXES: tuple[str, ...] = (
    "geometor.",
    "photon_platform.",
    "phi_works.",
    "harmonic_resonance.",
)


def _discover_repo_epub_extensions(docsrc_dir: str) -> list[str]:
    """Extract safe repo-local Sphinx extensions declared in ``docsrc/conf.py``."""
    conf_path = Path(docsrc_dir) / "conf.py"
    if not conf_path.is_file():
        return []
    try:
        tree = ast.parse(conf_path.read_text(encoding="utf-8", errors="ignore"))
    except (OSError, SyntaxError):
        return []

    found: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if (
            not isinstance(func, ast.Attribute)
            or not isinstance(func.value, ast.Name)
            or func.value.id != "extensions"
            or not node.args
        ):
            continue
        candidates: list[str] = []
        if func.attr == "append":
            arg0 = node.args[0]
            if isinstance(arg0, ast.Constant) and isinstance(arg0.value, str):
                candidates.append(arg0.value)
        elif func.attr == "extend":
            arg0 = node.args[0]
            if isinstance(arg0, (ast.List, ast.Tuple)):
                for elt in arg0.elts:
                    if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                        candidates.append(elt.value)
        for ext in candidates:
            if ext.startswith(_REPO_EPUB_EXT_PREFIXES) and ext not in found:
                found.append(ext)
    return found


def build_epub(
    book: str | None = None,
    output: str | None = None,
    repo: str | None = None,
    quiet: bool = False,
    strict: bool = False,
    use_epubcheck: bool = True,
    force: bool = False,
) -> list[str]:
    """Build an EPUB 3 edition for a book subtree in docsrc."""
    from .directives.collection import peek_metadata
    from .provenance import get_repo_source_provenance

    project_root = find_git_root(repo)
    if not project_root:
        if not quiet:
            click.echo("Error: Not a git repository. Cannot determine project root.", err=True)
        return []

    provenance = get_repo_source_provenance(project_root, force=force)

    docsrc_dir = os.path.join(project_root, "docsrc")
    if not os.path.isdir(docsrc_dir):
        if not quiet:
            click.echo(f"Error: 'docsrc' directory not found in project root: {project_root}", err=True)
        return []

    if book:
        cand_dir = os.path.join(docsrc_dir, book) if book != "." else docsrc_dir
        idx_rst = os.path.join(cand_dir, "index.rst")
        if not os.path.isfile(idx_rst):
            if not quiet:
                click.echo(f"Error: Book index not found at {idx_rst}", err=True)
            return []
        meta = peek_metadata(idx_rst)
        slug = book if book != "." else os.path.basename(project_root)
        books = [{"slug": slug, "srcdir": cand_dir, "index_rst": idx_rst, **meta}]
    else:
        books = discover_books(docsrc_dir)
        if not books:
            if not quiet:
                click.echo("Error: No book subtree (:layout: book) found in docsrc/.", err=True)
            return []
        if output and len(books) > 1:
            slugs = ", ".join(b["slug"] for b in books)
            if not quiet:
                click.echo(
                    f"Error: Multiple books found ({slugs}); pass --book <slug> when specifying --output.",
                    err=True,
                )
            return []

    base_dir = os.path.dirname(__file__)
    epub_css_dir = os.path.join(base_dir, "themes", "foundation", "static", "css")
    docs_dir = os.path.join(project_root, "docs")
    os.makedirs(docs_dir, exist_ok=True)

    built_epubs: list[str] = []

    for b in books:
        slug = b["slug"]
        book_srcdir = b["srcdir"]
        book_title = b.get("book_title") or b.get("title") or slug
        book_subtitle = b.get("book_subtitle") or b.get("subtitle") or ""
        full_title = f"{book_title}: {book_subtitle}" if book_subtitle else book_title
        author = b.get("author") or "GEOMETOR"
        publisher = b.get("publisher") or "GEOMETOR"
        from .directives.collection import format_year_display

        year = format_year_display(b.get("year"), b.get("year_label"))
        copyright_str = (
            f"{year}, {publisher} • Digital Edition GEOMETOR"
            if year
            else f"{publisher} • Digital Edition GEOMETOR"
        )

        if not quiet:
            click.echo(f"Building EPUB 3 for '{full_title}' ({slug})...")

        epub_work_dir = os.path.join(docs_dir, ".epub_build", slug)
        epub_stage_root = os.path.join(docs_dir, ".epub_build", f"{slug}_stage")
        epub_src_dir = os.path.join(epub_stage_root, slug)
        doctree_dir = os.path.join(docs_dir, ".epub_build", f"{slug}_doctrees")
        for d in (epub_work_dir, epub_stage_root, doctree_dir):
            if os.path.exists(d):
                shutil.rmtree(d)
        os.makedirs(epub_src_dir, exist_ok=True)
        os.makedirs(doctree_dir, exist_ok=True)
        _stage_epub_backmatter(
            Path(docsrc_dir),
            Path(book_srcdir),
            Path(epub_src_dir),
            slug,
        )

        epub_static_dir = os.path.join(epub_stage_root, "_epub_static")
        os.makedirs(epub_static_dir, exist_ok=True)
        for css_name in ("epub.css",):
            src_css = os.path.join(epub_css_dir, css_name)
            if os.path.isfile(src_css):
                shutil.copy2(src_css, os.path.join(epub_static_dir, css_name))

        from .epub_cover import generate_epub_cover

        generate_epub_cover(
            Path(epub_static_dir) / "cover.jpg",
            repo_name=os.path.basename(project_root),
            book_slug=slug,
            docsrc_dir=Path(docsrc_dir),
            book_srcdir=Path(book_srcdir),
            metadata=b,
        )

        # Stage crisp repo medallion for the EPUB front page (`index.xhtml`) when present
        for med_cand in (
            Path(book_srcdir) / "_static" / "logo.png",
            Path(docsrc_dir) / "_static" / "logo.png",
            Path(docsrc_dir) / "_static" / "medallion.png",
        ):
            if med_cand.is_file():
                try:
                    from PIL import Image

                    with Image.open(med_cand) as med_im:
                        med_rgba = med_im.convert("RGBA")
                        med_rgba.thumbnail((480, 480), Image.Resampling.LANCZOS)
                        med_rgba.save(
                            Path(epub_static_dir) / "medallion.png",
                            format="PNG",
                            optimize=True,
                        )
                    break
                except OSError:
                    continue

        book_uuid = uuid.uuid5(
            uuid.NAMESPACE_URL,
            f"https://geometor.org/{os.path.basename(project_root)}/{slug}",
        )
        epub_desc = (b.get("excerpt") or b.get("description") or full_title).strip()
        epub_pub = (
            "GEOMETOR Press"
            if publisher.strip().upper() == "GEOMETOR"
            else f"{publisher} • GEOMETOR"
        )

        confoverrides = {
            "master_doc": "index",
            "project": full_title,
            "html_title": full_title,
            "author": author,
            "copyright": copyright_str,
            "epub_title": full_title,
            "epub_author": author,
            "epub_publisher": epub_pub,
            "epub_contributor": "GEOMETOR Press",
            "epub_description": epub_desc,
            "epub_copyright": copyright_str,
            "epub_uid": "BookId",
            "epub_scheme": "URI",
            "epub_identifier": f"urn:uuid:{book_uuid}",
            "epub_basename": slug,
            "epub_theme": "epub",
            "epub_cover": ("_static/cover.jpg", "epub-cover.html"),
            "epub_show_urls": "no",
            "html_permalinks": False,
            "html_static_path": [epub_static_dir],
            "html_css_files": [],
            "html_js_files": [],
            "extensions": list(
                dict.fromkeys([
                    "photon_platform.publish.cards",
                    "photon_platform.publish.directives.card",
                    "photon_platform.publish.directives.collection",
                    "photon_platform.publish.directives.elements",
                    "photon_platform.publish.roles.geometry",
                    "photon_platform.publish.bibliography",
                    "photon_platform.publish.book",
                    "photon_platform.publish.images",
                    "sphinx.ext.graphviz",
                    "sphinx.ext.todo",
                    "sphinxcontrib.youtube",
                    "myst_parser",
                    *_discover_repo_epub_extensions(docsrc_dir),
                ])
            ),
            "graphviz_output_format": "svg",
            "epub_exclude_files": [
                "_static/opensearch.xml",
                "_static/doctools.js",
                "_static/language_data.js",
                "_static/searchtools.js",
                "_static/documentation_options.js",
                "_static/sphinx_highlight.js",
                "_static/styles.css",
                "_static/print.css",
                "_static/geometor-svg.css",
                ".nojekyll",
                ".buildinfo",
            ],
            "exclude_patterns": [
                ".archive",
                ".docs",
                "tests",
                "*.egg-info",
                "agent-chronicle.rst",
                "scan-inventory.rst",
                "**/*-3.1.rst",
                "*-3.1.rst",
            ],
        }

        status_stream = io.StringIO() if quiet else sys.stdout
        warning_stream = io.StringIO() if quiet else sys.stderr
        with _ChDir(project_root):
            sys.modules.pop("photon_platform.publish.global_conf", None)
            with _isolated_sphinx_docutils(docsrc_dir):
                app = Sphinx(
                    srcdir=epub_src_dir,
                    confdir=docsrc_dir,
                    outdir=epub_work_dir,
                    doctreedir=doctree_dir,
                    buildername="epub",
                    confoverrides=confoverrides,
                    status=status_stream,
                    warning=warning_stream,
                    warningiserror=False,
                )
                app.build()

        generated_epub = os.path.join(epub_work_dir, f"{slug}.epub")
        if os.path.isfile(generated_epub):
            from .epub_postprocess import check_epub, finalize_epub

            finalize_epub(generated_epub, provenance=provenance)
            report = check_epub(generated_epub, use_epubcheck=use_epubcheck)
            all_errors = [*report["errors"], *report["epubcheck"]["errors"]]
            if all_errors and not quiet:
                click.echo(
                    f"EPUB validation reported {len(all_errors)} issue(s):",
                    err=True,
                )
                for err in all_errors:
                    click.echo(f"  - {err}", err=True)

            target_path = os.path.abspath(output) if output else os.path.join(docs_dir, f"{slug}.epub")
            os.makedirs(os.path.dirname(target_path), exist_ok=True)
            shutil.copy2(generated_epub, target_path)
            built_epubs.append(target_path)
            if not quiet:
                ec_note = (
                    f", epubcheck={report['epubcheck']['tool']}"
                    if report["epubcheck"]["available"]
                    else ""
                )
                click.echo(
                    f"EPUB 3 created: {target_path} "
                    f"(validation={'PASS' if report['ok'] else 'FAIL'}{ec_note})"
                )
            if strict and not report["ok"]:
                msg = f"EPUB validation failed for {target_path}: {len(all_errors)} error(s)"
                raise RuntimeError(msg)

    return built_epubs



