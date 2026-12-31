"""Subsetting impact estimation helpers (FONT-707)."""

from __future__ import annotations

from pathlib import Path

from aspose_font.loader import FontLoader


def estimate_subsetting_impact(font_path: Path, retained_glyph_ids: set[int]) -> float:
    """Estimate the impact of subsetting a font by calculating retention ratio.

    Args:
        font_path: Path to the font file (TrueType/OTF).
        retained_glyph_ids: Set of glyph IDs to retain (excluding .notdef).

    Returns:
        Retention ratio (0.0 to 1.0) rounded to 2 decimal places.
        Example: 0.75 = 75% of glyphs retained.

    Raises:
        ValueError: If retained_glyph_ids is empty or contains invalid GIDs.
    """
    if not retained_glyph_ids:
        raise ValueError("retained_glyph_ids cannot be empty")

    font = FontLoader.open(font_path)
    total_glyphs = font.num_glyphs

    for gid in retained_glyph_ids:
        if gid < 0 or gid >= total_glyphs:
            raise ValueError(f"glyph_id {gid} is out of range [0, {total_glyphs})")

    retained_count = len(retained_glyph_ids)
    retention_ratio = retained_count / total_glyphs

    return round(retention_ratio, 2)
