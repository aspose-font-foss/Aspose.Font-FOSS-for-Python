"""Product-shaped font QA reports."""

from __future__ import annotations

import dataclasses
import html
import json
from collections.abc import Iterable
from pathlib import Path

from aspose_font._font_base import Font
from aspose_font._types import GlyphId
from aspose_font.axis_sampler import validate_interpolation
from aspose_font.bounds_audit import audit_head_maxp_bounds
from aspose_font.cff_auditor import cff_audit
from aspose_font.cmap_hygiene import CmapHygieneAnalyzer
from aspose_font.compatibility import CompatibilityChecker
from aspose_font.composite_auditor import CompositeAuditor
from aspose_font.feature_matrix import FontFeatureDiscoveryMatrix
from aspose_font.glyph_pruner import analyze as glyph_analyze
from aspose_font.hmtx_auditor import audit_hmtx_hhea
from aspose_font.name_auditor import NameTableAuditor
from aspose_font.outline_analyzer import OutlineComplexityAnalyzer
from aspose_font.panose_analyzer import PanoseAnalyzer
from aspose_font.preview import FontPreviewBuilder
from aspose_font.subsetter import FontSubsetter
from aspose_font.ttf.font import TtfFont
from aspose_font.ttf.glyph import TtfGlyphParser
from aspose_font.ttf.instructions import InstructionDisassembler
from aspose_font.ttf.tables.fvar import AxisRecord, NamedInstance
from aspose_font.v_metrics_auditor import VerticalMetricsAuditor
from aspose_font.variation_validator import DesignspaceValidator

_SCHEMA_VERSION = 1
_MISSING_SAMPLE_LIMIT = 12
_PACKAGE_JSON_NAME = "qa-report.json"
_PACKAGE_HTML_NAME = "qa-report.html"
_ASSETS_DIR_NAME = "assets"
_PACKAGE_MAIN_PREVIEW_NAME = "assets/preview_main.png"
_PACKAGE_AXES_PREVIEW_NAME = "assets/axes_chart.png"
_PACKAGE_INSTANCES_PREVIEW_NAME = "assets/instances_chart.png"
_PACKAGE_COVERAGE_PREVIEW_NAME = "assets/coverage_chart.png"
_DEFAULT_PACKAGE_PREVIEW_TEXT = "Font QA Preview"

_SEVERITY_BLOCKER = "blocker"
_SEVERITY_WARNING = "warning"
_SEVERITY_INFO = "info"

_SEVERITY_WEIGHTS = {
    _SEVERITY_BLOCKER: 25,
    _SEVERITY_WARNING: 10,
    _SEVERITY_INFO: 0,
}


@dataclasses.dataclass(frozen=True, slots=True)
class FontQaReport:
    """Structured QA report with JSON and HTML writers."""

    payload: dict[str, object]

    def to_dict(self) -> dict[str, object]:
        return dict(self.payload)

    def to_json(self, *, indent: int = 2, sort_keys: bool = True) -> str:
        return json.dumps(self.payload, indent=indent, sort_keys=sort_keys)

    def write_json(
        self,
        path: str | Path,
        *,
        indent: int = 2,
        sort_keys: bool = True,
    ) -> Path:
        output = Path(path)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(f"{self.to_json(indent=indent, sort_keys=sort_keys)}\n", encoding="utf-8")
        return output

    def write_html(
        self,
        path: str | Path,
        *,
        format: str = "html",
    ) -> Path:
        output = Path(path)
        output.parent.mkdir(parents=True, exist_ok=True)

        if format.lower() == "pdf":
            html_str = _build_html(self.payload)
            from aspose_font.preview import _convert_html_to_png, _convert_png_to_pdf
            png_data = _convert_html_to_png(html_str)
            output.write_bytes(_convert_png_to_pdf(png_data))
            return output

        output.write_text(_build_html(self.payload), encoding="utf-8")
        return output

    def write_pdf(self, path: str | Path) -> Path:
        """Write a concise PDF summary of the QA report."""
        output = Path(path)
        output.parent.mkdir(parents=True, exist_ok=True)
        pdf_data = _build_pdf_summary(self.payload)
        output.write_bytes(pdf_data)
        return output

    def write_markdown(self, path: str | Path) -> Path:
        """Write a concise markdown summary of the QA report."""
        output = Path(path)
        output.parent.mkdir(parents=True, exist_ok=True)
        markdown = _build_markdown_summary(self.payload)
        output.write_text(markdown, encoding="utf-8")
        return output


@dataclasses.dataclass(frozen=True, slots=True)
class FontQaPackage:
    """Paths and report data for a self-contained QA report package."""

    report: FontQaReport
    directory: Path
    json_path: Path
    html_path: Path
    preview_path: Path
    artifacts: list[dict[str, str]]
    compatibility: dict[str, object] | None = None
    delta_summary: dict[str, object] | None = None
    size_summary: dict[str, object] | None = None
    diff: dict[str, object] | None = None
    license_audit: dict[str, object] | None = None


