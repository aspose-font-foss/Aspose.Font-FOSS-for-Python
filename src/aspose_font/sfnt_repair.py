"""SFNT table directory & checksum repair engine (FONT-612)."""

from __future__ import annotations

from dataclasses import dataclass

from aspose_font._exceptions import FontParseException
from aspose_font.serializer import TtfSerializer


@dataclass(frozen=True, slots=True)
class _TableRecord:
    """Represents one table directory entry."""
    tag: str
    checksum: int
    offset: int
    length: int


@dataclass(frozen=True, slots=True)
class SfntRepairResult:
    """Repair results with metadata."""
    is_repaired: bool
    was_reordered: bool
    checksums_repaired: list[str]
    order_repaired: bool
    repaired_sfnt: bytes


def repair_sfnt(sfnt_bytes: bytes) -> SfntRepairResult:
    """Parse SFNT, repair checksums and ordering, return corrected binary and metadata.

    Args:
        sfnt_bytes: Raw SFNT font binary data

    Returns:
        SfntRepairResult containing repaired binary and metadata about what was repaired

    Raises:
        FontParseException: If input is not a valid SFNT font
    """
    if len(sfnt_bytes) < 12:
        raise FontParseException("SFNT file too small (must be at least 12 bytes)")

    version = sfnt_bytes[0:4]
    if version not in (b"\x00\x01\x00\x00", b"OTTO", b"true", b"typ1"):
        raise FontParseException(f"Invalid SFNT version: {version.hex()}")

    num_tables = int.from_bytes(sfnt_bytes[4:6], "big")
    if num_tables == 0:
        raise FontParseException("SFNT has zero tables")

    directory_size = 12 + num_tables * 16
    if len(sfnt_bytes) < directory_size:
        raise FontParseException(
            f"SFNT too small for directory: expected {directory_size} bytes, got {len(sfnt_bytes)}"
        )

    tables = _parse_sfnt_directory(sfnt_bytes, num_tables)
    table_data = _extract_table_data(sfnt_bytes, tables)
    tables_dict = {t.tag: t for t in tables}

    issues = _detect_issues(tables, table_data, tables_dict)

    if not issues:
        return SfntRepairResult(
            is_repaired=False,
            was_reordered=False,
            checksums_repaired=[],
            order_repaired=False,
            repaired_sfnt=sfnt_bytes,
        )

    sorted_tables = sorted(tables, key=lambda t: t.tag)
    is_reordered = sorted_tables != tables
    checksums_repaired = [t.tag for t in tables if t.checksum != _compute_table_checksum(table_data[t.tag])]

    if is_reordered or checksums_repaired:
        repaired = _rebuild_sfnt(sfnt_bytes[0:4], sorted_tables, table_data)
        return SfntRepairResult(
            is_repaired=True,
            was_reordered=is_reordered,
            checksums_repaired=checksums_repaired,
            order_repaired=is_reordered,
            repaired_sfnt=repaired,
        )

    return SfntRepairResult(
        is_repaired=False,
        was_reordered=False,
        checksums_repaired=[],
        order_repaired=False,
        repaired_sfnt=sfnt_bytes,
    )


def _parse_sfnt_directory(sfnt_bytes: bytes, num_tables: int) -> list[_TableRecord]:
    """Parse SFNT header and table directory."""
    tables = []
    for i in range(num_tables):
        base = 12 + i * 16
        tag = sfnt_bytes[base : base + 4].decode("latin-1")
        checksum = int.from_bytes(sfnt_bytes[base + 4 : base + 8], "big")
        offset = int.from_bytes(sfnt_bytes[base + 8 : base + 12], "big")
        length = int.from_bytes(sfnt_bytes[base + 12 : base + 16], "big")
        tables.append(_TableRecord(tag=tag, checksum=checksum, offset=offset, length=length))
    return tables


