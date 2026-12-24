"""Tests for the Glyph Contact Sheet Generator (FONT-686)."""

from __future__ import annotations

from aspose_font.contact_sheet import generate_contact_sheet


def test_generate_contact_sheet_returns_valid_svg_structure() -> None:
    """Verify SVG grid structure for 12 glyphs with 4 columns."""
    glyph_names = [f"glyph_{i}" for i in range(12)]
    svg = generate_contact_sheet(glyph_names, columns=4, as_html=False)

    assert '<svg width="200" height="150"' in svg
    assert 'viewBox="0 0 200 150"' in svg
    assert 'xmlns="http://www.w3.org/2000/svg"' in svg

    rect_count = svg.count("<rect ")
    text_count = svg.count("<text ")
    assert rect_count == 12
    assert text_count == 12

    for name in glyph_names:
        assert name in svg


def test_generate_contact_sheet_html_wrapper() -> None:
    """Verify HTML wrapper when as_html=True."""
    glyph_names = ["A", "B"]
    result = generate_contact_sheet(glyph_names, columns=2, as_html=True)

    assert "<html>" in result
    assert "<head>" in result
    assert '<meta charset="utf-8">' in result
    assert "<title>Glyph Contact Sheet</title>" in result
    assert "<body>" in result
    assert "<svg" in result
    assert "</svg>" in result
    assert "</body>" in result
    assert "</html>" in result


def test_generate_contact_sheet_invalid_empty_list() -> None:
    """Verify ValueError for empty glyph list."""
    try:
        generate_contact_sheet([], columns=5)
        assert False, "Expected ValueError"
    except ValueError as e:
        assert "non-empty" in str(e).lower()


def test_generate_contact_sheet_invalid_non_string_names() -> None:
    """Verify ValueError for non-string glyph names."""
    try:
        generate_contact_sheet(["A", 123, "C"], columns=3)
        assert False, "Expected ValueError"
    except ValueError as e:
        assert "strings" in str(e).lower() or "str" in str(e).lower()
