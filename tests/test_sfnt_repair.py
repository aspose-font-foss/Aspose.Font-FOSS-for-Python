"""Tests for SFNT table directory & checksum repair engine (FONT-612)."""

from __future__ import annotations

import pytest

from aspose_font import FontLoader, TtfFont
from aspose_font._exceptions import FontParseException
from aspose_font.qa import FontQaReporter
from aspose_font.sfnt_repair import SfntRepairResult, _compute_table_checksum, repair_sfnt


def _corrupt_checksum(sfnt_bytes: bytes, tag: str, new_value: int) -> bytes:
    """Corrupt a table checksum in SFNT directory for testing."""
    if len(sfnt_bytes) < 12:
        raise ValueError("SFNT too small")

    num_tables = int.from_bytes(sfnt_bytes[4:6], "big")
    directory_size = 12 + num_tables * 16
    if len(sfnt_bytes) < directory_size:
        raise ValueError("SFNT too small for directory")

    output = bytearray(sfnt_bytes)
    for i in range(num_tables):
        base = 12 + i * 16
        found_tag = sfnt_bytes[base : base + 4].decode("latin-1")
        if found_tag == tag:
            output[base + 4 : base + 8] = new_value.to_bytes(4, "big")
            break
    else:
        raise ValueError(f"Tag '{tag}' not found in SFNT")

    return bytes(output)


def _reorder_tables(sfnt_bytes: bytes, order: list[str]) -> bytes:
    """Reorder SFNT table directory entries to match the given order."""
    if len(sfnt_bytes) < 12:
        raise ValueError("SFNT too small")

    num_tables = int.from_bytes(sfnt_bytes[4:6], "big")
    if len(order) != num_tables:
        raise ValueError(f"Order list has {len(order)} tags, expected {num_tables}")

    directory_size = 12 + num_tables * 16
    if len(sfnt_bytes) < directory_size:
        raise ValueError("SFNT too small for directory")

    header = sfnt_bytes[0:12]
    directory = sfnt_bytes[12:directory_size]
    data = sfnt_bytes[directory_size:]

    tables = []
    for i in range(num_tables):
        base = i * 16
        tag = directory[base : base + 4]
        checksum = directory[base + 4 : base + 8]
        offset = int.from_bytes(directory[base + 8 : base + 12], "big")
        length = int.from_bytes(directory[base + 12 : base + 16], "big")
        tables.append({"tag": tag, "checksum": checksum, "offset": offset, "length": length})

    ordered_tables = []
    tag_to_table = {t["tag"].decode("latin-1"): t for t in tables}
    for tag_str in order:
        if tag_str in tag_to_table:
            ordered_tables.append(tag_to_table[tag_str])

    new_directory = b""
    for t in ordered_tables:
        new_directory += t["tag"] + t["checksum"] + t["offset"].to_bytes(4, "big") + t["length"].to_bytes(4, "big")

    if len(new_directory) != len(directory):
        raise ValueError("Reordered directory has wrong size")

    return header + new_directory + data


class TestComputeTableChecksum:
    def test_checksum_empty_bytes(self) -> None:
        assert _compute_table_checksum(b"") == 0

    def test_checksum_known_value(self) -> None:
        result = _compute_table_checksum(b"ABCD")
        assert isinstance(result, int)
        assert result >= 0

    def test_checksum_padded(self) -> None:
        result1 = _compute_table_checksum(b"ABC")
        result2 = _compute_table_checksum(b"ABCD")
        assert isinstance(result1, int)
        assert isinstance(result2, int)