def _extract_table_data(sfnt_bytes: bytes, tables: list[_TableRecord]) -> dict[str, bytes]:
    """Extract table data blobs from SFNT bytes."""
    table_data = {}
    for table in tables:
        table_data[table.tag] = sfnt_bytes[table.offset : table.offset + table.length]
    return table_data


def _compute_table_checksum(data: bytes) -> int:
    """Compute SFNT table checksum (matches TtfSerializer._compute_table_checksum)."""
    padded = data + (b"\x00" * ((4 - (len(data) % 4)) % 4))
    total = 0
    for i in range(0, len(padded), 4):
        total = (total + int.from_bytes(padded[i : i + 4], "big")) & 0xFFFFFFFF
    return total


def _detect_issues(
    tables: list[_TableRecord], table_data: dict[str, bytes], tables_dict: dict[str, _TableRecord]
) -> list[str]:
    """Detect checksum and ordering issues. Returns list of issue descriptions."""
    issues = []

    for table in tables:
        table_data_bytes = table_data[table.tag]
        # Zero out head checksum adjustment for comparison (matches _rebuild_sfnt behavior)
        if table.tag == "head" and len(table_data_bytes) >= 12:
            table_data_bytes = (
                table_data_bytes[:8] + b"\x00\x00\x00\x00" + table_data_bytes[12:]
            )
        expected_checksum = _compute_table_checksum(table_data_bytes)
        if expected_checksum != table.checksum:
            issues.append(f"checksum-mismatch:{table.tag}:stored={table.checksum:08X},computed={expected_checksum:08X}")

    sorted_tags = sorted(t.tag for t in tables)
    current_tags = [t.tag for t in tables]
    if current_tags != sorted_tags:
        issues.append(f"order-mismatch:current={current_tags},expected={sorted_tags}")

    return issues


def _rebuild_sfnt(sfnt_version: bytes, tables: list[_TableRecord], table_data: dict[str, bytes]) -> bytes:
    """Reconstruct SFNT with sorted tables and correct checksums."""
    num_tables = len(tables)
    max_power = 1 << (num_tables.bit_length() - 1) if num_tables > 0 else 1
    search_range = max_power * 16
    entry_selector = (num_tables.bit_length() - 1) if num_tables > 0 else 0
    range_shift = num_tables * 16 - search_range

    from aspose_font._io import BinaryWriter
    writer = BinaryWriter()
    writer.write_bytes(sfnt_version)
    writer.write_u16(num_tables)
    writer.write_u16(search_range)
    writer.write_u16(entry_selector)
    writer.write_u16(range_shift)

    # Prepare table data with head adjustment zeroed for checksum computation
    for_head = dict(table_data)
    if "head" in for_head and len(for_head["head"]) >= 12:
        mutable = bytearray(for_head["head"])
        mutable[8:12] = b"\x00\x00\x00\x00"
        for_head["head"] = bytes(mutable)

    entries = []
    data_start = 12 + num_tables * 16
    cursor = data_start

    for table in tables:
        blob = for_head[table.tag]
        cursor = (cursor + 3) & ~3
        checksum = TtfSerializer._compute_table_checksum(blob)
        entries.append({"tag": table.tag, "checksum": checksum, "offset": cursor, "length": len(blob)})
        cursor += len(blob)

    for entry in entries:
        writer.write_tag(entry["tag"])
        writer.write_u32(entry["checksum"])
        writer.write_u32(entry["offset"])
        writer.write_u32(entry["length"])

    for entry in entries:
        while writer.tell() < entry["offset"]:
            writer.write_u8(0)
        writer.write_bytes(for_head[entry["tag"]])

    out = bytearray(writer.to_bytes())
    head_entry = next((e for e in entries if e["tag"] == "head"), None)
    if head_entry is not None and head_entry["length"] >= 12:
        adjustment = TtfSerializer._compute_head_checksum_adjustment(bytes(out))
        out[head_entry["offset"] + 8 : head_entry["offset"] + 12] = adjustment.to_bytes(4, "big")

    return bytes(out)
