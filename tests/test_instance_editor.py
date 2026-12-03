"""Tests for FvarInstanceEditor (FONT-609)."""
from pathlib import Path

import pytest

from aspose_font import FontLoader
from aspose_font._exceptions import FontParseException
from aspose_font.instance_editor import FvarInstanceEditor

FIXTURE_ROBOTO = Path(__file__).resolve().parent.parent / "testdata" / "Roboto-VariableFont_wdth,wght.ttf"


class TestFvarInstanceEditorListInstances:
    """Test list_instances method."""

    def test_list_instances_returns_correct_count(self) -> None:
        """Verify Roboto has 18 named instances."""
        font = FontLoader.open(FIXTURE_ROBOTO)
        instances = FvarInstanceEditor.list_instances(font)

        assert len(instances) == 18

    def test_list_instances_instances_have_required_fields(self) -> None:
        """Check InstanceInfo has all required fields."""
        font = FontLoader.open(FIXTURE_ROBOTO)
        instances = FvarInstanceEditor.list_instances(font)

        assert len(instances) > 0
        for inst in instances:
            assert hasattr(inst, "subfamily_name_id")
            assert hasattr(inst, "coordinates")
            assert hasattr(inst, "postscript_name_id")
            assert hasattr(inst, "instance_name")
            assert isinstance(inst.subfamily_name_id, int)
            assert isinstance(inst.coordinates, dict)
            assert all(isinstance(k, str) for k in inst.coordinates.keys())
            assert all(isinstance(v, float) for v in inst.coordinates.values())
            assert inst.postscript_name_id is None or isinstance(inst.postscript_name_id, int)
            assert inst.instance_name is None or isinstance(inst.instance_name, str)

    def test_list_instances_resolves_instance_name(self) -> None:
        """Verify instance_name populated from name table."""
        font = FontLoader.open(FIXTURE_ROBOTO)
        instances = FvarInstanceEditor.list_instances(font)

        for inst in instances:
            assert inst.instance_name is not None
            assert len(inst.instance_name) > 0

    def test_list_instances_coordinates_match_axes(self) -> None:
        """Verify coordinate keys match fvar axis tags."""
        font = FontLoader.open(FIXTURE_ROBOTO)
        instances = FvarInstanceEditor.list_instances(font)
        axes = {ax.tag for ax in font.ttf_tables.fvar.axes}

        for inst in instances:
            assert set(inst.coordinates.keys()) == axes

    def test_list_instances_non_variable_font_raises(self) -> None:
        """Static font should raise FontParseException."""
        static_font = Path(__file__).resolve().parent.parent / "testdata" / "Fonts" / "OpenSans-Regular.ttf"
        font = FontLoader.open(static_font)

        with pytest.raises(FontParseException, match="not variable"):
            FvarInstanceEditor.list_instances(font)


