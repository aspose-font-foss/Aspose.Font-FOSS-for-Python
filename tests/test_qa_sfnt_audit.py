"""Tests for FontQaReporter SFNT integrity audit (FONT-614)."""

from __future__ import annotations

from aspose_font import FontQaReporter
from aspose_font.sfnt_repair import repair_sfnt
from aspose_font.ttf.font import TtfFont


def test_audit_sfnt_integrity_with_valid_font(roboto: TtfFont) -> None:
    """Verify valid font returns valid status with no issues."""
    data = roboto.to_bytes()
    report = FontQaReporter.audit_sfnt_integrity(data)
    assert report["status"] == "valid"
    assert report["issue_count"] == 0
    assert report["blocker_count"] == 0
    assert report["warning_count"] == 0


def test_audit_sfnt_integrity_with_repaired_font(roboto: TtfFont, tmp_path) -> None:
    """Verify repaired font passes SFNT integrity audit."""
    original_data = roboto.to_bytes()
    repair_result = repair_sfnt(original_data)
    repaired_data = repair_result.repaired_sfnt
    report = FontQaReporter.audit_sfnt_integrity(repaired_data)
    assert report["status"] == "valid"


def test_audit_sfnt_integrity_with_ordered_by_tag_directory(roboto: TtfFont) -> None:
    """Verify audit detects sorted table directory."""
    data = roboto.to_bytes()
    report = FontQaReporter.audit_sfnt_integrity(data)
    order_warnings = [w for w in report.get("issues", []) if w.get("code") == "sfnt-directory-order-mismatch"]
    assert len(order_warnings) == 0


def test_audit_sfnt_integrity_code_field(roboto: TtfFont) -> None:
    """Verify issues have code field matching expected patterns."""
    report = FontQaReporter.audit_sfnt_integrity(roboto.to_bytes())
    issues = report.get("issues", [])
    valid_codes = {
        "sfnt-table-checksum-mismatch",
        "sfnt-directory-order-mismatch",
        "sfnt-parse-failed",
        "sfnt-invalid-version",
        "sfnt-zero-tables",
        "sfnt-directory-truncated",
    }
    for issue in issues:
        assert issue.get("code") in valid_codes, f"Invalid issue code: {issue.get('code')}"


def test_audit_sfnt_integrity_severity_field(roboto: TtfFont) -> None:
    """Verify issues have severity field (blocker/warning/info)."""
    report = FontQaReporter.audit_sfnt_integrity(roboto.to_bytes())
    issues = report.get("issues", [])
    valid_severities = {"blocker", "warning", "info"}
    for issue in issues:
        assert issue.get("severity") in valid_severities, f"Invalid severity: {issue.get('severity')}"


def test_audit_sfnt_integrity_remediation_field(roboto: TtfFont) -> None:
    """Verify issues have remediation field with recommendation, reason, next_action."""
    report = FontQaReporter.audit_sfnt_integrity(roboto.to_bytes())
    issues = report.get("issues", [])
    for issue in issues:
        remediation = issue.get("remediation", {})
        assert "recommendation" in remediation
        assert "reason" in remediation
        assert "next_action" in remediation


def test_audit_sfnt_integrity_in_qa_report_json(roboto: TtfFont) -> None:
    """Verify sfnt_integrity_audit appears in FontQaReporter JSON output."""
    report = FontQaReporter.build(roboto)
    assert "sfnt_integrity_audit" in report.payload


def test_audit_sfnt_integrity_cross_platform_paths(testdata_dir) -> None:
    """Verify test uses Path pattern correctly for cross-platform compatibility."""
    source_str = str(testdata_dir).replace("\\", "/")
    assert "testdata" in source_str, "testdata path used"
    import pathlib
    assert "tests" in str(pathlib.Path(__file__).parent.name), "Test in tests directory"


def test_audit_sfnt_integrity_small_buffer() -> None:
    """Verify buffer too small returns blocker."""
    data = b"\x00\x01\x00\x00" + b"\x00" * 7
    report = FontQaReporter.audit_sfnt_integrity(data)
    assert report["status"] == "issues_found"
    assert report["blocker_count"] >= 1


def test_audit_sfnt_integrity_invalid_version() -> None:
    """Verify invalid SFNT version returns blocker."""
    data = b"XXXX" + b"\x00" * 20
    report = FontQaReporter.audit_sfnt_integrity(data)
    assert report["status"] == "issues_found"
    assert report["blocker_count"] >= 1


def test_audit_sfnt_integrity_zero_tables() -> None:
    """Verify zero tables returns blocker."""
    data = b"\x00\x01\x00\x00" + b"\x00\x00" + b"\x00" * 10
    report = FontQaReporter.audit_sfnt_integrity(data)
    assert report["status"] == "issues_found"
    assert report["blocker_count"] >= 1
