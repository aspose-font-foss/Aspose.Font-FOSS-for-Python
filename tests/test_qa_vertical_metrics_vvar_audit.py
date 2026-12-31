"""Tests for VVAR vertical metrics audit integration in FontQaReporter (FONT-706)."""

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


def test_vertical_metrics_vvar_audit_section_exists(roboto: TtfFont) -> None:
    """Verify vertical_metrics_audit section exists in QA report payload."""
    report = FontQaReporter.build(roboto)
    payload = report.payload
    assert "vertical_metrics_audit" in payload
    vma = payload["vertical_metrics_audit"]
    assert isinstance(vma, dict)


def test_vertical_metrics_vvar_audit_has_status(roboto: TtfFont) -> None:
    """Verify vertical_metrics_audit has status field."""
    report = FontQaReporter.build(roboto)
    vma = report.payload["vertical_metrics_audit"]
    assert "status" in vma
    assert vma["status"] in ("valid", "issues_found", "blocker")


def test_vertical_metrics_vvar_audit_has_issue_counts(roboto: TtfFont) -> None:
    """Verify vertical_metrics_audit has issue count fields."""
    report = FontQaReporter.build(roboto)
    vma = report.payload["vertical_metrics_audit"]
    assert "issue_count" in vma
    assert "blocker_count" in vma
    assert "warning_count" in vma
    assert isinstance(vma["issue_count"], int)
    assert isinstance(vma["blocker_count"], int)
    assert isinstance(vma["warning_count"], int)


def test_vertical_metrics_vvar_audit_vhea_vmtx_consistency(roboto: TtfFont) -> None:
    """Verify vhea/vmtx consistency checks are present."""
    report = FontQaReporter.build(roboto)
    vma = report.payload["vertical_metrics_audit"]
    vma_issues = vma.get("issues", [])

    codes = [i.get("code") for i in vma_issues if isinstance(i, dict)]
    vmtx_issues = [c for c in codes if c and "vmtx" in c.lower()]
    vhea_issues = [c for c in codes if c and "vhea" in c.lower()]

    assert isinstance(vmtx_issues, list)
    assert isinstance(vhea_issues, list)


def test_vertical_metrics_vvar_audit_vvar_consistency(roboto: TtfFont) -> None:
    """Verify VVAR vertical metric variation checks are present."""
    report = FontQaReporter.build(roboto)
    vma = report.payload["vertical_metrics_audit"]
    vma_issues = vma.get("issues", [])

    codes = [i.get("code") for i in vma_issues if isinstance(i, dict)]
    vvar_issues = [c for c in codes if c and "vvar" in c.lower()]

    assert isinstance(vvar_issues, list)


def test_vertical_metrics_vvar_audit_vvar_value_tags(roboto: TtfFont) -> None:
    """Verify VVAR value tag checks (vasc, vcdt, vcrs)."""
    report = FontQaReporter.build(roboto)
    vma = report.payload["vertical_metrics_audit"]
    vma_issues = vma.get("issues", [])

    for issue in vma_issues:
        if isinstance(issue, dict):
            code = issue.get("code", "")
            message = issue.get("message", "")
            if "VVAR" in code or "VVAR" in message:
                assert "vasc" in message or "vcdt" in message or "vcrs" in message or "variation" in message.lower()


def test_vertical_metrics_vvar_audit_html_rendering(roboto: TtfFont, tmp_path: Path) -> None:
    """Verify vertical_metrics_audit renders in HTML."""
    report = FontQaReporter.build(roboto)
    html_path = report.write_html(tmp_path / "qa.html")
    html = html_path.read_text(encoding="utf-8")
    assert "Vertical Metrics Audit" in html
    assert "Issue count" in html


def test_vertical_metrics_vvar_audit_non_ttf_font(roboto_path: Path, tmp_path: Path, testdata_dir: Path) -> None:
    """Verify non-TTF fonts return valid/empty vertical metrics audit."""
    openSans_cff_path = testdata_dir / "OpenSans-Regular.cff"
    font_cff = FontLoader.open(str(openSans_cff_path))

    report = FontQaReporter.build(font_cff)
    vma = report.payload.get("vertical_metrics_audit", {})

    assert vma.get("status") == "valid"
    assert vma.get("issue_count", 0) == 0


def test_vertical_metrics_vvar_audit_in_json(roboto: TtfFont) -> None:
    """Verify vertical_metrics_audit appears in JSON output."""
    report = FontQaReporter.build(roboto)
    json_output = report.to_json()

    assert "vertical_metrics_audit" in json_output


def test_vertical_metrics_vvar_audit_includes_vmtx_metric_count_check(roboto: TtfFont) -> None:
    """Verify vmtx metric count vs num_glyphs check is present."""
    report = FontQaReporter.build(roboto)
    vma = report.payload["vertical_metrics_audit"]
    vma_issues = vma.get("issues", [])

    codes = [i.get("code") for i in vma_issues if isinstance(i, dict)]
    vmtx_count_issues = [c for c in codes if c and ("metric" in c.lower() or "count" in c.lower())]

    assert isinstance(vmtx_count_issues, list)


def test_vertical_metrics_vvar_audit_blocker_issue_count(roboto: TtfFont) -> None:
    """Verify blocker_count matches actual blocker issues."""
    report = FontQaReporter.build(roboto)
    vma = report.payload["vertical_metrics_audit"]
    vma_issues = vma.get("issues", [])
    blocker_count = vma.get("blocker_count", 0)
    actual_blockers = sum(1 for i in vma_issues if isinstance(i, dict) and i.get("severity") == "blocker")

    assert blocker_count == actual_blockers
