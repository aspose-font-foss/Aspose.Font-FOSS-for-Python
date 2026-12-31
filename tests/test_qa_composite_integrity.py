"""Tests for composite_integrity audit in FontQaReporter (FONT-700)."""

from __future__ import annotations

import json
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


def test_audit_composite_integrity_returns_structure(roboto: TtfFont) -> None:
    """Verify audit_composite_integrity returns proper structure."""
    result = FontQaReporter.audit_composite_integrity(roboto)

    assert isinstance(result, dict)
    assert "status" in result
    assert "issue_count" in result
    assert "blocker_count" in result
    assert "warning_count" in result
    assert "issues" in result
    assert "recursion_issues" in result
    assert "bounds_issues" in result
    assert "clean" in result

    assert isinstance(result["status"], str)
    assert isinstance(result["issue_count"], int)
    assert isinstance(result["blocker_count"], int)
    assert isinstance(result["warning_count"], int)
    assert isinstance(result["issues"], list)
    assert isinstance(result["recursion_issues"], list)
    assert isinstance(result["bounds_issues"], list)
    assert isinstance(result["clean"], bool)


def test_audit_composite_integrity_clean_font(roboto: TtfFont) -> None:
    """Verify clean font (Roboto) produces empty issue lists."""
    result = FontQaReporter.audit_composite_integrity(roboto)

    assert result["status"] == "valid"
    assert result["clean"] is True
    assert result["issue_count"] == 0
    assert result["blocker_count"] == 0
    assert len(result["recursion_issues"]) == 0
    assert len(result["bounds_issues"]) == 0
    assert len(result["issues"]) == 0


def test_audit_composite_integrity_in_qa_report(roboto: TtfFont) -> None:
    """Verify composite_integrity is included in FontQaReporter.build() output."""
    report = FontQaReporter.build(roboto, presets=("latin",), text="QA")
    payload = report.to_dict()

    assert "composite_integrity" in payload
    composite_integrity = payload["composite_integrity"]

    assert isinstance(composite_integrity, dict)
    assert "status" in composite_integrity
    assert "recursion_issues" in composite_integrity
    assert "bounds_issues" in composite_integrity


def test_audit_composite_integrity_non_ttf_returns_empty() -> None:
    """Verify non-TTF fonts return valid/empty composite_integrity."""
    from aspose_font import FontLoader

    opensans_cff_path = Path(__file__).resolve().parents[1] / "testdata" / "OpenSans-Regular.cff"
    font = FontLoader.open(str(opensans_cff_path))

    result = FontQaReporter.audit_composite_integrity(font)

    assert result["status"] == "valid"
    assert result["clean"] is True
    assert result["recursion_issues"] == []
    assert result["bounds_issues"] == []


def test_audit_composite_integrity_issue_format(roboto: TtfFont) -> None:
    """Verify issue dicts have correct structure."""
    result = FontQaReporter.audit_composite_integrity(roboto)

    for issue in result["issues"]:
        assert isinstance(issue, dict)
        assert "code" in issue
        assert "severity" in issue
        assert "message" in issue
        assert "remediation" in issue
        remediation = issue["remediation"]
        assert "recommendation" in remediation
        assert "reason" in remediation
        assert "next_action" in remediation


def test_audit_composite_integrity_in_qa_package(roboto: TtfFont, tmp_path: Path) -> None:
    """Verify composite_integrity is included in FontQaReporter.build_package() output."""
    package = FontQaReporter.build_package(
        roboto,
        tmp_path / "qa-composite-test",
        presets=("latin",),
    )

    payload = json.loads(package.json_path.read_text(encoding="utf-8"))
    assert "composite_integrity" in payload
    composite_integrity = payload["composite_integrity"]
    assert isinstance(composite_integrity, dict)
    assert "status" in composite_integrity
    assert "recursion_issues" in composite_integrity
    assert "bounds_issues" in composite_integrity
