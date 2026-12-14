"""Tests for hmtx and hhea auditor engine (FONT-615)."""

from __future__ import annotations

from aspose_font._font_base import Font
from aspose_font.hmtx_auditor import audit_hmtx_hhea


def test_audit_hmtx_hhea_clean_font_returns_empty() -> None:
    from aspose_font.ttf.font import TtfFont
    from aspose_font.ttf.tables import TtfTableSet
    from aspose_font.ttf.tables.hhea import HheaTable
    from aspose_font.ttf.tables.hmtx import HMetric, HmtxTable
    from aspose_font.ttf.tables.maxp import MaxpTable

    maxp = MaxpTable(version=0x00010000, num_glyphs=3)
    hmtx_table = HmtxTable(metrics=[HMetric(advance_width=500, lsb=50)] * 3)
    hhea_table = HheaTable(
        major_version=1,
        minor_version=0,
        ascender=800,
        descender=-200,
        line_gap=0,
        advance_width_max=500,
        min_lsb=50,
        min_rsb=50,
        x_max_extent=450,
        caret_slope_rise=1,
        caret_slope_run=0,
        caret_offset=0,
        metric_data_format=0,
        number_of_hmetrics=3,
    )

    tables = TtfTableSet(maxp=maxp, hmtx=hmtx_table, hhea=hhea_table)
    font = TtfFont(sfnt_data=b"", tables=tables, sfnt_version=0x00010000)

    issues = audit_hmtx_hhea(font)
    assert issues == []


def test_audit_hmtx_hhea_count_mismatch(roboto: Font) -> None:
    import copy
    modified = copy.deepcopy(roboto)
    if hasattr(modified, "ttf_tables"):
        modified.ttf_tables._raw = dict(modified.ttf_tables._raw)
        from aspose_font.ttf.tables.hmtx import HMetric, HmtxTable

        metrics = [HMetric(advance_width=500, lsb=10)] * (roboto.num_glyphs - 1)
        hmtxTable = HmtxTable(metrics=metrics)
        hmtx_bytes = hmtxTable.to_bytes(number_of_hmetrics=len(metrics))
        modified.ttf_tables._raw["hmtx"] = hmtx_bytes
        modified.ttf_tables.hmtx = hmtxTable

    issues = audit_hmtx_hhea(modified)

    assert len(issues) == 1
    assert issues[0].severity == "error"
    assert issues[0].table == "hmtx"
    assert issues[0].field == "metric_count"


def test_audit_hmtx_hhea_bounds_violation(roboto: Font) -> None:
    import copy
    modified = copy.deepcopy(roboto)
    if hasattr(modified, "ttf_tables"):
        modified.ttf_tables._raw = dict(modified.ttf_tables._raw)
        from aspose_font._io import BinaryReader
        from aspose_font.ttf.tables.hhea import HheaTable
        from aspose_font.ttf.tables.hmtx import HMetric, HmtxTable

        metrics = list(modified.ttf_tables.hmtx.metrics)
        modified_adv_width = modified.ttf_tables.hhea.advance_width_max + 100
        metrics[0] = HMetric(advance_width=modified_adv_width, lsb=10)
        hmtxTable = HmtxTable(metrics=metrics)
        hmtx_bytes = hmtxTable.to_bytes(number_of_hmetrics=len(metrics))
        modified.ttf_tables._raw["hmtx"] = hmtx_bytes
        modified.ttf_tables.hmtx = hmtxTable

        hhea = modified.ttf_tables.hhea
        hhea_bytes = HheaTable(
            major_version=hhea.major_version,
            minor_version=hhea.minor_version,
            ascender=hhea.ascender,
            descender=hhea.descender,
            line_gap=hhea.line_gap,
            advance_width_max=hhea.advance_width_max,
            min_lsb=hhea.min_lsb,
            min_rsb=hhea.min_rsb,
            x_max_extent=hhea.x_max_extent,
            caret_slope_rise=hhea.caret_slope_rise,
            caret_slope_run=hhea.caret_slope_run,
            caret_offset=hhea.caret_offset,
            metric_data_format=hhea.metric_data_format,
            number_of_hmetrics=hhea.number_of_hmetrics,
        ).to_bytes()
        modified.ttf_tables._raw["hhea"] = hhea_bytes
        modified.ttf_tables.hhea = HheaTable.from_reader(BinaryReader(hhea_bytes))

    issues = audit_hmtx_hhea(modified)

    assert len(issues) == 1
    assert issues[0].severity == "error"
    assert issues[0].table == "hhea"
    assert issues[0].field == "advance_width_max"
