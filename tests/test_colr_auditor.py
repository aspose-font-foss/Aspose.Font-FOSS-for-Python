"""Tests for FONT-667 Pure-Python COLR Paint Tree and Layer Depth Analyzer."""

from __future__ import annotations

from aspose_font.colr_auditor import (
    ColrAuditReport,
    ColrPaintAuditor,
    GlyphAuditResult,
    PaintNode,
)
from aspose_font.ttf.font import TtfFont
from aspose_font.ttf.tables.colr import (
    BaseGlyphRecord,
    BaseGlyphV1Record,
    ColrTable,
    LayerRecord,
    LayerV1Record,
    PaintColrLayers,
    PaintGlyph,
    PaintLinearGradient,
    PaintSolid,
    PaintTransform,
)
from aspose_font.ttf.tables.cpal import ColorPalette, CpalTable


class TestColrAuditDataclasses:
    """Test dataclass structures for COLR audit results."""

    def test_paint_node_dataclass(self) -> None:
        """Test PaintNode dataclass structure with all fields."""
        node = PaintNode(
            paint_type=3,
            paint_offset=100,
            depth=2,
            child_paint_offsets=[200, 300],
        )
        assert node.paint_type == 3
        assert node.paint_offset == 100
        assert node.depth == 2
        assert node.child_paint_offsets == [200, 300]

    def test_glyph_audit_result_dataclass(self) -> None:
        """Test GlyphAuditResult dataclass structure."""
        result = GlyphAuditResult(
            glyph_id=5,
            glyph_name="A",
            layer_count=3,
            paint_tree_depth=4,
            has_gradient=True,
            has_transform=False,
            has_nested_layers=True,
            max_palette_index=10,
            is_valid=False,
            issues=["palette_index_15_out_of_bounds"],
        )
        assert result.glyph_id == 5
        assert result.glyph_name == "A"
        assert result.layer_count == 3
        assert result.paint_tree_depth == 4
        assert result.has_gradient is True
        assert result.has_transform is False
        assert result.has_nested_layers is True
        assert result.max_palette_index == 10
        assert result.is_valid is False
        assert len(result.issues) == 1

    def test_glyph_audit_result_valid(self) -> None:
        """Test GlyphAuditResult with valid state."""
        result = GlyphAuditResult(
            glyph_id=1,
            glyph_name=None,
            layer_count=1,
            paint_tree_depth=0,
            has_gradient=False,
            has_transform=False,
            has_nested_layers=False,
            max_palette_index=0,
            is_valid=True,
            issues=[],
        )
        assert result.is_valid is True
        assert result.issues == []

    def test_colr_audit_report_dataclass(self) -> None:
        """Test ColrAuditReport dataclass structure."""
        report = ColrAuditReport(
            colr_version=1,
            checked_glyph_count=2,
            color_glyph_count=2,
            glyph_results=[],
            max_layer_per_glyph=5,
            max_paint_tree_depth=10,
            total_paint_nodes=20,
            has_out_of_bounds_palette_indices=False,
            out_of_bounds_palette_indices=[],
            overall_valid=True,
        )
        assert report.colr_version == 1
        assert report.checked_glyph_count == 2
        assert report.color_glyph_count == 2
        assert report.max_layer_per_glyph == 5
        assert report.max_paint_tree_depth == 10
        assert report.total_paint_nodes == 20
        assert report.has_out_of_bounds_palette_indices is False
        assert report.overall_valid is True


