"""Pure-Python TrueType Composite Glyph Recursion and Bounds Auditor."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from aspose_font._exceptions import FontParseException
from aspose_font._font_base import Font
from aspose_font._types import (
    ClosePath,
    CurveTo,
    GlyphId,
    GlyphPath,
    LineTo,
    MoveTo,
    QuadraticTo,
)
from aspose_font.ttf.font import TtfFont
from aspose_font.ttf.glyph import TtfGlyphParser


@dataclass(slots=True, frozen=True)
class AuditIssue:
    """Represents one audit finding."""
    severity: Literal["error", "warning"]
    table: str
    field: str
    message: str
    glyph_id: int
    expected: str
    actual: str


@dataclass(slots=True)
class CompositeAuditResult:
    """Result of auditing a font for composite glyph issues."""
    checked_glyph_count: int
    recursion_overflow_gids: list[int]
    out_of_bounds_gids: list[int]
    has_issues: bool
    issues: list[AuditIssue]


class CompositeAuditor:
    """Audit TrueType composite glyphs for recursion and bounds issues."""

    RECURSION_LIMIT = 8

    @classmethod
    def audit(cls, font: Font) -> CompositeAuditResult:
        """Audit font for composite glyph recursion overflow issues.

        Uses the same recursion limit (8) as TtfGlyphParser._parse_composite.
        Returns all GIDs with recursion depth exceeding the limit.

        Args:
            font: Font instance to audit.

        Returns:
            CompositeAuditResult with checked count and list of overflow GIDs.

        Raises:
            FontParseException: If a composite glyph exceeds recursion limit during audit.
        """
        if not isinstance(font, TtfFont):
            return CompositeAuditResult(
                checked_glyph_count=0,
                recursion_overflow_gids=[],
                out_of_bounds_gids=[],
                has_issues=False,
                issues=[],
            )

        glyf = font.ttf_tables.glyf
        loca = font.ttf_tables.loca
        hmtx = font.ttf_tables.hmtx

        if glyf is None or loca is None or hmtx is None:
            return CompositeAuditResult(
                checked_glyph_count=0,
                recursion_overflow_gids=[],
                out_of_bounds_gids=[],
                has_issues=False,
                issues=[],
            )

        parser = TtfGlyphParser(loca, glyf, hmtx)

        all_glyph_ids = tuple(font.glyph_accessor.get_all_glyph_ids())
        overflow_gids: list[int] = []
        issues: list[AuditIssue] = []

        for gid in all_glyph_ids:
            try:
                parser.parse(GlyphId(int(gid)))
            except FontParseException as exc:
                if "Composite glyph recursion limit" in str(exc):
                    gid_int = int(gid)
                    overflow_gids.append(gid_int)
                    issues.append(
                        AuditIssue(
                            severity="error",
                            table="glyf",
                            field="composite_recursion",
                            message=f"Composite glyph recursion limit at GID {gid_int}",
                            glyph_id=gid_int,
                            expected=f"recursion depth < {cls.RECURSION_LIMIT}",
                            actual=f"recursion depth >= {cls.RECURSION_LIMIT}",
                        )
                    )

        return CompositeAuditResult(
            checked_glyph_count=len(all_glyph_ids),
            recursion_overflow_gids=overflow_gids,
            out_of_bounds_gids=[],
            has_issues=len(issues) > 0,
            issues=issues,
        )

    @classmethod
    def check_bounds(cls, font: Font) -> list[AuditIssue]:
        """Check composite glyph bounding boxes against head table bounds.

        Computes the bounding box of each composite glyph and compares it
        against the head table xMin/yMin/xMax/yMax values.

        Args:
            font: Font instance to audit.

        Returns:
            List of AuditIssue for composite glyphs outside head bounds.
            Returns empty list if font has no composite glyphs or is not TTF.
        """
        if not isinstance(font, TtfFont):
            return []

        head_table = font.ttf_tables.head
        if head_table is None:
            return []

        glyf = font.ttf_tables.glyf
        loca = font.ttf_tables.loca
        hmtx = font.ttf_tables.hmtx

        if glyf is None or loca is None or hmtx is None:
            return []

        parser = TtfGlyphParser(loca, glyf, hmtx)

        all_glyph_ids = tuple(font.glyph_accessor.get_all_glyph_ids())
        issues: list[AuditIssue] = []

        for gid in all_glyph_ids:
            glyph = parser.parse(GlyphId(int(gid)))
            if glyph.path is None:
                continue

            bounds = _compute_path_bounds(glyph.path)
            if bounds is None:
                continue

            glyph_x_min, glyph_y_min, glyph_x_max, glyph_y_max = bounds

            if (glyph_x_min < head_table.x_min or
                glyph_y_min < head_table.y_min or
                glyph_x_max > head_table.x_max or
                glyph_y_max > head_table.y_max):

                gid_int = int(gid)
                issues.append(
                    AuditIssue(
                        severity="error",
                        table="glyf",
                        field="composite_bounds",
                        message=(
                            f"Composite glyph {gid_int} bounds exceed head table bounds"
                        ),
                        glyph_id=gid_int,
                        expected=(
                            f"xMin/yMin: {head_table.x_min}/{head_table.y_min}, "
                            f"xMax/yMax: {head_table.x_max}/{head_table.y_max}"
                        ),
                        actual=(
                            f"xMin/yMin: {glyph_x_min}/{glyph_y_min}, "
                            f"xMax/yMax: {glyph_x_max}/{glyph_y_max}"
                        ),
                    )
                )

        return issues


def _compute_path_bounds(path: GlyphPath) -> tuple[int, int, int, int] | None:
    """Compute minimum and maximum bounds from a GlyphPath.

    Args:
        path: GlyphPath to analyze.

    Returns:
        Tuple of (x_min, y_min, x_max, y_max) in font units,
        or None if path has no coordinate data.
    """
    x_min: float | None = None
    y_min: float | None = None
    x_max: float | None = None
    y_max: float | None = None

    for cmd in path:
        if isinstance(cmd, (MoveTo, LineTo, QuadraticTo)):
            x_min = cmd.x if x_min is None else min(x_min, cmd.x)
            y_min = cmd.y if y_min is None else min(y_min, cmd.y)
            x_max = cmd.x if x_max is None else max(x_max, cmd.x)
            y_max = cmd.y if y_max is None else max(y_max, cmd.y)
        elif isinstance(cmd, CurveTo):
            x_min = cmd.x if x_min is None else min(x_min, cmd.x)
            y_min = cmd.y if y_min is None else min(y_min, cmd.y)
            x_max = cmd.x if x_max is None else max(x_max, cmd.x)
            y_max = cmd.y if y_max is None else max(y_max, cmd.y)
            x_min = cmd.x1 if x_min is None else min(x_min, cmd.x1)
            y_min = cmd.y1 if y_min is None else min(y_min, cmd.y1)
            x_max = cmd.x1 if x_max is None else max(x_max, cmd.x1)
            y_max = cmd.y1 if y_max is None else max(y_max, cmd.y1)
            x_min = cmd.x2 if x_min is None else min(x_min, cmd.x2)
            y_min = cmd.y2 if y_min is None else min(y_min, cmd.y2)
            x_max = cmd.x2 if x_max is None else max(x_max, cmd.x2)
            y_max = cmd.y2 if y_max is None else max(y_max, cmd.y2)
        elif isinstance(cmd, ClosePath):
            pass

    if x_min is None:
        return None

    return (int(x_min), int(y_min), int(x_max), int(y_max))
