"""Tests for canonical SVG-vs-scan visual comparison (`publish folio-compare`)."""

from __future__ import annotations

import json
from pathlib import Path

from click.testing import CliRunner
from photon_platform.publish.app import cli
from photon_platform.publish.svg_compare import compare_svg_to_scan
from PIL import Image, ImageDraw


def _make_canonical_svg(
    *,
    x1: int = 20,
    y1: int = 100,
    x2: int = 180,
    y2: int = 100,
    extra_id: str = "seg1",
    include_script: bool = False,
) -> str:
    mx = (x1 + x2) / 2.0
    my = (y1 + y2) / 2.0
    script_block = "<script>window.x = 1;</script>" if include_script else ""
    return f"""<svg xmlns="http://www.w3.org/2000/svg"
     class="geometor-svg euclid-graphic"
     data-coord-space="pixel"
     viewBox="0 0 200 200" width="200" height="200">
  {script_block}
  <g data-layer="graphics" id="graphics">
    <path id="{extra_id}" d="M {x1} {y1} L {mx} {my} L {x2} {y2}"
          fill="none" stroke="var(--geom-fg, #18181b)" stroke-width="4" stroke-linecap="round"/>
  </g>
  <g data-layer="highlights" id="highlights"></g>
  <g data-layer="elements" id="elements"></g>
  <g data-layer="points" id="points">
    <circle cx="{x1}" cy="{y1}" r="3" fill="#18181b"/>
    <circle cx="{x2}" cy="{y2}" r="3" fill="#18181b"/>
  </g>
  <g data-layer="labels" id="labels"></g>
</svg>
"""


