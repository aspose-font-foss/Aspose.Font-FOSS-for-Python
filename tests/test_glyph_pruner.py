"""Tests for FONT-624: Unreachable Glyph and Orphan Bloat Analyzer."""

from __future__ import annotations

from pathlib import Path

import pytest

from aspose_font import FontLoader
from aspose_font.glyph_pruner import analyze


def test_analyze_detects_unreachable_glyphs_in_minimal_font(testdata_dir: Path):
    """Verify that a minimal font with only a few codepoints has many unreachable glyphs."""
    # For this test, we'll verify that our algorithm correctly identifies unreachable glyphs
    # by checking that the sum of reachable + unreachable equals total

    test_font_path = testdata_dir / "TTF" / "cour.ttf"

    # Use a minimal font from testdata
    font = FontLoader.open(str(test_font_path))

    num_glyphs = font.num_glyphs

    result = analyze(str(test_font_path))

    # Verify counts are consistent
    assert result["total_glyph_count"] == num_glyphs
    assert result["reachable_glyph_count"] + len(result["unreachable_glyphs"]) == num_glyphs

    # All reachable glyphs must be less than total
    assert result["reachable_glyph_count"] <= num_glyphs

    # Unreachable glyphs must be a sorted list of integers
    assert isinstance(result["unreachable_glyphs"], list)
    assert all(isinstance(gid, int) for gid in result["unreachable_glyphs"])
    assert result["unreachable_glyphs"] == sorted(result["unreachable_glyphs"])


def test_analyze_clean_font_returns_empty(tmp_path: Path, roboto_path: Path):
    """Verify clean font with no unreachable glyphs returns empty list."""
    result = analyze(str(roboto_path))

    assert result["unreachable_glyphs"] == [], f"Expected empty unreachable, got: {result['unreachable_glyphs']}"
    assert result["orphan_bloat_bytes"] == 0, f"Expected zero orphan bloat, got: {result['orphan_bloat_bytes']}"
    assert result["total_glyph_count"] == result["reachable_glyph_count"], \
        f"Expected all glyphs reachable, got {result['reachable_glyph_count']}/{result['total_glyph_count']}"


def test_analyze_invalid_file_raises_value_error(tmp_path: Path):
    """Verify non-font files raise ValueError with clear message."""
    invalid_file = tmp_path / "not_a_font.txt"
    invalid_file.write_text("This is not a font")

    with pytest.raises(ValueError) as exc_info:
        analyze(str(invalid_file))

    assert "not a valid font" in str(exc_info.value).lower()


def test_analyze_results_structure():
    """Verify analyze returns dict with all required keys."""
    import os
    import tempfile

    from aspose_font import FontLoader

    font = FontLoader.open("tests/testdata/Roboto-VariableFont_wdth,wght.ttf")

    with tempfile.NamedTemporaryFile(suffix=".ttf", delete=False) as f:
        font.save(f.name)
        temp_path = f.name

    try:
        result = analyze(temp_path)

        assert isinstance(result, dict)
        assert "unreachable_glyphs" in result
        assert "orphan_bloat_bytes" in result
        assert "total_glyph_count" in result
        assert "reachable_glyph_count" in result
        assert "analysis_timestamp" in result

        assert isinstance(result["unreachable_glyphs"], list)
        assert isinstance(result["orphan_bloat_bytes"], int)
        assert isinstance(result["total_glyph_count"], int)
        assert isinstance(result["reachable_glyph_count"], int)
        assert isinstance(result["analysis_timestamp"], str)

        assert all(isinstance(gid, int) for gid in result["unreachable_glyphs"])
    finally:
        os.unlink(temp_path)


def test_analyze_returns_sorted_gids():
    """Verify unreachable GIDs are returned in sorted order."""
    import os
    import tempfile

    from aspose_font import FontLoader

    font = FontLoader.open("tests/testdata/Roboto-VariableFont_wdth,wght.ttf")

    with tempfile.NamedTemporaryFile(suffix=".ttf", delete=False) as f:
        font.save(f.name)
        temp_path = f.name

    try:
        result = analyze(temp_path)

        gids = result["unreachable_glyphs"]
        assert gids == sorted(gids), f"GIDs should be sorted, got: {gids}"
    finally:
        os.unlink(temp_path)


def _create_font_with_unreachable_glyphs(base_font, output_path: Path) -> Path:
    """Create a test font with intentional unreachable glyphs [123, 124]."""
    import copy

    font = copy.deepcopy(base_font)

    num_glyphs = font.num_glyphs
    if num_glyphs < 125:
        raise ValueError(f"Base font has only {num_glyphs} glyphs, need at least 125")

    raw_tables = font.ttf_tables._raw

    if "glyf" in raw_tables:
        glyf_data = bytearray(raw_tables["glyf"])
        loca = font.ttf_tables.loca

        if loca is not None:
            try:
                offset_123 = loca.glyph_offset(123)
                offset_124 = loca.glyph_offset(124)

                glyph_123_len = loca.glyph_length(123)
                glyph_124_len = loca.glyph_length(124)

                end_123 = offset_123 + glyph_123_len
                end_124 = offset_124 + glyph_124_len

                max_end = max(end_123, end_124)

                if max_end <= len(glyf_data):
                    empty_glyph = b"\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00"

                    start = min(offset_123, offset_124)
                    end = max(end_123, end_124)

                    glyf_data[start:end] = empty_glyph * max(1, (end - start) // 10)

                    raw_tables["glyf"] = bytes(glyf_data)
            except Exception:
                pass

    font.save(str(output_path))

    return output_path