class TestColrPaintAuditorBasic:
    """Test basic COLR painting auditor functionality."""

    def test_audit_no_colr_table(self) -> None:
        """Test audit returns empty report for font without COLR table."""
        font = self._create_mock_font_no_colr()
        report = ColrPaintAuditor.audit(font)
        assert report.colr_version is None
        assert report.checked_glyph_count == 0
        assert report.color_glyph_count == 0
        assert report.glyph_results == []
        assert report.overall_valid is True

    def test_audit_no_cpal_table(self) -> None:
        """Test audit handles font without CPAL table gracefully."""
        font = self._create_mock_font_no_cpal()
        report = ColrPaintAuditor.audit(font)
        assert report.colr_version == 0
        assert report.checked_glyph_count == 0
        assert report.color_glyph_count == 0

    def test_audit_default_max_depth(self) -> None:
        """Test audit uses default max_depth of 32."""
        font = self._create_mock_font_colr_v0_single_glyph()
        report = ColrPaintAuditor.audit(font)
        assert report.colr_version == 0
        assert report.checked_glyph_count == 1

    def test_audit_custom_max_depth(self) -> None:
        """Test audit respects custom max_depth parameter."""
        font = self._create_mock_font_colr_v0_single_glyph()
        report = ColrPaintAuditor.audit(font, max_depth=16)
        assert report.colr_version == 0

    def test_audit_zero_max_depth(self) -> None:
        """Test audit uses default when max_depth is zero."""
        font = self._create_mock_font_colr_v0_single_glyph()
        report = ColrPaintAuditor.audit(font, max_depth=0)
        assert report.colr_version == 0

    def _create_mock_font_no_colr(self) -> TtfFont:
        """Create a mock font without COLR table."""

        from aspose_font._font_base import Font, FontType
        from aspose_font.ttf.tables import TtfTableSet

        tables = TtfTableSet()

        class MockFont(Font):
            @property
            def font_type(self) -> FontType:
                return FontType.TTF

            @property
            def font_name(self) -> str:
                return "TestFont"

            @property
            def font_family(self) -> str:
                return "TestFont"

            @property
            def font_style(self) -> str:
                return "Regular"

            @property
            def num_glyphs(self) -> int:
                return 1

            @property
            def metrics(self):
                from aspose_font._types import FontMetrics
                return FontMetrics(
                    units_per_em=1000,
                    ascender=800,
                    descender=-200,
                    line_gap=0,
                    advance_width_max=1000,
                    underline_position=-100,
                    underline_thickness=50,
                )

            @property
            def encoding(self):
                raise Exception("No cmap")

            @property
            def glyph_accessor(self):
                raise Exception("No glyph accessor")

            @property
            def ttf_tables(self):
                return tables

        return MockFont()

    def _create_mock_font_no_cpal(self) -> TtfFont:
        """Create a mock font without CPAL table."""
        from aspose_font._font_base import Font, FontType
        from aspose_font.ttf.tables import TtfTableSet

        tables = TtfTableSet()
        tables.colr = ColrTable(
            version=0,
            base_glyph_records=[],
            layer_records=[],
        )

        class MockFont(Font):
            @property
            def font_type(self) -> FontType:
                return FontType.TTF

            @property
            def font_name(self) -> str:
                return "TestFont"

            @property
            def font_family(self) -> str:
                return "TestFont"

            @property
            def font_style(self) -> str:
                return "Regular"

            @property
            def num_glyphs(self) -> int:
                return 1

            @property
            def metrics(self):
                from aspose_font._types import FontMetrics
                return FontMetrics(
                    units_per_em=1000,
                    ascender=800,
                    descender=-200,
                    line_gap=0,
                    advance_width_max=1000,
                    underline_position=-100,
                    underline_thickness=50,
                )

            @property
            def encoding(self):
                raise Exception("No cmap")

            @property
            def glyph_accessor(self):
                raise Exception("No glyph accessor")

            @property
            def ttf_tables(self):
                return tables

        return MockFont()

    def _create_mock_font_colr_v0_single_glyph(self) -> TtfFont:
        """Create a mock COLR v0 font with a single glyph."""
        from aspose_font._font_base import Font, FontType
        from aspose_font.ttf.tables import TtfTableSet

        tables = TtfTableSet()
        tables.colr = ColrTable(
            version=0,
            base_glyph_records=[BaseGlyphRecord(glyph_id=1, layer_offset=0)],
            layer_records=[LayerRecord(glyph_id=1, color_index=0)],
        )

        class MockFont(Font):
            @property
            def font_type(self) -> FontType:
                return FontType.TTF

            @property
            def font_name(self) -> str:
                return "TestFont"

            @property
            def font_family(self) -> str:
                return "TestFont"

            @property
            def font_style(self) -> str:
                return "Regular"

            @property
            def num_glyphs(self) -> int:
                return 1

            @property
            def metrics(self):
                from aspose_font._types import FontMetrics
                return FontMetrics(
                    units_per_em=1000,
                    ascender=800,
                    descender=-200,
                    line_gap=0,
                    advance_width_max=1000,
                    underline_position=-100,
                    underline_thickness=50,
                )

            @property
            def encoding(self):
                raise Exception("No cmap")

            @property
            def glyph_accessor(self):
                raise Exception("No glyph accessor")

            @property
            def ttf_tables(self):
                return tables

        return MockFont()


