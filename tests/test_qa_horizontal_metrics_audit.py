"""Tests for horizontal metrics audit in FontQaReporter (FONT-617)."""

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


def test_horizontal_metrics_audit_section_exists(roboto: TtfFont) -> None:
    """Verify horizontal_metrics_audit section exists in QA report payload."""
    report = FontQaReporter.build(roboto)
    payload = report.payload
    assert "horizontal_metrics_audit" in payload
    hma = payload["horizontal_metrics_audit"]
    assert isinstance(hma, dict)


def test_horizontal_metrics_audit_has_status(roboto: TtfFont) -> None:
    """Verify horizontal_metrics_audit has status field."""
    report = FontQaReporter.build(roboto)
    hma = report.payload["horizontal_metrics_audit"]
    assert "status" in hma
    assert hma["status"] in ("valid", "issues_found")


def test_horizontal_metrics_audit_has_issue_counts(roboto: TtfFont) -> None:
    """Verify horizontal_metrics_audit has issue count fields."""
    report = FontQaReporter.build(roboto)
    hma = report.payload["horizontal_metrics_audit"]
    assert "issue_count" in hma
    assert "blocker_count" in hma
    assert "warning_count" in hma
    assert isinstance(hma["issue_count"], int)
    assert isinstance(hma["blocker_count"], int)
    assert isinstance(hma["warning_count"], int)


def test_horizontal_metrics_audit_section_in_html(roboto: TtfFont, tmp_path: Path) -> None:
    """Verify horizontal_metrics_audit section appears in HTML output."""
    report = FontQaReporter.build(roboto)
    html_path = report.write_html(tmp_path / "qa.html")
    html = html_path.read_text(encoding="utf-8")
    assert "Horizontal Metrics Audit" in html
    assert "Issue count" in html


def test_horizontal_metrics_audit_has_issues_list(roboto: TtfFont) -> None:
    """Verify horizontal_metrics_audit has issues list field."""
    report = FontQaReporter.build(roboto)
    hma = report.payload["horizontal_metrics_audit"]
    assert "issues" in hma
    assert isinstance(hma["issues"], list)
    for issue in hma["issues"]:
        assert isinstance(issue, dict)
        assert "code" in issue
        assert "severity" in issue
        assert "message" in issue
        assert "remediation" in issue


def test_horizontal_metrics_audit_uses_correct_severities(roboto: TtfFont) -> None:
    """Verify horizontal metrics audit uses correct severity levels."""
    report = FontQaReporter.build(roboto)
    hma = report.payload["horizontal_metrics_audit"]
    hma_issues = hma.get("issues", [])
    severities = [i.get("severity") for i in hma_issues if isinstance(i, dict)]
    valid_severities = ("blocker", "warning", "info")
    for sev in severities:
        assert sev in valid_severities


def test_horizontal_metrics_audit_blocker_count_matches_issues(roboto: TtfFont) -> None:
    """Verify blocker_count matches number of blocker issues."""
    report = FontQaReporter.build(roboto)
    hma = report.payload["horizontal_metrics_audit"]
    hma_issues = hma.get("issues", [])
    blocker_count = hma.get("blocker_count", 0)
    actual_blockers = sum(1 for i in hma_issues if isinstance(i, dict) and i.get("severity") == "blocker")
    assert blocker_count == actual_blockers


def test_horizontal_metrics_audit_warning_count_matches_issues(roboto: TtfFont) -> None:
    """Verify warning_count matches number of warning issues."""
    report = FontQaReporter.build(roboto)
    hma = report.payload["horizontal_metrics_audit"]
    hma_issues = hma.get("issues", [])
    warning_count = hma.get("warning_count", 0)
    actual_warnings = sum(1 for i in hma_issues if isinstance(i, dict) and i.get("severity") == "warning")
    assert warning_count == actual_warnings


def test_horizontal_metrics_audit_in_json_output(roboto: TtfFont) -> None:
    """Verify horizontal_metrics_audit appears in JSON output."""
    report = FontQaReporter.build(roboto)
    json_output = report.to_json()

    assert "horizontal_metrics_audit" in json_output, \
        "horizontal_metrics_audit missing from JSON output"


def test_horizontal_metrics_audit_in_html_summary(roboto: TtfFont, tmp_path: Path) -> None:
    """Verify horizontal_metrics_audit appears in HTML summary."""
    report = FontQaReporter.build(roboto)
    html_path = report.write_html(tmp_path / "qa.html")
    html = html_path.read_text(encoding="utf-8")

    assert "Horizontal Metrics Audit" in html, \
        "Horizontal Metrics Audit section missing from HTML"
    assert "Status" in html, "Status table heading missing from HTML"
