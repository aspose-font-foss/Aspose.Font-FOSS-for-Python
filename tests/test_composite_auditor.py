"""Tests for CompositeAuditor (composite glyph recursion and bounds auditing)."""

from __future__ import annotations

from pathlib import Path

import pytest

from aspose_font import CffFont, FontLoader, TtfFont
from aspose_font._io import BinaryReader, BinaryWriter
from aspose_font.composite_auditor import CompositeAuditor


@pytest.fixture
def roboto_path(testdata_dir: Path) -> Path:
    return testdata_dir / "Roboto-VariableFont_wdth,wght.ttf"


@pytest.fixture
def roboto(roboto_path: Path) -> TtfFont:
    font = FontLoader.open(str(roboto_path))
    assert isinstance(font, TtfFont)
    return font


@pytest.fixture
def opensans_cff_path(testdata_dir: Path) -> Path:
    return testdata_dir / "OpenSans-Regular.cff"


@pytest.fixture
def opensans_cff(opensans_cff_path: Path) -> CffFont:
    font = FontLoader.open(str(opensans_cff_path))
    assert isinstance(font, CffFont)
    return font


def test_audit_recursion_overflow_detects_excessive_depth() -> None:
    """Create a synthetic font with a composite glyph that references itself more than 8 levels deep."""
    from aspose_font.ttf.font import TtfFont as _TtfFont
    from aspose_font.ttf.font import _TtfEncoding, _TtfGlyphAccessor
    from aspose_font.ttf.tables import GlyfTable, HeadTable, HmtxTable, LocaTable, TtfTableSet
    from aspose_font.ttf.tables.cmap import CmapSubtable, CmapTable
    from aspose_font.ttf.tables.hmtx import HMetric
    from aspose_font.ttf.tables.maxp import MaxpTable

    # Simple glyph: 1 contour, 4 points
    simple_glyph = bytes([
        0x00, 0x01,  # n_contours = 1
        0x00, 0x00, 0x00, 0x00, 0x00, 0x64, 0x00, 0x64,  # bounds
        0x00, 0x03,  # end contour = 3
        0x00, 0x00,  # instruction length
        0x81, 0x81, 0x81, 0x81,  # 4 flags
        0x00, 0x00, 0x00, 0x64, 0x00, 0x64, 0x00, 0x00,  # x coords
        0x00, 0x00, 0x00, 0x00, 0x00, 0x64, 0x00, 0x64,  # y coords
    ])

    # Composite glyph (self-referencing with args as bytes)
    composite_glyph = bytes([
        0xFF, 0xFF,  # n_contours = -1
        0x00, 0x00, 0x00, 0x00, 0x00, 0x64, 0x00, 0x64,  # bounds
        0x00, 0x02,  # flags = ARGS_ARE_XY_VALUES (no MORE_COMPONENTS)
        0x00, 0x02,  # component GID = 2 (self-reference - will cause recursion overflow)
        0x00, 0x00, 0x00, 0x00,  # dx = 0, dy = 0
    ])

    glyf_data = simple_glyph + simple_glyph + composite_glyph

    glyf_table = GlyfTable.from_reader(BinaryReader(glyf_data), len(glyf_data))

    # Loca offsets in bytes: [0, 34, 68, 86] -> in words: [0, 17, 34, 43]
    loca_writer = BinaryWriter()
    loca_writer.write_u16(0)  # offset 0
    loca_writer.write_u16(17)  # offset 34
    loca_writer.write_u16(34)  # offset 68
    loca_writer.write_u16(43)  # offset 86
    loca_table = LocaTable.from_reader(BinaryReader(bytes(loca_writer.to_bytes())), num_glyphs=3, index_to_loc_format=0, table_length=len(loca_writer.to_bytes()))

    hmtx_metrics = [HMetric(advance_width=500, lsb=0), HMetric(advance_width=500, lsb=0), HMetric(advance_width=500, lsb=0)]
    hmtx_writer = BinaryWriter()
    hmtx_writer.write_u16(3)
    for metric in hmtx_metrics:
        hmtx_writer.write_u16(metric.advance_width)
        hmtx_writer.write_i16(metric.lsb)
    hmtx_table = HmtxTable.from_reader(BinaryReader(bytes(hmtx_writer.to_bytes())), num_glyphs=3, number_of_hmetrics=3, table_length=hmtx_writer.tell())

    head_table = HeadTable(
        magic=0x5F0F3CF5,
        major_version=1,
        minor_version=0,
        font_revision=1.0,
        checksum_adjustment=0,
        flags=0,
        units_per_em=1000,
        created=0,
        modified=0,
        x_min=-1000,
        y_min=-500,
        x_max=2000,
        y_max=1000,
        mac_style=0,
        lowest_rec_ppem=8,
        font_direction_hint=2,
        index_to_loc_format=0,
        glyph_data_format=0,
    )

    cmap_writer = BinaryWriter()
    cmap_writer.write_u16(0)  # version
    cmap_writer.write_u16(1)  # num_subtables
    cmap_writer.write_u16(3)  # platform_id = 3
    cmap_writer.write_u16(1)  # encoding_id = 1
    cmap_writer.write_u16(12)  # offset to subtable
    cmap_writer.write_u16(4)  # format = 4
    cmap_writer.write_u16(16)  # length
    cmap_writer.write_u16(0)  # language
    cmap_writer.write_u16(2)  # seg_count * 2
    cmap_writer.write_u16(2)  # search range
    cmap_writer.write_u16(0)  # entry selector
    cmap_writer.write_u16(0)  # range shift
    cmap_writer.write_u16(0x0041)  # end code[0] = 65
    cmap_writer.write_u16(0xFFFF)  # end code[1]
    cmap_writer.write_u16(0)  # start code[0] = 0
    cmap_writer.write_u16(0x0041)  # start code[1]
    cmap_writer.write_i16(0)  # id delta[0]
    cmap_writer.write_i16(1)  # id delta[1]
    cmap_writer.write_u16(2)  # id range offset[0]
    cmap_writer.write_u16(0)  # id range offset[1]

    cmap_table = CmapTable(subtables=[CmapSubtable(platform_id=3, encoding_id=1, format=4, _mapping={0x0041: 1})], _raw=cmap_writer.to_bytes())

    maxp_table = MaxpTable(version=0x00010000, num_glyphs=3)

    tables = TtfTableSet()
    tables.glyf = glyf_table
    tables.loca = loca_table
    tables.hmtx = hmtx_table
    tables.head = head_table
    tables.cmap = cmap_table
    tables.maxp = maxp_table

    font = _TtfFont.__new__(_TtfFont)
    font._sfnt_data = b""
    font._tables = tables
    font._sfnt_version = 0x00010000
    font._encoding_impl = _TtfEncoding(cmap_table)
    font._glyph_accessor_impl = _TtfGlyphAccessor(font)
    font._cff_font = None
    font._variable_axes_cache = None
    font._variable_instances_cache = None
    font._gvar_table_cache = None
    font._cpal_table_cache = None
    font._colr_table_cache = None

    result = CompositeAuditor.audit(font)

    # The composite self-reference should trigger recursion overflow (depth > 8)
    # GID 2 should be in the overflow list
    assert 2 in result.recursion_overflow_gids
    assert result.has_issues is True
    assert len(result.issues) > 0
    assert any("Composite glyph recursion limit" in issue.message for issue in result.issues)


