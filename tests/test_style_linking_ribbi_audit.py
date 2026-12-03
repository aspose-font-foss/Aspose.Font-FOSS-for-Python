"""Tests for style-linking & RIBBI consistency audit in FontQaReporter (FONT-598)."""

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


def test_audit_style_linking_ribbi_returns_valid_structure(roboto: TtfFont) -> None:
    """Verify audit_style_linking_ribbi returns proper structure."""
    result = FontQaReporter.audit_style_linking_ribbi(roboto)

    assert isinstance(result, dict)
    assert "status" in result
    assert "issue_count" in result
    assert "blocker_count" in result
    assert "warning_count" in result
    assert "issues" in result

    assert isinstance(result["status"], str)
    assert isinstance(result["issue_count"], int)
    assert isinstance(result["blocker_count"], int)
    assert isinstance(result["warning_count"], int)
    assert isinstance(result["issues"], list)

    assert result["blocker_count"] == 0


def test_audit_style_linking_ribbi_with_clean_font(roboto: TtfFont) -> None:
    """Verify audit returns valid status for clean, correct font."""
    result = FontQaReporter.audit_style_linking_ribbi(roboto)

    assert result["status"] == "valid"
    assert result["issue_count"] == 0
    assert result["warning_count"] == 0
    assert len(result["issues"]) == 0


def test_audit_style_linking_ribbi_non_ttf_returns_valid(opensans_cff: CffFont) -> None:
    """Verify audit returns valid for non-TTF fonts."""
    result = FontQaReporter.audit_style_linking_ribbi(opensans_cff)

    assert result["status"] == "valid"
    assert result["issue_count"] == 0
    assert result["blocker_count"] == 0
    assert result["warning_count"] == 0
    assert result["issues"] == []


def test_audit_style_linking_ribbi_in_qa_report(roboto: TtfFont) -> None:
    """Verify style_linking_ribbi_audit is included in FontQaReporter.build() output."""
    report = FontQaReporter.build(roboto, presets=("latin",), text="QA")
    payload = report.to_dict()

    assert "style_linking_ribbi_audit" in payload
    style_linking_ribbi = payload["style_linking_ribbi_audit"]

    assert isinstance(style_linking_ribbi, dict)
    assert "status" in style_linking_ribbi
    assert "issue_count" in style_linking_ribbi
    assert "blocker_count" in style_linking_ribbi
    assert "warning_count" in style_linking_ribbi
    assert "issues" in style_linking_ribbi


def test_audit_style_linking_ribbi_no_blockers(roboto: TtfFont) -> None:
    """Verify style-linking/ribbi audit never produces blockers."""
    result = FontQaReporter.audit_style_linking_ribbi(roboto)

    assert result["blocker_count"] == 0

    for issue in result["issues"]:
        assert issue["severity"] != "blocker"


def test_audit_style_linking_ribbi_issue_format(roboto: TtfFont) -> None:
    """Verify issue format matches expected structure."""
    result = FontQaReporter.audit_style_linking_ribbi(roboto)

    for issue in result["issues"]:
        assert isinstance(issue, dict)
        assert "code" in issue
        assert "severity" in issue
        assert "message" in issue
        assert "remediation" in issue

        remediation = issue.get("remediation", {})
        assert "recommendation" in remediation
        assert "reason" in remediation
        assert "next_action" in remediation


def test_audit_style_linking_ribbi_with_issue_warning_format(roboto: TtfFont) -> None:
    """Verify warning format includes expected fields."""
    result = FontQaReporter.audit_style_linking_ribbi(roboto)

    if len(result["issues"]) > 0:
        issue = result["issues"][0]
        assert issue["severity"] == "warning"
        assert "style-linking-mismatch" == issue["code"] or "ribbi-consistency" == issue["code"]
