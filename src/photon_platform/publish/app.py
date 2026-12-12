
"""Command-line interface for the publish tool.
"""
import click

from . import publish


@click.group()
def cli():
    """A tool to streamline and enhance the Sphinx documentation framework."""

@cli.command()
@click.option('--repo', default=None, help='Path to target repository root (default: current directory).')
@click.option('--clean', 'clean_build', is_flag=True, help='Wipe .doctrees and regenerate autoapi from scratch.')
@click.option('-j', '--jobs', default=None, type=int, help='Number of parallel Sphinx workers (default: auto up to 8).')
@click.option('--json', 'as_json', is_flag=True, help='Emit compact JSON build summary.')
def build(repo, clean_build, jobs, as_json):
    """Builds the Sphinx documentation (incremental by default; keep source assembly separate via ``publish assemble``)."""
    import json
    res = publish.build(repo=repo, clean=clean_build, jobs=jobs, quiet=as_json)
    if as_json:
        click.echo(json.dumps(res, indent=2))
    if not res.get("ok"):
        raise SystemExit(1)


@cli.command()
@click.option('--repo', default=None, help='Path to target repository root (default: current directory).')
def clean(repo):
    """Removes the docs/ build directory and generated autoapi files."""
    publish.clean(repo=repo)


@cli.command()
@click.option('--port', default=8000, help='Port to serve the documentation on.')
def test(port):
    """Builds and serves the documentation locally."""
    publish.test(port=port)


@cli.command()
@click.option('--repo', default=None, help='Path to target repository root (default: current directory).')
@click.option('--host', default='127.0.0.1', show_default=True, help='Host interface to bind.')
@click.option('-p', '--port', default=8000, show_default=True, type=int, help='Starting port (advances to next open port if busy).')
@click.option('-b', '--build', 'build_first', is_flag=True, help='Run incremental build before serving (auto-enabled if docs/ is missing).')
@click.option('--no-browser', is_flag=True, help='Do not automatically launch Chrome.')
def serve(repo, host, port, build_first, no_browser):
    """Serves docs/ on the first open port >= 8000 and launches Chrome."""
    publish.serve(
        repo=repo,
        host=host,
        port=port,
        build_first=build_first,
        open_browser=not no_browser,
    )


@cli.command()
@click.option('--repo', default=None, help='Path to target repository root (default: current directory).')
@click.option('--book', default=None, help='Book subdirectory in docsrc/ (auto-detected if omitted).')
@click.option('--output', '-o', default=None, help='Optional output path for the generated .epub file.')
@click.option('--strict/--no-strict', default=True, show_default=True, help='Fail non-zero if EPUB 3 validation reports errors.')
@click.option('--no-epubcheck', is_flag=True, help='Skip external W3C epubcheck even if installed.')
@click.option('--force', is_flag=True, help='Allow building from an uncommitted working tree (marks provenance -dirty).')
@click.option('--json', 'as_json', is_flag=True, help='Emit structured JSON build and validation summary.')
def epub(repo, book, output, strict, no_epubcheck, force, as_json):
    """Builds and validates an EPUB 3 edition for the book subtree in docsrc/."""
    import json

    from .epub_postprocess import check_epub

    if as_json:
        try:
            built = publish.build_epub(
                book=book,
                output=output,
                repo=repo,
                quiet=True,
                strict=False,
                use_epubcheck=not no_epubcheck,
                force=force,
            )
        except RuntimeError as exc:
            click.echo(
                json.dumps(
                    {"ok": False, "repo": repo, "error": str(exc), "built_epubs": [], "validations": []},
                    indent=2,
                )
            )
            raise SystemExit(1) from exc
        validations = [check_epub(p, use_epubcheck=not no_epubcheck) for p in built]
        ok = len(built) > 0 and all(v["ok"] for v in validations)
        click.echo(
            json.dumps(
                {
                    "ok": ok,
                    "repo": repo,
                    "built_epubs": built,
                    "validations": validations,
                },
                indent=2,
            )
        )
        if not built or (strict and not ok):
            raise SystemExit(1)
        return

    try:
        built = publish.build_epub(
            book=book,
            output=output,
            repo=repo,
            strict=strict,
            use_epubcheck=not no_epubcheck,
            force=force,
        )
    except RuntimeError as exc:
        click.echo(f"Error: {exc}", err=True)
        raise SystemExit(1) from exc
    if not built:
        raise SystemExit(1)


