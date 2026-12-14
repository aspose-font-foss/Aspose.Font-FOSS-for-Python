"""Pure-Python post Table Glyph Name & Stripper Engine (FONT-603)."""

from __future__ import annotations

from aspose_font._io import BinaryWriter
from aspose_font.ttf.tables.post import _STANDARD_NAMES, PostTable


class PostEditor:
    """Editor for OpenType post table glyph names."""

    def __init__(self, post_table: PostTable) -> None:
        """Initialize editor with a PostTable instance.

        The editor tracks modifications and regenerates to_bytes() output
        when needed. The original PostTable is not modified until apply()
        is called.

        Args:
            post_table: The PostTable instance to edit.
        """
        self._table = post_table

    def strip_names(self) -> None:
        """Remove all glyph name entries and convert to version 3.0.

        This method:
        1. Sets post.glyph_names = None
        2. Updates post.version = 0x00030000
        3. Clears _raw to force regeneration on next to_bytes() call

        For version 3.0 tables, no action is taken (already stripped).
        """
        if self._table.version == 0x00030000:
            return

        self._table.glyph_names = None
        self._table.version = 0x00030000
        self._table._raw = b""

    def rename_glyph(self, old_name: str, new_name: str) -> bool:
        """Rename a specific glyph by its current name.

        Args:
            old_name: Current glyph name to find.
            new_name: New name to assign.

        Returns:
            True if the name was found and renamed, False otherwise.

        Behavior:
            - Searches post.glyph_names for old_name
            - Updates the entry to new_name in-place
            - If post.glyph_names is None (version 3.0), no action taken
            - Returns False if old_name not found
        """
        if self._table.glyph_names is None:
            return False

        try:
            idx = self._table.glyph_names.index(old_name)
            self._table.glyph_names[idx] = new_name
            return True
        except ValueError:
            return False

    def apply(self) -> PostTable:
        """Commit changes and return updated PostTable.

        This method:
        1. Rebuilds _raw from current PostTable state
        2. Returns the updated PostTable with fresh _raw

        For version 3.0: 32 bytes total
        For version 2.0: regenerates full glyph_names section

        Returns:
            The updated PostTable with regenerated raw bytes.
        """
        if self._table._raw and self._table.version != 0x00030000:
            if self._table.version == 0x00020000 and self._table.glyph_names is not None:
                pass
            elif self._table.version == 0x00030000 and self._table.glyph_names is None:
                pass
            else:
                self._table._raw = b""

        if self._table.version == 0x00030000:
            self._table._raw = _build_post_v3_bytes(self._table)
        elif self._table.version == 0x00020000:
            self._table._raw = _build_post_v2_bytes(self._table)

        return self._table


def _build_post_v3_bytes(table: PostTable) -> bytes:
    """Build version 3.0 post table bytes.

    Version 3.0 structure (32 bytes total):
        - version: 4 bytes (0x00030000)
        - italic_angle: 4 bytes (Fixed16)
        - underline_position: 2 bytes (FWord)
        - underline_thickness: 2 bytes (FWord)
        - is_fixed_pitch: 4 bytes (uint32)
        - 16 reserved bytes (zeros)

    Args:
        table: PostTable instance with version 3.0.

    Returns:
        32-byte post table for version 3.0.
    """
    bw = BinaryWriter()
    bw.write_u32(0x00030000)
    bw.write_i32(int(table.italic_angle * 65536.0))
    bw.write_i16(int(table.underline_position))
    bw.write_i16(int(table.underline_thickness))
    bw.write_u32(table.is_fixed_pitch)
    bw.write_bytes(b"\x00" * 16)
    return bw.to_bytes()


def _build_post_v2_bytes(table: PostTable) -> bytes:
    """Build version 2.0 post table bytes.

    Version 2.0 structure (variable length):
        - Header (24 bytes):
            - version: 4 bytes (0x00020000)
            - italic_angle: 4 bytes
            - underline_position: 2 bytes
            - underline_thickness: 2 bytes
            - is_fixed_pitch: 4 bytes
            - 16 reserved bytes (zeros)
        - Name records:
            - numberofGlyphs: 2 bytes
            - glyphNameIndex: [2 * numberofGlyphs] bytes
            - names: variable-length string data

    Args:
        table: PostTable instance with version 2.0 and glyph_names.

    Returns:
        Bytes representing the version 2.0 post table.
    """
    bw = BinaryWriter()

    bw.write_u32(0x00020000)
    bw.write_i32(int(table.italic_angle * 65536.0))
    bw.write_i16(int(table.underline_position))
    bw.write_i16(int(table.underline_thickness))
    bw.write_u32(table.is_fixed_pitch)
    bw.write_bytes(b"\x00" * 16)

    if table.glyph_names is not None:
        names = table.glyph_names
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

    return bw.to_bytes()
