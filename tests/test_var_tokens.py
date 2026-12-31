"""Tests for VariableDesignTokenGenerator (FONT-643)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from aspose_font import FontLoader, VariableDesignTokenGenerator


@pytest.fixture
def roboto_path(testdata_dir: Path) -> Path:
    return testdata_dir / "Roboto-VariableFont_wdth,wght.ttf"


@pytest.fixture
def roboto(roboto_path: Path):
    font = FontLoader.open(str(roboto_path))
    return font


@pytest.fixture
def roboto_static_path(testdata_dir: Path) -> Path:
    return testdata_dir / "Fonts" / "Roboto-Regular.ttf"


@pytest.fixture
def roboto_static(roboto_static_path: Path):
    font = FontLoader.open(str(roboto_static_path))
    return font


class TestVariableDesignTokenGenerator:
    """Test VariableDesignTokenGenerator class."""

    def test_to_css_emits_css_root_block_with_axis_ranges_and_instances(self, roboto):
        """Test full variable font CSS generation."""
        css = VariableDesignTokenGenerator.to_css(roboto)

        assert ":root {" in css
        assert "--font-axis-wght-min:" in css
        assert "--font-axis-wght-default:" in css
        assert "--font-axis-wght-max:" in css
        assert "--font-axis-wdth-min:" in css
        assert "--font-axis-wdth-default:" in css
        assert "--font-axis-wdth-max:" in css
        assert "font-variation-settings:" in css

    def test_to_css_handles_static_font_returns_empty_strings(self, roboto_static):
        """Test static font returns empty string."""
        css = VariableDesignTokenGenerator.to_css(roboto_static)
        assert css == ""

    def test_to_json_emits_w3c_design_token_structure(self, roboto):
        """Test JSON structure for variable font."""
        result = VariableDesignTokenGenerator.to_json(roboto)

        assert result["specification"] == "w3c-design-tokens"
        assert result["version"] == "1.0"
        assert "font" in result
        assert "axes" in result
        assert "instances" in result

    def test_to_json_handles_static_font_returns_empty_axes_and_instances(self, roboto_static):
        """Test static font returns empty structure."""
        result = VariableDesignTokenGenerator.to_json(roboto_static)

        assert result["specification"] == "w3c-design-tokens"
        assert result["version"] == "1.0"
        assert result["axes"] == []
        assert result["instances"] == []

    def test_instance_names_are_css_safe(self, roboto):
        """Test instance name sanitization."""
        result = VariableDesignTokenGenerator.to_json(roboto)

        for instance in result["instances"]:
            css_class = instance["cssClass"]
            assert css_class.startswith(".")
            class_name = css_class[1:]
            assert class_name == class_name.lower()
            assert " " not in class_name
            for char in class_name:
                assert char.isalnum() or char == "-", f"Invalid char '{char}' in class name"

    def test_multiple_axes_generate_correct_css_properties(self, roboto):
        """Test multi-axis font produces correct CSS properties."""
        css = VariableDesignTokenGenerator.to_css(roboto)

        assert "--font-axis-wght-min:" in css
        assert "--font-axis-wght-default:" in css
        assert "--font-axis-wght-max:" in css
        assert "--font-axis-wdth-min:" in css
        assert "--font-axis-wdth-default:" in css
        assert "--font-axis-wdth-max:" in css

    def test_to_json_axes_contain_required_fields(self, roboto):
        """Test axis JSON structure has all required fields."""
        result = VariableDesignTokenGenerator.to_json(roboto)

        assert len(result["axes"]) > 0
        for axis in result["axes"]:
            assert "tag" in axis
            assert "min" in axis
            assert "default" in axis
            assert "max" in axis
            assert "cssProperty" in axis
            assert "cssPropertyMin" in axis
            assert "cssPropertyDefault" in axis
            assert "cssPropertyMax" in axis

    def test_to_json_instances_contain_required_fields(self, roboto):
        """Test instance JSON structure has all required fields."""
        result = VariableDesignTokenGenerator.to_json(roboto)

        assert len(result["instances"]) > 0
        for instance in result["instances"]:
            assert "name" in instance
            assert "cssClass" in instance
            assert "coordinates" in instance
            assert isinstance(instance["coordinates"], dict)

    def test_to_json_font_name_contains_data(self, roboto):
        """Test font name is populated in JSON."""
        result = VariableDesignTokenGenerator.to_json(roboto)

        assert "font" in result
        font_info = result["font"]
        assert "name" in font_info
        assert "family" in font_info
        assert font_info["name"] or font_info["family"]

    def test_to_css_sanitized_output(self, roboto):
        """Test CSS output is syntactically valid."""
        css = VariableDesignTokenGenerator.to_css(roboto)

        assert css.count("{") == css.count("}")
        assert ":root {" in css
        assert "}" in css

    def test_to_json_is_valid_json(self, roboto):
        """Test JSON output is valid and serializable."""
        result = VariableDesignTokenGenerator.to_json(roboto)

        json_str = json.dumps(result)
        parsed = json.loads(json_str)
        assert parsed == result

    def test_custom_prefix_in_css(self, roboto):
        """Test custom prefix parameter."""
        css = VariableDesignTokenGenerator.to_css(roboto, prefix="custom")

        assert "--custom-axis-wght-min:" in css
        assert "--custom-axis-wdth-min:" in css
        assert "--font-axis-wght-min:" not in css
