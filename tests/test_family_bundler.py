from pathlib import Path

import pytest

from aspose_font.family_bundler import FamilyBundler


def test_generate_css_empty_fonts_raises_valueerror(tmp_path: Path):
    with pytest.raises(ValueError, match="fonts list must contain at least one font path"):
        FamilyBundler.generate_css([], family_name="TestFont")


def test_generate_css_single_font_returns_valid_css(tmp_path: Path):
    font_file = tmp_path / "test.ttf"
    font_file.write_bytes(b"dummy")

    css = FamilyBundler.generate_css([font_file], family_name="TestFamily")

    assert "@font-face {" in css
    assert "font-family: 'TestFamily';" in css
    assert "format('truetype')" in css
    assert "font-display: swap;" in css


def test_generate_css_multiple_fonts_returns_multiple_rules(tmp_path: Path):
    font1 = tmp_path / "test1.ttf"
    font2 = tmp_path / "test2.woff"
    font1.write_bytes(b"dummy")
    font2.write_bytes(b"dummy")

    css = FamilyBundler.generate_css([font1, font2], family_name="TestFamily")

    assert css.count("@font-face {") == 2
    assert "font-family: 'TestFamily';" in css


def test_generate_css_format_detectors(tmp_path: Path):
    ttf_file = tmp_path / "test.ttf"
    woff_file = tmp_path / "test.woff"
    woff2_file = tmp_path / "test.woff2"
    ttf_file.write_bytes(b"dummy")
    woff_file.write_bytes(b"dummy")
    woff2_file.write_bytes(b"dummy")

    css_ttf = FamilyBundler.generate_css([ttf_file], family_name="Test")
    css_woff = FamilyBundler.generate_css([woff_file], family_name="Test")
    css_woff2 = FamilyBundler.generate_css([woff2_file], family_name="Test")

    assert "format('truetype')" in css_ttf
    assert "format('woff')" in css_woff
    assert "format('woff2')" in css_woff2


def test_generate_css_with_font_weight_and_font_style(tmp_path: Path):
    font_file = tmp_path / "test.woff2"
    font_file.write_bytes(b"dummy")

    css = FamilyBundler.generate_css(
        [font_file],
        family_name="TestFamily",
        font_weight=700,
        font_style="italic",
    )

    assert "font-weight: 700;" in css
    assert "font-style: italic;" in css


def test_generate_css_output_path_writes_file(tmp_path: Path):
    font_file = tmp_path / "test.ttf"
    output_file = tmp_path / "output.css"
    font_file.write_bytes(b"dummy")

    css = FamilyBundler.generate_css(
        [font_file],
        family_name="TestFamily",
        output_path=output_file,
    )

    assert output_file.exists()
    assert output_file.read_text(encoding="utf-8") == css
