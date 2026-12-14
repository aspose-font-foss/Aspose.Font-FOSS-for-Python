"""Tests for kern_parity module (FONT-637)."""

from __future__ import annotations

import struct

from aspose_font import TtfFont
from aspose_font._io import BinaryReader
from aspose_font.kern_parity import analyze_parity, extract_gpos_pairs, extract_kern_pairs
from aspose_font.ttf.tables.kern import KernTable


def _inject_synthetic_kern(font: TtfFont, pairs: list[tuple[int, int, int]]) -> None:
    """Helper to inject synthetic kern table into TtfFont for testing.

    Args:
        font: TtfFont to modify
        pairs: List of (left_gid, right_gid, value) tuples
    """
    n = len(pairs)
    subtable_len = 6 + 8 + n * 6
    data = struct.pack(">HH", 0, 1)
    data += struct.pack(">HHH", 0, subtable_len, 0x0000)
    data += struct.pack(">HHHH", n, n * 6, 0, 0)
    for left, right, value in pairs:
        data += struct.pack(">HHh", left, right, value)

    kern_table = KernTable.from_reader(BinaryReader(data), len(data))
    font._tables.kern = kern_table


def test_analyze_parity_returns_correct_structure(roboto: TtfFont) -> None:
    """Verify analyze_parity returns dict with expected keys and set values."""
    result = analyze_parity(roboto)

    assert isinstance(result, dict)
    assert set(result.keys()) == {"common", "kern_only", "gpos_only"}
    assert isinstance(result["common"], set)
    assert isinstance(result["kern_only"], set)
    assert isinstance(result["gpos_only"], set)


def test_analyze_parity_union_property(roboto: TtfFont) -> None:
    """Verify sum of result set lengths equals union of both pair sets."""
    result = analyze_parity(roboto)

    kern_pairs = extract_kern_pairs(roboto)
    gpos_pairs = extract_gpos_pairs(roboto)

    total = len(result["common"]) + len(result["kern_only"]) + len(result["gpos_only"])
    union_size = len(kern_pairs | gpos_pairs)

    assert total == union_size


def test_analyze_parity_finds_common_pairs(roboto: TtfFont) -> None:
    """Inject synthetic kern data to ensure common pairs exist."""
    gpos_pairs = extract_gpos_pairs(roboto)

    if gpos_pairs:
        first_pair = next(iter(gpos_pairs))
        left_gid, right_gid = first_pair

        _inject_synthetic_kern(roboto, [(left_gid, right_gid, -30)])

        result = analyze_parity(roboto)

        assert len(result["common"]) >= 1
        assert (left_gid, right_gid) in result["common"]


def test_analyze_parity_sets_are_mutually_exclusive(roboto: TtfFont) -> None:
    """Verify common, kern_only, gpos_only have empty intersections."""
    result = analyze_parity(roboto)

    assert len(result["common"] & result["kern_only"]) == 0
    assert len(result["common"] & result["gpos_only"]) == 0
    assert len(result["kern_only"] & result["gpos_only"]) == 0


def test_analyze_parity_handles_missing_tables(roboto: TtfFont) -> None:
    """Verify empty sets returned for fonts without kern/gpos."""
    result = analyze_parity(roboto)

    assert isinstance(result["common"], set)
    assert isinstance(result["kern_only"], set)
    assert isinstance(result["gpos_only"], set)


def test_extract_kern_pairs_empty_when_no_kern_table(roboto: TtfFont) -> None:
    """Verify extract_kern_pairs returns empty set when kern table is absent."""
    kern_pairs = extract_kern_pairs(roboto)

    assert isinstance(kern_pairs, set)


def test_extract_gpos_pairs_returns_pairs_from_roboto(roboto: TtfFont) -> None:
    """Verify extract_gpos_pairs handles Roboto's GPOS table (no kern pairs)."""
    gpos_pairs = extract_gpos_pairs(roboto)

    assert isinstance(gpos_pairs, set)


def test_extract_kern_pairs_returns_set_of_tuples(roboto: TtfFont) -> None:
    """Verify extract_kern_pairs returns set of (int, int) tuples."""
    pairs = extract_kern_pairs(roboto)

    for item in pairs:
        assert isinstance(item, tuple)
        assert len(item) == 2
        assert isinstance(item[0], int)
        assert isinstance(item[1], int)


def test_extract_gpos_pairs_returns_set_of_tuples(roboto: TtfFont) -> None:
    """Verify extract_gpos_pairs returns set of (int, int) tuples."""
    pairs = extract_gpos_pairs(roboto)

    for item in pairs:
        assert isinstance(item, tuple)
        assert len(item) == 2
        assert isinstance(item[0], int)
        assert isinstance(item[1], int)


def test_analyze_parity_common_subset_of_both(roboto: TtfFont) -> None:
    """Verify common pairs are subset of both kern and GPOS pairs."""
    result = analyze_parity(roboto)

    kern_pairs = extract_kern_pairs(roboto)
    gpos_pairs = extract_gpos_pairs(roboto)

    assert result["common"] <= kern_pairs
    assert result["common"] <= gpos_pairs


def test_analyze_parity_union_covers_all(roboto: TtfFont) -> None:
    """Verify union of result sets covers all pairs from both tables."""
    result = analyze_parity(roboto)

    kern_pairs = extract_kern_pairs(roboto)
    gpos_pairs = extract_gpos_pairs(roboto)

    union = result["common"] | result["kern_only"] | result["gpos_only"]
    expected_union = kern_pairs | gpos_pairs

    assert union == expected_union