@cli.command("epub-check")
@click.argument("paths", nargs=-1, type=click.Path(exists=True))
@click.option("--no-epubcheck", is_flag=True, help="Skip external W3C epubcheck even if installed.")
@click.option("--json", "as_json", is_flag=True, help="Emit structured JSON validation report.")
def epub_check_cmd(paths, no_epubcheck, as_json):
    """Validates one or more EPUB 3 files or directories against Play Books & EPUBCheck rules."""
    import json

    from .epub_postprocess import check_epub, collect_epub_paths

    targets = paths or (".",)
    epub_files = collect_epub_paths(targets)
    if not epub_files:
        if as_json:
            click.echo(json.dumps({"ok": False, "error": "No .epub files found", "epubs": []}, indent=2))
        else:
            click.echo("Error: No .epub files found.", err=True)
        raise SystemExit(1)

    results = [check_epub(p, use_epubcheck=not no_epubcheck) for p in epub_files]
    ok = all(r["ok"] for r in results)

    if as_json:
        click.echo(json.dumps({"ok": ok, "count": len(results), "epubs": results}, indent=2))
        if not ok:
            raise SystemExit(1)
        return

    any_epubcheck = False
    for r in results:
        ec = r["epubcheck"]
        if ec["available"]:
            any_epubcheck = True
        total_errs = len(r["errors"]) + len(ec["errors"])
        mark = "✓" if r["ok"] else "✗"
        size_kb = r["size_bytes"] // 1024
        click.echo(
            f"  {mark} {r['name']} ({size_kb} KB) | "
            f"spine={r['spine_count']} | svg_pages={r['svg_pages']} | "
            f"errors={total_errs} | id={r['identifier'] or 'missing'}"
        )
        for err in r["errors"][:10]:
            click.echo(f"      ! [builtin] {err}")
        for err in ec["errors"][:10]:
            click.echo(f"      ! [epubcheck] {err}")

    if not no_epubcheck and not any_epubcheck:
        click.echo(
            "Note: external W3C epubcheck not installed "
            "(optional second stage; install via `sudo apt install epubcheck` "
            "or ~/.local/share/epubcheck/epubcheck.jar)."
        )
    if not ok:
        raise SystemExit(1)


@cli.command()
def mcp():
    """Launches the Model Context Protocol (MCP) JSON-RPC stdio server for publish."""
    from .mcp_server import run_stdio_jsonrpc
    run_stdio_jsonrpc()



@cli.command()
@click.option('--host', default='127.0.0.1', help='Host interface to bind (default: 127.0.0.1).')
@click.option('--port', default=5050, type=int, help='Port to serve the Folio Review app on (default: 5050).')
@click.option('--root', default=None, help='Path to resources/<edition> or repository root (auto-detected if omitted).')
@click.option('--title', default=None, help='Optional project title override.')
@click.option('--edition', default=None, help='Optional edition label override.')
@click.option('--debug', is_flag=True, help='Enable Flask debug mode.')
def folio(host, port, root, title, edition, debug):
    """Launches the interactive Folio Review & Vetting web application for resources/."""
    from pathlib import Path

    from .folio_review.app import create_app

    root_path = Path(root).resolve() if root else None
    app = create_app(root_dir=root_path, project_title=title, edition_label=edition)
    click.echo(
        f"Starting {app.config['PROJECT_TITLE']} ({app.config['EDITION_LABEL']}) "
        f"Folio Review at http://{host}:{port}"
    )
    app.run(host=host, port=port, debug=debug, use_reloader=True)


