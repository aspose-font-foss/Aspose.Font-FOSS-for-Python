"""Pure-Python cmap Subtable Inspector & Remapper Engine (FONT-590)."""
from __future__ import annotations

from dataclasses import dataclass

from aspose_font._exceptions import FontParseException
from aspose_font._font_base import Font

__all__ = ["CmapEditor", "SubtableInfo"]


@dataclass(slots=True)
class SubtableInfo:
    """Inspector result for one cmap subtable."""

    platform_id: int
    encoding_id: int
    format: int
    glyph_count: int
    codepoints: list[int]


class CmapEditor:
    """Pure-Python cmap Subtable Inspector & Remapper Engine.

    Provides methods to inspect, modify, and compact OpenType cmap subtables.
    """

    @staticmethod
    def inspect(font: Font) -> list[SubtableInfo]:
        """Inspect all subtables in font and return summary info.

        Args:
            font: Font instance (TtfFont, CffFont, etc.)

        Returns:
            List of SubtableInfo objects, one per subtable

        Raises:
            FontParseException: If font has no cmap table
        """
        if not hasattr(font, "ttf_tables"):
            raise FontParseException("Font has no cmap table")

        cmap = getattr(font.ttf_tables, "cmap", None)

        if cmap is None:
            raise FontParseException("Font has no cmap table")

        subtable_info: list[SubtableInfo] = []
        for subtable in cmap.subtables:
            mapping = subtable._mapping
            unique_gids = set(mapping.values())
            codepoints = sorted(mapping.keys())
            subtable_info.append(
                SubtableInfo(
                    platform_id=subtable.platform_id,
                    encoding_id=subtable.encoding_id,
                    format=subtable.format,
                    glyph_count=len(unique_gids),
                    codepoints=codepoints,
                )
            )

        return subtable_info

    @staticmethod
    def remap(font: Font, mappings: dict[int, int]) -> None:
        """Update or add Unicode-to-GID mappings in the font's best subtable.

        Leaves all other subtables untouched. Preserves existing codepoints
        not in mappings.

        Args:
            font: Font instance
            mappings: Dict mapping codepoints (int) to GIDs (int)
        """
        if not hasattr(font, "ttf_tables"):
            raise FontParseException("Font has no cmap table")

        cmap = getattr(font.ttf_tables, "cmap", None)

        if cmap is None:
            raise FontParseException("Font has no cmap table")

        subtable = cmap.best_subtable()
        mapping = subtable._mapping.copy()
        mapping.update(mappings)
        subtable._mapping = mapping

    @staticmethod
    def strip_legacy_subtables(font: Font) -> None:
        """Remove non-Unicode legacy subtables, keeping only Windows Unicode.

        Keeps only Windows Unicode subtables (platform_id=3, encoding_id in [0, 1, 10]).
        Raises an error if stripping would remove all subtables.

        Args:
            font: Font instance

        Raises:
            FontParseException: If font has no cmap table or stripping would remove all subtables
        """
        if not hasattr(font, "ttf_tables"):
            raise FontParseException("Font has no cmap table")

        cmap = getattr(font.ttf_tables, "cmap", None)

        if cmap is None:
            raise FontParseException("Font has no cmap table")

        subtables = cmap.subtables
        windows_unicode_encodings = {0, 1, 10}

        kept_subtables = [
            sub
            for sub in subtables
            if sub.platform_id == 3 and sub.encoding_id in windows_unicode_encodings
        ]

        if not kept_subtables:
            raise FontParseException(
                "Stripping would remove all subtables; no Windows Unicode subtable exists"
            )

        cmap.subtables = kept_subtables
