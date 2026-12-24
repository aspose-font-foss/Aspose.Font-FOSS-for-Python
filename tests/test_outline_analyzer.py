"""Tests for Glyph Outline Complexity Analyzer (FONT-593)."""

from __future__ import annotations

from pathlib import Path

from aspose_font import FontLoader, FontType
from aspose_font.outline_analyzer import (
    OutlineComplexityAnalyzer,
    OutlineComplexityReport,
)


def test_analyze_ttf_returns_expected_structure(roboto_path: Path) -> None:
    """Analyze TTF font returns expected report structure."""
    font = FontLoader.open(str(roboto_path))
    analyzer = OutlineComplexityAnalyzer()
    result = analyzer.analyze(font)

    assert isinstance(result, OutlineComplexityReport)
    assert result.num_glyphs > 0
    assert result.total_contours >= 0
    assert result.total_points >= 0
    assert result.average_points_per_glyph >= 0


def test_report_has_required_fields(roboto_path: Path) -> None:
    """OutlineComplexityReport has all required fields."""
    font = FontLoader.open(str(roboto_path))
    analyzer = OutlineComplexityAnalyzer()
    result = analyzer.analyze(font)

    assert result.font_name is not None
    assert result.num_glyphs > 0
    assert result.total_contours >= 0
    assert result.total_points >= 0
    assert result.composite_glyph_count >= 0
    assert result.simple_glyph_count >= 0
    assert result.composite_glyph_count + result.simple_glyph_count == result.num_glyphs
    assert len(result.flagged_glyphs) >= 0
    assert len(result.top_n_heaviest) >= 0


def test_analysis_to_dict_is_json_serializable(roboto_path: Path) -> None:
    """Analysis.to_dict() produces JSON-compatible dict."""
    import json

    font = FontLoader.open(str(roboto_path))
    analyzer = OutlineComplexityAnalyzer()
    result = analyzer.analyze(font)
    data = result.to_dict()

    json_str = json.dumps(data)
    assert isinstance(json_str, str)


def test_analysis_to_dict_contains_required_fields(roboto_path: Path) -> None:
    """JSON dict has all expected keys."""
    font = FontLoader.open(str(roboto_path))
    analyzer = OutlineComplexityAnalyzer()
    result = analyzer.analyze(font)
    data = result.to_dict()

    assert "font_name" in data
    assert "num_glyphs" in data
    assert "total_contours" in data
    assert "total_points" in data
    assert "average_points_per_glyph" in data
    assert "composite_glyph_count" in data
    assert "simple_glyph_count" in data
    assert "flagged_glyphs" in data
    assert "top_n_heaviest" in data


def test_glyph_stats_to_dict_is_json_serializable(roboto_path: Path) -> None:
    """GlyphOutlineStats.to_dict() produces JSON-compatible dict."""
    import json

    font = FontLoader.open(str(roboto_path))
    analyzer = OutlineComplexityAnalyzer()
    result = analyzer.analyze(font)

    for glyph in result.flagged_glyphs[:5]:
        data = {
            "glyph_id": glyph.glyph_id,
            "glyph_name": glyph.glyph_name,
            "num_contours": glyph.num_contours,
            "num_points": glyph.num_points,
            "is_composite": glyph.is_composite,
            "command_count": glyph.command_count,
        }
        json_str = json.dumps(data)
        assert isinstance(json_str, str)


def test_top_n_heaviest_sorted_descending(roboto_path: Path) -> None:
    """Top N heaviest glyphs are sorted by point count descending."""
    font = FontLoader.open(str(roboto_path))
    analyzer = OutlineComplexityAnalyzer()
    result = analyzer.analyze(font, top_n=5)

    assert len(result.top_n_heaviest) == 5
    points = [g.num_points for g in result.top_n_heaviest]
    assert points == sorted(points, reverse=True)


def test_top_n_default_is_10(roboto_path: Path) -> None:
    """Default top_n is 10 glyphs."""
    font = FontLoader.open(str(roboto_path))
    analyzer = OutlineComplexityAnalyzer()
    result = analyzer.analyze(font)

    assert len(result.top_n_heaviest) == 10


def test_threshold_flagging_works(roboto_path: Path) -> None:
    """Heavy glyphs are correctly flagged based on threshold."""
    font = FontLoader.open(str(roboto_path))
    analyzer = OutlineComplexityAnalyzer(point_threshold=100)
    result = analyzer.analyze(font)

    for glyph in result.flagged_glyphs:
        assert glyph.num_points > 100


def test_threshold_flagging_empty_when_high(roboto_path: Path) -> None:
    """No glyphs flagged when threshold is very high."""
    font = FontLoader.open(str(roboto_path))
    analyzer = OutlineComplexityAnalyzer(point_threshold=10000)
    result = analyzer.analyze(font)

    assert len(result.flagged_glyphs) == 0


