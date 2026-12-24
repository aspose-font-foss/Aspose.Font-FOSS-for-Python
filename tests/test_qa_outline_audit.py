"""Tests for outline complexity audit in FontQaReporter (FONT-595)."""

from pathlib import Path

import pytest

from aspose_font import FontLoader, TtfFont
from aspose_font.outline_analyzer import OutlineComplexityAnalyzer
from aspose_font.qa import FontQaReporter


@pytest.fixture
def roboto_path(testdata_dir: Path) -> Path:
    return testdata_dir / "Roboto-VariableFont_wdth,wght.ttf"


@pytest.fixture
def roboto(roboto_path: Path) -> TtfFont:
    font = FontLoader.open(str(roboto_path))
    assert isinstance(font, TtfFont)
    return font


def test_audit_outline_complexity_returns_metrics(roboto: TtfFont) -> None:
    """Verify audit_outline_complexity returns proper metrics structure."""
    result = FontQaReporter.audit_outline_complexity(roboto)

    assert isinstance(result, dict)
    assert "status" in result
    assert "issue_count" in result
    assert "blocker_count" in result
    assert "warning_count" in result
    assert "issues" in result
    assert "metrics" in result

    assert isinstance(result["status"], str)
    assert isinstance(result["issue_count"], int)
    assert isinstance(result["blocker_count"], int)
    assert isinstance(result["warning_count"], int)
    assert isinstance(result["issues"], list)
    assert isinstance(result["metrics"], dict)

    metrics = result["metrics"]
    assert "font_name" in metrics
    assert "num_glyphs" in metrics
    assert "total_contours" in metrics
    assert "total_points" in metrics
    assert "average_points_per_glyph" in metrics
    assert "composite_glyph_count" in metrics
    assert "simple_glyph_count" in metrics
    assert "flagged_glyphs" in metrics
    assert "top_n_heaviest" in metrics


def test_audit_outline_complexity_flags_heavy_glyphs(roboto: TtfFont) -> None:
    """Verify heavy glyph detection with custom threshold."""
    result = FontQaReporter.audit_outline_complexity(roboto, point_threshold=100)

    assert isinstance(result, dict)
    assert "status" in result
    assert "issues" in result

    metrics = result["metrics"]
    flagged = metrics.get("flagged_glyphs", [])

    if len(flagged) > 0:
        assert result["status"] == "heavy_glyphs_found"
        assert result["issue_count"] > 0
        assert result["warning_count"] > 0
        assert result["blocker_count"] == 0

        assert len(result["issues"]) == result["warning_count"]

        for issue in result["issues"]:
            assert isinstance(issue, dict)
            assert issue["code"] == "heavy-glyph-outline"
            assert issue["severity"] == "warning"
            assert "Glyph" in issue["message"]
            assert "points" in issue["message"]
            assert "threshold" in issue["message"]
            remediation = issue.get("remediation", {})
            assert "recommendation" in remediation
            assert "reason" in remediation
            assert "next_action" in remediation
    else:
        assert result["status"] == "valid"
        assert result["issue_count"] == 0


def test_audit_outline_complexity_in_qa_report(roboto: TtfFont) -> None:
    """Verify outline_complexity is included in FontQaReporter.build() output."""
    report = FontQaReporter.build(roboto, presets=("latin",), text="QA")
    payload = report.to_dict()

    assert "outline_complexity" in payload
    outline_complexity = payload["outline_complexity"]

    assert isinstance(outline_complexity, dict)
    assert "status" in outline_complexity
    assert "issue_count" in outline_complexity
    assert "blocker_count" in outline_complexity
    assert "warning_count" in outline_complexity
    assert "issues" in outline_complexity
    assert "metrics" in outline_complexity

    metrics = outline_complexity["metrics"]
    assert "font_name" in metrics
    assert "num_glyphs" in metrics


def test_audit_outline_complexity_custom_threshold(roboto: TtfFont) -> None:
    """Verify custom threshold works correctly."""
    threshold_low = 50
    threshold_high = 1000

    result_low = FontQaReporter.audit_outline_complexity(roboto, point_threshold=threshold_low)
    result_high = FontQaReporter.audit_outline_complexity(roboto, point_threshold=threshold_high)

    metrics_low = result_low["metrics"]
    metrics_high = result_high["metrics"]

    flagged_low = metrics_low["flagged_glyphs"]
    flagged_high = metrics_high["flagged_glyphs"]

    assert len(flagged_low) >= len(flagged_high)

    for glyph in flagged_low:
        assert glyph["num_points"] > threshold_low

    for glyph in flagged_high:
        assert glyph["num_points"] > threshold_high


def test_audit_outline_complexity_with_analyzer_directly(roboto: TtfFont) -> None:
    """Verify audit_outline_complexity and OutlineComplexityAnalyzer produce matching results."""
    threshold = 200

    analyzer = OutlineComplexityAnalyzer(point_threshold=threshold)
    report = analyzer.analyze(roboto)

    result = FontQaReporter.audit_outline_complexity(roboto, point_threshold=threshold)

    assert result["metrics"]["font_name"] == report.font_name
    assert result["metrics"]["num_glyphs"] == report.num_glyphs
    assert result["metrics"]["total_points"] == report.total_points
    assert result["metrics"]["average_points_per_glyph"] == report.average_points_per_glyph

    assert len(result["metrics"]["flagged_glyphs"]) == len(report.flagged_glyphs)
    assert len(result["metrics"]["top_n_heaviest"]) == len(report.top_n_heaviest)

    assert result["issue_count"] == len(report.flagged_glyphs)
    assert result["warning_count"] == len(report.flagged_glyphs)


def test_audit_outline_complexity_default_threshold(roboto: TtfFont) -> None:
    """Verify default threshold of 500 is used when not specified."""
    result_default = FontQaReporter.audit_outline_complexity(roboto)
    result_explicit = FontQaReporter.audit_outline_complexity(roboto, point_threshold=500)

    assert result_default["metrics"]["flagged_glyphs"] == result_explicit["metrics"]["flagged_glyphs"]
    assert result_default["issue_count"] == result_explicit["issue_count"]


def test_audit_outline_complexity_no_blockers(roboto: TtfFont) -> None:
    """Verify outline complexity audit never produces blockers."""
    result = FontQaReporter.audit_outline_complexity(roboto)

    assert result["blocker_count"] == 0

    for issue in result["issues"]:
        assert issue["severity"] != "blocker"
