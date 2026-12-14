"""Vertical metrics normalizer engine (FONT-587)."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from aspose_font import Font

from aspose_font._types import (
    ClosePath,
    CurveTo,
    GlyphPath,
    LineTo,
    MoveTo,
    QuadraticTo,
)


def _calculate_path_y_extrema(path: GlyphPath) -> tuple[float, float]:
    """Calculate minimum and maximum y values from a glyph path.

    Args:
        path: GlyphPath containing path commands

    Returns:
        Tuple of (y_min, y_max) from all path points
    """
    y_min = float("inf")
    y_max = float("-inf")

    for cmd in path:
        if isinstance(cmd, (MoveTo, LineTo, QuadraticTo)):
            y_min = min(y_min, cmd.y)
            y_max = max(y_max, cmd.y)
        elif isinstance(cmd, CurveTo):
            y_min = min(y_min, cmd.y, cmd.y1, cmd.y2)
            y_max = max(y_max, cmd.y, cmd.y1, cmd.y2)
        elif isinstance(cmd, ClosePath):
            pass

    if y_min == float("inf"):
        y_min = 0.0
    if y_max == float("-inf"):
        y_max = 0.0

    return (y_min, y_max)


class VerticalMetricsNormalizer:
    """Normalizes vertical metrics based on actual glyph outline extents.

    This normalizer scans all glyph outlines in a font to find the maximum
    yMax and minimum yMin values, then updates the font's OS/2 table vertical
    metric fields (s_typo_ascender, s_typo_descender, s_typo_line_gap) to
    match these extrema.
    """

    def __init__(self) -> None:
        pass

    def normalize(self, font: Font) -> None:
        """Update font metrics to match glyph outline extrema.

        Scans all glyphs via font.glyph_accessor.get_all_glyph_ids() to
        determine the maximum yMax and minimum yMin across all outlines,
        then updates the OS/2 table vertical metric fields.

        For CFF fonts (which lack an OS/2 table), this method raises
        NotImplementedError since there's no standard way to persist
        normalized metrics.

        Args:
            font: TTF or OTF font instance to normalize

        Raises:
            NotImplementedError: If font is a CFF font (no OS/2 table)
            ValueError: If font has no glyphs
        """
        from aspose_font._font_base import FontType

        if font.font_type == FontType.CFF:
            raise NotImplementedError(
                "VerticalMetricsNormalizer does not support CFF fonts: "
                "CFF format has no OS/2 table to update"
            )

        if font.font_type not in (FontType.TTF, FontType.OTF):
            raise NotImplementedError(
                f"VerticalMetricsNormalizer does not support {font.font_type} fonts"
            )

        glyph_accessor = font.glyph_accessor
        glyph_ids = glyph_accessor.get_all_glyph_ids()

        if not glyph_ids:
            raise ValueError("Font contains no glyphs; cannot calculate extrema")

        all_y_min_vals: list[float] = []
        all_y_max_vals: list[float] = []

        for gid in glyph_ids:
            glyph = glyph_accessor.get_glyph_by_id(gid)
            if glyph.path is not None:
                y_min, y_max = _calculate_path_y_extrema(glyph.path)
                all_y_min_vals.append(y_min)
                all_y_max_vals.append(y_max)

        if not all_y_min_vals:
            raise ValueError(
                "No glyphs have outline paths; cannot calculate vertical extrema"
            )

        global_y_min = min(all_y_min_vals)
        global_y_max = max(all_y_max_vals)

        os2_table = font.ttf_tables.os2
        if os2_table is None:
            raise ValueError("Font has no OS/2 table; cannot update vertical metrics")

        raw_os2 = font.get_table_bytes("OS/2")

        hhea_table = font.ttf_tables.hhea
        raw_hhea: bytes | None = None
        if hhea_table is not None:
            raw_hhea = font.get_table_bytes("hhea")

        new_ascender = int(round(global_y_max))
        new_descender = int(round(global_y_min))
        new_line_gap = 0

        updated_os2 = _patch_os2_raw_bytes(raw_os2, new_ascender, new_descender, new_line_gap)
        font.set_table_bytes("OS/2", updated_os2)

        if raw_hhea is not None:
            updated_hhea = _patch_hhea_raw_bytes(raw_hhea, new_ascender, new_descender, new_line_gap)
            font.set_table_bytes("hhea", updated_hhea)


def _patch_os2_raw_bytes(raw_bytes: bytes, ascender: int, descender: int, line_gap: int) -> bytes:
    """Patch OS/2 table raw bytes with new vertical metric values.

    The OS/2 table has fixed-position fields for s_typo_ascender (offset 68),
    s_typo_descender (offset 70), and s_typo_line_gap (offset 72) as parsed
    by the Os2Table.from_reader method.

    Args:
        raw_bytes: Original OS/2 table raw bytes
        ascender: New s_typo_ascender value
        descender: New s_typo_descender value
        line_gap: New s_typo_line_gap value

    Returns:
        New OS/2 table bytes with updated vertical metrics
    """
    result = bytearray(raw_bytes)

    ascender_bytes = ascender.to_bytes(2, "big", signed=True)
    descender_bytes = descender.to_bytes(2, "big", signed=True)
    line_gap_bytes = line_gap.to_bytes(2, "big", signed=True)

    result[68:70] = ascender_bytes
    result[70:72] = descender_bytes
    result[72:74] = line_gap_bytes

    return bytes(result)


def _patch_hhea_raw_bytes(raw_bytes: bytes, ascender: int, descender: int, line_gap: int) -> bytes:
    """Patch hhea table raw bytes with new vertical metric values.

    The hhea table has fixed-position fields for ascender (offset 4),
    descender (offset 6), and line_gap (offset 8) after the 4-byte header.

    Args:
        raw_bytes: Original hhea table raw bytes
        ascender: New ascender value
        descender: New descender value
        line_gap: New line_gap value

    Returns:
        New hhea table bytes with updated vertical metrics
    """
    result = bytearray(raw_bytes)

    ascender_bytes = ascender.to_bytes(2, "big", signed=True)
    descender_bytes = descender.to_bytes(2, "big", signed=True)
    line_gap_bytes = line_gap.to_bytes(2, "big", signed=True)

    result[4:6] = ascender_bytes
    result[6:8] = descender_bytes
    result[8:10] = line_gap_bytes

    return bytes(result)
