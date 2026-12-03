"""Tests for NameEditor (FONT-584)."""
from aspose_font.name_editor import NameEditor
from aspose_font.ttf.tables.name import NameRecord, NameTable


class TestNameEditor:
    """Test NameEditor class functionality."""

    def test_replace_name_updates_existing_record(self) -> None:
        """Test that replace_name updates existing name records."""
        editor = NameEditor()
        name_table = NameTable(
            records=[
                NameRecord(
                    platform_id=3,
                    encoding_id=1,
                    language_id=0x0409,
                    name_id=1,
                    value="Original Name"
                ),
                NameRecord(
                    platform_id=3,
                    encoding_id=1,
                    language_id=0x0419,
                    name_id=1,
                    value="Исходное имя"
                ),
                NameRecord(
                    platform_id=1,
                    encoding_id=0,
                    language_id=0,
                    name_id=1,
                    value="Original Name"
                ),
            ],
            _raw=b""
        )

        result = editor.replace_name(name_table, 1, "Updated Name")

        assert result is name_table
        assert len(result.records) == 3
        for record in result.records:
            assert record.name_id == 1
            assert record.value == "Updated Name"

    def test_replace_name_adds_new_record(self) -> None:
        """Test that replace_name adds a new record when name_id doesn't exist."""
        editor = NameEditor()
        name_table = NameTable(
            records=[
                NameRecord(
                    platform_id=3,
                    encoding_id=1,
                    language_id=0x0409,
                    name_id=1,
                    value="Font Name"
                ),
            ],
            _raw=b""
        )

        result = editor.replace_name(name_table, 2, "New Style Name")

        assert result is name_table
        assert len(result.records) == 2
        new_record = next(r for r in result.records if r.name_id == 2)
        assert new_record.value == "New Style Name"
        assert new_record.platform_id == 3
        assert new_record.encoding_id == 1
        assert new_record.language_id == 0x0409

    def test_replace_name_preserves_other_name_ids(self) -> None:
        """Test that replace_name doesn't affect other name_id records."""
        editor = NameEditor()
        name_table = NameTable(
            records=[
                NameRecord(
                    platform_id=3,
                    encoding_id=1,
                    language_id=0x0409,
                    name_id=1,
                    value="Font Name"
                ),
                NameRecord(
                    platform_id=3,
                    encoding_id=1,
                    language_id=0x0409,
                    name_id=2,
                    value="Original Style"
                ),
            ],
            _raw=b""
        )

        result = editor.replace_name(name_table, 1, "New Font Name")

        assert result is name_table
        assert len(result.records) == 2
        style_record = next(r for r in result.records if r.name_id == 2)
        assert style_record.value == "Original Style"

    def test_get_and_best_name_after_replace(self) -> None:
        """Test that get() and best_name() reflect the updated value."""
        editor = NameEditor()
        name_table = NameTable(
            records=[
                NameRecord(
                    platform_id=3,
                    encoding_id=1,
                    language_id=0x0409,
                    name_id=1,
                    value="Original"
                ),
            ],
            _raw=b""
        )

        editor.replace_name(name_table, 1, "Updated")

        assert name_table.get(1) == "Updated"
        assert name_table.best_name(1) == "Updated"

    def test_replace_name_missing_id_adds_record_gets_value(self) -> None:
        """Test that added record is returned by get() and best_name()."""
        editor = NameEditor()
        name_table = NameTable(records=[], _raw=b"")

        editor.replace_name(name_table, 1, "New Name")

        assert name_table.get(1) == "New Name"
        assert name_table.best_name(1) == "New Name"

    def test_replace_name_invalid_name_id_range(self) -> None:
        """Test that invalid name_id raises ValueError."""
        editor = NameEditor()
        name_table = NameTable(records=[], _raw=b"")

        try:
            editor.replace_name(name_table, -1, "Test")
            assert False, "Expected ValueError"
        except ValueError:
            pass

        try:
            editor.replace_name(name_table, 65536, "Test")
            assert False, "Expected ValueError"
        except ValueError:
            pass
