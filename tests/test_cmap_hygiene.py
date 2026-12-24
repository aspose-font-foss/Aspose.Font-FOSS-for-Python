"""Tests for cmap_hygiene module (FONT-692)."""

from __future__ import annotations

from aspose_font._io import BinaryWriter
from aspose_font.cmap_hygiene import CmapHygieneAnalyzer
from aspose_font.ttf.font import TtfFont
from aspose_font.ttf.tables.cmap import CmapSubtable, CmapTable


def _inject_synthetic_cmap_subtables(
    font: TtfFont, mappings_list: list[dict[int, int]]
) -> None:
    """Helper to inject synthetic cmap subtables for testing.

    Args:
        font: TtfFont to modify
        mappings_list: List of dicts, each mapping codepoint->GID
    """
    subtables: list[CmapSubtable] = []
    for mapping in mappings_list:
        subtables.append(
            CmapSubtable(
                platform_id=3,
                encoding_id=1,
                format=4,
                _mapping=mapping,
            )
        )

    raw_bytes = _build_cmap_raw(subtables)
    cmap_table = CmapTable(subtables=subtables, _raw=raw_bytes)
    font.ttf_tables.cmap = cmap_table


def _build_cmap_raw(subtables: list[CmapSubtable]) -> bytes:
    """Build raw cmap table bytes from subtables."""
    w = BinaryWriter()
    w.write_u16(0)
    w.write_u16(len(subtables))

    offset = 4 + len(subtables) * 8
    for subtable in subtables:
        w.write_u16(subtable.platform_id)
        w.write_u16(subtable.encoding_id)
        w.write_u32(offset)
        offset += 4

    for subtable in subtables:
        w.write_u16(subtable.format)
        mapping = subtable._mapping
        pairs = sorted((cp, gid & 0xFFFF) for cp, gid in mapping.items() if 0 <= cp <= 0xFFFF)
        cps = [cp for cp, _ in pairs]
        gids = [gid for _, gid in pairs]
        seg_count = len(cps) + 1
        seg_count_x2 = seg_count * 2
        max_power = 1 << (seg_count.bit_length() - 1)
        search_range = max_power * 2
        entry_selector = 0
        while (1 << entry_selector) < max_power:
            entry_selector += 1
        range_shift = seg_count_x2 - search_range

        w.write_u16(16 + seg_count * 8 + len(gids) * 2)
        w.write_u16(0)
        w.write_u16(seg_count_x2)
        w.write_u16(search_range)
        w.write_u16(entry_selector)
        w.write_u16(range_shift)

        for cp in cps:
            w.write_u16(cp)
        w.write_u16(0xFFFF)
        w.write_u16(0)

        for cp in cps:
            w.write_u16(cp)
        w.write_u16(0xFFFF)

        for _ in cps:
            w.write_i16(0)
        w.write_i16(1)

        ro = 2 * seg_count
        for _ in cps:
            w.write_u16(ro)
        w.write_u16(0)

        for gid in gids:
            w.write_u16(gid)

    return w.to_bytes()


def test_analyzes_empty_cmap_returns_empty_list() -> None:
    """Empty cmap with no subtables returns empty issue list."""
    subtables: list[CmapSubtable] = []
    cmap_table = CmapTable(subtables=subtables, _raw=b"\x00\x00\x00\x00")

    analyzer = CmapHygieneAnalyzer()
    issues = analyzer.analyze(cmap_table)

    assert issues == []


def test_analyzes_clean_cmap_returns_empty_list() -> None:
    """Valid cmap with single subtable and no issues returns empty list."""
    mapping = {0x0041: 1, 0x0042: 2, 0x0043: 3}
    subtables = [
        CmapSubtable(platform_id=3, encoding_id=1, format=4, _mapping=mapping),
    ]
    cmap_table = CmapTable(subtables=subtables, _raw=b"\x00" * 100)

    analyzer = CmapHygieneAnalyzer()
    issues = analyzer.analyze(cmap_table)

    assert issues == []


