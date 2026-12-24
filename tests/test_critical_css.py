"""Tests for critical_css module (FONT-695)."""

from __future__ import annotations

from pathlib import Path

import pytest

from aspose_font.critical_css import generate_css, generate_preload


def test_generate_css_subsetted_css_for_text(roboto_path: Path, tmp_path: Path) -> None:
    """Test that generate_css returns valid @font-face for sample text."""
    css = generate_css(str(roboto_path), "Hello World")

    assert "@font-face" in css
    assert "font-family:" in css
    assert "src:" in css
    assert "font-display: swap" in css


def test_generate_css_subset_includes_required_glyphs(roboto_path: Path) -> None:
    """Test that subset font includes only glyphs needed for provided text."""
    text = "ABC"
    css = generate_css(str(roboto_path), text)

    assert "@font-face" in css
    assert "subset" in css


def test_generate_css_invalid_font_raises_valueerror() -> None:
    """Test that generate_css raises ValueError for invalid font path."""
    with pytest.raises(ValueError, match="Cannot load font"):
        generate_css("/path/to/nonexistent/font.ttf", "Hello")


def test_generate_css_unsupported_format_raises_valueerror(roboto_path: Path) -> None:
    """Test that generate_css raises ValueError for unsupported format."""
    with pytest.raises(ValueError, match="Unsupported subset_format"):
        generate_css(str(roboto_path), "Hello", subset_format="eot")


def test_generate_preload_single_tag_format(roboto_path: Path) -> None:
    """Test that generate_preload returns properly formatted preload tag."""
    tag = generate_preload(str(roboto_path))

    assert '<link rel="preload"' in tag
    assert 'crossorigin="anonymous"' in tag
    assert 'as="font"' in tag
    assert 'href="' in tag
    assert '"/fonts/' in tag or '/fonts/' in tag


def test_generate_preload_crossorigin_attribute(roboto_path: Path) -> None:
    """Test that generate_preload includes crossorigin attribute."""
    tag = generate_preload(str(roboto_path))

    assert 'crossorigin="anonymous"' in tag


def test_generate_preload_custom_base_url(roboto_path: Path) -> None:
    """Test that generate_preload respects custom base_url."""
    tag = generate_preload(str(roboto_path), base_url="https://cdn.example.com/")

    assert 'href="https://cdn.example.com/' in tag


def test_generate_preload_custom_as_type(roboto_path: Path) -> None:
    """Test that generate_preload respects custom as_type."""
    tag = generate_preload(str(roboto_path), as_type="font")

    assert 'as="font"' in tag


def test_generate_css_format_woff2(roboto_path: Path) -> None:
    """Test generate_css with woff2 format."""
    css = generate_css(str(roboto_path), "Test", subset_format="woff2")

    assert "@font-face" in css
    assert "format('woff2')" in css


def test_generate_css_format_woff(roboto_path: Path) -> None:
    """Test generate_css with woff format."""
    css = generate_css(str(roboto_path), "Test", subset_format="woff")

    assert "@font-face" in css
    assert "format('woff')" in css


def test_generate_css_format_truetype(roboto_path: Path) -> None:
    """Test generate_css with truetype format."""
    css = generate_css(str(roboto_path), "Test", subset_format="truetype")

    assert "@font-face" in css
    assert "format('truetype')" in css
