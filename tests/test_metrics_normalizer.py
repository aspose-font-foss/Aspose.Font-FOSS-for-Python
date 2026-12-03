"""Tests for VerticalMetricsNormalizer (FONT-587)."""

from __future__ import annotations

from pathlib import Path

import pytest

from aspose_font import FontLoader
from aspose_font._types import (
    CurveTo,
    LineTo,
    MoveTo,
    QuadraticTo,
)
from aspose_font.metrics_normalizer import VerticalMetricsNormalizer


def _get_testdata_dir() -> Path:
    return Path(__file__).resolve().parents[1] / "testdata"


def _load_test_font() -> FontLoader:
    test_font_path = _get_testdata_dir() / "Roboto-VariableFont_wdth,wght.ttf"
    return FontLoader.open(test_font_path)


def test_normalizer_calculates_extrema_from_glyphs() -> None:
    font = _load_test_font()

    _ = font.metrics.ascender
    _ = font.metrics.descender
    _ = font.metrics.line_gap

    normalizer = VerticalMetricsNormalizer()
    normalizer.normalize(font)

    glyph_accessor = font.glyph_accessor
    glyph_ids = glyph_accessor.get_all_glyph_ids()

    all_y_min_vals: list[float] = []
    all_y_max_vals: list[float] = []

    for gid in glyph_ids:
        glyph = glyph_accessor.get_glyph_by_id(gid)
        if glyph.path is not None:
            for cmd in glyph.path:
                if isinstance(cmd, (MoveTo, LineTo, QuadraticTo)):
                    all_y_min_vals.append(cmd.y)
                    all_y_max_vals.append(cmd.y)
                elif isinstance(cmd, CurveTo):
                    all_y_min_vals.append(cmd.y)
                    all_y_max_vals.append(cmd.y)
                    all_y_min_vals.append(cmd.y1)
                    all_y_max_vals.append(cmd.y1)
                    all_y_min_vals.append(cmd.y2)
                    all_y_max_vals.append(cmd.y2)

    global_y_min = min(all_y_min_vals)
    global_y_max = max(all_y_max_vals)

    new_ascender = int(round(global_y_max))
    new_descender = int(round(global_y_min))

    assert font.metrics.ascender == new_ascender
    assert font.metrics.descender == new_descender
    assert font.metrics.line_gap == 0


def test_normalizer_updates_os2_table() -> None:
    font = _load_test_font()

    original_ascender = font.metrics.ascender
    original_descender = font.metrics.descender

    normalizer = VerticalMetricsNormalizer()
    normalizer.normalize(font)

    assert font.metrics.ascender != original_ascender
    assert font.metrics.descender != original_descender

    assert font.metrics.ascender >= original_ascender
    assert font.metrics.descender <= original_descender


def test_normalizer_updates_hhea_table() -> None:
    font = _load_test_font()

    original_hhea = font.ttf_tables.hhea
    if original_hhea is None:
        pytest.skip("Font has no hhea table")

    _ = original_hhea.ascender
    _ = original_hhea.descender

    normalizer = VerticalMetricsNormalizer()
    normalizer.normalize(font)

    hhea = font.ttf_tables.hhea
    assert hhea is not None
    assert hhea.ascender == font.metrics.ascender
    assert hhea.descender == font.metrics.descender
    assert hhea.line_gap == 0


def test_normalizer_handles_empty_glyphs() -> None:
    font = _load_test_font()

    glyph_accessor = font.glyph_accessor
    glyph_ids = glyph_accessor.get_all_glyph_ids()

    glyphs_with_paths = 0
    for gid in glyph_ids:
        glyph = glyph_accessor.get_glyph_by_id(gid)
        if glyph.path is not None:
            glyphs_with_paths += 1

    if glyphs_with_paths == 0:
        pytest.skip("No glyphs have paths to test")

    normalizer = VerticalMetricsNormalizer()
    normalizer.normalize(font)

    assert font.metrics.ascender is not None
    assert font.metrics.descender is not None
    assert font.metrics.line_gap == 0


def test_normalizer_idempotent() -> None:
    font = _load_test_font()

    normalizer = VerticalMetricsNormalizer()
    normalizer.normalize(font)

    ascender_after_first = font.metrics.ascender
    descender_after_first = font.metrics.descender
    line_gap_after_first = font.metrics.line_gap

    normalizer.normalize(font)

    assert font.metrics.ascender == ascender_after_first
    assert font.metrics.descender == descender_after_first
    assert font.metrics.line_gap == line_gap_after_first


def test_normalizer_raises_not_implemented_for_cff() -> None:
    test_font_path = _get_testdata_dir() / "OpenSans-Regular.cff"
    font = FontLoader.open(test_font_path)

    normalizer = VerticalMetricsNormalizer()

    with pytest.raises(NotImplementedError, match="CFF font"):
        normalizer.normalize(font)