class FontQaReporter:
    """Build first-slice QA reports from existing public font APIs."""

    @classmethod
    def build(
        cls,
        font: Font,
        *,
        source_label: str | None = None,
        presets: Iterable[str] = (),
        text: str = "",
        codepoints: Iterable[int] = (),
        ranges: Iterable[tuple[int, int] | range] = (),
        preferred_languages: str | tuple[str, ...] = "en",
        include_compatibility: bool = False,
        include_extras: bool = False,
        include_decision: bool = False,
        source_path: str | Path | None = None,
        designspace_path: str | Path | None = None,
        current_size: int | None = None,
        ci_fast_mode: bool = False,
        include_vertical_metrics: bool = True,
        ttc_raw_size: int | None = None,
        ttc_dedup_size: int | None = None,
        diff: dict[str, object] | None = None,
    ) -> FontQaReport:
        preset_tuple = tuple(str(value) for value in presets)
        codepoint_tuple = tuple(int(value) for value in codepoints)
        range_tuple = tuple(ranges)
        source_path_obj = Path(source_path) if source_path is not None else None

        identity = cls._identity(font, source_label=source_label)
        metrics = cls._metrics(font)
        variable = cls._variable(font, preferred_languages=preferred_languages)
        coverage = cls._coverage(
            font,
            presets=preset_tuple,
            text=text,
            codepoints=codepoint_tuple,
            ranges=range_tuple,
        )
        compatibility = cls._build_compatibility_report(font, codepoints=codepoint_tuple, include_compatibility=include_compatibility)
        size_artifacts = cls._build_size_artifacts(font, source_path=source_path_obj, current_size=current_size)
        delta_summary = None
        if include_extras and isinstance(font, TtfFont) and font.is_variable and not ci_fast_mode:
            from aspose_font.delta import DeltaInspector
            delta_report = DeltaInspector.inspect_variable_text(
                font,
                text="H",
                coordinates=None,
            )
            delta_summary = delta_report.to_dict() if delta_report else None
        # Designspace validation integration
        designspace_validation = None
        if designspace_path is not None:
            validator = DesignspaceValidator()
            result = validator.validate(str(designspace_path))
            designspace_validation = {
                "errors": result.errors,
                "warnings": result.warnings,
                "is_valid": result.is_valid(),
            }
        warnings, stat_integrity, localization, hinting, integrity_audits, head_maxp_audit, sfnt_integrity, unreachable_glyph_audit = cls._warnings(font, coverage=coverage, source_path=source_path, ci_fast_mode=ci_fast_mode)
        if not ci_fast_mode and include_vertical_metrics:
            vertical_metrics = cls._check_vertical_metrics_audit(font)
        else:
            vertical_metrics = {
                "status": "valid",
                "issue_count": 0,
                "blocker_count": 0,
                "warning_count": 0,
                "issues": [],
            }
        horizontal_metrics = cls._check_horizontal_metrics_audit(font)
        cmap_hygiene = cls._check_cmap_hygiene(font)
        name_table_audit = cls._check_name_table_audit(font)
        outline_complexity = cls.audit_outline_complexity(font)
        style_linking_ribbi = cls.audit_style_linking_ribbi(font)
        cff_integrity_audit = cls.audit_cff_integrity(font)
        fvar_instance_audit = cls.audit_fvar_instances(font)
        panose_audit = cls.audit_panose(font)
        kerning_parity_audit = cls.audit_kerning_parity(font)
        composite_integrity = cls.audit_composite_integrity(font)
        interpolation_issues = cls._check_interpolation_issues(font)
        next_actions = cls._next_actions(font, coverage=coverage, warnings=warnings, compatibility=compatibility)
        readiness = _build_readiness(warnings)

        decision = None
        if include_decision:
            is_variable = isinstance(font, TtfFont) and font.is_variable
            if is_variable:
                decision = {
                    "recommended_action": "live",
                    "rationale": [
                        "Variable font with variable axes detected",
                        "Output supports variable axes for responsive typography",
                    ],
                }
            else:
                decision = {
                    "recommended_action": "static_fallback",
                    "rationale": [
                        "Static font or no variable axes available",
                        "Fallback to static export for maximum compatibility",
                    ],
                }

        features = FontFeatureDiscoveryMatrix().discover(font)
        hinting_profile = cls._build_hinting_profile(font) if not ci_fast_mode else {
            "complexity": "none",
            "total_instructions": 0,
            "max_per_glyph_instructions": 0,
            "fpgm_instructions": 0,
            "prep_instructions": 0,
            "glyf_instructions": 0,
            "fpgm_byte_size": 0,
            "prep_byte_size": 0,
            "instruction_categories": {},
        }

        telemetry: dict[str, object] = {}
        if ttc_raw_size is not None and ttc_dedup_size is not None:
            telemetry["ttc_raw_size"] = ttc_raw_size
            telemetry["ttc_dedup_size"] = ttc_dedup_size
            if ttc_raw_size > 0:
                dedup_savings = (ttc_raw_size - ttc_dedup_size) / ttc_raw_size * 100
                telemetry["ttc_dedup_savings_percent"] = round(dedup_savings, 2)
            else:
                telemetry["ttc_dedup_savings_percent"] = 0.0

        return FontQaReport(
            {
                "kind": "font_qa_report",
                "schema_version": _SCHEMA_VERSION,
                "identity": identity,
                "metrics": metrics,
                "variable": variable,
                "coverage": coverage,
                "compatibility": compatibility,
                "delta_summary": delta_summary,
                "size_summary": size_artifacts,
                "size_artifacts": size_artifacts,
                "designspace_validation": designspace_validation,
                "warnings": warnings,
                "stat_integrity": stat_integrity,
                "localization": localization,
                "hinting": hinting,
                "hinting_profile": hinting_profile,
                "integrity_audits": integrity_audits,
                "vertical_metrics_audit": vertical_metrics,
                "horizontal_metrics_audit": horizontal_metrics,
                "cmap_hygiene": cmap_hygiene,
                "name_table_audit": name_table_audit,
                "head_maxp_audit": head_maxp_audit,
                "license_audit": cls._check_license_audit(font),
                 "outline_complexity": outline_complexity,
                 "style_linking_ribbi_audit": style_linking_ribbi,
                 "cff_integrity_audit": cff_integrity_audit,
                 "fvar_instance_audit": fvar_instance_audit,
                "panose_audit": panose_audit,
                "kerning_parity_audit": kerning_parity_audit,
                "composite_integrity": composite_integrity,
                "interpolation_issues": interpolation_issues,
                "sfnt_integrity_audit": sfnt_integrity,
                "unreachable_glyph_audit": unreachable_glyph_audit,
                "readiness": readiness,
                "next_actions": next_actions,
                "decision": decision,
                "features": features,
                "telemetry": telemetry if telemetry else None,
                "diff": diff,
            }
        )

    @classmethod
    def build_package(
        cls,
        font: Font,
        output_dir: str | Path,
        *,
        source_label: str | None = None,
        presets: Iterable[str] = (),
        text: str = "",
        codepoints: Iterable[int] = (),
        ranges: Iterable[tuple[int, int] | range] = (),
        preferred_languages: str | tuple[str, ...] = "en",
        preview_text: str | None = None,
        preview_instance_name: str | None = None,
        include_compatibility: bool = False,
        include_extras: bool = False,
        include_decision: bool = False,
        source_path: str | Path | None = None,
        designspace_path: str | Path | None = None,
        current_size: int | None = None,
        ci_fast_mode: bool = False,
        include_vertical_metrics: bool = True,
        ttc_raw_size: int | None = None,
        ttc_dedup_size: int | None = None,
        diff: dict[str, object] | None = None,
    ) -> FontQaPackage:
        report = cls.build(
            font,
            source_label=source_label,
            presets=presets,
            text=text,
            codepoints=codepoints,
            ranges=ranges,
            preferred_languages=preferred_languages,
            include_compatibility=include_compatibility,
            include_extras=include_extras,
            include_decision=include_decision,
            source_path=source_path,
            designspace_path=designspace_path,
            current_size=current_size,
            ci_fast_mode=ci_fast_mode,
            include_vertical_metrics=include_vertical_metrics,
            ttc_raw_size=ttc_raw_size,
            ttc_dedup_size=ttc_dedup_size,
            diff=diff,
        )
        compatibility = report.payload.get("compatibility")
        delta_summary = report.payload.get("delta_summary")
        size_summary = report.payload.get("size_summary")
        diff_summary = report.payload.get("diff")
        directory = Path(output_dir)
        directory.mkdir(parents=True, exist_ok=True)
        assets_dir = directory / _ASSETS_DIR_NAME
        assets_dir.mkdir(exist_ok=True)

        preview_text_val = preview_text if preview_text is not None else text or _DEFAULT_PACKAGE_PREVIEW_TEXT
        if ci_fast_mode:
            preview_main = FontPreviewBuilder.build(
                font,
                text="H",
                size=1.0,
                color=(17, 17, 17),
                background=(255, 253, 248),
                padding=0,
                antialias=False,
                file_stem="preview_main",
            )
            preview_main_path = preview_main.write_to(assets_dir / "preview_main.png")
            axes_preview_path = None
            instances_preview_path = None
            coverage_preview_path = None
        else:
            preview_main = FontPreviewBuilder.build(
                font,
                text=preview_text_val,
                file_stem="preview_main",
                instance_name=preview_instance_name,
                output_format="png",
            )
            preview_main_path = preview_main.write_to(assets_dir / "preview_main.png")

            axes_preview_path: Path | None = None
            if isinstance(font, TtfFont) and font.is_variable:
                axes_preview = FontPreviewBuilder.build(
                    font,
                    text=_build_axes_summary_text(font),
                    file_stem="axes_chart",
                    instance_name=None,
                    output_format="png",
                )
                axes_preview_path = axes_preview.write_to(assets_dir / "axes_chart.png")

            instances_preview_path: Path | None = None
            if isinstance(font, TtfFont) and font.is_variable and font.variable_instances:
                instances_preview = FontPreviewBuilder.build(
                    font,
                    text=_build_instances_summary_text(font),
                    file_stem="instances_chart",
                    instance_name=None,
                    output_format="png",
                )
                instances_preview_path = instances_preview.write_to(assets_dir / "instances_chart.png")

            coverage_preview_path: Path | None = None
            if report.payload.get("coverage") is not None:
                coverage_preview = FontPreviewBuilder.build(
                    font,
                    text=_build_coverage_summary_text(font, report.payload.get("coverage", {})),
                    file_stem="coverage_chart",
                    instance_name=None,
                    output_format="png",
                )
                coverage_preview_path = coverage_preview.write_to(assets_dir / "coverage_chart.png")

        artifacts = [
            {
                "kind": "json",
                "label": "QA report JSON",
                "path": _PACKAGE_JSON_NAME,
                "media_type": "application/json",
            },
            {
                "kind": "html",
                "label": "QA report HTML",
                "path": _PACKAGE_HTML_NAME,
                "media_type": "text/html",
            },
            {
                "kind": "preview",
                "label": "Main preview image",
                "path": _PACKAGE_MAIN_PREVIEW_NAME,
                "media_type": preview_main.media_type,
            },
        ]

        if axes_preview_path is not None:
            artifacts.append({
                "kind": "preview",
                "label": "Variable axes summary",
                "path": _PACKAGE_AXES_PREVIEW_NAME,
                "media_type": "image/png",
            })

        if instances_preview_path is not None:
            artifacts.append({
                "kind": "preview",
                "label": "Named instances summary",
                "path": _PACKAGE_INSTANCES_PREVIEW_NAME,
                "media_type": "image/png",
            })

        if coverage_preview_path is not None:
            artifacts.append({
                "kind": "preview",
                "label": "Web coverage summary",
                "path": _PACKAGE_COVERAGE_PREVIEW_NAME,
                "media_type": "image/png",
            })

        json_path = directory / _PACKAGE_JSON_NAME
        html_path = directory / _PACKAGE_HTML_NAME

        if include_compatibility and compatibility is not None:
            compatibility_path = directory / "compatibility.json"
            compatibility_json = json.dumps(compatibility, indent=2, sort_keys=True) + "\n"
            compatibility_path.write_text(compatibility_json, encoding="utf-8")
            artifacts.append({
                "kind": "compatibility",
                "label": "Compatibility report",
                "path": "compatibility.json",
                "media_type": "application/json",
            })

        payload = report.to_dict()
        payload["artifacts"] = artifacts
        packaged_report = FontQaReport(payload)
        packaged_report.write_json(json_path)
        packaged_report.write_html(html_path)
        return FontQaPackage(
            report=packaged_report,
            directory=directory,
            json_path=json_path,
            html_path=html_path,
            preview_path=preview_main_path,
            artifacts=artifacts,
            compatibility=compatibility,
            delta_summary=delta_summary,
            size_summary=size_summary,
            diff=diff_summary,
        )

    @classmethod
    def build_full_report(
        cls,
        font: Font,
        output_dir: str | Path,
        *,
        source_label: str | None = None,
        presets: Iterable[str] = (),
        text: str = "",
        codepoints: Iterable[int] = (),
        ranges: Iterable[tuple[int, int] | range] = (),
        preferred_languages: str | tuple[str, ...] = "en",
        preview_text: str | None = None,
        preview_instance_name: str | None = None,
        include_compatibility: bool = False,
        include_extras: bool = False,
        include_decision: bool = False,
        source_path: str | Path | None = None,
        current_size: int | None = None,
        ci_fast_mode: bool = False,
        include_vertical_metrics: bool = True,
        ttc_raw_size: int | None = None,
        ttc_dedup_size: int | None = None,
        diff: dict[str, object] | None = None,
    ) -> FontQaPackage:
        package = cls.build_package(
            font,
            output_dir,
            source_label=source_label,
            presets=presets,
            text=text,
            codepoints=codepoints,
            ranges=ranges,
            preferred_languages=preferred_languages,
            preview_text=preview_text,
            preview_instance_name=preview_instance_name,
            include_compatibility=include_compatibility,
            include_extras=include_extras,
            include_decision=include_decision,
            source_path=source_path,
            current_size=current_size,
            ci_fast_mode=ci_fast_mode,
            include_vertical_metrics=include_vertical_metrics,
            ttc_raw_size=ttc_raw_size,
            ttc_dedup_size=ttc_dedup_size,
            diff=diff,
        )
        return package

    @staticmethod
    def _build_compatibility_report(
        font: Font,
        *,
        codepoints: tuple[int, ...],
        include_compatibility: bool,
    ) -> dict[str, object] | None:
        if not include_compatibility:
            return None
        report = CompatibilityChecker.compare_fonts(
            font,
            font,
            before_label="Original",
            after_label="Original",
            codepoints=list(codepoints) if codepoints else None,
        )
        return report.to_dict()

    @staticmethod
    def _build_size_artifacts(
        font: Font,
        *,
        source_path: Path | None,
        current_size: int | None = None,
    ) -> dict[str, object] | None:
        if source_path is None:
            return None
        if current_size is None:
            current_size = len(font.to_bytes())
        source_size: int | None = None
        if source_path.exists():
            source_size = source_path.stat().st_size
        size_delta_bytes: int | None = None
        size_delta_percent: float | None = None
        if source_size is not None:
            size_delta_bytes = current_size - source_size
            if source_size > 0:
                size_delta_percent = (size_delta_bytes / source_size) * 100
        return {
            "current_size_bytes": current_size,
            "source_size_bytes": source_size,
            "size_delta_bytes": size_delta_bytes,
            "size_delta_percent": size_delta_percent,
        }

    @staticmethod
    def _identity(font: Font, *, source_label: str | None) -> dict[str, object]:
        return {
            "source": source_label,
            "format": font.font_type.value,
            "font_name": font.font_name,
            "font_family": font.font_family,
            "font_style": font.font_style,
            "num_glyphs": font.num_glyphs,
            "is_variable": isinstance(font, TtfFont) and font.is_variable,
        }

    @staticmethod
    def _metrics(font: Font) -> dict[str, int]:
        metrics = font.metrics
        return {
            "units_per_em": metrics.units_per_em,
            "ascender": metrics.ascender,
            "descender": metrics.descender,
            "line_gap": metrics.line_gap,
            "advance_width_max": metrics.advance_width_max,
            "underline_position": metrics.underline_position,
            "underline_thickness": metrics.underline_thickness,
        }

    @staticmethod
    def _variable(
        font: Font,
        *,
        preferred_languages: str | tuple[str, ...],
    ) -> dict[str, object]:
        if not isinstance(font, TtfFont) or not font.is_variable:
            return {
                "is_variable": False,
                "axis_count": 0,
                "named_instance_count": 0,
                "axes": [],
                "named_instances_sample": [],
            }

        axes = [
            {
                "tag": axis.tag,
                "label": axis.name(preferred_languages),
                "min": axis.min_value,
                "default": axis.default_value,
                "max": axis.max_value,
                "range_summary": axis.range_summary,
            }
            for axis in font.variable_axes
        ]
        instances = [
            {
                "label": instance.name(preferred_languages) or instance.label,
                "coordinates": dict(instance.coordinates),
            }
            for instance in font.variable_instances[:8]
        ]
        return {
            "is_variable": True,
            "axis_count": len(font.variable_axes),
            "named_instance_count": len(font.variable_instances),
            "axes": axes,
            "named_instances_sample": instances,
        }

    @staticmethod
    def _coverage(
        font: Font,
        *,
        presets: tuple[str, ...],
        text: str,
        codepoints: tuple[int, ...],
        ranges: tuple[tuple[int, int] | range, ...],
    ) -> dict[str, object] | None:
        if not presets and not text and not codepoints and not ranges:
            return None
        coverage = FontSubsetter.analyze_web_coverage(
            font,
            presets=presets,
            text=text,
            codepoints=codepoints,
            ranges=ranges,
        )
        summary = coverage.summary_dict()
        summary["requested_presets"] = list(presets)
        summary["has_text_input"] = bool(text)
        summary["explicit_codepoint_count"] = len(codepoints)
        summary["explicit_range_count"] = len(ranges)
        return summary

    @classmethod
    def _warnings(
        cls,
        font: Font,
        *,
        coverage: dict[str, object] | None,
        source_path: str | Path | None = None,
        ci_fast_mode: bool = False,
    ) -> tuple[list[dict[str, object]], dict[str, object] | None, dict[str, object], dict[str, object], dict[str, object], dict[str, object], dict[str, object]]:
        warnings: list[dict[str, object]] = []

        if coverage is None:
            warnings.append(
                _build_warning(
                    code="coverage-not-requested",
                    severity=_SEVERITY_INFO,
                    message="No web coverage inputs were requested for this report.",
                    recommendation="Request presets/text/codepoints for web coverage diagnostics.",
                    reason="Coverage gaps cannot be identified without explicit inputs.",
                    next_action="Run build() with presets=('latin',) or similar inputs.",
                )
            )
        elif int(coverage.get("missing_count", 0)) > 0:
            missing_count = int(coverage.get("missing_count", 0))
            severity = _SEVERITY_WARNING if missing_count < 100 else _SEVERITY_BLOCKER

            warnings.append(
                _build_warning(
                    code="missing-requested-codepoints",
                    severity=severity,
                    message=f"{missing_count} requested Unicode codepoints are not covered by the font.",
                    recommendation="Review missing glyphs or adjust the web coverage request.",
                    reason=f"{missing_count} codepoints will render as missing glyph boxes on web.",
                    next_action="Consider subsetting or extending the font with missing glyphs.",
                )
            )

        if isinstance(font, TtfFont) and font.is_variable and coverage is not None:
            warnings.append(
                _build_warning(
                    code="variable-web-subset-fallback",
                    severity=_SEVERITY_INFO,
                    message="Variable-font web subsetting currently uses a static fallback in the web bundle workflow.",
                    recommendation="This is a known limitation and does not affect static web usage.",
                    reason="Web subsetting for variable fonts currently falls back to static behavior.",
                    next_action="Proceed with variable-font web deployment if static fallback suffices.",
                )
            )

        identity_warnings = _check_identity_issues(font)
        warnings.extend(identity_warnings)

        localization_audit = _check_localization_coverage(font)
        if localization_audit.get("ltag_present", False):
            localization_warnings = _build_localization_warnings(localization_audit)
            warnings.extend(localization_warnings)

        stat_integrity = None
        if isinstance(font, TtfFont) and font.is_variable:
            stat_integrity_warnings = cls._check_stat_integrity(font)
            coverage_warnings = cls._check_stat_axisvalue_coverage(font)
            all_stat_warnings = stat_integrity_warnings + coverage_warnings
            stat_integrity = {
                "status": "valid" if len(all_stat_warnings) == 0 else "issues_found",
                "issue_count": len(all_stat_warnings),
                "blocker_count": sum(1 for w in all_stat_warnings if w.get("severity") == "blocker"),
                "warning_count": sum(1 for w in all_stat_warnings if w.get("severity") == "warning"),
                "issues": all_stat_warnings,
            }
            warnings.extend(all_stat_warnings)

        hinting_integrity = cls._check_hinting_policy(font)
        warnings.extend(hinting_integrity.get("issues", []))

        integrity_audits = cls._check_integrity_audits(font)
        warnings.extend(integrity_audits.get("issues", []))

        head_maxp_audit = cls._check_head_maxp_bounds_audit(font) if not ci_fast_mode else {
            "status": "valid",
            "issue_count": 0,
            "blocker_count": 0,
            "warning_count": 0,
            "issues": [],
        }
        warnings.extend(head_maxp_audit.get("issues", []))

        sfnt_integrity = cls.audit_sfnt_integrity(font.to_bytes())
        warnings.extend(sfnt_integrity.get("issues", []))
        # Unreachable glyph audit integration (Phase 64 Slice C)
        unreachable_glyph_audit = {}
        if source_path:
            try:
                result = glyph_analyze(Path(source_path))
                unreachable_glyph_audit = {
                    "unreachable_glyphs": result.get("unreachable_glyphs", []),
                    "orphan_bloat_bytes": result.get("orphan_bloat_bytes", 0),
                }
            except Exception:
                unreachable_glyph_audit = {"unreachable_glyphs": [], "orphan_bloat_bytes": 0}

        return (
            warnings,
            stat_integrity,
            localization_audit,
            hinting_integrity,
            integrity_audits,
            head_maxp_audit,
            sfnt_integrity,
            unreachable_glyph_audit,
        )

    @classmethod
    def _check_stat_integrity(cls, font: Font) -> list[dict[str, object]]:
        """Check STAT table issues for variable fonts.

        Returns a list of warning dicts. Generates warnings for:
        - Missing STAT table (Blocker)
        - STAT DesignAxis entries not matching fvar axes (Warning)
        - Duplicate/overlapping AxisValue records (Warning)
        - Non-zero AxisValue flags (Warning, changed from Blocker)

        STAT integrity checks apply only to fonts with TrueType tables (TTF/OTF).
        Returns empty list for fonts without ttf_tables attribute (e.g., CFF fonts).
        """
        from aspose_font.ttf.tables.stat import (
            extract_stat_axis_value_flags,
            parse_stat_table,
            summarize_stat_axis_value_flags,
        )

        warnings: list[dict[str, object]] = []

        if not hasattr(font, "ttf_tables"):
            return warnings

        # Attempt to read raw STAT table data
        try:
            stat_raw = font.ttf_tables.get_raw("STAT")
        except AttributeError:
            return warnings
        except Exception:
            stat_raw = None

        if stat_raw is None:
            warnings.append(
                _build_warning(
                    code="missing-stat-table",
                    severity=_SEVERITY_BLOCKER,
                    message="Variable font missing STAT table.",
                    recommendation="Add STAT table with AxisValue records for each named instance.",
                    reason="STAT table provides named instance metadata for design apps and CSS.",
                    next_action="Add appropriate STAT records to the font.",
                )
            )
            return warnings

        # Parse STAT table structure
        parsed_stat = parse_stat_table(stat_raw)
        if parsed_stat is None:
            warnings.append(
                _build_warning(
                    code="malformed-stat-table",
                    severity=_SEVERITY_BLOCKER,
                    message="STAT table could not be parsed.",
                    recommendation="Regenerate STAT table with correct structure.",
                    reason="STAT table header or offsets are invalid.",
                    next_action="Use a font editor or tool to repair STAT table.",
                )
            )
            return warnings

        # Get fvar axes
        fvar_axes = font.axes
        fvar_axis_tags = {axis.tag for axis in fvar_axes}

        # Get STAT axis tags
        stat_axis_tags = tuple(parsed_stat.get("design_axes", []))
        stat_axis_tag_list = [axis["tag"] for axis in stat_axis_tags]
        stat_axis_tag_set = set(stat_axis_tag_list)

        # Check 1: All fvar axes should have DesignAxis entries in STAT (Warning)
        missing_from_stat = fvar_axis_tags - stat_axis_tag_set
        if missing_from_stat:
            warnings.append(
                _build_warning(
                    code="stat-missing-design-axes",
                    severity=_SEVERITY_WARNING,
                    message=(
                        f"STAT table missing DesignAxis entries for {len(missing_from_stat)} "
                        f"fvar axis{'es' if len(missing_from_stat) > 1 else ''}: "
                        f"{', '.join(sorted(missing_from_stat))}"
                    ),
                    recommendation="Add DesignAxis records for all fvar axes in STAT table.",
                    reason="Each axis in fvar should have a corresponding DesignAxis entry in STAT "
                           "to enable proper named instance synthesis.",
                    next_action="Add missing DesignAxis records or verify fvar axes are correct.",
                )
            )

        # Check 2: All STAT DesignAxis entries should reference valid fvar axes (Warning)
        invalid_stat_axes = stat_axis_tag_set - fvar_axis_tags
        if invalid_stat_axes:
            warnings.append(
                _build_warning(
                    code="stat-invalid-design-axes",
                    severity=_SEVERITY_WARNING,
                    message=(
                        f"STAT table contains DesignAxis entries for {len(invalid_stat_axes)} "
                        f"axis{'es' if len(invalid_stat_axes) > 1 else ''} not in fvar: "
                        f"{', '.join(sorted(invalid_stat_axes))}"
                    ),
                    recommendation="Remove DesignAxis entries for axes not present in fvar.",
                    reason="STAT DesignAxis entries should only reference axes defined in fvar.",
                    next_action="Remove invalid DesignAxis records from STAT table.",
                )
            )

        # Check 3: Look for duplicate/overlapping AxisValue records (Warning)
        axis_values = parsed_stat.get("axis_values", [])
        if len(axis_values) > 1:
            # For format 4 (multi-axis), check for duplicate coordinate combinations
            format_4_values = [v for v in axis_values if v.get("format") == 4]
            if format_4_values:
                seen_coordinates: set[tuple] = set()
                duplicate_count = 0
                for value in format_4_values:
                    axis_data = value.get("axis_data", [])
                    if axis_data:
                        # Create a hashable representation of coordinates
                        coords = tuple(
                            (item["axis_index"], item.get("coordinate", 0.0))
                            for item in sorted(axis_data, key=lambda x: x["axis_index"])
                        )
                        if coords in seen_coordinates:
                            duplicate_count += 1
                        else:
                            seen_coordinates.add(coords)

                if duplicate_count > 0:
                    warnings.append(
                        _build_warning(
                            code="stat-duplicate-axis-values",
                            severity=_SEVERITY_WARNING,
                            message=(
                                f"STAT table contains {duplicate_count} duplicate/matching AxisValue "
                                f"record{'s' if duplicate_count > 1 else ''} with identical axis coordinates."
                            ),
                            recommendation="Remove duplicate AxisValue records or adjust coordinates.",
                            reason="Duplicate AxisValue records can cause undefined behavior in applications "
                                   "that consume the STAT table.",
                            next_action="Review and remove duplicate AxisValue records or adjust coordinates.",
                        )
                    )

        # Check 4: Non-zero AxisValue flags (Blocker - from original FONT-391)
        flags = extract_stat_axis_value_flags(stat_raw)
        summary = summarize_stat_axis_value_flags(flags)

        if summary.get("nonzero", 0) > 0:
            warnings.append(
                _build_warning(
                    code="stat-axis-value-flags-nonzero",
                    severity=_SEVERITY_BLOCKER,
                    message=(
                        f"STAT table contains {summary['nonzero']} AxisValue record{'s' if summary['nonzero'] > 1 else ''} "
                        f"with non-default flags."
                    ),
                    recommendation=(
                        "Ensure AxisValue flags follow the supported policy "
                        "(no older-sibling or elidable flags unless intentionally used)."
                    ),
                    reason=(
                        "Non-default AxisValue flags (older-sibling=0x0001, elidable=0x0002) "
                        "may affect variable-font behavior in design tools and static instance synthesis."
                    ),
                    next_action="Review STAT AxisValue flags and adjust if unintended.",
                )
            )

        return warnings

    @classmethod
    def _check_stat_axisvalue_coverage(cls, font: Font) -> list[dict[str, object]]:
        """Check STAT AxisValue coverage for fvar axes and elidable flag usage.

        Returns a list of warning dicts. Generates warnings for:
        - Missing AxisValue record for any fvar axis (Warning)
        - ELIDABLE_AXIS_VALUE_NAME flag usage (Info)

        Only checks TTF fonts with variable axes (has fvar table).
        Returns empty list for static fonts or fonts without ttf_tables.
        """
        from aspose_font.ttf.tables.stat import (
            extract_stat_axis_value_flags,
            parse_stat_table,
        )

        warnings: list[dict[str, object]] = []

        if not hasattr(font, "ttf_tables"):
            return warnings

        # Attempt to read raw STAT table data
        try:
            stat_raw = font.ttf_tables.get_raw("STAT")
        except AttributeError:
            return warnings
        except Exception:
            stat_raw = None

        if stat_raw is None:
            return warnings

        # Parse STAT table structure
        parsed_stat = parse_stat_table(stat_raw)
        if parsed_stat is None:
            return warnings

        # Get fvar axes
        fvar_axes = font.axes
        fvar_axis_tags = {axis.tag for axis in fvar_axes}

        if not fvar_axis_tags:
            return warnings

        # Get STAT axis value axis tags (axes referenced by AxisValue records)
        axis_values = parsed_stat.get("axis_values", [])
        covered_axis_tags: set[str] = set()

        for value in axis_values:
            value_format = value.get("format")
            if value_format == 4:
                # Format 4: multi-axis, covers all axes in axis_data
                axis_data = value.get("axis_data", [])
                for axis_entry in axis_data:
                    axis_index = axis_entry.get("axis_index", 0)
                    if axis_index < len(fvar_axes):
                        covered_axis_tags.add(fvar_axes[axis_index].tag)
            else:
                # Formats 1, 2, 3: single axis
                axis_index = value.get("axis_index", 0)
                if axis_index < len(fvar_axes):
                    covered_axis_tags.add(fvar_axes[axis_index].tag)

        # Find axes withoutAxisValue coverage
        missing_axes = fvar_axis_tags - covered_axis_tags

        if missing_axes:
            axis_names = ", ".join(sorted(missing_axes))
            warnings.append(
                _build_warning(
                    code="stat-missing-axisvalue-for-axis",
                    severity=_SEVERITY_WARNING,
                    message=(
                        f"STAT table missing AxisValue record for {len(missing_axes)} "
                        f"fvar axis{'es' if len(missing_axes) > 1 else ''}: {axis_names}"
                    ),
                    recommendation=(
                        f"Add AxisValue record{'s' if len(missing_axes) > 1 else ''} "
                        f"for the missing axis{'es' if len(missing_axes) > 1 else ''}."
                    ),
                    reason=(
                        "Each axis in fvar should have a corresponding AxisValue in STAT "
                        "for Proper named instance lookup."
                    ),
                    next_action=(
                        "Add AxisValue records for missing axes or verify fvar axes are correct."
                    ),
                )
            )

        # Check for elidable flags in AxisValue records
        flags = extract_stat_axis_value_flags(stat_raw)
        elidable_count = sum(1 for flag in flags if flag & 0x0002)

        if elidable_count > 0:
            warnings.append(
                _build_warning(
                    code="stat-elidable-axisvalue-flag",
                    severity=_SEVERITY_INFO,
                    message=(
                        f"STAT table contains {elidable_count} AxisValue record{'s' if elidable_count > 1 else ''} "
                        f"with ELIDABLE_AXIS_VALUE_NAME flag."
                    ),
                    recommendation=(
                        "Verify ELIDABLE_AXIS_VALUE_NAME flag usage is intentional."
                    ),
                    reason=(
                        "ELIDABLE_AXIS_VALUE_NAME flag (0x0002) may affect variable-font "
                        "behavior in design tools and static instance synthesis."
                    ),
                    next_action="Review STAT AxisValue flags and adjust if unintended.",
                )
            )

        return warnings

    @classmethod
    def _check_hinting_policy(cls, font: Font) -> dict[str, object]:
        """Check hinting table presence and configuration for TrueType fonts.

        Returns a dict with hinting policy audit results including:
        - status: "valid" | "issues_found" | "unknown"
        - issue_count: total number of issues
        - blocker_count: count of blocker-severity issues
        - warning_count: count of warning-severity issues
        - issues: list of warning dicts

        Only checks TTF fonts. Returns empty/valid result for non-TTF fonts.
        """

        warnings: list[dict[str, object]] = []

        if not isinstance(font, TtfFont):
            return {
                "status": "valid",
                "issue_count": 0,
                "blocker_count": 0,
                "warning_count": 0,
                "issues": [],
            }

        tables = font.ttf_tables
        gasp = tables.gasp
        ltsh = tables.ltsh

        has_gasp = gasp is not None and len(gasp.ranges) > 0
        has_ltsh = ltsh is not None and len(ltsh.values) > 0
        has_glyf = tables.glyf is not None

        is_hinted = has_gasp or has_ltsh or (has_glyf and isinstance(font, TtfFont) is not False)

        if is_hinted and not has_gasp:
            warnings.append(
                _build_warning(
                    code="hinting-missing-gasp",
                    severity=_SEVERITY_BLOCKER,
                    message="Hinted font missing gasp table.",
                    recommendation="Add gasp table with appropriate PPEM ranges.",
                    reason="gasp table provides grid-fitting and anti-aliasing hints for small text.",
                    next_action="Use a font editor to add gasp table entries.",
                )
            )

        if has_glyf and not has_ltsh:
            warnings.append(
                _build_warning(
                    code="hinting-missing-ltsh",
                    severity=_SEVERITY_WARNING,
                    message="TTF with glyf table missing LTSH table.",
                    recommendation="Add LTSH table for vertical hinting thresholds.",
                    reason="LTSH table defines Y-axis pixel thresholds for vertical hinting.",
                    next_action="Add LTSH table entries using font editing tools.",
                )
            )

        if has_gasp:
            for gasp_range in gasp.ranges:
                ppem = gasp_range.range_max_ppem
                behavior = gasp_range.range_gasp_behavior

                if ppem <= 16:
                    has_grayscale = (behavior & 0x0002) != 0
                    if not has_grayscale:
                        warnings.append(
                            _build_warning(
                                code="hinting-missing-grayscale-small-ppem",
                                severity=_SEVERITY_WARNING,
                                message=f"gasp range at PPEM {ppem} lacks smooth grayscale flag (0x0002).",
                                recommendation="Add grayscale smoothing for small PPEM ranges.",
                                reason="Small text PPEM ≤ 16 should have grayscale smoothing for better readability.",
                                next_action="Set bit 1 (0x0002) in range_gasp_behavior for PPEM ≤ 16 ranges.",
                            )
                        )

                if ppem > 64:
                    has_smooth = (behavior & 0x0002) != 0 or (behavior & 0x0004) != 0
                    if not has_smooth:
                        warnings.append(
                            _build_warning(
                                code="hinting-missing-smooth-large-ppem",
                                severity=_SEVERITY_INFO,
                                message=f"gasp range at PPEM {ppem} lacks smooth flags.",
                                recommendation="Consider adding smooth grayscale or color flags for large PPEM ranges.",
                                reason="Large PPEM > 64 can benefit from smooth rendering flags.",
                                next_action="Add 0x0002 (grayscale) or 0x0004 (color) to range_gasp_behavior if needed.",
                            )
                        )

        return {
            "status": "valid" if len(warnings) == 0 else "issues_found",
            "issue_count": len(warnings),
            "blocker_count": sum(1 for w in warnings if w.get("severity") == "blocker"),
            "warning_count": sum(1 for w in warnings if w.get("severity") == "warning"),
            "issues": warnings,
        }

    @staticmethod
    def _collect_glyph_y_extrema(font: Font) -> tuple[float, float]:
        """Collect minimum and maximum y values from all glyph outlines.

        Scans all glyphs via font.glyph_accessor.get_all_glyph_ids() and
        calculates the global y_min and y_max from all glyph paths.

        For fonts without outline paths (e.g., some composite-only fonts),
        returns (0.0, 0.0).

        Args:
            font: Font instance with glyph_accessor

        Returns:
            Tuple of (y_min, y_max) from all glyph outlines
        """
        from aspose_font._types import (
            ClosePath,
            CurveTo,
            LineTo,
            MoveTo,
            QuadraticTo,
        )

        y_min = float("inf")
        y_max = float("-inf")

        glyph_accessor = font.glyph_accessor
        glyph_ids = glyph_accessor.get_all_glyph_ids()

        for gid in glyph_ids:
            glyph = glyph_accessor.get_glyph_by_id(gid)
            if glyph.path is not None:
                for cmd in glyph.path:
                    if isinstance(cmd, (MoveTo, LineTo, QuadraticTo)):
                        y_min = min(y_min, cmd.y)
                        y_max = max(y_max, cmd.y)
                    elif isinstance(cmd, CurveTo):
                        y_min = min(y_min, cmd.y, cmd.y1, cmd.y2)
                        y_max = max(y_max, cmd.y, cmd.y1, cmd.y2)
                    elif isinstance(cmd, ClosePath):
                        pass

        if y_min == float("inf"):
            y_min = 0.0
        if y_max == float("-inf"):
            y_max = 0.0

        return (y_min, y_max)

    @classmethod
    def _check_vertical_metrics_audit(cls, font: Font) -> dict[str, object]:
        """Validate vertical metrics (vhea, vmtx, VVAR) consistency via VerticalMetricsAuditor.

        Returns a dict with:
        - status: "valid" | "issues_found"
        - issue_count: int
        - blocker_count: count of error-severity issues from auditor
        - warning_count: count of warning-severity issues from auditor
        - issues: list of issue dicts with code, severity, message, remediation
        """
        warnings: list[dict[str, object]] = []

        if not isinstance(font, TtfFont):
            return {
                "status": "valid",
                "issue_count": 0,
                "blocker_count": 0,
                "warning_count": 0,
                "issues": [],
            }

        auditor = VerticalMetricsAuditor(font)
        issues = auditor.audit()

        for idx, issue_msg in enumerate(issues, start=1):
            warnings.append(
                _build_warning(
                    code=f"vertical-{idx}",
                    severity=_SEVERITY_BLOCKER,
                    message=issue_msg,
                    recommendation="Fix vertical metrics inconsistency",
                    reason=issue_msg,
                    next_action="Verify vhea, vmtx, and VVAR tables are consistent",
                )
            )

        return {
            "status": "valid" if len(warnings) == 0 else "issues_found",
            "issue_count": len(warnings),
            "blocker_count": sum(1 for w in warnings if w.get("severity") == _SEVERITY_BLOCKER),
            "warning_count": sum(1 for w in warnings if w.get("severity") == _SEVERITY_WARNING),
            "issues": warnings,
        }

    @classmethod
    def _check_horizontal_metrics_audit(cls, font: Font) -> dict[str, object]:
        """Validate hmtx and hhea tables consistency."""
        warnings: list[dict[str, object]] = []
        if not isinstance(font, TtfFont):
            return {
                "status": "valid",
                "issue_count": 0,
                "blocker_count": 0,
                "warning_count": 0,
                "issues": [],
            }

        issues = audit_hmtx_hhea(font)
        for issue in issues:
            code = f"{issue.table}-{issue.field}"
            severity = _SEVERITY_BLOCKER if issue.severity == "error" else _SEVERITY_WARNING
            warnings.append(_build_warning(
                code=code,
                severity=severity,
                message=issue.message,
                recommendation=f"Expected {issue.expected}",
                reason=issue.message,
                next_action="Fix the table to match expected values.",
            ))

        return {
            "status": "valid" if len(warnings) == 0 else "issues_found",
            "issue_count": len(warnings),
            "blocker_count": sum(1 for w in warnings if w.get("severity") == _SEVERITY_BLOCKER),
            "warning_count": sum(1 for w in warnings if w.get("severity") == _SEVERITY_WARNING),
            "issues": warnings,
        }

    @classmethod
    def _check_cmap_hygiene(cls, font: Font) -> dict[str, object]:
        """Check cmap table hygiene issues.

        Returns a dict with:
        - status: "valid" | "issues_found"
        - issue_count: total number of issues
        - blocker_count: 0 (cmap hygiene issues are informational/warnings only)
        - warning_count: count of warning-severity issues
        - issues: list of issue dicts with type, message, subtable_index, codepoint, second_subtable_index

        Only checks TTF/OTF fonts with cmap table. Returns valid/empty result for other font types.
        """
        warnings: list[dict[str, object]] = []

        if not isinstance(font, TtfFont):
            return {
                "status": "valid",
                "issue_count": 0,
                "blocker_count": 0,
                "warning_count": 0,
                "issues": [],
            }

        ttf_tables = getattr(font, "ttf_tables", None)
        if ttf_tables is None:
            return {
                "status": "valid",
                "issue_count": 0,
                "blocker_count": 0,
                "warning_count": 0,
                "issues": [],
            }

        cmap_table = getattr(ttf_tables, "cmap", None)
        if cmap_table is None:
            return {
                "status": "valid",
                "issue_count": 0,
                "blocker_count": 0,
                "warning_count": 0,
                "issues": [],
            }

        analyzer = CmapHygieneAnalyzer()
        issues = analyzer.analyze(cmap_table)

        for issue in issues:
            warning_dict: dict[str, object] = {
                "type": issue.type,
                "message": issue.message,
                "subtable_index": issue.subtable_index,
            }
            if issue.codepoint is not None:
                warning_dict["codepoint"] = issue.codepoint
            if issue.second_subtable_index is not None:
                warning_dict["second_subtable_index"] = issue.second_subtable_index
            warnings.append(warning_dict)

        return {
            "status": "valid" if len(warnings) == 0 else "issues_found",
            "issue_count": len(warnings),
            "blocker_count": 0,
            "warning_count": len(warnings),
            "issues": warnings,
        }

    @classmethod
    def _check_name_table_audit(cls, font: Font) -> dict[str, object]:
        """Validate OpenType name table compliance and PostScript name consistency.

        Returns a dict with:
        - status: "valid" | "issues_found"
        - issue_count: total number of issues
        - blocker_count: count of critical missing Name ID issues
        - warning_count: count of empty/whitespace-only name issues
        - issues: list of issue strings from NameTableAuditor
        - summary: dict with total_issues count

        Only checks TTF/OTF fonts with name table. Returns valid/empty result for other font types.
        """
        if not isinstance(font, TtfFont):
            return {
                "status": "valid",
                "issue_count": 0,
                "blocker_count": 0,
                "warning_count": 0,
                "issues": [],
                "summary": {"total_issues": 0},
            }

        ttf_tables = getattr(font, "ttf_tables", None)
        if ttf_tables is None:
            return {
                "status": "valid",
                "issue_count": 0,
                "blocker_count": 0,
                "warning_count": 0,
                "issues": [],
                "summary": {"total_issues": 0},
            }

        name_table = getattr(ttf_tables, "name", None)
        if name_table is None:
            return {
                "status": "valid",
                "issue_count": 0,
                "blocker_count": 0,
                "warning_count": 0,
                "issues": [],
                "summary": {"total_issues": 0},
            }

        auditor = NameTableAuditor()
        issues_list = auditor.audit(font)

        blocker_count = 0
        warning_count = 0

        for issue in issues_list:
            if "Missing required" in issue:
                blocker_count += 1
            else:
                warning_count += 1

        return {
            "status": "valid" if len(issues_list) == 0 else "issues_found",
            "issue_count": len(issues_list),
            "blocker_count": blocker_count,
            "warning_count": warning_count,
            "issues": issues_list,
            "summary": {"total_issues": len(issues_list)},
        }

    @classmethod
    def audit_kerning_parity(cls, font: Font) -> dict[str, object]:
        """Audit kern vs GPOS kerning pair parity for QA reports.

        Analyzes legacy kern table pairs against GPOS kerning adjustments,
        counting pairs and detecting value mismatches between the two tables.

        Returns:
            Dict with:
                - kern_pair_count: int (total pairs in kern table)
                - gpos_pair_count: int (total pairs in GPOS kern)
                - mismatch_count: int (pairs in both with different values)
                - only_kern_count: int (pairs only in kern table)
                - only_gpos_count: int (pairs only in GPOS)
                - status: str ("warning" | "info" | "ok")
                - issues: list of warning dicts
        """
        from aspose_font import kern_parity as kp

        if not isinstance(font, TtfFont):
            return {
                "kern_pair_count": 0,
                "gpos_pair_count": 0,
                "mismatch_count": 0,
                "only_kern_count": 0,
                "only_gpos_count": 0,
                "status": "ok",
                "issues": [],
            }

        tables = font.ttf_tables
        kern = tables.kern
        gpos = tables.gpos

        kern_pairs_set = kp.extract_kern_pairs(font)
        gpos_pairs_set = kp.extract_gpos_pairs(font)

        kern_pair_count = len(kern_pairs_set)
        gpos_pair_count = len(gpos_pairs_set)

        only_kern_count = len(kern_pairs_set - gpos_pairs_set)
        only_gpos_count = len(gpos_pairs_set - kern_pairs_set)

        kern_values: dict[tuple[int, int], int] = {}
        if kern is not None:
            for sub in kern.subtables:
                for p in sub.pairs:
                    kern_values[(int(p.left), int(p.right))] = p.value

        gpos_values: dict[tuple[int, int], int] = {}
        if gpos is not None:
            for p in gpos.get_kern_pairs():
                gpos_values[(int(p.left), int(p.right))] = p.value

        common_pairs = set(kern_values.keys()) & set(gpos_values.keys())
        mismatches = [
            (left, right)
            for left, right in common_pairs
            if kern_values[(left, right)] != gpos_values[(left, right)]
        ]
        mismatch_count = len(mismatches)

        issues: list[dict[str, object]] = []

        if kern is not None and gpos is None:
            issues.append(
                _build_warning(
                    code="kern-only-no-gpos",
                    severity=_SEVERITY_INFO,
                    message=(
                        "Font has legacy kern table but no GPOS kerning feature. "
                        "Consider adding GPOS kern for better OpenType compatibility."
                    ),
                    recommendation="Add GPOS kern feature or remove legacy kern table.",
                    reason=(
                        "Modern OpenType fonts should use GPOS for positioning. "
                        "Legacy kern tables are supported but not optimal."
                    ),
                    next_action="Add GPOS kern lookup or remove legacy kern table.",
                )
            )

        elif kern is None and gpos is not None:
            pass

        elif kern is not None and gpos is not None:
            if mismatch_count > 0:
                severity = _SEVERITY_WARNING
                if mismatch_count >= 10:
                    severity = _SEVERITY_BLOCKER

                issues.append(
                    _build_warning(
                        code="kern-gpos-value-mismatch",
                        severity=severity,
                        message=(
                            f"{mismatch_count} kerning pair{'s' if mismatch_count != 1 else ''} "
                            f"have different values in kern table vs GPOS."
                        ),
                        recommendation=(
                            f"Align kern table and GPOS kern values for {mismatch_count} pairs."
                        ),
                        reason=(
                            "Mismatched values can cause inconsistent spacing in applications "
                            "that prioritize GPOS over legacy kern table, or vice versa."
                        ),
                        next_action=(
                            "Review kern table and GPOS kern pair values and align them. "
                            "Consider removing legacy kern table if GPOS values are correct."
                        ),
                    )
                )

        if any(w.get("severity") in (_SEVERITY_WARNING, _SEVERITY_BLOCKER) for w in issues):
            status = "warning"
        elif issues:
            status = "info"
        else:
            status = "ok"

        return {
            "kern_pair_count": kern_pair_count,
            "gpos_pair_count": gpos_pair_count,
            "mismatch_count": mismatch_count,
            "only_kern_count": only_kern_count,
            "only_gpos_count": only_gpos_count,
            "status": status,
            "issues": issues,
        }

    @classmethod
    def _check_head_maxp_bounds_audit(cls, font: Font) -> dict[str, object]:
        """Validate head bounds and maxp.num_glyphs against actual glyph data.

        Returns a dict with:
        - status: "valid" | "issues_found"
        - issue_count: total number of issues
        - blocker_count: count of blocker-severity issues
        - warning_count: count of warning issues (0 for this audit)
        - issues: list of warning dicts

        Only checks TTF/OTF fonts. Returns valid/empty result for other font types.
        """
        warnings: list[dict[str, object]] = []

        if not isinstance(font, TtfFont):
            return {
                "status": "valid",
                "issue_count": 0,
                "blocker_count": 0,
                "warning_count": 0,
                "issues": [],
            }

        audit_issues = audit_head_maxp_bounds(font)
        for issue in audit_issues:
            code = f"{issue.table}-{issue.field}"
            severity = _SEVERITY_BLOCKER if issue.severity == "error" else _SEVERITY_WARNING
            warnings.append(_build_warning(
                code=code,
                severity=severity,
                message=issue.message,
                recommendation=(
                    f"Expected {issue.expected}, actual {issue.actual}. "
                    "Recalculate bounds or update table values."
                ),
                reason=issue.message,
                next_action=(
                    "Use a font editor to correct the mismatched values or "
                    "run bounds recalculation if available."
                ),
            ))

        return {
            "status": "valid" if len(warnings) == 0 else "issues_found",
            "issue_count": len(warnings),
            "blocker_count": sum(1 for w in warnings if w.get("severity") == _SEVERITY_BLOCKER),
            "warning_count": sum(1 for w in warnings if w.get("severity") == _SEVERITY_WARNING),
            "issues": warnings,
        }

    @classmethod
    def _check_license_audit(cls, font: Font) -> dict[str, object]:
        """Audit OS/2 fsType licensing and embedding rights.

        Returns a dict with:
        - status: "valid" | "no_os2_table"
        - rights: dict with installable, restricted, preview_print, editable booleans
        - subsetting_allowed: boolean derived from fsType bits
        - issues: empty list (fsType is informational, not a validation issue)

        Only checks TTF/OTF fonts. Returns valid/empty result for other font types.
        """
        if not isinstance(font, TtfFont):
            return {
                "status": "valid",
                "rights": {},
                "subsetting_allowed": False,
                "issues": [],
            }

        os2 = font.ttf_tables.os2
        if os2 is None:
            return {
                "status": "no_os2_table",
                "rights": {},
                "subsetting_allowed": False,
                "issues": [],
            }

        from aspose_font.license_audit import FsTypeAnalyzer
        analyzer = FsTypeAnalyzer(os2)
        rights = analyzer.analyze_fs_type()

        subsetting_allowed = any([
            rights["installable"],
            rights["restricted"],
            rights["preview_print"],
            rights["editable"],
        ])

        return {
            "status": "valid",
            "rights": rights,
            "subsetting_allowed": subsetting_allowed,
            "issues": [],
        }

    @classmethod
    def _check_integrity_audits(cls, font: Font) -> dict[str, object]:
        """Check font integrity including SFNT table checksums and DSIG status.

        Returns a dict with integrity audit results including:
        - status: "valid" | "issues_found"
        - issue_count: total number of issues
        - blocker_count: count of blocker-severity issues
        - warning_count: count of warning-severity issues
        - issues: list of warning dicts

        Performs:
        - SFNT table checksum verification (all tables including head.checkSumAdjustment)
        - DSIG signature presence and verification status reporting
        """
        from aspose_font.serializer import TtfSerializer

        warnings: list[dict[str, object]] = []

        if not isinstance(font, TtfFont):
            return {
                "status": "valid",
                "issue_count": 0,
                "blocker_count": 0,
                "warning_count": 0,
                "issues": [],
            }

        tables = font.ttf_tables

        if tables.head is None:
            return {
                "status": "valid",
                "issue_count": 0,
                "blocker_count": 0,
                "warning_count": 0,
                "issues": [],
            }

        try:
            sfnt_bytes = TtfSerializer.serialize(font)

            # Per SFNT spec, head.checkSumAdjustment must be zeroed during checksum computation.
            # Find the head table and zero out its checkSumAdjustment field before computing checksum.
            computed_sfnt_checksum = TtfSerializer._compute_table_checksum(sfnt_bytes)
            # Zero out the head's checkSumAdjustment in the serialized SFNT for checksum computation
            num_tables = int.from_bytes(sfnt_bytes[4:6], "big")
            head_offset = None
            for i in range(num_tables):
                base = 12 + i * 16
                tag = sfnt_bytes[base : base + 4].decode("latin-1")
                if tag == "head":
                    head_offset = int.from_bytes(sfnt_bytes[base + 8 : base + 12], "big")
                    break
            if head_offset is not None and head_offset + 12 <= len(sfnt_bytes):
                # Create a zeroed copy for checksum computation
                sfnt_zeroed = bytearray(sfnt_bytes)
                sfnt_zeroed[head_offset + 8 : head_offset + 12] = b"\x00\x00\x00\x00"
                computed_sfnt_checksum = TtfSerializer._compute_table_checksum(bytes(sfnt_zeroed))
            expected_adjustment = (0xB1B0AFBA - computed_sfnt_checksum) & 0xFFFFFFFF

            stored_adjustment = tables.head.checksum_adjustment

            if stored_adjustment != expected_adjustment:
                warnings.append(
                    _build_warning(
                        code="head-checksum-adjustment-mismatch",
                        severity=_SEVERITY_BLOCKER,
                        message=(
                            f"head.checkSumAdjustment mismatch. "
                            f"Stored: 0x{stored_adjustment:08X}, "
                            f"Expected: 0x{expected_adjustment:08X}"
                        ),
                        recommendation="Regenerate font to compute correct checksum adjustment.",
                        reason=(
                            "The checksum adjustment in the head table does not match the expected value. "
                            "This value should equal 0xB1B0AFBA minus the sum of all table checksums."
                        ),
                        next_action="Use a font editor or rebuild the font to correct the checksum adjustment.",
                    )
                )
        except Exception:
            warnings.append(
                _build_warning(
                    code="checksum-computation-failed",
                    severity=_SEVERITY_INFO,
                    message="Failed to compute table checksums.",
                    recommendation="Consult font documentation for serialization issues.",
                    reason="An error occurred while serializing the font for checksum computation.",
                    next_action="Verify font integrity with alternative tools.",
                )
            )

        dsig_raw = tables.get_raw("DSIG")
        dsig_table = tables.dsig

        if dsig_raw is not None and dsig_table is not None:
            if dsig_table.num_styles == 0:
                warnings.append(
                    _build_warning(
                        code="dsig-empty",
                        severity=_SEVERITY_INFO,
                        message="DSIG table present but contains no signatures.",
                        recommendation="Add valid signatures to DSIG table if needed.",
                        reason="The DSIG table exists but has zero signature records.",
                        next_action="Add digital signatures to the DSIG table or remove the table if not needed.",
                    )
                )
            else:
                major_version = dsig_table.major_version
                minor_version = dsig_table.minor_version

                if (major_version, minor_version) == (0, 1):
                    warnings.append(
                    _build_warning(
                        code="dsig-version-0-1",
                        severity=_SEVERITY_INFO,
                        message=(
                            "DSIG table version 0.1 detected. "
                            "Signature verification is not supported for this version."
                        ),
                        recommendation="Version 0.1 is a common informal format.",
                        reason=(
                            "DSIG version 0.1 is not a formal OpenType specification version. "
                            "Checksum verification is skipped for this version."
                        ),
                        next_action="No action needed. DSIG version 0.1 tables are informational only.",
                    )
                )
                else:
                    dsig_data = dsig_table.to_bytes()

                    from aspose_font._io import BinaryReader
                    dsig_reader = BinaryReader(dsig_data)
                    dsig_reader.seek(4)

                    expected_dsig_checksum = TtfSerializer._compute_table_checksum(dsig_data)

                    dsig_entry_in_sfnt = None
                    try:
                        sfnt_reader = BinaryReader(sfnt_bytes)
                        sfnt_reader.seek(12)

                        num_tables = sfnt_reader.read_u16()

                        for _ in range(num_tables):
                            tag = sfnt_reader.read_tag()
                            checksum = sfnt_reader.read_u32()
                            offset = sfnt_reader.read_u32()
                            length = sfnt_reader.read_u32()

                            if tag == "DSIG":
                                dsig_entry_in_sfnt = {
                                    "tag": tag,
                                    "checksum": checksum,
                                    "offset": offset,
                                    "length": length,
                                }
                                break
                    except Exception:
                        dsig_entry_in_sfnt = None

                    if dsig_entry_in_sfnt is not None:
                        stored_dsig_checksum = dsig_entry_in_sfnt["checksum"]

                        if stored_dsig_checksum != expected_dsig_checksum:
                            warnings.append(
                                _build_warning(
                                    code="dsig-table-checksum-mismatch",
                                    severity=_SEVERITY_BLOCKER,
                                    message=(
                                        f"DSIG table checksum mismatch. "
                                        f"Stored: 0x{stored_dsig_checksum:08X}, "
                                        f"Expected: 0x{expected_dsig_checksum:08X}"
                                    ),
                                    recommendation="Re-embed DSIG table with correct checksum.",
                                    reason=(
                                        "The DSIG table checksum stored in the sfnt directory "
                                        "does not match the computed checksum of the DSIG data."
                                    ),
                                    next_action="Re-add DSIG table to the font with correct checksum computation.",
                                )
                            )

        return {
            "status": "valid" if len(warnings) == 0 else "issues_found",
            "issue_count": len(warnings),
            "blocker_count": sum(1 for w in warnings if w.get("severity") == "blocker"),
            "warning_count": sum(1 for w in warnings if w.get("severity") == "warning"),
            "issues": warnings,
        }

    @classmethod
    def audit_outline_complexity(
        cls,
        font: Font,
        *,
        point_threshold: int = 500,
    ) -> dict[str, object]:
        """Audit glyph outline complexity and flag heavyweight glyphs.

        Args:
            font: Font instance to analyze.
            point_threshold: Glyphs with more points than this value are flagged as heavy.

        Returns:
            Dict with:
            - status: "valid" | "heavy_glyphs_found"
            - issue_count: total glyphs exceeding threshold
            - blocker_count: 0 (outline complexity never blocks)
            - warning_count: count of heavy glyphs
            - issues: list of warning dicts for heavy glyphs
            - metrics: summary metrics dict from OutlineComplexityReport
        """
        analyzer = OutlineComplexityAnalyzer(point_threshold=point_threshold)
        report = analyzer.analyze(font)

        issues: list[dict[str, object]] = []
        for glyph in report.flagged_glyphs:
            glyph_name = glyph.glyph_name or f"gid:{glyph.glyph_id}"
            issues.append(
                _build_warning(
                    code="heavy-glyph-outline",
                    severity="warning",
                    message=(
                        f"Glyph '{glyph_name}' has {glyph.num_points} points "
                        f"(threshold: {point_threshold})"
                    ),
                    recommendation=(
                        "Review glyph outline complexity; consider simplifying or splitting into composites."
                    ),
                    reason=(
                        f"High point count ({glyph.num_points}) may impact rendering performance."
                    ),
                    next_action=(
                        "Use a font editor to reduce path complexity or decompose into components."
                    ),
                )
            )

        return {
            "status": "valid" if len(issues) == 0 else "heavy_glyphs_found",
            "issue_count": len(issues),
            "blocker_count": 0,
            "warning_count": len(issues),
            "issues": issues,
            "metrics": report.to_dict(),
        }

    @classmethod
    def audit_style_linking_ribbi(cls, font: Font) -> dict[str, object]:
        """Audit style-linking and RIBBI naming consistency for TTF fonts.

        Checks:
        - OS/2.fsSelection bits match the font's style label
        - Legacy style name (Name ID 2) matches expected RIBBI labels
        - Typographic style name (Name ID 17) consistency

        Args:
            font: Font instance to audit.

        Returns:
            Dict with:
            - status: "valid" | "issues_found"
            - issue_count: total style-linking/ribbi issues
            - blocker_count: 0 (style-linking mismatches are warnings)
            - warning_count: count of warnings
            - issues: list of warning dicts
        """
        warnings: list[dict[str, object]] = []

        if not isinstance(font, TtfFont):
            return {
                "status": "valid",
                "issue_count": 0,
                "blocker_count": 0,
                "warning_count": 0,
                "issues": [],
            }

        tables = font.ttf_tables
        os2_table = tables.os2

        if os2_table is None:
            return {
                "status": "valid",
                "issue_count": 0,
                "blocker_count": 0,
                "warning_count": 0,
                "issues": [],
            }

        fs_selection = os2_table.fs_selection

        name_table = tables.name
        legacy_style_name = None
        typographic_style_name = None

        if name_table is not None:
            legacy_style_name = name_table.get(2)
            typographic_style_name = name_table.get(17)

        expected_style_labels = []
        actual_style_labels = []

        if (fs_selection & 0x0201) == 0x0201:
            expected_style_labels.append("Bold Italic")
            actual_style_labels.append("BoldItalic")
        elif (fs_selection & 0x0200) == 0x0200:
            expected_style_labels.append("Bold")
            actual_style_labels.append("Bold")
        elif (fs_selection & 0x0001) == 0x0001:
            expected_style_labels.append("Italic")
            actual_style_labels.append("Italic")
        else:
            expected_style_labels.append("Regular")
            actual_style_labels.append("Regular")

        if legacy_style_name:
            legacy_lower = legacy_style_name.lower().replace(" ", "")
            for expected in expected_style_labels:
                expected_lower = expected.lower().replace(" ", "")
                if legacy_lower != expected_lower:
                    warnings.append(
                        _build_warning(
                            code="style-linking-mismatch",
                            severity="warning",
                            message=(
                                f"OS/2.fsSelection indicates '{expected}' "
                                f"but legacy style name (ID 2) is '{legacy_style_name}'"
                            ),
                            recommendation=(
                                "Align font style naming with OS/2.fsSelection bits."
                            ),
                            reason=(
                                "OS/2.fsSelection bits should match the font's style label "
                                "for proper style linking in operating systems and applications."
                            ),
                            next_action=(
                                "Use a font editor to fix OS/2.fsSelection bits (0x0040=Regular, "
                                "0x0200=Bold, 0x0001=Italic, 0x0201=Bold Italic) "
                                "and update legacy style name (Name ID 2) to match."
                            ),
                        )
                    )
                    break

        if typographic_style_name:
            typographic_lower = typographic_style_name.lower().replace(" ", "")
            for actual in actual_style_labels:
                actual_lower = actual.lower().replace(" ", "")
                if typographic_lower != actual_lower:
                    warnings.append(
                        _build_warning(
                            code="ribbi-consistency",
                            severity="warning",
                            message=(
                                f"Typographic style name (ID 17) '{typographic_style_name}' "
                                f"does not match expected RIBBI label '{actual}'"
                            ),
                            recommendation=(
                                "Ensure typographic style name (Name ID 17) matches RIBBI pattern."
                            ),
                            reason=(
                                "Typographic style names should follow RIBBI (Regular, Italic, Bold, Bold Italic) "
                                "pattern for consistent font matching across applications."
                            ),
                            next_action=(
                                "Use a font editor to update Name ID 17 (typographic style name) "
                                "to match the RIBBI pattern."
                            ),
                        )
                    )
                    break

        return {
            "status": "valid" if len(warnings) == 0 else "issues_found",
            "issue_count": len(warnings),
            "blocker_count": 0,
            "warning_count": len(warnings),
            "issues": warnings,
        }

    @classmethod
    def audit_cff_integrity(cls, font: Font) -> dict[str, object]:
        """Audit CFF/CFF2 CharString count and FDSelect mapping integrity.

        Args:
            font: Font instance to audit.

        Returns:
            Dict with:
            - status: "valid" | "issues_found" | "not_applicable"
            - issue_count: total number of issues
            - blocker_count: count of blocker-severity issues
            - warning_count: count of warning-severity issues
            - issues: list of warning dicts
            - analysis: full audit result dict (or None if not applicable)
        """
        from aspose_font._font_base import FontType

        font_type = font.font_type
        if font_type not in (FontType.CFF, FontType.OTF):
            return {
                "status": "not_applicable",
                "issue_count": 0,
                "blocker_count": 0,
                "warning_count": 0,
                "issues": [],
                "analysis": None,
            }

        audit_result = cff_audit(font)
        charstring_count = audit_result.get("charstring_count", 0)
        fdselect_valid = audit_result.get("fdselect_valid", True)

        num_glyphs = getattr(font, "num_glyphs", 0)
        if hasattr(font, "ttf_tables") and font.ttf_tables.maxp is not None:
            num_glyphs = font.ttf_tables.maxp.num_glyphs

        warnings: list[dict[str, object]] = []

        if num_glyphs > 0 and charstring_count != num_glyphs:
            diff = abs(charstring_count - num_glyphs)
            if charstring_count < num_glyphs:
                severity = "blocker"
                message = (
                    f"CFF/CFF2 CharString count ({charstring_count}) is less than "
                    f"maxp.numGlyphs ({num_glyphs})."
                )
                recommendation = "Verify font subsetting or rebuild to include all glyphs."
                reason = (
                    f"Missing {diff} CharString(s) may cause rendering errors for "
                    f"affected glyph IDs."
                )
                next_action = (
                    "Re-export or re-subset font to ensure CharString count matches numGlyphs."
                )
            else:
                severity = "warning"
                message = (
                    f"CFF/CFF2 CharString count ({charstring_count}) exceeds maxp.numGlyphs "
                    f"({num_glyphs})."
                )
                recommendation = "Review extra CharStrings and remove unused entries."
                reason = (
                    f"Excess {diff} CharString(s) may indicate incomplete subsetting or "
                    f"corruption."
                )
                next_action = (
                    "Use a font editor to remove unused CharStrings or verify subsetting config."
                )

            warnings.append(
                _build_warning(
                    code="cff-charstring-count-mismatch",
                    severity=severity,
                    message=message,
                    recommendation=recommendation,
                    reason=reason,
                    next_action=next_action,
                )
            )

        if not fdselect_valid:
            severity = "blocker"
            message = "CFF/CFF2 FDSelect table has invalid mapping."
            recommendation = "Verify FDSelect data integrity."
            reason = (
                "FDSelect maps glyph IDs to Font Dictionary indices. Invalid mapping "
                "can cause rendering failures or incorrect glyph substitution."
            )
            next_action = "Rebuild or repair FDSelect table using a font editor."

            warnings.append(
                _build_warning(
                    code="cff-fdselect-invalid",
                    severity=severity,
                    message=message,
                    recommendation=recommendation,
                    reason=reason,
                    next_action=next_action,
                )
            )

        return {
            "status": "valid" if len(warnings) == 0 else "issues_found",
            "issue_count": len(warnings),
            "blocker_count": sum(1 for w in warnings if w.get("severity") == "blocker"),
            "warning_count": sum(1 for w in warnings if w.get("severity") == "warning"),
            "issues": warnings,
            "analysis": {
                "charstring_count": charstring_count,
                "fdselect_valid": fdselect_valid,
                "num_glyphs": num_glyphs,
            },
        }

    @classmethod
    def _check_interpolation_issues(cls, font: Font) -> list[str]:
        """Check for interpolation issues using axis_sampler.validate_interpolation.

        Args:
            font: Font instance to audit.

        Returns:
            List of error message strings describing interpolation violations.
            Empty list if no issues or if font is not variable.
        """
        if not isinstance(font, TtfFont) or not font.is_variable:
            return []
        try:
            return validate_interpolation(font)
        except ValueError:
            return []

    @classmethod
    def audit_fvar_instances(cls, font: Font) -> dict[str, object]:
        """Audit fvar named instances for issues.

        Checks:
        - Duplicate instance names (BLOCKER)
        - Coordinate misalignment relative to axis min/max (WARNING)
        - Missing/mismatched name table subfamily entries (INFO)

        Args:
            font: Font instance to audit.

        Returns:
            Dict with:
            - status: "valid" | "issues_found"
            - issue_count: total fvar-related issues
            - blocker_count: count of blocker-severity issues
            - warning_count: count of warning-severity issues
            - issues: list of warning dicts
        """
        warnings: list[dict[str, object]] = []

        if not isinstance(font, TtfFont):
            return {
                "status": "valid",
                "issue_count": 0,
                "blocker_count": 0,
                "warning_count": 0,
                "issues": [],
            }

        fvar_table = font.ttf_tables.fvar

        if fvar_table is None:
            return {
                "status": "valid",
                "issue_count": 0,
                "blocker_count": 0,
                "warning_count": 0,
                "issues": [],
            }

        name_table = font.ttf_tables.name

        axes_dict: dict[str, AxisRecord] = {}
        for axis in fvar_table.axes:
            axes_dict[axis.tag] = axis

        name_id_to_instances: dict[int, list[NamedInstance]] = {}
        instance_labels: dict[int, str | None] = {}

        for instance in fvar_table.instances:
            name_id = instance.name_id

            if name_id not in name_id_to_instances:
                name_id_to_instances[name_id] = []
            name_id_to_instances[name_id].append(instance)

            if name_table is not None:
                label = name_table.get(name_id)
                instance_labels[name_id] = label
            else:
                instance_labels[name_id] = None

        for name_id, instances in name_id_to_instances.items():
            label = instance_labels.get(name_id, None)
            label_str = label if label is not None else f"<missing_name_id_{name_id}>"

            if len(instances) > 1:
                warnings.append(
                    _build_warning(
                        code="fvar-duplicate-instance-name",
                        severity="blocker",
                        message=(
                            f"Named instance '{label_str}' (name ID {name_id}) "
                            f"appears {len(instances)} time(s)"
                        ),
                        recommendation="Assign unique subfamily name IDs to each named instance",
                        reason=(
                            "Duplicate instance names cause undefined behavior in design apps "
                            "and CSS variable font selection"
                        ),
                        next_action=(
                            "Use a font editor to assign unique Name ID values to duplicate instances"
                        ),
                    )
                )

        for instance in fvar_table.instances:
            for axis_tag, coord in instance.coordinates.items():
                axis = axes_dict.get(axis_tag)

                if axis is None:
                    continue

                min_val = axis.min_value
                max_val = axis.max_value
                default_val = axis.default_value

                if coord < min_val or coord > max_val:
                    warnings.append(
                        _build_warning(
                            code="fvar-coordinate-out-of-range",
                            severity="warning",
                            message=(
                                f"Instance '{instance_labels.get(instance.name_id, '<unknown>')}' "
                                f"has coordinate {coord:.2f} for axis '{axis_tag}' "
                                f"outside valid range [{min_val:.2f}, {max_val:.2f}]"
                            ),
                            recommendation="Adjust coordinate to be within axis min/max range",
                            reason=(
                                "Coordinates outside axis bounds may cause rendering issues "
                                "or be rejected by applications"
                            ),
                            next_action=(
                                "Use a font editor to adjust instance coordinates within axis range"
                            ),
                        )
                    )

                if coord != default_val:
                    coord_diff = coord - default_val
                    if coord_diff < 0:
                        coord_diff_str = f"{abs(coord_diff):.2f} below"
                    else:
                        coord_diff_str = f"{abs(coord_diff):.2f} above"

                    warnings.append(
                        _build_warning(
                            code="fvar-coordinate-offset-from-default",
                            severity="info",
                            message=(
                                f"Instance '{instance_labels.get(instance.name_id, '<unknown>')}' "
                                f"has coordinate {coord:.2f} for axis '{axis_tag}' "
                                f"({coord_diff_str} default {default_val:.2f})"
                            ),
                            recommendation="Verify offset from default is intentional",
                            reason=(
                                "Coordinates offset from axis default may indicate "
                                "intentional design variation or configuration error"
                            ),
                            next_action=(
                                "Confirm instance coordinate is intentional "
                                "or adjust to match axis default"
                            ),
                        )
                    )

        if name_table is None:
            for name_id in sorted(name_id_to_instances.keys()):
                warnings.append(
                    _build_warning(
                        code="fvar-missing-name-table",
                        severity="info",
                        message=(
                            f"Named instance references name ID {name_id} but name table is missing"
                        ),
                        recommendation="Add a name table with subfamily entries for all named instances",
                        reason="Named instances rely on name table entries for display in design applications",
                        next_action="Add a proper name table with subfamily style name records",
                    )
                )

        return {
            "status": "valid" if len(warnings) == 0 else "issues_found",
            "issue_count": len(warnings),
            "blocker_count": sum(1 for w in warnings if w.get("severity") == "blocker"),
            "warning_count": sum(1 for w in warnings if w.get("severity") == "warning"),
            "issues": warnings,
        }

    @classmethod
    def audit_panose(cls, font: Font) -> dict[str, object]:
        """Audit PANOSE classification for all-zero values and monospace consistency.

        Checks:
        - All-zero PANOSE values (INFO)
        - Monospace proportion (6,7,8) vs post.isFixedPitch mismatch (WARNING)
        - Monospace proportion vs hmtx advance width consistency (INFO/WARNING)

        Args:
            font: Font instance to audit.

        Returns:
            Dict with:
            - status: "valid" | "issues_found"
            - issue_count: total panose-related issues
            - blocker_count: 0 (panose issues are never blockers)
            - warning_count: count of warning-severity issues
            - issues: list of warning dicts with code, severity, message, remediation
            - panose: decoded PANOSE fields
            - is_all_zeros: bool indicating all-zero PANOSE
            - is_monospace_proportion: bool or None if OS/2 unavailable
            - monospace_consistency: "consistent" | "mismatch" | "unknown"
        """
        warnings: list[dict[str, object]] = []

        if not isinstance(font, TtfFont):
            return {
                "status": "valid",
                "issue_count": 0,
                "blocker_count": 0,
                "warning_count": 0,
                "issues": [],
                "panose": {
                    "family_type": 0,
                    "serif_style": 0,
                    "weight": 0,
                    "proportion": 0,
                    "contrast": 0,
                    "stroke_var": 0,
                    "arm_style": 0,
                    "letter_form": 0,
                    "midline": 0,
                    "x_height": 0,
                    "raw": (0, 0, 0, 0, 0, 0, 0, 0, 0, 0),
                },
                "is_all_zeros": False,
                "is_monospace_proportion": None,
                "monospace_consistency": "unknown",
            }

        os2_table = font.ttf_tables.os2
        if os2_table is None:
            return {
                "status": "valid",
                "issue_count": 0,
                "blocker_count": 0,
                "warning_count": 0,
                "issues": [],
                "panose": {
                    "family_type": 0,
                    "serif_style": 0,
                    "weight": 0,
                    "proportion": 0,
                    "contrast": 0,
                    "stroke_var": 0,
                    "arm_style": 0,
                    "letter_form": 0,
                    "midline": 0,
                    "x_height": 0,
                    "raw": (0, 0, 0, 0, 0, 0, 0, 0, 0, 0),
                },
                "is_all_zeros": False,
                "is_monospace_proportion": None,
                "monospace_consistency": "unknown",
            }

        panose_bytes = os2_table.panose
        panose_decoded = PanoseAnalyzer.decode_panose(panose_bytes)
        is_all_zeros = PanoseAnalyzer.is_all_zeros(panose_bytes)
        is_monospace_proportion = PanoseAnalyzer.is_monospace_proportion(panose_bytes)

        post_table = font.ttf_tables.post
        hmtx_table = font.ttf_tables.hmtx

        post_is_fixed_pitch = None
        if post_table is not None:
            post_is_fixed_pitch = post_table.is_fixed_pitch

        hmtx_all_equal = None
        if hmtx_table is not None and len(hmtx_table.metrics) > 0:
            advances = [m.advance_width for m in hmtx_table.metrics]
            hmtx_all_equal = all(a == advances[0] for a in advances)

        monospace_consistency = "unknown"

        if is_all_zeros:
            warnings.append(
                _build_warning(
                    code="panose-all-zeros",
                    severity="info",
                    message="PANOSE table contains all-zero values",
                    recommendation="Set PANOSE classification or leave table empty if classification unknown",
                    reason="All-zero PANOSE is invalid per OpenType specification",
                    next_action="Use a font editor to set proper PANOSE values or remove panose table",
                )
            )

        if is_monospace_proportion:
            if post_is_fixed_pitch is not None:
                if post_is_fixed_pitch != 0:
                    monospace_consistency = "consistent"
                else:
                    monospace_consistency = "mismatch"
                    warnings.append(
                        _build_warning(
                            code="panose-monospace-mismatch",
                            severity="warning",
                            message=(
                                "PANOSE monospace proportion contradicts post.isFixedPitch flag"
                            ),
                            recommendation="Align PANOSE proportion with post.isFixedPitch and hmtx advance widths",
                            reason=(
                                "PANOSE proportion 6, 7, or 8 indicates monospace but post.isFixedPitch is 0"
                            ),
                            next_action="Review font metrics and set PANOSE proportion to 4 (normal) if character widths vary",
                        )
                    )
            elif hmtx_all_equal is not None:
                if hmtx_all_equal:
                    monospace_consistency = "unknown"
                    warnings.append(
                        _build_warning(
                            code="panose-monospace-suggestion",
                            severity="info",
                            message=(
                                "hmtx metrics suggest monospace but post.isFixedPitch is 0"
                            ),
                            recommendation="Set post.isFixedPitch = 1 if font has uniform advance widths",
                            reason=(
                                "All hmtx advance widths are equal, indicating monospace, "
                                "but post.isFixedPitch flag is unset"
                            ),
                            next_action="Verify uniform advance widths and set post table isFixedPitch field",
                        )
                    )
                else:
                    monospace_consistency = "mismatch"
                    warnings.append(
                        _build_warning(
                            code="panose-monospace-mismatch",
                            severity="warning",
                            message=(
                                "PANOSE monospace proportion contradicts hmtx advance widths"
                            ),
                            recommendation="Align PANOSE proportion with hmtx advance widths",
                            reason=(
                                "PANOSE proportion 6, 7, or 8 indicates monospace but hmtx shows varying widths"
                            ),
                            next_action="Review font metrics and set PANOSE proportion to 4 (normal) if character widths vary",
                        )
                    )
        else:
            monospace_consistency = "consistent"

        return {
            "status": "valid" if len(warnings) == 0 else "issues_found",
            "issue_count": len(warnings),
            "blocker_count": 0,
            "warning_count": sum(1 for w in warnings if w.get("severity") == "warning"),
            "issues": warnings,
            "panose": panose_decoded,
            "is_all_zeros": is_all_zeros,
            "is_monospace_proportion": is_monospace_proportion,
            "monospace_consistency": monospace_consistency,
        }

    @classmethod
    def audit_composite_integrity(cls, font: Font) -> dict[str, object]:
        """Audit TrueType composite glyph integrity for recursion and bounds issues.

        Args:
            font: Font instance to audit.

        Returns:
            Dict with:
            - status: "valid" | "issues_found"
            - issue_count: total composite issues
            - blocker_count: count of blocker-severity issues
            - warning_count: count of warning-severity issues
            - issues: list of warning dicts
            - recursion_issues: list of GIDs exceeding recursion limit
            - bounds_issues: list of GIDs outside head table bounds
            - clean: bool indicating no issues detected
        """
        if not isinstance(font, TtfFont):
            return {
                "status": "valid",
                "issue_count": 0,
                "blocker_count": 0,
                "warning_count": 0,
                "issues": [],
                "recursion_issues": [],
                "bounds_issues": [],
                "clean": True,
            }

        recursion_result = CompositeAuditor.audit(font)
        bounds_issues_list = CompositeAuditor.check_bounds(font)

        all_issues = list(recursion_result.issues)
        all_issues.extend(bounds_issues_list)

        recursion_issues = list(recursion_result.recursion_overflow_gids)
        bounds_issues_gids = [issue.glyph_id for issue in bounds_issues_list]

        return {
            "status": "valid" if len(all_issues) == 0 else "issues_found",
            "issue_count": len(all_issues),
            "blocker_count": sum(1 for i in all_issues if i.severity == "error"),
            "warning_count": 0,
            "issues": [
                {
                    "code": "composite-recursion-overflow"
                    if "recursion" in issue.message.lower()
                    else "composite-bounds-exceed",
                    "severity": issue.severity,
                    "message": issue.message,
                    "remediation": {
                        "recommendation": "Review composite glyph structure and component references",
                        "reason": issue.message,
                        "next_action": "Use a font editor to fix composite glyph references or bounds",
                    },
                }
                for issue in all_issues
            ],
            "recursion_issues": recursion_issues,
            "bounds_issues": bounds_issues_gids,
            "clean": len(all_issues) == 0,
        }

    @classmethod
    def audit_sfnt_integrity(cls, data: bytes) -> dict[str, object]:
        """Audit SFNT table directory ordering, padding, and checksums.

        Args:
            data: Raw SFNT font binary data (bytes)

        Returns:
            Dict with:
            - status: "valid" | "issues_found"
            - issue_count: total issues detected
            - blocker_count: count of blocker-severity issues
            - warning_count: count of warning-severity issues
            - issues: list of warning dicts with code, severity, message, remediation
        """
        if len(data) < 12:
            return {
                "status": "issues_found",
                "issue_count": 1,
                "blocker_count": 1,
                "warning_count": 0,
                "issues": [
                    _build_warning(
                        code="sfnt-parse-failed",
                        severity="blocker",
                        message="Failed to parse SFNT binary data.",
                        recommendation="Verify font is a valid SFNT file.",
                        reason="Could not parse SFNT header or table directory.",
                        next_action="Check font format or use a font editor to validate.",
                    )
                ],
            }

        version = data[0:4]
        if version not in (b"\x00\x01\x00\x00", b"OTTO", b"true", b"typ1"):
            return {
                "status": "issues_found",
                "issue_count": 1,
                "blocker_count": 1,
                "warning_count": 0,
                "issues": [
                    _build_warning(
                        code="sfnt-invalid-version",
                        severity="blocker",
                        message=f"Invalid SFNT version: {version.hex()}",
                        recommendation="Verify font has valid SFNT version.",
                        reason="SFNT must start with valid version marker.",
                        next_action="Check font format or regenerate font.",
                    )
                ],
            }

        num_tables = int.from_bytes(data[4:6], "big")
        if num_tables == 0:
            return {
                "status": "issues_found",
                "issue_count": 1,
                "blocker_count": 1,
                "warning_count": 0,
                "issues": [
                    _build_warning(
                        code="sfnt-zero-tables",
                        severity="blocker",
                        message="SFNT has zero tables.",
                        recommendation="Font table directory is empty.",
                        reason="A valid font must have at least one table.",
                        next_action="Add required tables to the font.",
                    )
                ],
            }

        directory_size = 12 + num_tables * 16
        if len(data) < directory_size:
            return {
                "status": "issues_found",
                "issue_count": 1,
                "blocker_count": 1,
                "warning_count": 0,
                "issues": [
                    _build_warning(
                        code="sfnt-directory-truncated",
                        severity="blocker",
                        message=(
                            f"SFNT too small for table directory. "
                            f"Expected {directory_size} bytes, got {len(data)}"
                        ),
                        recommendation="Font data is truncated.",
                        reason="Table directory is incomplete.",
                        next_action="Check font file integrity or regenerate font.",
                    )
                ],
            }

        from aspose_font.sfnt_repair import (
            _detect_issues,
            _extract_table_data,
            _parse_sfnt_directory,
        )

        try:
            tables = _parse_sfnt_directory(data, num_tables)
            table_data = _extract_table_data(data, tables)
        except Exception:
            return {
                "status": "issues_found",
                "issue_count": 1,
                "blocker_count": 1,
                "warning_count": 0,
                "issues": [
                    _build_warning(
                        code="sfnt-parse-failed",
                        severity="blocker",
                        message="Failed to parse SFNT table directory.",
                        recommendation="Verify font has valid directory structure.",
                        reason="Could not parse table directory entries.",
                        next_action="Use a font editor to validate directory structure.",
                    )
                ],
            }

        tables_dict = {t.tag: t for t in tables}
        issues = _detect_issues(tables, table_data, tables_dict)

        warnings: list[dict[str, object]] = []

        for issue in issues:
            if issue.startswith("checksum-mismatch:"):
                parts = issue.split(":")
                tag = parts[1]
                stored = int(parts[2].split("=")[1], 16)
                computed = int(parts[3].split("=")[1], 16)
                warnings.append(
                    _build_warning(
                        code="sfnt-table-checksum-mismatch",
                        severity="blocker",
                        message=(
                            f"Table '{tag}' has incorrect checksum. "
                            f"Stored: 0x{stored:08X}, Computed: 0x{computed:08X}"
                        ),
                        recommendation=f"Recalculate and store correct checksum for table '{tag}'.",
                        reason=(
                            f"Table '{tag}' checksum in directory does not match the computed value. "
                            "This violates SFNT specification and may cause validation failures."
                        ),
                        next_action=(
                            f"Use a font editor to recalculate checksum for table '{tag}' "
                            "or rebuild the font entirely."
                        ),
                    )
                )
            elif issue.startswith("order-mismatch:"):
                current_match = issue.split("current=")[1].split(",")[0]
                expected_match = issue.split("expected=")[1]
                current_tags = current_match.strip("[]").split(", ")
                expected_tags = expected_match.strip("[]").split(", ")
                warnings.append(
                    _build_warning(
                        code="sfnt-directory-order-mismatch",
                        severity="warning",
                        message=(
                            f"SFNT table directory not sorted alphabetically. "
                            f"Expected: {expected_tags}, Actual: {current_tags}"
                        ),
                        recommendation="Reorder table directory entries alphabetically by tag.",
                        reason="SFNT specification requires table directory sorted by tag string.",
                        next_action=(
                            "Use `aspose-font sfnt-repair` or rebuild font to sort table directory."
                        ),
                    )
                )

        return {
            "status": "valid" if len(warnings) == 0 else "issues_found",
            "issue_count": len(warnings),
            "blocker_count": sum(1 for w in warnings if w.get("severity") == "blocker"),
            "warning_count": sum(1 for w in warnings if w.get("severity") == "warning"),
            "issues": warnings,
        }

    @classmethod
    def _build_hinting_profile(cls, font: Font) -> dict[str, object]:
        """Build hinting complexity profile for QA report.

        Returns a dict with:
        - complexity: "none" | "light" | "moderate" | "heavy"
        - total_instructions: int
        - max_per_glyph_instructions: int
        - fpgm_instructions: int
        - prep_instructions: int
        - glyf_instructions: int
        - fpgm_byte_size: int
        - prep_byte_size: int
        - instruction_categories: dict[str, int]
        """


        if not isinstance(font, TtfFont):
            return {
                "complexity": "none",
                "total_instructions": 0,
                "max_per_glyph_instructions": 0,
                "fpgm_instructions": 0,
                "prep_instructions": 0,
                "glyf_instructions": 0,
                "fpgm_byte_size": 0,
                "prep_byte_size": 0,
                "instruction_categories": {},
            }

        tables = font.ttf_tables
        disassembler = InstructionDisassembler()

        fpgm_instructions = 0
        fpgm_byte_size = 0
        prep_instructions = 0
        prep_byte_size = 0
        glyf_instruction_counts: list[int] = []

        if tables.fpgm is not None and tables.fpgm.code is not None:
            fpgm_byte_size = len(tables.fpgm.code)
            fpgm_instructions = len(disassembler.disassemble(tables.fpgm.code))

        if tables.prep is not None and tables.prep.code is not None:
            prep_byte_size = len(tables.prep.code)
            prep_instructions = len(disassembler.disassemble(tables.prep.code))

        if tables.glyf is not None and tables.loca is not None and tables.hmtx is not None:
            parser = TtfGlyphParser(tables.loca, tables.glyf, tables.hmtx)
            for gid in range(font.num_glyphs):
                glyph = parser.parse(GlyphId(gid))
                if glyph.path is not None and hasattr(glyph.path, "_instructions"):
                    bytecode = glyph.path._instructions
                    if bytecode is not None and len(bytecode) > 0:
                        glyf_instruction_counts.append(len(disassembler.disassemble(bytecode)))
                    else:
                        glyf_instruction_counts.append(0)
                else:
                    glyf_instruction_counts.append(0)

        total_instructions = fpgm_instructions + prep_instructions + sum(glyf_instruction_counts)
        max_per_glyph_instructions = max(glyf_instruction_counts) if glyf_instruction_counts else 0

        if total_instructions == 0:
            complexity = "none"
        elif total_instructions <= 50:
            complexity = "light"
        elif total_instructions <= 200:
            complexity = "moderate"
        else:
            complexity = "heavy"

        instruction_categories = cls._count_instruction_categories(
            font, disassembler, glyf_instruction_counts
        )

        return {
            "complexity": complexity,
            "total_instructions": total_instructions,
            "max_per_glyph_instructions": max_per_glyph_instructions,
            "fpgm_instructions": fpgm_instructions,
            "prep_instructions": prep_instructions,
            "glyf_instructions": sum(glyf_instruction_counts),
            "fpgm_byte_size": fpgm_byte_size,
            "prep_byte_size": prep_byte_size,
            "instruction_categories": instruction_categories,
        }

    @staticmethod
    def _count_instruction_categories(
        font: Font,
        disassembler: InstructionDisassembler,
        glyf_instruction_counts: list[int],
    ) -> dict[str, int]:
        from aspose_font.ttf.font import TtfFont

        categories: dict[str, int] = {}

        if not isinstance(font, TtfFont):
            return categories

        tables = font.ttf_tables

        if tables.fpgm is not None and tables.fpgm.code is not None:
            instructions = disassembler.disassemble(tables.fpgm.code)
            for instr in instructions:
                category = instr.mnemonic.split("_")[0]
                categories[category] = categories.get(category, 0) + 1

        if tables.prep is not None and tables.prep.code is not None:
            instructions = disassembler.disassemble(tables.prep.code)
            for instr in instructions:
                category = instr.mnemonic.split("_")[0]
                categories[category] = categories.get(category, 0) + 1

        if tables.glyf is not None and tables.loca is not None and tables.hmtx is not None:
            from aspose_font.ttf.glyph import TtfGlyphParser

            parser = TtfGlyphParser(tables.loca, tables.glyf, tables.hmtx)
            for gid in range(font.num_glyphs):
                glyph = parser.parse(GlyphId(gid))
                if glyph.path is not None and hasattr(glyph.path, "_instructions"):
                    bytecode = glyph.path._instructions
                    if bytecode is not None and len(bytecode) > 0:
                        instructions = disassembler.disassemble(bytecode)
                        for instr in instructions:
                            category = instr.mnemonic.split("_")[0]
                            categories[category] = categories.get(category, 0) + 1

        return categories

    @staticmethod
    def _next_actions(
        font: Font,
        *,
        coverage: dict[str, object] | None,
        warnings: list[dict[str, object]],
        compatibility: dict[str, object] | None = None,
    ) -> list[dict[str, str]]:
        warning_codes = {str(item.get("code", "")) for item in warnings}
        actions: list[dict[str, str]] = []
        if coverage is None:
            actions.append(
                {
                    "code": "add-coverage-inputs",
                    "label": "Run QA with preset/text/codepoint inputs for web readiness.",
                    "priority": "high",
                    "severity_affected": "info",
                }
            )
        if "missing-requested-codepoints" in warning_codes:
            actions.append(
                {
                    "code": "review-missing-codepoints",
                    "label": "Review missing glyphs or adjust the web coverage request.",
                    "priority": "high",
                    "severity_affected": "warning",
                }
            )
        if isinstance(font, TtfFont) and font.is_variable:
            actions.append(
                {
                    "code": "review-variable-instances",
                    "label": "Review named instances and export mode before web handoff.",
                    "priority": "medium",
                    "severity_affected": "info",
                }
            )
        if compatibility is not None:
            actions.append(
                {
                    "code": "review-compatibility-reports",
                    "label": "Review compatibility diagnostics in the QA package.",
                    "priority": "medium",
                    "severity_affected": "info",
                }
            )
        actions.append(
            {
                "code": "build-web-package",
                "label": "Use web-build or WebFontBuilder for a production web package.",
                "priority": "medium",
                "severity_affected": "info",
            }
        )
        return actions


