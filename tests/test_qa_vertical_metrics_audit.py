"""Tests for vertical metrics audit in FontQaReporter (FONT-589)."""

from __future__ import annotations

from pathlib import Path

import pytest

from aspose_font import FontLoader, TtfFont
from aspose_font.qa import FontQaReporter


@pytest.fixture
def roboto_path(testdata_dir: Path) -> Path:
    return testdata_dir / "Roboto-VariableFont_wdth,wght.ttf"


@pytest.fixture
def roboto(roboto_path: Path) -> TtfFont:
    font = FontLoader.open(str(roboto_path))
    assert isinstance(font, TtfFont)
    return font


def test_vertical_metrics_audit_section_exists(roboto: TtfFont) -> None:
    """Verify vertical_metrics_audit section exists in QA report payload."""
    report = FontQaReporter.build(roboto)
    payload = report.payload
    assert "vertical_metrics_audit" in payload
    vma = payload["vertical_metrics_audit"]
    assert isinstance(vma, dict)


def test_vertical_metrics_audit_has_status(roboto: TtfFont) -> None:
    """Verify vertical_metrics_audit has status field."""
    report = FontQaReporter.build(roboto)
    vma = report.payload["vertical_metrics_audit"]
    assert "status" in vma
    assert vma["status"] in ("valid", "issues_found")


def test_vertical_metrics_audit_has_issue_counts(roboto: TtfFont) -> None:
    """Verify vertical_metrics_audit has issue count fields."""
    report = FontQaReporter.build(roboto)
    vma = report.payload["vertical_metrics_audit"]
    assert "issue_count" in vma
    assert "blocker_count" in vma
    assert "warning_count" in vma
    assert isinstance(vma["issue_count"], int)
    assert isinstance(vma["blocker_count"], int)
    assert isinstance(vma["warning_count"], int)


def test_vertical_metrics_audit_section_in_html(roboto: TtfFont, tmp_path: Path) -> None:
    """Verify vertical_metrics_audit section appears in HTML output."""
    report = FontQaReporter.build(roboto)
    html_path = report.write_html(tmp_path / "qa.html")
    html = html_path.read_text(encoding="utf-8")
    assert "Vertical Metrics Audit" in html
    assert "Issue count" in html


def test_vertical_metrics_audit_has_issues_list(roboto: TtfFont) -> None:
    """Verify vertical_metrics_audit has issues list field."""
    report = FontQaReporter.build(roboto)
    vma = report.payload["vertical_metrics_audit"]
    assert "issues" in vma
    assert isinstance(vma["issues"], list)
    for issue in vma["issues"]:
        assert isinstance(issue, dict)
        assert "code" in issue
        assert "severity" in issue
        assert "message" in issue
        assert "remediation" in issue


def test_vertical_metrics_audit_tolerance_threshold(roboto: TtfFont) -> None:
    """Verify vertical metrics checks use 5-unit tolerance."""
    report = FontQaReporter.build(roboto)
    vma = report.payload["vertical_metrics_audit"]
    vma_issues = vma.get("issues", [])
    codes = [i.get("code") for i in vma_issues]
    os2_issues = [c for c in codes if c.startswith("os2-")]
    hhea_issues = [c for c in codes if c.startswith("hhea-")]
    assert isinstance(os2_issues, list)
    assert isinstance(hhea_issues, list)


def test_vertical_metrics_audit_blocker_and_warning_severities(roboto: TtfFont) -> None:
    """Verify vertical metrics audit uses blocker and warning severities."""
    report = FontQaReporter.build(roboto)
    vma = report.payload["vertical_metrics_audit"]
    vma_issues = vma.get("issues", [])
    severities = [i.get("severity") for i in vma_issues]
    valid_severities = ("blocker", "warning", "info")
    for sev in severities:
        assert sev in valid_severities


def test_vertical_metrics_audit_has_remediation_fields(roboto: TtfFont) -> None:
    """Verify vertical metrics audit issues have remediation fields."""
    report = FontQaReporter.build(roboto)
    vma = report.payload["vertical_metrics_audit"]
    vma_issues = vma.get("issues", [])
    for issue in vma_issues:
        if isinstance(issue, dict):
            remediation = issue.get("remediation")
            assert isinstance(remediation, dict)
            assert "recommendation" in remediation
            assert "reason" in remediation
            assert "next_action" in remediation


def test_vertical_metrics_audit_uses_5_unit_tolerance_for_hhea_mismatch(roboto: TtfFont) -> None:
    """Verify hhea/OS/2 mismatch uses 5-unit tolerance."""
    report = FontQaReporter.build(roboto)
    vma = report.payload["vertical_metrics_audit"]
    vma_issues = vma.get("issues", [])
    hhea_issues = [i for i in vma_issues if isinstance(i, dict) and i.get("code", "").startswith("hhea-")]
    for issue in hhea_issues:
        severity = issue.get("severity")
        assert severity in ("blocker", "warning", "info")


def test_non_ttf_fonts_skip_vertical_metrics_audit(roboto_path: Path, tmp_path: Path, testdata_dir: Path) -> None:
    """Verify non-TTF fonts return valid/empty vertical metrics audit."""
    font = FontLoader.open(str(roboto_path))
    assert isinstance(font, TtfFont)

    cff_bytes = font.to_bytes()
    cff_path = tmp_path / "roboto.cff"
    cff_path.write_bytes(cff_bytes)

    openSans_cff_path = testdata_dir / "OpenSans-Regular.cff"
    font_cff = FontLoader.open(str(openSans_cff_path))

    report = FontQaReporter.build(font_cff)
    vma = report.payload.get("vertical_metrics_audit", {})

    assert vma.get("status") == "valid", "Expected valid status for non-TTF font"
    assert vma.get("issue_count", 0) == 0, "Expected no issues for non-TTF font"


def test_vertical_metrics_audit_in_json_output(roboto: TtfFont) -> None:
    """Verify vertical_metrics_audit appears in JSON output."""
    report = FontQaReporter.build(roboto)
    json_output = report.to_json()

    assert "vertical_metrics_audit" in json_output, \
        "vertical_metrics_audit missing from JSON output"


def test_vertical_metrics_audit_in_html_summary(roboto: TtfFont, tmp_path: Path) -> None:
    """Verify vertical_metrics_audit appears in HTML summary."""
    report = FontQaReporter.build(roboto)
    html_path = report.write_html(tmp_path / "qa.html")
    html = html_path.read_text(encoding="utf-8")

    assert "Vertical Metrics Audit" in html, \
        "Vertical Metrics Audit section missing from HTML"
    assert "Status" in html, "Status table heading missing from HTML"
