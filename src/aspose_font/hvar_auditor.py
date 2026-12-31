"""Pure-Python HVAR and gvar Phantom Point Consistency Analyzer."""

from __future__ import annotations

from dataclasses import dataclass
from math import sqrt
from typing import Optional

from aspose_font.ttf.font import TtfFont


@dataclass(slots=True, frozen=True)
class GlyphConsistencyResult:
    """Consistency check result for a single glyph."""

    glyph_id: int
    glyph_name: Optional[str]
    hmtx_advance: float
    hvar_advance_delta: float
    gvar_phantom_deltas: tuple[float, float, float, float]
    total_advance_drift: float
    is_consistent: bool
    discrepancy_reasons: list[str]


@dataclass(slots=True, frozen=True)
class HvarConsistencyReport:
    """Structured audit report for a font."""

    checked_glyph_count: int
    mismatched_glyph_ids: list[int]
    max_advance_drift: float
    max_phantom_drift: float
    overall_consistency_score: float
    glyph_results: list[GlyphConsistencyResult]


class HvarConsistencyAuditor:
    """Analyze consistency between HVAR, hmtx, and gvar phantom points."""

    @classmethod
    def audit(
        cls,
        font: TtfFont,
        tolerance: float = 2.0,
        coordinates: Optional[dict[str, float]] = None,
    ) -> HvarConsistencyReport:
        """
        Audit consistency of advance widths and phantom points.

        Args:
            font: TtfFont instance to audit
            tolerance: Acceptable delta difference (default: 2.0 font units)
            coordinates: Variation coordinates for HVAR evaluation (default: all zeros)

        Returns:
            HvarConsistencyReport with detailed findings
        """
        if tolerance < 0.0:
            tolerance = 0.0

        if coordinates is None:
            coordinates = {}

        hmtx = font.ttf_tables.hmtx
        hhea = font.ttf_tables.hhea

        if hmtx is None or hhea is None:
            return HvarConsistencyReport(
                checked_glyph_count=0,
                mismatched_glyph_ids=[],
                max_advance_drift=0.0,
                max_phantom_drift=0.0,
                overall_consistency_score=-1.0,
                glyph_results=[],
            )

        hvar = font.ttf_tables.hvar if font.is_variable else None
        gvar = font.ttf_tables.gvar if font.is_variable else None

        glyf = font.ttf_tables.glyf

        hmtx_metrics = hmtx.metrics

        glyph_ids = list(range(min(len(hmtx_metrics), hhea.number_of_hmetrics)))

        if not glyph_ids:
            return HvarConsistencyReport(
                checked_glyph_count=0,
                mismatched_glyph_ids=[],
                max_advance_drift=0.0,
                max_phantom_drift=0.0,
                overall_consistency_score=1.0,
                glyph_results=[],
            )

        glyph_results: list[GlyphConsistencyResult] = []
        mismatched_glyph_ids: list[int] = []
        max_advance_drift = 0.0
        max_phantom_drift = 0.0
        consistent_count = 0

        for gid in glyph_ids:
            glyph_name = None
            if font.ttf_tables.post is not None:
                try:
                    glyph_name = font.ttf_tables.post.glyph_name(gid)
                except Exception:
                    pass

            hmtx_advance = 0.0
            if gid < len(hmtx_metrics):
                hmtx_advance = hmtx_metrics[gid].advance_width

            hvar_advance_delta = 0.0
            hvar_missing = False
            gvar_missing = False
            gvar_phantom_deltas = (0.0, 0.0, 0.0, 0.0)

            if hvar is not None:
                try:
                    hvar_advance_delta = hvar.advance_width_delta(gid, coordinates)
                except Exception:
                    hvar_missing = True
            else:
                hvar_missing = True

            if gvar is not None and glyf is not None:
                try:
                    point_count = cls._get_glyph_point_count(glyf, gid)
                    variations = gvar.glyph_variations(gid, point_count + 4)

                    total_deltas = [0.0, 0.0, 0.0, 0.0]
                    for variation in variations:
                        for peak_tag, peak_val in variation.peak_coords.items():
                            normalized_peak = coordinates.get(peak_tag, 0.0)
                            scalar = cls._calculate_variation_scalar(normalized_peak, peak_val)
                            if scalar > 0.0:
                                for delta_idx, (dx, dy) in enumerate(variation.deltas[:4]):
                                    if delta_idx == 0:
                                        total_deltas[0] += dx * scalar
                                    elif delta_idx == 1:
                                        total_deltas[2] += dx * scalar
                                    elif delta_idx == 2:
                                        total_deltas[1] += dy * scalar
                                    elif delta_idx == 3:
                                        total_deltas[3] += dy * scalar

                    gvar_phantom_deltas = (
                        total_deltas[0],
                        total_deltas[1],
                        total_deltas[2],
                        total_deltas[3],
                    )
                except Exception:
                    gvar_missing = True
            else:
                gvar_missing = True

            total_advance_drift = abs(hvar_advance_delta)

            phantom_delta_sum_sq = sum(d * d for d in gvar_phantom_deltas)
            phantom_drift = sqrt(phantom_delta_sum_sq) if phantom_delta_sum_sq > 0 else 0.0

            is_consistent = (total_advance_drift <= tolerance) and (phantom_drift <= tolerance)

            reasons: list[str] = []
            if total_advance_drift > tolerance:
                reasons.append("advance_drift_exceeds_tolerance")
            if phantom_drift > tolerance:
                reasons.append("phantom_drift_exceeds_tolerance")
            if hvar_missing:
                reasons.append("hvar_missing")
            if gvar_missing:
                reasons.append("gvar_missing")

            if not is_consistent:
                mismatched_glyph_ids.append(gid)
            else:
                consistent_count += 1

            max_advance_drift = max(max_advance_drift, total_advance_drift)
            max_phantom_drift = max(max_phantom_drift, phantom_drift)

            glyph_results.append(
                GlyphConsistencyResult(
                    glyph_id=gid,
                    glyph_name=glyph_name,
                    hmtx_advance=hmtx_advance,
                    hvar_advance_delta=hvar_advance_delta,
                    gvar_phantom_deltas=gvar_phantom_deltas,
                    total_advance_drift=total_advance_drift,
                    is_consistent=is_consistent,
                    discrepancy_reasons=reasons,
                )
            )

        checked_glyph_count = len(glyph_results)
        overall_consistency_score = (
            consistent_count / checked_glyph_count if checked_glyph_count > 0 else 1.0
        )

        return HvarConsistencyReport(
            checked_glyph_count=checked_glyph_count,
            mismatched_glyph_ids=mismatched_glyph_ids,
            max_advance_drift=max_advance_drift,
            max_phantom_drift=max_phantom_drift,
            overall_consistency_score=overall_consistency_score,
            glyph_results=glyph_results,
        )

    @staticmethod
    def _get_glyph_point_count(glyf: object, gid: int) -> int:
        """Get the point count for a glyph from its glyf data."""
        if hasattr(glyf, "get_point_count"):
            try:
                return glyf.get_point_count(gid)
            except Exception:
                pass

        raw_bytes = None
        if hasattr(glyf, "get_glyph_bytes"):
            try:
                raw_bytes = glyf.get_glyph_bytes(gid)
            except Exception:
                pass

        if raw_bytes is None and hasattr(glyf, "_glyphs"):
            try:
                raw_bytes = glyf._glyphs[gid]
            except Exception:
                pass

        if raw_bytes is None and hasattr(glyf, "data"):
            try:
                raw_bytes = glyf.data.get_glyph_bytes(gid)
            except Exception:
                pass

        if raw_bytes is not None and len(raw_bytes) >= 10:
            contour_count = int.from_bytes(raw_bytes[:2], "big", signed=True)
            if contour_count > 0:
                return _count_points_in_simple_glyph_impl(raw_bytes)

        return 0

    @staticmethod
    def _calculate_variation_scalar(coordinate: float, peak: float) -> float:
        """Calculate variation scalar for a single axis."""
        if peak == 0.0:
            return 1.0
        if coordinate == peak:
            return 1.0

        if coordinate <= min(0.0, peak) or coordinate >= max(0.0, peak):
            if coordinate == 0.0 == peak:
                return 1.0
            return 0.0

        if coordinate < peak:
            denom = peak - 0.0
            if denom == 0.0:
                return 0.0
            return (coordinate - 0.0) / denom

        denom = 0.0 - peak
        if denom == 0.0:
            return 0.0
        return (0.0 - coordinate) / denom


def _count_points_in_simple_glyph_impl(raw: bytes) -> int:
    """Count contour points in a simple glyf glyph."""
    end_pts = []
    pos = 10
    while pos + 1 <= len(raw):
        end_pt = int.from_bytes(raw[pos : pos + 2], "big")
        end_pts.append(end_pt)
        pos += 2
        if pos > len(raw):
            break

    if end_pts:
        return end_pts[-1] + 1

    return 0