def _artifacts_html(artifacts: list[object]) -> str:
    artifact_items = ""
    preview_html = ""
    for artifact in artifacts:
        if not isinstance(artifact, dict):
            continue
        path = artifact.get("path", "")
        label = artifact.get("label", "")
        kind = artifact.get("kind", "")
        media_type = artifact.get("media_type", "")
        artifact_items += (
            "<li>"
            f"<a href=\"{_escape_attr(path)}\">{_escape(label)}</a> "
            f"<code>{_escape(kind)}</code> {_escape(media_type)}"
            "</li>\n"
        )
        if kind == "preview":
            preview_html += (
                "  <figure>\n"
                f"    <img src=\"{_escape_attr(path)}\" alt=\"{_escape(label)}\" style=\"max-width:100%;height:auto;border:1px solid #ddd\">\n"
                f"    <figcaption>{_escape(label)}</figcaption>\n"
                "  </figure>\n"
            )
    if not artifact_items:
        return ""
    return (
        "  <h2>Artifacts</h2>\n"
        f"{preview_html}"
        f"  <ul>{artifact_items}</ul>\n"
    )


def _coverage_html(coverage: object) -> str:
    if not isinstance(coverage, dict):
        return "  <p>No coverage request was included.</p>\n"
    groups = "".join(
        "<li>"
        f"{_escape(group.get('kind', 'group'))} {_escape(group.get('label', ''))}: "
        f"{_escape(group.get('covered_count', 0))}/{_escape(group.get('requested_count', 0))} covered"
        "</li>\n"
        for group in _list(coverage.get("groups"))
        if isinstance(group, dict)
    )
    return (
        "  <table><tbody>\n"
        f"    <tr><th>Requested</th><td>{_escape(coverage.get('requested_count', 0))}</td></tr>\n"
        f"    <tr><th>Covered</th><td>{_escape(coverage.get('covered_count', 0))}</td></tr>\n"
        f"    <tr><th>Missing</th><td>{_escape(coverage.get('missing_count', 0))}</td></tr>\n"
        f"    <tr><th>Fully covered</th><td>{_escape(coverage.get('fully_covered', False))}</td></tr>\n"
        "  </tbody></table>\n"
        f"  <ul>{groups}</ul>\n"
    )