class TestFvarInstanceEditorUpsertInstance:
    """Test upsert_instance method."""

    def test_upsert_instance_adds_new_instance(self, tmp_path) -> None:
        """Verify instance added to fvar and name table."""
        font = FontLoader.open(FIXTURE_ROBOTO)
        original_count = len(font.ttf_tables.fvar.instances)

        FvarInstanceEditor.upsert_instance(
            font, "Custom", {"wght": 700.0, "wdth": 100.0}
        )

        assert len(font.ttf_tables.fvar.instances) == original_count + 1
        new_inst = font.ttf_tables.fvar.instances[-1]
        assert new_inst.coordinates["wght"] == 700.0
        assert new_inst.coordinates["wdth"] == 100.0
        assert font.ttf_tables.name.get(new_inst.name_id) == "Custom"

    def test_upsert_instance_updates_existing_instance(self, tmp_path) -> None:
        """Verify coordinates and name updated."""
        font = FontLoader.open(FIXTURE_ROBOTO)
        original_count = len(font.ttf_tables.fvar.instances)

        FvarInstanceEditor.upsert_instance(
            font, "Custom1", {"wght": 500.0, "wdth": 100.0}
        )
        instances = FvarInstanceEditor.list_instances(font)
        custom1 = next(i for i in instances if i.instance_name == "Custom1")
        old_name_id = custom1.subfamily_name_id

        FvarInstanceEditor.upsert_instance(
            font, "Custom1", {"wght": 800.0, "wdth": 75.0}
        )

        assert len(font.ttf_tables.fvar.instances) == original_count + 1
        updated_inst = next(
            inst for inst in font.ttf_tables.fvar.instances
            if inst.name_id == old_name_id
        )
        assert updated_inst.coordinates["wght"] == 800.0
        assert updated_inst.coordinates["wdth"] == 75.0
        assert font.ttf_tables.name.get(old_name_id) == "Custom1"

    def test_upsert_instance_validates_axis_bounds(self) -> None:
        """Verify ValueError raised for out-of-bounds coordinates."""
        font = FontLoader.open(FIXTURE_ROBOTO)

        with pytest.raises(ValueError, match="wght"):
            FvarInstanceEditor.upsert_instance(
                font, "Test", {"wght": 1000.0}
            )

        with pytest.raises(ValueError, match="wdth"):
            FvarInstanceEditor.upsert_instance(
                font, "Test", {"wdth": 50.0}
            )

        with pytest.raises(ValueError, match="unknown"):
            FvarInstanceEditor.upsert_instance(
                font, "Test", {"unknown": 500.0}
            )

    def test_upsert_instance_uses_default_for_missing_axes(self) -> None:
        """Verify missing axes use default value."""
        font = FontLoader.open(FIXTURE_ROBOTO)
        default_wdth = next(
            ax.default_value for ax in font.ttf_tables.fvar.axes if ax.tag == "wdth"
        )

        FvarInstanceEditor.upsert_instance(
            font, "Partial", {"wght": 400.0}
        )

        instances = FvarInstanceEditor.list_instances(font)
        partial = next(i for i in instances if i.instance_name == "Partial")
        assert partial.coordinates["wdth"] == default_wdth
        assert partial.coordinates["wght"] == 400.0

    def test_upsert_instance_non_variable_font_raises(self) -> None:
        """Static font should raise FontParseException."""
        static_font = Path(__file__).resolve().parent.parent / "testdata" / "Fonts" / "OpenSans-Regular.ttf"
        font = FontLoader.open(static_font)

        with pytest.raises(FontParseException, match="not variable"):
            FvarInstanceEditor.upsert_instance(font, "Test", {"wght": 400.0})

    def test_upsert_instance_synchronizes_name_table(self) -> None:
        """Verify name table records created for multiple platforms."""
        font = FontLoader.open(FIXTURE_ROBOTO)

        FvarInstanceEditor.upsert_instance(
            font, "PlatformTest", {"wght": 400.0}
        )

        instances = FvarInstanceEditor.list_instances(font)
        test_inst = next(i for i in instances if i.instance_name == "PlatformTest")

        windows_record = font.ttf_tables.name.get(
            test_inst.subfamily_name_id, platform_id=3, encoding_id=1
        )
        mac_record = font.ttf_tables.name.get(
            test_inst.subfamily_name_id, platform_id=1
        )

        assert windows_record == "PlatformTest"
        assert mac_record == "PlatformTest"


class TestFvarInstanceEditorRemoveInstance:
    """Test remove_instance method."""

    def test_remove_instance_removes_instance(self) -> None:
        """Verify instance removed from fvar."""
        font = FontLoader.open(FIXTURE_ROBOTO)
        original_count = len(font.ttf_tables.fvar.instances)

        FvarInstanceEditor.remove_instance(font, "Regular")

        assert len(font.ttf_tables.fvar.instances) == original_count - 1

    def test_remove_instance_cleans_name_table(self) -> None:
        """Verify name records removed."""
        font = FontLoader.open(FIXTURE_ROBOTO)
        instances_before = FvarInstanceEditor.list_instances(font)
        regular = next(i for i in instances_before if i.instance_name == "Regular")
        name_id = regular.subfamily_name_id

        FvarInstanceEditor.remove_instance(font, "Regular")

        assert font.ttf_tables.name.get(name_id) is None

    def test_remove_instance_instance_not_found_raises(self) -> None:
        """Verify ValueError raised for non-existent instance."""
        font = FontLoader.open(FIXTURE_ROBOTO)

        with pytest.raises(ValueError, match="not found"):
            FvarInstanceEditor.remove_instance(font, "NonExistent")

    def test_remove_instance_non_variable_font_raises(self) -> None:
        """Static font should raise FontParseException."""
        static_font = Path(__file__).resolve().parent.parent / "testdata" / "Fonts" / "OpenSans-Regular.ttf"
        font = FontLoader.open(static_font)

        with pytest.raises(FontParseException, match="not variable"):
            FvarInstanceEditor.remove_instance(font, "Regular")

    def test_remove_instance_preserves_other_instances(self) -> None:
        """Verify remaining instances unchanged after removal."""
        font = FontLoader.open(FIXTURE_ROBOTO)
        instances_before = FvarInstanceEditor.list_instances(font)
        bold = next(i for i in instances_before if i.instance_name == "Bold")
        bold_coords = bold.coordinates.copy()

        FvarInstanceEditor.remove_instance(font, "Regular")
        instances_after = FvarInstanceEditor.list_instances(font)
        bold_after = next(i for i in instances_after if i.instance_name == "Bold")

        assert bold_after.coordinates == bold_coords


