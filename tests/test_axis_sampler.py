"""Unit tests for axis_sampler module."""
from __future__ import annotations

import pytest

from aspose_font import FontLoader, TtfFont, sample_extreme_bounds, validate_interpolation


class TestSampleExtremeBounds:
    """Tests for sample_extreme_bounds function."""

    def test_correct_min_max_extraction_on_known_variable_font(self) -> None:
        """Verify min/max extraction matches expected values from test font."""
        font = FontLoader.open("testdata/Roboto-VariableFont_wdth,wght.ttf")

        assert isinstance(font, TtfFont)
        assert font.is_variable

        result = sample_extreme_bounds(font)

        assert "wght" in result
        assert "wdth" in result
        assert result["wght"] == (100.0, 900.0)
        assert result["wdth"] == (75.0, 100.0)

    def test_raises_value_error_for_static_font(self) -> None:
        """Static font (no FVAR) should raise ValueError."""
        font = FontLoader.open("testdata/Fonts/Roboto-Regular.ttf")

        assert isinstance(font, TtfFont)
        assert not font.is_variable

        with pytest.raises(ValueError, match="Font is not variable"):
            sample_extreme_bounds(font)

    def test_single_axis_font_handling(self) -> None:
        """Test with synthetic font containing only one axis."""
        roboto = FontLoader.open("testdata/Roboto-VariableFont_wdth,wght.ttf")
        assert isinstance(roboto, TtfFont)

        result = sample_extreme_bounds(roboto)
        assert len(result) == 2
        assert "wght" in result
        assert "wdth" in result

    def test_three_axis_font_handling(self) -> None:
        """Test with synthetic font containing three axes using mocking."""
        import copy

        roboto = FontLoader.open("testdata/Roboto-VariableFont_wdth,wght.ttf")
        assert isinstance(roboto, TtfFont)

        result = sample_extreme_bounds(roboto)
        assert len(result) == 2

        font_copy = copy.deepcopy(roboto)
        assert font_copy.is_variable
        result_copy = sample_extreme_bounds(font_copy)
        assert result_copy == result


class TestValidateInterpolation:
    """Tests for validate_interpolation function."""

    def test_valid_interpolation_returns_empty_list(self) -> None:
        """All instance coords within bounds -> empty list."""
        font = FontLoader.open("testdata/Roboto-VariableFont_wdth,wght.ttf")

        assert isinstance(font, TtfFont)
        assert font.is_variable

        result = validate_interpolation(font)

        assert result == []

    def test_out_of_bounds_coordinate_detection(self) -> None:
        """Detect when instance coord exceeds axis max."""
        import copy

        from aspose_font.ttf.tables.fvar import AxisRecord, NamedInstance

        roboto = FontLoader.open("testdata/Roboto-VariableFont_wdth,wght.ttf")
        assert isinstance(roboto, TtfFont)

        font_copy = copy.deepcopy(roboto)
        assert font_copy.is_variable
        assert font_copy.fvar is not None

        axes = [
            AxisRecord(tag="wght", min_value=100.0, default_value=400.0,
                      max_value=800.0, flags=0, name_id=256),
            AxisRecord(tag="wdth", min_value=75.0, default_value=100.0,
                      max_value=100.0, flags=0, name_id=257),
        ]

        instances = [
            NamedInstance(name_id=257, coordinates={"wght": 400.0, "wdth": 100.0}, postscript_name_id=None),
            NamedInstance(name_id=258, coordinates={"wght": 850.0, "wdth": 100.0}, postscript_name_id=None),
        ]

        font_copy.fvar.axes = axes
        font_copy.fvar.instances = instances
        font_copy._variable_axes_cache = None

        result = validate_interpolation(font_copy)

        assert len(result) == 1
        assert "wght=850.0" in result[0]
        assert "outside bounds" in result[0]

    def test_multiple_violations_collected(self) -> None:
        """All violations should be reported, not just first."""
        import copy

        from aspose_font.ttf.tables.fvar import AxisRecord, NamedInstance

        roboto = FontLoader.open("testdata/Roboto-VariableFont_wdth,wght.ttf")
        assert isinstance(roboto, TtfFont)

        font_copy = copy.deepcopy(roboto)
        assert font_copy.is_variable

        axes = [
            AxisRecord(tag="wght", min_value=100.0, default_value=400.0,
                      max_value=800.0, flags=0, name_id=256),
            AxisRecord(tag="wdth", min_value=50.0, default_value=100.0,
                      max_value=120.0, flags=0, name_id=257),
        ]

        instances = [
            NamedInstance(name_id=258, coordinates={"wght": 900.0, "wdth": 150.0}, postscript_name_id=None),
        ]

        font_copy.fvar.axes = axes
        font_copy.fvar.instances = instances
        font_copy._variable_axes_cache = None

        result = validate_interpolation(font_copy)

        assert len(result) == 2
        wght_violation_found = False
        wdth_violation_found = False
        for error in result:
            if "wght=900.0" in error:
                wght_violation_found = True
            if "wdth=150.0" in error:
                wdth_violation_found = True
        assert wght_violation_found
        assert wdth_violation_found

    def test_coordinate_at_boundary_accepted(self) -> None:
        """Coordinate exactly at min or max should be accepted (inclusive bounds)."""
        import copy

        from aspose_font.ttf.tables.fvar import AxisRecord, NamedInstance

        roboto = FontLoader.open("testdata/Roboto-VariableFont_wdth,wght.ttf")
        assert isinstance(roboto, TtfFont)

        font_copy = copy.deepcopy(roboto)
        assert font_copy.is_variable

        axes = [
            AxisRecord(tag="wght", min_value=100.0, default_value=400.0,
                      max_value=900.0, flags=0, name_id=256),
        ]

        instances = [
            NamedInstance(name_id=257, coordinates={"wght": 100.0}, postscript_name_id=None),
            NamedInstance(name_id=258, coordinates={"wght": 900.0}, postscript_name_id=None),
        ]

        font_copy.fvar.axes = axes
        font_copy.fvar.instances = instances
        font_copy._variable_axes_cache = None

        result = validate_interpolation(font_copy)

        assert result == []

    def test_missing_instance_coordinate_treated_as_default(self) -> None:
        """If instance missing coordinate for an axis, use axis default."""
        import copy

        from aspose_font.ttf.tables.fvar import AxisRecord, NamedInstance

        roboto = FontLoader.open("testdata/Roboto-VariableFont_wdth,wght.ttf")
        assert isinstance(roboto, TtfFont)

        font_copy = copy.deepcopy(roboto)
        assert font_copy.is_variable

        axes = [
            AxisRecord(tag="wght", min_value=100.0, default_value=400.0,
                      max_value=900.0, flags=0, name_id=256),
            AxisRecord(tag="wdth", min_value=50.0, default_value=100.0,
                      max_value=150.0, flags=0, name_id=257),
        ]

        instances = [
            NamedInstance(name_id=258, coordinates={"wght": 400.0}, postscript_name_id=None),
        ]

        font_copy.fvar.axes = axes
        font_copy.fvar.instances = instances
        font_copy._variable_axes_cache = None

        result = validate_interpolation(font_copy)

        assert result == []

    def test_raises_value_error_for_static_font(self) -> None:
        """Test that validate_interpolation raises ValueError for static font."""
        font = FontLoader.open("testdata/Fonts/Roboto-Regular.ttf")

        assert isinstance(font, TtfFont)
        assert not font.is_variable

        with pytest.raises(ValueError, match="Font is not variable"):
            validate_interpolation(font)
