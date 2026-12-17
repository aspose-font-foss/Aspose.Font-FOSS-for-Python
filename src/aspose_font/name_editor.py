"""Pure-Python OpenType name Table Editor & Rebrander (FONT-584)."""

from __future__ import annotations

from dataclasses import dataclass

from aspose_font.ttf.tables.name import NameTable

__all__ = ["NameEditor"]


@dataclass(slots=True)
class NameEditor:
    """Editor for OpenType name table entries.

    Provides methods to update existing name records or add new ones,
    wrapping the underlying NameTable.replace_name() method.

    Example:
        >>> loader = FontLoader.open("font.ttf")
        >>> name_table = loader.font.ttf_tables.name
        >>> editor = NameEditor()
        >>> updated = editor.replace_name(name_table, 1, "New Font Name")
    """

    def replace_name(
        self, name_table: NameTable, name_id: int, new_value: str
    ) -> NameTable:
        """Replace or add a name record for the given name_id.

        Args:
            name_table: The NameTable instance to modify.
            name_id: The name ID to update (e.g., 1 for font name, 2 for style name).
            new_value: The new string value for the name record.

        Returns:
            The same NameTable instance with the updated records.

        Raises:
            ValueError: If name_id is out of valid range (0-65535).
        """
        if not (0 <= name_id <= 65535):
            raise ValueError(f"name_id must be between 0 and 65535, got {name_id}")

        name_table.replace_name(name_id, new_value)
        return name_table
