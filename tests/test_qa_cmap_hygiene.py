"""Tests for cmap_hygiene QA integration (FONT-694)."""

from __future__ import annotations

import copy

from aspose_font import CffFont, TtfFont
from aspose_font._io import BinaryWriter
from aspose_font.qa import FontQaReporter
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


def test_cmap_hygiene_section_exists(roboto: TtfFont) -> None:
    """Verify cmap_hygiene section exists in QA report payload."""
    report = FontQaReporter.build(roboto)
    payload = report.payload
    assert "cmap_hygiene" in payload
    cmap_hygiene = payload["cmap_hygiene"]
    assert isinstance(cmap_hygiene, dict)


def test_cmap_hygiene_has_status(roboto: TtfFont) -> None:
    """Verify cmap_hygiene has status field."""
    report = FontQaReporter.build(roboto)
    cmap_hygiene = report.payload["cmap_hygiene"]
    assert "status" in cmap_hygiene
    assert cmap_hygiene["status"] in ("valid", "issues_found")


def test_cmap_hygiene_has_issue_counts(roboto: TtfFont) -> None:
    """Verify cmap_hygiene has issue count fields."""
    report = FontQaReporter.build(roboto)
    cmap_hygiene = report.payload["cmap_hygiene"]
    assert "issue_count" in cmap_hygiene
    assert "blocker_count" in cmap_hygiene
    assert "warning_count" in cmap_hygiene
    assert isinstance(cmap_hygiene["issue_count"], int)
    assert isinstance(cmap_hygiene["blocker_count"], int)
    assert isinstance(cmap_hygiene["warning_count"], int)


def test_cmap_hygiene_has_issues_list(roboto: TtfFont) -> None:
    """Verify cmap_hygiene has issues list field."""
    report = FontQaReporter.build(roboto)
    cmap_hygiene = report.payload["cmap_hygiene"]
    assert "issues" in cmap_hygiene
    assert isinstance(cmap_hygiene["issues"], list)
    for issue in cmap_hygiene["issues"]:
        assert isinstance(issue, dict)
        assert "type" in issue
        assert "message" in issue


def test_cmap_hygiene_detects_duplicate_codepoints(roboto: TtfFont) -> None:
    """Verify duplicate codepoints across subtables are detected in QA report."""
    font = copy.deepcopy(roboto)
    _inject_synthetic_cmap_subtables(
        font,
        [
            {0x0041: 1, 0x0042: 2},
            {0x0041: 3, 0x0043: 4},
        ],
    )

    report = FontQaReporter.build(font)
    cmap_hygiene = report.payload["cmap_hygiene"]

    duplicate_issues = [i for i in cmap_hygiene.get("issues", []) if i.get("type") == "duplicate_codepoint"]
    assert len(duplicate_issues) >= 1
    assert any(i.get("codepoint") == 0x0041 for i in duplicate_issues)


def test_cmap_hygiene_detects_unsorted_entries(roboto: TtfFont) -> None:
    """Verify unsorted codepoints within a subtable are detected in QA report."""
    font = copy.deepcopy(roboto)
    _inject_synthetic_cmap_subtables(
        font,
        [
            {0x0041: 1, 0x0043: 2, 0x0042: 3},
        ],
    )

    report = FontQaReporter.build(font)
    cmap_hygiene = report.payload["cmap_hygiene"]

    unsorted_issues = [i for i in cmap_hygiene.get("issues", []) if i.get("type") == "unsorted_entries"]
    assert len(unsorted_issues) >= 1
    assert unsorted_issues[0].get("subtable_index") == 0


def test_cmap_hygiene_detects_overlapping_codepoints(roboto: TtfFont) -> None:
    """Verify overlapping codepoints between subtables are detected in QA report."""
    font = copy.deepcopy(roboto)
    _inject_synthetic_cmap_subtables(
        font,
        [
            {0x0041: 1, 0x0042: 2, 0x0043: 3},
            {0x0042: 4, 0x0043: 5, 0x0044: 6},
        ],
    )

    report = FontQaReporter.build(font)
    cmap_hygiene = report.payload["cmap_hygiene"]

    overlap_issues = [i for i in cmap_hygiene.get("issues", []) if i.get("type") == "overlap"]
    assert len(overlap_issues) >= 1
    overlap_cps = {i.get("codepoint") for i in overlap_issues if i.get("codepoint") is not None}
    assert 0x0042 in overlap_cps
    assert 0x0043 in overlap_cps


def test_cmap_hygiene_reports_codepoint_value(roboto: TtfFont) -> None:
    """Verify codepoint value is reported in duplicate_codepoint issues."""
    font = copy.deepcopy(roboto)
    _inject_synthetic_cmap_subtables(
        font,
        [
            {0x0041: 1},
            {0x0041: 2},
        ],
    )

    report = FontQaReporter.build(font)
    cmap_hygiene = report.payload["cmap_hygiene"]

    duplicate_issues = [i for i in cmap_hygiene.get("issues", []) if i.get("type") == "duplicate_codepoint"]
    assert len(duplicate_issues) >= 1
    assert duplicate_issues[0].get("codepoint") == 0x0041
    assert duplicate_issues[0].get("second_subtable_index") == 1


def test_cmap_hygiene_reports_subtable_indices(roboto: TtfFont) -> None:
    """Verify subtable indices are reported in overlap issues."""
    font = copy.deepcopy(roboto)
    _inject_synthetic_cmap_subtables(
        font,
        [
            {0x0041: 1, 0x0042: 2},
            {0x0042: 3, 0x0043: 4},
        ],
    )

    report = FontQaReporter.build(font)
    cmap_hygiene = report.payload["cmap_hygiene"]

    overlap_issues = [i for i in cmap_hygiene.get("issues", []) if i.get("type") == "overlap"]
    assert len(overlap_issues) >= 1
    assert overlap_issues[0].get("subtable_index") == 0
    assert overlap_issues[0].get("second_subtable_index") == 1


def test_cmap_hygiene_integrates_with_whole_report(roboto: TtfFont) -> None:
    """Verify cmap_hygiene is included in full QA report with other sections."""
    report = FontQaReporter.build(roboto)
    payload = report.payload

    assert "cmap_hygiene" in payload
    assert "identity" in payload
    assert "metrics" in payload
    assert "warnings" in payload


def test_cmap_hygiene_non_empty_report_contains_expected_fields(roboto: TtfFont) -> None:
    """Verify cmap_hygiene issues have expected structure when non-empty."""
    font = copy.deepcopy(roboto)
    _inject_synthetic_cmap_subtables(
        font,
        [
            {0x0041: 1},
            {0x0041: 2},
        ],
    )

    report = FontQaReporter.build(font)
    cmap_hygiene = report.payload["cmap_hygiene"]

    assert cmap_hygiene["status"] == "issues_found"
    assert cmap_hygiene["issue_count"] >= 1
    assert cmap_hygiene["blocker_count"] == 0
    assert cmap_hygiene["warning_count"] >= 1
    assert len(cmap_hygiene["issues"]) >= 1


def test_cmap_hygiene_with_cff_font(opensans_cff: CffFont) -> None:
    """Verify cmap_hygiene handles CFF fonts appropriately (no cmap table)."""
    report = FontQaReporter.build(opensans_cff)
    cmap_hygiene = report.payload["cmap_hygiene"]

    assert cmap_hygiene["status"] == "valid"
    assert cmap_hygiene["issue_count"] == 0