def _draw_line_scan(path: Path, *, x1: int = 20, y1: int = 100, x2: int = 180, y2: int = 100) -> None:
    img = Image.new("RGB", (200, 200), (255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.line([(x1, y1), (x2, y2)], fill=(15, 15, 15), width=4)
    draw.ellipse([x1 - 3, y1 - 3, x1 + 3, y1 + 3], fill=(15, 15, 15))
    draw.ellipse([x2 - 3, y2 - 3, x2 + 3, y2 + 3], fill=(15, 15, 15))
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, format="PNG")


def test_aligned_svg_matches_scan_with_zero_warnings(tmp_path: Path) -> None:
    scan_png = tmp_path / "0001.g1.png"
    svg_path = tmp_path / "0001.g1.svg"
    out_png = tmp_path / "compare" / "0001.g1_compare.png"

    _draw_line_scan(scan_png)
    svg_path.write_text(_make_canonical_svg(), encoding="utf-8")

    res = compare_svg_to_scan(
        scan_png,
        svg_path,
        edition="test_book",
        folio="0001",
        graphic_id="0001.g1",
        out_compare_png=out_png,
        tolerance=4,
    )

    assert res.svg_on_scan_pct >= 98.0
    assert res.scan_covered_pct >= 98.0
    assert res.f1_score >= 98.0
    assert res.warnings == []
    assert out_png.is_file()
    with Image.open(out_png) as comp:
        assert comp.width >= 600
        assert comp.height >= 250


def test_mismatched_svg_reports_low_overlap_and_warnings(tmp_path: Path) -> None:
    scan_png = tmp_path / "0002.g1.png"
    svg_path = tmp_path / "0002.g1.svg"

    _draw_line_scan(scan_png, x1=20, y1=40, x2=180, y2=40)
    svg_path.write_text(
        _make_canonical_svg(
            x1=20,
            y1=160,
            x2=180,
            y2=160,
            extra_id="bad:id",
            include_script=True,
        ),
        encoding="utf-8",
    )

    res = compare_svg_to_scan(scan_png, svg_path, tolerance=4)

    assert res.svg_on_scan_pct < 50.0
    assert res.scan_covered_pct < 50.0
    assert any("executable <script>" in w for w in res.warnings)
    assert any("non-NCName colon id" in w for w in res.warnings)


def test_cli_folio_compare_json_reports_pairs_and_scan_only(tmp_path: Path) -> None:
    folios_dir = tmp_path / "resources" / "demo_ed" / "folios"
    folios_dir.mkdir(parents=True)

    _draw_line_scan(folios_dir / "0010.g1.png")
    (folios_dir / "0010.g1.svg").write_text(_make_canonical_svg(), encoding="utf-8")
    _draw_line_scan(folios_dir / "0011.g1.png")
    (folios_dir / "0011.json").write_text(
        json.dumps(
            {
                "graphics": [
                    {
                        "id": "g1",
                        "type": "engraving",
                        "publish_png": True,
                        "caption": "Copperplate engraving without SVG",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    runner = CliRunner()
    result = runner.invoke(
        cli,
        ["folio-compare", "--repo", str(tmp_path), "--no-images", "--json"],
    )

    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    assert payload["ok"] is True
    assert payload["matched_count"] == 1
    assert payload["scan_only_count"] == 1
    assert payload["results"][0]["graphic_id"] == "0010.g1"
    assert payload["results"][0]["svg_on_scan_pct"] >= 98.0
    assert payload["scan_only"][0]["graphic_id"] == "0011.g1"
    assert payload["scan_only"][0]["type"] == "engraving"


def test_aged_grey_paper_scan_normalizes_cleanly(tmp_path: Path) -> None:
    scan_png = tmp_path / "0031.g1.png"
    svg_path = tmp_path / "0031.g1.svg"

    img = Image.new("RGB", (200, 200), (175, 175, 175))
    draw = ImageDraw.Draw(img)
    draw.line([(20, 100), (180, 100)], fill=(15, 15, 15), width=4)
    draw.ellipse([17, 97, 23, 103], fill=(15, 15, 15))
    draw.ellipse([177, 97, 183, 103], fill=(15, 15, 15))
    img.save(scan_png, format="PNG")

    svg_path.write_text(_make_canonical_svg(), encoding="utf-8")

    res = compare_svg_to_scan(scan_png, svg_path, tolerance=4)
    assert res.svg_on_scan_pct >= 98.0
    assert res.scan_covered_pct >= 98.0


def test_diagram_bbox_subregion_isolates_plate_diagram(tmp_path: Path) -> None:
    folios_dir = tmp_path / "resources" / "mysterium" / "folios"
    folios_dir.mkdir(parents=True)

    scan_png = folios_dir / "0026.g1.png"
    svg_path = folios_dir / "0026.g1.svg"

    # Full page (200x320) with extra banner block at y=10..50 outside diagram_bbox [0, 80, 200, 200]
    img = Image.new("RGB", (200, 320), (255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.rectangle([20, 10, 180, 50], fill=(15, 15, 15))
    draw.line([(20, 180), (180, 180)], fill=(15, 15, 15), width=4)
    draw.ellipse([17, 177, 23, 183], fill=(15, 15, 15))
    draw.ellipse([177, 177, 183, 183], fill=(15, 15, 15))
    img.save(scan_png, format="PNG")

    svg_path.write_text(_make_canonical_svg(x1=20, y1=100, x2=180, y2=100), encoding="utf-8")
    (folios_dir / "0026.json").write_text(
        json.dumps(
            {
                "graphics": [
                    {
                        "id": "g1",
                        "type": "plate",
                        "publish_png": True,
                        "diagram_bbox": [0, 80, 200, 200],
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    runner = CliRunner()
    result = runner.invoke(
        cli,
        ["folio-compare", "--repo", str(tmp_path), "--no-images", "--json"],
    )
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    assert payload["matched_count"] == 1
    item = payload["results"][0]
    assert item["diagram_bbox"] == [0, 80, 200, 200]
    assert item["svg_on_scan_pct"] >= 98.0
    assert item["scan_covered_pct"] >= 98.0

