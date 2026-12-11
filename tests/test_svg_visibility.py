"""Tests for inline SVG dimension injection, attribute normalization, and scoped style preservation."""

from pathlib import Path

from photon_platform.publish.images.directive import prepare_inline_svg


def test_widthless_viewbox_injects_pixel_dimensions_and_scopes_dark_media(tmp_path: Path) -> None:
    svg_file = tmp_path / "06-tran.svg"
    svg_file.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" class="euclid-graphic" viewBox="0 0 680 480">\n'
        "  <style>\n"
        "    .euclid-graphic .svg-bg { fill: none; }\n"
        "    .euclid-graphic .geom-segment.golden-major { stroke: #d4af37; stroke-width: 4.3; }\n"
        "    @media (prefers-color-scheme: dark) {\n"
        "      .euclid-graphic .geom-segment.golden-major { stroke: #f5c542; }\n"
        "    }\n"
        "  </style>\n"
        '  <rect class="svg-bg" x="0" y="0" width="680" height="480" fill="none" />\n'
        '  <path class="geom-segment golden-major" d="M 10 10 L 100 100" id="p1" data-ref="OF" />\n'
        "</svg>\n",
        encoding="utf-8",
    )

    out = prepare_inline_svg(svg_file, as_thumbnail=False)
    assert out is not None
    assert 'width="680"' in out
    assert 'height="480"' in out
    assert out.split(">", 1)[0].count("class=") == 1
    assert 'class="svg-bg"' not in out
    assert "data-svg-scope=" in out
    assert ".geom-segment.golden-major { stroke: #d4af37; stroke-width: 4.3 }" in out
    assert 'body:not(.light-mode):not([data-theme="light"]) svg[data-svg-scope=' in out


def test_model_space_viewbox_scales_and_deduplicates_thumbnail_classes(tmp_path: Path) -> None:
    svg_file = tmp_path / "w-01.svg"
    svg_file.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" id="root-w01" class="wildberger-diagram" viewBox="-1.0800 -8.0800 8.1600 8.1600">\n'
        "  <style>\n"
        "    svg.wildberger-diagram { background-color: #111318; border: 1px solid #2e3440; width: 100%; max-height: 560px; }\n"
        "    .Line, .Segment { stroke: #9aa5b4; stroke-width: 1.3px; fill: none; }\n"
        "    @media (prefers-color-scheme: light) {\n"
        "      svg.wildberger-diagram { background-color: #fbfbfd; }\n"
        "      svg.wildberger-diagram .Line { stroke: #4c566a; }\n"
        "    }\n"
        "  </style>\n"
        '  <line class="Line" id="l1" x1="0" y1="0" x2="5" y2="-5" />\n'
        "</svg>\n",
        encoding="utf-8",
    )

    thumb = prepare_inline_svg(svg_file, as_thumbnail=True)
    assert thumb is not None
    open_tag = thumb.split(">", 1)[0] + ">"
    assert open_tag.count("class=") == 1
    assert 'class="euclid-graphic euclid-thumbnail wildberger-diagram"' in open_tag
    assert 'id="root-w01"' not in open_tag
    assert 'id="l1"' not in thumb
    assert 'width="600"' in open_tag
    assert 'height="600"' in open_tag
    assert "background-color" not in thumb
    assert ".Line" in thumb
    assert "body.light-mode svg[data-svg-scope=" in thumb


def test_root_custom_vars_preserved_while_global_theme_vars_stripped(tmp_path: Path) -> None:
    svg_file = tmp_path / "fig_conics.svg"
    svg_file.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 360" width="760" height="360" class="euclid-graphic">\n'
        "  <style>\n"
        "    :root { --geom-fg: #18181b; --geom-bg: #ffffff; --geom-hyper: #2563eb; }\n"
        "    @media (prefers-color-scheme: dark) {\n"
        "      :root { --geom-fg: #e4ded5; --geom-hyper: #60a5fa; }\n"
        "    }\n"
        "    .geom-hyper-line { stroke: var(--geom-hyper); fill: none; }\n"
        "  </style>\n"
        '  <path class="geom-hyper-line" d="M 0 0 L 100 50" />\n'
        "</svg>\n",
        encoding="utf-8",
    )

    out = prepare_inline_svg(svg_file)
    assert out is not None
    assert "--geom-fg:" not in out
    assert "--geom-bg:" not in out
    assert "--geom-hyper: #2563eb" in out
    assert "--geom-hyper: #60a5fa" in out
    assert ".geom-hyper-line" in out