@cli.command("folio-links")
@click.option("--repo", default=".", help="Path to target repository root (default: current directory).")
@click.option("--optimize-scans", is_flag=True, help="Losslessly crush 4-digit .png folio scans in resources/.")
@click.option("--grayscale", is_flag=True, help="Convert all 4-digit .png folio scans to 8-bit grayscale when optimizing.")
@click.option("--json", "as_json", is_flag=True, help="Emit structured JSON report.")
def folio_links_cmd(repo, optimize_scans, grayscale, as_json):
    """Audits primary-source .. folio:: and :folio: links (and optionally optimizes scans)."""
    import json
    from dataclasses import asdict
    from pathlib import Path

    from .folio_links import audit_repo_folio_links, optimize_repo_folio_scans

    repo_root = Path(repo).resolve()
    opt_stats = None
    if optimize_scans:
        opt_stats = optimize_repo_folio_scans(repo_root, force_grayscale=grayscale)

    report = audit_repo_folio_links(repo_root)
    payload = asdict(report)
    payload.pop("env", None)
    if opt_stats is not None:
        payload["scan_optimization"] = opt_stats

    if as_json:
        click.echo(json.dumps(payload, indent=2))
        return

    if opt_stats is not None:
        click.echo(
            f"[optimize-scans] checked={opt_stats['files_checked']}, "
            f"rewritten={opt_stats['files_rewritten']}, "
            f"saved={opt_stats['saved_mb']:.2f} MB "
            f"({opt_stats['before_bytes'] / 1048576:.2f} -> {opt_stats['after_bytes'] / 1048576:.2f} MB)"
        )
    click.echo(
        f"[{report.repo}] scans: tracked={report.tracked_scans}, ignored={report.ignored_scans} | "
        f"folio_map={report.folio_map_entries} | "
        f"directives={report.directives_resolved}/{report.directives_total} | "
        f"badges={report.badges_resolved}/{report.badges_total}"
    )
    for u in report.unresolved_directives[:10]:
        click.echo(f"  ! unresolved directive -> {u}")
    for u in report.unresolved_badges[:10]:
        click.echo(f"  ! unresolved badge     -> {u}")
    for s in report.sample_links[:3]:
        click.echo(f"  ✓ sample -> {s}")


@cli.command("social-banner")
@click.option("--repo", default=".", help="Path to target repository root (default: current directory).")
@click.option("--force", is_flag=True, help="Overwrite existing 1200x630 banners in docsrc/_static/social/.")
@click.option("--json", "as_json", is_flag=True, help="Emit structured JSON summary.")
def social_banner_cmd(repo, force, as_json):
    """Generates dedicated 1200x630 sharing-only PNG banners in docsrc/_static/social/."""
    import json

    from .social_meta import generate_repo_social_banners

    res = generate_repo_social_banners(repo, force=force)
    if as_json:
        click.echo(json.dumps(res, indent=2))
        return
    if not res.get("ok"):
        click.echo(f"Error: {res.get('error')}", err=True)
        raise SystemExit(1)
    click.echo(
        f"[{res['repo']}] social-banner: created={len(res['created'])}, skipped={len(res['skipped'])}"
    )
    for c in res["created"]:
        click.echo(f"  + {c}")


@cli.command("folio-ingest")
@click.option("--repo", default=".", help="Path to target repository root (default: current directory).")
@click.option("--pdf", default=None, help="Optional specific PDF path (discovers all PDFs in resources/ if omitted).")
@click.option("--edition", default=None, help="Optional edition directory slug under resources/.")
@click.option("--dpi", default=300, show_default=True, type=int, help="Rendering DPI for <NNNN>.png folio scans.")
@click.option("--preserve-color", is_flag=True, help="Preserve full RGB on color editions (e.g. Byrne 1847).")
@click.option("--vector-svg", is_flag=True, help="Also extract per-page vector SVGs via pdftocairo.")
@click.option("--first-page", default=None, type=int, help="Optional starting page (1-indexed).")
@click.option("--last-page", default=None, type=int, help="Optional ending page (1-indexed).")
@click.option("--force", is_flag=True, help="Re-render existing folio PNGs.")
@click.option("--json", "as_json", is_flag=True, help="Emit structured JSON manifest summary.")
def folio_ingest_cmd(repo, pdf, edition, dpi, preserve_color, vector_svg, first_page, last_page, force, as_json):
    """Renders 300-DPI <NNNN>.png folios, extracts embedded text & graphics, and updates folio_map.json."""
    import json

    from .folio_ingest import ingest_repo_pdfs

    res = ingest_repo_pdfs(
        repo,
        pdf=pdf,
        edition=edition,
        dpi=dpi,
        preserve_color=preserve_color,
        extract_vector_svg=vector_svg,
        first_page=first_page,
        last_page=last_page,
        force=force,
    )
    if as_json:
        click.echo(json.dumps(res, indent=2))
        return
    if not res.get("ok"):
        click.echo(f"Error: {res.get('error')}", err=True)
        raise SystemExit(1)
    for ed in res.get("editions", []):
        click.echo(
            f"[{res['repo']}:{ed.get('edition')}] pages={ed.get('total_pages')} | "
            f"folios={ed.get('folio_png_count')} (+{ed.get('rendered_new_count')} new) | "
            f"text_pages={ed.get('extracted_text_pages')} | "
            f"graphics={ed.get('extracted_graphics_count')}"
        )