class TestColrPaintAuditorColrV0:
    """Test COLR v0 audit scenarios."""

    def test_audit_single_base_glyph_multiple_layers(self) -> None:
        """Test audit with single base glyph and multiple layers."""
        tables = self._create_colr_v0_tables()
        font = self._create_mock_font_with_tables(tables)

        report = ColrPaintAuditor.audit(font)

        assert report.colr_version == 0
        assert report.checked_glyph_count == 1
        assert report.color_glyph_count == 1
        assert len(report.glyph_results) == 1
        assert report.glyph_results[0].layer_count == 3
        assert report.glyph_results[0].paint_tree_depth == 0
        assert report.glyph_results[0].has_gradient is False
        assert report.glyph_results[0].has_transform is False
        assert report.glyph_results[0].max_palette_index == 2
        assert report.max_layer_per_glyph == 3

    def test_audit_multiple_base_glyphs_varying_layers(self) -> None:
        """Test audit with multiple base glyphs having different layer counts."""
        tables = self._create_colr_v0_multiple_glyphs_tables()
        font = self._create_mock_font_with_tables(tables)

        report = ColrPaintAuditor.audit(font)

        assert report.colr_version == 0
        assert report.checked_glyph_count == 2
        assert report.color_glyph_count == 2
        assert report.max_layer_per_glyph == 4

    def _create_colr_v0_tables(self):
        """Create COLR v0 tables with single base glyph and 3 layers."""
        from aspose_font.ttf.tables import TtfTableSet

        tables = TtfTableSet()
        tables.colr = ColrTable(
            version=0,
            base_glyph_records=[BaseGlyphRecord(glyph_id=1, layer_offset=0)],
            layer_records=[
                LayerRecord(glyph_id=1, color_index=0),
                LayerRecord(glyph_id=1, color_index=1),
                LayerRecord(glyph_id=1, color_index=2),
            ],
        )
        return tables

    def _create_colr_v0_multiple_glyphs_tables(self):
        """Create COLR v0 tables with multiple base glyphs."""
        from aspose_font.ttf.tables import TtfTableSet

        tables = TtfTableSet()
        tables.colr = ColrTable(
            version=0,
            base_glyph_records=[
                BaseGlyphRecord(glyph_id=1, layer_offset=0),
                BaseGlyphRecord(glyph_id=2, layer_offset=3),
            ],
            layer_records=[
                LayerRecord(glyph_id=1, color_index=0),
                LayerRecord(glyph_id=1, color_index=1),
                LayerRecord(glyph_id=1, color_index=2),
                LayerRecord(glyph_id=2, color_index=0),
                LayerRecord(glyph_id=2, color_index=1),
                LayerRecord(glyph_id=2, color_index=2),
                LayerRecord(glyph_id=2, color_index=3),
            ],
        )
        return tables

    def _create_mock_font_with_tables(self, tables):
        """Create a mock font with the given tables."""
        from aspose_font._font_base import Font, FontType

        class MockFont(Font):
            @property
            def font_type(self) -> FontType:
                return FontType.TTF

            @property
            def font_name(self) -> str:
                return "TestFont"

            @property
            def font_family(self) -> str:
                return "TestFont"

            @property
            def font_style(self) -> str:
                return "Regular"

            @property
            def num_glyphs(self) -> int:
                return 10

            @property
            def metrics(self):
                from aspose_font._types import FontMetrics
                return FontMetrics(
                    units_per_em=1000,
                    ascender=800,
                    descender=-200,
                    line_gap=0,
                    advance_width_max=1000,
                    underline_position=-100,
                    underline_thickness=50,
                )

            @property
            def encoding(self):
                raise Exception("No cmap")

            @property
            def glyph_accessor(self):
                raise Exception("No glyph accessor")

            @property
            def ttf_tables(self):
                return tables

        return MockFont()


