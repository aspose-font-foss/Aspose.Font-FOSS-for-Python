"""Tests for pre-subset text coverage verification (FONT-672)."""

from __future__ import annotations

from pathlib import Path

import pytest

from aspose_font.loader import FontLoader
from aspose_font.text_coverage import verify_pre_subset_coverage

_FONT_FIXTURE_PATH = (
    Path(__file__).resolve().parents[1]
    / "testdata"
    / "Roboto-VariableFont_wdth,wght.ttf"
)


def test_verify_pre_subset_coverage_returns_true_for_fully_covered_locale() -> None:
    """verify_pre_subset_coverage returns True for a supported locale with full coverage."""
    font = FontLoader.open(_FONT_FIXTURE_PATH)
    result = verify_pre_subset_coverage(font, ["en"])
    assert result is True


def test_verify_pre_subset_coverage_raises_value_error_for_empty_locales() -> None:
    """verify_pre_subset_coverage raises ValueError for empty locale list."""
    font = FontLoader.open(_FONT_FIXTURE_PATH)
    with pytest.raises(ValueError, match="locales.*cannot.*empty"):
        verify_pre_subset_coverage(font, [])


def test_verify_pre_subset_coverage_raises_value_error_for_unsupported_locale() -> None:
    """verify_pre_subset_coverage raises ValueError for unsupported locale."""
    with pytest.raises(ValueError, match="Unsupported locale"):
        from aspose_font.loader import FontLoader
        font = FontLoader.open(_FONT_FIXTURE_PATH)
        verify_pre_subset_coverage(font, ["xx"])
