"""Pure-Python Glyph Outline Complexity Analyzer (FONT-593).

Analyzes glyph outline complexity for TTF/OTF and CFF/CFF2 fonts,
providing metrics for contour counts, point counts, and identifying
heavy glyphs that exceed a configurable threshold.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from aspose_font._types import (
    ClosePath,
    CurveTo,
    GlyphId,
    GlyphPath,
    LineTo,
    MoveTo,
    QuadraticTo,
)

if TYPE_CHECKING:
    from aspose_font._font_base import Font
    from aspose_font.cff.font import CffFont
    from aspose_font.cff2.font import Cff2Font
    from aspose_font.ttf.font import TtfFont


@dataclass(slots=True)
class GlyphOutlineStats:
    """Statistics for a single glyph outline.

    Attributes:
        glyph_id: The glyph ID (0-based index).
        glyph_name: The glyph name, or None if not available.
        num_contours: Number of contours in the glyph.
        num_points: Number of points in the glyph outline.
        is_composite: True if this is a composite (compound) glyph.
        command_count: Number of path commands in the glyph.
    """

    glyph_id: int
    glyph_name: str | None
    num_contours: int
    num_points: int
    is_composite: bool
    command_count: int


@dataclass(slots=True)
class OutlineComplexityReport:
    """Complete analysis result for a font.

    Attributes:
        font_name: Name of the font.
        num_glyphs: Total number of glyphs in the font.
        total_contours: Sum of all contours across all glyphs.
        total_points: Sum of all points across all glyphs.
        average_points_per_glyph: Mean points per glyph.
        composite_glyph_count: Number of composite glyphs.
        simple_glyph_count: Number of simple (non-composite) glyphs.
        flagged_glyphs: List of glyphs exceeding the point threshold.
        top_n_heaviest: Top N glyphs sorted by point count (descending).
    """

    font_name: str
    num_glyphs: int
    total_contours: int
    total_points: int
    average_points_per_glyph: float
    composite_glyph_count: int
    simple_glyph_count: int
    flagged_glyphs: list[GlyphOutlineStats]
    top_n_heaviest: list[GlyphOutlineStats]

    def to_dict(self) -> dict:
        """Return JSON-serializable dict."""
        return {
            "font_name": self.font_name,
            "num_glyphs": self.num_glyphs,
            "total_contours": self.total_contours,
            "total_points": self.total_points,
            "average_points_per_glyph": self.average_points_per_glyph,
            "composite_glyph_count": self.composite_glyph_count,
            "simple_glyph_count": self.simple_glyph_count,
            "flagged_glyphs": [self._glyph_stats_to_dict(g) for g in self.flagged_glyphs],
            "top_n_heaviest": [self._glyph_stats_to_dict(g) for g in self.top_n_heaviest],
        }

    @staticmethod
    def _glyph_stats_to_dict(stats: GlyphOutlineStats) -> dict:
        return {
            "glyph_id": stats.glyph_id,
            "glyph_name": stats.glyph_name,
            "num_contours": stats.num_contours,
            "num_points": stats.num_points,
            "is_composite": stats.is_composite,
            "command_count": stats.command_count,
        }


class _OutlineWalker:
    """Helper to walk glyph outlines and count structure.

    For TTF: Counts contours directly from glyf table, counts points
    from path commands.

    For CFF: Counts path command segments as point proxies since CFF
    uses relative coordinates and point extraction requires reconstruction.
    """

    def walk(self, path: GlyphPath | None) -> tuple[int, int, int]:
        """Return (contour_count, point_count, command_count) for a path.

        Args:
            path: GlyphPath to walk, or None for empty glyphs.

        Returns:
            Tuple of (contour_count, point_count, command_count).
            For empty paths, returns (0, 0, 0).
        """
        if path is None or len(path) == 0:
            return (0, 0, 0)

        contour_count = 0
        point_count = 0
        command_count = 0
        open_contour = False

        for cmd in path:
            command_count += 1

            if isinstance(cmd, MoveTo):
                if open_contour:
                    contour_count += 1
                point_count += 1
                open_contour = True
            elif isinstance(cmd, LineTo):
                point_count += 1
            elif isinstance(cmd, QuadraticTo):
                point_count += 2
            elif isinstance(cmd, CurveTo):
                point_count += 3
            elif isinstance(cmd, ClosePath):
                if open_contour:
                    contour_count += 1
                    open_contour = False

        if open_contour:
            contour_count += 1

        return (contour_count, point_count, command_count)


class OutlineComplexityAnalyzer:
    """Analyzes glyph outline complexity for TrueType and CFF fonts.

    Analyses both TTF (via glyf table parsing) and CFF/CFF2 (via Type2
    interpreter path analysis) to extract metrics including contour counts,
    point counts, and composite glyph detection.

    Usage:
        >>> analyzer = OutlineComplexityAnalyzer(point_threshold=500)
        >>> report = analyzer.analyze(font, top_n=10)
        >>> print(f"Total glyphs: {report.num_glyphs}")
        >>> print(f"Total points: {report.total_points}")
        >>> for glyph in report.top_n_heaviest:
        ...     print(f"{glyph.glyph_name}: {glyph.num_points} pts")
    """

    def __init__(self, point_threshold: int = 500) -> None:
        """Initialize the analyzer.

        Args:
            point_threshold: Glyphs with more points than this value are
                flagged as "heavy". Default is 500, which is appropriate
                for typical complex display glyphs (test fixtures show
                max ~200-210 points per glyph).
        """
        self.point_threshold = point_threshold
        self._walker = _OutlineWalker()

    def analyze(self, font: Font, top_n: int = 10) -> OutlineComplexityReport:
        """Analyze font glyph outline complexity.

        Args:
            font: Font instance (TtfFont, CffFont, or Cff2Font).
            top_n: Number of heaviest glyphs to include in top_n_heaviest.

        Returns:
            OutlineComplexityReport with complete analysis statistics.

        Raises:
            TypeError: If font type is not supported (only TTF/OTF or CFF/CFF2).
        """
        from aspose_font._font_base import FontType

        if font.font_type == FontType.TTF:
            return self._analyze_ttf(font, top_n)
        elif font.font_type in (FontType.CFF, FontType.OTF):
            return self._analyze_cff(font, top_n)
        else:
            raise TypeError(
                f"Unsupported font type for outline analysis: {font.font_type}. "
                "Only TTF/OTF and CFF/CFF2 fonts are supported."
            )

    def _analyze_ttf(self, font: TtfFont, top_n: int) -> OutlineComplexityReport:
        """Analyze TTF/OTF font using glyf table parsing."""
        from aspose_font.ttf.font import TtfFont as TtfFontType

        if not isinstance(font, TtfFontType):
            raise TypeError(f"Expected TtfFont, got {type(font).__name__}")

        accessor = font.glyph_accessor
        if not hasattr(accessor, "_parser"):
            raise TypeError("Font does not have a glyph parser (not a TTF font)")

        parser = accessor._parser
        if parser is None:
            raise TypeError("Font does not have a glyph parser (not a TTF font)")

        num_glyphs = font.num_glyphs
        stats: list[GlyphOutlineStats] = []
        composite_count = 0
        simple_count = 0
        total_contours = 0
        total_points = 0

        for gid in range(num_glyphs):
            glyph = parser.parse(GlyphId(gid))
            glyph_name = font.encoding.name_for(gid) if hasattr(font.encoding, "name_for") else None

            if glyph.path is None or len(glyph.path) == 0:
                stats.append(
                    GlyphOutlineStats(
                        glyph_id=gid,
                        glyph_name=glyph_name,
                        num_contours=0,
                        num_points=0,
                        is_composite=False,
                        command_count=0,
                    )
                )
                simple_count += 1
                continue

            n_contours = len(glyph.path)

            if n_contours > 0:
                contours, points, commands = self._walker.walk(glyph.path)
                total_contours += contours
                total_points += points
                simple_count += 1

                stats.append(
                    GlyphOutlineStats(
                        glyph_id=gid,
                        glyph_name=glyph_name,
                        num_contours=n_contours,
                        num_points=points,
                        is_composite=False,
                        command_count=commands,
                    )
                )
            else:
                composite_count += 1

                stats.append(
                    GlyphOutlineStats(
                        glyph_id=gid,
                        glyph_name=glyph_name,
                        num_contours=0,
                        num_points=0,
                        is_composite=True,
                        command_count=0,
                    )
                )

        avg_points = total_points / num_glyphs if num_glyphs > 0 else 0.0
        flagged = [g for g in stats if g.num_points > self.point_threshold]
        top_n_heaviest = sorted(stats, key=lambda g: g.num_points, reverse=True)[:top_n]

        return OutlineComplexityReport(
            font_name=font.font_name or "",
            num_glyphs=num_glyphs,
            total_contours=total_contours,
            total_points=total_points,
            average_points_per_glyph=avg_points,
            composite_glyph_count=composite_count,
            simple_glyph_count=simple_count,
            flagged_glyphs=flagged,
            top_n_heaviest=top_n_heaviest,
        )

    def _analyze_cff(self, font: CffFont | Cff2Font, top_n: int) -> OutlineComplexityReport:
        """Analyze CFF/CFF2 font using Type2 interpreter path analysis."""
        from aspose_font.cff.font import CffFont as CffFontType
        from aspose_font.cff2.font import Cff2Font as Cff2FontType

        if not isinstance(font, (CffFontType, Cff2FontType)):
            raise TypeError(f"Expected CffFont or Cff2Font, got {type(font).__name__}")

        num_glyphs = font.num_glyphs
        stats: list[GlyphOutlineStats] = []
        composite_count = 0
        simple_count = 0
        total_contours = 0
        total_points = 0

        for gid in range(num_glyphs):
            try:
                glyph = font.glyph_accessor.get_glyph_by_id(GlyphId(gid))
                glyph_name = font.charset.name_for(gid) if hasattr(font.charset, "name_for") else None
            except Exception:
                continue

            if glyph.path is None or len(glyph.path) == 0:
                stats.append(
                    GlyphOutlineStats(
                        glyph_id=gid,
                        glyph_name=glyph_name,
                        num_contours=0,
                        num_points=0,
                        is_composite=False,
                        command_count=0,
                    )
                )
                simple_count += 1
                continue

            n_contours = len(glyph.path)

            if n_contours > 0:
                contours, points, commands = self._walker.walk(glyph.path)
                total_contours += contours
                total_points += points
                simple_count += 1

                stats.append(
                    GlyphOutlineStats(
                        glyph_id=gid,
                        glyph_name=glyph_name,
                        num_contours=n_contours,
                        num_points=points,
                        is_composite=False,
                        command_count=commands,
                    )
                )
            else:
                composite_count += 1

                stats.append(
                    GlyphOutlineStats(
                        glyph_id=gid,
                        glyph_name=glyph_name,
                        num_contours=0,
                        num_points=0,
                        is_composite=True,
                        command_count=0,
                    )
                )

        avg_points = total_points / num_glyphs if num_glyphs > 0 else 0.0
        flagged = [g for g in stats if g.num_points > self.point_threshold]
        top_n_heaviest = sorted(stats, key=lambda g: g.num_points, reverse=True)[:top_n]

        return OutlineComplexityReport(
            font_name=font.font_name or "",
            num_glyphs=num_glyphs,
            total_contours=total_contours,
            total_points=total_points,
            average_points_per_glyph=avg_points,
            composite_glyph_count=composite_count,
            simple_glyph_count=simple_count,
            flagged_glyphs=flagged,
            top_n_heaviest=top_n_heaviest,
        )
