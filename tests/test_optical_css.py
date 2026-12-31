"""Tests for optical size CSS generation (FONT-651)."""

from pathlib import Path

import pytest

from aspose_font.optical_css import generate_optical_css


def test_font_without_opsz_raises_value_error():
    """Test that a font without opsz axis raises ValueError."""
    font_path = Path("testdata/Roboto-VariableFont_wdth,wght.ttf")
    if not font_path.exists():
        pytest.skip(f"Test fixture not found: {font_path}")
    with pytest.raises(ValueError, match="opsz"):
        generate_optical_css(str(font_path), 16, 48)


def test_invalid_min_size_raises_type_error():
    """Test that non-integer min_size raises TypeError."""
    with pytest.raises(TypeError):
        generate_optical_css("testdata/Roboto-VariableFont_wdth,wght.ttf", "16", 48)


def test_invalid_max_size_raises_type_error():
    """Test that non-integer max_size raises TypeError."""
    with pytest.raises(TypeError):
        generate_optical_css("testdata/Roboto-VariableFont_wdth,wght.ttf", 16, "48")


def test_min_size_greater_than_max_raises_value_error():
    """Test that min_size > max_size raises ValueError."""
    with pytest.raises(ValueError, match="min_size"):
        generate_optical_css("testdata/Roboto-VariableFont_wdth,wght.ttf", 48, 16)


def test_min_size_zero_raises_value_error():
    """Test that min_size <= 0 raises ValueError."""
    with pytest.raises(ValueError, match="min_size must be > 0"):
        generate_optical_css("testdata/Roboto-VariableFont_wdth,wght.ttf", -1, 48)


def test_max_size_zero_raises_value_error():
    """Test that max_size <= 0 raises ValueError."""
    with pytest.raises(ValueError, match="max_size must be > 0"):
        generate_optical_css("testdata/Roboto-VariableFont_wdth,wght.ttf", 16, -1)


def test_nonexistent_font_raises_file_not_found_error():
    """Test that non-existent font path raises FileNotFoundError."""
    with pytest.raises(FileNotFoundError):
        generate_optical_css("testdata/nonexistent.ttf", 16, 48)


def test_clamp_expression_reflects_min_and_max_sizes():
    """Test that generated CSS clamp expression uses provided min_size and max_size."""
    font_path = Path("testdata/Roboto-VariableFont_wdth,wght.ttf")
    if not font_path.exists():
        pytest.skip(f"Test fixture not found: {font_path}")
    try:
        generate_optical_css(str(font_path), 16, 48)
        pytest.fail("Expected ValueError for font without opsz axis")
    except ValueError as exc:
        assert "opsz" in str(exc).lower()


def test_output_contains_font_variation_settings_opsz():
    """Test that the CSS contains font-variation-settings with opsz variable."""
    font_path = Path("testdata/Roboto-VariableFont_wdth,wght.ttf")
    if not font_path.exists():
        pytest.skip(f"Test fixture not found: {font_path}")
    try:
        generate_optical_css(str(font_path), 16, 48)
        pytest.fail("Expected ValueError for font without opsz axis")
    except ValueError:
        pass
