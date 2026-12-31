"""GSUB table integrity auditor engine."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from aspose_font._font_base import Font
from aspose_font.ttf.tables.gsub import GsubTable


@dataclass(frozen=True, slots=True)
class AuditIssue:
    severity: Literal["error", "warning"]
    table: str
    field: str
    message: str
    expected: str
    actual: str


def audit_gsub(font: Font) -> list[AuditIssue]:
    """Audit GSUB table for integrity issues.

    Args:
        font: The font to audit.

    Returns:
        List of audit issues found. Empty list if no issues or GSUB not present.
    """
    issues: list[AuditIssue] = []

    if font.font_type.value not in ("TTF", "OTF"):
        return issues

    ttf_tables = getattr(font, "ttf_tables", None)
    if ttf_tables is None:
        return issues

    gsub = getattr(ttf_tables, "gsub", None)
    if gsub is None:
        return issues

    issues.extend(_audit_gsub_structure(gsub, font))

    return issues


def _audit_gsub_structure(gsub: GsubTable, font: Font) -> list[AuditIssue]:
    """Audit GSUB table structure for integrity issues."""
    issues: list[AuditIssue] = []

    if gsub.lookup_list is None:
        if gsub.lookup_list_offset != 0:
            issues.append(
                AuditIssue(
                    severity="error",
                    table="GSUB",
                    field="lookup_list",
                    message="GSUB lookup list pointer is non-zero but lookup list could not be parsed",
                    expected="Valid lookup list with lookup records",
                    actual="Lookup list not parsed",
                )
            )
        return issues

    lookup_count = len(gsub.lookup_list)

    if lookup_count == 0 and gsub.feature_list is not None:
        feature_count = len(gsub.feature_list) if gsub.feature_list else 0
        if feature_count > 0:
            issues.append(
                AuditIssue(
                    severity="warning",
                    table="GSUB",
                    field="lookup_count",
                    message="GSUB has features but no lookups defined",
                    expected="At least one lookup for each feature",
                    actual="0 lookups defined",
                )
            )

    for lookup_idx, subtable in enumerate(gsub.lookup_list):
        lookup_id = lookup_idx + 1

        if hasattr(subtable, "coverage_offset"):
            coverage_offset = subtable.coverage_offset

            if coverage_offset >= len(gsub._raw):
                issues.append(
                    AuditIssue(
                        severity="error",
                        table="GSUB",
                        field=f"lookup_{lookup_id}_coverage",
                        message=f"Coverage table offset {coverage_offset} is outside GSUB table bounds",
                        expected=f"Coverage offset within table bounds (0 - {len(gsub._raw)})",
                        actual=str(coverage_offset),
                    )
                )
                continue

    if gsub.script_list is not None:
        for script_idx, (script_tag, script_offset) in enumerate(gsub.script_list):
            if script_offset >= len(gsub._raw):
                issues.append(
                    AuditIssue(
                        severity="error",
                        table="GSUB",
                        field=f"script_{script_tag}_offset",
                        message=f"Script '{script_tag}' offset {script_offset} is outside GSUB table bounds",
                        expected=f"Script offset within table bounds (0 - {len(gsub._raw)})",
                        actual=str(script_offset),
                    )
                )

    if gsub.feature_list is not None:
        for feature_idx, feature in enumerate(gsub.feature_list):
            if feature.feature_params_offset > 0:
                feature_params_offset = feature.feature_params_offset
                if feature_params_offset >= len(gsub._raw):
                    issues.append(
                        AuditIssue(
                            severity="error",
                            table="GSUB",
                            field=f"feature_{feature.feature_tag}_params_offset",
                            message=f"Feature '{feature.feature_tag}' params offset {feature_params_offset} is outside GSUB table bounds",
                            expected=f"Feature params offset within table bounds (0 - {len(gsub._raw)})",
                            actual=str(feature_params_offset),
                        )
                    )

    return issues
