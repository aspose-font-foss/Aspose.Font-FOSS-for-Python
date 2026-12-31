"""Unit tests for VerticalMetricsAuditor."""

from __future__ import annotations

from aspose_font._font_base import FontType
from aspose_font.ttf.tables import (
    MaxpTable,
    TtfTableSet,
    VheaTable,
    VMetric,
    VmtxTable,
    VvarTable,
)
from aspose_font.v_metrics_auditor import VerticalMetricsAuditor


def test_audit_v_metrics_clean_font_returns_empty() -> None:
    """Test that clean vertical metrics return empty issues."""
    tables = TtfTableSet()
    tables.head = None
    tables.maxp = MaxpTable(version=0x00005000, num_glyphs=4)
    tables.vhea = VheaTable(
        major_version=1,
        minor_version=0,
        ascender=800,
        descender=-200,
        line_gap=0,
        advance_height_max=1000,
        min_top_side_bearing=10,
        min_bottom_side_bearing=10,
        y_max_extent=900,
        caret_slope_rise=1,
        caret_slope_run=0,
        caret_offset=0,
        metric_data_format=0,
        number_of_vmetrics=4,
    )
    tables.vmtx = VmtxTable(
        metrics=[
            VMetric(advance_height=1000, top_side_bearing=10),
            VMetric(advance_height=900, top_side_bearing=10),
            VMetric(advance_height=800, top_side_bearing=10),
            VMetric(advance_height=700, top_side_bearing=10),
        ]
    )
    tables.vvar = None

    class MockFont:
        font_type = FontType.TTF
        ttf_tables = tables

    font = MockFont()
    auditor = VerticalMetricsAuditor(font)
    issues = auditor.audit()

    assert issues == []


def test_audit_v_metrics_count_mismatch() -> None:
    """Test detection of number_of_vmetrics vs vmtx metric count mismatch."""
    tables = TtfTableSet()
    tables.head = None
    tables.maxp = MaxpTable(version=0x00005000, num_glyphs=4)
    tables.vhea = VheaTable(
        major_version=1,
        minor_version=0,
        ascender=800,
        descender=-200,
        line_gap=0,
        advance_height_max=1000,
        min_top_side_bearing=10,
        min_bottom_side_bearing=10,
        y_max_extent=900,
        caret_slope_rise=1,
        caret_slope_run=0,
        caret_offset=0,
        metric_data_format=0,
        number_of_vmetrics=2,
    )
    tables.vmtx = VmtxTable(
        metrics=[
            VMetric(advance_height=1000, top_side_bearing=10),
            VMetric(advance_height=900, top_side_bearing=10),
        ]
    )
    tables.vvar = None

    class MockFont:
        font_type = FontType.TTF
        ttf_tables = tables

    font = MockFont()
    auditor = VerticalMetricsAuditor(font)
    issues = auditor.audit()

    assert len(issues) >= 1
    assert "does not match" in " ".join(issues)
    assert ("vhea.number_of_vmetrics" in " ".join(issues) or
            "num_glyphs" in " ".join(issues))


def test_audit_v_metrics_advance_height_violation() -> None:
    """Test detection of advance_height_max violation."""
    tables = TtfTableSet()
    tables.head = None
    tables.maxp = MaxpTable(version=0x00005000, num_glyphs=4)
    tables.vhea = VheaTable(
        major_version=1,
        minor_version=0,
        ascender=800,
        descender=-200,
        line_gap=0,
        advance_height_max=800,
        min_top_side_bearing=10,
        min_bottom_side_bearing=10,
        y_max_extent=900,
        caret_slope_rise=1,
        caret_slope_run=0,
        caret_offset=0,
        metric_data_format=0,
        number_of_vmetrics=4,
    )
    tables.vmtx = VmtxTable(
        metrics=[
            VMetric(advance_height=1000, top_side_bearing=10),
            VMetric(advance_height=900, top_side_bearing=10),
            VMetric(advance_height=800, top_side_bearing=10),
            VMetric(advance_height=700, top_side_bearing=10),
        ]
    )
    tables.vvar = None

    class MockFont:
        font_type = FontType.TTF
        ttf_tables = tables

    font = MockFont()
    auditor = VerticalMetricsAuditor(font)
    issues = auditor.audit()

    assert len(issues) == 1
    assert "advance_height_max" in issues[0]
    assert "is less than maximum" in issues[0]