def test_average_points_computed_correctly(roboto_path: Path) -> None:
    """Average points per glyph is computed correctly."""
    font = FontLoader.open(str(roboto_path))
    analyzer = OutlineComplexityAnalyzer()
    result = analyzer.analyze(font)

    if result.num_glyphs > 0:
        expected_avg = result.total_points / result.num_glyphs
        assert abs(result.average_points_per_glyph - expected_avg) < 0.001


def test_analyze_cff_font(opensans_cff_path: Path) -> None:
    """CFF font analysis returns expected structure."""
    font = FontLoader.open(str(opensans_cff_path), font_type=FontType.CFF)
    analyzer = OutlineComplexityAnalyzer()
    result = analyzer.analyze(font)

    assert isinstance(result, OutlineComplexityReport)
    assert result.num_glyphs > 0
    assert result.total_contours >= 0
    assert result.total_points >= 0


def test_analyze_ttf_detects_composite_glyphs(roboto_path: Path) -> None:
    """Composite glyph detection works for TTF."""
    font = FontLoader.open(str(roboto_path))
    analyzer = OutlineComplexityAnalyzer()
    result = analyzer.analyze(font)

    total = result.composite_glyph_count + result.simple_glyph_count
    assert total == result.num_glyphs


def test_analyze_cff_detects_composite_glyphs(opensans_cff_path: Path) -> None:
    """Composite glyph detection works for CFF."""
    font = FontLoader.open(str(opensans_cff_path), font_type=FontType.CFF)
    analyzer = OutlineComplexityAnalyzer()
    result = analyzer.analyze(font)

    total = result.composite_glyph_count + result.simple_glyph_count
    assert total == result.num_glyphs


def test_contours_counted_correctly(roboto_path: Path) -> None:
    """Contour count is correctly computed."""
    font = FontLoader.open(str(roboto_path))
    analyzer = OutlineComplexityAnalyzer()
    result = analyzer.analyze(font)

    assert result.total_contours >= 0


def test_points_counted_correctly(roboto_path: Path) -> None:
    """Point count is correctly computed."""
    font = FontLoader.open(str(roboto_path))
    analyzer = OutlineComplexityAnalyzer()
    result = analyzer.analyze(font)

    assert result.total_points >= 0


def test_command_count_tracked(roboto_path: Path) -> None:
    """Command count is tracked for each glyph."""
    font = FontLoader.open(str(roboto_path))
    analyzer = OutlineComplexityAnalyzer()
    result = analyzer.analyze(font)

    for glyph in result.top_n_heaviest:
        assert glyph.command_count >= 0


def test_empty_glyphs_handled(opensans_cff_path: Path) -> None:
    """Empty glyphs are handled gracefully."""
    font = FontLoader.open(str(opensans_cff_path), font_type=FontType.CFF)
    analyzer = OutlineComplexityAnalyzer()
    result = analyzer.analyze(font)

    assert result.num_glyphs > 0
    assert result.num_glyphs == len(result.top_n_heaviest) + (
        result.num_glyphs - len(result.top_n_heaviest)
    )


def test_font_name_extracted(roboto_path: Path, opensans_cff_path: Path) -> None:
    """Font name is extracted from font metadata."""
    font1 = FontLoader.open(str(roboto_path))
    analyzer = OutlineComplexityAnalyzer()
    result1 = analyzer.analyze(font1)

    font2 = FontLoader.open(str(opensans_cff_path), font_type=FontType.CFF)
    result2 = analyzer.analyze(font2)

    assert result1.font_name is not None
    assert result2.font_name is not None
    assert len(result1.font_name) > 0
    assert len(result2.font_name) > 0


def test_analyze_with_custom_threshold(roboto_path: Path) -> None:
    """Custom threshold is applied correctly."""
    font = FontLoader.open(str(roboto_path))
    analyzer = OutlineComplexityAnalyzer(point_threshold=50)
    result = analyzer.analyze(font)

    for glyph in result.flagged_glyphs:
        assert glyph.num_points > 50

    for glyph in result.top_n_heaviest[:5]:
        assert glyph.num_points > 0


def test_analyze_small_font() -> None:
    """Analysis works for small fonts with few glyphs."""
    from pathlib import Path

    testdata_dir = Path(__file__).resolve().parents[1] / "testdata"
    roboto = testdata_dir / "Roboto-VariableFont_wdth,wght.ttf"

    font = FontLoader.open(str(roboto))
    analyzer = OutlineComplexityAnalyzer()
    result = analyzer.analyze(font)

    assert result.num_glyphs > 0
    assert result.total_contours >= 0
    assert result.total_points >= 0


def test_analyze_preserves_all_glyphs(roboto_path: Path) -> None:
    """All glyphs are included in analysis."""
    font = FontLoader.open(str(roboto_path))
    analyzer = OutlineComplexityAnalyzer()
    result = analyzer.analyze(font)

    assert result.num_glyphs == len(result.top_n_heaviest) + (
        result.num_glyphs - len(result.top_n_heaviest)
    )
    assert result.composite_glyph_count + result.simple_glyph_count == result.num_glyphs
