"""Tests for Pure-Python post Table Glyph Name & Stripper Engine (FONT-603)."""

from __future__ import annotations

import pytest

from aspose_font._io import BinaryReader, BinaryWriter
from aspose_font.post_editor import PostEditor, _build_post_v2_bytes, _build_post_v3_bytes
from aspose_font.ttf.tables.post import _STANDARD_NAMES, PostTable


def _make_post_v2_table(glyph_names: list[str]) -> PostTable:
    """Create a version 2.0 post table with given glyph names."""
    bw = BinaryWriter()
    bw.write_u32(0x00020000)
    bw.write_i32(0)
    bw.write_i16(-100)
    bw.write_i16(50)
    bw.write_u32(0)
    bw.write_bytes(b"\x00" * 16)

    names = glyph_names
    bw.write_u16(len(names))

    name_index_map: dict[str, int] = {}
    custom_names: list[str] = []

    for name in names:
        if name not in name_index_map:
            if name in _STANDARD_NAMES:
                idx = _STANDARD_NAMES.index(name)
                name_index_map[name] = idx
            else:
                idx = 258 + len(custom_names)
                name_index_map[name] = idx
                custom_names.append(name)

    for name in names:
        bw.write_u16(name_index_map[name])

    for name in custom_names:
        name_bytes = name.encode("latin-1", errors="replace")
        bw.write_u8(len(name_bytes))
        bw.write_bytes(name_bytes)

    data = bw.to_bytes()
    table = PostTable.from_reader(BinaryReader(data), len(data))
    return table


def _make_post_v3_table() -> PostTable:
    """Create a version 3.0 post table (no names)."""
    bw = BinaryWriter()
    bw.write_u32(0x00030000)
    bw.write_i32(0)
    bw.write_i16(-100)
    bw.write_i16(50)
    bw.write_u32(0)
    bw.write_bytes(b"\x00" * 16)
    data = bw.to_bytes()
    table = PostTable.from_reader(BinaryReader(data), len(data))
    return table


class TestPostEditorInit:
    """Test PostEditor initialization."""

    def test_init_with_version_2_table(self) -> None:
        """Initialize with a version 2.0 post table."""
        table = _make_post_v2_table(["glyph0", "glyph1", "glyph2"])
        editor = PostEditor(table)
        assert editor._table is table
        assert editor._table.version == 0x00020000
        assert editor._table.glyph_names is not None
        assert len(editor._table.glyph_names) == 3

    def test_init_with_version_3_table(self) -> None:
        """Initialize with a version 3.0 post table (no names)."""
        table = _make_post_v3_table()
        editor = PostEditor(table)
        assert editor._table is table
        assert editor._table.version == 0x00030000
        assert editor._table.glyph_names is None


class TestPostEditorStripNames:
    """Test strip_names() method."""

    def test_strip_ver2_to_ver3(self) -> None:
        """Convert version 2.0 to 3.0, removing all names."""
        table = _make_post_v2_table(["CustomName1", "CustomName2"])
        assert table.version == 0x00020000
        assert table.glyph_names is not None
        assert len(table.glyph_names) == 2

        editor = PostEditor(table)
        editor.strip_names()

        assert editor._table.version == 0x00030000
        assert editor._table.glyph_names is None

        updated_table = editor.apply()
        raw = updated_table.to_bytes()

        assert len(raw) == 32

        parsed = PostTable.from_reader(BinaryReader(raw), len(raw))
        assert parsed.version == 0x00030000
        assert parsed.glyph_names is None

    def test_strip_ver3_no_change(self) -> None:
        """Strip on version 3.0 table has no effect."""
        table = _make_post_v3_table()
        original_raw = table._raw

        editor = PostEditor(table)
        editor.strip_names()

        assert editor._table.version == 0x00030000
        assert editor._table.glyph_names is None
        assert editor._table._raw == original_raw

    def test_strip_preserves_metadata(self) -> None:
        """Strip preserves italic_angle, underline_position, etc."""
        bw = BinaryWriter()
        bw.write_u32(0x00020000)
        bw.write_i32(int(0.5 * 65536))
        bw.write_i16(-150)
        bw.write_i16(60)
        bw.write_u32(1)
        bw.write_bytes(b"\x00" * 16)
        bw.write_u16(1)
        bw.write_u16(0)
        data = bw.to_bytes()
        table = PostTable.from_reader(BinaryReader(data), len(data))

        editor = PostEditor(table)
        editor.strip_names()
        editor.apply()

        assert editor._table.version == 0x00030000
        assert editor._table.glyph_names is None
        assert editor._table.italic_angle == pytest.approx(0.5, abs=1e-4)
        assert editor._table.underline_position == -150
        assert editor._table.underline_thickness == 60
        assert editor._table.is_fixed_pitch == 1