@cli.command("audit-book")
@click.option("--repo", default=".", help="Path to target repository root (default: current directory).")
@click.option("--strict", is_flag=True, help="Exit non-zero if any structural issue or advisory gap is found.")
@click.option("--json", "as_json", is_flag=True, help="Emit structured JSON compliance report.")
def audit_book_cmd(repo, strict, as_json):
    """Audits Book Codex hierarchy, English-first tracks, collections, purity, and folio traceability."""
    import json
    from pathlib import Path

    from .book_audit import audit_repo_books

    report = audit_repo_books(Path(repo).resolve())
    if as_json:
        click.echo(json.dumps(report.to_dict(), indent=2))
        if strict and (report.issue_count > 0 or report.advisory_count > 0):
            raise SystemExit(1)
        return

    click.echo(
        f"[{report.repo}] books={len(report.book_roots)} | issues={report.issue_count} | "
        f"advisories={report.advisory_count} | "
        f"non_en_first={len(report.non_english_first_tracks)} | "
        f"legacy_filenames={len(report.legacy_track_filenames)} | "
        f"nested_book_titles={len(report.nested_book_titles)} | "
        f"dup_coll_toc={len(report.duplicate_collection_toctree)} | "
        f"contrived_toc={len(report.contrived_toc_alongside_collection)} | "
        f"dup_apparatus={len(report.duplicated_apparatus)} | "
        f"body_track_lists={len(report.redundant_track_lists_in_body)} | "
        f"split_folio_words={len(report.split_words_across_folios)} | "
        f"folio_parity={len(report.track_folio_parity_mismatches)} | "
        f"non_book_embeds={len(report.non_book_embeds_in_tracks)} | "
        f"missing_summaries={len(report.missing_summaries)} | "
        f"folio_layer_gaps={len(report.folio_layer_gaps)} | "
        f"unlinked_euclid={report.unlinked_euclid_ref_total} | "
        f"missing_excerpts={len(report.missing_card_excerpts)}"
    )
    for item in report.non_english_first_tracks[:5]:
        click.echo(f"  ! non-English-first track -> {item['doc']}: {item['tracks']}")
    for doc in report.nested_book_titles[:5]:
        click.echo(f"  ! nested :book_title:     -> {doc}")
    for doc in report.duplicated_apparatus[:5]:
        click.echo(f"  ! duplicated apparatus    -> {doc}")
    for doc in report.duplicate_collection_toctree[:5]:
        click.echo(f"  ! collection+toctree dup  -> {doc}")
    for doc in report.contrived_toc_alongside_collection[:5]:
        click.echo(f"  ! contrived TOC w/ coll   -> {doc}")
    for doc in report.redundant_track_lists_in_body[:5]:
        click.echo(f"  ! body track list         -> {doc}")
    for doc in report.split_words_across_folios[:5]:
        click.echo(f"  ! split word at folio     -> {doc}")
    for item in report.track_folio_parity_mismatches[:5]:
        click.echo(f"  ! EN/{item['track']} folio mismatch -> {item['unit']}")
    for doc in report.non_book_embeds_in_tracks[:5]:
        click.echo(f"  ! non-book iframe embed   -> {doc}")
    for node in report.missing_summaries[:5]:
        click.echo(f"  ~ missing summary.rst     -> {node}")
    for gap in report.folio_layer_gaps[:5]:
        extras = []
        if gap.get("stub_rst"):
            extras.append(f"stub_rst={gap['stub_rst']}")
        if gap.get("missing_graphic_json"):
            extras.append(f"missing_json={gap['missing_graphic_json']}")
        extra_str = (" " + " ".join(extras)) if extras else ""
        click.echo(
            f"  ~ folio layer gap [{gap['edition']}] -> "
            f"structure_map={gap['has_structure_map']} unmapped={gap['unmapped_scans']} "
            f"missing_rst={gap['missing_rst']} missing_notes={gap['missing_notes']}{extra_str}"
        )
    if strict and (report.issue_count > 0 or report.advisory_count > 0):
        raise SystemExit(1)


