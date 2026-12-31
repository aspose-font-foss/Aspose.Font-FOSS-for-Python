"""OS/2 Unicode & Codepage Range Audit (FONT-608)."""

from __future__ import annotations

from aspose_font._font_base import Font
from aspose_font.ttf.tables.os2_recalc import (
    calculate_codepage_ranges,
    calculate_unicode_ranges,
)


def audit_os2_ranges(font: Font) -> dict[str, int | dict[str, int]]:
    """Audit OS/2 Unicode and Codepage range bitmasks.

    Args:
        font: Font instance to audit

    Returns:
        Dict with the following structure:
        {
            "unicode_range": int,
            "codepage_range": int,
            "ul_unicode_range1": int,
            "ul_unicode_range2": int,
            "ul_unicode_range3": int,
            "ul_unicode_range4": int,
            "ul_codepage_range1": int,
            "ul_codepage_range2": int,
            "expected_unicode_range1": int,
            "expected_unicode_range2": int,
            "expected_unicode_range3": int,
            "expected_unicode_range4": int,
            "expected_codepage_range1": int,
            "expected_codepage_range2": int,
        }

    Raises:
        ValueError: If font is not TTF/OTF or has no OS/2 table
    """
    from aspose_font.ttf.font import TtfFont

    if not isinstance(font, TtfFont):
        raise ValueError(f"OS/2 table only exists in TTF/OTF fonts. Got {font.font_type}")

    os2 = font.ttf_tables.os2
    if os2 is None:
        raise ValueError("Font has no OS/2 table")

    codepoints = set(font.encoding.get_all_codepoints())

    current_range1 = os2.ul_unicode_range1
    current_range2 = os2.ul_unicode_range2
    current_range3 = os2.ul_unicode_range3
    current_range4 = os2.ul_unicode_range4

    current_cp1 = os2.ul_codepage_range1
    current_cp2 = os2.ul_codepage_range2

    expected_range1, expected_range2, expected_range3, expected_range4 = calculate_unicode_ranges(codepoints)
    expected_cp1, expected_cp2 = calculate_codepage_ranges(codepoints)

    current_unicode_sum = current_range1 + current_range2 + current_range3 + current_range4
    current_codepage_sum = current_cp1 + current_cp2

    return {
        "unicode_range": current_unicode_sum,
        "codepage_range": current_codepage_sum,
        "ul_unicode_range1": current_range1,
        "ul_unicode_range2": current_range2,
        "ul_unicode_range3": current_range3,
        "ul_unicode_range4": current_range4,
        "ul_codepage_range1": current_cp1,
        "ul_codepage_range2": current_cp2,
        "expected_unicode_range1": expected_range1,
        "expected_unicode_range2": expected_range2,
        "expected_unicode_range3": expected_range3,
        "expected_unicode_range4": expected_range4,
        "expected_codepage_range1": expected_cp1,
        "expected_codepage_range2": expected_cp2,
    }