class TestPostEditorRenameGlyph:
    """Test rename_glyph() method."""

    def test_rename_in_ver2_table(self) -> None:
        """Rename a glyph name in version 2.0 table."""
        table = _make_post_v2_table(["CustomName1", "CustomName2"])

        editor = PostEditor(table)
        result = editor.rename_glyph("CustomName1", "RenamedName")

        assert result is True
        assert editor._table.glyph_names == ["RenamedName", "CustomName2"]
        assert editor._table.glyph_name(0) == "RenamedName"
        assert editor._table.glyph_name(1) == "CustomName2"

    def test_rename_ver3_returns_false(self) -> None:
        """Rename on version 3.0 returns False, no change."""
        table = _make_post_v3_table()

        editor = PostEditor(table)
        result = editor.rename_glyph("AnyName", "NewName")

        assert result is False
        assert editor._table.glyph_names is None

    def test_rename_nonexistent_name(self) -> None:
        """Rename of non-existent name returns False."""
        table = _make_post_v2_table(["NameA", "NameB"])

        editor = PostEditor(table)
        result = editor.rename_glyph("NonExistent", "NewName")

        assert result is False
        assert editor._table.glyph_names == ["NameA", "NameB"]

    def test_rename_updates_glyph_name_index(self) -> None:
        """After rename, glyph_name(gid) returns new name."""
        table = _make_post_v2_table(["First", "Second", "Third"])

        editor = PostEditor(table)
        editor.rename_glyph("Second", "UpdatedSecond")

        assert editor._table.glyph_name(0) == "First"
        assert editor._table.glyph_name(1) == "UpdatedSecond"
        assert editor._table.glyph_name(2) == "Third"

    def test_rename_other_names_unchanged(self) -> None:
        """Rename doesn't affect other glyph names."""
        table = _make_post_v2_table(["Alpha", "Beta", "Gamma", "Delta"])

        editor = PostEditor(table)
        editor.rename_glyph("Beta", "ModifiedBeta")

        assert editor._table.glyph_names[0] == "Alpha"
        assert editor._table.glyph_names[1] == "ModifiedBeta"
        assert editor._table.glyph_names[2] == "Gamma"
        assert editor._table.glyph_names[3] == "Delta"

    def test_rename_with_standard_names(self) -> None:
        """Rename works with standard names."""
        table = _make_post_v2_table(["glyph0", "glyph1", "glyph2"])

        editor = PostEditor(table)
        result = editor.rename_glyph("glyph1", "Custom glyph1")

        assert result is True
        assert editor._table.glyph_names == ["glyph0", "Custom glyph1", "glyph2"]


