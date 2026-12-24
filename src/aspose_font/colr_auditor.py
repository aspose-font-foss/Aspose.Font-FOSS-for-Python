"""Pure-Python COLR Paint Tree and Layer Depth Analyzer."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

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
    PaintRadialGradient,
    PaintRotate,
    PaintScale,
    PaintSkew,
    PaintSolid,
    PaintTransform,
    PaintTranslate,
)
from aspose_font.ttf.tables.cpal import CpalTable


@dataclass(slots=True, frozen=True)
class PaintNode:
    """Node in the COLR paint tree with depth tracking."""

    paint_type: int
    paint_offset: int
    depth: int
    child_paint_offsets: list[int]


@dataclass(slots=True, frozen=True)
class GlyphAuditResult:
    """Audit result for a single base glyph."""

    glyph_id: int
    glyph_name: Optional[str]
    layer_count: int
    paint_tree_depth: int
    has_gradient: bool
    has_transform: bool
    has_nested_layers: bool
    max_palette_index: int
    is_valid: bool
    issues: list[str]


@dataclass(slots=True, frozen=True)
class ColrAuditReport:
    """Structured audit report for a font."""

    colr_version: int | None
    checked_glyph_count: int
    color_glyph_count: int
    glyph_results: list[GlyphAuditResult]
    max_layer_per_glyph: int
    max_paint_tree_depth: int
    total_paint_nodes: int
    has_out_of_bounds_palette_indices: bool
    out_of_bounds_palette_indices: list[int]
    overall_valid: bool


class ColrPaintAuditor:
    """Audit COLR v0/v1 paint tree structure and layer counts."""

    DEFAULT_MAX_DEPTH: int = 32

    @classmethod
    def audit(
        cls,
        font: TtfFont,
        max_depth: int = DEFAULT_MAX_DEPTH,
    ) -> ColrAuditReport:
        """
        Audit COLR table paint tree depth and layer counts.

        Args:
            font: TtfFont instance to audit
            max_depth: Maximum allowed paint tree nesting depth (default: 32)

        Returns:
            ColrAuditReport with glyph-level and font-level findings

        Notes:
            - Non-color fonts (no COLR/CPAL) are handled gracefully with empty results
            - Paint tree depth counts recursive paint node traversal (Glyph/Transform/Translate/Scale/Rotate/Skew)
            - Layer count is the number of layers per base glyph (from BaseGlyphV1Record.num_layers or COLR v0 LayerRecord)
        """
        if max_depth <= 0:
            max_depth = cls.DEFAULT_MAX_DEPTH

        colr: ColrTable | None = font.ttf_tables.colr
        cpal: CpalTable | None = font.ttf_tables.cpal

        if colr is None or colr.version is None:
            return ColrAuditReport(
                colr_version=None,
                checked_glyph_count=0,
                color_glyph_count=0,
                glyph_results=[],
                max_layer_per_glyph=0,
                max_paint_tree_depth=0,
                total_paint_nodes=0,
                has_out_of_bounds_palette_indices=False,
                out_of_bounds_palette_indices=[],
                overall_valid=True,
            )

        if colr.version == 0:
            return cls._audit_colr_v0(font, colr, cpal, max_depth)
        else:
            return cls._audit_colr_v1(font, colr, cpal, max_depth)

    @classmethod
    def _audit_colr_v0(
        cls,
        font: TtfFont,
        colr: ColrTable,
        cpal: CpalTable | None,
        max_depth: int,
    ) -> ColrAuditReport:
        """Audit COLR v0 table."""
        glyph_results: list[GlyphAuditResult] = []
        allPaintOffsets: set[int] = set()
        max_layer_count = 0
        max_depth_found = 0
        total_paint_nodes = 0
        out_of_bounds_indices: list[int] = []

        for base_record in colr.base_glyph_records:
            result = cls._scan_glyph_paints_v0(
                font, base_record, colr.layer_records, colr, cpal, max_depth, allPaintOffsets
            )
            glyph_results.append(result)
            max_layer_count = max(max_layer_count, result.layer_count)
            max_depth_found = max(max_depth_found, result.paint_tree_depth)
            total_paint_nodes += cls._count_nodes_in_glyph_v0(base_record, colr.layer_records)
            if result.max_palette_index >= 0 and cpal is not None:
                for idx in range(result.max_palette_index + 1):
                    if idx >= cpal.num_color_records:
                        if idx not in out_of_bounds_indices:
                            out_of_bounds_indices.append(idx)

        color_glyph_count = len(glyph_results)
        checked_glyph_count = color_glyph_count

        has_out_of_bounds = len(out_of_bounds_indices) > 0

        return ColrAuditReport(
            colr_version=colr.version,
            checked_glyph_count=checked_glyph_count,
            color_glyph_count=color_glyph_count,
            glyph_results=glyph_results,
            max_layer_per_glyph=max_layer_count,
            max_paint_tree_depth=max_depth_found,
            total_paint_nodes=total_paint_nodes,
            has_out_of_bounds_palette_indices=has_out_of_bounds,
            out_of_bounds_palette_indices=out_of_bounds_indices,
            overall_valid=not has_out_of_bounds,
        )

    @classmethod
    def _audit_colr_v1(
        cls,
        font: TtfFont,
        colr: ColrTable,
        cpal: CpalTable | None,
        max_depth: int,
    ) -> ColrAuditReport:
        """Audit COLR v1 table."""
        glyph_results: list[GlyphAuditResult] = []
        allPaintOffsets: set[int] = set()
        max_layer_count = 0
        max_depth_found = 0
        total_paint_nodes = 0
        out_of_bounds_indices: list[int] = []

        if colr.base_glyph_v1_records is None or colr.layer_v1_records is None or colr.paints is None:
            return ColrAuditReport(
                colr_version=colr.version,
                checked_glyph_count=0,
                color_glyph_count=0,
                glyph_results=[],
                max_layer_per_glyph=0,
                max_paint_tree_depth=0,
                total_paint_nodes=0,
                has_out_of_bounds_palette_indices=False,
                out_of_bounds_palette_indices=[],
                overall_valid=True,
            )

        for base_record in colr.base_glyph_v1_records:
            result = cls._scan_glyph_paints_v1(
                font, base_record, colr.layer_v1_records, colr.paints, cpal, max_depth, allPaintOffsets
            )
            glyph_results.append(result)
            max_layer_count = max(max_layer_count, result.layer_count)
            max_depth_found = max(max_depth_found, result.paint_tree_depth)
            total_paint_nodes += cls._count_nodes_in_glyph_v1(base_record, colr.layer_v1_records, colr.paints, max_depth, 0)
            if result.max_palette_index >= 0 and cpal is not None:
                for idx in range(result.max_palette_index + 1):
                    if idx >= cpal.num_color_records:
                        if idx not in out_of_bounds_indices:
                            out_of_bounds_indices.append(idx)

        color_glyph_count = len(glyph_results)
        checked_glyph_count = color_glyph_count

        has_out_of_bounds = len(out_of_bounds_indices) > 0

        return ColrAuditReport(
            colr_version=colr.version,
            checked_glyph_count=checked_glyph_count,
            color_glyph_count=color_glyph_count,
            glyph_results=glyph_results,
            max_layer_per_glyph=max_layer_count,
            max_paint_tree_depth=max_depth_found,
            total_paint_nodes=total_paint_nodes,
            has_out_of_bounds_palette_indices=has_out_of_bounds,
            out_of_bounds_palette_indices=out_of_bounds_indices,
            overall_valid=not has_out_of_bounds,
        )

    @classmethod
    def _count_nodes_in_glyph_v0(
        cls, base_record: BaseGlyphRecord, layer_records: list[LayerRecord]
    ) -> int:
        count = 0
        start_idx = base_record.layer_offset
        for i in range(start_idx, len(layer_records)):
            if layer_records[i].glyph_id != base_record.glyph_id:
                break
            count += 1
        return count

    @classmethod
    def _count_nodes_in_glyph_v1(
        cls,
        base_record: BaseGlyphV1Record,
        layer_records: list[LayerV1Record],
        paints: dict[int, object],
        max_depth: int,
        current_depth: int,
    ) -> int:
        if current_depth > max_depth:
            return 0

        count = 0
        start_idx = base_record.start_layer_index
        end_idx = start_idx + base_record.num_layers

        for i in range(start_idx, end_idx):
            if i >= len(layer_records):
                break
            layer = layer_records[i]
            paint_offset = layer.paint_offset
            if paint_offset in paints:
                paint = paints[paint_offset]
                count += 1
                if isinstance(paint, (PaintGlyph, PaintTransform, PaintTranslate, PaintScale, PaintRotate, PaintSkew)):
                    nested = cls._get_nested_paint_from_transform(paint)
                    if nested is not None:
                        count += cls._count_nodes_in_glyph_v1_nested(
                            nested, paints, max_depth, current_depth + 1
                        )
                elif isinstance(paint, PaintColrLayers):
                    count += cls._count_nodes_in_glyph_v1_nested_colr_layers(
                        paint, layer_records, paints, max_depth, current_depth + 1
                    )
                elif isinstance(paint, (PaintLinearGradient, PaintRadialGradient)):
                    if paint.paint is not None:
                        count += cls._count_nodes_in_glyph_v1_nested(paint.paint, paints, max_depth, current_depth + 1)

        return count

    @classmethod
    def _count_nodes_in_glyph_v1_nested(
        cls, paint: object, paints: dict[int, object], max_depth: int, current_depth: int
    ) -> int:
        if current_depth > max_depth:
            return 0

        count = 0
        paint_type = cls._get_paint_type(paint)

        if paint_type == 3:
            glyph_paint = paint
            count += 1
            nested = cls._get_nested_paint_from_transform(glyph_paint)
            if nested is not None:
                count += cls._count_nodes_in_glyph_v1_nested(
                    nested, paints, max_depth, current_depth + 1
                )
        elif paint_type == 5:
            transform_paint = paint
            count += 1
            nested = cls._get_nested_paint_from_transform(transform_paint)
            if nested is not None:
                count += cls._count_nodes_in_glyph_v1_nested(
                    nested, paints, max_depth, current_depth + 1
                )
        elif paint_type == 6:
            translate_paint = paint
            count += 1
            nested = cls._get_nested_paint_from_transform(translate_paint)
            if nested is not None:
                count += cls._count_nodes_in_glyph_v1_nested(
                    nested, paints, max_depth, current_depth + 1
                )
        elif paint_type == 7:
            scale_paint = paint
            count += 1
            nested = cls._get_nested_paint_from_transform(scale_paint)
            if nested is not None:
                count += cls._count_nodes_in_glyph_v1_nested(
                    nested, paints, max_depth, current_depth + 1
                )
        elif paint_type == 8:
            rotate_paint = paint
            count += 1
            nested = cls._get_nested_paint_from_transform(rotate_paint)
            if nested is not None:
                count += cls._count_nodes_in_glyph_v1_nested(
                    nested, paints, max_depth, current_depth + 1
                )
        elif paint_type == 9:
            skew_paint = paint
            count += 1
            nested = cls._get_nested_paint_from_transform(skew_paint)
            if nested is not None:
                count += cls._count_nodes_in_glyph_v1_nested(
                    nested, paints, max_depth, current_depth + 1
                )
        elif paint_type == 4:
            count += 1

        return count

    @classmethod
    def _count_nodes_in_glyph_v1_nested_colr_layers(
        cls,
        colr_layers: PaintColrLayers,
        layer_records: list[LayerV1Record],
        paints: dict[int, object],
        max_depth: int,
        current_depth: int,
    ) -> int:
        if current_depth > max_depth:
            return 0

        count = 0
        start_idx = colr_layers.start_layer_index
        end_idx = start_idx + colr_layers.num_layers

        for i in range(start_idx, end_idx):
            if i >= len(layer_records):
                break
            layer = layer_records[i]
            paint_offset = layer.paint_offset
            if paint_offset in paints:
                paint = paints[paint_offset]
                count += 1
                paint_type = cls._get_paint_type(paint)
                if paint_type in (3, 5, 6, 7, 8, 9):
                    nested = cls._get_nested_paint_from_transform(paint)
                    if nested is not None:
                        count += cls._count_nodes_in_glyph_v1_nested(
                            nested, paints, max_depth, current_depth + 1
                        )
                elif paint_type in (1, 2):
                    if paint.paint is not None:
                        count += cls._count_nodes_in_glyph_v1_nested(
                            paint.paint, paints, max_depth, current_depth + 1
                        )

        return count

    @classmethod
    def _get_paint_type(cls, paint: object) -> int:
        if isinstance(paint, PaintSolid):
            return 0
        elif isinstance(paint, PaintLinearGradient):
            return 1
        elif isinstance(paint, PaintRadialGradient):
            return 2
        elif isinstance(paint, PaintGlyph):
            return 3
        elif isinstance(paint, PaintColrLayers):
            return 4
        elif isinstance(paint, PaintTransform):
            return 5
        elif isinstance(paint, PaintTranslate):
            return 6
        elif isinstance(paint, PaintScale):
            return 7
        elif isinstance(paint, PaintRotate):
            return 8
        elif isinstance(paint, PaintSkew):
            return 9
        return -1

    @classmethod
    def _get_nested_paint_from_transform(cls, paint: object) -> object | None:
        if isinstance(paint, PaintGlyph):
            return paint.paint
        elif isinstance(paint, PaintTransform):
            return paint.paint
        elif isinstance(paint, PaintTranslate):
            return paint.paint
        elif isinstance(paint, PaintScale):
            return paint.paint
        elif isinstance(paint, PaintRotate):
            return paint.paint
        elif isinstance(paint, PaintSkew):
            return paint.paint
        return None

    @classmethod
    def _scan_glyph_paints_v0(
        cls,
        font: TtfFont,
        base_record: BaseGlyphRecord,
        layer_records: list[LayerRecord],
        colr: ColrTable,
        cpal: CpalTable | None,
        max_depth: int,
        allPaintOffsets: set[int],
    ) -> GlyphAuditResult:
        glyph_name = None
        if font.ttf_tables.post is not None:
            try:
                glyph_name = font.ttf_tables.post.glyph_name(base_record.glyph_id)
            except Exception:
                pass

        start_idx = base_record.layer_offset
        layer_count = 0
        max_palette_index = -1
        has_gradient = False
        has_transform = False
        has_nested_layers = False
        issues: list[str] = []

        for i in range(start_idx, len(layer_records)):
            if layer_records[i].glyph_id != base_record.glyph_id:
                break
            layer_count += 1
            color_index = layer_records[i].color_index

            if cpal is not None and color_index >= cpal.num_color_records:
                if color_index not in [ord for ord in issues if "out_of_bounds" in ord]:
                    issues.append(f"layer_{i}_palette_index_{color_index}_out_of_bounds")

            if max_palette_index < color_index:
                max_palette_index = color_index

        max_depth_found = 0

        return GlyphAuditResult(
            glyph_id=base_record.glyph_id,
            glyph_name=glyph_name,
            layer_count=layer_count,
            paint_tree_depth=max_depth_found,
            has_gradient=has_gradient,
            has_transform=has_transform,
            has_nested_layers=has_nested_layers,
            max_palette_index=max_palette_index,
            is_valid=len(issues) == 0,
            issues=issues,
        )

    @classmethod
    def _scan_glyph_paints_v1(
        cls,
        font: TtfFont,
        base_record: BaseGlyphV1Record,
        layer_records: list[LayerV1Record],
        paints: dict[int, object],
        cpal: CpalTable | None,
        max_depth: int,
        allPaintOffsets: set[int],
    ) -> GlyphAuditResult:
        glyph_name = None
        if font.ttf_tables.post is not None:
            try:
                glyph_name = font.ttf_tables.post.glyph_name(base_record.glyph_id)
            except Exception:
                pass

        layer_count = base_record.num_layers
        max_palette_index = -1
        has_gradient = False
        has_transform = False
        has_nested_layers = False
        issues: list[str] = []

        start_idx = base_record.start_layer_index
        end_idx = start_idx + layer_count

        for i in range(start_idx, end_idx):
            if i >= len(layer_records):
                break
            layer = layer_records[i]
            paint_offset = layer.paint_offset
            allPaintOffsets.add(paint_offset)

            if paint_offset not in paints:
                continue

            paint = paints[paint_offset]
            paint_type = cls._get_paint_type(paint)

            if paint_type == 0:
                solid = paint
                if cpal is not None and solid.palette_index >= cpal.num_color_records:
                    issues.append(f"layer_{i}_palette_index_{solid.palette_index}_out_of_bounds")
                if solid.palette_index > max_palette_index:
                    max_palette_index = solid.palette_index

            elif paint_type in (1, 2):
                has_gradient = True
                grad = paint
                if hasattr(grad, 'color_line_offset') and grad.color_line_offset > 0:
                    pass
                if grad.paint is not None:
                    nested_type = cls._get_paint_type(grad.paint)
                    if nested_type == 0:
                        nested_solid = grad.paint
                        if cpal is not None and nested_solid.palette_index >= cpal.num_color_records:
                            issues.append(f"layer_{i}_nested_palette_index_{nested_solid.palette_index}_out_of_bounds")
                        if nested_solid.palette_index > max_palette_index:
                            max_palette_index = nested_solid.palette_index

            elif paint_type == 3:
                glyph_paint = paint
                if glyph_paint.paint is not None:
                    nested_type = cls._get_paint_type(glyph_paint.paint)
                    if nested_type == 0:
                        nested_solid = glyph_paint.paint
                        if cpal is not None and nested_solid.palette_index >= cpal.num_color_records:
                            issues.append(f"layer_{i}_nested_palette_index_{nested_solid.palette_index}_out_of_bounds")
                        if nested_solid.palette_index > max_palette_index:
                            max_palette_index = nested_solid.palette_index
                    elif nested_type in (1, 2):
                        has_gradient = True
                        nested_grad = glyph_paint.paint
                        if hasattr(nested_grad, 'palette_index') and nested_grad.palette_index > max_palette_index:
                            max_palette_index = nested_grad.palette_index
                        if cpal is not None and hasattr(nested_grad, 'palette_index') and nested_grad.palette_index >= cpal.num_color_records:
                            issues.append(f"layer_{i}_nested_palette_index_{nested_grad.palette_index}_out_of_bounds")
                    elif nested_type in (5, 6, 7, 8, 9):
                        has_transform = True
                        nested = cls._get_nested_paint_from_transform(glyph_paint)
                        if nested is not None:
                            nested_type2 = cls._get_paint_type(nested)
                            if nested_type2 == 0:
                                nested_solid = nested
                                if cpal is not None and nested_solid.palette_index >= cpal.num_color_records:
                                    issues.append(f"layer_{i}_nested_palette_index_{nested_solid.palette_index}_out_of_bounds")
                                if nested_solid.palette_index > max_palette_index:
                                    max_palette_index = nested_solid.palette_index
                            elif nested_type2 in (1, 2):
                                has_gradient = True
                                nested_grad = nested
                                if hasattr(nested_grad, 'palette_index') and nested_grad.palette_index > max_palette_index:
                                    max_palette_index = nested_grad.palette_index
                                if cpal is not None and hasattr(nested_grad, 'palette_index') and nested_grad.palette_index >= cpal.num_color_records:
                                    issues.append(f"layer_{i}_nested_palette_index_{nested_grad.palette_index}_out_of_bounds")
                    elif nested_type == 4:
                        has_nested_layers = True

            elif paint_type in (5, 6, 7, 8, 9):
                has_transform = True
                nested = cls._get_nested_paint_from_transform(paint)
                if nested is not None:
                    nested_type = cls._get_paint_type(nested)
                    if nested_type == 0:
                        nested_solid = nested
                        if cpal is not None and nested_solid.palette_index >= cpal.num_color_records:
                            issues.append(f"layer_{i}_nested_palette_index_{nested_solid.palette_index}_out_of_bounds")
                        if nested_solid.palette_index > max_palette_index:
                            max_palette_index = nested_solid.palette_index
                    elif nested_type in (1, 2):
                        has_gradient = True
                        if hasattr(nested, 'palette_index') and nested.palette_index > max_palette_index:
                            max_palette_index = nested.palette_index
                        if cpal is not None and hasattr(nested, 'palette_index') and nested.palette_index >= cpal.num_color_records:
                            issues.append(f"layer_{i}_nested_palette_index_{nested.palette_index}_out_of_bounds")
                    elif nested_type == 4:
                        has_nested_layers = True
                    elif nested_type in (5, 6, 7, 8, 9):
                        nested2 = cls._get_nested_paint_from_transform(nested)
                        if nested2 is not None:
                            nested_type2 = cls._get_paint_type(nested2)
                            if nested_type2 == 0:
                                nested_solid = nested2
                                if cpal is not None and nested_solid.palette_index >= cpal.num_color_records:
                                    issues.append(f"layer_{i}_nested_palette_index_{nested_solid.palette_index}_out_of_bounds")
                                if nested_solid.palette_index > max_palette_index:
                                    max_palette_index = nested_solid.palette_index
                            elif nested_type2 in (1, 2):
                                has_gradient = True
                                if hasattr(nested2, 'palette_index') and nested2.palette_index > max_palette_index:
                                    max_palette_index = nested2.palette_index
                                if cpal is not None and hasattr(nested2, 'palette_index') and nested2.palette_index >= cpal.num_color_records:
                                    issues.append(f"layer_{i}_nested_palette_index_{nested2.palette_index}_out_of_bounds")

            elif paint_type == 4:
                has_nested_layers = True

        paint_tree_depth = cls._calculate_paint_tree_depth_v1(
            base_record, layer_records, paints, max_depth, 0
        )

        return GlyphAuditResult(
            glyph_id=base_record.glyph_id,
            glyph_name=glyph_name,
            layer_count=layer_count,
            paint_tree_depth=paint_tree_depth,
            has_gradient=has_gradient,
            has_transform=has_transform,
            has_nested_layers=has_nested_layers,
            max_palette_index=max_palette_index,
            is_valid=len(issues) == 0,
            issues=issues,
        )

    @classmethod
    def _calculate_paint_tree_depth_v1(
        cls,
        base_record: BaseGlyphV1Record,
        layer_records: list[LayerV1Record],
        paints: dict[int, object],
        max_depth: int,
        current_depth: int,
    ) -> int:
        if current_depth > max_depth:
            return max_depth

        start_idx = base_record.start_layer_index
        end_idx = start_idx + base_record.num_layers

        max_depth_found = current_depth

        for i in range(start_idx, end_idx):
            if i >= len(layer_records):
                break
            layer = layer_records[i]
            paint_offset = layer.paint_offset
            if paint_offset not in paints:
                continue

            paint = paints[paint_offset]
            paint_type = cls._get_paint_type(paint)

            if paint_type in (3, 5, 6, 7, 8, 9):
                nested = cls._get_nested_paint_from_transform(paint)
                if nested is not None:
                    nested_depth = cls._calculate_paint_tree_depth_v1_nested(
                        nested, paints, max_depth, current_depth + 1
                    )
                    max_depth_found = max(max_depth_found, nested_depth)
            elif paint_type == 4:
                colr_layers = paint
                nested_depth = cls._calculate_paint_tree_depth_v1_colr_layers(
                    colr_layers, layer_records, paints, max_depth, current_depth + 1
                )
                max_depth_found = max(max_depth_found, nested_depth)
            elif paint_type in (1, 2):
                if paint.paint is not None:
                    nested_depth = cls._calculate_paint_tree_depth_v1_nested(
                        paint.paint, paints, max_depth, current_depth + 1
                    )
                    max_depth_found = max(max_depth_found, nested_depth)

        return max_depth_found

    @classmethod
    def _calculate_paint_tree_depth_v1_nested(
        cls,
        paint: object,
        paints: dict[int, object],
        max_depth: int,
        current_depth: int,
    ) -> int:
        if current_depth > max_depth:
            return max_depth

        max_depth_found = current_depth
        paint_type = cls._get_paint_type(paint)

        if paint_type in (3, 5, 6, 7, 8, 9):
            nested = cls._get_nested_paint_from_transform(paint)
            if nested is not None:
                nested_depth = cls._calculate_paint_tree_depth_v1_nested(
                    nested, paints, max_depth, current_depth + 1
                )
                max_depth_found = max(max_depth_found, nested_depth)
        elif paint_type == 4:
            pass
        elif paint_type in (1, 2):
            if paint.paint is not None:
                nested_depth = cls._calculate_paint_tree_depth_v1_nested(
                    paint.paint, paints, max_depth, current_depth + 1
                )
                max_depth_found = max(max_depth_found, nested_depth)

        return max_depth_found

    @classmethod
    def _calculate_paint_tree_depth_v1_colr_layers(
        cls,
        colr_layers: PaintColrLayers,
        layer_records: list[LayerV1Record],
        paints: dict[int, object],
        max_depth: int,
        current_depth: int,
    ) -> int:
        if current_depth > max_depth:
            return max_depth

        max_depth_found = current_depth
        start_idx = colr_layers.start_layer_index
        end_idx = start_idx + colr_layers.num_layers

        for i in range(start_idx, end_idx):
            if i >= len(layer_records):
                break
            layer = layer_records[i]
            paint_offset = layer.paint_offset
            if paint_offset not in paints:
                continue

            paint = paints[paint_offset]
            paint_type = cls._get_paint_type(paint)

            if paint_type in (3, 5, 6, 7, 8, 9):
                nested = cls._get_nested_paint_from_transform(paint)
                if nested is not None:
                    nested_depth = cls._calculate_paint_tree_depth_v1_nested(
                        nested, paints, max_depth, current_depth + 1
                    )
                    max_depth_found = max(max_depth_found, nested_depth)
            elif paint_type in (1, 2):
                if paint.paint is not None:
                    nested_depth = cls._calculate_paint_tree_depth_v1_nested(
                        paint.paint, paints, max_depth, current_depth + 1
                    )
                    max_depth_found = max(max_depth_found, nested_depth)
            elif paint_type == 4:
                nested_depth = cls._calculate_paint_tree_depth_v1_colr_layers(
                    paint, layer_records, paints, max_depth, current_depth + 1
                )
                max_depth_found = max(max_depth_found, nested_depth)

        return max_depth_found