@cli.command("audit-content")
@click.option("--repo", default=".", help="Path to target repository root (default: current directory).")
@click.option("--strict", is_flag=True, help="Exit non-zero if any content or table hygiene issue is found.")
@click.option("--json", "as_json", is_flag=True, help="Emit structured JSON report.")
def audit_content_cmd(repo, strict, as_json):
    """Audits rendered HTML for table containment, collection redundancy, and internal process leakage."""
    import json
    from pathlib import Path

    from .content_audit import audit_content_hygiene

    report = audit_content_hygiene(Path(repo).resolve())
    if as_json:
        click.echo(json.dumps(report.to_dict(), indent=2))
        if strict and not report.ok:
            raise SystemExit(1)
        return

    click.echo(
        f"[{report.repo}] html={report.scanned_html} | tables={report.scanned_tables} | "
        f"issues={report.issue_count} | "
        f"unwrapped={len(report.unwrapped_tables)} | "
        f"dup_coll={len(report.tables_duplicating_collection)} | "
        f"manual_idx={len(report.manual_index_tables)} | "
        f"conspectus={len(report.redundant_single_row_conspectus)} | "
        f"folio_audit={len(report.folio_audit_tables)} | "
        f"process_leak={len(report.internal_process_leakage)}"
    )
    for item in report.unwrapped_tables[:5]:
        click.echo(f"  ! unwrapped table       -> {item['page']}")
    for item in report.tables_duplicating_collection[:5]:
        click.echo(f"  ! duplicates collection -> {item['page']} ({item['heading']})")
    for item in report.manual_index_tables[:5]:
        click.echo(f"  ! manual index table    -> {item['page']} ({item['internal_links']} links)")
    for item in report.redundant_single_row_conspectus[:5]:
        click.echo(f"  ! redundant conspectus  -> {item['page']}")
    for page in report.folio_audit_tables[:5]:
        click.echo(f"  ! legacy folio table    -> {page}")
    for item in report.internal_process_leakage[:5]:
        click.echo(f"  ! internal process leak -> {item['page']} ({', '.join(item['signals'])})")
    if strict and not report.ok:
        raise SystemExit(1)


@cli.command("assemble")
@click.option("--repo", default=".", help="Path to target repository root (default: current directory).")
@click.option("--edition", default=None, help="Optional edition slug to assemble (all registered editions if omitted).")
@click.option("--check", is_flag=True, help="Dry-run audit and assembly without writing files.")
@click.option("--notes-only", is_flag=True, help="Refresh provenance tables only when supported by the repo assembler.")
@click.option("--json", "as_json", is_flag=True, help="Emit structured JSON assembly report.")
def assemble_cmd(repo, edition, check, notes_only, as_json):
    """Audits and compiles vetted per-folio transcriptions into Book Codex sources."""
    import json
    from pathlib import Path

    from .folio_assemble import assemble_repo

    res = assemble_repo(
        Path(repo).resolve(),
        edition=edition,
        check=check,
        notes_only=notes_only,
    )
    if as_json:
        click.echo(json.dumps(res, indent=2))
        if not res.get("ok"):
            raise SystemExit(1)
        return

    if res.get("error"):
        click.echo(f"Error: {res['error']}", err=True)
        raise SystemExit(1)

    mode_label = res.get("mode", "assembled").upper()
    for ed in res.get("editions", []):
        audit = ed.get("audit") or {}
        coll_cnt = ed.get("collections_count", len(ed.get("collections") or []))
        coll_str = f"collections={coll_cnt}, " if coll_cnt else ""
        click.echo(
            f"[{mode_label}] {res['repo_name']}:{ed['edition']}: "
            f"{audit.get('content_folios', 0)}/{audit.get('total_scans', 0)} content folios, "
            f"graphics={audit.get('total_graphics', 0)}, "
            f"{coll_str}"
            f"units={ed.get('units_count', 0)}, "
            f"audit_ok={audit.get('ok', False)}"
        )
        for field_name in ("unmapped_scans", "missing_scans", "missing_rst", "missing_notes", "missing_crops", "missing_svgs"):
            missing = audit.get(field_name) or []
            if missing:
                preview = ", ".join(str(x) for x in missing[:8])
                suffix = f" (+{len(missing) - 8} more)" if len(missing) > 8 else ""
                click.echo(f"  ! {field_name} ({len(missing)}): {preview}{suffix}")
    if not res.get("ok"):
        raise SystemExit(1)