def _dict(value: object) -> dict[str, object]:
    return value if isinstance(value, dict) else {}


def _list(value: object) -> list[object]:
    return value if isinstance(value, list) else []


def _escape(value: object) -> str:
    return html.escape("" if value is None else str(value))


def _escape_attr(value: object) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def _build_warning(
    code: str,
    severity: str,
    message: str,
    recommendation: str,
    reason: str,
    next_action: str,
) -> dict[str, object]:
    return {
        "code": code,
        "severity": severity,
        "message": message,
        "remediation": {
            "recommendation": recommendation,
            "reason": reason,
            "next_action": next_action,
        },
    }


def _check_identity_issues(font: Font) -> list[dict[str, object]]:
    warnings: list[dict[str, object]] = []
    identity_problems: list[tuple[str, str, str, str]] = []

    if not font.font_name:
        identity_problems.append((
            "missing-font-name",
            "Font missing required font name record.",
            "Add fontName (strings 6) and fontNameEn (strings 6, 3, 1) name records.",
            "Name records are required for OS font installation and web @font-face rules.",
        ))

    if not font.font_family:
        identity_problems.append((
            "missing-family-name",
            "Font missing required family name record.",
            "Add fontFamily (strings 1) and fontFamilyEn (strings 1, 3, 1) name records.",
            "Family name is required for CSS font-family matching and app menu installation.",
        ))

    for code, message, recommendation, reason in identity_problems:
        warnings.append(_build_warning(
            code=code,
            severity=_SEVERITY_BLOCKER,
            message=message,
            recommendation=recommendation,
            reason=reason,
            next_action="Review NameTable and add missing name entries.",
        ))

    return warnings


