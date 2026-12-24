"""Tests for AxisValueBuilder - Pure-Python STAT AxisValue Builder Engine (FONT-654)."""

import pytest

from aspose_font.stat_editor import AxisValueBuilder


class TestAxisValueBuilder:
    """Tests for AxisValueBuilder class."""

    def test_add_axis_value_appends_record(self) -> None:
        """Test that adding an AxisValue increments the internal count."""
        builder = AxisValueBuilder()
        builder.add_axis_value("Regular", 400.0)
        builder.add_axis_value("Bold", 700.0)

        assert len(builder._axis_values) == 2

    def test_add_axis_value_with_elidable_flag(self) -> None:
        """Test that elidable=True sets the elidable flag (0x0002)."""
        builder = AxisValueBuilder()
        builder.add_axis_value("Elidable", 500.0, elidable=True)

        assert len(builder._axis_values) == 1
        assert (builder._axis_values[0].flags & 0x0002) == 0x0002

    def test_add_axis_value_without_elidable_flag(self) -> None:
        """Test that elidable=False keeps flags clean."""
        builder = AxisValueBuilder()
        builder.add_axis_value("NotElidable", 500.0, elidable=False)

        assert len(builder._axis_values) == 1
        assert (builder._axis_values[0].flags & 0x0002) == 0

    def test_edit_axis_value_updates_record(self) -> None:
        """Test that editing an AxisValue updates its properties."""
        builder = AxisValueBuilder()
        builder.add_axis_value("First", 100.0)
        builder.add_axis_value("Second", 200.0)

        builder.edit_axis_value(0, coordinate=150.0, elidable=True)

        assert builder._axis_values[0].coordinate == 150.0
        assert (builder._axis_values[0].flags & 0x0002) == 0x0002

    def test_edit_axis_value_raises_on_invalid_index(self) -> None:
        """Test that editing invalid index raises IndexError."""
        builder = AxisValueBuilder()
        builder.add_axis_value("Test", 100.0)

        with pytest.raises(IndexError):
            builder.edit_axis_value(5)

    def test_remove_axis_value_decrements_count(self) -> None:
        """Test that removing an AxisValue decrements the count."""
        builder = AxisValueBuilder()
        builder.add_axis_value("First", 100.0)
        builder.add_axis_value("Second", 200.0)
        builder.add_axis_value("Third", 300.0)

        builder.remove_axis_value(1)

        assert len(builder._axis_values) == 2
        assert builder._axis_values[1].name_id == 258

    def test_remove_axis_value_raises_on_invalid_index(self) -> None:
        """Test that removing invalid index raises IndexError."""
        builder = AxisValueBuilder()
        builder.add_axis_value("Test", 100.0)

        with pytest.raises(IndexError):
            builder.remove_axis_value(5)

    def test_serialize_produces_valid_stat_header(self) -> None:
        """Test that serialization produces valid STAT table header."""
        builder = AxisValueBuilder()
        builder.add_axis_value("Regular", 400.0)

        data = builder.serialize()

        assert len(data) >= 20
        assert data[0:2] == b"\x00\x01"
        assert data[2:4] == b"\x00\x01"

    def test_serialize_produces_correct_axis_value_count(self) -> None:
        """Test that serialized output contains the correct AxisValue count."""
        builder = AxisValueBuilder()
        builder.add_axis_value("First", 100.0)
        builder.add_axis_value("Second", 200.0)
        builder.add_axis_value("Third", 300.0)

        data = builder.serialize()

        axis_value_count = int.from_bytes(data[12:14], "big")
        assert axis_value_count == 3

    def test_serialize_matches_expected_binary_fixture(self) -> None:
        """Test that serialized output matches a pre-computed binary fixture."""
        builder = AxisValueBuilder()
        builder.add_axis_value("Regular", 400.0)
        builder.add_axis_value("Bold", 700.0)

        data = builder.serialize()

        expected = (
            b"\x00\x01\x00\x01"
            b"\x00\x08"
            b"\x00\x01"
            b"\x00\x00\x00\x14"
            b"\x00\x02"
            b"\x00\x00\x00\x1c"
            b"\x00\x02"
            b"AXIS\x01\x00"
            b"\x00\x00"
            b"\x00\x04"
            b"\x00\x12"
            b"\x00\x04\x00\x00\x01\x00\x00\x01\x00\x00\x01\x90\x00\x00"
            b"\x00\x04\x00\x00\x01\x01\x00\x01\x00\x00\x02\xbc\x00\x00"
        )

        assert data == expected

    def test_empty_builder_serializes_header_only(self) -> None:
        """Test that an empty builder produces minimal valid STAT header."""
        builder = AxisValueBuilder()

        data = builder.serialize()

        assert len(data) >= 20
        assert data[0:2] == b"\x00\x01"
        assert data[2:4] == b"\x00\x01"
        assert int.from_bytes(data[12:14], "big") == 0


class TestAxisValueBuilderEdgeCases:
    """Edge case tests for AxisValueBuilder."""

    def test_multiple_axis_values_same_coordinate(self) -> None:
        """Test adding multiple AxisValue records with identical coordinates."""
        builder = AxisValueBuilder()
        builder.add_axis_value("First", 400.0)
        builder.add_axis_value("Second", 400.0)
        builder.add_axis_value("Third", 400.0)

        assert len(builder._axis_values) == 3
        for record in builder._axis_values:
            assert record.coordinate == 400.0

    def test_negative_coordinates(self) -> None:
        """Test AxisValue with negative coordinate values."""
        builder = AxisValueBuilder()
        builder.add_axis_value("Neg", -100.0)

        assert len(builder._axis_values) == 1
        assert builder._axis_values[0].coordinate == -100.0

    def test_floating_point_precision(self) -> None:
        """Test that floating point values are preserved accurately."""
        builder = AxisValueBuilder()
        builder.add_axis_value("Precise", 400.123)

        assert len(builder._axis_values) == 1
        assert abs(builder._axis_values[0].coordinate - 400.123) < 0.001

    def test_large_number_of_axis_values(self) -> None:
        """Test builder with many AxisValue records."""
        builder = AxisValueBuilder()
        for i in range(10):
            builder.add_axis_value(f"Axis{i}", float(100 * i))

        assert len(builder._axis_values) == 10

    def test_remove_all_axis_values(self) -> None:
        """Test removing all AxisValue records."""
        builder = AxisValueBuilder()
        builder.add_axis_value("First", 100.0)
        builder.add_axis_value("Second", 200.0)
        builder.add_axis_value("Third", 300.0)

        builder.remove_axis_value(0)
        builder.remove_axis_value(0)
        builder.remove_axis_value(0)

        assert len(builder._axis_values) == 0

    def test_edit_with_custom_flags(self) -> None:
        """Test editing with custom flag values."""
        builder = AxisValueBuilder()
        builder.add_axis_value("Original", 100.0, flags=0x0001)
        builder.edit_axis_value(0, flags=0x0003)

        assert builder._axis_values[0].flags == 0x0003

    def test_elidable_overrides_custom_flag(self) -> None:
        """Test that elidable=True sets the elidable flag."""
        builder = AxisValueBuilder()
        builder.add_axis_value("Test", 100.0, flags=0x0001, elidable=True)

        assert (builder._axis_values[0].flags & 0x0002) == 0x0002
        assert (builder._axis_values[0].flags & 0x0001) == 0x0001