class TestPostEditorApply:
    """Test apply() method."""

    def test_apply_after_strip(self) -> None:
        """apply() returns table with version 3.0."""
        table = _make_post_v2_table(["Name1", "Name2"])
        editor = PostEditor(table)
        editor.strip_names()

        updated = editor.apply()

        assert updated.version == 0x00030000
        assert updated.glyph_names is None
        assert len(updated.to_bytes()) == 32

    def test_apply_after_rename(self) -> None:
        """apply() returns table with renamed glyph."""
        table = _make_post_v2_table(["Name1", "Name2"])
        editor = PostEditor(table)
        editor.rename_glyph("Name1", "Renamed")

        updated = editor.apply()

        assert updated.version == 0x00020000
        assert updated.glyph_names == ["Renamed", "Name2"]
        raw = updated.to_bytes()
        assert len(raw) > 44

        parsed = PostTable.from_reader(BinaryReader(raw), len(raw))
        assert parsed.glyph_names == ["Renamed", "Name2"]

    def test_to_bytes_roundtrip(self) -> None:
        """to_bytes() result can be parsed back."""
        original_names = ["First", "Second", "Third"]
        table = _make_post_v2_table(original_names)

        editor = PostEditor(table)
        editor.rename_glyph("Second", "Modified")
        editor.apply()

        raw = table.to_bytes()
        parsed = PostTable.from_reader(BinaryReader(raw), len(raw))

        assert parsed.version == 0x00020000
        assert parsed.glyph_names == ["First", "Modified", "Third"]

    def test_strip_then_roundtrip(self) -> None:
        """Strip operation roundtrips correctly."""
        table = _make_post_v2_table(["A", "B"])

        editor = PostEditor(table)
        editor.strip_names()
        editor.apply()

        raw = table.to_bytes()
        parsed = PostTable.from_reader(BinaryReader(raw), len(raw))

        assert parsed.version == 0x00030000
        assert parsed.glyph_names is None


class TestBuildPostV3Bytes:
    """Test _build_post_v3_bytes()."""

    def test_v3_bytes_length(self) -> None:
        """Version 3.0 produces 32 bytes."""
        table = _make_post_v3_table()
        raw = _build_post_v3_bytes(table)
        assert len(raw) == 32

    def test_v3_preserves_metadata(self) -> None:
        """Version 3.0 preserves all metadata fields."""
        bw = BinaryWriter()
        bw.write_u32(0x00030000)
        bw.write_i32(int(1.5 * 65536))
        bw.write_i16(-200)
        bw.write_i16(70)
        bw.write_u32(1)
        bw.write_bytes(b"\x00" * 16)
        expected = bw.to_bytes()

        table = PostTable.from_reader(BinaryReader(expected), len(expected))
        actual = _build_post_v3_bytes(table)

        assert actual == expected


class TestBuildPostV2Bytes:
    """Test _build_post_v2_bytes()."""

    def test_v2_bytes_standard_names(self) -> None:
        """Version 2.0 with standard names."""
        table = _make_post_v2_table(["glyph0", "glyph1", "glyph2"])
        raw = _build_post_v2_bytes(table)

        parsed = PostTable.from_reader(BinaryReader(raw), len(raw))
        assert parsed.version == 0x00020000
        assert parsed.glyph_names == ["glyph0", "glyph1", "glyph2"]

    def test_v2_bytes_custom_names(self) -> None:
        """Version 2.0 with custom names."""
        table = _make_post_v2_table(["CustomName1", "CustomName2"])
        raw = _build_post_v2_bytes(table)

        parsed = PostTable.from_reader(BinaryReader(raw), len(raw))
        assert parsed.version == 0x00020000
        assert parsed.glyph_names == ["CustomName1", "CustomName2"]

    def test_v2_bytes_mixed_names(self) -> None:
        """Version 2.0 with mixed standard and custom names."""
        table = _make_post_v2_table(["glyph0", "CustomGlyph", "glyph2"])
        raw = _build_post_v2_bytes(table)

        parsed = PostTable.from_reader(BinaryReader(raw), len(raw))
        assert parsed.version == 0x00020000
        assert parsed.glyph_names == ["glyph0", "CustomGlyph", "glyph2"]

    def test_v2_bytes_empty_names_list(self) -> None:
        """Version 2.0 with empty glyph names list."""
        bw = BinaryWriter()
        bw.write_u32(0x00020000)
        bw.write_i32(0)
        bw.write_i16(-100)
        bw.write_i16(50)
        bw.write_u32(0)
        bw.write_bytes(b"\x00" * 16)
        bw.write_u16(0)
        data = bw.to_bytes()
        table = PostTable.from_reader(BinaryReader(data), len(data))

        assert table.glyph_names == []

        raw = _build_post_v2_bytes(table)
        parsed = PostTable.from_reader(BinaryReader(raw), len(raw))
        assert parsed.glyph_names == []