def _check_localization_coverage(font: Font) -> dict[str, object]:
    from aspose_font.ttf.tables.name import NameTable

    if not isinstance(font, TtfFont):
        return {
            "ltag_present": False,
            "language_count": 0,
            "languages": [],
        }

    ltag = font.ttf_tables.ltag

    if ltag is None:
        return {
            "ltag_present": False,
            "language_count": 0,
            "languages": [],
        }

    languages = list(ltag.tags)

    ESSENTIAL_NAME_IDS = (1, 2, 3, 4, 16, 17, 0)

    language_name_map: dict[str, dict[int, str]] = {}
    name_table = font.ttf_tables.name
    if name_table:
        for record in name_table.records:
            lang_key = NameTable.language_key(record.platform_id, record.language_id)
            if lang_key not in language_name_map:
                language_name_map[lang_key] = {}
            language_name_map[lang_key][record.name_id] = record.value

    missing_strings: list[dict[str, object]] = []
    for lang in languages:
        normalized_lang = _normalize_language_code(lang)

        for name_id in ESSENTIAL_NAME_IDS:
            found = False

            if lang in language_name_map and name_id in language_name_map[lang]:
                found = True
            if not found:
                for key, value in language_name_map.items():
                    if _normalize_language_code(key) == normalized_lang and name_id in value:
                        found = True
                        break

            if not found:
                missing_strings.append({
                    "language": lang,
                    "name_id": name_id,
                    "name_id_label": _name_id_label(name_id),
                })

    return {
        "ltag_present": True,
        "language_count": len(languages),
        "languages": languages,
        "has_name_table": name_table is not None,
        "language_name_coverage": {
            lang: list(language_name_map.get(lang, {}).keys())
            for lang in languages
        },
        "missing_strings": missing_strings,
    }


