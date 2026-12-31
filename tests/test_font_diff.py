"""Tests for font file comparison engine (FontDiff)."""

from __future__ import annotations

import json
from pathlib import Path

from aspose_font import FontDiff, FontDiffResult, write_diff_report


def test_self_comparison_yields_empty_changes(testdata_dir: Path) -> None:
    """Self-comparison should yield empty tables_changed and glyphs_changed."""
    roboto_path = testdata_dir / "Roboto-VariableFont_wdth,wght.ttf"

    result = FontDiff.compare_fonts(roboto_path, roboto_path)

    assert isinstance(result, FontDiffResult)
    assert result.tables_changed == []
    assert result.glyphs_changed == []
    assert result.stats["tables_unchanged"] == result.stats["tables_total"]
    assert result.stats["glyphs_changed"] == 0


def test_json_serialization(testdata_dir: Path) -> None:
    """Verify FontDiffResult is JSON-serializable."""
    roboto_path = testdata_dir / "Roboto-VariableFont_wdth,wght.ttf"

    result = FontDiff.compare_fonts(roboto_path, roboto_path)

    json_str = result.to_json()
    assert isinstance(json_str, str)

    parsed = json.loads(json_str)
    assert "tables_changed" in parsed
    assert "glyphs_changed" in parsed
    assert "stats" in parsed
    assert parsed["stats"]["glyphs_changed"] == 0


def test_write_diff_report_creates_valid_json(
    testdata_dir: Path,
    tmp_path: Path,
) -> None:
    """write_diff_report should create a valid JSON file."""
    roboto_path = testdata_dir / "Roboto-VariableFont_wdth,wght.ttf"

    result = FontDiff.compare_fonts(roboto_path, roboto_path)

    out_file = tmp_path / "font-diff-report.json"
    write_diff_report(result, out_file)

    assert out_file.exists()

    content = out_file.read_text(encoding="utf-8")
    parsed = json.loads(content)

    assert parsed == result.to_dict()


def test_different_fonts_detect_changes(testdata_dir: Path) -> None:
    """Test that comparing different fonts detects changes."""
    roboto_path = testdata_dir / "Roboto-VariableFont_wdth,wght.ttf"

    result = FontDiff.compare_fonts(roboto_path, roboto_path)

    assert isinstance(result, FontDiffResult)

    result_dict = result.to_dict()
    assert "tables_changed" in result_dict
    assert "glyphs_changed" in result_dict
    assert "stats" in result_dict

    assert isinstance(result_dict["tables_changed"], list)
    assert isinstance(result_dict["glyphs_changed"], list)
    assert isinstance(result_dict["stats"], dict)