@cli.command("folio-compare")
@click.option("--repo", default=".", help="Path to target repository root (default: current directory).")
@click.option("--edition", default=None, help="Optional edition slug under resources/ (e.g. mysterium_cosmographicum).")
@click.option("--folio", default=None, help="Optional 4-digit folio ID filter (e.g. 0026).")
@click.option("--graphic", default=None, help="Optional graphic ID filter (e.g. 0026.g1 or g1).")
@click.option("--out-dir", default=None, help="Directory for 3-panel compare PNGs (defaults to /tmp/publish_folio_compare/<repo>).")
@click.option("--tolerance", default=4, show_default=True, type=int, help="Pixel dilation radius for stroke-to-ink alignment tolerance.")
@click.option("--no-images", is_flag=True, help="Skip writing 3-panel comparison PNGs (metrics only).")
@click.option("--json", "as_json", is_flag=True, help="Emit structured JSON comparison report.")
def folio_compare_cmd(repo, edition, folio, graphic, out_dir, tolerance, no_images, as_json):
    """Compare calibrated .euclid-graphic SVGs against archival scan crops (`<NNNN>.g<k>.png`)."""
    import json
    from pathlib import Path

    from .svg_compare import compare_repo_graphics

    report = compare_repo_graphics(
        Path(repo).resolve(),
        edition=edition,
        folio=folio,
        graphic=graphic,
        out_dir=Path(out_dir).resolve() if out_dir else None,
        tolerance=tolerance,
        render_images=not no_images,
    )
    if as_json:
        click.echo(json.dumps(report, indent=2))
        return

    click.echo(
        f"folio-compare: {report['repo_name']} | matched={report['matched_count']} "
        f"| scan_only={report['scan_only_count']} | avg_svg->scan={report['avg_svg_on_scan_pct']:.1f}% "
        f"| avg_scan->svg={report['avg_scan_covered_pct']:.1f}% | avg_F1={report['avg_f1_score']:.1f}%"
    )
    if report["results"]:
        click.echo("")
        click.echo(
            f"{'Edition':<26} {'Graphic':<10} {'SVG->Scan':>9} {'Scan->SVG':>9} {'F1':>7} {'AspΔ%':>7}  Warnings"
        )
        click.echo("-" * 92)
        for item in report["results"]:
            warns = "; ".join(item["warnings"]) if item["warnings"] else "OK"
            click.echo(
                f"{item['edition']:<26} {item['graphic_id']:<10} "
                f"{item['svg_on_scan_pct']:>8.1f}% {item['scan_covered_pct']:>8.1f}% "
                f"{item['f1_score']:>6.1f}% {item['aspect_diff_pct']:>6.1f}%  {warns}"
            )
    if report["scan_only"]:
        click.echo("")
        click.echo(f"Scan-only crops without .svg ({len(report['scan_only'])}):")
        for s in report["scan_only"]:
            cap = f" — {s['caption']}" if s.get("caption") else ""
            click.echo(f"  * {s['edition']}/{s['graphic_id']} ({s['type']}, publish_png={s['publish_png']}){cap}")
    if report.get("out_dir") and report["matched_count"]:
        click.echo("")
        click.echo(f"Compare composites written to: {report['out_dir']}")