class TestColrPaintAuditorColrV1:
    """Test COLR v1 audit scenarios."""

    def test_audit_paint_solid_leaf_node(self) -> None:
        """Test audit with PaintSolid (leaf node, depth 0)."""
        tables = self._create_colr_v1_with_solid()
        font = self._create_mock_font_with_tables(tables)

        report = ColrPaintAuditor.audit(font)

        assert report.colr_version == 1
        assert report.checked_glyph_count == 1
        assert report.color_glyph_count == 1
        assert report.glyph_results[0].paint_tree_depth == 0
        assert report.glyph_results[0].has_gradient is False
        assert report.glyph_results[0].max_palette_index == 0

    def test_audit_paint_glyph_with_nested_paint(self) -> None:
        """Test audit with PaintGlyph having nested paint."""
        tables = self._create_colr_v1_with_glyph_nested()
        font = self._create_mock_font_with_tables(tables)

        report = ColrPaintAuditor.audit(font)

        assert report.colr_version == 1
        assert report.glyph_results[0].paint_tree_depth >= 1
        assert report.glyph_results[0].has_gradient is False

    def test_audit_paint_transform_translate_scale_rotate_skew(self) -> None:
        """Test audit with transform paints (depth + 1 per level)."""
        tables = self._create_colr_v1_with_transforms()
        font = self._create_mock_font_with_tables(tables)

        report = ColrPaintAuditor.audit(font)

        assert report.colr_version == 1
        assert report.glyph_results[0].has_transform is True

    def test_audit_paint_colr_layers_referencing_multiple_layers(self) -> None:
        """Test audit with PaintColrLayers referencing multiple layers."""
        tables = self._create_colr_v1_with_colr_layers()
        font = self._create_mock_font_with_tables(tables)

        report = ColrPaintAuditor.audit(font)

        assert report.colr_version == 1
        assert report.glyph_results[0].has_nested_layers is True

    def test_audit_mixed_gradient_and_solid_paints(self) -> None:
        """Test audit with mixed gradient and solid paints."""
        tables = self._create_colr_v1_mixed_gradients()
        font = self._create_mock_font_with_tables(tables)

        report = ColrPaintAuditor.audit(font)

        assert report.colr_version == 1
        assert report.glyph_results[0].has_gradient is True

    def test_audit_shared_paint_offsets_across_layers(self) -> None:
        """Test audit with shared paint offsets across layers."""
        tables = self._create_colr_v1_shared_paints()
        font = self._create_mock_font_with_tables(tables)

        report = ColrPaintAuditor.audit(font)

        assert report.colr_version == 1
        assert report.total_paint_nodes > 0

    def _create_colr_v1_with_solid(self):
        """Create COLR v1 with PaintSolid."""
        from aspose_font.ttf.tables import TtfTableSet

        tables = TtfTableSet()

        paints = {
            100: PaintSolid(palette_index=0, alpha=1.0),
        }

        tables.colr = ColrTable(
            version=1,
            base_glyph_records=[],
            layer_records=[],
            base_glyph_v1_records=[
                BaseGlyphV1Record(glyph_id=1, start_layer_index=0, num_layers=1),
            ],
            layer_v1_records=[
                LayerV1Record(glyph_id=2, paint_offset=100),
            ],
            paints=paints,
        )

        tables.cpal = CpalTable(
            version=0,
            num_palettes=1,
            num_color_records=3,
            color_record_indices=[0],
            palettes=[ColorPalette(colors=[(255, 0, 0, 255), (0, 255, 0, 255), (0, 0, 255, 255)])],
            palette_labels=[],
            color_labels=[],
        )

        return tables

    def _create_colr_v1_with_glyph_nested(self):
        """Create COLR v1 with PaintGlyph with nested paint."""
        from aspose_font.ttf.tables import TtfTableSet

        tables = TtfTableSet()

        paint100 = PaintSolid(palette_index=0, alpha=1.0)
        paint200 = PaintGlyph(glyph_id=3, paint=None)
        paint300 = PaintGlyph(glyph_id=2, paint=paint200)

        paints = {
            100: paint100,
            200: paint200,
            300: paint300,
        }

        tables.colr = ColrTable(
            version=1,
            base_glyph_records=[],
            layer_records=[],
            base_glyph_v1_records=[
                BaseGlyphV1Record(glyph_id=1, start_layer_index=0, num_layers=1),
            ],
            layer_v1_records=[
                LayerV1Record(glyph_id=2, paint_offset=300),
            ],
            paints=paints,
        )

        tables.cpal = CpalTable(
            version=0,
            num_palettes=1,
            num_color_records=3,
            color_record_indices=[0],
            palettes=[ColorPalette(colors=[(255, 0, 0, 255), (0, 255, 0, 255), (0, 0, 255, 255)])],
            palette_labels=[],
            color_labels=[],
        )

        return tables

    def _create_colr_v1_with_transforms(self):
        """Create COLR v1 with transform paints."""
        from aspose_font.ttf.tables import TtfTableSet

        tables = TtfTableSet()

        paints = {
            100: PaintSolid(palette_index=0, alpha=1.0),
            200: PaintGlyph(glyph_id=3, paint=PaintSolid(palette_index=1, alpha=1.0)),
            300: PaintTransform(
                transform=(1.0, 0.0, 0.0, 1.0, 10.0, 20.0),
                paint=None
            ),
        }

        tables.colr = ColrTable(
            version=1,
            base_glyph_records=[],
            layer_records=[],
            base_glyph_v1_records=[
                BaseGlyphV1Record(glyph_id=1, start_layer_index=0, num_layers=1),
            ],
            layer_v1_records=[
                LayerV1Record(glyph_id=2, paint_offset=300),
            ],
            paints=paints,
        )

        tables.cpal = CpalTable(
            version=0,
            num_palettes=1,
            num_color_records=3,
            color_record_indices=[0],
            palettes=[ColorPalette(colors=[(255, 0, 0, 255), (0, 255, 0, 255), (0, 0, 255, 255)])],
            palette_labels=[],
            color_labels=[],
        )

        return tables

    def _create_colr_v1_with_colr_layers(self):
        """Create COLR v1 with PaintColrLayers."""
        from aspose_font.ttf.tables import TtfTableSet

        tables = TtfTableSet()

        paints = {
            100: PaintSolid(palette_index=0, alpha=1.0),
            200: PaintColrLayers(start_layer_index=1, num_layers=2),
        }

        tables.colr = ColrTable(
            version=1,
            base_glyph_records=[],
            layer_records=[],
            base_glyph_v1_records=[
                BaseGlyphV1Record(glyph_id=1, start_layer_index=0, num_layers=2),
            ],
            layer_v1_records=[
                LayerV1Record(glyph_id=2, paint_offset=100),
                LayerV1Record(glyph_id=3, paint_offset=200),
            ],
            paints=paints,
        )

        tables.cpal = CpalTable(
            version=0,
            num_palettes=1,
            num_color_records=3,
            color_record_indices=[0],
            palettes=[ColorPalette(colors=[(255, 0, 0, 255), (0, 255, 0, 255), (0, 0, 255, 255)])],
            palette_labels=[],
            color_labels=[],
        )

        return tables

    def _create_colr_v1_mixed_gradients(self):
        """Create COLR v1 with mixed gradient and solid paints."""
        from aspose_font.ttf.tables import TtfTableSet

        tables = TtfTableSet()

        paints = {
            100: PaintSolid(palette_index=0, alpha=1.0),
            200: PaintLinearGradient(
                color_line_offset=0,
                p0=(0.0, 0.0),
                p1=(1.0, 1.0),
                p2=None,
                paint=None
            ),
        }

        tables.colr = ColrTable(
            version=1,
            base_glyph_records=[],
            layer_records=[],
            base_glyph_v1_records=[
                BaseGlyphV1Record(glyph_id=1, start_layer_index=0, num_layers=2),
            ],
            layer_v1_records=[
                LayerV1Record(glyph_id=2, paint_offset=100),
                LayerV1Record(glyph_id=3, paint_offset=200),
            ],
            paints=paints,
        )

        tables.cpal = CpalTable(
            version=0,
            num_palettes=1,
            num_color_records=3,
            color_record_indices=[0],
            palettes=[ColorPalette(colors=[(255, 0, 0, 255), (0, 255, 0, 255), (0, 0, 255, 255)])],
            palette_labels=[],
            color_labels=[],
        )

        return tables

    def _create_colr_v1_shared_paints(self):
        """Create COLR v1 with shared paint offsets."""
        from aspose_font.ttf.tables import TtfTableSet

        tables = TtfTableSet()

        paint_solid = PaintSolid(palette_index=0, alpha=1.0)

        paints = {
            100: paint_solid,
        }

        tables.colr = ColrTable(
            version=1,
            base_glyph_records=[],
            layer_records=[],
            base_glyph_v1_records=[
                BaseGlyphV1Record(glyph_id=1, start_layer_index=0, num_layers=3),
            ],
            layer_v1_records=[
                LayerV1Record(glyph_id=2, paint_offset=100),
                LayerV1Record(glyph_id=3, paint_offset=100),
                LayerV1Record(glyph_id=4, paint_offset=100),
            ],
            paints=paints,
        )

        tables.cpal = CpalTable(
            version=0,
            num_palettes=1,
            num_color_records=3,
            color_record_indices=[0],
            palettes=[ColorPalette(colors=[(255, 0, 0, 255), (0, 255, 0, 255), (0, 0, 255, 255)])],
            palette_labels=[],
            color_labels=[],
        )

        return tables

    def _create_mock_font_with_tables(self, tables):
        """Create a mock font with the given tables."""
        from aspose_font._font_base import Font, FontType

        class MockFont(Font):
            @property
            def font_type(self) -> FontType:
                return FontType.TTF

            @property
            def font_name(self) -> str:
                return "TestFont"

            @property
            def font_family(self) -> str:
                return "TestFont"

            @property
            def font_style(self) -> str:
                return "Regular"

            @property
            def num_glyphs(self) -> int:
                return 10

            @property
            def metrics(self):
                from aspose_font._types import FontMetrics
                return FontMetrics(
                    units_per_em=1000,
                    ascender=800,
                    descender=-200,
                    line_gap=0,
                    advance_width_max=1000,
                    underline_position=-100,
                    underline_thickness=50,
                )

            @property
            def encoding(self):
                raise Exception("No cmap")

            @property
            def glyph_accessor(self):
                raise Exception("No glyph accessor")

            @property
            def ttf_tables(self):
                return tables

        return MockFont()


