"""Tests for head and maxp bounds audit in FontQaReporter (FONT-620)."""

from __future__ import annotations

from pathlib import Path

import pytest

from aspose_font import CffFont, FontLoader, TtfFont
from aspose_font.qa import FontQaReporter


@pytest.fixture
def roboto_path(testdata_dir: Path) -> Path:
    return testdata_dir / "Roboto-VariableFont_wdth,wght.ttf"


@pytest.fixture
def roboto(roboto_path: Path) -> TtfFont:
    font = FontLoader.open(str(roboto_path))
    assert isinstance(font, TtfFont)
    return font


def test_bounds_audit_section_exists(roboto: TtfFont) -> None:
    """Verify head_maxp_audit section exists in QA report payload."""
    report = FontQaReporter.build(roboto)
    payload = report.payload
    assert "head_maxp_audit" in payload
    hma = payload["head_maxp_audit"]
    assert isinstance(hma, dict)


def test_bounds_audit_has_status(roboto: TtfFont) -> None:
    """Verify head_maxp_audit has status field."""
    report = FontQaReporter.build(roboto)
    hma = report.payload["head_maxp_audit"]
    assert "status" in hma
    assert hma["status"] in ("valid", "issues_found")


def test_bounds_audit_has_issue_counts(roboto: TtfFont) -> None:
    """Verify head_maxp_audit has issue count fields."""
    report = FontQaReporter.build(roboto)
    hma = report.payload["head_maxp_audit"]
    assert "issue_count" in hma
    assert "blocker_count" in hma
    assert "warning_count" in hma
    assert isinstance(hma["issue_count"], int)
    assert isinstance(hma["blocker_count"], int)
    assert isinstance(hma["warning_count"], int)


def test_bounds_audit_has_issues_list(roboto: TtfFont) -> None:
    """Verify head_maxp_audit has issues list field."""
    report = FontQaReporter.build(roboto)
    hma = report.payload["head_maxp_audit"]
    assert "issues" in hma
    assert isinstance(hma["issues"], list)
    for issue in hma["issues"]:
        assert isinstance(issue, dict)
        assert "code" in issue
        assert "severity" in issue
        assert "message" in issue
        assert "remediation" in issue


def test_bounds_audit_uses_correct_severities(roboto: TtfFont) -> None:
    """Verify bounds audit uses correct severity levels."""
    report = FontQaReporter.build(roboto)
    hma = report.payload["head_maxp_audit"]
    hma_issues = hma.get("issues", [])
    severities = [i.get("severity") for i in hma_issues if isinstance(i, dict)]
    valid_severities = ("blocker", "warning", "info")
    for sev in severities:
        assert sev in valid_severities


def test_bounds_audit_blocker_count_matches_issues(roboto: TtfFont) -> None:
    """Verify blocker_count matches number of blocker issues."""
    report = FontQaReporter.build(roboto)
    hma = report.payload["head_maxp_audit"]
    hma_issues = hma.get("issues", [])
    blocker_count = hma.get("blocker_count", 0)
    actual_blockers = sum(1 for i in hma_issues if isinstance(i, dict) and i.get("severity") == "blocker")
    assert blocker_count == actual_blockers


def test_bounds_audit_warning_count_matches_issues(roboto: TtfFont) -> None:
    """Verify warning_count matches number of warning issues."""
    report = FontQaReporter.build(roboto)
    hma = report.payload["head_maxp_audit"]
    hma_issues = hma.get("issues", [])
    warning_count = hma.get("warning_count", 0)
    actual_warnings = sum(1 for i in hma_issues if isinstance(i, dict) and i.get("severity") == "warning")
    assert warning_count == actual_warnings


def test_bounds_audit_in_json_output(roboto: TtfFont) -> None:
    """Verify head_maxp_audit appears in JSON output."""
    report = FontQaReporter.build(roboto)
    json_output = report.to_json()

    assert "head_maxp_audit" in json_output, \
        "head_maxp_audit missing from JSON output"


def test_bounds_audit_in_html_output(roboto: TtfFont, tmp_path: Path) -> None:
    """Verify head_maxp_audit appears in HTML output."""
    report = FontQaReporter.build(roboto)
    html_path = report.write_html(tmp_path / "qa.html")
    html = html_path.read_text(encoding="utf-8")

    assert "Head & maxp Audit" in html, \
        "Head & maxp Audit section missing from HTML"
    assert "Status" in html, "Status table heading missing from HTML"


def test_bounds_audit_handles_non_ttf_font(opensans_cff: CffFont) -> None:
    """Verify bounds audit handles non-TTF fonts gracefully."""
    report = FontQaReporter.build(opensans_cff)
    hma = report.payload["head_maxp_audit"]
    assert hma["status"] == "valid"
    assert hma["issue_count"] == 0


def test_bounds_audit_cff_font(roboto: TtfFont, tmp_path: Path) -> None:
    """Verify bounds audit does not raise exceptions for valid TTF fonts."""
    report = FontQaReporter.build(roboto)
    hma = report.payload["head_maxp_audit"]
    assert hma["status"] in ("valid", "issues_found")
    html_path = report.write_html(tmp_path / "qa.html")
    assert html_path.exists()
