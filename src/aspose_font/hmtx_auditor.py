"""hmtx and hhea table auditor engine."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from aspose_font._font_base import Font


@dataclass(frozen=True, slots=True)
class AuditIssue:
    severity: Literal["error", "warning"]
    table: str
    field: str
    message: str
    expected: str
    actual: str


def audit_hmtx_hhea(font: Font) -> list[AuditIssue]:
    issues: list[AuditIssue] = []

    if font.font_type.value not in ("TTF", "OTF"):
        return issues

    ttf_tables = getattr(font, "ttf_tables", None)
    if ttf_tables is None:
        return issues

    hmtx = getattr(ttf_tables, "hmtx", None)
    hhea = getattr(ttf_tables, "hhea", None)
    maxp = getattr(ttf_tables, "maxp", None)

    if hmtx is None or hhea is None or maxp is None:
        return issues

    num_glyphs = maxp.num_glyphs
    hmtx_metrics_count = len(hmtx.metrics)

    if hmtx_metrics_count != num_glyphs:
        issues.append(
            AuditIssue(
                severity="error",
                table="hmtx",
                field="metric_count",
                message=f"hmtx metric count ({hmtx_metrics_count}) does not match num_glyphs ({num_glyphs})",
                expected=str(num_glyphs),
                actual=str(hmtx_metrics_count),
            )
        )

    advance_width_max = hhea.advance_width_max
    max_advance_found = 0
    for metric in hmtx.metrics:
        if metric.advance_width > max_advance_found:
            max_advance_found = metric.advance_width

    if max_advance_found > advance_width_max:
        issues.append(
            AuditIssue(
                severity="error",
                table="hhea",
                field="advance_width_max",
                message=f"hhea.advance_width_max ({advance_width_max}) is less than maximum hmtx advance width ({max_advance_found})",
                expected=f"at least {max_advance_found}",
                actual=str(advance_width_max),
            )
        )

    return issues
