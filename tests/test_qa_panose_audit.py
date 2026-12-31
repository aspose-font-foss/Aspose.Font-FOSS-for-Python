"""Tests for PANOSE audit in FontQaReporter (FONT-636)."""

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


def test_panose_audit_section_exists(roboto: TtfFont) -> None:
    """Verify panose_audit section exists in QA report payload."""
    report = FontQaReporter.build(roboto)
    payload = report.payload
    assert "panose_audit" in payload
    pa = payload["panose_audit"]
    assert isinstance(pa, dict)


def test_panose_audit_has_status(roboto: TtfFont) -> None:
    """Verify panose_audit has status field."""
    report = FontQaReporter.build(roboto)
    pa = report.payload["panose_audit"]
    assert "status" in pa
    assert pa["status"] in ("valid", "issues_found")


def test_panose_audit_has_issue_counts(roboto: TtfFont) -> None:
    """Verify panose_audit has issue count fields."""
    report = FontQaReporter.build(roboto)
    pa = report.payload["panose_audit"]
    assert "issue_count" in pa
    assert "blocker_count" in pa
    assert "warning_count" in pa
    assert isinstance(pa["issue_count"], int)
    assert isinstance(pa["blocker_count"], int)
    assert isinstance(pa["warning_count"], int)


def test_panose_audit_has_panose_fields(roboto: TtfFont) -> None:
    """Verify panose_audit has decoded PANOSE fields."""
    report = FontQaReporter.build(roboto)
    pa = report.payload["panose_audit"]
    assert "panose" in pa
    panose = pa["panose"]
    assert isinstance(panose, dict)
    assert "family_type" in panose
    assert "serif_style" in panose
    assert "weight" in panose
    assert "proportion" in panose
    assert "contrast" in panose
    assert "stroke_var" in panose
    assert "arm_style" in panose
    assert "letter_form" in panose
    assert "midline" in panose
    assert "x_height" in panose
    assert "raw" in panose


def test_panose_audit_includes_is_all_zeros(roboto: TtfFont) -> None:
    """Verify panose_audit includes is_all_zeros boolean."""
    report = FontQaReporter.build(roboto)
    pa = report.payload["panose_audit"]
    assert "is_all_zeros" in pa
    assert isinstance(pa["is_all_zeros"], bool)


def test_panose_audit_includes_is_monospace_proportion(roboto: TtfFont) -> None:
    """Verify panose_audit includes is_monospace_proportion field."""
    report = FontQaReporter.build(roboto)
    pa = report.payload["panose_audit"]
    assert "is_monospace_proportion" in pa
    assert isinstance(pa["is_monospace_proportion"], bool)


def test_panose_audit_includes_monospace_consistency(roboto: TtfFont) -> None:
    """Verify panose_audit includes monospace_consistency field."""
    report = FontQaReporter.build(roboto)
    pa = report.payload["panose_audit"]
    assert "monospace_consistency" in pa
    assert pa["monospace_consistency"] in ("consistent", "mismatch", "unknown")


def test_panose_audit_has_issues_list(roboto: TtfFont) -> None:
    """Verify panose_audit has issues list field."""
    report = FontQaReporter.build(roboto)
    pa = report.payload["panose_audit"]
    assert "issues" in pa
    assert isinstance(pa["issues"], list)
    for issue in pa["issues"]:
        assert isinstance(issue, dict)
        assert "code" in issue
        assert "severity" in issue
        assert "message" in issue


def test_panose_audit_uses_correct_severities(roboto: TtfFont) -> None:
    """Verify panose_audit uses correct severity levels."""
    report = FontQaReporter.build(roboto)
    pa = report.payload["panose_audit"]
    pa_issues = pa.get("issues", [])
    severities = [i.get("severity") for i in pa_issues if isinstance(i, dict)]
    valid_severities = ("blocker", "warning", "info")
    for sev in severities:
        assert sev in valid_severities


def test_panose_audit_blocker_count_is_zero(roboto: TtfFont) -> None:
    """Verify panose_audit blocker_count is 0 (PANOSE issues are never blockers)."""
    report = FontQaReporter.build(roboto)
    pa = report.payload["panose_audit"]
    assert pa.get("blocker_count") == 0


def test_panose_audit_warning_count_matches_issues(roboto: TtfFont) -> None:
    """Verify warning_count matches number of warning issues."""
    report = FontQaReporter.build(roboto)
    pa = report.payload["panose_audit"]
    pa_issues = pa.get("issues", [])
    warning_count = pa.get("warning_count", 0)
    actual_warnings = sum(1 for i in pa_issues if isinstance(i, dict) and i.get("severity") == "warning")
    assert warning_count == actual_warnings


def test_panose_audit_section_in_html(roboto: TtfFont, tmp_path: Path) -> None:
    """Verify panose_audit section appears in HTML output."""
    report = FontQaReporter.build(roboto)
    html_path = report.write_html(tmp_path / "qa.html")
    html = html_path.read_text(encoding="utf-8")
    assert "PANOSE Audit" in html
    assert "Issue count" in html


def test_panose_audit_raw_tuple(roboto: TtfFont) -> None:
    """Verify panose_audit panose.raw is a tuple of 10 integers."""
    report = FontQaReporter.build(roboto)
    pa = report.payload["panose_audit"]
    panose = pa["panose"]
    raw = panose.get("raw")
    assert isinstance(raw, tuple)
    assert len(raw) == 10
    for val in raw:
        assert isinstance(val, int)


def test_panose_audit_status_valid_for_proportional_font(roboto: TtfFont) -> None:
    """Verify panose_audit status is valid for a proportional font (Roboto)."""
    report = FontQaReporter.build(roboto)
    pa = report.payload["panose_audit"]
    assert pa["status"] == "valid"


def test_panose_audit_roboto_has_expected_family_type(roboto: TtfFont) -> None:
    """Verify Roboto has expected PANOSE family type (2 = Latin Text)."""
    report = FontQaReporter.build(roboto)
    pa = report.payload["panose_audit"]
    panose = pa["panose"]
    assert panose["family_type"] == 2
    assert pa["is_all_zeros"] is False
    assert pa["is_monospace_proportion"] is False
    assert pa["monospace_consistency"] == "consistent"