class TestFvarInstanceEditorEdgeCases:
    """Test edge cases."""

    def test_upsert_instance_empty_coordinates_uses_defaults(self, tmp_path) -> None:
        """Empty coordinates should use all axis defaults."""
        font = FontLoader.open(FIXTURE_ROBOTO)
        defaults = {ax.tag: ax.default_value for ax in font.ttf_tables.fvar.axes}

        FvarInstanceEditor.upsert_instance(
            font, "Defaults", {}
        )

        instances = FvarInstanceEditor.list_instances(font)
        defaults_inst = next(i for i in instances if i.instance_name == "Defaults")
        assert defaults_inst.coordinates == defaults

    def test_list_instances_empty_fvar_returns_empty_list(self, tmp_path) -> None:
        """Fvar with no instances should return empty list."""
        from aspose_font.ttf.tables.fvar import AxisRecord, FvarTable

        font = FontLoader.open(FIXTURE_ROBOTO)
        font.ttf_tables.fvar = FvarTable(
            axes=[AxisRecord("wght", 100, 400, 900, 0, 257)],
            instances=[],
            _raw=b"",
        )

        instances = FvarInstanceEditor.list_instances(font)
        assert instances == []

    def test_multiple_upsert_roundtrip(self, tmp_path) -> None:
        """Add, update, add another, remove one: all should work correctly."""
        font = FontLoader.open(FIXTURE_ROBOTO)

        FvarInstanceEditor.upsert_instance(font, "InstA", {"wght": 300.0})
        FvarInstanceEditor.upsert_instance(font, "InstB", {"wght": 500.0})
        FvarInstanceEditor.upsert_instance(font, "InstA", {"wght": 700.0})

        instances = FvarInstanceEditor.list_instances(font)
        inst_a = next(i for i in instances if i.instance_name == "InstA")
        inst_b = next(i for i in instances if i.instance_name == "InstB")

        assert inst_a.coordinates["wght"] == 700.0
        assert inst_b.coordinates["wght"] == 500.0
        assert len(instances) == 20

        FvarInstanceEditor.remove_instance(font, "InstA")

        instances = FvarInstanceEditor.list_instances(font)
        assert len(instances) == 19
        assert all(i.instance_name != "InstA" for i in instances)
        inst_b_after = next(i for i in instances if i.instance_name == "InstB")
        assert inst_b_after.coordinates["wght"] == 500.0

    def test_upsert_preserves_fvar_serialization_roundtrip(self, tmp_path) -> None:
        """Verify fvar table round-trips correctly after modifications."""
        font = FontLoader.open(FIXTURE_ROBOTO)

        FvarInstanceEditor.upsert_instance(
            font, "Roundtrip", {"wght": 600.0, "wdth": 90.0}
        )
        modified_bytes = font.to_bytes()

        font2 = FontLoader.load(modified_bytes)
        instances = FvarInstanceEditor.list_instances(font2)
        rt_inst = next(i for i in instances if i.instance_name == "Roundtrip")

        assert rt_inst.coordinates["wght"] == 600.0
        assert rt_inst.coordinates["wdth"] == 90.0