def test_audit_v_metrics_missing_vvar_graceful() -> None:
    """Test graceful handling when VVAR table is missing."""
    tables = TtfTableSet()
    tables.head = None
    tables.maxp = MaxpTable(version=0x00005000, num_glyphs=4)
    tables.vhea = VheaTable(
        major_version=1,
        minor_version=0,
        ascender=800,
        descender=-200,
        line_gap=0,
        advance_height_max=1000,
        min_top_side_bearing=10,
        min_bottom_side_bearing=10,
        y_max_extent=900,
        caret_slope_rise=1,
        caret_slope_run=0,
        caret_offset=0,
        metric_data_format=0,
        number_of_vmetrics=4,
    )
    tables.vmtx = VmtxTable(
        metrics=[
            VMetric(advance_height=1000, top_side_bearing=10),
            VMetric(advance_height=900, top_side_bearing=10),
            VMetric(advance_height=800, top_side_bearing=10),
            VMetric(advance_height=700, top_side_bearing=10),
        ]
    )
    tables.vvar = None

    class MockFont:
        font_type = FontType.TTF
        ttf_tables = tables

    font = MockFont()
    auditor = VerticalMetricsAuditor(font)
    issues = auditor.audit()

    assert issues == []


def test_audit_v_metrics_synthentic_font_with_mismatch() -> None:
    """Test auditor detects deliberate vhea/vmtx mismatch in synthetic font."""
    tables = TtfTableSet()
    tables.head = None
    tables.maxp = MaxpTable(version=0x00005000, num_glyphs=10)
    tables.vhea = VheaTable(
        major_version=1,
        minor_version=0,
        ascender=800,
        descender=-200,
        line_gap=0,
        advance_height_max=500,
        min_top_side_bearing=10,
        min_bottom_side_bearing=10,
        y_max_extent=900,
        caret_slope_rise=1,
        caret_slope_run=0,
        caret_offset=0,
        metric_data_format=0,
        number_of_vmetrics=3,
    )
    tables.vmtx = VmtxTable(
        metrics=[
            VMetric(advance_height=1000, top_side_bearing=10),
            VMetric(advance_height=900, top_side_bearing=10),
        ]
    )
    tables.vvar = VvarTable(
        value_records=[
            type("VvarValueRecord", (), {
                "axis_tag": "wght",
                "value_tag": "vasc",
                "delta_set_index": 0,
            })()
        ]
    )

    class MockFont:
        font_type = FontType.TTF
        ttf_tables = tables

    font = MockFont()
    auditor = VerticalMetricsAuditor(font)
    issues = auditor.audit()

    assert len(issues) >= 1
    issue_text = " ".join(issues)
    assert "does not match" in issue_text or "is less than" in issue_text


def test_audit_v_metrics_no_tables() -> None:
    """Test graceful handling when vhea/vmtx tables are None."""
    tables = TtfTableSet()
    tables.head = None
    tables.maxp = MaxpTable(version=0x00005000, num_glyphs=4)
    tables.vhea = None
    tables.vmtx = None
    tables.vvar = None

    class MockFont:
        font_type = FontType.TTF
        ttf_tables = tables

    font = MockFont()
    auditor = VerticalMetricsAuditor(font)
    issues = auditor.audit()

    assert issues == []


def test_audit_v_metrics_non_ttf_font() -> None:
    """Test auditor returns empty for non-TTF fonts."""

    class MockCffFont:
        font_type = FontType.CFF
        ttf_tables = None

    font = MockCffFont()
    auditor = VerticalMetricsAuditor(font)
    issues = auditor.audit()

    assert issues == []


def test_audit_v_metrics_vvar_warnings() -> None:
    """Test VVAR introduces warnings when it has vertical metric variations."""
    tables = TtfTableSet()
    tables.head = None
    tables.maxp = MaxpTable(version=0x00005000, num_glyphs=4)
    tables.vhea = VheaTable(
        major_version=1,
        minor_version=0,
        ascender=800,
        descender=-200,
        line_gap=0,
        advance_height_max=1000,
        min_top_side_bearing=10,
        min_bottom_side_bearing=10,
        y_max_extent=900,
        caret_slope_rise=1,
        caret_slope_run=0,
        caret_offset=0,
        metric_data_format=0,
        number_of_vmetrics=4,
    )
    tables.vmtx = VmtxTable(
        metrics=[
            VMetric(advance_height=1000, top_side_bearing=10),
            VMetric(advance_height=900, top_side_bearing=10),
            VMetric(advance_height=800, top_side_bearing=10),
            VMetric(advance_height=700, top_side_bearing=10),
        ]
    )
    tables.vvar = VvarTable(
        value_records=[
            type("VvarValueRecord", (), {
                "axis_tag": "wght",
                "value_tag": "vasc",
                "delta_set_index": 1,
            })()
        ]
    )

    class MockFont:
        font_type = FontType.TTF
        ttf_tables = tables

    font = MockFont()
    auditor = VerticalMetricsAuditor(font)
    issues = auditor.audit()

    assert len(issues) >= 1
    assert "VVAR" in " ".join(issues)