def test_detects_duplicate_codepoints_across_subtables() -> None:
    """Duplicate codepoints across subtables are reported."""
    mapping1 = {0x0041: 1, 0x0042: 2}
    mapping2 = {0x0041: 3, 0x0043: 4}

    subtables = [
        CmapSubtable(platform_id=3, encoding_id=1, format=4, _mapping=mapping1),
        CmapSubtable(platform_id=3, encoding_id=10, format=4, _mapping=mapping2),
    ]
    cmap_table = CmapTable(subtables=subtables, _raw=b"\x00" * 100)

    analyzer = CmapHygieneAnalyzer()
    issues = analyzer.analyze(cmap_table)

    duplicate_issues = [i for i in issues if i.type == "duplicate_codepoint"]
    assert len(duplicate_issues) == 1
    assert duplicate_issues[0].codepoint == 0x0041
    assert duplicate_issues[0].subtable_index == 0
    assert duplicate_issues[0].second_subtable_index == 1


def test_detects_unsorted_entries_in_subtable() -> None:
    """Unsorted codepoints within a subtable are detected."""
    mapping = {0x0041: 1, 0x0043: 2, 0x0042: 3}

    subtables = [
        CmapSubtable(platform_id=3, encoding_id=1, format=4, _mapping=mapping),
    ]
    cmap_table = CmapTable(subtables=subtables, _raw=b"\x00" * 100)

    analyzer = CmapHygieneAnalyzer()
    issues = analyzer.analyze(cmap_table)

    unsorted_issues = [i for i in issues if i.type == "unsorted_entries"]
    assert len(unsorted_issues) == 1
    assert unsorted_issues[0].subtable_index == 0


def test_detects_overlapping_codepoint_ranges() -> None:
    """Overlapping codepoint ranges between subtables are detected."""
    mapping1 = {0x0041: 1, 0x0042: 2, 0x0043: 3}
    mapping2 = {0x0042: 4, 0x0043: 5, 0x0044: 6}

    subtables = [
        CmapSubtable(platform_id=3, encoding_id=1, format=4, _mapping=mapping1),
        CmapSubtable(platform_id=3, encoding_id=10, format=4, _mapping=mapping2),
    ]
    cmap_table = CmapTable(subtables=subtables, _raw=b"\x00" * 100)

    analyzer = CmapHygieneAnalyzer()
    issues = analyzer.analyze(cmap_table)

    overlap_issues = [i for i in issues if i.type == "overlap"]
    assert len(overlap_issues) == 2
    overlap_cps = {i.codepoint for i in overlap_issues}
    assert 0x0042 in overlap_cps
    assert 0x0043 in overlap_cps


def test_issue_structure_contains_required_fields() -> None:
    """Each issue has required fields: type, subtable_index, message."""
    mapping1 = {0x0041: 1}
    mapping2 = {0x0041: 2}

    subtables = [
        CmapSubtable(platform_id=3, encoding_id=1, format=4, _mapping=mapping1),
        CmapSubtable(platform_id=3, encoding_id=10, format=4, _mapping=mapping2),
    ]
    cmap_table = CmapTable(subtables=subtables, _raw=b"\x00" * 100)

    analyzer = CmapHygieneAnalyzer()
    issues = analyzer.analyze(cmap_table)

    assert len(issues) >= 1
    for issue in issues:
        assert hasattr(issue, "type")
        assert hasattr(issue, "subtable_index")
        assert hasattr(issue, "message")
        assert isinstance(issue.type, str)
        assert issue.subtable_index is None or isinstance(issue.subtable_index, int)
        assert isinstance(issue.message, str)


def test_returns_all_issue_types_combination() -> None:
    """Multiple issue types are detected in single run."""
    mapping1 = {0x0043: 1, 0x0041: 2}
    mapping2 = {0x0041: 3, 0x0042: 4}

    subtables = [
        CmapSubtable(platform_id=3, encoding_id=1, format=4, _mapping=mapping1),
        CmapSubtable(platform_id=3, encoding_id=10, format=4, _mapping=mapping2),
    ]
    cmap_table = CmapTable(subtables=subtables, _raw=b"\x00" * 100)

    analyzer = CmapHygieneAnalyzer()
    issues = analyzer.analyze(cmap_table)

    issue_types = {i.type for i in issues}
    assert "unsorted_entries" in issue_types
    assert "duplicate_codepoint" in issue_types
    assert "overlap" in issue_types