def test_check_bounds_identifies_out_of_bounds_composites() -> None:
    """Create a synthetic font with a composite glyph that extends beyond head table bounds."""
    from aspose_font.ttf.font import TtfFont as _TtfFont
    from aspose_font.ttf.font import _TtfEncoding, _TtfGlyphAccessor
    from aspose_font.ttf.tables import GlyfTable, HeadTable, HmtxTable, LocaTable, TtfTableSet
    from aspose_font.ttf.tables.cmap import CmapSubtable, CmapTable
    from aspose_font.ttf.tables.hmtx import HMetric
    from aspose_font.ttf.tables.maxp import MaxpTable

    glyf_data = bytearray()

    # Simple glyph 0: 1 contour with 4 points
    simple_glyph_0 = bytearray()
    simple_glyph_0.extend(b"\x00\x01")  # n_contours=1
    simple_glyph_0.extend(b"\xFF\xF0")  # xMin=-16
    simple_glyph_0.extend(b"\xFF\xF0")  # yMin=-16
    simple_glyph_0.extend(b"\x00\x10")  # xMax=16
    simple_glyph_0.extend(b"\x00\x10")  # yMax=16
    simple_glyph_0.extend(b"\x00\x03")  # contour_end=3
    simple_glyph_0.extend(b"\x00\x00")  # instruction_len=0
    simple_glyph_0.extend(b"\x81\x81\x81\x81")  # 4 flags (on-curve)
    simple_glyph_0.extend(b"\xFF\xF0\x00\x10\x00\x10\xFF\xF0")  # x: -16, 16, 16, -16
    simple_glyph_0.extend(b"\xFF\xF0\xFF\xF0\x00\x10\x00\x10")  # y: -16, -16, 16, 16

    glyf_data.extend(bytes(simple_glyph_0))

    # Simple glyph 1: same as glyph 0
    simple_glyph_1 = bytearray()
    simple_glyph_1.extend(b"\x00\x01")  # n_contours=1
    simple_glyph_1.extend(b"\xFF\xF0")  # xMin=-16
    simple_glyph_1.extend(b"\xFF\xF0")  # yMin=-16
    simple_glyph_1.extend(b"\x00\x10")  # xMax=16
    simple_glyph_1.extend(b"\x00\x10")  # yMax=16
    simple_glyph_1.extend(b"\x00\x03")  # contour_end=3
    simple_glyph_1.extend(b"\x00\x00")  # instruction_len=0
    simple_glyph_1.extend(b"\x81\x81\x81\x81")  # 4 flags
    simple_glyph_1.extend(b"\xFF\xF0\x00\x10\x00\x10\xFF\xF0")  # x
    simple_glyph_1.extend(b"\xFF\xF0\xFF\xF0\x00\x10\x00\x10")  # y

    glyf_data.extend(bytes(simple_glyph_1))

    # Composite glyph 2: references glyph 1 with offset that exceeds head bounds
    # Glyph 1 bounds: [-16, -16, 16, 16]
    # Add dx=-200, dy=-200 as words (signed)
    # Final bounds: [-216, -216, -184, -184]
    # Head bounds: [-100, -100, 100, 100]
    # So composite is outside head bounds
    composite_glyph = bytearray()
    composite_glyph.extend(b"\xFF\xFF")  # n_contours=-1 (composite)
    composite_glyph.extend(b"\xFF\xF0")  # xMin=-16 (same as component)
    composite_glyph.extend(b"\xFF\xF0")  # yMin=-16
    composite_glyph.extend(b"\x00\x10")  # xMax=16
    composite_glyph.extend(b"\x00\x10")  # yMax=16
    composite_glyph.extend(b"\x00\x03")  # flags: ARG_1_AND_2_ARE_WORDS | ARGS_ARE_XY_VALUES
    composite_glyph.extend(b"\x00\x01")  # GID=1
    composite_glyph.extend(b"\xFF\x38\xFF\x38")  # dx=-200, dy=-200 as words (0xFF38 = -200 in signed 16-bit)

    glyf_data.extend(bytes(composite_glyph))

    glyf_table = GlyfTable.from_reader(BinaryReader(bytes(glyf_data)), len(glyf_data))

    loca_offsets = [0, len(simple_glyph_0), len(simple_glyph_0) + len(simple_glyph_1),
                    len(simple_glyph_0) + len(simple_glyph_1) + len(composite_glyph)]
    loca_writer = BinaryWriter()
    for offset in loca_offsets:
        loca_writer.write_u16(offset // 2)
    loca_table = LocaTable.from_reader(BinaryReader(bytes(loca_writer.to_bytes())), num_glyphs=3, index_to_loc_format=0, table_length=len(loca_writer.to_bytes()))

    hmtx_metrics = [HMetric(advance_width=500, lsb=0), HMetric(advance_width=500, lsb=0), HMetric(advance_width=500, lsb=0)]
    hmtx_writer = BinaryWriter()
    hmtx_writer.write_u16(3)
    for metric in hmtx_metrics:
        hmtx_writer.write_u16(metric.advance_width)
        hmtx_writer.write_i16(metric.lsb)
    hmtx_table = HmtxTable.from_reader(BinaryReader(bytes(hmtx_writer.to_bytes())), num_glyphs=3, number_of_hmetrics=3, table_length=hmtx_writer.tell())

    # Set head bounds tightly so the composite with large offset will exceed them
    head_table = HeadTable(
        magic=0x5F0F3CF5,
        major_version=1,
        minor_version=0,
        font_revision=1.0,
        checksum_adjustment=0,
        flags=0,
        units_per_em=1000,
        created=0,
        modified=0,
        x_min=-100,  # Tight bounds
        y_min=-100,
        x_max=100,
        y_max=100,
        mac_style=0,
        lowest_rec_ppem=8,
        font_direction_hint=2,
        index_to_loc_format=0,
        glyph_data_format=0,
    )

    w = BinaryWriter()
    w.write_u16(0)
    w.write_u16(1)
    w.write_u16(3)
    w.write_u16(1)
    w.write_u32(12)
    w.write_u16(4)
    w.write_u16(16)
    w.write_u16(0)
    w.write_u16(2)
    w.write_u16(2)
    w.write_u16(0)
    w.write_u16(0)
    w.write_u16(0x0041)
    w.write_u16(0xFFFF)
    w.write_u16(0)
    w.write_u16(0x0041)
    w.write_u16(0xFFFF)
    w.write_i16(0)
    w.write_i16(1)
    w.write_u16(2)
    w.write_u16(0)
    w.write_u16(1)

    cmap_table = CmapTable(subtables=[CmapSubtable(platform_id=3, encoding_id=1, format=4, _mapping={0x0041: 1})], _raw=w.to_bytes())

    maxp_table = MaxpTable(version=0x00010000, num_glyphs=3)

    tables = TtfTableSet()
    tables.glyf = glyf_table
    tables.loca = loca_table
    tables.hmtx = hmtx_table
    tables.head = head_table
    tables.cmap = cmap_table
    tables.maxp = maxp_table

    font = _TtfFont.__new__(_TtfFont)
    font._sfnt_data = b""
    font._tables = tables
    font._sfnt_version = 0x00010000
    font._encoding_impl = _TtfEncoding(cmap_table)
    font._glyph_accessor_impl = _TtfGlyphAccessor(font)
    font._cff_font = None
    font._variable_axes_cache = None
    font._variable_instances_cache = None
    font._gvar_table_cache = None
    font._cpal_table_cache = None
    font._colr_table_cache = None

    issues = CompositeAuditor.check_bounds(font)

    # Composite at GID 2 has bounds [-216, -216, -184, -184]
    # Head bounds are [-100, -100, 100, 100]
    # So the composite is outside head bounds
    assert len(issues) > 0
    assert any("bounds exceed head table bounds" in issue.message for issue in issues)


def test_audit_normal_font_returns_no_issues(roboto: TtfFont) -> None:
    """Use the roboto fixture to verify a well-formed TTF font passes all audits."""
    result = CompositeAuditor.audit(roboto)

    assert result.has_issues is False
    assert len(result.recursion_overflow_gids) == 0


def test_audit_non_ttf_font_returns_empty_result(opensans_cff: CffFont) -> None:
    """Use the opensans_cff fixture to verify CFF fonts return empty results gracefully."""
    result = CompositeAuditor.audit(opensans_cff)

    assert result.checked_glyph_count == 0
    assert result.recursion_overflow_gids == []
    assert result.out_of_bounds_gids == []
    assert result.has_issues is False


def test_check_bounds_normal_font(roboto: TtfFont) -> None:
    """Use roboto fixture to verify bounds check works on normal font."""
    issues = CompositeAuditor.check_bounds(roboto)

    assert isinstance(issues, list)


def test_check_bounds_non_ttf_returns_empty(opensans_cff: CffFont) -> None:
    """Use opensans_cff to verify CFF returns empty list."""
    issues = CompositeAuditor.check_bounds(opensans_cff)

    assert issues == []
