"""Pure-Python STAT AxisValue Builder and Editor Engine (FONT-654)."""

from __future__ import annotations

from dataclasses import dataclass

from aspose_font._io import BinaryWriter


@dataclass(slots=True)
class AxisValueRecord:
    """Internal representation of a STAT AxisValue record."""
    axis_index: int
    coordinate: float
    name_id: int
    flags: int = 0


class AxisValueBuilder:
    """Builder for OpenType STAT AxisValue records.

    Provides an incremental API to construct STAT AxisValue records
    and serialize them to binary format.

    Example:
        >>> builder = AxisValueBuilder()
        >>> builder.add_axis_value("Regular", 400.0, elidable=False)
        >>> builder.add_axis_value("Bold", 700.0, elidable=True)
        >>> binary_data = builder.serialize()
    """

    _ELIDABLE_AXIS_VALUE_NAME_FLAG: int = 0x0002

    def __init__(self) -> None:
        """Initialize an empty AxisValueBuilder."""
        self._axis_values: list[AxisValueRecord] = []

    def add_axis_value(
        self,
        name: str,
        value: float,
        flags: int = 0,
        elidable: bool = False,
    ) -> None:
        """Add an AxisValue record.

        Args:
            name: Name string for the value (used to compute name_id).
            value: Coordinate value for this axis position.
            flags: Raw flags integer (optional, default 0).
            elidable: If True, sets the elidable-axis-value-name flag (bit 1).

        Note:
            The elidable flag (bit 1, 0x0002) is set when elidable=True,
            regardless of any flags passed. This is the OpenType STAT
            specification for elidable axis values.
        """
        if elidable:
            flags |= self._ELIDABLE_AXIS_VALUE_NAME_FLAG

        name_id = self._compute_name_id(name)
        self._axis_values.append(AxisValueRecord(
            axis_index=0,
            coordinate=value,
            name_id=name_id,
            flags=flags,
        ))

    def edit_axis_value(self, index: int, **kwargs) -> None:
        """Edit an existing AxisValue record.

        Args:
            index: Zero-based index of the AxisValue to edit.
            **kwargs: Fields to update (name_id, coordinate, flags, elidable).

        Raises:
            IndexError: If index is out of range.
        """
        if index < 0 or index >= len(self._axis_values):
            raise IndexError(f"AxisValue index {index} out of range")

        record = self._axis_values[index]

        if "elidable" in kwargs:
            elidable = kwargs.pop("elidable")
            if elidable:
                record.flags |= self._ELIDABLE_AXIS_VALUE_NAME_FLAG
            else:
                record.flags &= ~self._ELIDABLE_AXIS_VALUE_NAME_FLAG

        for key, value in kwargs.items():
            if hasattr(record, key):
                setattr(record, key, value)

    def remove_axis_value(self, index: int) -> None:
        """Remove an AxisValue record by index.

        Args:
            index: Zero-based index of the AxisValue to remove.

        Raises:
            IndexError: If index is out of range.
        """
        if index < 0 or index >= len(self._axis_values):
            raise IndexError(f"AxisValue index {index} out of range")
        del self._axis_values[index]

    def serialize(self) -> bytes:
        """Serialize all AxisValue records to STAT table binary format.

        Returns:
            bytes: Serialized STAT table (format 1.1) containing all AxisValue records.

        Note:
            The serialized table includes:
            - STAT table header (version 1.1)
            - DesignAxis records (auto-generated from added values)
            - AxisValue offsets array
            - AxisValue records (Format 4 for multi-axis)
        """
        w = BinaryWriter()

        design_axis_size = 8
        design_axis_count = self._compute_design_axis_count()
        design_axes_offset = 20
        axis_value_count = len(self._axis_values)
        axis_value_offsets_offset = design_axes_offset + (design_axis_count * design_axis_size)

        version_major = 1
        version_minor = 1

        w.write_u16(version_major)
        w.write_u16(version_minor)
        w.write_u16(design_axis_size)
        w.write_u16(design_axis_count)
        w.write_u32(design_axes_offset)
        w.write_u16(axis_value_count)
        w.write_u32(axis_value_offsets_offset)
        w.write_u16(2)

        self._write_design_axes(w)
        self._write_axis_value_offsets(w)
        self._write_axis_value_records(w)

        return w.to_bytes()

    def _compute_name_id(self, name: str) -> int:
        """Compute a name_id from a name string.

        For simplicity, returns a placeholder name_id (e.g., 256 + current count).
        In a full implementation, this would manage a name table.

        Args:
            name: The name string to convert.

        Returns:
            int: A name_id value for the name table.
        """
        return 256 + len(self._axis_values)

    def _compute_design_axis_count(self) -> int:
        """Compute the number of unique design axes."""
        unique_axes: set[int] = set()
        for record in self._axis_values:
            unique_axes.add(record.axis_index)
        return max(len(unique_axes), 1)

    def _write_design_axes(self, writer: BinaryWriter) -> None:
        """Write DesignAxis records."""
        for i in range(self._compute_design_axis_count()):
            writer.write_bytes(f"AXIS{i}".encode("ascii").ljust(4, b"\x00")[:4])
            writer.write_u16(256 + i)
            writer.write_u16(i)

    def _write_axis_value_offsets(self, writer: BinaryWriter) -> None:
        """Write AxisValueOffset array."""
        axis_value_offsets_offset = 20 + (self._compute_design_axis_count() * 8)
        current_offset = self._calculate_first_axis_value_offset()
        offsets = []
        for _ in self._axis_values:
            offsets.append(current_offset)
            current_offset += self._calculate_axis_value_size()
        for offset in offsets:
            writer.write_u16(offset - axis_value_offsets_offset)

    def _calculate_first_axis_value_offset(self) -> int:
        """Calculate offset where AxisValue records begin."""
        design_axis_count = self._compute_design_axis_count()
        axis_value_offsets_offset = 20 + (design_axis_count * 8)
        return axis_value_offsets_offset + (2 * len(self._axis_values))

    def _calculate_axis_value_size(self) -> int:
        """Calculate size of a Format 4 AxisValue record."""
        return 8 + (1 * 6)

    def _write_axis_value_records(self, writer: BinaryWriter) -> None:
        """Write all AxisValue records in Format 4."""
        for record in self._axis_values:
            writer.write_u16(4)
            writer.write_u16(record.flags)
            writer.write_u16(record.name_id)
            writer.write_u16(1)
            writer.write_u16(record.axis_index)
            self._write_fixed_16_16(writer, record.coordinate)

    def _write_fixed_16_16(self, writer: BinaryWriter, value: float) -> None:
        """Write a float as Fixed16.16."""
        fixed = int(round(value * 65536.0))
        if not (-0x80000000 <= fixed <= 0x7FFFFFFF):
            raise ValueError(f"Value {value} is outside Fixed16.16 range")
        writer.write_i32(fixed)
