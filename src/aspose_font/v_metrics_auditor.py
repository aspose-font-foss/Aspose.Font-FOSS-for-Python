"""Pure-Python vhea, vmtx, and VVAR Vertical Metrics Auditor."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from aspose_font._font_base import Font


@dataclass(frozen=True, slots=True)
class VerticalAuditIssue:
    severity: Literal["error", "warning"]
    table: str
    field: str
    message: str
    expected: str
    actual: str


class VerticalMetricsAuditor:
    """Audit consistency between vhea, vmtx, and VVAR tables."""

    def __init__(self, font: Font) -> None:
        self.font = font

    def audit(self) -> list[str]:
        """Return list of issue messages for vertical metrics inconsistencies."""
        issues: list[str] = []

        if self.font.font_type.value not in ("TTF", "OTF"):
            return issues

        ttf_tables = getattr(self.font, "ttf_tables", None)
        if ttf_tables is None:
            return issues

        vhea = getattr(ttf_tables, "vhea", None)
        vmtx = getattr(ttf_tables, "vmtx", None)
        vvar = getattr(ttf_tables, "vvar", None)
        maxp = getattr(ttf_tables, "maxp", None)

        if vhea is None or vmtx is None or maxp is None:
            return issues

        num_glyphs = maxp.num_glyphs
        vmtx_metrics_count = len(vmtx.metrics)

        if vmtx_metrics_count != num_glyphs:
            issues.append(
                VerticalAuditIssue(
                    severity="error",
                    table="vmtx",
                    field="metric_count",
                    message=f"vmtx metric count ({vmtx_metrics_count}) does not match num_glyphs ({num_glyphs})",
                    expected=str(num_glyphs),
                    actual=str(vmtx_metrics_count),
                ).message
            )

        if vmtx_metrics_count != vhea.number_of_vmetrics:
            issues.append(
                VerticalAuditIssue(
                    severity="error",
                    table="vhea",
                    field="number_of_vmetrics",
                    message=(
                        f"vhea.number_of_vmetrics ({vhea.number_of_vmetrics}) "
                        f"does not match vmtx metric count ({vmtx_metrics_count})"
                    ),
                    expected=str(vmtx_metrics_count),
                    actual=str(vhea.number_of_vmetrics),
                ).message
            )

        advance_height_max = vhea.advance_height_max
        max_advance_found = 0
        for metric in vmtx.metrics:
            if metric.advance_height > max_advance_found:
                max_advance_found = metric.advance_height

        if max_advance_found > advance_height_max:
            issues.append(
                VerticalAuditIssue(
                    severity="error",
                    table="vhea",
                    field="advance_height_max",
                    message=(
                        f"vhea.advance_height_max ({advance_height_max}) "
                        f"is less than maximum vmtx advance_height ({max_advance_found})"
                    ),
                    expected=f"at least {max_advance_found}",
                    actual=str(advance_height_max),
                ).message
            )

        if vvar is not None:
            self._audit_vvar_consistency(vvar, vmtx, issues)

        return [issue for issue in issues if isinstance(issue, str)]

    def _audit_vvar_consistency(
        self, vvar: object, vmtx: object, issues: list[str]
    ) -> None:
        """Audit VVAR vertical metric variations consistency."""
        value_tags = set()
        if hasattr(vvar, "get_metric_tags"):
            value_tags = vvar.get_metric_tags()

        if not value_tags:
            return

        vertical_metric_tags = {"vasc", "vcdt", "vcrs"}
        used_tags = value_tags & vertical_metric_tags

        if not used_tags:
            return

        for value_tag in used_tags:
            if hasattr(vvar, "value_records"):
                matching = [r for r in vvar.value_records if r.value_tag == value_tag]
                for record in matching:
                    axis_tag = getattr(record, "axis_tag", "")
                    if axis_tag:
                        issues.append(
                            VerticalAuditIssue(
                                severity="warning",
                                table="VVAR",
                                field=f"{value_tag}:{axis_tag}",
                                message=f"VVAR has vertical metric variation for {value_tag} on {axis_tag} axis",
                                expected="no variations or handled gracefully",
                                actual=f"delta set index: {record.delta_set_index}",
                            ).message
                        )