def _name_id_label(name_id: int) -> str:
    labels = {
        0: "copyright",
        1: "family",
        2: "style",
        3: "full_name",
        4: "postscript_name",
        16: "typographic_family",
        17: "typographic_style",
    }
    return labels.get(name_id, f"name_{name_id}")


def _normalize_language_code(language: str) -> str:
    return language.strip().replace("_", "-").casefold()


def _build_localization_warnings(localization_audit: dict[str, object]) -> list[dict[str, object]]:
    warnings: list[dict[str, object]] = []

    missing_strings = localization_audit.get("missing_strings", [])
    languages = localization_audit.get("languages", [])

    if not missing_strings:
        return warnings

    severity = _SEVERITY_WARNING if len(missing_strings) < 5 else _SEVERITY_BLOCKER

    warnings.append(
        _build_warning(
            code="missing-localized-strings",
            severity=severity,
            message=(
                f"Localization audit found {len(missing_strings)} missing string(s) "
                f"across {len(languages)} language(s)."
            ),
            recommendation="Add name records for all essential name IDs for each declared language.",
            reason="Multilingual fonts should include family, style, and other essential names in each language.",
            next_action="Use a font editor to add missing localized name records.",
        )
    )

    return warnings


def _build_readiness(warnings: list[dict[str, object]]) -> dict[str, object]:
    total_score = 100
    prioritized_causes: list[dict[str, object]] = []

    for warning in warnings:
        severity = warning.get("severity", _SEVERITY_INFO)
        weight = _SEVERITY_WEIGHTS.get(severity, 0)
        code = warning.get("code", "unknown")

        total_score -= weight

        prioritized_causes.append({
            "code": code,
            "severity": severity,
            "weight": weight,
            "message": warning.get("message", ""),
        })

    severity_order = {_SEVERITY_BLOCKER: 0, _SEVERITY_WARNING: 1, _SEVERITY_INFO: 2}
    prioritized_causes.sort(key=lambda x: severity_order.get(x["severity"], 3))

    score = max(0, min(100, total_score))
    status = _score_to_status(score)

    return {
        "score": score,
        "status": status,
        "prioritized_causes": prioritized_causes,
    }


def _score_to_status(score: int) -> str:
    if score >= 90:
        return "ready"
    elif score >= 70:
        return "warning"
    elif score >= 50:
        return "caution"
    else:
        return "blocked"


def _severity_color(severity: str) -> str:
    return {
        _SEVERITY_BLOCKER: "#ef4444",
        _SEVERITY_WARNING: "#eab308",
        _SEVERITY_INFO: "#3b82f6",
    }.get(severity, "#6b7280")


def _remediation_html(remediation: object) -> str:
    if not isinstance(remediation, dict):
        return ""
    rec = _escape(remediation.get("recommendation", ""))
    reason = _escape(remediation.get("reason", ""))
    next_action = _escape(remediation.get("next_action", ""))
    return (
        f"<div style=\"margin-top:.25rem;font-size:.85rem;\">"
        f"<strong>→ {rec}</strong><br/>"
        f"<em>Because: {reason}</em><br/>"
        f"<strong>Action:</strong> {next_action}"
        f"</div>")


def _build_axes_summary_text(font: TtfFont) -> str:
    parts = [f"{font.font_family or 'Unknown Font'}"]
    parts.append(f"Axis count: {len(font.variable_axes)}")
    parts.append("")
    for axis in font.variable_axes:
        parts.append(f"{axis.tag:4s}  min: {axis.min_value:8.2f}  default: {axis.default_value:8.2f}  max: {axis.max_value:8.2f}")
    return "\n".join(parts)


def _build_instances_summary_text(font: TtfFont) -> str:
    parts = [f"{font.font_family or 'Unknown Font'}"]
    parts.append(f"Named instances: {len(font.variable_instances)}")
    parts.append("")
    for instance in font.variable_instances[:4]:
        label = instance.name("en") or instance.label
        coords = ", ".join(f"{k}={v:.2f}" for k, v in sorted(instance.coordinates.items()))
        parts.append(f"{label:30s}  [{coords}]")
    return "\n".join(parts)


def _build_coverage_summary_text(font: Font, coverage: dict[str, object]) -> str:
    parts = [f"{font.font_family or 'Unknown Font'}"]
    requested = int(coverage.get("requested_count", 0))
    covered = int(coverage.get("covered_count", 0))
    parts.append(f"Web coverage: {covered}/{requested} codepoints")

    groups = coverage.get("groups", [])
    if groups:
        parts.append("")
        for group in groups[:5]:
            group_label = group.get("label", "")
            covered_count = group.get("covered_count", 0)
            requested_count = group.get("requested_count", 0)
            parts.append(f"  {group_label:20s} {covered_count:4d}/{requested_count:4d}")

    return "\n".join(parts)


def _build_html(payload: dict[str, object]) -> str:
    identity = _dict(payload.get("identity"))
    metrics = _dict(payload.get("metrics"))
    variable = _dict(payload.get("variable"))
    coverage = payload.get("coverage")
    artifacts = _list(payload.get("artifacts"))
    warnings = _list(payload.get("warnings"))
    readiness = payload.get("readiness")
    actions = _list(payload.get("next_actions"))
    decision = payload.get("decision")
    delta_summary = payload.get("delta_summary")
    size_summary = payload.get("size_summary")
    stat_integrity = payload.get("stat_integrity")
    localization = payload.get("localization")
    hinting = payload.get("hinting")
    integrity_audits = payload.get("integrity_audits")
    vertical_metrics = payload.get("vertical_metrics_audit")
    horizontal_metrics = payload.get("horizontal_metrics_audit")
    head_maxp_audit = payload.get("head_maxp_audit")
    style_linking_ribbi = payload.get("style_linking_ribbi_audit")
    cff_integrity_audit = payload.get("cff_integrity_audit")
    fvar_instance_audit = payload.get("fvar_instance_audit")
    panose_audit = payload.get("panose_audit")
    interpolation_issues = payload.get("interpolation_issues")
    features = payload.get("features")

    readiness_score = int(readiness.get("score", 100)) if readiness else 100
    readiness_status = str(readiness.get("status", "ready")) if readiness else "ready"
    readiness_color = {
        "ready": "#22c55e",
        "warning": "#eab308",
        "caution": "#f97316",
        "blocked": "#ef4444",
    }.get(readiness_status, "#6b7280")

    warning_items = "".join(
        "<li>"
        f"<strong style=\"color:{_severity_color(item.get('severity', 'info'))}\">"
        f"{_escape(item.get('severity', 'info'))}</strong> "
        f"{_escape(item.get('code', 'warning'))}: {_escape(item.get('message', ''))}"
        f"{_remediation_html(item.get('remediation'))}"
        "</li>\n"
        for item in warnings
        if isinstance(item, dict)
    ) or "<li>No warnings.</li>\n"
    action_items = "".join(
        f"<li><strong>{_escape(item.get('code', 'action'))}</strong>: {_escape(item.get('label', ''))}</li>\n"
        for item in actions
        if isinstance(item, dict)
    )
    axis_items = "".join(
        "<li>"
        f"<strong>{_escape(axis.get('tag', ''))}</strong> "
        f"{_escape(axis.get('label', ''))}: {_escape(axis.get('range_summary', ''))}"
        "</li>\n"
        for axis in _list(variable.get("axes"))
        if isinstance(axis, dict)
    ) or "<li>Static font or no variable axes.</li>\n"

    coverage_html = _coverage_html(coverage)
    artifacts_html = _artifacts_html(artifacts)
    return (
        "<!doctype html>\n"
        "<html lang=\"en\">\n"
        "<head>\n"
        "  <meta charset=\"utf-8\">\n"
        f"  <title>{_escape(identity.get('font_family', 'Font'))} QA Report</title>\n"
        "  <style>body{font-family:system-ui,sans-serif;line-height:1.45;margin:2rem;max-width:900px}"
        "table{border-collapse:collapse;width:100%;margin:1rem 0}td,th{border:1px solid #ddd;padding:.45rem;text-align:left}"
        "code{background:#f5f5f5;padding:.1rem .25rem}"
        ".readiness-badge{display:inline-block;padding:.25rem .75rem;border-radius:.375rem;color:#fff;font-weight:600}"
        "</style>\n"
        "</head>\n"
        "<body>\n"
        "  <h1>Font QA Report</h1>\n"
        "  <h2>Summary</h2>\n"
        "  <table><tbody>\n"
        f"    <tr><th>Source</th><td>{_escape(identity.get('source', ''))}</td></tr>\n"
        f"    <tr><th>Format</th><td>{_escape(identity.get('format', ''))}</td></tr>\n"
        f"    <tr><th>Family</th><td>{_escape(identity.get('font_family', ''))}</td></tr>\n"
        f"    <tr><th>Style</th><td>{_escape(identity.get('font_style', ''))}</td></tr>\n"
        f"    <tr><th>Glyphs</th><td>{_escape(identity.get('num_glyphs', ''))}</td></tr>\n"
        f"    <tr><th>Variable</th><td>{_escape(variable.get('is_variable', False))}</td></tr>\n"
        "  </tbody></table>\n"
        "  <h2>Readiness</h2>\n"
        "  <table><tbody>\n"
        f"    <tr><th>Score</th><td><span class=\"readiness-badge\" style=\"background-color:{readiness_color}\">{readiness_score}</span> ({readiness_status})</td></tr>\n"
        f"    <tr><th>Issues</th><td>{len(warnings)}</td></tr>\n"
        f"    <tr><th>Blockers</th><td>{sum(1 for w in warnings if isinstance(w,dict) and w.get('severity')=='blocker')}</td></tr>\n"
        "  </tbody></table>\n"
        f"  <p>{_escape(readiness.get('prioritized_causes', [])[0].get('message', '')) if readiness and isinstance(readiness.get('prioritized_causes'),list) and len(readiness.get('prioritized_causes', [])) > 0 else ''}</p>\n"
        "  <h2>Metrics</h2>\n"
        "  <table><tbody>\n"
        f"    <tr><th>Units per em</th><td>{_escape(metrics.get('units_per_em', ''))}</td></tr>\n"
        f"    <tr><th>Ascender</th><td>{_escape(metrics.get('ascender', ''))}</td></tr>\n"
        f"    <tr><th>Descender</th><td>{_escape(metrics.get('descender', ''))}</td></tr>\n"
        f"    <tr><th>Line gap</th><td>{_escape(metrics.get('line_gap', ''))}</td></tr>\n"
        "  </tbody></table>\n"
        "  <h2>Variable Axes</h2>\n"
        f"  <p>Axes: {_escape(variable.get('axis_count', 0))}; named instances: {_escape(variable.get('named_instance_count', 0))}</p>\n"
        f"  <ul>{axis_items}</ul>\n"
        "  <h2>Coverage</h2>\n"
        f"{coverage_html}"
        f"{artifacts_html}"
        f"{_stat_integrity_html(stat_integrity)}"
        f"{_hinting_html(hinting)}"
        f"{_integrity_audits_html(integrity_audits)}"
        f"{_vertical_metrics_audit_html(vertical_metrics)}"
        f"{_horizontal_metrics_audit_html(horizontal_metrics)}"
        f"{_head_maxp_audit_html(head_maxp_audit)}"
        f"{_localization_html(localization)}"
        f"{_style_linking_ribbi_audit_html(style_linking_ribbi)}"
        f"{_cff_integrity_audit_html(cff_integrity_audit)}"
        f"{_fvar_instance_audit_html(fvar_instance_audit)}"
        f"{_panose_audit_html(panose_audit)}"
        f"{_interpolation_issues_html(interpolation_issues)}"
        "  <h2>Warnings</h2>\n"
        f"  <ul>{warning_items}</ul>\n"
        "  <h2>Next Actions</h2>\n"
        f"  <ul>{action_items}</ul>\n"
        f"{_decision_summary_html(decision)}"
        f"{_delta_summary_html(delta_summary)}"
        f"{_size_summary_html(size_summary)}"
        f"{_features_html(features)}"
        "</body>\n"
        "</html>\n"
    )


