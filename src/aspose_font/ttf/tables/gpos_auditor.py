"""Pure-Python GPOS Lookup Integrity and Bounds Analyzer.

This module provides a pure-Python engine that inspects OpenType GPOS tables
for lookup integrity violations and bounding-box inconsistencies.

Usage Example:
    from aspose_font import FontLoader
    from aspose_font.ttf.tables.gpos_auditor import analyze

    font = FontLoader.open("path/to/font.ttf")
    issues = analyze(font)

    for issue in issues:
        print(f"Lookup #{issue['lookup_index']}: {issue['issue_type']}")
        print(f"  {issue['description']}")
"""

from __future__ import annotations

from aspose_font._font_base import Font
from aspose_font.ttf.tables.gpos import GposTable, PairPosFormat1Subtable, PairPosFormat2Subtable


def analyze(font: Font) -> list[dict]:
    """Analyze GPOS table for integrity and bounds violations.

    Args:
        font: Font instance (TTF/OTF only)

    Returns:
        List of dictionaries, each containing:
        - lookup_index (int): 0-based index of the problematic lookup
        - issue_type (str): e.g., "out_of_bounds", "invalid_glyph_id"
        - description (str): human-readable description of the issue
    """
    issues: list[dict] = []

    if font.font_type.value not in ("TTF", "OTF"):
        return issues

    ttf_tables = getattr(font, "ttf_tables", None)
    if ttf_tables is None:
        return issues

    gpos = getattr(ttf_tables, "gpos", None)
    if gpos is None:
        return issues

    issues.extend(_audit_gpos_bounds(gpos, font))
    issues.extend(_audit_gpos_glyph_ids(gpos, font))

    return issues


def _audit_gpos_bounds(gpos: GposTable, font: Font) -> list[dict]:
    """Audit GPOS table for value bounds violations."""
    issues: list[dict] = []

    if gpos.lookup_list is None:
        return issues

    units_per_em = font.metrics.units_per_em if font.metrics else 1000
    bounds_threshold = units_per_em // 2

    for lookup_idx, subtable in enumerate(gpos.lookup_list):
        if isinstance(subtable, PairPosFormat1Subtable):
            for pair_set in subtable.pair_sets or []:
                for record in pair_set.records or []:
                    left_val = record.left_value
                    right_val = record.right_value
                    if left_val is not None and abs(left_val) > bounds_threshold:
                        issues.append(
                            {
                                "lookup_index": lookup_idx,
                                "issue_type": "value_bounds_exceeded",
                                "description": f"Left value {left_val} exceeds 50% of units_per_em ({bounds_threshold})",
                            }
                        )
                    if right_val is not None and abs(right_val) > bounds_threshold:
                        issues.append(
                            {
                                "lookup_index": lookup_idx,
                                "issue_type": "value_bounds_exceeded",
                                "description": f"Right value {right_val} exceeds 50% of units_per_em ({bounds_threshold})",
                            }
                        )

        elif isinstance(subtable, PairPosFormat2Subtable):
            for class1_records in subtable.class1_records or []:
                for record in class1_records or []:
                    left_val = record.left_value
                    right_val = record.right_value
                    if left_val is not None and abs(left_val) > bounds_threshold:
                        issues.append(
                            {
                                "lookup_index": lookup_idx,
                                "issue_type": "value_bounds_exceeded",
                                "description": f"Left value {left_val} exceeds 50% of units_per_em ({bounds_threshold})",
                            }
                        )
                    if right_val is not None and abs(right_val) > bounds_threshold:
                        issues.append(
                            {
                                "lookup_index": lookup_idx,
                                "issue_type": "value_bounds_exceeded",
                                "description": f"Right value {right_val} exceeds 50% of units_per_em ({bounds_threshold})",
                            }
                        )

    return issues


def _audit_gpos_glyph_ids(gpos: GposTable, font: Font) -> list[dict]:
    """Audit GPOS table for invalid glyph IDs."""
    issues: list[dict] = []

    ttf_tables = getattr(font, "ttf_tables", None)
    if ttf_tables is None:
        return issues

    maxp = getattr(ttf_tables, "maxp", None)
    if maxp is None:
        return issues

    num_glyphs = maxp.num_glyphs

    if gpos.lookup_list is None:
        return issues

    for lookup_idx, subtable in enumerate(gpos.lookup_list):
        coverage_offset = getattr(subtable, "coverage_offset", 0)
        if coverage_offset >= len(gpos._raw):
            issues.append(
                {
                    "lookup_index": lookup_idx,
                    "issue_type": "coverage_out_of_bounds",
                    "description": f"C coverage table offset {coverage_offset} is outside GPOS table bounds ({len(gpos._raw)})",
                }
            )
            continue

        coverage_glyphs = _parse_coverage_glyphs(gpos, coverage_offset)
        for gid in coverage_glyphs:
            if gid >= num_glyphs:
                issues.append(
                    {
                        "lookup_index": lookup_idx,
                        "issue_type": "invalid_glyph_id",
                        "description": f"C coverage references glyph ID {gid} which exceeds font glyph count {num_glyphs}",
                    }
                )

        if isinstance(subtable, PairPosFormat1Subtable):
            for pair_set in subtable.pair_sets or []:
                for record in pair_set.records or []:
                    right_gid = int(record.right_glyph_id)
                    if right_gid >= num_glyphs:
                        issues.append(
                            {
                                "lookup_index": lookup_idx,
                                "issue_type": "invalid_glyph_id",
                                "description": f"Pair adjustment references invalid right glyph ID {right_gid}",
                            }
                        )

        elif isinstance(subtable, PairPosFormat2Subtable):
            for class1_records in subtable.class1_records or []:
                for record in class1_records or []:
                    right_gid = int(record.right_glyph_id)
                    if right_gid >= num_glyphs:
                        issues.append(
                            {
                                "lookup_index": lookup_idx,
                                "issue_type": "invalid_glyph_id",
                                "description": f"Class-based pair references invalid right glyph ID {right_gid}",
                            }
                        )

    return issues


def _parse_coverage_glyphs(gpos: GposTable, coverage_offset: int) -> list[int]:
    """Parse coverage table and return list of glyph indices."""
    if coverage_offset >= len(gpos._raw):
        return []

    try:
        from aspose_font._io import BinaryReader

        raw = gpos._raw
        r = BinaryReader(raw)
        r.seek(coverage_offset)
        fmt = r.read_u16()

        if fmt == 1:
            count = r.read_u16()
            return [r.read_u16() for _ in range(count)]
        elif fmt == 2:
            count = r.read_u16()
            glyphs: list[int] = []
            for _ in range(count):
                start = r.read_u16()
                end = r.read_u16()
                _ = r.read_u16()
                for gid in range(start, end + 1):
                    glyphs.append(gid)
            return glyphs
        return []
    except Exception:
        return []