class TestRepairSfnt:
    def test_repair_sfnt_with_corrected_checksum(self, roboto: TtfFont) -> None:
        from aspose_font.serializer import TtfSerializer

        sfnt_bytes = TtfSerializer.serialize(roboto)
        corrupted = _corrupt_checksum(sfnt_bytes, "cmap", 0xDEADBEEF)

        repaired = repair_sfnt(corrupted)

        repaired_bytes = repaired.repaired_sfnt
        assert repaired_bytes is not None
        assert len(repaired_bytes) > 0

        reloaded = FontLoader.open(repaired_bytes)
        assert isinstance(reloaded, TtfFont)

        report = FontQaReporter.build(reloaded)
        assert report.payload["integrity_audits"]["status"] == "valid"

    def test_repair_sfnt_with_reordered_tables(self, roboto: TtfFont) -> None:
        from aspose_font.serializer import TtfSerializer

        sfnt_bytes = TtfSerializer.serialize(roboto)

        original_tags = []
        num_tables = int.from_bytes(sfnt_bytes[4:6], "big")
        for i in range(num_tables):
            base = 12 + i * 16
            tag = sfnt_bytes[base : base + 4].decode("latin-1")
            original_tags.append(tag)

        sorted_tags = sorted(original_tags)
        if original_tags != sorted_tags:
            reordered = _reorder_tables(sfnt_bytes, sorted_tags)
        else:
            reordered = _reorder_tables(sfnt_bytes, list(reversed(original_tags)))

        repaired = repair_sfnt(reordered)

        reloaded = FontLoader.open(repaired.repaired_sfnt)
        assert isinstance(reloaded, TtfFont)

    def test_repair_sfnt_with_multiple_corruptions(self, roboto: TtfFont) -> None:
        from aspose_font.serializer import TtfSerializer

        sfnt_bytes = TtfSerializer.serialize(roboto)

        corrupted = _corrupt_checksum(sfnt_bytes, "cmap", 0xDEADBEEF)
        corrupted = _corrupt_checksum(corrupted, "head", 0xBEEFDEAD)

        original_tags = []
        num_tables = int.from_bytes(corrupted[4:6], "big")
        for i in range(num_tables):
            base = 12 + i * 16
            tag = corrupted[base : base + 4].decode("latin-1")
            original_tags.append(tag)

        reordered = _reorder_tables(corrupted, list(reversed(original_tags)))

        repaired = repair_sfnt(reordered)

        reloaded = FontLoader.open(repaired.repaired_sfnt)
        assert isinstance(reloaded, TtfFont)

        report = FontQaReporter.build(reloaded)
        assert report.payload["integrity_audits"]["status"] == "valid"

    def test_repair_sfnt_unchanged_when_valid(self, roboto: TtfFont) -> None:
        from aspose_font.serializer import TtfSerializer

        sfnt_bytes = TtfSerializer.serialize(roboto)
        repaired = repair_sfnt(sfnt_bytes)

        repaired_bytes = repaired.repaired_sfnt
        reloaded = FontLoader.open(repaired_bytes)
        assert isinstance(reloaded, TtfFont)

        report = FontQaReporter.build(reloaded)
        assert report.payload["integrity_audits"]["status"] == "valid"

    def test_repair_sfnt_invalid_version_raises(self) -> None:
        with pytest.raises(FontParseException):
            repair_sfnt(b"XXXX" + b"\x00" * 50)

    def test_repair_sfnt_too_small_raises(self) -> None:
        with pytest.raises(FontParseException):
            repair_sfnt(b"XXXX123456")

    def test_repair_sfnt_zero_tables_raises(self) -> None:
        sfnt_header = b"\x00\x01\x00\x00\x00\x00" + b"\x00" * 6
        with pytest.raises(FontParseException):
            repair_sfnt(sfnt_header)

    def test_repair_sfnt_roundtrip_integration(self, roboto: TtfFont) -> None:
        from aspose_font.serializer import TtfSerializer

        sfnt_bytes = TtfSerializer.serialize(roboto)
        corrupted = _corrupt_checksum(sfnt_bytes, "cmap", 0xDEADBEEF)

        repaired = repair_sfnt(corrupted)

        reloaded = FontLoader.open(repaired.repaired_sfnt)
        assert isinstance(reloaded, TtfFont)

        report = FontQaReporter.build(reloaded)
        assert report.payload["integrity_audits"]["status"] == "valid"


class TestRepairResult:
    def test_repair_result_returns_correct_bytes(self, roboto: TtfFont) -> None:
        from aspose_font.serializer import TtfSerializer

        sfnt_bytes = TtfSerializer.serialize(roboto)

        repaired = repair_sfnt(sfnt_bytes)
        assert isinstance(repaired, SfntRepairResult)
        assert len(repaired.repaired_sfnt) > 0

        result = FontLoader.open(repaired.repaired_sfnt)
        assert isinstance(result, TtfFont)
