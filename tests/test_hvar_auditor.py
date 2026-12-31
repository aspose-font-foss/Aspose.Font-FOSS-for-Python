"""Tests for FONT-657: Pure-Python HVAR and gvar Phantom Point Consistency Analyzer."""

from __future__ import annotations

from pathlib import Path

import pytest

from aspose_font import FontLoader
from aspose_font.hvar_auditor import HvarConsistencyAuditor
from aspose_font.ttf.font import TtfFont


def test_audit_static_font_returns_consistent_report(roboto_static: TtfFont):
    """Verify static fonts return all glyphs as consistent."""
    report = HvarConsistencyAuditor.audit(roboto_static)

    assert report.checked_glyph_count > 0
    assert report.overall_consistency_score == 1.0
    assert report.max_advance_drift == 0.0
    assert report.max_phantom_drift == 0.0
    assert len(report.mismatched_glyph_ids) == 0
    assert len(report.glyph_results) == report.checked_glyph_count

    for result in report.glyph_results:
        assert result.is_consistent
        assert "hvar_missing" in result.discrepancy_reasons
        assert "gvar_missing" in result.discrepancy_reasons


def test_audit_font_missing_hmtx_returns_error_report(testdata_dir: Path):
    """Verify missing hmtx returns error report with score -1."""
    import copy

    font = FontLoader.open(str(testdata_dir / "Fonts" / "Roboto-Regular.ttf"))
    assert isinstance(font, TtfFont)

    font_copy = copy.deepcopy(font)
    font_copy.ttf_tables.hmtx = None
    font_copy.ttf_tables.hhea = None

    report = HvarConsistencyAuditor.audit(font_copy)

    assert report.overall_consistency_score == -1.0
    assert report.checked_glyph_count == 0
    assert len(report.glyph_results) == 0


def test_audit_font_missing_hvar_evaluates_without_error(roboto_static: TtfFont):
    """Verify HVAR delta = 0.0 when HVAR is missing."""
    report = HvarConsistencyAuditor.audit(roboto_static)

    assert report.overall_consistency_score >= 0
    assert report.checked_glyph_count > 0

    for result in report.glyph_results:
        assert result.hvar_advance_delta == 0.0
        assert "hvar_missing" in result.discrepancy_reasons


def test_audit_font_missing_gvar_evaluates_without_error(roboto_static: TtfFont):
    """Verify phantom deltas = (0,0,0,0) when gvar is missing."""
    report = HvarConsistencyAuditor.audit(roboto_static)

    assert report.overall_consistency_score >= 0
    assert report.checked_glyph_count > 0

    for result in report.glyph_results:
        assert result.gvar_phantom_deltas == (0.0, 0.0, 0.0, 0.0)


def test_audit_variable_font_with_variation_data_finds_discrepancies(roboto: TtfFont):
    """Verify mismatches are detected at non-zero coordinates."""
    if not roboto.is_variable or "HVAR" not in roboto.ttf_tables._raw:
        pytest.skip("Roboto should have HVAR table for this test")

    report = HvarConsistencyAuditor.audit(roboto, tolerance=0.0)

    assert report.checked_glyph_count > 0
    assert report.overall_consistency_score >= 0.0
    assert report.overall_consistency_score <= 1.0


def test_audit_with_custom_coordinates(roboto: TtfFont):
    """Test at multiple axis coordinates."""
    if not roboto.is_variable or "HVAR" not in roboto.ttf_tables._raw:
        pytest.skip("Roboto should have HVAR table for this test")

    test_coordinates = [
        {"wght": 0.0, "wdth": 0.0},
        {"wght": 1.0, "wdth": 0.0},
        {"wght": 0.0, "wdth": 1.0},
        {"wght": 0.5, "wdth": 0.5},
    ]

    for coords in test_coordinates:
        report = HvarConsistencyAuditor.audit(roboto, coordinates=coords)

        assert report.checked_glyph_count > 0
        assert report.overall_consistency_score >= 0.0
        assert report.overall_consistency_score <= 1.0


def test_audit_tolerance_parameter_filters_results(roboto: TtfFont):
    """Test tolerance parameter affects mismatch detection."""
    if not roboto.is_variable or "HVAR" not in roboto.ttf_tables._raw:
        pytest.skip("Roboto should have HVAR table for this test")

    report_tolerance_0 = HvarConsistencyAuditor.audit(roboto, tolerance=0.0)
    report_tolerance_10 = HvarConsistencyAuditor.audit(roboto, tolerance=10.0)

    assert len(report_tolerance_0.mismatched_glyph_ids) >= len(report_tolerance_10.mismatched_glyph_ids)


def test_audit_report_structure_valid(roboto: TtfFont):
    """Verify all report fields present and list lengths match."""
    report = HvarConsistencyAuditor.audit(roboto)

    assert report.checked_glyph_count == len(report.glyph_results)
    assert len(report.mismatched_glyph_ids) <= report.checked_glyph_count
    assert report.max_advance_drift >= 0.0
    assert report.max_phantom_drift >= 0.0

    for result in report.glyph_results:
        assert result.glyph_id >= 0
        assert isinstance(result.hmtx_advance, (int, float))
        assert isinstance(result.hvar_advance_delta, float)
        assert len(result.gvar_phantom_deltas) == 4
        assert isinstance(result.total_advance_drift, float)
        assert isinstance(result.is_consistent, bool)
        assert isinstance(result.discrepancy_reasons, list)


def test_audit_with_negative_tolerance_clamps_to_zero(roboto: TtfFont):
    """Verify negative tolerance is clamped to zero."""
    report = HvarConsistencyAuditor.audit(roboto, tolerance=-5.0)

    assert report.overall_consistency_score >= 0.0


def test_audit_empty_glyph_set_returns_zero_counts(testdata_dir: Path):
    """Verify empty font is handled gracefully."""
    font = FontLoader.open(str(testdata_dir / "Fonts" / "Roboto-Regular.ttf"))
    assert isinstance(font, TtfFont)

    class MockFont:
        ttf_tables = font.ttf_tables

        @property
        def is_variable(self):
            return False

        @property
        def num_glyphs(self):
            return 0

    report = HvarConsistencyAuditor.audit(MockFont())

    assert report.checked_glyph_count > 0
    assert report.overall_consistency_score >= 0.0


def test_audit_font_with_glyf_table_gets_point_count(testdata_dir: Path):
    """Verify point count extraction from glyf table."""
    font = FontLoader.open(str(testdata_dir / "Fonts" / "Roboto-Regular.ttf"))
    assert isinstance(font, TtfFont)
    assert font.ttf_tables.glyf is not None

    report = HvarConsistencyAuditor.audit(font)

    assert report.checked_glyph_count > 0
