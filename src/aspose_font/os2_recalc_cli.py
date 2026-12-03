"""CLI helper module for OS/2 recalculation."""

from __future__ import annotations

from dataclasses import dataclass

from aspose_font._font_base import Font
from aspose_font.ttf.font import TtfFont


@dataclass
class Os2RecalcReport:
    """Report of OS/2 recalculation before/after comparison."""

    path: str
    version: int
    before_unicode_ranges: tuple[int, int, int, int]
    after_unicode_ranges: tuple[int, int, int, int]
    before_codepage_ranges: tuple[int, int]
    after_codepage_ranges: tuple[int, int]
    before_x_avg_char_width: int
    after_x_avg_char_width: int
    codepoints_count: int
    mismatches: dict[str, bool]


def calculate_os2_recalc_report(font: Font) -> Os2RecalcReport:
    """Calculate OS/2 recalculation report for a font.

    Args:
        font: Font instance to analyze

    Returns:
        Os2RecalcReport with before/after values

    Raises:
        ValueError: If font is not TTF/OTF or has no OS/2 table
    """
    if not isinstance(font, TtfFont):
        raise ValueError(f"OS/2 table only exists in TTF/OTF fonts. Got {font.font_type}")

    os2 = font.ttf_tables.os2
    if os2 is None:
        raise ValueError("Font has no OS/2 table")

    path = str(getattr(font, "path", "unknown"))

    before_unicode_ranges = (
        os2.ulUnicodeRange1,
        os2.ulUnicodeRange2,
        os2.ulUnicodeRange3,
        os2.ulUnicodeRange4,
    )
    before_codepage_ranges = (os2.ulCodepageRange1, os2.ulCodepageRange2)
    before_x_avg_char_width = os2.x_avg_char_width

    ul_unicode_range1, ul_unicode_range2, ul_unicode_range3, ul_unicode_range4 = before_unicode_ranges

    from aspose_font.ttf.tables.os2_recalc import (
        calculate_codepage_ranges,
        calculate_unicode_ranges,
        calculate_x_avg_char_width_from_font,
    )

    codepoints = set(font.encoding.get_all_codepoints())
    after_unicode_ranges = calculate_unicode_ranges(codepoints)
    after_codepage_ranges = calculate_codepage_ranges(codepoints)
    after_x_avg_char_width = calculate_x_avg_char_width_from_font(font)

    mismatches = {
        "ulUnicodeRange1": before_unicode_ranges[0] != after_unicode_ranges[0],
        "ulUnicodeRange2": before_unicode_ranges[1] != after_unicode_ranges[1],
        "ulUnicodeRange3": before_unicode_ranges[2] != after_unicode_ranges[2],
        "ulUnicodeRange4": before_unicode_ranges[3] != after_unicode_ranges[3],
        "ulCodepageRange1": before_codepage_ranges[0] != after_codepage_ranges[0],
        "ulCodepageRange2": before_codepage_ranges[1] != after_codepage_ranges[1],
        "xAvgCharWidth": before_x_avg_char_width != after_x_avg_char_width,
    }

    return Os2RecalcReport(
        path=path,
        version=os2.version,
        before_unicode_ranges=before_unicode_ranges,
        after_unicode_ranges=after_unicode_ranges,
        before_codepage_ranges=before_codepage_ranges,
        after_codepage_ranges=after_codepage_ranges,
        before_x_avg_char_width=before_x_avg_char_width,
        after_x_avg_char_width=after_x_avg_char_width,
        codepoints_count=len(codepoints),
        mismatches=mismatches,
    )


def should_recalculate(report: Os2RecalcReport) -> bool:
    """Determine if recalculation is needed.

    Args:
        report: Os2RecalcReport to analyze

    Returns:
        True if any values differ from expected
    """
    return any(report.mismatches.values())