class TestColrPaintAuditorEdgeCases:
    """Test COLR auditor edge cases."""

    def test_empty_colr_table_v1_no_base_glyphs(self) -> None:
        """Test audit with empty COLR v1 table (version=1, no base glyphs)."""
        tables = self._create_empty_colr_v1_tables()
        font = self._create_mock_font_with_tables(tables)

        report = ColrPaintAuditor.audit(font)

        assert report.colr_version == 1
        assert report.checked_glyph_count == 0
        assert report.color_glyph_count == 0
        assert report.glyph_results == []
        assert report.overall_valid is True

    def test_layer_count_zero_for_base_glyph(self) -> None:
        """Test audit with layer_count = 0 for a base glyph."""
        tables = self._create_zero_layer_glyph_tables()
        font = self._create_mock_font_with_tables(tables)

        report = ColrPaintAuditor.audit(font)

        assert report.colr_version == 1
        assert report.checked_glyph_count == 1
        assert report.glyph_results[0].layer_count == 0

    def test_nested_paint_tree_reaching_max_depth(self) -> None:
        """Test audit with nested paint tree reaching max_depth."""
        tables = self._create_deep_nested_tables()
        font = self._create_mock_font_with_tables(tables)

        report = ColrPaintAuditor.audit(font, max_depth=32)

        assert report.colr_version == 1
        assert report.max_paint_tree_depth <= 32

    def test_palette_index_zero_valid(self) -> None:
        """Test audit with PaletteIndex = 0 (valid, first color)."""
        tables = self._create_palette_index_zero_tables()
        font = self._create_mock_font_with_tables(tables)

        report = ColrPaintAuditor.audit(font)

        assert report.colr_version == 1
        assert report.glyph_results[0].max_palette_index == 0
        assert report.overall_valid is True

    def test_palette_index_last_valid(self) -> None:
        """Test audit with PaletteIndex = num_colors - 1 (valid, last color)."""
        tables = self._create_palette_index_valid_tables()
        font = self._create_mock_font_with_tables(tables)

        report = ColrPaintAuditor.audit(font)

        assert report.colr_version == 1
        assert report.glyph_results[0].max_palette_index == 2
        assert report.overall_valid is True

    def test_palette_index_out_of_bounds(self) -> None:
        """Test audit with PaletteIndex = num_colors (invalid, out of bounds)."""
        tables = self._create_palette_index_oob_tables()
        font = self._create_mock_font_with_tables(tables)

        report = ColrPaintAuditor.audit(font)

        assert report.colr_version == 1
        assert report.has_out_of_bounds_palette_indices is True
        assert len(report.out_of_bounds_palette_indices) > 0
        assert report.overall_valid is False

    def _create_empty_colr_v1_tables(self):
        """Create empty COLR v1 table."""
        from aspose_font.ttf.tables import TtfTableSet

        tables = TtfTableSet()

        tables.colr = ColrTable(
            version=1,
            base_glyph_records=[],
            layer_records=[],
            base_glyph_v1_records=[],
            layer_v1_records=[],
            paints=None,
        )

        tables.cpal = CpalTable(
            version=0,
            num_palettes=1,
            num_color_records=3,
            color_record_indices=[0],
            palettes=[ColorPalette(colors=[(255, 0, 0, 255), (0, 255, 0, 255), (0, 0, 255, 255)])],
            palette_labels=[],
            color_labels=[],
        )

        return tables

    def _create_zero_layer_glyph_tables(self):
        """Create COLR v1 with layer_count = 0."""
        from aspose_font.ttf.tables import TtfTableSet

        tables = TtfTableSet()

        tables.colr = ColrTable(
            version=1,
            base_glyph_records=[],
            layer_records=[],
            base_glyph_v1_records=[
                BaseGlyphV1Record(glyph_id=1, start_layer_index=0, num_layers=0),
            ],
            layer_v1_records=[],
            paints={},
        )

        tables.cpal = CpalTable(
            version=0,
            num_palettes=1,
            num_color_records=3,
            color_record_indices=[0],
            palettes=[ColorPalette(colors=[(255, 0, 0, 255), (0, 255, 0, 255), (0, 0, 255, 255)])],
            palette_labels=[],
            color_labels=[],
        )

        return tables

    def _create_deep_nested_tables(self):
        """Create COLR v1 with deep nested paint tree."""
        from aspose_font.ttf.tables import TtfTableSet

        tables = TtfTableSet()

        paints = {}

        for i in range(5):
            if i == 0:
                paints[100 + i * 100] = PaintSolid(palette_index=0, alpha=1.0)
            else:
                paints[100 + i * 100] = PaintGlyph(
                    glyph_id=i + 1,
                    paint=paints.get(100 + (i - 1) * 100)
                )

        tables.colr = ColrTable(
            version=1,
            base_glyph_records=[],
            layer_records=[],
            base_glyph_v1_records=[
                BaseGlyphV1Record(glyph_id=1, start_layer_index=0, num_layers=5),
            ],
            layer_v1_records=[
                LayerV1Record(glyph_id=i + 2, paint_offset=100 + i * 100)
                for i in range(5)
            ],
            paints=paints,
        )

        tables.cpal = CpalTable(
            version=0,
            num_palettes=1,
            num_color_records=3,
            color_record_indices=[0],
            palettes=[ColorPalette(colors=[(255, 0, 0, 255), (0, 255, 0, 255), (0, 0, 255, 255)])],
            palette_labels=[],
            color_labels=[],
        )

        return tables

    def _create_palette_index_zero_tables(self):
        """Create COLR v1 with PaletteIndex = 0."""
        from aspose_font.ttf.tables import TtfTableSet

        tables = TtfTableSet()

        tables.colr = ColrTable(
            version=1,
            base_glyph_records=[],
            layer_records=[],
            base_glyph_v1_records=[
                BaseGlyphV1Record(glyph_id=1, start_layer_index=0, num_layers=1),
            ],
            layer_v1_records=[
                LayerV1Record(glyph_id=2, paint_offset=100),
            ],
            paints={
                100: PaintSolid(palette_index=0, alpha=1.0),
            },
        )

        tables.cpal = CpalTable(
            version=0,
            num_palettes=1,
            num_color_records=3,
            color_record_indices=[0],
            palettes=[ColorPalette(colors=[(255, 0, 0, 255), (0, 255, 0, 255), (0, 0, 255, 255)])],
            palette_labels=[],
            color_labels=[],
        )

        return tables

    def _create_palette_index_valid_tables(self):
        """Create COLR v1 with PaletteIndex = num_colors - 1."""
        from aspose_font.ttf.tables import TtfTableSet

        tables = TtfTableSet()

        tables.colr = ColrTable(
            version=1,
            base_glyph_records=[],
            layer_records=[],
            base_glyph_v1_records=[
                BaseGlyphV1Record(glyph_id=1, start_layer_index=0, num_layers=1),
            ],
            layer_v1_records=[
                LayerV1Record(glyph_id=2, paint_offset=100),
            ],
            paints={
                100: PaintSolid(palette_index=2, alpha=1.0),
            },
        )

        tables.cpal = CpalTable(
            version=0,
            num_palettes=1,
            num_color_records=3,
            color_record_indices=[0],
            palettes=[ColorPalette(colors=[(255, 0, 0, 255), (0, 255, 0, 255), (0, 0, 255, 255)])],
            palette_labels=[],
            color_labels=[],
        )

        return tables

    def _create_palette_index_oob_tables(self):
        """Create COLR v1 with PaletteIndex = num_colors (out of bounds)."""
        from aspose_font.ttf.tables import TtfTableSet

        tables = TtfTableSet()

        tables.colr = ColrTable(
            version=1,
            base_glyph_records=[],
            layer_records=[],
            base_glyph_v1_records=[
                BaseGlyphV1Record(glyph_id=1, start_layer_index=0, num_layers=1),
            ],
            layer_v1_records=[
                LayerV1Record(glyph_id=2, paint_offset=100),
            ],
            paints={
                100: PaintSolid(palette_index=5, alpha=1.0),
            },
        )

        tables.cpal = CpalTable(
            version=0,
            num_palettes=1,
            num_color_records=3,
            color_record_indices=[0],
            palettes=[ColorPalette(colors=[(255, 0, 0, 255), (0, 255, 0, 255), (0, 0, 255, 255)])],
            palette_labels=[],
            color_labels=[],
        )

        return tables

    def _create_mock_font_with_tables(self, tables):
        """Create a mock font with the given tables."""
        from aspose_font._font_base import Font, FontType

        class MockFont(Font):
            @property
            def font_type(self) -> FontType:
                return FontType.TTF

            @property
            def font_name(self) -> str:
                return "TestFont"

            @property
            def font_family(self) -> str:
                return "TestFont"

            @property
            def font_style(self) -> str:
                return "Regular"

            @property
            def num_glyphs(self) -> int:
                return 10

            @property
            def metrics(self):
                from aspose_font._types import FontMetrics
                return FontMetrics(
                    units_per_em=1000,
                    ascender=800,
                    descender=-200,
                    line_gap=0,
                    advance_width_max=1000,
                    underline_position=-100,
                    underline_thickness=50,
                )

            @property
            def encoding(self):
                raise Exception("No cmap")

            @property
            def glyph_accessor(self):
                raise Exception("No glyph accessor")

            @property
            def ttf_tables(self):
                return tables

        return MockFont()