def test_legacy_light_only_boilerplate_style_is_stripped(tmp_path: Path) -> None:
    svg_file = tmp_path / "hero.svg"
    svg_file.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 420 280" width="420" height="280" class="euclid-graphic">\n'
        "  <style>\n"
        "    .euclid-graphic { background-color: #ffffff; font-weight: 700; }\n"
        "    .geom-line { stroke: #18181b; stroke-width: 1.8; fill: none; }\n"
        "    [data-ref]:hover, .highlight { stroke: #c88a1e !important; }\n"
        "  </style>\n"
        '  <line class="geom-line" x1="0" y1="0" x2="100" y2="100" />\n'
        "</svg>\n",
        encoding="utf-8",
    )

    out = prepare_inline_svg(svg_file)
    assert out is not None
    assert "<style>" not in out
    assert "data-svg-scope=" not in out
    assert "#18181b" not in out


def test_custom_classes_without_media_are_preserved(tmp_path: Path) -> None:
    svg_file = tmp_path / "sieve.svg"
    svg_file.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" class="euclid-graphic" viewBox="0 0 820 474">\n'
        "  <style>\n"
        "    .euclid-graphic .blue-line { stroke: #6ba9d8; stroke-width: 2.0; fill: none; }\n"
        "    .euclid-graphic .card-accent { fill: #202026; stroke: #e2b553; }\n"
        "  </style>\n"
        '  <path class="blue-line" d="M 10 10 Q 50 30 90 10" />\n'
        "</svg>\n",
        encoding="utf-8",
    )

    out = prepare_inline_svg(svg_file)
    assert out is not None
    assert 'width="820"' in out
    assert 'height="474"' in out
    assert ".blue-line" in out
    assert ".card-accent" in out


def test_sass_compiles_geometor_svg_selectors() -> None:
    import sass

    scss_path = (
        Path(__file__).resolve().parents[1]
        / "src"
        / "photon_platform"
        / "publish"
        / "themes"
        / "foundation"
        / "static"
        / "scss"
        / "styles.scss"
    )
    css = sass.compile(filename=str(scss_path), output_style="expanded")
    assert "figure.photon-svg svg:not([width])" in css
    assert ".geom-segment" in css
    assert ".geom-accent-line" in css
    assert ".geom-assert-line" in css
    assert ".geom-hyper-line" in css
    assert ".geom-rose-line" in css
    assert ".geom-polygon-rose" in css
    assert ".geom-point-rose" in css
    assert ".geom-label-hyper" in css
    assert ".geom-label-rose" in css


def test_explorer_canonical_assets_byte_parity() -> None:
    """Ensure Publish's bundled GeometorStage/CSS/MathJax assets match Explorer byte-for-byte."""
    publish_static = (
        Path(__file__).resolve().parents[1]
        / "src"
        / "photon_platform"
        / "publish"
        / "themes"
        / "foundation"
        / "static"
    )
    explorer_static = Path("/home/phi/PROJECTS/geometor/explorer/src/geometor/explorer/static")
    pairs = [
        ("css/geometor-svg.css", "css/geometor-svg.css"),
        ("js/geometor-stage.js", "js/geometor-stage.js"),
        ("js/geometor-math.js", "js/geometor-math.js"),
    ]
    for pub_rel, exp_rel in pairs:
        pub_file = publish_static / pub_rel
        assert pub_file.is_file(), f"Missing canonical Publish asset: {pub_file}"
        exp_file = explorer_static / exp_rel
        if exp_file.is_file():
            assert pub_file.read_bytes() == exp_file.read_bytes(), (
                f"Asset drift detected between {pub_file} and {exp_file}"
            )


def test_canonical_geometor_svg_strips_duplicate_stylesheet_and_thumbnail_json(tmp_path: Path) -> None:
    svg_file = tmp_path / "vesica.svg"
    svg_file.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" class="geometor-svg euclid-graphic" '
        'viewBox="-2 -2 4 4" data-coord-space="math">\n'
        "  <style>\n"
        "    /* GEOMETOR Canonical Geometric SVG Stylesheet (geometor-svg.css) */\n"
        "    .geometor-svg { background-color: var(--geom-canvas-bg); }\n"
        "  </style>\n"
        '  <g data-layer="graphics" id="graphics"></g>\n'
        '  <g data-layer="highlights" id="highlights"><circle class="highlight-point" cx="0" cy="0" r="0.1"/></g>\n'
        '  <g data-layer="elements" id="elements"><line data-line-p0="0,0" data-line-dir="1,0" x1="-2" y1="0" x2="2" y2="0"/></g>\n'
        '  <script type="application/json" class="geometor-model-data">{"name":"vesica"}</script>\n'
        "</svg>\n",
        encoding="utf-8",
    )

    full = prepare_inline_svg(svg_file, as_thumbnail=False)
    assert full is not None
    assert "<style>" not in full
    assert 'data-coord-space="math"' in full
    assert 'data-line-p0="0,0"' in full
    assert "geometor-model-data" in full

    thumb = prepare_inline_svg(svg_file, as_thumbnail=True)
    assert thumb is not None
    assert "highlight-point" not in thumb
    assert "geometor-model-data" not in thumb


