"""Tests for Unicode script and language support analyzer (FONT-578)."""

from __future__ import annotations

from aspose_font.script_coverage import (
    ScriptCoverage,
    analyze_script_coverage,
)


def test_script_coverage_latin_baseline(roboto) -> None:
    """Latin coverage must be at least 75% for Roboto fixture."""
    results = analyze_script_coverage(roboto)
    latin = next((r for r in results if r.script_family == "latin"), None)
    assert latin is not None
    assert latin.percentage >= 75.0


def test_script_coverage_structure(roboto) -> None:
    """Verify ScriptCoverage dataclass structure."""
    results = analyze_script_coverage(roboto)
    assert len(results) > 0
    for coverage in results:
        assert isinstance(coverage, ScriptCoverage)
        assert isinstance(coverage.script_family, str)
        assert isinstance(coverage.script_label, str)
        assert isinstance(coverage.codepoints_total, int)
        assert coverage.codepoints_total > 0
        assert isinstance(coverage.codepoints_present, int)
        assert coverage.codepoints_present >= 0
        assert coverage.codepoints_present <= coverage.codepoints_total
        assert isinstance(coverage.percentage, float)
        assert 0.0 <= coverage.percentage <= 100.0
        assert isinstance(coverage.missing_codepoints, tuple)


def test_script_coverage_counts_consistency(roboto) -> None:
    """Verify codepoints_present + missing = codepoints_total."""
    results = analyze_script_coverage(roboto)
    for coverage in results:
        expected_total = coverage.codepoints_present + len(coverage.missing_codepoints)
        assert coverage.codepoints_total == expected_total


def test_script_coverage_percentage_calculation(roboto) -> None:
    """Verify percentage is correctly calculated."""
    results = analyze_script_coverage(roboto)
    for coverage in results:
        if coverage.codepoints_total > 0:
            expected_pct = (coverage.codepoints_present / coverage.codepoints_total) * 100
            assert abs(coverage.percentage - expected_pct) < 0.001


def test_script_coverage_missing_codepoints_identified(roboto) -> None:
    """Verify missing codepoints are correctly identified."""
    results = analyze_script_coverage(roboto)
    for coverage in results:
        for missing_cp in coverage.missing_codepoints:
            assert missing_cp >= 0
            assert missing_cp <= 0x10FFFF


def test_script_coverage_multiple_scripts_present(roboto) -> None:
    """Verify coverage exists for multiple script families."""
    results = analyze_script_coverage(roboto)
    script_families = [r.script_family for r in results]
    assert "latin" in script_families
    assert "latin-ext" in script_families


def test_script_coverage_to_dict(roboto) -> None:
    """Verify to_dict() produces correct structure."""
    results = analyze_script_coverage(roboto)
    for coverage in results:
        dict_repr = coverage.to_dict()
        assert dict_repr["script_family"] == coverage.script_family
        assert dict_repr["script_label"] == coverage.script_label
        assert dict_repr["codepoints_total"] == coverage.codepoints_total
        assert dict_repr["codepoints_present"] == coverage.codepoints_present
        assert dict_repr["percentage"] == coverage.percentage
        assert dict_repr["missing_codepoints"] == list(coverage.missing_codepoints)


def test_script_coverage_latin_ext_present(roboto) -> None:
    """Verify Latin Extended coverage exists."""
    results = analyze_script_coverage(roboto)
    latin_ext = next((r for r in results if r.script_family == "latin-ext"), None)
    assert latin_ext is not None
    assert latin_ext.codepoints_total > 0


def test_script_coverage_cyrillic_present(roboto) -> None:
    """Verify Cyrillic coverage exists."""
    results = analyze_script_coverage(roboto)
    cyrillic = next((r for r in results if r.script_family == "cyrillic"), None)
    assert cyrillic is not None
    assert cyrillic.codepoints_total > 0


def test_script_coverage_greek_present(roboto) -> None:
    """Verify Greek coverage exists."""
    results = analyze_script_coverage(roboto)
    greek = next((r for r in results if r.script_family == "greek"), None)
    assert greek is not None
    assert greek.codepoints_total > 0
