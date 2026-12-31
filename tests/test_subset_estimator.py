"""Tests for FONT-707: Pure-Python Subsetting Impact Estimator."""

from __future__ import annotations

from pathlib import Path

import pytest

from aspose_font import FontLoader, TtfFont
from aspose_font.subset_estimator import estimate_subsetting_impact


def test_estimate_subsetting_impact_returns_ratio_between_0_and_1(roboto: TtfFont, tmp_path: Path):
    """Verify function returns ratio in valid range."""
    input_path = tmp_path / "input.ttf"
    input_path.write_bytes(roboto.to_bytes())

    total = roboto.num_glyphs
    keep_count = int(total * 0.75)
    retained = set(range(keep_count))

    ratio = estimate_subsetting_impact(input_path, retained)

    assert 0.0 <= ratio <= 1.0
    assert ratio == 0.75


def test_estimate_subsetting_impact_empty_set_raises(roboto: TtfFont, tmp_path: Path):
    """Verify ValueError when retained_glyph_ids is empty."""
    input_path = tmp_path / "input.ttf"
    input_path.write_bytes(roboto.to_bytes())

    with pytest.raises(ValueError, match="retained_glyph_ids cannot be empty"):
        estimate_subsetting_impact(input_path, set())


def test_estimate_subsetting_impact_invalid_gid_raises(roboto: TtfFont, tmp_path: Path):
    """Verify ValueError when glyph ID exceeds num_glyphs."""
    input_path = tmp_path / "input.ttf"
    input_path.write_bytes(roboto.to_bytes())

    invalid_gid = roboto.num_glyphs + 100

    with pytest.raises(ValueError, match=f"glyph_id {invalid_gid} is out of range"):
        estimate_subsetting_impact(input_path, {invalid_gid})


def test_estimate_subsetting_impact_all_glyphs_retained(roboto: TtfFont, tmp_path: Path):
    """Verify 1.0 ratio when all glyphs are retained."""
    input_path = tmp_path / "input.ttf"
    input_path.write_bytes(roboto.to_bytes())

    retained = set(range(roboto.num_glyphs))
    ratio = estimate_subsetting_impact(input_path, retained)

    assert ratio == 1.0


def test_estimate_subsetting_impact_one_glyph_retained(roboto: TtfFont, tmp_path: Path):
    """Verify low ratio when only one glyph is retained."""
    input_path = tmp_path / "input.ttf"
    input_path.write_bytes(roboto.to_bytes())

    retained = {0}
    ratio = estimate_subsetting_impact(input_path, retained)

    expected = round(1 / roboto.num_glyphs, 2)
    assert ratio == expected


def test_estimate_subsetting_impact_uses_pathlib_path(roboto_path: Path):
    """Verify function accepts pathlib.Path argument."""
    font = FontLoader.open(roboto_path)
    retained = set(range(min(10, font.num_glyphs)))

    ratio = estimate_subsetting_impact(roboto_path, retained)
    assert 0.0 <= ratio <= 1.0


def test_estimate_subsetting_impact_rounds_to_two_decimal_places(roboto: TtfFont, tmp_path: Path):
    """Verify result is rounded to exactly 2 decimal places."""
    input_path = tmp_path / "input.ttf"
    input_path.write_bytes(roboto.to_bytes())

    total_glyphs = roboto.num_glyphs
    retained_count = int(total_glyphs * 0.15)
    retained = set(range(retained_count))
    ratio = estimate_subsetting_impact(input_path, retained)

    expected = round(retained_count / total_glyphs, 2)
    assert ratio == expected


def test_estimate_subsetting_impact_negative_gid_raises(roboto: TtfFont, tmp_path: Path):
    """Verify ValueError when glyph ID is negative."""
    input_path = tmp_path / "input.ttf"
    input_path.write_bytes(roboto.to_bytes())

    with pytest.raises(ValueError, match="glyph_id -1 is out of range"):
        estimate_subsetting_impact(input_path, {-1})