def _delta_summary_html(delta_summary: object) -> str:
    if not isinstance(delta_summary, dict):
        return ""
    title = _escape(delta_summary.get("text", "Delta Summary"))
    glyph_count = delta_summary.get("glyph_count", 0)
    total_movement = delta_summary.get("total_point_movement", 0)
    max_movement = delta_summary.get("max_point_movement", 0)
    return (
        "  <h2>Variable Delta Summary</h2>\n"
        f"  <p><strong>Sample text:</strong> {title}</p>\n"
        "  <table><tbody>\n"
        f"    <tr><th>Glyphs analyzed</th><td>{_escape(glyph_count)}</td></tr>\n"
        f"    <tr><th>Total point movement</th><td>{_escape(total_movement)}</td></tr>\n"
        f"    <tr><th>Max point movement</th><td>{_escape(max_movement)}</td></tr>\n"
        "  </tbody></table>\n"
    )


def _decision_summary_html(decision: object) -> str:
    if not isinstance(decision, dict):
        return ""
    action = _escape(decision.get("recommended_action", "unknown"))
    rationale_list = _list(decision.get("rationale", []))
    rationale_items = "".join(
        f"<li>{_escape(item)}</li>\n" for item in rationale_list if isinstance(item, str)
    )
    return (
        "  <h2>Decision Analytics</h2>\n"
        "  <table><tbody>\n"
        f"    <tr><th>Recommended Action</th><td><strong>{action}</strong></td></tr>\n"
        "  </tbody></table>\n"
        f"  <h3>Rationale</h3>\n"
        f"  <ul>{rationale_items}</ul>\n"
    )


def _size_summary_html(size_summary: object) -> str:
    if not isinstance(size_summary, dict):
        return ""
    current = size_summary.get("current_size_bytes", 0)
    source = size_summary.get("source_size_bytes")
    delta = size_summary.get("size_delta_bytes")
    delta_pct = size_summary.get("size_delta_percent")
    output = (
        "  <h2>Size Summary</h2>\n"
        "  <table><tbody>\n"
        f"    <tr><th>Current size</th><td>{_escape(current)} bytes</td></tr>\n"
    )
    if source is not None:
        output += (
            f"    <tr><th>Source size</th><td>{_escape(source)} bytes</td></tr>\n"
        )
        if delta is not None and delta_pct is not None:
            output += (
                f"    <tr><th>Size delta</th><td>{_escape(delta)} bytes ({_escape(delta_pct)}%)</td></tr>\n"
            )
    output += "  </tbody></table>\n"
    return output


def _stat_integrity_html(stat_integrity: object) -> str:
    if not isinstance(stat_integrity, dict):
        return ""
    status = stat_integrity.get("status", "unknown")
    issue_count = stat_integrity.get("issue_count", 0)
    blocker_count = stat_integrity.get("blocker_count", 0)
    warning_count = stat_integrity.get("warning_count", 0)
    status_color = {
        "valid": "#22c55e",
        "issues_found": "#eab308" if warning_count > 0 and blocker_count == 0 else "#ef4444",
    }.get(status, "#6b7280")
    issue_items = ""
    for issue in _list(stat_integrity.get("issues", [])):
        if not isinstance(issue, dict):
            continue
        sev = _escape(issue.get("severity", "info"))
        code = _escape(issue.get("code", "unknown"))
        msg = _escape(issue.get("message", ""))
        rec = _escape(issue.get("remediation", {}).get("recommendation", ""))
        issue_items += (
            f"<li>"
            f"<strong style=\"color:{_severity_color(sev)}\">{sev}</strong> "
            f"{code}: {msg}"
            f"<div style=\"margin-top:.25rem;font-size:.85rem;\">{rec}</div>"
            f"</li>\n"
        )
    return (
        "  <h2>STAT Table Integrity</h2>\n"
        "  <table><tbody>\n"
        f"    <tr><th>Status</th><td><span style=\"color:{status_color};font-weight:600\">{status}</span></td></tr>\n"
        f"    <tr><th>Issue count</th><td>{issue_count}</td></tr>\n"
        f"    <tr><th>Blockers</th><td>{blocker_count}</td></tr>\n"
        f"    <tr><th>Warnings</th><td>{warning_count}</td></tr>\n"
        "  </tbody></table>\n"
        "  <h3>Issues</h3>\n"
        f"  <ul>{issue_items}</ul>\n"
    )


def _hinting_html(hinting: object) -> str:
    if not isinstance(hinting, dict):
        return ""
    status = hinting.get("status", "unknown")
    issue_count = hinting.get("issue_count", 0)
    blocker_count = hinting.get("blocker_count", 0)
    warning_count = hinting.get("warning_count", 0)
    status_color = {
        "valid": "#22c55e",
        "issues_found": "#eab308" if warning_count > 0 and blocker_count == 0 else "#ef4444",
    }.get(status, "#6b7280")
    issue_items = ""
    for issue in _list(hinting.get("issues", [])):
        if not isinstance(issue, dict):
            continue
        sev = _escape(issue.get("severity", "info"))
        code = _escape(issue.get("code", "unknown"))
        msg = _escape(issue.get("message", ""))
        rec = _escape(issue.get("remediation", {}).get("recommendation", ""))
        issue_items += (
            f"<li>"
            f"<strong style=\"color:{_severity_color(sev)}\">{sev}</strong> "
            f"{code}: {msg}"
            f"<div style=\"margin-top:.25rem;font-size:.85rem;\">{rec}</div>"
            f"</li>\n"
        )
    return (
        "  <h2>Hinting Policy</h2>\n"
        "  <table><tbody>\n"
        f"    <tr><th>Status</th><td><span style=\"color:{status_color};font-weight:600\">{status}</span></td></tr>\n"
        f"    <tr><th>Issue count</th><td>{issue_count}</td></tr>\n"
        f"    <tr><th>Blockers</th><td>{blocker_count}</td></tr>\n"
        f"    <tr><th>Warnings</th><td>{warning_count}</td></tr>\n"
        "  </tbody></table>\n"
        "  <h3>Issues</h3>\n"
        f"  <ul>{issue_items}</ul>\n"
    )


def _integrity_audits_html(integrity_audits: object) -> str:
    if not isinstance(integrity_audits, dict):
        return ""
    status = integrity_audits.get("status", "unknown")
    issue_count = integrity_audits.get("issue_count", 0)
    blocker_count = integrity_audits.get("blocker_count", 0)
    warning_count = integrity_audits.get("warning_count", 0)
    status_color = {
        "valid": "#22c55e",
        "issues_found": "#eab308" if warning_count > 0 and blocker_count == 0 else "#ef4444",
    }.get(status, "#6b7280")
    issue_items = ""
    for issue in _list(integrity_audits.get("issues", [])):
        if not isinstance(issue, dict):
            continue
        sev = _escape(issue.get("severity", "info"))
        code = _escape(issue.get("code", "unknown"))
        msg = _escape(issue.get("message", ""))
        rec = _escape(issue.get("remediation", {}).get("recommendation", ""))
        issue_items += (
            f"<li>"
            f"<strong style=\"color:{_severity_color(sev)}\">{sev}</strong> "
            f"{code}: {msg}"
            f"<div style=\"margin-top:.25rem;font-size:.85rem;\">{rec}</div>"
            f"</li>\n"
        )
    return (
        "  <h2>Font Integrity & Checksum Audit</h2>\n"
        "  <table><tbody>\n"
        f"    <tr><th>Status</th><td><span style=\"color:{status_color};font-weight:600\">{status}</span></td></tr>\n"
        f"    <tr><th>Issue count</th><td>{issue_count}</td></tr>\n"
        f"    <tr><th>Blockers</th><td>{blocker_count}</td></tr>\n"
        f"    <tr><th>Warnings</th><td>{warning_count}</td></tr>\n"
        "  </tbody></table>\n"
        "  <h3>Issues</h3>\n"
        f"  <ul>{issue_items}</ul>\n"
    )


def _vertical_metrics_audit_html(vertical_metrics: object) -> str:
    if not isinstance(vertical_metrics, dict):
        return ""
    status = vertical_metrics.get("status", "unknown")
    issue_count = vertical_metrics.get("issue_count", 0)
    blocker_count = vertical_metrics.get("blocker_count", 0)
    warning_count = vertical_metrics.get("warning_count", 0)
    status_color = {
        "valid": "#22c55e",
        "issues_found": "#eab308" if warning_count > 0 and blocker_count == 0 else "#ef4444",
    }.get(status, "#6b7280")
    issue_items = ""
    for issue in _list(vertical_metrics.get("issues", [])):
        if not isinstance(issue, dict):
            continue
        sev = _escape(issue.get("severity", "info"))
        code = _escape(issue.get("code", "unknown"))
        msg = _escape(issue.get("message", ""))
        rec = _escape(issue.get("remediation", {}).get("recommendation", ""))
        issue_items += (
            f"<li>"
            f"<strong style=\"color:{_severity_color(sev)}\">{sev}</strong> "
            f"{code}: {msg}"
            f"<div style=\"margin-top:.25rem;font-size:.85rem;\">{rec}</div>"
            f"</li>\n"
        )
    return (
        "  <h2>Vertical Metrics Audit</h2>\n"
        "  <table><tbody>\n"
        f"    <tr><th>Status</th><td><span style=\"color:{status_color};font-weight:600\">{status}</span></td></tr>\n"
        f"    <tr><th>Issue count</th><td>{issue_count}</td></tr>\n"
        f"    <tr><th>Blockers</th><td>{blocker_count}</td></tr>\n"
        f"    <tr><th>Warnings</th><td>{warning_count}</td></tr>\n"
        "  </tbody></table>\n"
        "  <h3>Issues</h3>\n"
        f"  <ul>{issue_items}</ul>\n"
    )


def _horizontal_metrics_audit_html(horizontal_metrics: object) -> str:
    if not isinstance(horizontal_metrics, dict):
        return ""
    status = horizontal_metrics.get("status", "unknown")
    issue_count = horizontal_metrics.get("issue_count", 0)
    blocker_count = horizontal_metrics.get("blocker_count", 0)
    warning_count = horizontal_metrics.get("warning_count", 0)
    status_color = {
        "valid": "#22c55e",
        "issues_found": "#eab308" if warning_count > 0 and blocker_count == 0 else "#ef4444",
    }.get(status, "#6b7280")
    issue_items = ""
    for issue in _list(horizontal_metrics.get("issues", [])):
        if not isinstance(issue, dict):
            continue
        sev = _escape(issue.get("severity", "info"))
        code = _escape(issue.get("code", "unknown"))
        msg = _escape(issue.get("message", ""))
        rec = _escape(issue.get("remediation", {}).get("recommendation", ""))
        issue_items += (
            f"<li>"
            f"<strong style=\"color:{_severity_color(sev)}\">{sev}</strong> "
            f"{code}: {msg}"
            f"<div style=\"margin-top:.25rem;font-size:.85rem;\">{rec}</div>"
            f"</li>\n"
        )
    return (
        "  <h2>Horizontal Metrics Audit (hmtx/hhea)</h2>\n"
        "  <table><tbody>\n"
        f"    <tr><th>Status</th><td><span style=\"color:{status_color};font-weight:600\">{status}</span></td></tr>\n"
        f"    <tr><th>Issue count</th><td>{issue_count}</td></tr>\n"
        f"    <tr><th>Blockers</th><td>{blocker_count}</td></tr>\n"
        f"    <tr><th>Warnings</th><td>{warning_count}</td></tr>\n"
        "  </tbody></table>\n"
        "  <h3>Issues</h3>\n"
        f"  <ul>{issue_items}</ul>\n"
    )


def _head_maxp_audit_html(head_maxp_audit: object) -> str:
    if not isinstance(head_maxp_audit, dict):
        return ""
    status = head_maxp_audit.get("status", "unknown")
    issue_count = head_maxp_audit.get("issue_count", 0)
    blocker_count = head_maxp_audit.get("blocker_count", 0)
    warning_count = head_maxp_audit.get("warning_count", 0)
    status_color = {
        "valid": "#22c55e",
        "issues_found": "#eab308" if warning_count > 0 and blocker_count == 0 else "#ef4444",
    }.get(status, "#6b7280")
    issue_items = ""
    for issue in _list(head_maxp_audit.get("issues", [])):
        if not isinstance(issue, dict):
            continue
        sev = _escape(issue.get("severity", "info"))
        code = _escape(issue.get("code", "unknown"))
        msg = _escape(issue.get("message", ""))
        rec = _escape(issue.get("remediation", {}).get("recommendation", ""))
        issue_items += (
            f"<li>"
            f"<strong style=\"color:{_severity_color(sev)}\">{sev}</strong> "
            f"{code}: {msg}"
            f"<div style=\"margin-top:.25rem;font-size:.85rem;\">{rec}</div>"
            f"</li>\n"
        )
    return (
        "  <h2>Head & maxp Audit (head bounds & maxp.num_glyphs)</h2>\n"
        "  <table><tbody>\n"
        f"    <tr><th>Status</th><td><span style=\"color:{status_color};font-weight:600\">{status}</span></td></tr>\n"
        f"    <tr><th>Issue count</th><td>{issue_count}</td></tr>\n"
        f"    <tr><th>Blockers</th><td>{blocker_count}</td></tr>\n"
        f"    <tr><th>Warnings</th><td>{warning_count}</td></tr>\n"
        "  </tbody></table>\n"
        "  <h3>Issues</h3>\n"
        f"  <ul>{issue_items}</ul>\n"
    )


def _localization_html(localization: object) -> str:
    if not isinstance(localization, dict):
        return ""

    ltag_present = localization.get("ltag_present", False)

    if not ltag_present:
        return (
            "  <h2>Localization</h2>\n"
            "  <p>ltag table not present. Multilingual metadata audit not available.</p>\n"
        )

    language_count = localization.get("language_count", 0)
    languages = localization.get("languages", [])
    missing_strings = localization.get("missing_strings", [])

    languages_list = ", ".join(f"<code>{_escape(lang)}</code>" for lang in languages)

    status = "complete" if not missing_strings else "incomplete"
    status_color = "#22c55e" if not missing_strings else "#eab308"

    missing_items = ""
    if missing_strings:
        for item in missing_strings:
            lang = _escape(item.get("language", ""))
            name_id = item.get("name_id", 0)
            name_label = _escape(item.get("name_id_label", f"name_{name_id}"))
            missing_items += (
                f"<li>{lang}: name ID {name_id} ({name_label})</li>\n"
            )

    return (
        "  <h2>Localization</h2>\n"
        "  <table><tbody>\n"
        f"    <tr><th>Status</th><td><span style=\"color:{status_color};font-weight:600\">{status}</span></td></tr>\n"
        f"    <tr><th>Language count</th><td>{language_count}</td></tr>\n"
        f"    <tr><th>Languages</th><td>{languages_list}</td></tr>\n"
        f"    <tr><th>Missing strings</th><td>{len(missing_strings)}</td></tr>\n"
        "  </tbody></table>\n"
        f"  <h3>Missing strings</h3>\n"
        f"  <ul>{missing_items}</ul>\n"
    )


def _style_linking_ribbi_audit_html(style_linking_ribbi: object) -> str:
    if not isinstance(style_linking_ribbi, dict):
        return ""
    status = style_linking_ribbi.get("status", "unknown")
    issue_count = style_linking_ribbi.get("issue_count", 0)
    blocker_count = style_linking_ribbi.get("blocker_count", 0)
    warning_count = style_linking_ribbi.get("warning_count", 0)
    status_color = {
        "valid": "#22c55e",
        "issues_found": "#eab308" if warning_count > 0 and blocker_count == 0 else "#ef4444",
    }.get(status, "#6b7280")
    issue_items = ""
    for issue in _list(style_linking_ribbi.get("issues", [])):
        if not isinstance(issue, dict):
            continue
        sev = _escape(issue.get("severity", "info"))
        code = _escape(issue.get("code", "unknown"))
        msg = _escape(issue.get("message", ""))
        rec = _escape(issue.get("remediation", {}).get("recommendation", ""))
        issue_items += (
            f"<li>"
            f"<strong style=\"color:{_severity_color(sev)}\">{sev}</strong> "
            f"{code}: {msg}"
            f"<div style=\"margin-top:.25rem;font-size:.85rem;\">{rec}</div>"
            f"</li>\n"
        )
    return (
        "  <h2>Style-Linking & RIBBI Audit</h2>\n"
        "  <table><tbody>\n"
        f"    <tr><th>Status</th><td><span style=\"color:{status_color};font-weight:600\">{status}</span></td></tr>\n"
        f"    <tr><th>Issue count</th><td>{issue_count}</td></tr>\n"
        f"    <tr><th>Blockers</th><td>{blocker_count}</td></tr>\n"
        f"    <tr><th>Warnings</th><td>{warning_count}</td></tr>\n"
        "  </tbody></table>\n"
        "  <h3>Issues</h3>\n"
        f"  <ul>{issue_items}</ul>\n"
    )


