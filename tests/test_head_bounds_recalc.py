"""Tests for HeadTable.recalculate_bounds method."""

from __future__ import annotations

from aspose_font import CurveTo, Glyph, GlyphId, GlyphPath, LineTo, MoveTo, QuadraticTo
from aspose_font.ttf.font import TtfFont
from aspose_font.ttf.tables.head import HeadTable


def test_head_recalculate_bounds_empty_glyphs() -> None:
    head = HeadTable(
        magic=0x5F0F3CF5,
        major_version=1,
        minor_version=0,
        font_revision=1.0,
        checksum_adjustment=0,
        flags=0,
        units_per_em=2048,
        created=0,
        modified=0,
        x_min=-100,
        y_min=-200,
        x_max=500,
        y_max=800,
        mac_style=0,
        lowest_rec_ppem=6,
        font_direction_hint=0,
        index_to_loc_format=0,
        glyph_data_format=0,
    )
    original_bounds = (head.x_min, head.y_min, head.x_max, head.y_max)
    head.recalculate_bounds([])
    assert (head.x_min, head.y_min, head.x_max, head.y_max) == original_bounds


def test_head_recalculate_bounds_roboto(roboto: TtfFont) -> None:
    glyph_ids = roboto.glyph_accessor.get_all_glyph_ids()
    glyphs = [roboto.glyph_accessor.get_glyph_by_id(gid) for gid in glyph_ids]
    head = roboto.ttf_tables.head
    assert head is not None
    head.recalculate_bounds(glyphs)
    computed_min_x = float("inf")
    computed_min_y = float("inf")
    computed_max_x = float("-inf")
    computed_max_y = float("-inf")
    has_path = False
    for glyph in glyphs:
        if glyph.path is not None:
            has_path = True
            for cmd in glyph.path:
                if isinstance(cmd, MoveTo):
                    computed_min_x = min(computed_min_x, cmd.x)
                    computed_min_y = min(computed_min_y, cmd.y)
                    computed_max_x = max(computed_max_x, cmd.x)
                    computed_max_y = max(computed_max_y, cmd.y)
                elif isinstance(cmd, LineTo):
                    computed_min_x = min(computed_min_x, cmd.x)
                    computed_min_y = min(computed_min_y, cmd.y)
                    computed_max_x = max(computed_max_x, cmd.x)
                    computed_max_y = max(computed_max_y, cmd.y)
                elif isinstance(cmd, QuadraticTo):
                    computed_min_x = min(computed_min_x, cmd.x1, cmd.x)
                    computed_min_y = min(computed_min_y, cmd.y1, cmd.y)
                    computed_max_x = max(computed_max_x, cmd.x1, cmd.x)
                    computed_max_y = max(computed_max_y, cmd.y1, cmd.y)
                elif isinstance(cmd, CurveTo):
                    computed_min_x = min(computed_min_x, cmd.x1, cmd.x2, cmd.x)
                    computed_min_y = min(computed_min_y, cmd.y1, cmd.y2, cmd.y)
                    computed_max_x = max(computed_max_x, cmd.x1, cmd.x2, cmd.x)
                    computed_max_y = max(computed_max_y, cmd.y1, cmd.y2, cmd.y)
    if has_path:
        assert head.x_min == int(computed_min_x)
        assert head.y_min == int(computed_min_y)
        assert head.x_max == int(computed_max_x)
        assert head.y_max == int(computed_max_y)


def test_head_recalculate_bounds_single_glyph() -> None:
    head = HeadTable(
        magic=0x5F0F3CF5,
        major_version=1,
        minor_version=0,
        font_revision=1.0,
        checksum_adjustment=0,
        flags=0,
        units_per_em=2048,
        created=0,
        modified=0,
        x_min=0,
        y_min=0,
        x_max=1000,
        y_max=1000,
        mac_style=0,
        lowest_rec_ppem=6,
        font_direction_hint=0,
        index_to_loc_format=0,
        glyph_data_format=0,
    )
    path = GlyphPath([MoveTo(100, 200), MoveTo(300, 400)])
    glyphs = [Glyph(glyph_id=GlyphId(0), glyph_name="test", path=path)]
    head.recalculate_bounds(glyphs)
    assert head.x_min == 100
    assert head.y_min == 200
    assert head.x_max == 300
    assert head.y_max == 400


def test_head_recalculate_bounds_mixed_none_paths() -> None:
    head = HeadTable(
        magic=0x5F0F3CF5,
        major_version=1,
        minor_version=0,
        font_revision=1.0,
        checksum_adjustment=0,
        flags=0,
        units_per_em=2048,
        created=0,
        modified=0,
        x_min=0,
        y_min=0,
        x_max=1000,
        y_max=1000,
        mac_style=0,
        lowest_rec_ppem=6,
        font_direction_hint=0,
        index_to_loc_format=0,
        glyph_data_format=0,
    )
    path = GlyphPath([MoveTo(50, 60)])
    glyphs = [
        Glyph(glyph_id=GlyphId(0), glyph_name="test1", path=None),
        Glyph(glyph_id=GlyphId(1), glyph_name="test2", path=path),
        Glyph(glyph_id=GlyphId(2), glyph_name="test3", path=None),
    ]
    head.recalculate_bounds(glyphs)
    assert head.x_min == 50
    assert head.y_min == 60
    assert head.x_max == 50
    assert head.y_max == 60
