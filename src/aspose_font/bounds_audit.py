"""head and maxp table bounds audit engine."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from aspose_font._font_base import Font
from aspose_font._types import (
    ClosePath,
    CurveTo,
    LineTo,
    MoveTo,
    QuadraticTo,
)


@dataclass(frozen=True, slots=True)
class AuditIssue:
    severity: Literal["error", "warning"]
    table: str
    field: str
    message: str
    expected: str
    actual: str


def audit_head_maxp_bounds(font: Font) -> list[AuditIssue]:
    """Validate head bounds and maxp.num_glyphs against actual glyph data.

    Args:
        font: Font instance to audit.

    Returns:
        List of AuditIssue instances for any discrepancies found.
        Returns empty list if font is valid or doesn't support head/maxp tables.
    """
    issues: list[AuditIssue] = []

    if font.font_type.value not in ("TTF", "OTF"):
        return issues

    ttf_tables = getattr(font, "ttf_tables", None)
    if ttf_tables is None:
        return issues

    head_table = getattr(ttf_tables, "head", None)
    maxp_table = getattr(ttf_tables, "maxp", None)

    if head_table is None or maxp_table is None:
        return issues

    glyph_accessor = font.glyph_accessor
    glyph_ids = glyph_accessor.get_all_glyph_ids()
    actual_glyph_count = len(glyph_ids)

    # Check 1: Validate maxp.num_glyphs against actual count
    if maxp_table.num_glyphs != actual_glyph_count:
        issues.append(
            AuditIssue(
                severity="error",
                table="maxp",
                field="num_glyphs",
                message=(
                    f"maxp.num_glyphs ({maxp_table.num_glyphs}) does not match "
                    f"actual glyph count ({actual_glyph_count})"
                ),
                expected=str(actual_glyph_count),
                actual=str(maxp_table.num_glyphs),
            )
        )

    # Check 2: Validate head bounds against computed glyph bounds
    computed_bounds = _compute_glyph_bounds(glyph_accessor, glyph_ids)

    if computed_bounds is not None:
        computed_x_min, computed_y_min, computed_x_max, computed_y_max = computed_bounds

        # Compare head bounds with computed bounds
        if head_table.x_min != computed_x_min:
            issues.append(
                AuditIssue(
                    severity="error",
                    table="head",
                    field="x_min",
                    message=(
                        f"head.x_min ({head_table.x_min}) does not match computed glyph x_min ({computed_x_min})"
                    ),
                    expected=str(computed_x_min),
                    actual=str(head_table.x_min),
                )
            )

        if head_table.y_min != computed_y_min:
            issues.append(
                AuditIssue(
                    severity="error",
                    table="head",
                    field="y_min",
                    message=(
                        f"head.y_min ({head_table.y_min}) does not match computed glyph y_min ({computed_y_min})"
                    ),
                    expected=str(computed_y_min),
                    actual=str(head_table.y_min),
                )
            )

        if head_table.x_max != computed_x_max:
            issues.append(
                AuditIssue(
                    severity="error",
                    table="head",
                    field="x_max",
                    message=(
                        f"head.x_max ({head_table.x_max}) does not match computed glyph x_max ({computed_x_max})"
                    ),
                    expected=str(computed_x_max),
                    actual=str(head_table.x_max),
                )
            )

        if head_table.y_max != computed_y_max:
            issues.append(
                AuditIssue(
                    severity="error",
                    table="head",
                    field="y_max",
                    message=(
                        f"head.y_max ({head_table.y_max}) does not match computed glyph y_max ({computed_y_max})"
                    ),
                    expected=str(computed_y_max),
                    actual=str(head_table.y_max),
                )
            )

    return issues


def _compute_glyph_bounds(
    glyph_accessor: Font.GlyphAccessor,
    glyph_ids: tuple,
) -> tuple[int, int, int, int] | None:
    """Compute minimum and maximum bounds from all glyph outlines.

    Args:
        glyph_accessor: Font's glyph_accessor instance.
        glyph_ids: Tuple of all glyph IDs.

    Returns:
        Tuple of (x_min, y_min, x_max, y_max) from all glyph outlines,
        or None if no glyph has outline data.
    """
    x_min: float | None = None
    y_min: float | None = None
    x_max: float | None = None
    y_max: float | None = None

    for gid in glyph_ids:
        glyph = glyph_accessor.get_glyph_by_id(gid)
        if glyph.path is None:
            continue
        for cmd in glyph.path:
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
