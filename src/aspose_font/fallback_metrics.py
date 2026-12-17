"""CSS Fallback Metrics Override Generator (FONT-660).

This module extracts font metrics from TTF/OTF font files and generates
CSS variable definitions for use as fallback metrics in web fonts.
"""

from pathlib import Path

from aspose_font import FontLoader


def generate_fallback_metrics(font_path: Path) -> dict[str, int | float]:
    """Extract font metrics for CSS fallback usage.

    Args:
        font_path: Path to TTF/OTF/WOFF/WOFF2 font file.

    Returns:
        Dictionary with keys: ascent, descent, line-height, cap-height, x-height

    Raises:
        FileNotFoundError: If font_path does not exist
        TypeError: If font is not a TTF/OTF font (doesn't have required tables)
        ValueError: If required tables are missing
    """
    font_file = Path(font_path)
    if not font_file.exists():
        raise FileNotFoundError(f"Font file not found: {font_path}")

    font = FontLoader.open(font_path)

    if not hasattr(font, "ttf_tables"):
        raise TypeError(
            f"CSS fallback metrics are only supported for TTF/OTF fonts. "
            f"Got {type(font).__name__}."
        )

    ttf_tables = font.ttf_tables

    if ttf_tables.hhea is None:
        raise ValueError("Font is missing required table: hhea")

    hhea = ttf_tables.hhea

    ascent = hhea.ascender
    descent = hhea.descender
    line_gap = hhea.line_gap

    os2 = ttf_tables.os2

    if os2 is not None:
        if hasattr(os2, "s_typo_ascender") and os2.s_typo_ascender is not None:
            ascent = os2.s_typo_ascender
        if hasattr(os2, "s_typo_descender") and os2.s_typo_descender is not None:
            descent = os2.s_typo_descender
        if hasattr(os2, "s_typo_line_gap") and os2.s_typo_line_gap is not None:
            line_gap = os2.s_typo_line_gap

    line_height = abs(ascent) + abs(descent) + line_gap

    cap_height = _extract_cap_height(font, ttf_tables)
    x_height = _extract_x_height(font, ttf_tables)

    return {
        "ascent": int(ascent),
        "descent": int(descent),
        "line-height": int(line_height),
        "cap-height": cap_height,
        "x-height": x_height,
    }


def _extract_cap_height(font, ttf_tables) -> float:
    """Extract cap height metric from font.

    Priority:
    1. OS/2 sCapHeight (if available)
    2. 'H' glyph advance width

    Returns:
        Cap height as float (pixels relative to em)
    """
    os2 = ttf_tables.os2

    if os2 is not None:
        if hasattr(os2, "s_cap_height") and os2.s_cap_height is not None:
            return float(os2.s_cap_height)

    if ttf_tables.glyf is not None and ttf_tables.hmtx is not None:
        glyf = ttf_tables.glyf
        hmtx = ttf_tables.hmtx

        if glyf and hmtx and hasattr(glyf, "glyphs"):
            for glyph_id, glyph_name in enumerate(getattr(font, "glyph_names", [])):
                if glyph_name == "H":
                    if glyph_id < len(hmtx.metrics):
                        advance_width = hmtx.metrics[glyph_id].advance_width
                        if advance_width is not None:
                            return float(advance_width)
                    break

    units_per_em = font.metrics.units_per_em
    return float(units_per_em * 0.7)


def _extract_x_height(font, ttf_tables) -> float:
    """Extract x-height metric from font.

    Priority:
    1. OS/2 sxHeight (if available)
    2. 'x' glyph advance width

    Returns:
        X-height as float (pixels relative to em)
    """
    os2 = ttf_tables.os2

    if os2 is not None:
        if hasattr(os2, "s_x_height") and os2.s_x_height is not None:
            return float(os2.s_x_height)

    if ttf_tables.glyf is not None and ttf_tables.hmtx is not None:
        glyf = ttf_tables.glyf
        hmtx = ttf_tables.hmtx

        if glyf and hmtx and hasattr(glyf, "glyphs"):
            for glyph_id, glyph_name in enumerate(getattr(font, "glyph_names", [])):
                if glyph_name == "x":
                    if glyph_id < len(hmtx.metrics):
                        advance_width = hmtx.metrics[glyph_id].advance_width
                        if advance_width is not None:
                            return float(advance_width)
                    break

    units_per_em = font.metrics.units_per_em
    return float(units_per_em * 0.5)


def generate_fallback_metrics_cls(font_path: Path) -> dict[str, int | float | str]:
    """Extract font metrics for CSS fallback usage with CLS prevention.

    Args:
        font_path: Path to TTF/OTF/WOFF/WOFF2 font file.

    Returns:
        Dictionary with keys: ascent, descent, line-height, cap-height, x-height,
        font_display, comment

    Raises:
        FileNotFoundError: If font_path does not exist
        TypeError: If font is not a TTF/OTF font
        ValueError: If required tables are missing
    """
    metrics = generate_fallback_metrics(font_path)
    metrics["font_display"] = "swap"
    metrics["comment"] = "CLS prevention"
    return metrics