def test_folio_review_serves_canonical_theme_assets(tmp_path: Path) -> None:
    from photon_platform.publish.folio_review.app import create_app

    (tmp_path / "vol1").mkdir()
    app = create_app(root_dir=tmp_path)
    app.config["TESTING"] = True
    with app.test_client() as client:
        for asset in (
            "/theme-static/css/geometor-svg.css",
            "/theme-static/js/geometor-stage.js",
            "/theme-static/js/geometor-math.js",
            "/theme-static/js/geometor_interactive.js",
        ):
            resp = client.get(asset)
            assert resp.status_code == 200, f"Failed to serve {asset}"
            assert len(resp.data) > 100


def test_geometor_svg_css_does_not_clobber_descendant_light_tokens() -> None:
    """Dark defaults stay on theme ancestors so body.light-mode cascades into SVGs."""
    css_path = (
        Path(__file__).resolve().parents[1]
        / "src"
        / "photon_platform"
        / "publish"
        / "themes"
        / "foundation"
        / "static"
        / "css"
        / "geometor-svg.css"
    )
    css = css_path.read_text(encoding="utf-8")
    first_block = css.split("{", 1)[0]
    assert ".geometor-svg" not in first_block
    assert "svg.euclid-graphic" not in first_block
    assert ".geometor-stage" not in first_block
    for tok in ("--geom-primary:", "--geom-text:", "--geom-label:", "--geom-point-fill:"):
        assert css.count(tok) >= 5


def test_prepare_inline_svg_strips_euler_lockouts_preserves_custom_vars(tmp_path: Path) -> None:
    """Root --geom-label/--geom-point-fill/--geom-muted lockouts are stripped cleanly."""
    svg_file = tmp_path / "euler_sample.svg"
    svg_file.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" class="geometor-svg euclid-graphic" '
        'data-coord-space="pixel" viewBox="0 0 675 555">\n'
        "  <style>\n"
        "    .geometor-svg {\n"
        "      --geom-fg: #1c1917;\n"
        "      --geom-muted: #57534e;\n"
        "      --geom-label: #1c1917;\n"
        "      --geom-point-fill: #1c1917;\n"
        "      --geom-hyper: #2563eb;\n"
        "    }\n"
        "    @media (prefers-color-scheme: dark) {\n"
        "      .geometor-svg { --geom-label: #e0e0e0; --geom-hyper: #60a5fa; }\n"
        "    }\n"
        "    .geom-segment { fill: none; stroke: var(--geom-fg); }\n"
        "    .custom-hyper { stroke: var(--geom-hyper); }\n"
        "  </style>\n"
        '  <path class="geom-segment" d="M 10 10 L 100 100" />\n'
        '  <path class="custom-hyper" d="M 10 100 L 100 10" />\n'
        "</svg>\n",
        encoding="utf-8",
    )

    out = prepare_inline_svg(svg_file, as_thumbnail=False)
    assert out is not None
    assert "--geom-fg:" not in out
    assert "--geom-muted:" not in out
    assert "--geom-label:" not in out
    assert "--geom-point-fill:" not in out
    assert "--geom-hyper: #2563eb" in out
    assert "--geom-hyper: #60a5fa" in out


def test_epub_css_defines_currentcolor_svg_rules() -> None:
    """epub.css avoids --geom-* variables so reader sanitizers cannot blank SVG strokes."""
    epub_css = (
        Path(__file__).resolve().parents[1]
        / "src"
        / "photon_platform"
        / "publish"
        / "themes"
        / "foundation"
        / "static"
        / "css"
        / "epub.css"
    ).read_text(encoding="utf-8")
    assert "svg.euclid-graphic" in epub_css
    assert "color: inherit;" in epub_css
    assert ".geom-overlay" in epub_css
    assert "display: none;" in epub_css
    assert "--geom-" not in epub_css
    assert "var(" not in epub_css


def test_prepare_inline_svg_unwraps_cdata_before_scoping(tmp_path: Path) -> None:
    """CDATA blocks inside SVG <style> must unwrap cleanly so XHTML EPUB XML stays well-formed."""
    import xml.etree.ElementTree as ET

    svg_file = tmp_path / "cdata_sample.svg"
    svg_file.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" class="geometor-svg euclid-graphic" '
        'data-coord-space="pixel" viewBox="0 0 200 200">\n'
        "  <style><![CDATA[\n"
        "    :root { --geom-hyper: #2563eb; }\n"
        "    .geom-segment { fill: none; stroke: var(--geom-hyper); }\n"
        "  ]]></style>\n"
        '  <path class="geom-segment" d="M 10 10 L 100 100" />\n'
        "</svg>\n",
        encoding="utf-8",
    )

    out = prepare_inline_svg(svg_file, as_thumbnail=False)
    assert out is not None
    assert "<![CDATA[" not in out
    assert "]]>" not in out
    assert "svg[data-svg-scope=" in out
    assert "--geom-hyper: #2563eb" in out
    ET.fromstring(out)