def _fvar_instance_audit_html(fvar_instance_audit: object) -> str:
    if not isinstance(fvar_instance_audit, dict):
        return ""
    status = fvar_instance_audit.get("status", "unknown")
    issue_count = fvar_instance_audit.get("issue_count", 0)
    blocker_count = fvar_instance_audit.get("blocker_count", 0)
    warning_count = fvar_instance_audit.get("warning_count", 0)
    status_color = {
        "valid": "#22c55e",
        "issues_found": "#eab308" if warning_count > 0 and blocker_count == 0 else "#ef4444",
    }.get(status, "#6b7280")
    issue_items = ""
    for issue in _list(fvar_instance_audit.get("issues", [])):
        if not isinstance(issue, dict):
            continue
        sev = _escape(issue.get("severity", "info"))
        code = _escape(issue.get("code", "unknown"))
        msg = _escape(issue.get("message", ""))
        rec = _escape(issue.get("remediation", {}).get("recommendation", ""))
        issue_items += (
            f"<li>"
            f"<strong style=\"color:{_severity_color(sev)}\">{sev}</strong> "
            f"{code}: {msg}"
            f"<div style=\"margin-top:.25rem;font-size:.85rem;\">{rec}</div>"
            f"</li>\n"
        )
    return (
        "  <h2>fvar Instance Audit</h2>\n"
        "  <table><tbody>\n"
        f"    <tr><th>Status</th><td><span style=\"color:{status_color};font-weight:600\">{status}</span></td></tr>\n"
        f"    <tr><th>Issue count</th><td>{issue_count}</td></tr>\n"
        f"    <tr><th>Blockers</th><td>{blocker_count}</td></tr>\n"
        f"    <tr><th>Warnings</th><td>{warning_count}</td></tr>\n"
        "  </tbody></table>\n"
        "  <h3>Issues</h3>\n"
        f"  <ul>{issue_items}</ul>\n"
    )


def _interpolation_issues_html(interpolation_issues: object) -> str:
    if not isinstance(interpolation_issues, list):
        return ""
    issue_count = len(interpolation_issues)
    if issue_count == 0:
        return ""
    issue_items = "".join(
        f"<li>{_escape(msg)}</li>\n" for msg in interpolation_issues if isinstance(msg, str)
    )
    return (
        "  <h2>Interpolation Audit</h2>\n"
        "  <table><tbody>\n"
        f"    <tr><th>Issue count</th><td>{issue_count}</td></tr>\n"
        "  </tbody></table>\n"
        "  <h3>Issues</h3>\n"
        f"  <ul>{issue_items}</ul>\n"
    )


def _cff_integrity_audit_html(cff_integrity_audit: object) -> str:
    if not isinstance(cff_integrity_audit, dict):
        return ""

    status = cff_integrity_audit.get("status", "unknown")
    issue_count = cff_integrity_audit.get("issue_count", 0)
    blocker_count = cff_integrity_audit.get("blocker_count", 0)
    warning_count = cff_integrity_audit.get("warning_count", 0)
    analysis = cff_integrity_audit.get("analysis")

    status_color = {
        "valid": "#22c55e",
        "issues_found": "#eab308" if warning_count > 0 and blocker_count == 0 else "#ef4444",
        "not_applicable": "#6b7280",
    }.get(status, "#6b7280")

    issue_items = ""
    for issue in _list(cff_integrity_audit.get("issues", [])):
        if not isinstance(issue, dict):
            continue
        sev = _escape(issue.get("severity", "info"))
        code = _escape(issue.get("code", "unknown"))
        msg = _escape(issue.get("message", ""))
        rec = _escape(issue.get("recommendation", ""))
        issue_items += (
            f"<li>"
            f"<strong style=\"color:{_severity_color(sev)}\">{sev}</strong> "
            f"{code}: {msg}"
            f"<div style=\"margin-top:.25rem;font-size:.85rem;\">{rec}</div>"
            f"</li>\n"
        )

    analysis_html = ""
    if analysis:
        charstring_count = analysis.get("charstring_count", 0)
        fdselect_valid = analysis.get("fdselect_valid", True)
        num_glyphs = analysis.get("num_glyphs", 0)

        analysis_html = (
            f"<details>"
            f"<summary style=\"cursor:pointer;color:#666;\">Audit Details</summary>"
            f"<table style=\"margin-top:1rem;\">\n"
            f"  <tr><th>CharString count</th><td>{_escape(str(charstring_count))}</td></tr>\n"
            f"  <tr><th>FDSelect valid</th><td>"
            f"<span style=\"color:{_escape('#22c55e' if fdselect_valid else '#ef4444')};font-weight:600\">"
            f"{_escape('True' if fdselect_valid else 'False')}</span>"
            f"</td></tr>\n"
            f"  <tr><th>maxp.numGlyphs</th><td>{_escape(str(num_glyphs))}</td></tr>\n"
            f"</table>"
            f"</details>"
        )
    else:
        analysis_html = "<p>Not applicable for this font type.</p>"

    return (
        "  <h2>CFF/CFF2 Integrity Audit</h2>\n"
        "  <table><tbody>\n"
        f"    <tr><th>Status</th><td><span style=\"color:{status_color};font-weight:600\">{status}</span></td></tr>\n"
        f"    <tr><th>Issue count</th><td>{issue_count}</td></tr>\n"
        f"    <tr><th>Blockers</th><td>{blocker_count}</td></tr>\n"
        f"    <tr><th>Warnings</th><td>{warning_count}</td></tr>\n"
        "  </tbody></table>\n"
        f"  <h3>Issues</h3>\n"
        f"  <ul>{issue_items}</ul>\n"
        f"{analysis_html}\n"
    )


def _panose_audit_html(panose_audit: object) -> str:
    if not isinstance(panose_audit, dict):
        return ""
    status = panose_audit.get("status", "unknown")
    issue_count = panose_audit.get("issue_count", 0)
    blocker_count = panose_audit.get("blocker_count", 0)
    warning_count = panose_audit.get("warning_count", 0)
    status_color = {
        "valid": "#22c55e",
        "issues_found": "#eab308" if warning_count > 0 and blocker_count == 0 else "#ef4444",
    }.get(status, "#6b7280")
    issue_items = ""
    for issue in _list(panose_audit.get("issues", [])):
        if not isinstance(issue, dict):
            continue
        sev = _escape(issue.get("severity", "info"))
        code = _escape(issue.get("code", "unknown"))
        msg = _escape(issue.get("message", ""))
        rec = _escape(issue.get("remediation", {}).get("recommendation", ""))
        issue_items += (
            f"<li>"
            f"<strong style=\"color:{_severity_color(sev)}\">{sev}</strong> "
            f"{code}: {msg}"
            f"<div style=\"margin-top:.25rem;font-size:.85rem;\">{rec}</div>"
            f"</li>\n"
        )
    panose = panose_audit.get("panose", {})
    family_type = _escape(str(panose.get("family_type", 0)))
    serif_style = _escape(str(panose.get("serif_style", 0)))
    weight = _escape(str(panose.get("weight", 0)))
    proportion = _escape(str(panose.get("proportion", 0)))
    contrast = _escape(str(panose.get("contrast", 0)))
    stroke_var = _escape(str(panose.get("stroke_var", 0)))
    arm_style = _escape(str(panose.get("arm_style", 0)))
    letter_form = _escape(str(panose.get("letter_form", 0)))
    midline = _escape(str(panose.get("midline", 0)))
    x_height = _escape(str(panose.get("x_height", 0)))
    is_all_zeros = _escape(str(panose_audit.get("is_all_zeros", False)))
    is_monospace = _escape(str(panose_audit.get("is_monospace_proportion", False)))
    monospace_consistency = _escape(str(panose_audit.get("monospace_consistency", "unknown")))
    return (
        "  <h2>PANOSE Audit</h2>\n"
        "  <table><tbody>\n"
        f"    <tr><th>Status</th><td><span style=\"color:{status_color};font-weight:600\">{status}</span></td></tr>\n"
        f"    <tr><th>Issue count</th><td>{issue_count}</td></tr>\n"
        f"    <tr><th>Blockers</th><td>{blocker_count}</td></tr>\n"
        f"    <tr><th>Warnings</th><td>{warning_count}</td></tr>\n"
        f"    <tr><th>Family type</th><td>{family_type}</td></tr>\n"
        f"    <tr><th>Serif style</th><td>{serif_style}</td></tr>\n"
        f"    <tr><th>Weight</th><td>{weight}</td></tr>\n"
        f"    <tr><th>Proportion</th><td>{proportion}</td></tr>\n"
        f"    <tr><th>Contrast</th><td>{contrast}</td></tr>\n"
        f"    <tr><th>Stroke var</th><td>{stroke_var}</td></tr>\n"
        f"    <tr><th>Arm style</th><td>{arm_style}</td></tr>\n"
        f"    <tr><th>Letter form</th><td>{letter_form}</td></tr>\n"
        f"    <tr><th>Midline</th><td>{midline}</td></tr>\n"
        f"    <tr><th>X height</th><td>{x_height}</td></tr>\n"
        f"    <tr><th>All zeros</th><td>{is_all_zeros}</td></tr>\n"
        f"    <tr><th>Monospace proportion</th><td>{is_monospace}</td></tr>\n"
        f"    <tr><th>Monospace consistency</th><td>{monospace_consistency}</td></tr>\n"
        "  </tbody></table>\n"
        "  <h3>Issues</h3>\n"
        f"  <ul>{issue_items}</ul>\n"
    )


def _features_html(features: object) -> str:
    if not isinstance(features, dict):
        return ""
    items = []
    for table, tags in sorted(features.items()):
        if not isinstance(tags, list):
            continue
        tag_str = ", ".join(f"<code>{_escape(tag)}</code>" for tag in tags) if tags else "<em>none</em>"
        items.append(
            f"<tr>"
            f"<th>{_escape(table)}</th>"
            f"<td>{tag_str}</td>"
            f"</tr>"
        )
    if not items:
        return ""
    return (
        "  <h2>OpenType Feature Matrix</h2>\n"
        "  <table><tbody>\n"
        + "\n".join(items)
        + "\n  </tbody></table>\n"
    )


def _build_pdf_summary(payload: dict[str, object]) -> bytes:
    """Build a minimal PDF summary from QA report payload."""
    import zlib

    identity = payload.get("identity", {})
    readiness = payload.get("readiness", {})
    warnings = payload.get("warnings", [])

    title = str(identity.get("font_family", "Font"))
    score = int(readiness.get("score", 100)) if readiness else 100
    status = str(readiness.get("status", "ready")) if readiness else "ready"

    top_warnings = [
        w for w in _list(warnings)
        if isinstance(w, dict) and w.get("severity") in ("blocker", "warning")
    ][:3]

    lines = [
        f"Font QA Report - {title}",
        "",
        f"Readiness Score: {score} [{status.upper()}]",
        "",
        "Top Warnings:",
    ]

    for i, w in enumerate(top_warnings, 1):
        sev = w.get("severity", "info").upper()
        code = w.get("code", "unknown")
        msg = w.get("message", "")[:80]
        lines.append(f"{i}. [{sev}] {code}: {msg}")

    content_str = "\n".join(lines)

    pdf_header = b"%PDF-1.4\n"

    obj1 = b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
    obj2 = b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n"

    media_box = b"[0 0 612 792]"
    obj3 = (
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox "
        + media_box
        + b" /Contents 4 0 R >>\nendobj\n"
    )

    compressed = zlib.compress(content_str.encode("latin-1", errors="replace"))
    obj4 = (
        b"4 0 obj\n<< /Filter /FlateDecode /Length "
        + str(len(compressed)).encode()
        + b" >>\nstream\n"
        + compressed
        + b"\nendstream\nendobj\n"
    )

    xref_obj_count = 5
    objects = [obj1, obj2, obj3, obj4]

    xref_start = len(pdf_header) + sum(len(obj) for obj in objects)
    xref_lines = [b"xref\n0 " + str(xref_obj_count).encode() + b"\n"]
    xref_lines.append(b"0000000000 65535 f \n")
    offset = len(pdf_header)
    for obj in objects:
        xref_lines.append(f"{offset:010d} 00000 n \n".encode("ascii"))
        offset += len(obj)

    trailer = (
        b"trailer\n<< /Size " + str(xref_obj_count).encode() + b" /Root 1 0 R >>\n"
        b"startxref\n" + str(xref_start).encode() + b"\n%%EOF\n"
    )

    return pdf_header + b"".join(objects) + b"".join(xref_lines) + trailer


def _build_markdown_summary(payload: dict[str, object]) -> str:
    """Build a concise markdown summary from QA report payload."""
    identity = payload.get("identity", {})
    readiness = payload.get("readiness", {})
    warnings = payload.get("warnings", [])
    coverage = payload.get("coverage")
    localization = payload.get("localization")
    hinting = payload.get("hinting")
    cff_integrity = payload.get("cff_integrity_audit")
    next_actions = payload.get("next_actions", [])

    font_family = str(identity.get("font_family", "Unknown Font"))
    font_style = str(identity.get("font_style", ""))
    is_variable = bool(identity.get("is_variable", False))
    format_value = str(identity.get("format", "Unknown"))

    score = int(readiness.get("score", 100)) if readiness else 100
    status = str(readiness.get("status", "ready")) if readiness else "ready"

    warning_count = len([w for w in _list(warnings) if isinstance(w, dict)])
    blocker_count = len([w for w in _list(warnings) if isinstance(w, dict) and w.get("severity") == "blocker"])
    warning_count_only = len([w for w in _list(warnings) if isinstance(w, dict) and w.get("severity") == "warning"])
    info_count = len([w for w in _list(warnings) if isinstance(w, dict) and w.get("severity") == "info"])

    action_count = len([a for a in _list(next_actions) if isinstance(a, dict)])

    coverage_text = "N/A"
    if isinstance(coverage, dict):
        covered = coverage.get("covered_count", 0)
        requested = coverage.get("requested_count", 0)
        coverage_text = f"{covered}/{requested}"

    localization_text = "N/A"
    if isinstance(localization, dict) and localization.get("ltag_present", False):
        lang_count = localization.get("language_count", 0)
        missing_count = len(localization.get("missing_strings", []))
        localization_text = f"{lang_count} languages, {missing_count} missing"

    hinting_text = "N/A"
    if isinstance(hinting, dict):
        hinting_status = hinting.get("status", "unknown")
        hinting_count = hinting.get("issue_count", 0)
        hinting_text = f"{hinting_status}, {hinting_count} issues"

    cff_integrity_text = "N/A"
    if isinstance(cff_integrity, dict):
        cff_status = cff_integrity.get("status", "unknown")
        cff_count = cff_integrity.get("issue_count", 0)
        analysis = cff_integrity.get("analysis")
        if analysis:
            charstring_count = analysis.get("charstring_count", "N/A")
            fdselect_valid = analysis.get("fdselect_valid", True)
            cff_integrity_text = (
                f"{cff_status}, {cff_count} issues "
                f"(CharStrings: {charstring_count}, FDSelect: {fdselect_valid})"
            )
        else:
            cff_integrity_text = f"{cff_status}, {cff_count} issues"

    lines = [
        f"# Font QA Report - {font_family}",
        "",
        "## Summary",
        "",
        f"- **Font:** {font_family} {font_style}".strip(),
        f"- **Format:** {format_value}",
        f"- **Variable:** {'Yes' if is_variable else 'No'}",
        f"- **Readiness Score:** {score} ({status})",
        f"- **Warnings:** {warning_count} (blockers: {blocker_count}, warnings: {warning_count_only}, info: {info_count})",
        f"- **Next Actions:** {action_count}",
        f"- **Coverage:** {coverage_text}",
        f"- **Localization:** {localization_text}",
        f"- **Hinting Policy:** {hinting_text}",
        f"- **CFF Integrity:** {cff_integrity_text}",
        "",
    ]

    top_warnings = [
        w for w in _list(warnings)
        if isinstance(w, dict) and w.get("severity") in ("blocker", "warning")
    ][:3]

    top_hinting_warnings = [
        w for w in _list(hinting.get("issues", []))
        if isinstance(w, dict) and w.get("severity") in ("blocker", "warning")
    ][:3] if isinstance(hinting, dict) else []

    if top_warnings or top_hinting_warnings:
        lines.extend([
            "## Warnings",
            "",
        ])
        all_warnings = top_warnings + top_hinting_warnings
        for i, w in enumerate(all_warnings, 1):
            sev = w.get("severity", "info").upper()
            code = w.get("code", "unknown")
            msg = w.get("message", "")[:100]
            lines.append(f"{i}. [{sev}] {code}: {msg}")
        lines.append("")

    if isinstance(coverage, dict):
        lines.extend([
            "## Coverage Details",
            "",
            f"- **Requested:** {coverage.get('requested_count', 0)} codepoints",
            f"- **Covered:** {coverage.get('covered_count', 0)} codepoints",
            f"- **Missing:** {coverage.get('missing_count', 0)} codepoints",
            "",
        ])

    if isinstance(localization, dict) and localization.get("ltag_present", False):
        lang_count = localization.get("language_count", 0)
        languages = localization.get("languages", [])
        missing_strings = localization.get("missing_strings", [])

        lines.extend([
            "## Localization",
            "",
            f"- **Languages:** {lang_count}",
            f"- **Language tags:** {', '.join(languages) if languages else 'none'}",
            f"- **Missing strings:** {len(missing_strings)}",
            "",
        ])

    lines.append("---")
    lines.append("*Generated by Font QA Report*")

    return "\n".join(lines)


def generate_decision_report(qa_package: FontQaPackage) -> dict[str, object]:
    """Generate a decision report from QA package data.

    Args:
        qa_package: A FontQaPackage containing QA report data.

    Returns:
        A dictionary with keys:
        - decision: One of "live", "static", or "static_fallback"
        - recommended_actions: List of recommended actions
        - severity_summary: Dict with "blocker", "warning", "info" counts
        - source_label: Source label from the QA package, if available
        - font_format: Font format from the QA report identity
    """
    report = qa_package.report
    payload = report.to_dict()

    identity = payload.get("identity", {})
    is_variable = bool(identity.get("is_variable", False))
    source_label = identity.get("source")
    font_format = identity.get("format", "")

    recommendations: list[str] = []
    decision: str

    if is_variable:
        decision = "live"
        recommendations.append("Export variable font for web usage")
    else:
        decision = "static_fallback"
        recommendations.append("Export as static font")
        recommendations.append("Variable font features not applicable")

    warnings = payload.get("warnings", [])
    severity_summary = {
        "blocker": sum(1 for w in warnings if isinstance(w, dict) and w.get("severity") == "blocker"),
        "warning": sum(1 for w in warnings if isinstance(w, dict) and w.get("severity") == "warning"),
        "info": sum(1 for w in warnings if isinstance(w, dict) and w.get("severity") == "info"),
    }

    return {
        "decision": decision,
        "recommended_actions": recommendations,
        "severity_summary": severity_summary,
        "source_label": source_label,
        "font_format": font_format,
    }


__all__ = ["FontQaPackage", "FontQaReport", "FontQaReporter", "generate_decision_report"]
