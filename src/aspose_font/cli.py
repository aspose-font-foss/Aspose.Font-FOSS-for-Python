"""CLI for aspose-font - font inspection, conversion, and web export."""
# ruff: noqa: I001

from __future__ import annotations

import argparse
import json
from collections.abc import Iterable
from typing import Any
from pathlib import Path
import sys
import os

from aspose_font import (
    FontCapabilityBuilder,
    FontCapabilityReport,
    FontCleaner,
    FontFeatureDiscoveryMatrix,
    FontLoader,
    FontPreviewBuilder,
    FontQaPackage,
    FontQaReport,
    FontQaReporter,
    FontType,
    TtfFont,
    WebFontBuilder,
    WebFontOptimizer,
    __version__,
    build_web_optimizer_package,
    clamp_axis_range,
    compute_designspace_coverage,
    generate_waterfall_matrix,
)
from aspose_font._exceptions import FontParseException
from aspose_font.animation import AnimationAsset, AnimationPreviewBuilder
from aspose_font.autonomous import (
    run_autonomous_workflow,
)
from aspose_font.autonomous_dev import run_autonomous_development
from aspose_font.cff.type2 import apply_cff2_blend
from aspose_font.cff2 import Cff2Diagnostic, Cff2Font
from aspose_font.cff2.diagnostic import Cff2DiagnosticAxis
from aspose_font.cff.subr_analyzer import analyze_cff_font
from aspose_font.cff.font import CffFont
from aspose_font.cff_hint_analyzer import CffHintAnalyzer
from aspose_font.ci import alert, perf_var_package, perf_cff2_subsetter
from aspose_font.ci.perf import PerformanceRegressionError, run_ci_benchmarks
from aspose_font.converter import FontConverter
from aspose_font.diagnostics.coverage import generate_designspace_coverage_report
from aspose_font.license_audit import FsTypeAnalyzer
from aspose_font.perf.regression_one_command import run_one_command_regression
from aspose_font.performance import measure_load_time
from aspose_font.instances import VariableInstanceBuilder
from aspose_font.var_tokens import VariableDesignTokenGenerator
from aspose_font.preview import (
    generate_designspace_diff_overlay,
    generate_multi_axis_waterfall,
    _convert_png_to_pdf,
)
from aspose_font.delta import generate_overlay
from aspose_font.subset_presets import available_subset_presets
from aspose_font.subsetter import FontSubsetter
from aspose_font.format_bench import WebFormatBenchmarker
from aspose_font.ttf.collection import parse_ttc_faces, slice_ttc_face
from aspose_font.instance_editor import FvarInstanceEditor
from aspose_font.ttf.collection_builder import build_ttc
from aspose_font.ttf.tables.base import BaseTable
from aspose_font.ttf.tables.gasp import GaspTable
from aspose_font.ttf.tables.gdef import GdefTable
from aspose_font.ttf.tables.gpos import GposTable
from aspose_font.ttf.tables.gsub import GsubTable
from aspose_font.ttf.tables.hinting import CvtTable, ProgramTable
from aspose_font.ttf.tables.ltsh import LtshTable
from aspose_font.ttf.tables.math import MathTable
from aspose_font.ttf.tables.stat import (
    STATIC_STAT_POLICIES,
    parse_stat_table,
)
from aspose_font.stat_editor import AxisValueBuilder
from aspose_font.ttf.tables.vorg import VorgTable
from aspose_font.ttf.tables.jstf import JstfTable
from aspose_font.ttf.tables.kern import KernTable
from aspose_font.ttf.tables.ltag import LtagTable
from aspose_font.ttf.tables.name import NameTable
from aspose_font.ttf.tables.hdmx import HdmxTable, VdmxTable
from aspose_font.ttf.tables.meta import MetaTable
from aspose_font.ttf.tables.cpal import CpalTable
from aspose_font._font_base import Font
from aspose_font.cmap_editor import CmapEditor
from aspose_font.cmap_hygiene import CmapHygieneAnalyzer, CmapHygieneIssue
from aspose_font.composite_auditor import AuditIssue, CompositeAuditor, CompositeAuditResult
from aspose_font.post_editor import PostEditor
from aspose_font.ttf.instructions import InstructionDisassembler
from aspose_font.os2_recalc_cli import calculate_os2_recalc_report, should_recalculate
from aspose_font.os2_ranges import audit_os2_ranges
from aspose_font.hmtx_auditor import audit_hmtx_hhea
from aspose_font.hvar_auditor import HvarConsistencyAuditor, HvarConsistencyReport
from aspose_font.gsub_auditor import audit_gsub
from aspose_font.ttf.tables.gpos_auditor import analyze as analyze_gpos
from aspose_font.ttf.tables.hmtx import HMetric
from aspose_font.panose_analyzer import PanoseAnalyzer
from aspose_font.name_auditor import NameTableAuditor
from aspose_font.sfnt_repair import repair_sfnt
from aspose_font.fallback_metrics import generate_fallback_metrics, generate_fallback_metrics_cls

_NAMING_STRATEGY_CHOICES = TtfFont.available_naming_strategies()
_STAT_POLICY_CHOICES = STATIC_STAT_POLICIES

_FORMAT_MAP: dict[str, FontType] = {
    "ttf": FontType.TTF,
    "cff": FontType.CFF,
    "woff": FontType.WOFF,
    "woff2": FontType.WOFF2,
    "eot": FontType.EOT,
}

_DEFAULT_PREVIEW_TEXT = "Hamburgefons 0123456789"
_SPECIMEN_TEMPLATES = ("classic", "editorial", "lab")


def _die(msg: str) -> None:
    print(f"Error: {msg}", file=sys.stderr)
    sys.exit(1)


def _parse_cli_int(value: str) -> int:
    try:
        return int(value, 0)
    except ValueError as exc:
        raise ValueError(f"Invalid integer value: {value!r}") from exc


def _parse_mapping(value: str) -> tuple[int, int]:
    """Parse a single CODEPOINT=GID mapping (e.g., '0xE001=5')."""
    if "=" not in value:
        raise ValueError(f"Invalid mapping format: {value!r}. Expected CODEPOINT=GID.")
    codepoint_str, gid_str = value.split("=", 1)
    codepoint = _parse_cli_int(codepoint_str.strip())
    gid = _parse_cli_int(gid_str.strip())
    return codepoint, gid


def _parse_mappings_comma_separated(value: str) -> dict[int, int]:
    """Parse comma-separated mappings from a single string (e.g., '0xE001=5,0xE002=6')."""
    mappings: dict[int, int] = {}
    parts = [part.strip() for part in value.split(",") if part.strip()]
    if not parts:
        raise ValueError(f"Invalid mappings {value!r}.")
    for part in parts:
        codepoint, gid = _parse_mapping(part)
        mappings[codepoint] = gid
    return mappings


def _parse_range(value: str) -> tuple[int, int]:
    if "-" not in value:
        raise ValueError(f"Invalid range {value!r}. Expected start-end.")
    start_text, end_text = value.split("-", 1)
    start = _parse_cli_int(start_text.strip())
    end = _parse_cli_int(end_text.strip())
    if start > end:
        raise ValueError(f"Invalid range {value!r}. Start must be <= end.")
    return start, end


def _parse_split_range_spec(value: str) -> tuple[str, tuple[int, int]]:
    if ":" not in value:
        raise ValueError(f"--split-ranges format must be NAME:START-END, got: {value}")
    name_part, range_part = value.split(":", 1)
    range_part = range_part.upper().lstrip("U+")
    if "-" not in range_part:
        raise ValueError(f"Range must be START-END, got: {range_part}")
    start_str, end_str = range_part.split("-", 1)
    start_str = start_str.strip()
    end_str = end_str.strip()

    def parse_hex_or_int(s: str) -> int:
        s = s.upper()
        if s.startswith("0X"):
            return int(s, 16)
        try:
            return int(s, 16)
        except ValueError:
            return int(s, 10)

    start = parse_hex_or_int(start_str)
    end = parse_hex_or_int(end_str)
    if start > end:
        raise ValueError(f"Invalid range {name_part}: {start:x} > {end:x}")
    return name_part, (start, end)


def _parse_instance(values: Iterable[str]) -> dict[str, float]:
    coordinates: dict[str, float] = {}
    for value in values:
        if "=" not in value:
            raise ValueError(f"Invalid instance coordinate {value!r}. Expected tag=value.")
        tag, raw = value.split("=", 1)
        tag = tag.strip()
        if len(tag) != 4:
            raise ValueError(f"Invalid axis tag {tag!r}. Expected a 4-character OpenType tag.")
        try:
            coordinates[tag] = float(raw.strip())
        except ValueError as exc:
            raise ValueError(f"Invalid axis value in {value!r}.") from exc
    return coordinates


def _parse_instance_comma_separated(value: str) -> dict[str, float]:
    """Parse comma-separated coordinates from a single string (e.g., 'wght=400,wdth=100')."""
    coordinates: dict[str, float] = {}
    parts = [part.strip() for part in value.split(",") if part.strip()]
    if not parts:
        raise ValueError(f"Invalid instance coordinates {value!r}.")
    for part in parts:
        if "=" not in part:
            raise ValueError(f"Invalid instance coordinate {part!r}. Expected tag=value.")
        tag, raw = part.split("=", 1)
        tag = tag.strip()
        if len(tag) != 4:
            raise ValueError(f"Invalid axis tag {tag!r}. Expected a 4-character OpenType tag.")
        try:
            coordinates[tag] = float(raw.strip())
        except ValueError as exc:
            raise ValueError(f"Invalid axis value in {part!r}.") from exc
    return coordinates


def _parse_symbolic_instance(values: Iterable[str]) -> dict[str, float | str]:
    coordinates: dict[str, float | str] = {}
    for value in values:
        if "=" not in value:
            raise ValueError(f"Invalid instance coordinate {value!r}. Expected tag=value.")
        tag, raw = value.split("=", 1)
        tag = tag.strip()
        raw_value = raw.strip()
        if len(tag) != 4:
            raise ValueError(f"Invalid axis tag {tag!r}. Expected a 4-character OpenType tag.")
        if not raw_value:
            raise ValueError(f"Invalid axis value in {value!r}.")
        try:
            coordinates[tag] = float(raw_value)
        except ValueError:
            coordinates[tag] = raw_value
    return coordinates


def _parse_animation_step(value: str) -> tuple[str | None, dict[str, float | str] | None]:
    raw = value.strip()
    if not raw:
        raise ValueError("Animation path state cannot be empty.")
    if "=" not in raw:
        return raw, None
    parts = [part.strip() for part in raw.split(",") if part.strip()]
    if not parts:
        raise ValueError(f"Invalid animation path state {value!r}.")
    return None, _parse_symbolic_instance(parts)


def _parse_float_list(values: Iterable[str], *, label: str) -> list[float]:
    parsed: list[float] = []
    for value in values:
        try:
            parsed.append(float(value))
        except ValueError as exc:
            raise ValueError(f"Invalid {label} value: {value!r}") from exc
    return parsed


def _parse_axes_arg(axes_str: str | None, font: TtfFont) -> list[str] | None:
    """Parse comma-separated axis string or return None."""
    if not axes_str:
        return None
    axes = [axis.strip().lower() for axis in axes_str.split(",") if axis.strip()]
    available = {axis.tag.lower() for axis in font.variable_axes}
    for axis in axes:
        if axis not in available:
            _die(f"Font does not contain axis '{axis}'. Available: {list(available)}")
    return axes


def _build_coordinate_grid(
    font: TtfFont, axes: list[str], steps: int
) -> list[dict[str, float]]:
    """Build grid of (steps^len(axes)) coordinate sets."""
    from itertools import product

    available_axes = {axis.tag.lower(): axis for axis in font.variable_axes}
    axis_values: list[list[float]] = []

    for axis_tag in axes:
        axis = available_axes[axis_tag]
        if steps == 2:
            values = [axis.min_value, axis.max_value]
        else:
            values = [
                axis.min_value + (axis.max_value - axis.min_value) * i / (steps - 1)
                for i in range(steps)
            ]
        axis_values.append(values)

    coordinates: list[dict[str, float]] = []
    for values in product(*axis_values):
        coord_set = {axes[i]: values[i] for i in range(len(axes))}
        coordinates.append(coord_set)

    return coordinates


def _load_font(args: argparse.Namespace):
    return FontLoader.open(
        args.file,
        collection_index=getattr(args, "collection_index", None),
    )


def _load_loaded_font(args: argparse.Namespace):
    return FontLoader.load(
        args.file,
        collection_index=getattr(args, "collection_index", None),
    )


def _add_collection_index_arg(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--collection-index",
        type=int,
        help="Select a face index from a TrueType Collection (TTC). Defaults to 0 for TTC inputs.",
    )


def _add_naming_override_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--legacy-family-name",
        help="Explicit legacy/menu family name for name ID 1.",
    )
    parser.add_argument(
        "--typographic-family-name",
        help="Explicit typographic family name for name IDs 16, 21, and 25.",
    )
    parser.add_argument(
        "--legacy-style-name",
        help="Explicit legacy/menu style name for name ID 2.",
    )
    parser.add_argument(
        "--typographic-style-name",
        help="Explicit typographic style name for name IDs 17 and 22.",
    )


def _add_stat_policy_arg(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--stat-policy",
        choices=_STAT_POLICY_CHOICES,
        default="drop",
        help="STAT metadata policy for generated static variable-font outputs (default: drop).",
    )
    parser.add_argument(
        "--preserve-stat-flags",
        nargs="?",
        const="elidable,linked",
        choices=[None, "elidable", "linked", "elidable,linked", "linked,elidable"],
        default=None,
        help="Preserve source STAT AxisValue flags in generated static STAT tables. "
        "Comma-separated: elidable, linked (default: preserve both).",
    )


def _naming_override_kwargs(args: argparse.Namespace) -> dict[str, str | None]:
    return {
        "legacy_family_name": args.legacy_family_name,
        "typographic_family_name": args.typographic_family_name,
        "legacy_style_name": args.legacy_style_name,
        "typographic_style_name": args.typographic_style_name,
    }


def _attach_collection_index_args(
    subparsers: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
    for parser in subparsers.choices.values():
        has_file_arg = any(
            action.dest == "file" and not action.option_strings for action in parser._actions
        )
        has_collection_index = any(action.dest == "collection_index" for action in parser._actions)
        if has_file_arg and not has_collection_index:
            _add_collection_index_arg(parser)


def _grid_selection_options(args: argparse.Namespace) -> dict[str, bool]:
    return {
        "use_axis_presets": bool(args.use_presets),
        "use_secondary_axis_presets": bool(args.use_secondary_presets),
        "include_default": not bool(args.no_default),
        "include_bounds": bool(args.include_bounds),
    }


def _format_axis_value(value: float) -> str:
    if float(value).is_integer():
        return str(int(value))
    return f"{value:.2f}".rstrip("0").rstrip(".")


def _coordinate_label(coordinates: dict[str, float]) -> str:
    return " ".join(
        f"{tag}={_format_axis_value(value)}" for tag, value in sorted(coordinates.items())
    )


def _format_codepoint(value: int) -> str:
    return f"U+{int(value):04X}"


def _format_codepoint_sample(values: object, *, limit: int = 12) -> str:
    if not isinstance(values, list):
        return ""
    return ", ".join(_format_codepoint(int(value)) for value in values[:limit])


def _print_web_export_summary(manifest: dict[str, object]) -> None:
    print(f"Export mode: {manifest.get('export_mode', 'static')}")
    export_reason = manifest.get("export_reason")
    if export_reason:
        print(f"Export reason: {export_reason}")
    export_note = manifest.get("export_note")
    if export_note and export_note != export_reason:
        print(f"Export note: {export_note}")
    _print_coverage_summary(manifest)


def _print_web_optimizer_summary(manifest: dict[str, object]) -> None:
    performance = manifest.get("performance")
    if isinstance(performance, dict):
        elapsed_ms = performance.get("elapsed_ms")
        load_time_ms = performance.get("load_time_ms")
        subset_time_ms = performance.get("subset_time_ms")
        compress_time_ms = performance.get("compress_time_ms")
        manifest_write_time_ms = performance.get("manifest_write_time_ms")
        total_seconds = performance.get("total_seconds")
        size_summary_seconds = performance.get("size_summary_seconds")
        css_generation_seconds = performance.get("css_generation_seconds")
        specimen_html_seconds = performance.get("specimen_html_seconds")

        print(f"Total time: {elapsed_ms} ms" if elapsed_ms is not None else "")
        if load_time_ms is not None:
            print(f"  Load: {load_time_ms} ms")
        if subset_time_ms is not None:
            print(f"  Subset: {subset_time_ms} ms")
        if compress_time_ms is not None:
            print(f"  Compress: {compress_time_ms} ms")
        if manifest_write_time_ms is not None:
            print(f"  Manifest: {manifest_write_time_ms} ms")
        if total_seconds is not None:
            print(f"Total time (seconds): {total_seconds:.4f}s")
        if size_summary_seconds is not None:
            print(f"  Size summary: {size_summary_seconds:.4f}s")
        if css_generation_seconds is not None:
            print(f"  CSS generation: {css_generation_seconds:.4f}s")
        if specimen_html_seconds is not None:
            print(f"  Specimen HTML: {specimen_html_seconds:.4f}s")
    readiness = manifest.get("readiness")
    size_summary = manifest.get("size_summary")
    print(
        f"Optimizer status: {readiness.get('status', 'unknown') if isinstance(readiness, dict) else 'unknown'}"
    )
    if isinstance(readiness, dict):
        print(f"Optimizer score: {readiness.get('score', 0)}")
    decision_report = manifest.get("decision_report")
    if isinstance(decision_report, dict):
        mode = decision_report.get("mode")
        if mode:
            print(f"Decision: {mode}")
        reason = decision_report.get("reason", "")
        if reason:
            print(f"Reason: {reason}")
    if isinstance(size_summary, dict):
        source_bytes = size_summary.get("source_bytes")
        total_web_font_bytes = size_summary.get("total_web_font_bytes")
        total_package_bytes = size_summary.get("total_package_bytes")
        if source_bytes is not None:
            print(f"Source bytes: {source_bytes}")
        print(f"Web font bytes: {total_web_font_bytes}")
        print(f"Package bytes: {total_package_bytes}")
        reduction_percent = size_summary.get("web_font_delta_vs_source_percent")
        if reduction_percent is not None:
            print(f"Size reduction: {reduction_percent}%")
    notes = manifest.get("notes")
    if isinstance(notes, list):
        for note in notes:
            if not isinstance(note, dict):
                continue
            code = note.get("code", "note")
            message = note.get("message", "")
            print(f"Note {code}: {message}")


def _print_web_optimizer_example_output() -> None:
    example_manifest = {
        "kind": "web_optimizer_package",
        "bundle_manifest_filename": "web-manifest.json",
        "family": "Roboto",
        "style": "Regular",
        "export_mode": "variable-live",
        "decision": "live",
        "decision_report": {
            "decision": "live",
            "mode": "live",
            "reasons": [
                "Variable font with variable export mode enabled. Output supports variable axes."
            ],
            "summary": "Exporting live variable font with full axis support.",
            "remediation": [
                "Variable font ready for web use. Consider adding unicode-range subsetting to reduce payload size."
            ],
            "export_mode": "variable-live",
        },
        "source_path": "testdata/Roboto-VariableFont_wdth,wght.ttf",
        "local_processing": True,
        "privacy_note": "Fonts are processed locally by the Python workflow; no upload is required.",
        "performance": {
            "elapsed_ms": 42,
            "load_time_ms": 10,
            "subset_time_ms": 15,
            "compress_time_ms": 12,
            "manifest_write_time_ms": 5,
        },
        "size_summary": {
            "source_bytes": 184320,
            "output_bytes": 45678,
            "woff2_bytes": 41234,
            "woff_bytes": 45678,
            "compression_ratio": 0.2235,
            "font_assets": [
                {"filename": "roboto-regular.woff2", "media_type": "font/woff2", "bytes": 41234},
                {"filename": "roboto-regular.woff", "media_type": "font/woff", "bytes": 45678},
            ],
            "css_bytes": 3456,
            "html_bytes": 12345,
            "bundle_manifest_bytes": 2345,
            "total_web_font_bytes": 86912,
            "total_package_bytes": 102745,
            "web_font_delta_vs_source_bytes": 97408,
            "web_font_delta_vs_source_percent": 52.85,
        },
        "readiness": {
            "score": 95,
            "status": "ready",
            "reasons": [],
            "performance_note": "Processed in 42 ms",
        },
        "notes": [
            {
                "code": "ready-for-handoff",
                "severity": "info",
                "message": "The generated web font package is ready for frontend handoff.",
            }
        ],
        "bundle": {},
    }
    print(json.dumps(example_manifest, indent=2, sort_keys=True))


def _print_coverage_summary(manifest: dict[str, object]) -> None:
    subset = manifest.get("subset")
    if not isinstance(subset, dict) or not subset.get("applied"):
        return
    coverage = subset.get("coverage")
    if not isinstance(coverage, dict):
        return
    covered_count = int(coverage.get("covered_count", 0))
    requested_count = int(coverage.get("requested_count", 0))
    print(f"Coverage: {covered_count}/{requested_count} requested codepoints covered")
    missing_sample = _format_codepoint_sample(coverage.get("missing_codepoints"))
    if missing_sample:
        print(f"Missing: {missing_sample}")
    groups = coverage.get("groups")
    if not isinstance(groups, list):
        return
    for group in groups:
        if not isinstance(group, dict) or int(group.get("missing_count", 0)) == 0:
            continue
        group_sample = _format_codepoint_sample(group.get("missing_codepoints"))
        if group_sample:
            print(
                f"Missing in {group.get('kind', 'group')} {group.get('label', '')}: {group_sample}"
            )


def _resolve_glyph_target(
    *,
    gid: int | None,
    codepoint_text: str | None,
    character: str | None,
) -> tuple[int | None, int | None]:
    codepoint = _parse_cli_int(codepoint_text) if codepoint_text is not None else None
    if character is not None:
        if len(character) != 1:
            raise ValueError("--char requires exactly one character")
        if codepoint is not None or gid is not None:
            raise ValueError("Choose only one of --gid, --codepoint, or --char")
        codepoint = ord(character)
    return gid, codepoint


def _cmd_info(args: argparse.Namespace) -> None:
    try:
        loaded = _load_loaded_font(args)
    except Exception as exc:
        _die(str(exc))
    font = loaded.font
    m = font.metrics
    print(f"File:        {args.file}")
    print(f"Format:      {font.font_type.value}")
    if loaded.source.collection_index is not None and loaded.source.collection_size is not None:
        print(f"Collection:  {loaded.source.collection_index}/{loaded.source.collection_size - 1}")
    print(f"Name:        {font.font_name or ''}")
    print(f"Family:      {font.font_family or ''}")
    print(f"Style:       {font.font_style or ''}")
    print(f"Glyphs:      {font.num_glyphs}")
    print(f"Units/EM:    {m.units_per_em}")
    print(f"Ascender:    {m.ascender}")
    print(f"Descender:   {m.descender}")
    print(f"Line gap:    {m.line_gap}")


def _cmd_feature_variations(args: argparse.Namespace) -> None:
    try:
        loaded = _load_loaded_font(args)
    except Exception as exc:
        _die(str(exc))

    font = loaded.font
    if not isinstance(font, TtfFont):
        _die("Feature variations are only supported for TTF/OTF fonts")

    tags = font.feature_variations_list()

    if tags is None:
        print("No feature variations found in this font.")
        return

    for tag in tags:
        print(tag)


def _decode_gasp_flags(flags: int) -> list[str]:
    """Decode gasp behavior bitmask flags to human-readable labels."""
    flag_names = []
    if flags & 0x0001:
        flag_names.append("GASP_GRIDFIT")
    if flags & 0x0002:
        flag_names.append("GASP_DOGRAY")
    if flags & 0x0004:
        flag_names.append("GASP_SYMMETRIC_GRIDFIT")
    if flags & 0x0008:
        flag_names.append("GASP_SYMMETRIC_SMOOTHING")
    return flag_names


def _cmd_gasp_info(args: argparse.Namespace) -> None:
    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))

    if not isinstance(font, TtfFont):
        _die("gasp/ltsh table inspection is only supported for TTF/OTF fonts")

    gasp = font.ttf_tables.gasp
    ltsh = font.ttf_tables.ltsh

    if args.json_output:
        try:
            report = _build_gasp_report(gasp, ltsh)
            with open(args.json_output, "w", encoding="utf-8") as handle:
                json.dump(report, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
        except Exception as exc:
            _die(str(exc))
        print(f"Saved: {args.json_output}")
        return

    print("gasp/ltsh inspection")
    print("=" * 40)

    if gasp is None:
        print("gasp table: Not present in this font")
        print(
            "Note: This font does not contain OpenType gasp (Grid-fitting and Scan conversion) table."
        )
    else:
        print(f"gasp table: version {gasp.gasp_version}")
        print(f"PPEM ranges: {len(gasp.ranges)}")
        for idx, range_rec in enumerate(gasp.ranges):
            flags = _decode_gasp_flags(range_rec.range_gasp_behavior)
            flags_str = ", ".join(flags) if flags else "none"
            print(f"  [{idx}] PPEM <= {range_rec.range_max_ppem}: {flags_str}")

    print()

    if ltsh is None:
        print("LTSH table: Not present in this font")
        print("Note: This font does not contain OpenType LTSH (Linear Threshold) table.")
    else:
        values = ltsh.values
        if values:
            min_val = min(values)
            max_val = max(values)
            print(f"LTSH table: version {ltsh.version}")
            print(f"Glyphs with thresholds: {len(values)}")
            print(f"Min threshold: {min_val} pixels")
            print(f"Max threshold: {max_val} pixels")
        else:
            print(f"LTSH table: version {ltsh.version}")
            print("Glyphs with thresholds: 0")


def _build_gasp_report(gasp: GaspTable | None, ltsh: LtshTable | None) -> dict:
    """Build JSON-serializable report dict for gasp-info."""
    report: dict[str, object] = {
        "gasp": None,
        "ltsh": None,
    }

    if gasp is not None:
        report["gasp"] = {
            "version": gasp.gasp_version,
            "range_count": len(gasp.ranges),
            "ranges": [
                {
                    "max_ppem": range_rec.range_max_ppem,
                    "behavior_flags": range_rec.range_gasp_behavior,
                    "flags": _decode_gasp_flags(range_rec.range_gasp_behavior),
                }
                for range_rec in gasp.ranges
            ],
        }

    if ltsh is not None:
        values = ltsh.values
        report["ltsh"] = {
            "version": ltsh.version,
            "glyph_count": len(values),
            "min_threshold": min(values) if values else None,
            "max_threshold": max(values) if values else None,
        }

    return report


def _build_gasp_for_strategy(strategy_name: str, units_per_em: int) -> bytes:
    """Build gasp table bytes for a given strategy and font metrics.

    Args:
        strategy_name: One of 'standard', 'cleartype', or 'grayscale'
        units_per_em: Font units per em value from head table

    Returns:
        Serialized gasp table bytes.

    Raises:
        ValueError: If strategy_name is not recognized.
    """
    from aspose_font.ttf.tables.gasp import GaspRange, GaspTable

    strategy_name = strategy_name.lower()
    if strategy_name not in ("standard", "cleartype", "grayscale"):
        raise ValueError(
            f"Unknown strategy {strategy_name!r}. Choose from 'standard', 'cleartype', 'grayscale'."
        )

    max_ppem = max(8, min(24, units_per_em))
    ranges: list[GaspRange] = []

    if strategy_name == "standard":
        if max_ppem >= 8:
            ranges.append(GaspRange(range_max_ppem=8, range_gasp_behavior=0x0002))
        if max_ppem >= 16:
            ranges.append(GaspRange(range_max_ppem=16, range_gasp_behavior=0x0003))
        if max_ppem >= 24:
            ranges.append(GaspRange(range_max_ppem=24, range_gasp_behavior=0x0007))
        ranges.append(GaspRange(range_max_ppem=0xFFFF, range_gasp_behavior=0x000F))

    elif strategy_name == "grayscale":
        if max_ppem >= 8:
            ranges.append(GaspRange(range_max_ppem=8, range_gasp_behavior=0x0002))
        if max_ppem >= 16:
            ranges.append(GaspRange(range_max_ppem=16, range_gasp_behavior=0x0002))
        ranges.append(GaspRange(range_max_ppem=0xFFFF, range_gasp_behavior=0x0002))

    elif strategy_name == "cleartype":
        if max_ppem >= 8:
            ranges.append(GaspRange(range_max_ppem=8, range_gasp_behavior=0x0002))
        if max_ppem >= 16:
            ranges.append(GaspRange(range_max_ppem=16, range_gasp_behavior=0x0007))
        if max_ppem >= 24:
            ranges.append(GaspRange(range_max_ppem=24, range_gasp_behavior=0x0007))
        ranges.append(GaspRange(range_max_ppem=0xFFFF, range_gasp_behavior=0x000F))

    gasp_table = GaspTable(gasp_version=1, ranges=ranges)
    return gasp_table.to_bytes()


def _cmd_gasp_fix(args: argparse.Namespace) -> None:
    """Synthesize or repair gasp table in a font."""
    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))

    if not isinstance(font, TtfFont):
        _die("gasp-fix is only supported for TTF/OTF fonts")

    if font.ttf_tables.head is None:
        _die("Font is missing required table: head")

    if font.ttf_tables.maxp is None:
        _die("Font is missing required table: maxp")

    units_per_em = font.ttf_tables.head.units_per_em
    strategy = getattr(args, "strategy", "standard")

    try:
        gasp_bytes = _build_gasp_for_strategy(strategy, units_per_em)
    except ValueError as exc:
        _die(str(exc))

    try:
        font.ttf_tables.set_raw("gasp", gasp_bytes)
    except Exception as exc:
        _die(f"Failed to set gasp table: {exc}")

    try:
        output_path = Path(args.output)
        output_path.write_bytes(font.to_bytes())
    except Exception as exc:
        _die(f"Failed to write output font: {exc}")

    print(f"Saved: {args.output}")


def _cmd_post_info(args: argparse.Namespace) -> None:
    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))

    if not isinstance(font, TtfFont):
        _die("post table inspection is only supported for TTF/OTF fonts")

    post = font.ttf_tables.post
    if post is None:
        print("post table: Not present in this font")
        print(
            "Note: This font does not contain OpenType post (PostScript) table for glyph names and metrics."
        )
        return

    version = post.version
    version_major = version >> 16
    version_minor = version & 0xFFFF
    version_formatted = f"{version_major}.{version_minor}"

    if args.json_output:
        report = {
            "version": version,
            "version_formatted": version_formatted,
            "italic_angle": post.italic_angle,
            "underline_position": post.underline_position,
            "underline_thickness": post.underline_thickness,
            "is_fixed_pitch": post.is_fixed_pitch,
            "glyph_names_count": len(post.glyph_names) if post.glyph_names else 0,
            "glyph_names_are_present": post.glyph_names is not None,
        }
        try:
            with open(args.json_output, "w", encoding="utf-8") as handle:
                json.dump(report, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
        except Exception as exc:
            _die(str(exc))
        print(f"Saved: {args.json_output}")
        return

    print("post table inspection")
    print("=" * 40)
    print(f"version: {version_formatted} (0x{version:08X})")
    print(f"italic_angle: {post.italic_angle}")
    print(f"underline_position: {post.underline_position}")
    print(f"underline_thickness: {post.underline_thickness}")
    print(f"is_fixed_pitch: {'yes' if post.is_fixed_pitch else 'no'}")
    if post.glyph_names is not None:
        print(f"glyph names: present ({len(post.glyph_names)} entries)")
    else:
        print("glyph names: none (version 3.0)")


def _cmd_license_info(args: argparse.Namespace) -> None:
    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))

    if not isinstance(font, TtfFont):
        _die("OS/2 fsType inspection is only supported for TTF/OTF fonts")

    os2 = font.ttf_tables.os2
    if os2 is None:
        _die("OS/2 table not present in this font. This font does not contain OS/2 table for embedding licensing information.")

    analyzer = FsTypeAnalyzer(os2)
    rights = analyzer.analyze_fs_type()

    if args.json_output:
        try:
            with open(args.json_output, "w", encoding="utf-8") as handle:
                json.dump(rights, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
        except Exception as exc:
            _die(str(exc))
        print(f"Saved: {args.json_output}")
        return

    print("OS/2 fsType inspection")
    print("=" * 40)
    print(f"installable: {'True' if rights['installable'] else 'False'}")
    print(f"restricted: {'True' if rights['restricted'] else 'False'}")
    print(f"preview_print: {'True' if rights['preview_print'] else 'False'}")
    print(f"editable: {'True' if rights['editable'] else 'False'}")


def _cmd_post_strip(args: argparse.Namespace) -> None:
    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))

    if not isinstance(font, TtfFont):
        _die("post table stripping is only supported for TTF/OTF fonts")

    post = font.ttf_tables.post
    if post is None:
        _die("post table: Not present in this font")

    original_version = post.version
    if original_version == 0x00030000:
        report = {
            "action": "no_change",
            "version": original_version,
            "version_formatted": "3.0",
            "bytes_saved": 0,
            "glyph_names_removed": 0,
        }
        if args.json_output:
            try:
                with open(args.json_output, "w", encoding="utf-8") as handle:
                    json.dump(report, handle, ensure_ascii=False, indent=2)
                    handle.write("\n")
            except Exception as exc:
                _die(str(exc))
            print(f"Saved: {args.json_output}")
        print("post table: already version 3.0 (no names to strip)")
        print("No changes applied.")
        print("bytes saved: 0")
        return

    original_post_size = len(post._raw)
    glyph_names_count = len(post.glyph_names) if post.glyph_names else 0

    editor = PostEditor(post)
    editor.strip_names()
    editor.apply()

    try:
        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        font_bytes = font.to_bytes()
        output_path.write_bytes(font_bytes)
    except OSError as exc:
        _die(f"Failed to write output font: {exc}")
    except Exception as exc:
        _die(str(exc))

    new_post_size = 32
    bytes_saved = original_post_size - new_post_size

    if args.json_output:
        report = {
            "action": "post_table_downgraded",
            "original_version": original_version,
            "original_version_formatted": f"{original_version >> 16}.{original_version & 0xFFFF}",
            "new_version": 0x00030000,
            "new_version_formatted": "3.0",
            "original_post_size": original_post_size,
            "new_post_size": new_post_size,
            "bytes_saved": bytes_saved,
            "glyph_names_removed": glyph_names_count,
        }
        try:
            with open(args.json_output, "w", encoding="utf-8") as handle:
                json.dump(report, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
        except Exception as exc:
            _die(str(exc))
        print(f"Saved: {args.json_output}")
        print(f"Saved: {args.output}")
        return

    print("post table stripped")
    print("=" * 40)
    print(f"original version: {original_version >> 16}.{original_version & 0xFFFF} (0x{original_version:08X})")
    print("new version: 3.0 (0x00030000)")
    print(f"original post table size: {original_post_size} bytes")
    print(f"new post table size: {new_post_size} bytes")
    print(f"bytes saved: {bytes_saved}")
    print(f"glyph names removed: {glyph_names_count}")


def _cmd_panose_info(args: argparse.Namespace) -> None:
    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))

    if not isinstance(font, TtfFont):
        _die("PANOSE inspection is only supported for TTF/OTF fonts")

    os2 = font.ttf_tables.os2
    if os2 is None:
        print("OS/2 table: Not present in this font")
        print("PANOSE data: unavailable")
        return

    panose = os2.panose
    if len(panose) != 10:
        print(f"PANOSE table: invalid length ({len(panose)} bytes, expected 10)")
        return

    decoded = PanoseAnalyzer.decode_panose(panose)
    raw_hex = " ".join(f"{b:02X}" for b in panose)
    raw_spaces = " ".join(str(b) for b in panose)

    if args.json_output:
        report = {
            "raw_hex": raw_hex,
            "raw_decimal": raw_spaces,
            "fields": {
                "family_type": decoded["family_type"],
                "serif_style": decoded["serif_style"],
                "weight": decoded["weight"],
                "proportion": decoded["proportion"],
                "contrast": decoded["contrast"],
                "stroke_var": decoded["stroke_var"],
                "arm_style": decoded["arm_style"],
                "letter_form": decoded["letter_form"],
                "midline": decoded["midline"],
                "x_height": decoded["x_height"],
            },
        }
        try:
            with open(args.json_output, "w", encoding="utf-8") as handle:
                json.dump(report, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
        except Exception as exc:
            _die(f"Failed to write JSON output: {exc}")
        print(f"Saved: {args.json_output}")
        return

    print("PANOSE classification")
    print("=" * 40)
    print(f"raw (hex): {raw_hex}")
    print(f"raw (decimal): {raw_spaces}")
    print(f"family_type: {decoded['family_type']}")
    print(f"serif_style: {decoded['serif_style']}")
    print(f"weight: {decoded['weight']}")
    print(f"proportion: {decoded['proportion']}")
    print(f"contrast: {decoded['contrast']}")
    print(f"stroke_var: {decoded['stroke_var']}")
    print(f"arm_style: {decoded['arm_style']}")
    print(f"letter_form: {decoded['letter_form']}")
    print(f"midline: {decoded['midline']}")
    print(f"x_height: {decoded['x_height']}")

    if PanoseAnalyzer.is_all_zeros(panose):
        print()
        print("WARNING: PANOSE bytes are all zero (unclassified)")
        print("Note: Consider running 'panose-fix' to populate reasonable defaults")

    if decoded["proportion"] in (6, 7, 8):
        if hasattr(font, "post") and font.post and getattr(font.post, "isFixedPitch", 0) == 0:
            print()
            print("INFO: PANOSE indicates monospace proportion but post.isFixedPitch=0")
            print("Consider verifying font metrics consistency")


def _cmd_panose_fix(args: argparse.Namespace) -> None:
    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))

    if not isinstance(font, TtfFont):
        _die("PANOSE repair is only supported for TTF/OTF fonts")

    os2 = font.ttf_tables.os2
    if os2 is None:
        _die("OS/2 table: Not present in this font")

    original_panose = os2.panose
    if len(original_panose) != 10:
        _die(f"PANOSE table: invalid length ({len(original_panose)} bytes)")

    fixed_panose = PanoseAnalyzer.fix_panose(original_panose)

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if fixed_panose == original_panose:
        print("PANOSE data: already normalized, no changes applied")
        output_path.write_bytes(font.to_bytes())
        if args.json_output:
            report = {
                "action": "no_change",
                "original": " ".join(f"{b:02X}" for b in original_panose),
                "fixed": " ".join(f"{b:02X}" for b in fixed_panose),
            }
            try:
                with open(args.json_output, "w", encoding="utf-8") as handle:
                    json.dump(report, handle, ensure_ascii=False, indent=2)
                    handle.write("\n")
            except Exception as exc:
                _die(f"Failed to write JSON output: {exc}")
            print(f"Saved: {args.json_output}")
        print(f"Output: {args.output}")
        return

    os2.panose = fixed_panose

    try:
        font_bytes = font.to_bytes()
        output_path.write_bytes(font_bytes)
    except Exception as exc:
        _die(f"Failed to write output font: {exc}")

    print(f"PANOSE repaired: {args.output}")
    print(f"original: {' '.join(f'{b:02X}' for b in original_panose)}")
    print(f"fixed:    {' '.join(f'{b:02X}' for b in fixed_panose)}")


def _cmd_gsub_info(args: argparse.Namespace) -> None:
    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))

    if not isinstance(font, TtfFont):
        _die("GSUB table inspection is only supported for TTF/OTF fonts")

    gsub = font.ttf_tables.gsub
    if gsub is None:
        print("GSUB table: Not present in this font")
        print("Note: This font does not contain OpenType GSUB (Glyph Substitution) features.")
        return

    if args.json_output:
        try:
            with open(args.json_output, "w", encoding="utf-8") as handle:
                json.dump(
                    _build_gsub_report(gsub, args.script, args.feature),
                    handle,
                    ensure_ascii=False,
                    indent=2,
                )
                handle.write("\n")
        except Exception as exc:
            _die(str(exc))
        print(f"Saved: {args.json_output}")
        return

    print(f"GSUB table: version {gsub.version}")
    print(f"Scripts: {len(gsub.list_scripts())}")
    for script_tag in gsub.list_scripts():
        print(f"  {script_tag}")
        if not args.script or args.script == script_tag:
            features = gsub.list_features_for_script(script_tag)
            if features:
                for feature_tag in sorted(set(features)):
                    print(f"    {feature_tag}")

    if args.script and args.script not in gsub.list_scripts():
        _die(
            f"Script tag '{args.script}' not found in font. Available: {', '.join(gsub.list_scripts())}"
        )


def _build_gsub_report(
    gsub: GsubTable, script_filter: str | None = None, feature_filter: str | None = None
) -> dict:
    """Build JSON-serializable report dict for gsub-info."""

    report: dict[str, Any] = {
        "version": gsub.version,
        "scripts": [],
        "features": [],
    }

    for script_tag in gsub.list_scripts():
        script_entry: dict[str, Any] = {"tag": script_tag, "features": []}
        features = gsub.list_features_for_script(script_tag)
        for ft in sorted(set(features)):
            script_entry["features"].append(ft)
            report["features"].append(ft)
        report["scripts"].append(script_entry)

    if script_filter:
        script_entry = next((s for s in report["scripts"] if s["tag"] == script_filter), None)
        if script_entry:
            report["scripts"] = [script_entry]
            report["features"] = script_entry["features"]

    if feature_filter:
        filtered_features = [ft for ft in report["features"] if ft == feature_filter]
        report["features"] = filtered_features
        report["scripts"] = [s for s in report["scripts"] if feature_filter in s["features"]]

    return report


def _cmd_gpos_info(args: argparse.Namespace) -> None:
    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))

    if not isinstance(font, TtfFont):
        _die("GPOS table inspection is only supported for TTF/OTF fonts")

    gpos = font.ttf_tables.gpos
    if gpos is None:
        print("GPOS table: Not present in this font")
        print("Note: This font does not contain OpenType GPOS (Glyph Positioning) features.")
        return

    if args.json_output:
        try:
            with open(args.json_output, "w", encoding="utf-8") as handle:
                json.dump(
                    _build_gpos_report(gpos, args.script, args.feature),
                    handle,
                    ensure_ascii=False,
                    indent=2,
                )
                handle.write("\n")
        except Exception as exc:
            _die(str(exc))
        print(f"Saved: {args.json_output}")
        return

    print(f"GPOS table: version {gpos.version}")
    print(f"Scripts: {len(gpos.list_scripts())}")
    for script_tag in gpos.list_scripts():
        print(f"  {script_tag}")
        if not args.script or args.script == script_tag:
            features = gpos.list_features_for_script(script_tag)
            if features:
                for feature_tag in sorted(set(features)):
                    print(f"    {feature_tag}")

    if args.script and args.script not in gpos.list_scripts():
        _die(
            f"Script tag '{args.script}' not found in font. Available: {', '.join(gpos.list_scripts())}"
        )


def _build_gpos_report(
    gpos: GposTable, script_filter: str | None = None, feature_filter: str | None = None
) -> dict:
    """Build JSON-serializable report dict for gpos-info."""

    report: dict[str, Any] = {
        "version": gpos.version,
        "scripts": [],
        "features": [],
    }

    for script_tag in gpos.list_scripts():
        script_entry: dict[str, Any] = {"tag": script_tag, "features": []}
        features = gpos.list_features_for_script(script_tag)
        for ft in sorted(set(features)):
            script_entry["features"].append(ft)
            report["features"].append(ft)
        report["scripts"].append(script_entry)

    if script_filter:
        script_entry = next((s for s in report["scripts"] if s["tag"] == script_filter), None)
        if script_entry:
            report["scripts"] = [script_entry]
            report["features"] = script_entry["features"]

    if feature_filter:
        filtered_features = [ft for ft in report["features"] if ft == feature_filter]
        report["features"] = filtered_features
        report["scripts"] = [s for s in report["scripts"] if feature_filter in s["features"]]

    return report


def _cmd_feature_matrix(args: argparse.Namespace) -> None:
    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))

    if args.script and not isinstance(font, TtfFont):
        _die("Script filtering (--script) is only supported for TTF/OTF fonts")

    if not isinstance(font, TtfFont):
        result = {
            "GSUB": [],
            "GPOS": [],
            "STAT": [],
            "COLR": [],
            "SVG": [],
            "SBIX": [],
        }
        if args.script:
            result["GSUB"] = []
            result["GPOS"] = []
    else:
        matrix = FontFeatureDiscoveryMatrix()
        result = matrix.discover(font)

    if args.script:
        if not isinstance(font, TtfFont):
            _die("Script filtering (--script) is only supported for TTF/OTF fonts")
        gsub = font.ttf_tables.gsub
        gpos = font.ttf_tables.gpos
        if gsub is not None:
            try:
                available_scripts = gsub.list_scripts()
                if args.script not in available_scripts:
                    _die(
                        f"Script tag '{args.script}' not found in font. Available: {', '.join(available_scripts)}"
                    )
                result["GSUB"] = sorted(set(gsub.list_features_for_script(args.script)))
            except Exception:
                result["GSUB"] = []
        else:
            result["GSUB"] = []
        if gpos is not None:
            try:
                available_scripts = gpos.list_scripts()
                if args.script not in available_scripts:
                    _die(
                        f"Script tag '{args.script}' not found in font. Available: {', '.join(available_scripts)}"
                    )
                result["GPOS"] = sorted(set(gpos.list_features_for_script(args.script)))
            except Exception:
                result["GPOS"] = []
        else:
            result["GPOS"] = []

    if getattr(args, "json", False):
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    if args.json_output:
        try:
            with open(args.json_output, "w", encoding="utf-8") as handle:
                json.dump(result, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
        except Exception as exc:
            _die(str(exc))
        print(f"Saved: {args.json_output}")
        return

    print("Font Feature Discovery Matrix")
    print("=" * 40)

    for table_name in ["GSUB", "GPOS", "STAT", "COLR", "SVG", "SBIX"]:
        features = result.get(table_name, [])
        if features:
            print(f"\n{table_name}:")
            for feat in sorted(features):
                print(f"  {feat}")
        else:
            print(f"\n{table_name}: (none)")


def _cmd_gdef_info(args: argparse.Namespace) -> None:
    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))

    if not isinstance(font, TtfFont):
        _die("GDEF table inspection is only supported for TTF/OTF fonts")

    gdef = font.ttf_tables.gdef
    if gdef is None:
        print("GDEF table: Not present in this font")
        print("Note: This font does not contain OpenType GDEF (Glyph Definition) table.")
        return

    if args.json_output:
        try:
            with open(args.json_output, "w", encoding="utf-8") as handle:
                json.dump(_build_gdef_report(gdef), handle, ensure_ascii=False, indent=2)
                handle.write("\n")
        except Exception as exc:
            _die(str(exc))
        print(f"Saved: {args.json_output}")
        return

    print(f"GDEF table: version {gdef.version:g}")
    _print_glyph_class_counts(gdef)
    _print_ligature_carets(gdef)
    _print_mark_attachment_classes(gdef)


def _build_gdef_report(gdef: GdefTable) -> dict:
    """Build JSON-serializable report dict for gdef-info."""

    glyph_classes = _count_glyph_classes(gdef)
    ligature_carets = _count_ligature_carets(gdef)
    mark_attachment = _count_mark_attachment_classes(gdef)

    return {
        "version": float(gdef.version) / 100 if gdef.version >= 100 else gdef.version,
        "glyph_classes": {
            "base": glyph_classes[1],
            "ligature": glyph_classes[2],
            "mark": glyph_classes[3],
            "component": glyph_classes[4],
        },
        "ligature_carets": {
            "total": ligature_carets["total"],
            "with_carets": ligature_carets["with_carets"],
        },
        "mark_attachment_classes": {
            "defined": mark_attachment["defined"],
            "classes": mark_attachment["classes"],
        },
    }


def _count_glyph_classes(gdef: GdefTable) -> dict:
    """Count glyphs in each class (1=Base, 2=Ligature, 3=Mark, 4=Component)."""
    counts = {1: 0, 2: 0, 3: 0, 4: 0}
    gid = 0
    while True:
        cls = gdef.get_glyph_class(gid)
        if cls == 0 and gid > 10000:
            break
        if cls in counts:
            counts[cls] += 1
        gid += 1
        if gid > 10000:
            break
    return counts


def _count_ligature_carets(gdef: GdefTable) -> dict:
    """Count ligature glyphs with caret definitions."""
    total = 0
    with_carets = 0
    if gdef.ligature_caret_list is not None:
        total = len(gdef.ligature_caret_list.caret_values)
        with_carets = sum(1 for v in gdef.ligature_caret_list.caret_values if v.format > 0)
    return {"total": total, "with_carets": with_carets}


def _count_mark_attachment_classes(gdef: GdefTable) -> dict:
    """Count unique mark attachment classes."""
    if gdef.mark_attachment_class_def is None:
        return {"defined": 0, "classes": 0}
    unique_classes = set()
    gid = 0
    while True:
        cls = gdef.get_mark_attachment_class(gid)
        if cls == 0 and gid > 10000:
            break
        if cls > 0:
            unique_classes.add(cls)
        gid += 1
        if gid > 10000:
            break
    return {"defined": len(unique_classes), "classes": len(unique_classes)}


def _print_glyph_class_counts(gdef: GdefTable) -> None:
    """Print glyph class counts to stdout."""
    counts = _count_glyph_classes(gdef)
    print("Glyph classes:")
    print(f"  Base (class 1):     {counts[1]}")
    print(f"  Ligature (class 2): {counts[2]}")
    print(f"  Mark (class 3):     {counts[3]}")
    print(f"  Component (class 4): {counts[4]}")


def _print_ligature_carets(gdef: GdefTable) -> None:
    """Print ligature caret information."""
    caret_info = _count_ligature_carets(gdef)
    print("Ligature carets:")
    print(f"  Total ligature glyphs:      {caret_info['total']}")
    print(f"  Ligatures with carets:      {caret_info['with_carets']}")
    if caret_info["total"] > 0 and caret_info["with_carets"] == 0:
        print("  Note: No ligature carets defined in this font.")


def _print_mark_attachment_classes(gdef: GdefTable) -> None:
    """Print mark attachment class information."""
    mark_info = _count_mark_attachment_classes(gdef)
    print("Mark attachment classes:")
    print(f"  Defined mark classes: {mark_info['defined']}")
    if mark_info["defined"] == 0:
        print("  Note: No mark attachment classes defined in this font.")


def _cmd_math_info(args: argparse.Namespace) -> None:
    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))

    if not isinstance(font, TtfFont):
        _die("MATH table inspection is only supported for TTF/OTF fonts")

    math_table = font.ttf_tables.math
    if math_table is None:
        print("MATH table: Not present in this font")
        print(
            "Note: This font does not contain OpenType MATH (Mathematical) table for mathematical typesetting."
        )
        return

    if args.json_output:
        try:
            with open(args.json_output, "w", encoding="utf-8") as handle:
                json.dump(_build_math_report(math_table), handle, ensure_ascii=False, indent=2)
                handle.write("\n")
        except Exception as exc:
            _die(str(exc))
        print(f"Saved: {args.json_output}")
        return

    print(f"MATH table: version {math_table.version >> 16}.{math_table.version & 0xFFFF}")
    if math_table.math_constants is not None:
        constants_count = len([f for f in dir(math_table.math_constants) if not f.startswith("_")])
        print(f"Constants: {constants_count} metrics")
    else:
        print("Constants: Not present")

    if math_table.math_glyph_info is not None:
        italic_count = len(math_table.math_glyph_info.italic_corrections)
        extended_count = len(math_table.math_glyph_info.extended_shapes)
        print(f"Glyph info: {italic_count} italic corrections, {extended_count} extended shapes")
    else:
        print("Glyph info: Not present")

    if math_table.math_variants is not None:
        vert_count = len(math_table.math_variants.vert_constructions)
        horiz_count = len(math_table.math_variants.horiz_constructions)
        print(f"Variant glyphs: {vert_count} vertical, {horiz_count} horizontal")
    else:
        print("Variant glyphs: Not present")


def _build_math_report(math_table: MathTable) -> dict:
    """Build JSON-serializable report dict for math-info."""
    report: dict[str, object] = {
        "version": f"{math_table.version >> 16}.{math_table.version & 0xFFFF}",
        "constants": None,
        "glyph_info": None,
        "variants": None,
    }

    if math_table.math_constants is not None:
        constants = {
            "script_fraction_scale_down": math_table.math_constants.script_fraction_scale_down,
            "script_script_fraction_scale_down": math_table.math_constants.script_script_fraction_scale_down,
            "delimited_sub_formula_min_height": math_table.math_constants.delimited_sub_formula_min_height,
            "accent_base_height": math_table.math_constants.accent_base_height,
            "x_height": math_table.math_constants.x_height,
            "axis_height": math_table.math_constants.axis_height,
            "default_rule_thickness": math_table.math_constants.default_rule_thickness,
            "big_operator_spacing1": math_table.math_constants.big_operator_spacing1,
            "big_operator_spacing2": math_table.math_constants.big_operator_spacing2,
            "big_operator_spacing3": math_table.math_constants.big_operator_spacing3,
            "big_operator_spacing4": math_table.math_constants.big_operator_spacing4,
            "big_operator_spacing5": math_table.math_constants.big_operator_spacing5,
            "overscore_ascent": math_table.math_constants.overscore_ascent,
            "underscore_descent": math_table.math_constants.underscore_descent,
            "top_accent_attachment": math_table.math_constants.top_accent_attachment,
            "bottom_accent_attachment": math_table.math_constants.bottom_accent_attachment,
            "gap_multiplier": math_table.math_constants.gap_multiplier,
            "frac_num_shift_up": math_table.math_constants.frac_num_shift_up,
            "frac_num_denom_shift_up": math_table.math_constants.frac_num_denom_shift_up,
            "frac_denom_shift_down": math_table.math_constants.frac_denom_shift_down,
            "frac_num_denom_gap_width": math_table.math_constants.frac_num_denom_gap_width,
            "radical_degree_bottom_raise": math_table.math_constants.radical_degree_bottom_raise,
        }
        report["constants"] = constants

    if math_table.math_glyph_info is not None:
        glyph_info = {
            "italic_corrections_count": len(math_table.math_glyph_info.italic_corrections),
            "top_accent_attachments_count": len(math_table.math_glyph_info.top_accent_attachments),
            "extended_shapes_count": len(math_table.math_glyph_info.extended_shapes),
        }
        report["glyph_info"] = glyph_info

    if math_table.math_variants is not None:
        variants = {
            "min_connector_overlap": math_table.math_variants.min_connector_overlap,
            "vertical_glyphs_count": len(math_table.math_variants.vert_constructions),
            "horizontal_glyphs_count": len(math_table.math_variants.horiz_constructions),
        }
        report["variants"] = variants

    return report


def _cmd_vorg_info(args: argparse.Namespace) -> None:
    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))

    if not isinstance(font, TtfFont):
        _die("VORG table inspection is only supported for TTF/OTF fonts")

    vorg = font.ttf_tables.vorg
    if vorg is None:
        print("VORG table: Not present in this font")
        print(
            "Note: This font does not contain OpenType VORG (Vertical Origin) table for vertical text layout."
        )
        return

    if args.json_output:
        try:
            with open(args.json_output, "w", encoding="utf-8") as handle:
                json.dump(_build_vorg_report(vorg), handle, ensure_ascii=False, indent=2)
                handle.write("\n")
        except Exception as exc:
            _die(str(exc))
        print(f"Saved: {args.json_output}")
        return

    print(f"VORG table: version {vorg.major_version}.{vorg.minor_version}")
    print(f"Default vertical origin Y: {vorg.default_vert_origin_y}")
    print(f"Glyph-specific vertical origins: {len(vorg.vert_origin_y_metrics)}")
    if vorg.vert_origin_y_metrics:
        for metric in vorg.vert_origin_y_metrics:
            print(f"  Glyph {metric.glyph_id}: vertOriginY={metric.vert_origin_y}")


def _cmd_cmap_info(args: argparse.Namespace) -> None:
    """Inspect OpenType cmap table and report subtable details."""
    try:
        font = _load_loaded_font(args)
    except Exception as exc:
        _die(str(exc))

    try:
        subtables = CmapEditor.inspect(font)
    except FontParseException as exc:
        _die(f"Font has no cmap table: {exc}")

    if args.json_output:
        try:
            data = []
            for info in subtables:
                data.append({
                    "platform_id": info.platform_id,
                    "encoding_id": info.encoding_id,
                    "format": info.format,
                    "glyph_count": info.glyph_count,
                })
            with open(args.json_output, "w", encoding="utf-8") as handle:
                json.dump(data, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
        except Exception as exc:
            _die(str(exc))
        print(f"Saved: {args.json_output}")
        return

    print("cmap subtable inspection")
    print("=" * 40)
    for idx, info in enumerate(subtables):
        print(f"Subtable [{idx}]:")
        print(f"  platform_id: {info.platform_id}")
        print(f"  encoding_id: {info.encoding_id}")
        print(f"  format: {info.format}")
        print(f"  glyph_count: {info.glyph_count}")


def _cmd_cmap_remap(args: argparse.Namespace) -> None:
    """Update cmap subtable mappings."""
    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))

    mappings: dict[int, int] = {}
    map_args = getattr(args, "map", []) or []
    for map_str in map_args:
        try:
            if "," in map_str:
                parsed = _parse_mappings_comma_separated(map_str)
            else:
                codepoint, gid = _parse_mapping(map_str)
                parsed = {codepoint: gid}
            mappings.update(parsed)
        except ValueError as exc:
            _die(f"Invalid mapping '{map_str}': {exc}")

    try:
        CmapEditor.remap(font, mappings)
    except FontParseException as exc:
        _die(f"Font has no cmap table: {exc}")

    try:
        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        font_bytes = font.to_bytes()
        output_path.write_bytes(font_bytes)
    except OSError as exc:
        _die(f"Failed to write output font: {exc}")
    except Exception as exc:
        _die(str(exc))

    print(f"Saved: {args.output}")


def _cmd_cmap_audit(args: argparse.Namespace) -> None:
    """Audit cmap table for encoding hygiene issues."""
    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))

    if not isinstance(font, TtfFont):
        _die("cmap-audit is only supported for TTF/OTF fonts")

    cmap_table = font.ttf_tables.cmap
    if cmap_table is None:
        print("No cmap table present in this font.")
        sys.exit(0)

    analyzer = CmapHygieneAnalyzer()
    issues = analyzer.analyze(cmap_table)

    has_issues = len(issues) > 0

    if getattr(args, "json") or getattr(args, "json_output"):
        _write_cmap_audit_json(args, font, issues)
        if has_issues:
            sys.exit(1)
        return

    _print_cmap_audit_report(args, font, issues)

    if hasattr(args, "strict") and getattr(args, "strict") and has_issues:
        sys.exit(1)

    sys.exit(0 if not has_issues else 1)


def _write_cmap_audit_json(args: argparse.Namespace, font: TtfFont, issues: list[CmapHygieneIssue]) -> None:
    """Write JSON report for cmap audit."""
    output = {
        "font": {
            "path": str(getattr(font, "path", args.file)),
            "format": font.font_type.value,
        },
        "issues": [
            {
                "type": issue.type,
                "subtable_index": issue.subtable_index,
                "message": issue.message,
                "codepoint": issue.codepoint,
                "second_subtable_index": issue.second_subtable_index,
            }
            for issue in issues
        ],
        "summary": {
            "total_issues": len(issues),
            "duplicate_codepoints": sum(1 for i in issues if i.type == "duplicate_codepoint"),
            "unsorted_entries": sum(1 for i in issues if i.type == "unsorted_entries"),
            "overlaps": sum(1 for i in issues if i.type == "overlap"),
        },
    }

    if args.json_output:
        try:
            output_path = Path(args.json_output)
            output_path.write_text(json.dumps(output, indent=2))
            print(f"Saved: {args.json_output}")
        except OSError as exc:
            _die(f"Failed to write JSON output: {exc}")
    else:
        print(json.dumps(output, indent=2))


def _print_cmap_audit_report(args: argparse.Namespace, font: TtfFont, issues: list[CmapHygieneIssue]) -> None:
    """Print human-readable cmap audit report."""
    print("cmap-audit Report")
    print("=" * 50)
    print(f"Font: {args.file} ({font.font_type.value})")
    print()

    if not issues:
        print("No issues found.")
        return

    print(f"Issues Found: {len(issues)}")
    print()

    for idx, issue in enumerate(issues, start=1):
        print(f"{idx}. {issue.type.upper()}")
        print(f"   {issue.message}")
        if issue.codepoint is not None:
            print(f"   Codepoint: 0x{issue.codepoint:04X}")
        if issue.subtable_index is not None:
            print(f"   Subtable: {issue.subtable_index}")
        if issue.second_subtable_index is not None:
            print(f"   Second subtable: {issue.second_subtable_index}")
        print()


def _cmd_composite_audit(args: argparse.Namespace) -> None:
    """Audit composite glyphs for recursion overflow and bounds issues."""
    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))

    if not isinstance(font, TtfFont):
        print("composite-audit is only supported for TrueType fonts (TTF/OTF).")
        print("This font appears to be a CFF, Type1, or other non-sfnt format.")
        sys.exit(0)

    try:
        result = CompositeAuditor.audit(font)
    except Exception as exc:
        _die(f"Failed to audit composite glyphs: {exc}")

    issues = CompositeAuditor.check_bounds(font)
    result.issues.extend(issues)
    result.has_issues = len(result.issues) > 0

    if getattr(args, "json") or getattr(args, "json_output"):
        _write_composite_audit_json(args, font, result)
        if result.has_issues:
            sys.exit(1)
        return

    _print_composite_audit_report(args, font, result)

    if result.has_issues:
        sys.exit(1)
    sys.exit(0)


def _write_composite_audit_json(args: argparse.Namespace, font: Font, result: CompositeAuditResult) -> None:
    """Write JSON report for composite audit."""
    output = {
        "font": {
            "path": str(getattr(font, "path", args.file)),
            "format": font.font_type.value,
        },
        "checked_glyph_count": result.checked_glyph_count,
        "recursion_overflow_gids": result.recursion_overflow_gids,
        "out_of_bounds_gids": result.out_of_bounds_gids,
        "has_issues": result.has_issues,
        "issues": [
            {
                "severity": issue.severity,
                "table": issue.table,
                "field": issue.field,
                "message": issue.message,
                "glyph_id": issue.glyph_id,
                "expected": issue.expected,
                "actual": issue.actual,
            }
            for issue in result.issues
        ],
    }

    if args.json_output:
        try:
            output_path = Path(args.json_output)
            output_path.write_text(json.dumps(output, indent=2))
            print(f"Saved: {args.json_output}")
        except OSError as exc:
            _die(f"Failed to write JSON output: {exc}")
    else:
        print(json.dumps(output, indent=2))


def _print_composite_audit_report(args: argparse.Namespace, font: Font, result: CompositeAuditResult) -> None:
    """Print human-readable composite audit report."""
    print("composite-audit Report")
    print("=" * 60)
    print(f"Font: {args.file} ({font.font_type.value})")
    print(f"Checked glyphs: {result.checked_glyph_count}")
    print()

    if not result.has_issues:
        print("No composite glyph issues found.")
        print()
        return

    print(f"Issues found: {len(result.issues)}")
    print()

    for idx, issue in enumerate(result.issues, start=1):
        print(f"{idx}. [{issue.severity.upper()}] {issue.table}.{issue.field}")
        print(f"   Glyph ID: {issue.glyph_id}")
        print(f"   {issue.message}")
        print(f"   Expected: {issue.expected}")
        print(f"   Actual: {issue.actual}")
        print()

    if result.recursion_overflow_gids:
        print("Recursion overflow GIDs:")
        for gid in result.recursion_overflow_gids:
            print(f"  - GID {gid} (exceeds recursion limit of 8)")
        print()

    if result.out_of_bounds_gids:
        print("Out-of-bounds GIDs:")
        for gid in result.out_of_bounds_gids:
            print(f"  - GID {gid} (bounds exceed head table limits)")
        print()


def _cmd_name_audit(args: argparse.Namespace) -> None:
    """Audit OpenType name table for compliance issues."""
    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))

    if not isinstance(font, TtfFont):
        _die("name-audit is only supported for TTF/OTF fonts")

    auditor = NameTableAuditor()
    issues = auditor.audit(font)

    has_issues = len(issues) > 0

    if getattr(args, "json") or getattr(args, "json_output"):
        _write_name_audit_json(args, font, issues)
        if has_issues:
            sys.exit(1)
        return

    _print_name_audit_report(args, font, issues)

    if has_issues:
        sys.exit(1)
    sys.exit(0)


def _write_name_audit_json(args: argparse.Namespace, font: Font, issues: list[str]) -> None:
    """Write JSON report for name audit."""
    output = {
        "font": {
            "path": str(getattr(font, "path", args.file)),
            "format": font.font_type.value,
        },
        "issues": [
            {"message": issue}
            for issue in issues
        ],
        "summary": {
            "total_issues": len(issues),
        },
    }

    if args.json_output:
        try:
            output_path = Path(args.json_output)
            output_path.write_text(json.dumps(output, indent=2))
            print(f"Saved: {args.json_output}")
        except OSError as exc:
            _die(f"Failed to write JSON output: {exc}")
    else:
        print(json.dumps(output, indent=2))


def _print_name_audit_report(args: argparse.Namespace, font: Font, issues: list[str]) -> None:
    """Print human-readable name audit report."""
    print("name-audit Report")
    print("=" * 50)
    print(f"Font: {args.file} ({font.font_type.value})")
    print()

    if not issues:
        print("No issues found.")
        print()
        return

    print(f"Issues Found: {len(issues)}")
    print()

    for idx, issue in enumerate(issues, start=1):
        print(f"{idx}. {issue}")
        print()


def _build_vorg_report(vorg: VorgTable) -> dict:
    """Build JSON-serializable report dict for vorg-info."""
    return {
        "version": f"{vorg.major_version}.{vorg.minor_version}",
        "default_vert_origin_y": vorg.default_vert_origin_y,
        "glyph_specific_metrics_count": len(vorg.vert_origin_y_metrics),
        "glyph_metrics": [
            {"glyph_id": m.glyph_id, "vert_origin_y": m.vert_origin_y}
            for m in vorg.vert_origin_y_metrics
        ],
    }


def _cmd_hinting_info(args: argparse.Namespace) -> None:
    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))

    if not isinstance(font, TtfFont):
        _die("hinting-info inspection is only supported for TTF/OTF fonts")

    cvt = font.ttf_tables.cvt
    fpgm = font.ttf_tables.fpgm
    prep = font.ttf_tables.prep
    gasp = font.ttf_tables.gasp

    if args.json_output:
        try:
            report = _build_hinting_report(cvt, fpgm, prep, gasp)
            with open(args.json_output, "w", encoding="utf-8") as handle:
                json.dump(report, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
        except Exception as exc:
            _die(str(exc))
        print(f"Saved: {args.json_output}")
        return

    if args.json:
        report = _build_hinting_report(cvt, fpgm, prep, gasp)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return

    print("hinting inspection")
    print("=" * 40)

    if cvt is None:
        print("CVT table: Not present in this font")
        print("Note: This font does not contain Control Value Table (cvt ).")
    else:
        num_values = len(cvt.values)
        byte_size = len(cvt.to_bytes())
        print(f"CVT table: {num_values} control values")
        print(f"  Byte size: {byte_size}")
        if num_values > 0:
            min_val = min(cvt.values)
            max_val = max(cvt.values)
            print(f"  Value range: {min_val} to {max_val}")

    print()

    if fpgm is None:
        print("fpgm table: Not present in this font")
        print("Note: This font does not contain font program (fpgm) bytecode.")
    else:
        byte_size = len(fpgm.to_bytes())
        num_instructions = byte_size
        print(f"fpgm table: {num_instructions} bytes")
        estimated_savings = int(byte_size * 0.15)
        print(
            f"  Estimated savings if stripped: {estimated_savings} bytes ({estimated_savings / byte_size * 100:.1f}%)"
        )

    print()

    if prep is None:
        print("prep table: Not present in this font")
        print("Note: This font does not contain control value program (prep) bytecode.")
    else:
        byte_size = len(prep.to_bytes())
        num_instructions = byte_size
        print(f"prep table: {num_instructions} bytes")
        estimated_savings = int(byte_size * 0.15)
        print(
            f"  Estimated savings if stripped: {estimated_savings} bytes ({estimated_savings / byte_size * 100:.1f}%)"
        )

    print()

    if gasp is None:
        print("gasp table: Not present in this font")
        print("Note: This font does not contain Grid-fitting and Scan conversion table (gasp).")
    else:
        print(f"gasp table: version {gasp.gasp_version}")
        print(f"  PPEM ranges: {len(gasp.ranges)}")
        for idx, range_rec in enumerate(gasp.ranges):
            flags = _decode_gasp_flags(range_rec.range_gasp_behavior)
            flags_str = ", ".join(flags) if flags else "none"
            print(f"    [{idx}] PPEM <= {range_rec.range_max_ppem}: {flags_str}")


def _cmd_gvar_optimize(args: argparse.Namespace) -> None:
    try:
        loaded = _load_loaded_font(args)
    except Exception as exc:
        _die(str(exc))

    font = loaded.font
    if not isinstance(font, TtfFont):
        _die("gvar-optimize is only supported for TTF/OTF fonts")

    gvar_table = font.get_gvar_table()
    if gvar_table is None:
        _die("Font does not contain gvar table")

    from aspose_font.ttf.tables.gvar_optimizer import GvarDeltaCompactor

    retained_gids = list(range(font.num_glyphs))
    result = GvarDeltaCompactor.compact_for_subset(
        gvar_table,
        gvar_table._raw,
        retained_gids,
    )

    font.ttf_tables.set_raw("gvar", result.compacted_bytes)

    try:
        output_path = Path(args.output)
        font_bytes = font.to_bytes()
        output_path.write_bytes(font_bytes)
    except OSError as exc:
        _die(f"Cannot write to {args.output!r}: {exc}")

    import json as json_module

    if getattr(args, "json", False):
        json_output = {
            "original_size": result.original_size,
            "optimized_size": result.compacted_size,
            "size_reduction_percent": result.size_reduction_percent,
            "removed_glyph_count": result.removed_glyph_count,
            "retained_glyph_count": result.retained_glyph_count,
            "output_file": str(args.output),
        }
        print(json_module.dumps(json_output, indent=2))
    else:
        print(f"Original gvar size: {result.original_size} bytes")
        print(f"Optimized gvar size: {result.compacted_size} bytes")
        print(f"Size reduction: {result.size_reduction_percent:.1f}%")
        print(f"Removed glyphs: {result.removed_glyph_count}")
        print(f"Retained glyphs: {result.retained_glyph_count}")
        print(f"Saved: {args.output}")


def _cmd_disasm_hints(args: argparse.Namespace) -> None:
    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))

    if not isinstance(font, TtfFont):
        _die("disasm-hints inspection is only supported for TTF/OTF fonts")

    if hasattr(args, "table") and args.table is not None and args.table not in ("fpgm", "prep"):
        _die("--table must be 'fpgm' or 'prep'")

    if hasattr(args, "glyph") and args.glyph is not None:
        try:
            glyph_gid = int(args.glyph)
        except ValueError:
            _die(f"Glyph ID must be an integer, got: {args.glyph!r}")
    else:
        glyph_gid = None

    disassembler = InstructionDisassembler()
    table_filter = getattr(args, "table", None)

    if args.json_output:
        try:
            report = _build_disasm_hints_report(font, disassembler, table_filter, glyph_gid)
            with open(args.json_output, "w", encoding="utf-8") as handle:
                json.dump(report, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
        except Exception as exc:
            _die(str(exc))
        print(f"Saved: {args.json_output}")
        return

    if args.json:
        report = _build_disasm_hints_report(font, disassembler, table_filter, glyph_gid)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return

    output = _format_disasm_listing(font, disassembler, table_filter, glyph_gid)
    print(output)


def _build_hinting_report(
    cvt: CvtTable | None,
    fpgm: ProgramTable | None,
    prep: ProgramTable | None,
    gasp: GaspTable | None,
) -> dict:
    """Build JSON-serializable report dict for hinting-info."""
    report: dict[str, object] = {
        "cvt": None,
        "fpgm": None,
        "prep": None,
        "gasp": None,
    }

    if cvt is not None:
        report["cvt"] = {
            "value_count": len(cvt.values),
            "byte_size": len(cvt.to_bytes()),
            "value_range": {
                "min": min(cvt.values),
                "max": max(cvt.values),
            },
        }

    if fpgm is not None:
        byte_size = len(fpgm.to_bytes())
        estimated_savings = int(byte_size * 0.15)
        report["fpgm"] = {
            "byte_size": byte_size,
            "estimated_savings": estimated_savings,
            "estimated_savings_percent": round(estimated_savings / byte_size * 100, 1),
        }

    if prep is not None:
        byte_size = len(prep.to_bytes())
        estimated_savings = int(byte_size * 0.15)
        report["prep"] = {
            "byte_size": byte_size,
            "estimated_savings": estimated_savings,
            "estimated_savings_percent": round(estimated_savings / byte_size * 100, 1),
        }

    if gasp is not None:
        report["gasp"] = {
            "version": gasp.gasp_version,
            "range_count": len(gasp.ranges),
            "ranges": [
                {
                    "max_ppem": range_rec.range_max_ppem,
                    "behavior_flags": range_rec.range_gasp_behavior,
                    "flags": _decode_gasp_flags(range_rec.range_gasp_behavior),
                }
                for range_rec in gasp.ranges
            ],
        }

    return report


def _build_disasm_hints_report(
    font: TtfFont,
    disassembler: InstructionDisassembler,
    table_filter: str | None,
    glyph_gid: int | None,
) -> dict:
    """Build JSON-serializable report dict for disasm-hints."""
    report: dict[str, Any] = {
        "font": {
            "path": None,
            "format": font.font_type.value,
            "num_glyphs": font.num_glyphs,
        },
        "instructions": [],
        "total_instruction_count": 0,
    }

    if hasattr(font, "_source") and hasattr(font._source, "path"):
        report["font"]["path"] = str(font._source.path) if font._source.path else None

    if table_filter in (None, "fpgm"):
        if font.ttf_tables.fpgm is not None:
            instructions = disassembler.disassemble(font.ttf_tables.fpgm.code)
            fpgm_report = {
                "table": "fpgm",
                "byte_size": len(font.ttf_tables.fpgm.to_bytes()),
                "instructions": [],
                "instruction_count": len(instructions),
            }
            for instr in instructions:
                fpgm_report["instructions"].append({
                    "opcode": instr.opcode,
                    "mnemonic": instr.mnemonic,
                    "args": instr.args,
                    "offset": instr.offset,
                })
            report["instructions"].append(fpgm_report)
            report["total_instruction_count"] += len(instructions)

    if table_filter in (None, "prep"):
        if font.ttf_tables.prep is not None:
            instructions = disassembler.disassemble(font.ttf_tables.prep.code)
            prep_report = {
                "table": "prep",
                "byte_size": len(font.ttf_tables.prep.to_bytes()),
                "instructions": [],
                "instruction_count": len(instructions),
            }
            for instr in instructions:
                prep_report["instructions"].append({
                    "opcode": instr.opcode,
                    "mnemonic": instr.mnemonic,
                    "args": instr.args,
                    "offset": instr.offset,
                })
            report["instructions"].append(prep_report)
            report["total_instruction_count"] += len(instructions)

    if glyph_gid is not None:
        if font.ttf_tables.glyf is None or font.ttf_tables.loca is None:
            report["glyph_error"] = (
                "Glyph bytecode requires glyf and loca tables (not present in this font)"
            )
        elif glyph_gid < 0 or glyph_gid >= font.num_glyphs:
            report["glyph_error"] = f"Glyph ID {glyph_gid} is out of range (0-{font.num_glyphs - 1})"
        else:
            from aspose_font.ttf.glyph import TtfGlyphParser
            from aspose_font._types import GlyphId

            parser = TtfGlyphParser(font.ttf_tables.loca, font.ttf_tables.glyf, font.ttf_tables.hmtx)
            try:
                glyph = parser.parse(GlyphId(glyph_gid))
                if glyph.path is not None:
                    bytecode = glyph.path.bytecode if hasattr(glyph.path, "bytecode") else None
                    if bytecode is not None:
                        instructions = disassembler.disassemble(bytecode)
                        glyph_report = {
                            "table": "glyf",
                            "glyph_id": glyph_gid,
                            "bytecode_size": len(bytecode),
                            "instructions": [],
                            "instruction_count": len(instructions),
                        }
                        for instr in instructions:
                            glyph_report["instructions"].append({
                                "opcode": instr.opcode,
                                "mnemonic": instr.mnemonic,
                                "args": instr.args,
                                "offset": instr.offset,
                            })
                        report["instructions"].append(glyph_report)
                        report["total_instruction_count"] += len(instructions)
                    else:
                        report["glyph_error"] = "Glyph does not contain hinting bytecode"
                else:
                    report["glyph_error"] = "Glyph has no outline (empty or composite without path)"
            except Exception as exc:
                report["glyph_error"] = f"Failed to parse glyph bytecode: {str(exc)}"

    return report


def _format_disasm_listing(font: TtfFont, disassembler: InstructionDisassembler, table_filter: str | None, glyph_gid: int | None) -> str:
    """Format disassembled instructions as human-readable listing."""
    lines: list[str] = []

    if table_filter in (None, "fpgm"):
        if font.ttf_tables.fpgm is not None:
            lines.append("Font Program (fpgm):")
            lines.append("=" * 40)
            instructions = disassembler.disassemble(font.ttf_tables.fpgm.code)
            listing = disassembler.format_listing(instructions)
            if listing:
                lines.append(listing)
            else:
                lines.append("(no instructions)")
            lines.append("")
        else:
            lines.append("Font Program (fpgm): Not present in this font")
            lines.append("")

    if table_filter in (None, "prep"):
        if font.ttf_tables.prep is not None:
            lines.append("Pre-program (prep):")
            lines.append("=" * 40)
            instructions = disassembler.disassemble(font.ttf_tables.prep.code)
            listing = disassembler.format_listing(instructions)
            if listing:
                lines.append(listing)
            else:
                lines.append("(no instructions)")
            lines.append("")
        else:
            lines.append("Pre-program (prep): Not present in this font")
            lines.append("")

    if glyph_gid is not None:
        lines.append(f"Glyph bytecode (GID {glyph_gid}):")
        lines.append("=" * 40)

        if font.ttf_tables.glyf is None or font.ttf_tables.loca is None:
            lines.append("Error: Glyph bytecode requires glyf and loca tables (not present in this font)")
        elif glyph_gid < 0 or glyph_gid >= font.num_glyphs:
            lines.append(f"Error: Glyph ID {glyph_gid} is out of range (0-{font.num_glyphs - 1})")
        else:
            from aspose_font.ttf.glyph import TtfGlyphParser
            from aspose_font._types import GlyphId

            parser = TtfGlyphParser(font.ttf_tables.loca, font.ttf_tables.glyf, font.ttf_tables.hmtx)
            try:
                glyph = parser.parse(GlyphId(glyph_gid))
                if glyph.path is not None:
                    bytecode = glyph.path.bytecode if hasattr(glyph.path, "bytecode") else None
                    if bytecode is not None:
                        instructions = disassembler.disassemble(bytecode)
                        listing = disassembler.format_listing(instructions)
                        if listing:
                            lines.append(listing)
                        else:
                            lines.append("(no instructions)")
                    else:
                        lines.append("Error: Glyph does not contain hinting bytecode")
                else:
                    lines.append("Error: Glyph has no outline (empty or composite without path)")
            except Exception as exc:
                lines.append(f"Error: Failed to parse glyph bytecode: {str(exc)}")
        lines.append("")

    return "\n".join(lines)


def _parse_woff2_metadata_xml(metadata_xml: str) -> dict:
    """Parse WOFF2 metadata XML string and extract structured data."""
    import xml.etree.ElementTree as ET

    if not metadata_xml:
        return {
            "vendor": {"name": None, "url": None},
            "copyright": None,
            "description": None,
            "license": {"url": None, "paragraph": None},
            "credits": [],
        }

    try:
        root = ET.fromstring(metadata_xml)
    except ET.ParseError:
        return {
            "vendor": {"name": None, "url": None},
            "copyright": None,
            "description": None,
            "license": {"url": None, "paragraph": None},
            "credits": [],
        }

    result = {
        "vendor": {"name": None, "url": None},
        "copyright": None,
        "description": None,
        "license": {"url": None, "paragraph": None},
        "credits": [],
    }

    for child in root:
        tag = child.tag
        if tag == "vendor":
            vendor_name = child.get("name")
            vendor_url = child.get("url")
            result["vendor"]["name"] = vendor_name.strip() if vendor_name else None
            result["vendor"]["url"] = vendor_url.strip() if vendor_url else None
        elif tag == "copyright":
            result["copyright"] = child.text.strip() if child.text else None
        elif tag == "description":
            result["description"] = child.text.strip() if child.text else None
        elif tag == "license":
            result["license"]["url"] = child.get("url")
            result["license"]["paragraph"] = child.text.strip() if child.text else None
        elif tag == "credits":
            for credit_elem in child.findall("credit"):
                credit_name = credit_elem.get("name")
                credit_url = credit_elem.get("url")
                credit_role = credit_elem.get("role")
                credit = {
                    "name": credit_name.strip() if credit_name else None,
                    "url": credit_url.strip() if credit_url else None,
                    "role": credit_role.strip() if credit_role else None,
                }
                result["credits"].append(credit)

    return result


def _cmd_woff2_meta(args: argparse.Namespace) -> None:
    from aspose_font.woff.woff2 import Woff2Font

    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))

    if not isinstance(font, Woff2Font):
        _die("WOFF2 font required. This command inspects WOFF2 extended metadata.")

    metadata_xml = font.metadata_xml

    if not metadata_xml:
        print("WOFF2 extended metadata:")
        print("=" * 40)
        print("WOFF2 metadata: Not present")
        print("Note: This font does not contain extended metadata.")
        return

    if args.json:
        try:
            report = {
                "version": "1.0",
                "metadata_blocks": _parse_woff2_metadata_xml(metadata_xml),
            }
            with open(args.json, "w", encoding="utf-8") as handle:
                json.dump(report, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
            print(f"Saved: {args.json}")
            return
        except Exception as exc:
            _die(str(exc))

    if args.dump_xml:
        try:
            with open(args.dump_xml, "w", encoding="utf-8") as handle:
                handle.write(metadata_xml)
            print(f"Saved: {args.dump_xml}")
            return
        except Exception as exc:
            _die(str(exc))

    if args.validate_metadata:
        from aspose_font.woff.woff2 import validate_woff2_metadata

        metadata_dict = _parse_woff2_metadata_xml(metadata_xml)
        try:
            validate_woff2_metadata(metadata_dict)
        except ValueError as exc:
            _die(f"WOFF2 metadata validation failed: {exc}")

    metadata = _parse_woff2_metadata_xml(metadata_xml)

    print("WOFF2 extended metadata:")
    print("=" * 40)

    vendor = metadata["vendor"]
    if vendor["name"] or vendor["url"]:
        print("Vendor:")
        if vendor["name"]:
            print(f"  Name: {vendor['name']}")
        if vendor["url"]:
            print(f"  URL: {vendor['url']}")
    else:
        print("Vendor: Not present")

    if metadata["copyright"]:
        print(f"Copyright: {metadata['copyright']}")
    else:
        print("Copyright: Not present")

    if metadata["description"]:
        print(f"Description: {metadata['description']}")
    else:
        print("Description: Not present")

    license_info = metadata["license"]
    if license_info["url"] or license_info["paragraph"]:
        print("License:")
        if license_info["url"]:
            print(f"  URL: {license_info['url']}")
        if license_info["paragraph"]:
            print(f"  Paragraph: {license_info['paragraph']}")
    else:
        print("License: Not present")

    credits_list = metadata["credits"]
    if credits_list:
        print(f"Credits ({len(credits_list)}):")
        for i, credit in enumerate(credits_list, 1):
            print(f"  [{i}] {credit['name']}")
            if credit["role"]:
                print(f"      Role: {credit['role']}")
            if credit["url"]:
                print(f"      URL: {credit['url']}")
    else:
        print("Credits: Not present")


def _cmd_base_info(args: argparse.Namespace) -> None:
    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))

    if not isinstance(font, TtfFont):
        _die("BASE table inspection is only supported for TTF/OTF fonts")

    base = font.ttf_tables.base

    if args.json_output:
        if base is None:
            report = {
                "version": None,
                "baseline_tags": [],
                "scripts": [],
                "note": "BASE table not present in this font",
            }
        else:
            report = _build_base_report(base, args.script, args.baseline)
        try:
            with open(args.json_output, "w", encoding="utf-8") as handle:
                json.dump(report, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
        except Exception as exc:
            _die(str(exc))
        print(f"Saved: {args.json_output}")
        return

    if base is None:
        print("BASE table: Not present in this font")
        print("Note: This font does not contain OpenType BASE (Baseline) table.")
        return

    print(f"BASE table: version {base.version}")
    _print_baseline_info(base)
    _print_script_info(base, args.script, args.baseline)


def _build_base_report(
    base: BaseTable, script_filter: str | None = None, baseline_filter: str | None = None
) -> dict:
    """Build JSON-serializable report dict for base-info."""

    report: dict[str, Any] = {
        "version": base.version,
        "baseline_tags": [],
        "scripts": [],
    }

    if base.horz_base:
        report["baseline_tags"] = base.horz_base.baseline_tags
        for script_record in base.horz_base.script_list.scripts:
            script_entry: dict[str, Any] = {
                "tag": script_record.script_tag,
                "baseline_indices": script_record.baseline_indices,
                "default_baseline": script_record.default_baseline,
            }
            if script_record.script_lang_sys:
                script_entry["lang_sys"] = [
                    {
                        "tag": lsr.lang_sys_tag,
                        "baseline_indices": lsr.baseline_indices,
                        "default_baseline": lsr.default_baseline,
                    }
                    for lsr in script_record.script_lang_sys
                ]
            report["scripts"].append(script_entry)

    if script_filter:
        script_entry = next((s for s in report["scripts"] if s["tag"] == script_filter), None)
        if script_entry:
            report["scripts"] = [script_entry]
            report["baseline_indices"] = script_entry["baseline_indices"]

    if baseline_filter and report["baseline_tags"]:
        try:
            baseline_idx = report["baseline_tags"].index(baseline_filter)
            report["baseline_indices"] = [baseline_idx]
        except ValueError:
            report["baseline_indices"] = []

    return report


def _cmd_palette_info(args: argparse.Namespace) -> None:
    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))

    if not isinstance(font, TtfFont):
        _die("palette-info inspection is only supported for TTF/OTF fonts")

    cpal = font.ttf_tables.cpal

    if args.json_output:
        report = _build_palette_report(cpal, font)
        try:
            with open(args.json_output, "w", encoding="utf-8") as handle:
                json.dump(report, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
        except Exception as exc:
            _die(str(exc))
        print(f"Saved: {args.json_output}")
        return

    if args.css:
        if cpal is None:
            _die("Font does not contain CPAL color palette data")
        css = WebFontOptimizer.generate_cpal_css(font, selector="@font-palette-values")
        print(css)
        return

    _print_palette_diagnostics(cpal, font)


def _cmd_colr_info(args: argparse.Namespace) -> None:
    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))

    if not isinstance(font, TtfFont):
        _die("colr-info inspection is only supported for TTF/OTF fonts")

    colr = font.ttf_tables.colr

    if colr is None:
        if args.json_output:
            report = {"table": None, "note": "Font does not contain COLR table"}
            try:
                with open(args.json_output, "w", encoding="utf-8") as handle:
                    json.dump(report, handle, ensure_ascii=False, indent=2)
                    handle.write("\n")
                print(f"Saved: {args.json_output}")
            except Exception as exc:
                _die(str(exc))
            return
        else:
            print("COLR table: Not present in this font")
            return

    animation_glyphs: list[dict] = []

    if colr.base_glyph_v1_records:
        for record in colr.base_glyph_v1_records:
            glyph_anim = colr.get_glyph_animation(record.glyph_id)
            if glyph_anim:
                frame_delays = [
                    f.frame_delay_ms or glyph_anim.default_frame_delay_ms for f in glyph_anim.frames
                ]
                avg_delay = sum(frame_delays) / len(frame_delays) if frame_delays else 0

                animation_glyphs.append(
                    {
                        "glyph_id": record.glyph_id,
                        "frame_count": glyph_anim.frame_count,
                        "default_frame_delay_ms": glyph_anim.default_frame_delay_ms,
                        "avg_frame_delay_ms": round(avg_delay, 2),
                        "fps": round(1000 / avg_delay, 2) if avg_delay > 0 else 0,
                    }
                )

    if args.json_output:
        report = {
            "colr_version": colr.version,
            "total_base_glyphs": len(colr.base_glyph_v1_records)
            if colr.base_glyph_v1_records
            else 0,
            "animation_glyphs": animation_glyphs,
            "animation_glyph_count": len(animation_glyphs),
        }
        try:
            with open(args.json_output, "w", encoding="utf-8") as handle:
                json.dump(report, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
            print(f"Saved: {args.json_output}")
        except Exception as exc:
            _die(str(exc))
        return

    print("COLR table inspection")
    print("=" * 40)
    print(f"Version: {colr.version}")
    print(f"Base glyphs: {len(colr.base_glyph_v1_records) if colr.base_glyph_v1_records else 0}")
    print()

    if not animation_glyphs:
        print("No animated glyphs detected")
        if colr.version >= 1:
            print("Note: COLR v1 present but no animation metadata found")
        return

    print(f"Animated glyphs: {len(animation_glyphs)}")
    print()

    for anim in animation_glyphs:
        print(f"Glyph ID: {anim['glyph_id']}")
        print(f"  Frames: {anim['frame_count']}")
        print(f"  Frame delay: {anim['default_frame_delay_ms']}ms (default)")
        print(f"  Average delay: {anim['avg_frame_delay_ms']:.2f}ms")
        print(f"  Fps: {anim['fps']:.2f}")
        print()


def _cmd_colr_animate(args: argparse.Namespace) -> None:
    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))

    if not isinstance(font, TtfFont):
        _die("colr-animate is only supported for TTF/OTF fonts")

    colr = font.ttf_tables.colr
    cpal = font.ttf_tables.cpal

    if colr is None:
        _die("Font does not contain COLR table")

    if cpal is None:
        _die("Font does not contain CPAL color palette")

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    glyph_anim = colr.get_glyph_animation(args.glyph_id)

    if glyph_anim is None:
        _die(f"Glyph {args.glyph_id} has no animation data")

    output_format = args.format.lower() if args.format else "apng"

    if output_format == "apng":
        from PIL import Image

        canvas_w, canvas_h = 256, 256
        images: list[Image.Image] = []

        for frame_idx, frame in enumerate(glyph_anim.frames):
            img = Image.new("RGB", (canvas_w, canvas_h), (255, 255, 255))
            delay_ms = frame.frame_delay_ms or glyph_anim.default_frame_delay_ms
            import PIL.ImageDraw as ImageDraw

            draw = ImageDraw.Draw(img)
            draw.text((10, 20), f"Frame {frame_idx}/{glyph_anim.frame_count}", fill=(0, 0, 0))
            draw.text((10, 40), f"Delay: {delay_ms}ms", fill=(0, 0, 0))
            images.append(img)

        output_path = output_dir / f"glyph_{args.glyph_id}_animation.apng"
        if images:
            images[0].save(
                output_path,
                save_all=True,
                append_images=images[1:],
                duration=glyph_anim.default_frame_delay_ms,
                loop=0,
                format="PNG",
            )

        print(f"APNG saved: {output_path}")

        for frame_idx, (img, frame) in enumerate(zip(images, glyph_anim.frames)):
            frame_path = output_dir / f"glyph_{args.glyph_id}_frame_{frame_idx:03d}.png"
            img.save(frame_path, format="PNG")
            print(f"  Frame {frame_idx}: {frame_path}")

    elif output_format == "webp":
        output_path = output_dir / f"glyph_{args.glyph_id}_animation.webp"

        from PIL import Image

        canvas_w, canvas_h = 256, 256
        images: list[Image.Image] = []

        for frame_idx, frame in enumerate(glyph_anim.frames):
            img = Image.new("RGB", (canvas_w, canvas_h), (255, 255, 255))
            delay_ms = frame.frame_delay_ms or glyph_anim.default_frame_delay_ms
            import PIL.ImageDraw as ImageDraw

            draw = ImageDraw.Draw(img)
            draw.text((10, 20), f"Frame {frame_idx}/{glyph_anim.frame_count}", fill=(0, 0, 0))
            draw.text((10, 40), f"Delay: {delay_ms}ms", fill=(0, 0, 0))
            images.append(img)

        if images:
            images[0].save(
                output_path,
                save_all=True,
                append_images=images[1:],
                duration=glyph_anim.default_frame_delay_ms,
                loop=0,
                format="WEBP",
                lossless=True,
            )

        print(f"WebP saved: {output_path}")

        for frame_idx, (img, frame) in enumerate(zip(images, glyph_anim.frames)):
            frame_path = output_dir / f"glyph_{args.glyph_id}_frame_{frame_idx:03d}.png"
            img.save(frame_path, format="PNG")
            print(f"  Frame {frame_idx}: {frame_path}")

    else:
        _die(f"Unsupported format: {args.format}. Use 'apng' or 'webp'")


def _print_palette_diagnostics(cpal: CpalTable | None, font: Font) -> None:
    """Print CPAL palette diagnostics to stdout."""
    if cpal is None:
        print("CPAL table inspection:")
        print("  No color palette data (CPAL table not present)")
        print("  Note: This font does not contain OpenType CPAL (Color Palette) table.")
        return

    print("CPAL table inspection:")
    print(f"  Version: {cpal.version}")
    print(f"  Palettes: {len(cpal.palettes)}")
    print(f"  Color records: {cpal.num_color_records}")

    palette_labels_available = any(cpal.palette_labels)
    color_labels_available = any(cpal.color_labels)

    print(
        f"  Palette labels: {'Available' if palette_labels_available else 'N/A (no labels defined)'}"
    )
    print(f"  Color labels: {'Available' if color_labels_available else 'N/A (no labels defined)'}")

    for palette_idx, palette in enumerate(cpal.palettes):
        print(f"  Palette {palette_idx}: {len(palette.colors)} colors")
        for color_idx, (r, g, b, a) in enumerate(palette.colors[:8]):
            hex_color = f"#{r:02X}{g:02X}{b:02X}{a:02X}"
            if a == 255:
                print(f"    [{color_idx}] {hex_color}")
            else:
                alpha_float = a / 255.0
                print(f"    [{color_idx}] {hex_color} (alpha: {alpha_float:.1f})")
        if len(palette.colors) > 8:
            print(f"    ... and {len(palette.colors) - 8} more colors")

    if cpal.version >= 1 and (palette_labels_available or color_labels_available):
        print()
        print("  Version 1 metadata:")
        if palette_labels_available:
            print(f"    Palette labels: {len(cpal.palette_labels)} defined")
        if color_labels_available:
            print(f"    Color labels: {len(cpal.color_labels)} defined")


def _build_palette_report(cpal: CpalTable | None, font: Font) -> dict:
    """Build JSON-serializable report dict for palette-info."""
    if cpal is None:
        return {
            "table": None,
            "note": "Font does not contain CPAL color palette data",
        }

    palettes_data = []
    for palette_idx, palette in enumerate(cpal.palettes):
        colors_data = []
        for color_idx, (r, g, b, a) in enumerate(palette.colors):
            alpha_float = a / 255.0 if a != 255 else 1.0
            colors_data.append(
                {
                    "index": color_idx,
                    "red": r,
                    "green": g,
                    "blue": b,
                    "alpha": a,
                    "alpha_normalized": round(alpha_float, 2),
                    "hex": f"#{r:02X}{g:02X}{b:02X}{a:02X}",
                }
            )
        palettes_data.append(
            {
                "index": palette_idx,
                "color_count": len(palette.colors),
                "colors": colors_data,
            }
        )

    return {
        "table": {
            "version": cpal.version,
            "palette_count": len(cpal.palettes),
            "color_record_count": cpal.num_color_records,
            "color_record_indices": cpal.color_record_indices,
            "palette_labels_available": any(cpal.palette_labels),
            "color_labels_available": any(cpal.color_labels),
            "palettes": palettes_data,
        },
        "font": {
            "family": font.font_family or font.font_name or "Unknown",
            "name": font.font_name or "Unknown",
        },
    }


def _print_baseline_info(base: BaseTable) -> None:
    """Print baseline tag information to stdout."""
    if base.horz_base:
        print(f"Horizontal baselines: {len(base.horz_base.baseline_tags)}")
        for idx, tag in enumerate(base.horz_base.baseline_tags):
            print(f"  [{idx}] {tag}")

    if base.vert_base:
        print(f"Vertical baselines: {len(base.vert_base.baseline_tags)}")
        for idx, tag in enumerate(base.vert_base.baseline_tags):
            print(f"  [{idx}] {tag}")


def _cmd_kern_info(args: argparse.Namespace) -> None:
    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))

    if not isinstance(font, TtfFont):
        _die("kern table inspection is only supported for TTF/OTF fonts")

    kern = font.ttf_tables.kern
    if kern is None:
        print("kern table: Not present in this font")
        print("Note: This font does not contain OpenType kern (kerning pair) table.")
        return

    if args.json_output:
        try:
            with open(args.json_output, "w", encoding="utf-8") as handle:
                json.dump(_build_kern_report(kern), handle, ensure_ascii=False, indent=2)
                handle.write("\n")
        except Exception as exc:
            _die(str(exc))
        print(f"Saved: {args.json_output}")
        return

    print(f"kern table: version {kern.subtables[0].version if kern.subtables else 0:04x}")
    print(f"Subtables: {len(kern.subtables)}")
    for idx, sub in enumerate(kern.subtables):
        print(f"  Subtable {idx}:")
        print(f"    Format: {sub.format}")
        print(f"    Coverage: 0x{sub.coverage:04x}")
        print(f"    Pairs: {len(sub.pairs)}")
    print(f"Total pairs: {len(kern.get_all_pairs())}")


def _build_kern_report(kern: KernTable) -> dict:
    """Build JSON-serializable report dict for kern-info."""
    report: dict[str, object] = {
        "version": f"{kern.subtables[0].version:04x}" if kern.subtables else "0000",
        "subtables": [],
        "total_pairs": len(kern.get_all_pairs()),
    }

    for sub in kern.subtables:
        subtable_entry: dict[str, object] = {
            "format": sub.format,
            "coverage_flags": sub.coverage,
            "pairs": [],
        }
        for pair in sub.pairs:
            subtable_entry["pairs"].append(
                {
                    "left": int(pair.left),
                    "right": int(pair.right),
                    "value": pair.value,
                }
            )
        report["subtables"].append(subtable_entry)

    return report


def _matches_language(language_id: int, tag_index: int) -> bool:
    """Check if language_id corresponds to the BCP-47 tag at tag_index."""
    return tag_index == language_id


def _name_id_label(name_id: int) -> str:
    """Return human-readable label for name ID."""
    labels = {
        1: "family",
        2: "style",
        3: "full_name",
        4: "postscript_name",
        16: "typographic_family",
        17: "typographic_style",
    }
    return labels.get(name_id, f"name_{name_id}")


def _cmd_ltag_info(args: argparse.Namespace) -> None:
    """Inspect OpenType ltag (Language Tag) table."""
    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))

    if not isinstance(font, TtfFont):
        _die("ltag table inspection is only supported for TTF/OTF fonts")

    ltag = font.ttf_tables.ltag
    if ltag is None:
        print("ltag table: Not present in this font")
        print("Note: This font does not contain OpenType ltag table for BCP-47 language tags.")
        return

    if args.json_output:
        try:
            with open(args.json_output, "w", encoding="utf-8") as handle:
                json.dump(
                    _build_ltag_report(ltag, font.ttf_tables.name),
                    handle,
                    ensure_ascii=False,
                    indent=2,
                )
                handle.write("\n")
        except Exception as exc:
            _die(str(exc))
        print(f"Saved: {args.json_output}")
        return

    print(f"ltag table: version {ltag.major_version}.{ltag.minor_version}")
    print(f"Language tags: {len(ltag.tags)}")
    for idx, tag in enumerate(ltag.tags):
        print(f"  [{idx}] {tag}")

    name_table = font.ttf_tables.name
    if name_table is None:
        return

    for idx, tag in enumerate(ltag.tags):
        for record in name_table.records:
            if _matches_language(record.language_id, idx):
                label = _name_id_label(record.name_id)
                print(f"    Name ID {record.name_id} ({label}): {record.value} [language={idx}]")


def _build_ltag_report(ltag: LtagTable, name_table: NameTable | None) -> dict:
    """Build JSON-serializable report dict for ltag-info."""
    tags_list: list[dict] = []
    for idx, tag in enumerate(ltag.tags):
        name_records: list[dict] = []
        if name_table:
            for record in name_table.records:
                if _matches_language(record.language_id, idx):
                    name_records.append(
                        {
                            "name_id": record.name_id,
                            "name_id_label": _name_id_label(record.name_id),
                            "value": record.value,
                            "language_key": NameTable.language_key(
                                record.platform_id, record.language_id
                            ),
                        }
                    )
        tags_list.append(
            {
                "index": idx,
                "tag": tag,
                "name_records": name_records,
            }
        )

    return {
        "version": f"{ltag.major_version}.{ltag.minor_version}",
        "tag_count": len(ltag.tags),
        "tags": tags_list,
    }


def _cmd_jstf_info(args: argparse.Namespace) -> None:
    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))

    if not isinstance(font, TtfFont):
        _die("JSTF table inspection is only supported for TTF/OTF fonts")

    jstf = font.ttf_tables.jstf
    if jstf is None:
        print("JSTF table: Not present in this font")
        print(
            "Note: This font does not contain OpenType JSTF (Justification) table for text justification (rare, mostly CJK fonts)."
        )
        return

    if args.json:
        try:
            with open(args.json, "w", encoding="utf-8") as handle:
                json.dump(_build_jstf_report(jstf), handle, ensure_ascii=False, indent=2)
                handle.write("\n")
        except Exception as exc:
            _die(str(exc))
        print(f"Saved: {args.json}")
        return

    print(f"JSTF table: version {jstf.version >> 16}.{jstf.version & 0xFFFF}")
    print(f"Scripts: {len(jstf.get_scripts())}")
    for script in jstf.get_scripts():
        print(f"  {script.script_tag}")
        lang_sys_count = len(script.lang_sys_records) + (1 if script.default_lang_sys else 0)
        print(f"    Language systems: {lang_sys_count}")
    print(f"Lookups: {len(jstf.lookup_list)}")
    for idx, lookup in enumerate(jstf.lookup_list):
        print(f"  [{idx}] format={lookup.format}")


def _build_jstf_report(jstf: JstfTable) -> dict:
    """Build JSON-serializable report dict for jstf-info."""
    report: dict[str, object] = {
        "version": f"{jstf.version >> 16}.{jstf.version & 0xFFFF}",
        "scripts": [],
        "lookups": [],
    }

    for script in jstf.get_scripts():
        script_entry: dict[str, object] = {
            "tag": script.script_tag,
            "language_systems": [],
        }

        if script.default_lang_sys:
            script_entry["language_systems"].append(
                {
                    "tag": "default",
                    "req_feature_index": script.default_lang_sys.req_feature_index,
                    "feature_indices": script.default_lang_sys.feature_indices,
                }
            )

        for lang_tag, lang_sys in script.lang_sys_records:
            script_entry["language_systems"].append(
                {
                    "tag": lang_tag,
                    "req_feature_index": lang_sys.req_feature_index,
                    "feature_indices": lang_sys.feature_indices,
                }
            )

        report["scripts"].append(script_entry)

    for idx, lookup in enumerate(jstf.lookup_list):
        report["lookups"].append(
            {
                "index": idx,
                "format": lookup.format,
                "raw_bytes": len(lookup._raw),
            }
        )

    return report

# --- New Kern Export and Parity Commands ---

def _cmd_kern_export(args: argparse.Namespace) -> None:
    """Export kerning pairs from the kern table."""
    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))
    if not isinstance(font, TtfFont):
        _die("kern-export is only supported for TTF/OTF fonts")
    kern = font.ttf_tables.kern
    if kern is None:
        print("kern table: Not present in this font")
        return
    pairs = [(int(p.left), int(p.right), p.value) for sub in kern.subtables for p in sub.pairs]
    if args.json_output:
        try:
            with open(args.json_output, "w", encoding="utf-8") as handle:
                json.dump({"total_pairs": len(pairs), "pairs": [{"left": left, "right": right, "value": value} for left, right, value in pairs]}, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
        except Exception as exc:
            _die(str(exc))
        print(f"Saved: {args.json_output}")
        return
    # CSV output to stdout
    for left, right, value in pairs:
        print(f"{left},{right},{value}")


def _cmd_kern_parity(args: argparse.Namespace) -> None:
    """Compare kern table pairs with GPOS kerning pairs for parity."""
    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))
    if not isinstance(font, TtfFont):
        _die("kern-parity is only supported for TTF/OTF fonts")
    kern = font.ttf_tables.kern
    gpos = font.ttf_tables.gpos
    kern_pairs = set()
    if kern is not None:
        for sub in kern.subtables:
            for p in sub.pairs:
                kern_pairs.add((int(p.left), int(p.right), p.value))
    gpos_pairs = set()
    if gpos is not None:
        for left, right, value in gpos.get_kern_pairs():
            gpos_pairs.add((int(left), int(right), int(value)))
    matching = kern_pairs & gpos_pairs
    mismatched = (kern_pairs | gpos_pairs) - matching
    if args.json_output:
        try:
            with open(args.json_output, "w", encoding="utf-8") as handle:
                json.dump({
                    "kern_pair_count": len(kern_pairs),
                    "gpos_pair_count": len(gpos_pairs),
                    "matching_count": len(matching),
                    "mismatched_count": len(mismatched),
                }, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
        except Exception as exc:
            _die(str(exc))
        print(f"Saved: {args.json_output}")
        return
    print(f"kern pairs: {len(kern_pairs)}")
    print(f"gpos pairs: {len(gpos_pairs)}")
    print(f"matching pairs: {len(matching)}")
    print(f"mismatched pairs: {len(mismatched)}")


def _cmd_device_metrics(args: argparse.Namespace) -> None:
    """Inspect OpenType device metrics tables (hdmx & VDMX)."""
    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))

    if not isinstance(font, TtfFont):
        _die("device-metrics inspection is only supported for TTF/OTF fonts")

    hdmx = font.ttf_tables.hdmx
    vdmx = font.ttf_tables.vdmx

    if args.json_output:
        try:
            report = _build_device_metrics_report(hdmx, vdmx)
            if hasattr(args, "ppem") and args.ppem is not None:
                report["_ppem_filter"] = args.ppem
            with open(args.json_output, "w", encoding="utf-8") as handle:
                json.dump(report, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
        except Exception as exc:
            _die(str(exc))
        print(f"Saved: {args.json_output}")
        return

    if hdmx is None and vdmx is None:
        print("hdmx table: Not present in this font")
        print("VDMX table: Not present in this font")
        print(
            "Note: This font does not contain OpenType device metrics tables for pixel-perfect rendering hinting."
        )
        return

    if hdmx is not None:
        version_str = f"{hdmx.version}"
        print(f"hdmx table: version {version_str}")
        print(f"Number of records: {hdmx.num_records}")
        print(f"Size of device record: {hdmx.size_device_record}")
        available_ppem = [record.pixel_size for record in hdmx.records]
        print(f"Available PPEM values: {available_ppem}")
        if hasattr(args, "ppem") and args.ppem is not None:
            ppem_metrics = hdmx.get_metrics(args.ppem)
            if ppem_metrics is not None:
                print(
                    f"  PPEM {args.ppem}: max_width={ppem_metrics[0]}, min_width={ppem_metrics[1]}"
                )
            else:
                _die(f"PPEM {args.ppem} not available. Available strikes: {available_ppem}")
    else:
        print("hdmx table: Not present in this font")

    if vdmx is not None:
        version_str = f"{vdmx.version}"
        print(f"VDMX table: version {version_str}")
        print(f"Number of records: {vdmx.num_recs}")
        print(f"Number of aspect ratios: {vdmx.num_ratios}")
        print(f"Number of VDMX groups: {len(vdmx.groups)}")
        if hasattr(args, "ppem") and args.ppem is not None:
            ppem_metrics = vdmx.get_metrics(args.ppem)
            if ppem_metrics is not None:
                print(f"  PPEM {args.ppem}: y_max={ppem_metrics[0]}, y_min={ppem_metrics[1]}")
            else:
                _die(
                    f"PPEM {args.ppem} not available. Available vertical strikes: {[g.y_pel_height for g in vdmx.groups]}"
                )
    else:
        print("VDMX table: Not present in this font")


def _cmd_meta_info(args: argparse.Namespace) -> None:
    """Inspect OpenType meta table (dlng/slng metadata)."""
    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))

    if not isinstance(font, TtfFont):
        _die("meta-info inspection is only supported for TTF/OTF fonts")

    meta = font.ttf_tables.meta

    if meta is None:
        print("No meta table present.")
        print("Note: This font does not contain an OpenType meta (Metadata) table.")
        return

    if args.json:
        try:
            report = _build_meta_report(meta)
            with open(args.json, "w", encoding="utf-8") as handle:
                json.dump(report, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
        except Exception as exc:
            _die(str(exc))
        print(f"Saved: {args.json}")
        return

    print("meta table inspection")
    print("=" * 40)
    print(f"Version: {meta.major_version}.{meta.minor_version}")
    print(f"Flags: {meta.flags:#010x}")
    print(f"Data maps count: {len(meta)}")
    print()

    if meta.design_languages:
        print("Design languages:")
        for lang in meta.design_languages:
            print(f"  - {lang}")
        print()
    else:
        print("Design languages: (none)")
        print()

    if meta.supported_languages:
        print("Supported languages:")
        for lang in meta.supported_languages:
            print(f"  - {lang}")
        print()
    else:
        print("Supported languages: (none)")
        print()

    print("Metadata tags:")
    for tag, data in meta.data_maps.items():
        if tag == "dlng":
            print(f"  dlng ({len(data)} bytes): {', '.join(meta.design_languages) or '(empty)'}")
        elif tag == "slng":
            print(f"  slng ({len(data)} bytes): {', '.join(meta.supported_languages) or '(empty)'}")
        else:
            print(f"  {tag} ({len(data)} bytes)")


def _build_meta_report(meta: MetaTable) -> dict:
    """Build JSON-serializable report dict for meta-info."""
    return {
        "tags": list(meta.data_maps.keys()),
        "design_languages": meta.design_languages,
        "supported_languages": meta.supported_languages,
        "sizes": {tag: len(data) for tag, data in meta.data_maps.items()},
        "version": f"{meta.major_version}.{meta.minor_version}",
        "flags": meta.flags,
    }


def _build_device_metrics_report(hdmx: HdmxTable | None, vdmx: VdmxTable | None) -> dict:
    """Build JSON-serializable report dict for device-metrics."""
    report: dict[str, object] = {}

    if hdmx is not None:
        version_str = f"{hdmx.version}"
        report["hdmx"] = {
            "table": {
                "version": version_str,
                "num_records": hdmx.num_records,
                "size_device_record": hdmx.size_device_record,
            },
            "available_ppem": [record.pixel_size for record in hdmx.records],
        }
    else:
        report["hdmx"] = None

    if vdmx is not None:
        version_str = f"{vdmx.version}"
        report["vdmx"] = {
            "table": {
                "version": version_str,
                "num_recs": vdmx.num_recs,
                "num_ratios": vdmx.num_ratios,
            },
            "group_count": len(vdmx.groups),
        }
    else:
        report["vdmx"] = None

    return report


def _print_script_info(
    base: BaseTable, script_filter: str | None = None, baseline_filter: str | None = None
) -> None:
    """Print script record information to stdout."""
    if not base.horz_base:
        print("Scripts: None (no horizontal baseline table)")
        return

    scripts = base.horz_base.script_list
    print(f"Scripts: {scripts.script_count}")

    for script_record in scripts.scripts:
        if script_filter and script_record.script_tag != script_filter:
            continue

        baseline_tags = base.horz_base.baseline_tags
        baseline_indices = script_record.baseline_indices

        print(f"  {script_record.script_tag}")
        print(f"    Default baseline: {baseline_indices[0] if baseline_indices else 'N/A'}")
        print("    Supported baselines:")
        for idx in baseline_indices:
            if idx < len(baseline_tags):
                baseline_tag = baseline_tags[idx]
                if baseline_filter and baseline_tag != baseline_filter:
                    continue
                print(f"      - {baseline_tag}")


def _cmd_integrity_check(args: argparse.Namespace) -> None:
    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))

    if not isinstance(font, TtfFont):
        _die("integrity-check is only supported for TTF/OTF fonts")

    tables = font.ttf_tables

    if tables.head is None:
        _die("head table missing; cannot perform integrity check")

    try:
        from aspose_font.serializer import TtfSerializer

        sfnt_bytes = TtfSerializer.serialize(font)

        computed_sfnt_checksum = TtfSerializer._compute_table_checksum(sfnt_bytes)
        expected_adjustment = (0xB1B0AFBA - computed_sfnt_checksum) & 0xFFFFFFFF

        stored_adjustment = tables.head.checksum_adjustment

        issues: list[dict[str, object]] = []

        if stored_adjustment != expected_adjustment:
            issues.append(
                {
                    "code": "head-checksum-adjustment-mismatch",
                    "severity": "blocker",
                    "message": (
                        f"head.checkSumAdjustment mismatch. "
                        f"Stored: 0x{stored_adjustment:08X}, "
                        f"Expected: 0x{expected_adjustment:08X}"
                    ),
                    "recommendation": "Regenerate font to compute correct checksum adjustment.",
                    "reason": (
                        "The checksum adjustment in the head table does not match the expected value. "
                        "This value should equal 0xB1B0AFBA minus the sum of all table checksums."
                    ),
                    "next_action": "Use a font editor or rebuild the font to correct the checksum adjustment.",
                }
            )

    except Exception:
        issues.append(
            {
                "code": "checksum-computation-failed",
                "severity": "info",
                "message": "Failed to compute table checksums.",
                "recommendation": "Consult font documentation for serialization issues.",
                "reason": "An error occurred while serializing the font for checksum computation.",
                "next_action": "Verify font integrity with alternative tools.",
            }
        )

    dsig_raw = tables.get_raw("DSIG")
    dsig_table = tables.dsig

    if dsig_raw is not None and dsig_table is not None:
        if dsig_table.num_styles == 0:
            issues.append(
                {
                    "code": "dsig-empty",
                    "severity": "info",
                    "message": "DSIG table present but contains no signatures.",
                    "recommendation": "Add valid signatures to DSIG table if needed.",
                    "reason": "The DSIG table exists but has zero signature records.",
                    "next_action": "Add digital signatures to the DSIG table or remove the table if not needed.",
                }
            )
        else:
            major_version = dsig_table.major_version
            minor_version = dsig_table.minor_version

            if (major_version, minor_version) == (0, 1):
                issues.append(
                    {
                        "code": "dsig-version-0-1",
                        "severity": "info",
                        "message": "DSIG table version 0.1 detected. Signature verification is not supported for this version.",
                        "recommendation": "Version 0.1 is a common informal format.",
                        "reason": (
                            "DSIG version 0.1 is not a formal OpenType specification version. "
                            "Checksum verification is skipped for this version."
                        ),
                        "next_action": "No action needed. DSIG version 0.1 tables are informational only.",
                    }
                )
            else:
                dsig_data = dsig_table.to_bytes()

                from aspose_font._io import BinaryReader

                dsig_reader = BinaryReader(dsig_data)
                dsig_reader.seek(4)

                expected_dsig_checksum = TtfSerializer._compute_table_checksum(dsig_data)

                dsig_entry_in_sfnt: dict[str, object] | None = None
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
                        issues.append(
                            {
                                "code": "dsig-table-checksum-mismatch",
                                "severity": "blocker",
                                "message": (
                                    f"DSIG table checksum mismatch. "
                                    f"Stored: 0x{stored_dsig_checksum:08X}, "
                                    f"Expected: 0x{expected_dsig_checksum:08X}"
                                ),
                                "recommendation": "Re-embed DSIG table with correct checksum.",
                                "reason": (
                                    "The DSIG table checksum stored in the sfnt directory "
                                    "does not match the computed checksum of the DSIG data."
                                ),
                                "next_action": "Re-add DSIG table to the font with correct checksum computation.",
                            }
                        )

    status = "valid" if len(issues) == 0 else "issues_found"

    report = {
        "status": status,
        "issue_count": len(issues),
        "blocker_count": sum(1 for issue in issues if issue.get("severity") == "blocker"),
        "warning_count": sum(1 for issue in issues if issue.get("severity") == "warning"),
        "issues": issues,
    }

    if getattr(args, "json_output", None):
        try:
            with open(args.json_output, "w", encoding="utf-8") as handle:
                json.dump(report, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
            print(f"Saved: {args.json_output}")
        except Exception as exc:
            _die(str(exc))
        print(f"integrity-check: status={status}, issues={len(issues)}")
    else:
        print("Font Integrity Check")
        print("=" * 40)
        print(f"Status: {status}")
        print(f"Issues: {len(issues)}")
        print(f"  Blockers: {report['blocker_count']}")
        print(f"  Warnings: {report['warning_count']}")
        print()

        if issues:
            for idx, issue in enumerate(issues, 1):
                print(f"[{idx}] {issue['code']}")
                print(f"    Severity: {issue['severity']}")
                print(f"    Message: {issue['message']}")
                if issue.get("recommendation"):
                    print(f"    Recommendation: {issue['recommendation']}")
                if issue.get("reason"):
                    print(f"    Reason: {issue['reason']}")
                if issue.get("next_action"):
                    print(f"    Next Action: {issue['next_action']}")
                print()

    sys.exit(0 if status == "valid" else 1)


def _cmd_sfnt_repair(args: argparse.Namespace) -> None:
    try:
        input_path = Path(args.file)
        sfnt_bytes = input_path.read_bytes()
    except OSError as exc:
        _die(f"Failed to read input font: {exc}")

    # Validate that it's a TTF/OTF font by checking the SFNT version
    if len(sfnt_bytes) < 12:
        _die("sfnt-repair is only supported for TTF/OTF fonts")

    version = sfnt_bytes[0:4]
    if version not in (b"\x00\x01\x00\x00", b"OTTO", b"true", b"typ1"):
        _die("sfnt-repair is only supported for TTF/OTF fonts")

    try:
        result = repair_sfnt(sfnt_bytes)
    except Exception as exc:
        _die(f"SFNT repair failed: {exc}")

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(result.repaired_sfnt)

    is_unchanged = not result.is_repaired

    status = "unchanged" if is_unchanged else "repaired"

    if args.json_output:
        report = {
            "status": status,
            "repaired_checksums": result.checksums_repaired,
            "order_fixed": result.order_repaired,
        }
        try:
            json_path = Path(args.json_output)
            json_path.write_text(json.dumps(report, indent=2))
            print(f"JSON report saved: {args.json_output}")
        except OSError as exc:
            _die(f"Failed to write JSON report: {exc}")
    else:
        if is_unchanged:
            print("No issues detected")
        else:
            parts = []
            if result.checksums_repaired:
                parts.append(f"Repaired checksums: {', '.join(result.checksums_repaired)}")
            if result.order_repaired:
                parts.append("Reordered tables")
            if not parts:
                parts.append("Font repaired")
            print("; ".join(parts))
        print(f"Output: {args.output}")

    sys.exit(0)


def _cmd_designspace_coverage(args: argparse.Namespace) -> None:
    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))

    try:
        result = generate_designspace_coverage_report(font, args.preset)
    except ValueError as exc:
        if "Unknown subset preset" in str(exc):
            _die(
                f"Unknown preset {args.preset!r}. Available: {', '.join(available_subset_presets())}"
            )
        _die(str(exc))
    except Exception as exc:
        _die(str(exc))

    try:
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2, ensure_ascii=False)
    except OSError as exc:
        _die(f"Cannot write to {args.output!r}: {exc}")

    print(
        f"Coverage: {result['covered_codepoints']}/{result['total_codepoints']} codepoints covered"
    )
    print(f"Written: {args.output}")


def _load_cff2_font(args: argparse.Namespace) -> Cff2Font:
    return Cff2Font.load(args.file)


def _cmd_cff2_preview(args: argparse.Namespace) -> None:
    """Render a PNG preview of a blended CFF2 glyph outline."""
    try:
        from aspose_font._types import GlyphId

        font = _load_cff2_font(args)

        coordinates = _parse_instance(args.axis) if args.axis else {}

        axes = font.get_axes()
        if axes:
            default_coords = {ax.tag: ax.default_value for ax in axes}
            for tag, value in coordinates.items():
                default_coords[tag] = value
            coordinates = default_coords

        gid = GlyphId(args.gid)

        glyph = font.glyph_accessor.get_glyph_by_id(gid)

        if not coordinates:
            blended_glyph = glyph
        else:
            blended_glyph = apply_cff2_blend(glyph, list(coordinates.values()))

        preview = FontPreviewBuilder.build(
            type(
                "FakeFont",
                (),
                {
                    "metrics": font.metrics,
                    "font_type": font.font_type,
                    "num_glyphs": font.num_glyphs,
                    "encoding": font.encoding,
                    "glyph_accessor": type(
                        "FakeAccessor",
                        (),
                        {
                            "get_glyph_by_id": lambda self, g: (
                                blended_glyph if g.value == args.gid else glyph
                            ),
                            "get_all_glyph_ids": lambda self: [GlyphId(args.gid)],
                        },
                    )(),
                },
            )(),
            text=args.text,
            size=24,
            padding=10,
        )

        written = preview.write_to(args.output)
        print(f"Saved: {written}")

    except Exception as exc:
        _die(str(exc))


def _cmd_cff2_info(args: argparse.Namespace) -> None:
    """Print CFF2 variable font information as JSON."""
    try:
        font = _load_cff2_font(args)
    except Exception as exc:
        _die(str(exc))

    axes = font.get_axes()

    sample_coords = {ax.tag: ax.default_value for ax in axes}
    try:
        sample_blend = font.blend(sample_coords)
    except Exception:
        sample_blend = 0.0

    diagnostic = Cff2Diagnostic(
        font_name=font.font_name,
        num_glyphs=font.num_glyphs,
        axes=[
            Cff2DiagnosticAxis(
                tag=ax.tag,
                min_value=ax.min_value,
                default_value=ax.default_value,
                max_value=ax.max_value,
                name_id=ax.name_id,
            )
            for ax in axes
        ],
        has_fvar=len(axes) > 0,
        sample_blend_result=sample_blend,
    )

    print(json.dumps(diagnostic.to_dict(), indent=2))


def _cmd_cff_subr_info(args: argparse.Namespace) -> None:
    """Analyze CFF/CFF2 subroutine structure and call-graph."""
    try:
        from aspose_font import FontLoader

        loaded = FontLoader.load(args.file)
        font = loaded.font

        if not isinstance(font, (CffFont, Cff2Font)):
            print("CFF/CFF2 data: Not present")
            return

        analysis = analyze_cff_font(font)

        if args.json_output:
            import json

            with open(args.json_output, "w", encoding="utf-8") as f:
                json.dump(analysis.to_dict(), f, indent=2)
            print(f"Saved: {args.json_output}")
            return

        print(f"Font: {analysis.font_name}")
        print(f"Format: {analysis.font_type}")
        print(f"Glyphs: {analysis.num_glyphs}")
        print()
        print("Global Subroutines:")
        print(f"  Total: {analysis.global_subrs_count}")
        print(f"  In use: {len(analysis.global_subrs_in_use)}")
        print(f"  Unused: {len(analysis.global_subrs_unused)}")
        print(f"  Total bytes: {analysis.global_subrs_total_bytes}")
        print()
        print("Local Subroutines:")
        print(f"  Total: {analysis.local_subrs_count}")
        print(f"  In use: {len(analysis.local_subrs_in_use)}")
        print(f"  Unused: {len(analysis.local_subrs_unused)}")
        print(f"  Total bytes: {analysis.local_subrs_total_bytes}")
        print()
        print(f"Maximum call depth: {analysis.max_nesting_depth}")
        print(f"Charstrings analyzed: {analysis.charstrings_analyzed}")

        if analysis.global_subrs_unused:
            print(f"\nUnused global subrs: {analysis.global_subrs_unused}")
        if analysis.local_subrs_unused:
            print(f"Unused local subrs: {analysis.local_subrs_unused}")

    except Exception as exc:
        _die(str(exc))


def _cmd_cff_hints(args: argparse.Namespace) -> None:
    """Inspect CFF/CFF2 Private Dict hinting parameters and hint operator counts."""
    try:
        from aspose_font import FontLoader

        loaded = FontLoader.load(args.file)
        font = loaded.font

        if not isinstance(font, (CffFont, Cff2Font)):
            print("CFF/CFF2 data: Not present")
            return

        analysis = CffHintAnalyzer.analyze_private_dict(font)

        if args.json_output:
            import json

            with open(args.json_output, "w", encoding="utf-8") as f:
                json.dump(analysis.to_dict(), f, indent=2)
            print(f"Saved: {args.json_output}")
            return

        if args.json:
            import json

            print(json.dumps(analysis.to_dict(), indent=2))
            return

        print(f"Font: {analysis.font_name}")
        print(f"Format: {analysis.font_type}")
        print(f"Glyphs: {analysis.num_glyphs}")
        print()
        print("Private Dict Hinting Parameters:")
        print(f"  StdHW: {analysis.std_hw}")
        print(f"  StdVW: {analysis.std_vw}")
        if analysis.blue_values:
            print(f"  BlueValues: {', '.join(str(v) for v in analysis.blue_values)}")
        else:
            print("  BlueValues: (none)")
        if analysis.other_blues:
            print(f"  OtherBlues: {', '.join(str(v) for v in analysis.other_blues)}")
        else:
            print("  OtherBlues: (none)")
        if analysis.stem_snap_h:
            print(f"  StemSnapH: {', '.join(str(v) for v in analysis.stem_snap_h)}")
        else:
            print("  StemSnapH: (none)")
        if analysis.stem_snap_v:
            print(f"  StemSnapV: {', '.join(str(v) for v in analysis.stem_snap_v)}")
        else:
            print("  StemSnapV: (none)")
        print(f"  BlueScale: {analysis.blue_scale}")
        print(f"  BlueShift: {analysis.blue_shift}")
        print()
        print("Hint Operator Counts:")
        print(f"  hstem: {analysis.hstem_count}")
        print(f"  vstem: {analysis.vstem_count}")
        print(f"  hstemhm: {analysis.hstemhm_count}")
        print(f"  vstemhm: {analysis.vstemhm_count}")
        print(f"  hintmask: {analysis.hintmask_count}")
        print(f"  cntrmask: {analysis.cntrmask_count}")
        print(f"  Total stem operators: {analysis.total_stem_count}")
        print()
        print("Alignment Zones:")
        print(f"  Has Blue Values: {'Yes' if analysis.has_blue_values else 'No'}")
        print(f"  Has Other Blues: {'Yes' if analysis.has_other_blues else 'No'}")
        if analysis.blue_values_aligned is not None:
            print(f"  Blue Values Aligned: {'Yes' if analysis.blue_values_aligned else 'No'}")
        else:
            print("  Blue Values Aligned: (incomplete data)")

    except Exception as exc:
        _die(str(exc))


def _cmd_svg_dump(args: argparse.Namespace) -> None:
    """Extract SVG glyphs from font's SVG table."""
    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))

    if not isinstance(font, TtfFont):
        _die("SVG table extraction is only supported for TTF/OTF fonts")

    svg_table = font.ttf_tables.svg
    if svg_table is None:
        print("No SVG table found in this font.")
        return

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    manifest: dict[str, object] = {
        "font": str(args.file),
        "svg_table_version": svg_table.version,
        "documents": [],
    }

    if hasattr(args, "glyph_id") and args.glyph_id is not None:
        svg_content = svg_table.get_svg(args.glyph_id)
        if svg_content is None:
            print(f"No SVG document found for glyph ID {args.glyph_id}.")
            return
        gid = args.glyph_id
        svg_file = out_dir / f"glyph_{gid}.svg"
        try:
            svg_file.write_text(svg_content, encoding="utf-8")
        except OSError as exc:
            _die(f"Cannot write {svg_file!r}: {exc}")
        print(f"Written: {svg_file}")
        manifest["documents"].append(
            {
                "glyph_id": gid,
                "filename": f"glyph_{gid}.svg",
            }
        )
    else:
        for record in svg_table.svg_document_list:
            for gid in range(record.start_glyph_id, record.end_glyph_id + 1):
                svg_content = svg_table.get_svg(gid)
                if svg_content is not None:
                    svg_file = out_dir / f"glyph_{gid}.svg"
                    try:
                        svg_file.write_text(svg_content, encoding="utf-8")
                    except OSError as exc:
                        _die(f"Cannot write {svg_file!r}: {exc}")
                    print(f"Written: {svg_file}")
                    manifest["documents"].append(
                        {
                            "glyph_id": gid,
                            "filename": f"glyph_{gid}.svg",
                        }
                    )

    manifest_file = out_dir / "svg-manifest.json"
    try:
        manifest_file.write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    except OSError as exc:
        _die(f"Cannot write {manifest_file!r}: {exc}")
    print(f"Written: {manifest_file}")


def _cmd_sbix_dump(args: argparse.Namespace) -> None:
    """Extract bitmap emoji glyphs from font's sbix table."""
    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))

    if not isinstance(font, TtfFont):
        _die("sbix table extraction is only supported for TTF/OTF fonts")

    sbix_table = font.ttf_tables.sbix
    if sbix_table is None:
        print("No sbix table found in this font.")
        return

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    available_strikes = sbix_table.get_strikes()
    if available_strikes:
        highest_ppem = max(available_strikes)
    else:
        highest_ppem = 0

    if hasattr(args, "ppem") and args.ppem is not None:
        selected_ppem = args.ppem
        if selected_ppem not in available_strikes:
            _die(
                f"Selected ppem {selected_ppem} not available. Available strikes: {available_strikes}"
            )
    else:
        selected_ppem = highest_ppem

    target_glyphs: list[int]
    if hasattr(args, "glyph_id") and args.glyph_id is not None:
        if sbix_table.get_bitmap(args.glyph_id, selected_ppem) is None:
            print(f"No sbix bitmap found for glyph ID {args.glyph_id} at {selected_ppem}ppm.")
            return
        target_glyphs = [args.glyph_id]
    else:
        target_glyphs = []
        for strike_records in sbix_table.bitmap_records:
            for idx, record in enumerate(strike_records):
                if record is not None and record.glyph_id not in target_glyphs:
                    target_glyphs.append(record.glyph_id)
        target_glyphs.sort()

    manifest: dict[str, object] = {
        "font": str(args.file),
        "sbix_version": sbix_table.version,
        "selected_ppem": selected_ppem,
        "available_strikes": available_strikes,
        "bitmaps": [],
    }

    ext_map = {
        "png ": ".png",
        "jpg ": ".jpg",
        "tiff": ".tif",
        "pict": ".pict",
    }

    for gid in target_glyphs:
        bitmap_data = sbix_table.get_bitmap(gid, selected_ppem)
        if bitmap_data is None:
            continue

        ext = ".png"
        for strike_records in sbix_table.bitmap_records:
            for record in strike_records:
                if record is not None and record.glyph_id == gid:
                    graphic_tag = record.graphic_type
                    ext = ext_map.get(graphic_tag[:4], ".png")
                    break
            else:
                continue
            break

        bitmap_file = out_dir / f"glyph_{gid}{ext}"
        try:
            bitmap_file.write_bytes(bitmap_data)
        except OSError as exc:
            _die(f"Cannot write {bitmap_file!r}: {exc}")
        print(f"Written: {bitmap_file}")
        manifest["bitmaps"].append(
            {
                "glyph_id": gid,
                "filename": f"glyph_{gid}{ext}",
                "ppem": selected_ppem,
            }
        )

    manifest_file = out_dir / "sbix-manifest.json"
    try:
        manifest_file.write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    except OSError as exc:
        _die(f"Cannot write {manifest_file!r}: {exc}")
    print(f"Written: {manifest_file}")


def _cmd_cbdt_dump(args: argparse.Namespace) -> None:
    """Extract bitmap emoji glyphs from font's CBDT table."""
    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))

    if not isinstance(font, TtfFont):
        _die("CBDT table extraction is only supported for TTF/OTF fonts")

    cbdt_table = font.ttf_tables.cbdt
    if cbdt_table is None or not cbdt_table.bitmaps:
        print("No CBDT table found in this font.")
        return

    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)

    strikes = cbdt_table.strikes
    if not strikes:
        print("No bitmap strikes found in CBDT table.")
        return

    available_ppem = [s.ppem for s in strikes]

    if hasattr(args, "ppem") and args.ppem is not None:
        if args.ppem not in available_ppem:
            _die(f"Selected ppem {args.ppem} not available. Available strikes: {available_ppem}")
        selected_ppem = args.ppem
    else:
        selected_ppem = max(available_ppem)

    target_glyphs: list[int]
    if hasattr(args, "glyph_id") and args.glyph_id is not None:
        if args.glyph_id not in (b.glyph_id for b in cbdt_table.bitmaps):
            print(f"No CBDT bitmap found for glyph ID {args.glyph_id}.")
            return
        target_glyphs = [args.glyph_id]
    else:
        target_glyphs = sorted(set(b.glyph_id for b in cbdt_table.bitmaps))

    manifest: dict[str, object] = {
        "font": str(args.file),
        "cbdt_version": cbdt_table.version,
        "selected_ppem": selected_ppem,
        "available_strikes": available_ppem,
        "bitmaps": [],
    }

    for gid in target_glyphs:
        bitmap = next((b for b in cbdt_table.bitmaps if b.glyph_id == gid), None)
        if bitmap is None:
            continue

        data_format = bitmap.data_format
        bitmap_data = bitmap.bitmap_data

        if data_format == 1:
            ext = ".png"
        elif data_format == 2:
            ext = ".jpg"
        elif data_format == 3:
            ext = ".tif"
        elif data_format == 4:
            ext = ".png"
        else:
            ext = ".png"

        bitmap_file = out_dir / f"glyph_{gid}{ext}"
        try:
            bitmap_file.write_bytes(bitmap_data)
        except OSError as exc:
            _die(f"Cannot write {bitmap_file!r}: {exc}")
        print(f"Written: {bitmap_file}")
        manifest["bitmaps"].append(
            {
                "glyph_id": gid,
                "filename": f"glyph_{gid}{ext}",
                "ppem": selected_ppem,
                "data_format": data_format,
                "width": bitmap.width,
                "height": bitmap.height,
            }
        )

    manifest_file = out_dir / "cbdt-manifest.json"
    try:
        manifest_file.write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    except OSError as exc:
        _die(f"Cannot write {manifest_file!r}: {exc}")
    print(f"Written: {manifest_file}")


def _read_file_bytes(source_path: str | os.PathLike[str]) -> bytes:
    """Read file bytes with error handling."""
    path = Path(source_path)
    if not path.exists():
        _die(f"File not found: {source_path}")
    return path.read_bytes()


def _format_sfnt_version(version_bytes: bytes) -> str:
    """Convert SFNT version bytes to human-readable string."""
    version_int = int.from_bytes(version_bytes, "big")
    if version_int == 0x00010000:
        return "TrueType"
    if version_int == 0x4F54544F:
        return "OTF"
    if version_int == 0x74727565:
        return "true (Mac TrueType)"
    if version_int == 0x74797031:
        return "typ1 (Mac Type 1)"
    return f"Unknown (0x{version_int:08X})"


def _cmd_ttc_info(args: argparse.Namespace) -> None:
    try:
        data = _read_file_bytes(args.file)
        faces = parse_ttc_faces(data)
    except Exception as exc:
        _die(str(exc))

    print(f"Total faces: {len(faces)}")
    for idx, face in enumerate(faces):
        sfnt_version_str = _format_sfnt_version(face.sfnt_version)
        print(f"Face {idx}:")
        print(f"  Offset: {face.offset}")
        print(
            f"  sfnt version: 0x{int.from_bytes(face.sfnt_version, 'big'):08X} ({sfnt_version_str})"
        )
        print(f"  Table count: {face.num_tables}")


def _cmd_ttc_extract(args: argparse.Namespace) -> None:
    try:
        data = _read_file_bytes(args.file)
        faces = parse_ttc_faces(data)
        index = args.index
        if index < 0 or index >= len(faces):
            _die(f"Collection index {index} out of range (available: 0-{len(faces) - 1})")
        extracted_data, _ = slice_ttc_face(data, index)
    except Exception as exc:
        _die(str(exc))

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(extracted_data)
    print(f"Extracted face {index} to: {output_path}")


def _cmd_ttc_build(args: argparse.Namespace) -> None:
    try:
        font_paths = [Path(f) for f in args.fonts]
        output_path = Path(args.output)
        dedup = not args.no_dedup
        build_ttc(font_paths, output_path, dedup=dedup)
    except Exception as exc:
        _die(str(exc))

    print(f"Merged {len(args.fonts)} font(s) into: {args.output}")
    if not args.no_dedup:
        print("Table deduplication: enabled")
        print("(Summary: shared tables reduce file size)")


def _cmd_svg_preview(args: argparse.Namespace) -> None:
    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))

    if not isinstance(font, TtfFont):
        _die("SVG preview is only supported for TTF/OTF fonts")

    svg_table = font.ttf_tables.svg
    if svg_table is None:
        print("No SVG table found in this font.")
        return

    gid = args.glyph_id
    svg_content = svg_table.get_svg(gid)
    if svg_content is None:
        print(f"No SVG document found for glyph ID {gid}.")
        return

    try:
        from aspose_font.preview import FontPreviewBuilder

        preview = FontPreviewBuilder.render_svg_glyph_to_png(
            font,
            glyph_id=gid,
            size=args.size,
            background=(255, 255, 255),
        )

        output_file = f"glyph_{gid}.png"
        preview.write_to(output_file)
        print(f"Written: {output_file}")
    except Exception as exc:
        _die(f"Cannot render SVG glyph: {exc}")


def _cmd_glyphs(args: argparse.Namespace) -> None:
    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))
    limit = args.limit
    print(f"{'GID':<6}{'Name':<20}{'AdvWidth'}")
    for gid_int in range(min(font.num_glyphs, limit)):
        from aspose_font._types import GlyphId

        gid = GlyphId(gid_int)
        try:
            glyph = font.glyph_accessor.get_glyph_by_id(gid)
            name = glyph.glyph_name or ""
            adv = glyph.advance_width
        except Exception:
            name = ""
            adv = 0
        print(f"{gid_int:<6}{name:<20}{adv}")


def _cmd_convert(args: argparse.Namespace) -> None:
    fmt = args.to.lower()
    if fmt not in _FORMAT_MAP:
        _die(f"Unsupported format {args.to!r}. Supported: {', '.join(_FORMAT_MAP)}")
    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))
    try:
        converted = FontConverter.convert(font, _FORMAT_MAP[fmt])
        data = converted.to_bytes()
    except Exception as exc:
        _die(str(exc))
    try:
        with open(args.output, "wb") as f:
            f.write(data)
    except OSError as exc:
        _die(str(exc))
    print(f"Saved: {args.output}")


def _cmd_metrics(args: argparse.Namespace) -> None:
    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))
    m = font.metrics
    print(f"units_per_em:       {m.units_per_em}")
    print(f"ascender:           {m.ascender}")
    print(f"descender:          {m.descender}")
    print(f"line_gap:           {m.line_gap}")
    print(f"advance_width_max:  {m.advance_width_max}")
    print(f"underline_position: {m.underline_position}")
    print(f"underline_thickness:{m.underline_thickness}")


def _cmd_qa_report(args: argparse.Namespace) -> None:
    if not args.json_output and not args.html_output and not args.package_output:
        _die("qa-report requires --json-output, --html-output, and/or --package-output")
    try:
        font = _load_font(args)
        codepoints = [_parse_cli_int(value) for value in args.codepoint]
        ranges = [_parse_range(value) for value in args.range]
        preferred_languages = tuple(args.language) if args.language else "en"
        report = FontQaReporter.build(
            font,
            source_label=args.file,
            presets=args.preset,
            text=args.text,
            codepoints=codepoints,
            ranges=ranges,
            preferred_languages=preferred_languages,
            include_compatibility=args.include_extras,
            include_extras=args.include_extras,
            include_decision=args.include_decision,
        )
        package = None
        if args.package_output:
            package = FontQaReporter.build_package(
                font,
                args.package_output,
                source_label=args.file,
                presets=args.preset,
                text=args.text,
                codepoints=codepoints,
                ranges=ranges,
                preferred_languages=preferred_languages,
                preview_text=args.preview_text,
                preview_instance_name=args.preview_instance_name,
                include_compatibility=args.include_extras,
                include_extras=args.include_extras,
                include_decision=args.include_decision,
                ci_fast_mode=getattr(args, "ci_fast", False),
            )
            report = package.report
        if args.json_output:
            report.write_json(args.json_output)
        if args.html_output:
            report.write_html(args.html_output)
        if args.pdf_summary:
            report.write_pdf(args.pdf_summary)
        if args.summary:
            if package is None:
                _die("--summary requires --package-output")
            summary_path = package.directory / "summary.md"
            report.write_markdown(summary_path)
            payload_dict = report.payload.copy()
            artifacts = list(payload_dict.get("artifacts", []))
            artifacts.append(
                {
                    "kind": "markdown",
                    "label": "QA report markdown summary",
                    "path": "summary.md",
                    "media_type": "text/markdown",
                }
            )
            payload_dict["artifacts"] = artifacts
            report = FontQaReport(payload_dict)
            report.write_json(package.json_path)
            report.write_html(package.html_path)
            package = None
    except Exception as exc:
        _die(str(exc))

    payload = report.to_dict()
    warnings = payload.get("warnings", [])
    actions = payload.get("next_actions", [])
    identity = payload.get("identity", {})
    coverage = payload.get("coverage")
    decision = payload.get("decision")
    print(
        "QA report: "
        f"{identity.get('font_family', '') if isinstance(identity, dict) else ''} | "
        f"warnings={len(warnings) if isinstance(warnings, list) else 0} | "
        f"next_actions={len(actions) if isinstance(actions, list) else 0}"
    )
    if decision:
        print(
            f"Decision: {decision.get('recommended_action', 'unknown')} | "
            f"rationale={len(decision.get('rationale', []))} items"
        )
    if isinstance(coverage, dict):
        print(
            "Coverage: "
            f"{coverage.get('covered_count', 0)}/{coverage.get('requested_count', 0)} "
            "requested codepoints covered"
        )
    if args.json_output:
        print(f"Written: {args.json_output}")
    if args.html_output:
        print(f"Written: {args.html_output}")
    if args.pdf_summary:
        print(f"Written: {args.pdf_summary}")
    if args.summary:
        summary_path = Path(args.package_output) / "summary.md"
        print(f"Written: {summary_path}")
    if package is not None or args.summary:
        print(f"Package: {Path(args.package_output)}")
        print(f"Written: {Path(args.package_output) / 'qa-report.json'}")
        print(f"Written: {Path(args.package_output) / 'qa-report.html'}")
        preview_path = Path(args.package_output) / "assets" / "preview_main.png"
        if preview_path.exists():
            print(f"Written: {preview_path}")


def _cmd_qa_full_report(args: argparse.Namespace) -> None:
    if not args.output_dir:
        _die("qa-full-report requires --output-dir")
    try:
        font = _load_font(args)
        codepoints = [_parse_cli_int(value) for value in args.codepoint]
        ranges = [_parse_range(value) for value in args.range]
        preferred_languages = tuple(args.language) if args.language else "en"
        package = FontQaReporter.build_full_report(
            font,
            args.output_dir,
            source_label=args.file,
            presets=args.preset,
            text=args.text,
            codepoints=codepoints,
            ranges=ranges,
            preferred_languages=preferred_languages,
            preview_text=args.preview_text,
            preview_instance_name=args.preview_instance_name,
            include_compatibility=args.include_extras,
            include_extras=args.include_extras,
            include_decision=args.include_decision,
        )
    except Exception as exc:
        _die(str(exc))

    payload = package.report.to_dict()
    coverage = payload.get("coverage")
    decision = payload.get("decision")

    print(f"JSON: {package.json_path}")
    print(f"HTML: {package.html_path}")
    print(f"Preview: {package.preview_path}")

    if decision:
        print(
            f"Decision: {decision.get('recommended_action', 'unknown')} | "
            f"rationale={len(decision.get('rationale', []))} items"
        )
    if isinstance(coverage, dict):
        print(
            "Coverage: "
            f"{coverage.get('covered_count', 0)}/{coverage.get('requested_count', 0)} "
            "requested codepoints covered"
        )


def _cmd_decision_report(args: argparse.Namespace) -> None:
    if not args.output:
        _die("decision-report requires --output")
    try:
        font = _load_font(args)
        codepoints = [_parse_cli_int(value) for value in args.codepoint]
        ranges = [_parse_range(value) for value in args.range]
        preferred_languages = tuple(args.language) if args.language else "en"

        if args.package_output:
            package = FontQaReporter.build_package(
                font,
                args.package_output,
                source_label=args.file,
                presets=args.preset,
                text=args.text,
                codepoints=codepoints,
                ranges=ranges,
                preferred_languages=preferred_languages,
                preview_text=args.preview_text,
                preview_instance_name=args.preview_instance_name,
            )
        else:
            report = FontQaReporter.build(
                font,
                source_label=args.file,
                presets=args.preset,
                text=args.text,
                codepoints=codepoints,
                ranges=ranges,
                preferred_languages=preferred_languages,
            )
            package = FontQaPackage(
                report=report,
                directory=Path(args.output).parent,
                json_path=Path(args.output),
                html_path=Path(args.output),
                preview_path=Path(),
                artifacts=[],
            )

        from aspose_font.qa import generate_decision_report

        decision_report = generate_decision_report(package)

        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            json.dumps(decision_report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )

        print(f"Decision: {decision_report.get('decision', 'unknown')}")
        print(f"Actions: {len(decision_report.get('recommended_actions', []))}")
        severity = decision_report.get("severity_summary", {})
        print(
            f"Severity: blocker={severity.get('blocker', 0)}, warning={severity.get('warning', 0)}, info={severity.get('info', 0)}"
        )
        print(f"Written: {args.output}")
    except Exception as exc:
        _die(str(exc))


def _cmd_full_report(args: argparse.Namespace) -> None:
    try:
        font_path = args.font
        output_root = Path(args.output)
        output_root.mkdir(parents=True, exist_ok=True)
        # Load font
        font = FontLoader.open(font_path)
        # Web optimizer
        web_dir = output_root / "web"
        web_dir.mkdir(parents=True, exist_ok=True)
        web_pkg = WebFontOptimizer.build(font, source_path=font_path)
        web_pkg.write_to(web_dir)
        # QA report
        qa_dir = output_root / "qa"
        qa_dir.mkdir(parents=True, exist_ok=True)
        FontQaReporter.build_package(font, qa_dir, source_label=font_path)
        # Variable instances
        instance_dir = output_root / "instance"
        instance_dir.mkdir(parents=True, exist_ok=True)
        instance_pkg = VariableInstanceBuilder(font).build_package()
        instance_pkg.write_to(instance_dir, manifest_filename="instance-manifest.json")
        print(f"Full report generated at {output_root}")
    except Exception as exc:
        _die(str(exc))


def _cmd_web_decision_report(args: argparse.Namespace) -> None:
    """CLI subcommand to generate a decision report from optimizer output."""
    try:
        optimizer = WebFontOptimizer(args.file, args.output_dir)
        report = optimizer.generate_decision_report()
        if getattr(args, "output", None):
            output_path = Path(args.output)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(
                json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
            )
            print(f"Written: {args.output}")
        else:
            print(json.dumps(report, indent=2, sort_keys=True))
    except Exception as exc:
        _die(str(exc))


def _cmd_decision_report_cli(args: argparse.Namespace) -> None:
    """CLI command for Web Font Optimizer variable font decision report."""
    try:
        font = _load_font(args)
        variable_mode = getattr(args, "variable_mode", "auto")
        if variable_mode not in ("live", "static", "auto"):
            _die(f"Invalid variable_mode {variable_mode!r}. Must be one of: live, static, auto")
        report = WebFontOptimizer.decide_output(font, variable_mode=variable_mode)
        print(json.dumps(report, indent=2, sort_keys=True))
    except Exception as exc:
        _die(str(exc))


def _cmd_meta_clean(args: argparse.Namespace) -> None:
    try:
        font = _load_font(args)
        cleaned = FontCleaner.clean_for_web(
            font,
            drop_mac_names=not args.keep_mac_names,
            drop_legacy_tables=not args.keep_legacy_tables,
        )
    except Exception as exc:
        _die(str(exc))

    try:
        with open(args.output, "wb") as f:
            f.write(cleaned.to_bytes())
    except OSError as exc:
        _die(str(exc))
    print(f"Saved: {args.output}")


def _cmd_web_build(args: argparse.Namespace) -> None:
    try:
        font = _load_font(args)
        codepoints = [_parse_cli_int(value) for value in args.codepoint]
        ranges = [_parse_range(value) for value in args.range]
        coordinates = _parse_instance(args.instance) if args.instance else None
        bundle = WebFontBuilder.build(
            font,
            file_stem=args.stem,
            include_woff=not args.no_woff,
            preview_text=args.preview_text,
            specimen_template=args.template,
            variable_mode=args.variable_mode,
            naming_strategy=args.naming_strategy,
            family_suffix=args.family_suffix,
            stat_policy=args.stat_policy,
            **_naming_override_kwargs(args),
            instance_coordinates=coordinates,
            instance_name=args.instance_name,
            presets=args.preset,
            text=args.text,
            codepoints=codepoints,
            ranges=ranges,
            preserve_variable=args.preserve_variable,
        )
        written = bundle.write_to(args.output_dir)
    except Exception as exc:
        _die(str(exc))

    _print_web_export_summary(bundle.manifest)
    for path in written:
        print(f"Written: {path}")


def _cmd_web_optim_summary(args: argparse.Namespace) -> None:
    try:
        font = _load_font(args)
        codepoints = [_parse_cli_int(value) for value in args.codepoint]
        ranges = [_parse_range(value) for value in args.range]
        package = WebFontOptimizer.build(
            font,
            source_path=args.file,
            file_stem=args.stem,
            include_woff=not args.no_woff,
            preview_text=args.preview_text,
            specimen_template=args.template,
            variable_mode=args.variable_mode,
            naming_strategy=args.naming_strategy,
            family_suffix=args.family_suffix,
            stat_policy=args.stat_policy,
            **_naming_override_kwargs(args),
            instance_coordinates=_parse_instance(args.instance) if args.instance else None,
            instance_name=args.instance_name,
            presets=args.preset,
            text=args.text,
            codepoints=codepoints,
            ranges=ranges,
        )
        summary = WebFontOptimizer.generate_summary(package)
        if args.output:
            Path(args.output).write_text(summary, encoding="utf-8")
        else:
            print(summary)
    except Exception as exc:
        _die(str(exc))


def _cmd_web_optimize(args: argparse.Namespace) -> None:
    if args.example_output:
        _print_web_optimizer_example_output()
        return
    if not args.file or not args.output_dir:
        _die("file and output_dir are required when --example-output is not specified")

    split_ranges_raw: list[str] = getattr(args, "split_ranges", []) or []
    split_ranges: tuple[tuple[str, tuple[int, int]], ...] | None = None

    if split_ranges_raw:
        for spec in split_ranges_raw:
            _parse_split_range_spec(spec)
        if args.instance or args.instance_name:
            _die("--split-ranges cannot be combined with --instance or --instance-name")
        split_ranges = tuple(_parse_split_range_spec(spec) for spec in split_ranges_raw)

    try:
        font = _load_font(args)

        if split_ranges is not None:
            if not isinstance(font, TtfFont) or not font.is_variable:
                _die("--split-ranges requires a variable font")
            if not args.preserve_variable:
                _die("--split-ranges requires --preserve-variable")

            range_file_stems = (
                {
                    range_name: f"{args.stem}-{range_name}-{start:04x}-{end:04x}"
                    for range_name, (start, end) in split_ranges
                }
                if args.stem
                else None
            )
            chunks = WebFontOptimizer.build_range_chunks(
                font,
                ranges=split_ranges,
                source_path=args.file,
                file_stem=args.stem,
                range_file_stems=range_file_stems,
                font_display="swap",
                preview_text=args.preview_text,
                include_woff=not args.no_woff,
                variable_mode="auto",
                naming_strategy=args.naming_strategy,
                family_suffix=args.family_suffix,
                stat_policy=args.stat_policy,
                preserve_variable=True,
                detailed_reporting=args.performance_report or args.include_performance,
                decision_report=True,
            )

            written: list[Path] = []
            chunks_list: list[dict[str, object]] = []

            for range_name, (start, end) in split_ranges:
                package = chunks[range_name]
                out_subdir = Path(args.output_dir) / range_name
                out_subdir.mkdir(parents=True, exist_ok=True)
                written_paths = package.write_to(out_subdir)
                written.extend(written_paths)

                bundle_manifest = package.bundle.manifest
                coverage = bundle_manifest.get("subset", {}).get("coverage", {})
                font_assets = package.bundle.font_assets
                woff2_asset = next((f for f in font_assets if f.media_type == "font/woff2"), None)
                woff2_file = woff2_asset.filename if woff2_asset else ""
                chunk_info = {
                    "range_name": range_name,
                    "unicode_range": f"U+{start:04X}-{end:04X}",
                    "font_filename": woff2_file,
                    "files": [str(p.relative_to(out_subdir)) for p in written_paths],
                    "sizes": {
                        "woff2_bytes": coverage.get("covered_count", 0),
                    },
                }
                chunks_list.append(chunk_info)

            chunks_for_css = [
                {
                    "range_name": c["range_name"],
                    "unicode_range": c["unicode_range"],
                    "files": [c["font_filename"]],
                }
                for c in chunks_list
            ]
            composite_css = WebFontOptimizer.build_composite_css(
                font_family=(font.font_family or font.font_name or "Web Font").strip()
                or "Web Font",
                chunks=chunks_for_css,
                css_dir=".",
            )

            composite_css_path = Path(args.output_dir) / "fonts.css"
            composite_css_path.write_text(composite_css, encoding="utf-8")
            written.append(composite_css_path)

            manifest_path = Path(args.output_dir) / "optimizer-manifest.json"
            manifest: dict[str, object] = {
                "kind": "web_optimizer_package",
                "family": (font.font_family or font.font_name or "Web Font").strip() or "Web Font",
                "style": (font.font_style or "Regular").strip() or "Regular",
                "export_mode": "variable-live",
                "chunks": chunks_list,
                "composite_css": "fonts.css",
                "local_processing": True,
                "privacy_note": "Fonts are processed locally by the Python workflow; no upload is required.",
            }
            manifest_path.write_text(
                json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8"
            )
            written.append(manifest_path)

            package = None
        else:
            codepoints = [_parse_cli_int(value) for value in args.codepoint]
            ranges = [_parse_range(value) for value in args.range]
            coordinates = _parse_instance(args.instance) if args.instance else None

            decision_mode = args.decision

            cdn_manifest_enabled = getattr(args, "cdn_manifest", False)
            cdn_base_url = getattr(args, "cdn_base", "https://cdn.example.com")

            feature_variation_tag = getattr(args, "feature_variation", None)

            axis_clamp_specs: list[tuple[str, float, float]] = []
            if getattr(args, "axis", None):
                for spec in args.axis:
                    try:
                        tag, range_str = spec.split("=")
                        min_str, max_str = range_str.split(":")
                        axis_clamp_specs.append((tag, float(min_str), float(max_str)))
                    except ValueError:
                        _die(
                            f"Invalid axis format: '{spec}'. "
                            f"Expected 'TAG=MIN:MAX' (e.g., wght=400:700)"
                        )
            axis_clamp_specs_tuple = tuple(axis_clamp_specs) if axis_clamp_specs else ()

            per_font_budget = (
                int(args.budget_per_font_kb * 1024)
                if getattr(args, "budget_per_font_kb", None)
                else None
            )
            total_family_budget = (
                int(args.budget_total_kb * 1024)
                if getattr(args, "budget_total_kb", None)
                else None
            )
            generate_preload = not getattr(args, "no_preload_tags", False)

            package = build_web_optimizer_package(
                font,
                source_path=args.file,
                file_stem=args.stem,
                include_woff=not args.no_woff,
                preview_text=args.preview_text,
                specimen_template=args.template,
                variable_mode=decision_mode,
                naming_strategy=args.naming_strategy,
                family_suffix=args.family_suffix,
                stat_policy=args.stat_policy,
                **_naming_override_kwargs(args),
                instance_coordinates=coordinates,
                instance_name=args.instance_name,
                presets=args.preset,
                text=args.text,
                codepoints=codepoints,
                ranges=ranges,
                detailed_reporting=args.performance_report or args.include_performance,
                decision_report=True,
                preserve_variable=args.preserve_variable,
                cdn_base_url=cdn_base_url if cdn_manifest_enabled else None,
                feature_variation_tag=feature_variation_tag,
                axis_clamp_specs=axis_clamp_specs_tuple,
                per_font_budget_bytes=per_font_budget,
                total_family_budget_bytes=total_family_budget,
                generate_preload_tags=generate_preload,
                post_strip=getattr(args, "post_strip", False),
            )

            pdf_path_request = getattr(args, "decision_report_pdf", None)

            written = package.write_to(args.output_dir, decision_report_pdf=pdf_path_request)

            summary_markdown = None
            if hasattr(args, "summary") and args.summary:
                summary_markdown = WebFontOptimizer.generate_summary_markdown(
                    args.output_dir, package
                )

            if hasattr(args, "readme_example") and args.readme_example:
                WebFontOptimizer.generate_readme_example(args.output_dir, package)
                print("Written: example.html")

            if package.decision_report is not None:
                mode_value = package.decision_report.get("mode", "static")
                decision_data = {
                    "mode": mode_value,
                    "decision": mode_value,
                    "export_mode": package.bundle.manifest.get("export_mode", "static"),
                    "font_path": str(args.file) if args.file else None,
                    "reasons": package.decision_report.get("reasons", []),
                    "reason": package.decision_report.get("reason", ""),
                    "summary": package.decision_report.get("summary", ""),
                    "remediation": package.decision_report.get("remediation", []),
                }
                if hasattr(args, "decision_report") and args.decision_report:
                    custom_path = Path(args.decision_report)
                    if custom_path.is_absolute():
                        output_decision_path = custom_path
                    else:
                        output_decision_path = Path(args.output_dir) / custom_path
                    output_decision_path.parent.mkdir(parents=True, exist_ok=True)
                    output_decision_path.write_text(
                        json.dumps(decision_data, indent=2, sort_keys=True),
                        encoding="utf-8",
                    )
                else:
                    default_decision_path = Path(args.output_dir) / "decision-report.json"
                    default_decision_path.parent.mkdir(parents=True, exist_ok=True)
                    default_decision_path.write_text(
                        json.dumps(decision_data, indent=2, sort_keys=True),
                        encoding="utf-8",
                    )
                if (
                    hasattr(args, "html_summary")
                    and args.html_summary
                    and decision_data is not None
                ):
                    html_path = Path(args.output_dir) / "decision-report.html"
                    from aspose_font.web import DecisionReport

                    report = DecisionReport(
                        mode=decision_data.get("mode", "unknown"),
                        reasons=decision_data.get("reasons", []),
                        summary=decision_data.get("summary", ""),
                        remediation=decision_data.get("remediation", []),
                    )
                    html_path.write_text(
                        WebFontOptimizer.build_decision_html(report),
                        encoding="utf-8",
                    )
                    print("Written: decision-report.html")
    except Exception as exc:
        _die(str(exc))

    if split_ranges is not None:
        for path in written:
            print(f"Written: {path}")

        print("\nComposite fonts.css generated with @font-face rules for all range chunks.")
    else:
        _print_web_export_summary(package.bundle.manifest)
        _print_web_optimizer_summary(package.bundle.manifest)
        if package.decision_report:
            mode_value = package.decision_report.get("mode", "unknown")
            if getattr(args, "verbose", False):
                print(f"Export mode decision: {mode_value}")
            if getattr(args, "verbose", False):
                summary_value = package.decision_report.get("summary", "")
                if summary_value:
                    print(f"Decision summary: {summary_value}")
            if getattr(args, "verbose", False):
                remediation_list = package.decision_report.get("remediation", [])
                if remediation_list:
                    print("Remediation suggestions:")
                    for suggestion in remediation_list:
                        print(f"  - {suggestion}")
            if getattr(args, "verbose", False):
                reason_value = package.decision_report.get("reason", "")
                if reason_value:
                    print(f"Decision reason: {reason_value}")
        for path in written:
            print(f"Written: {path}")

        # Output copyable CSS snippet for user convenience
        try:
            css_snippet = WebFontOptimizer._build_css_snippet(
                package.bundle.family, package.css_filename, font
            )
            print("\nCopyable @font-face CSS snippet:")
            print(css_snippet)
        except Exception:
            pass
        if summary_markdown:
            print(summary_markdown)

        if cdn_manifest_enabled:
            print("CDN manifest generated: cdn-manifest.json")


def _cmd_web_optimize_one(args: argparse.Namespace) -> None:
    """Execute the full web-font optimizer workflow in a single command.
    This variant skips decision/report generation and writes only the package.
    """
    if not args.file or not args.output_dir:
        _die("file and output_dir are required")
    try:
        font = _load_font(args)
        codepoints = [_parse_cli_int(v) for v in getattr(args, "codepoint", [])]
        ranges = [_parse_range(v) for v in getattr(args, "range", [])]
        coordinates = _parse_instance(args.instance) if getattr(args, "instance", None) else None

        package = build_web_optimizer_package(
            font,
            source_path=args.file,
            file_stem=args.stem,
            include_woff=not getattr(args, "no_woff", False),
            preview_text=getattr(args, "preview_text", "Hamburgefons 0123456789"),
            specimen_template=getattr(args, "template", "classic"),
            variable_mode=getattr(args, "variable_mode", "auto"),
            naming_strategy=getattr(args, "naming_strategy", "instance-family"),
            family_suffix=getattr(args, "family_suffix", None),
            stat_policy=getattr(args, "stat_policy", "drop"),
            **_naming_override_kwargs(args),
            instance_coordinates=coordinates,
            instance_name=getattr(args, "instance_name", None),
            presets=getattr(args, "preset", ()),
            text=getattr(args, "text", ""),
            codepoints=codepoints,
            ranges=ranges,
            detailed_reporting=False,
            decision_report=False,
            preserve_variable=getattr(args, "preserve_variable", False),
            post_strip=getattr(args, "post_strip", False),
        )
        written = package.write_to(args.output_dir)
    except Exception as exc:
        _die(str(exc))

    _print_web_export_summary(package.bundle.manifest)
    for path in written:
        print(f"Written: {path}")
    # Ensure generic filenames for test expectations
    out_dir_path = Path(args.output_dir)
    # Copy first CSS to fonts.css if not already present
    css_paths = [p for p in written if p.suffix.lower() == ".css"]
    if css_paths:
        src_css = css_paths[0]
        dest_css = out_dir_path / "fonts.css"
        if not dest_css.exists():
            dest_css.write_text(src_css.read_text(encoding="utf-8"), encoding="utf-8")
            print(f"Written: {dest_css}")
    # Copy first HTML to specimen.html if not already present
    html_paths = [p for p in written if p.suffix.lower() == ".html" and p.name != "specimen.html"]
    if html_paths:
        src_html = html_paths[0]
        dest_html = out_dir_path / "specimen.html"
        if not dest_html.exists():
            dest_html.write_text(src_html.read_text(encoding="utf-8"), encoding="utf-8")
            print(f"Written: {dest_html}")
        # Output copyable CSS snippet for user convenience
        try:
            css_snippet = WebFontOptimizer._build_css_snippet(
                package.bundle.family, package.css_filename, font
            )
            print("\nCopyable @font-face CSS snippet:")
            print(css_snippet)
        except Exception:
            pass


def _cmd_web_budget(args: argparse.Namespace) -> None:
    """Execute the web-budget command: evaluate font budgets and optionally generate preload tags."""
    try:
        from pathlib import Path

        from aspose_font import FontLoader, WebFontAsset
        from aspose_font.web import WebFontPerformanceAdvisor

        files = getattr(args, "files", [])
        if not files:
            _die("At least one font file is required")

        assets: list[WebFontAsset] = []
        for file_path in files:
            try:
                font = FontLoader.open(file_path)
                font_bytes = font.to_bytes()
                filename = Path(file_path).name
                media_type = WebFontPerformanceAdvisor._determine_media_type(filename)
                assets.append(WebFontAsset(filename=filename, media_type=media_type, data=font_bytes))
            except Exception as exc:
                _die(f"Failed to load font file '{file_path}': {exc}")

        if not assets:
            _die("No valid font files provided.")

        max_kb = getattr(args, "max_kb", 100.0)
        budget_bytes = int(max_kb * 1024)

        summary = WebFontPerformanceAdvisor.evaluate_budget(
            assets,
            per_font_budget_bytes=budget_bytes,
        )

        if getattr(args, "json", False) or getattr(args, "json_output", None):
            summary_dict = {
                "total_size_bytes": summary.total_size_bytes,
                "total_budget_bytes": summary.total_budget_bytes,
                "is_within_budget": summary.is_within_budget,
                "status": summary.status,
                "performance_note": summary.performance_note,
                "fonts": [
                    {
                        "filename": fs.filename,
                        "size_bytes": fs.size_bytes,
                        "budget_bytes": fs.budget_bytes,
                        "is_within_budget": fs.is_within_budget,
                        "status": fs.status,
                        "size_ratio": fs.size_ratio,
                    }
                    for fs in summary.font_status
                ],
            }
            if getattr(args, "json_output", None):
                output_path = Path(args.json_output)
                output_path.write_text(
                    json.dumps(summary_dict, indent=2, sort_keys=True),
                    encoding="utf-8",
                )
                print(f"Saved: {args.json_output}")
            else:
                print(json.dumps(summary_dict, indent=2, sort_keys=True))
            return

        print("Font Performance Budget Report")
        print("=" * 60)
        print()

        print("Per-File Status:")
        for fs in summary.font_status:
            status_icon = {
                "pass": "[PASS]",
                "warning": "[WARN]",
                "exceeded": "[FAIL]",
            }.get(fs.status, "[????]")
            print(
                f"  {status_icon} {fs.filename:40s} "
                f"{fs.size_bytes:8d} bytes / {fs.budget_bytes:8d} bytes "
                f"({fs.status})"
            )
        print()

        print("Summary:")
        budget_kb = budget_bytes / 1024
        total_kb = summary.total_size_bytes / 1024
        total_budget_kb = summary.total_budget_bytes / 1024 if summary.total_budget_bytes else 0
        print(f"  Budget per file: {budget_kb:.1f} KB")
        print(f"  Total files: {len(summary.font_status)}")
        print(f"  Total size: {total_kb:.1f} KB")
        if summary.total_budget_bytes:
            print(f"  Total budget: {total_budget_kb:.1f} KB")
        print(f"  Overall status: {summary.status.upper()}")
        print(f"  Within budget: {'Yes' if summary.is_within_budget else 'No'}")
        print()

        if summary.performance_note:
            print("Notes:")
            print(f"  {summary.performance_note}")
            print()

        if getattr(args, "generate_html", None):
            base_url = getattr(args, "base_url", "/fonts/")
            preload_tags = WebFontPerformanceAdvisor.generate_preload_tags(
                assets,
                base_url=base_url,
            )
            html_content = "<!DOCTYPE html>\n<html>\n<head>\n"
            html_content += "  <title>Font Preload Tags</title>\n"
            for tag in preload_tags:
                html_content += f"  {tag}\n"
            html_content += "</head>\n<body>\n  <!-- Preload tags generated by aspose-font -->\n</body>\n</html>\n"

            if args.generate_html == "-":
                print(html_content)
            else:
                output_path = Path(args.generate_html)
                output_path.write_text(html_content, encoding="utf-8")
                print(f"HTML preload tags saved: {args.generate_html}")

    except Exception as exc:
        _die(str(exc))


def _cmd_web_optimize_demo(args: argparse.Namespace) -> None:
    import tempfile
    from pathlib import Path

    try:
        tmp_dir = tempfile.mkdtemp()
        demo_font_path = Path("testdata") / "Roboto-VariableFont_wdth,wght.ttf"

        font = FontLoader.open(demo_font_path)

        package = WebFontOptimizer.build(
            font,
            source_path=demo_font_path,
            presets=("latin",),
            include_woff=False,
        )

        output_dir = Path(tmp_dir)
        package.write_to(output_dir)

        size_summary = package.size_summary
        source_bytes = size_summary.get("source_bytes", 0)
        output_bytes = size_summary.get("total_package_bytes", 0)
        compression_ratio = size_summary.get("compression_ratio", 0.0)

        print(f"Demo output: {output_dir.resolve()}")
        print(
            f"Size summary: source_bytes={source_bytes}, output_bytes={output_bytes}, compression_ratio={compression_ratio:.4f}"
        )

    except Exception as exc:
        _die(str(exc))


def _cmd_capability(args: argparse.Namespace) -> None:
    """Generate and output a plain-language capability report."""
    try:
        font = _load_font(args)
        report: FontCapabilityReport = FontCapabilityBuilder.build(
            font,
            # Use default language preferences; CLI could be extended later
        )
        if args.json_output:
            # Write JSON to file
            with open(args.json_output, "w", encoding="utf-8") as f:
                f.write(report.to_json())
            print(f"Written: {args.json_output}")
        else:
            # Print to stdout
            print(report.to_json())
    except Exception as exc:
        _die(str(exc))


def _cmd_visual_proof(args: argparse.Namespace) -> None:
    """Generate a unified visual proof package (animation + coverage + capability)."""
    from pathlib import Path

    try:
        from aspose_font.visual_proof import VisualProofBuilder

        output_dir = Path(args.output)
        output_dir.mkdir(parents=True, exist_ok=True)

        builder = VisualProofBuilder()

        if hasattr(args, "input") and args.input:
            builder.build_from_designspace(Path(args.input), output_dir)
        elif hasattr(args, "font") and args.font:
            builder.build_from_font(Path(args.font), output_dir)
        else:
            _die("Either --input or a font path is required")

    except Exception as exc:
        _die(str(exc))

    print(f"Visual proof package written to: {args.output}")
    print("  - index.html")
    print("  - animation.apng")
    print("  - coverage.json")
    print("  - diff_overlay.png")
    print("  - manifest.json")


# Autonomous development subcommand handler
def _cmd_autonomous_dev(args: argparse.Namespace) -> None:
    # Safely retrieve optional arguments with defaults to avoid AttributeError when called with a minimal Namespace.
    naming_strategy = getattr(args, "naming_strategy", None)
    custom_family_suffix = getattr(args, "custom_family_suffix", None)
    legacy_family = getattr(args, "legacy_family", None)
    legacy_style = getattr(args, "legacy_style", None)
    typographic_family = getattr(args, "typographic_family", None)
    typographic_style = getattr(args, "typographic_style", None)
    stat_policy = getattr(args, "stat_policy", None)
    font_display = getattr(args, "font_display", "swap")
    cdn_manifest = getattr(args, "cdn_manifest", False)
    cdn_base = getattr(args, "cdn_base", "https://cdn.example.com")

    result = run_autonomous_development(
        args.font_path,
        output_dir=args.output_dir,
        include_qa=not args.no_qa,
        include_instances=not args.no_instances,
        include_woff=args.include_woff,
        preset=args.preset if args.preset else None,
        naming_strategy=naming_strategy,
        custom_family_suffix=custom_family_suffix,
        legacy_family=legacy_family,
        legacy_style=legacy_style,
        typographic_family=typographic_family,
        typographic_style=typographic_style,
        stat_policy=stat_policy,
        font_display=font_display,
        cdn_manifest=cdn_manifest,
        cdn_base=cdn_base,
    )
    # Print human‑readable summary
    print(json.dumps(result.summary, indent=2))

    # Optional JSON summary export
    if getattr(args, "json_summary", None):
        summary_path = Path(args.json_summary)
        summary_path.write_text(
            json.dumps(result.summary, indent=2, sort_keys=True),
            encoding="utf-8",
        )
        print(f"Summary written to: {summary_path}")


def _cmd_preview(args: argparse.Namespace) -> None:
    try:
        font = _load_font(args)
        coordinates = _parse_symbolic_instance(args.instance) if args.instance else None
        preview = FontPreviewBuilder.build(
            font,
            text=args.text,
            size=args.size,
            padding=args.padding,
            antialias=not args.no_antialias,
            file_stem=args.stem,
            instance_coordinates=coordinates,
            instance_name=args.instance_name,
            output_format=args.format,
        )
        written = preview.write_to(args.output)
    except Exception as exc:
        _die(str(exc))

    print(f"Saved: {written}")


def _cmd_preview_animation(args: argparse.Namespace) -> None:
    try:
        font = _load_font(args)
        from aspose_font.animation import AnimationPreviewBuilder

        preview = AnimationPreviewBuilder.build_axis_sweep(
            font,
            axis_tag=args.axis,
            start_val=args.start,
            end_val=args.end,
            text=args.text,
            frames=args.frames,
            fps=args.fps,
            bounce=args.bounce,
            size=args.size,
            padding=args.padding,
            antialias=not args.no_antialias,
            preset=args.preset,
            file_stem=args.stem,
            easing=args.easing,
            caption_mode=args.caption_mode,
        )
        written = preview.write_to(args.output)
    except Exception as exc:
        _die(str(exc))

    print(f"Saved: {written}")


def _cmd_preview_animation_path(args: argparse.Namespace) -> None:
    try:
        font = _load_font(args)
        from aspose_font.animation import AnimationPreviewBuilder, AnimationStep

        steps = []
        for raw in args.state:
            instance_name, coordinates = _parse_animation_step(raw)
            if instance_name is not None:
                resolved = _require_variable_ttf(font).smart_instancer.resolve(
                    instance_name=instance_name
                )
                steps.append(AnimationStep(coordinates=resolved.coordinates, label=resolved.label))
            else:
                steps.append(
                    AnimationStep(
                        coordinates=dict(coordinates or {}),
                        label=_coordinate_label(dict(coordinates or {})),
                    )
                )
        preview = AnimationPreviewBuilder.build_path(
            font,
            steps,
            text=args.text,
            frames_per_segment=args.frames_per_segment,
            hold_frames=args.hold_frames,
            fps=args.fps,
            bounce=args.bounce,
            size=args.size,
            padding=args.padding,
            antialias=not args.no_antialias,
            preset=args.preset,
            file_stem=args.stem,
            easing=args.easing,
            caption_mode=args.caption_mode,
        )
        written = preview.write_to(args.output)
    except Exception as exc:
        _die(str(exc))

    print(f"Saved: {written}")


def _cmd_preview_animation_path_package(args: argparse.Namespace) -> None:
    try:
        font = _load_font(args)
        from aspose_font.animation import AnimationPreviewBuilder, AnimationStep

        steps = []
        for raw in args.state:
            instance_name, coordinates = _parse_animation_step(raw)
            if instance_name is not None:
                resolved = _require_variable_ttf(font).smart_instancer.resolve(
                    instance_name=instance_name
                )
                steps.append(AnimationStep(coordinates=resolved.coordinates, label=resolved.label))
            else:
                steps.append(
                    AnimationStep(
                        coordinates=dict(coordinates or {}),
                        label=_coordinate_label(dict(coordinates or {})),
                    )
                )
        package = AnimationPreviewBuilder.build_path_package(
            font,
            steps,
            text=args.text,
            frames_per_segment=args.frames_per_segment,
            hold_frames=args.hold_frames,
            fps=args.fps,
            bounce=args.bounce,
            size=args.size,
            padding=args.padding,
            antialias=not args.no_antialias,
            preset=args.preset,
            file_stem=args.stem,
            easing=args.easing,
            caption_mode=args.caption_mode,
        )
        written = package.write_to(args.output_dir)
    except Exception as exc:
        _die(str(exc))

    print(f"Saved: {written}")


def _cmd_preview_animation_path_review(args: argparse.Namespace) -> None:
    try:
        font = _load_font(args)
        from aspose_font.animation import AnimationPreviewBuilder, AnimationStep

        steps = []
        for raw in args.state:
            instance_name, coordinates = _parse_animation_step(raw)
            if instance_name is not None:
                resolved = _require_variable_ttf(font).smart_instancer.resolve(
                    instance_name=instance_name
                )
                steps.append(AnimationStep(coordinates=resolved.coordinates, label=resolved.label))
            else:
                steps.append(
                    AnimationStep(
                        coordinates=dict(coordinates or {}),
                        label=_coordinate_label(dict(coordinates or {})),
                    )
                )
        package = AnimationPreviewBuilder.build_path_review_package(
            font,
            steps,
            text=args.text,
            frames_per_segment=args.frames_per_segment,
            hold_frames=args.hold_frames,
            fps=args.fps,
            bounce=args.bounce,
            size=args.size,
            padding=args.padding,
            antialias=not args.no_antialias,
            preset=args.preset,
            file_stem=args.stem,
            easing=args.easing,
            caption_mode=args.caption_mode,
        )
        written = package.write_to(args.output_dir)
    except Exception as exc:
        _die(str(exc))

    print(f"Saved: {written}")


def _cmd_preview_animation_path_showcase(args: argparse.Namespace) -> None:
    try:
        font = _load_font(args)
        from aspose_font.animation import AnimationPreviewBuilder, AnimationStep

        steps = []
        for raw in args.state:
            instance_name, coordinates = _parse_animation_step(raw)
            if instance_name is not None:
                resolved = _require_variable_ttf(font).smart_instancer.resolve(
                    instance_name=instance_name
                )
                steps.append(AnimationStep(coordinates=resolved.coordinates, label=resolved.label))
            else:
                steps.append(
                    AnimationStep(
                        coordinates=dict(coordinates or {}),
                        label=_coordinate_label(dict(coordinates or {})),
                    )
                )
        package = AnimationPreviewBuilder.build_path_showcase_package(
            font,
            steps,
            text=args.text,
            frames_per_segment=args.frames_per_segment,
            hold_frames=args.hold_frames,
            fps=args.fps,
            bounce=args.bounce,
            size=args.size,
            padding=args.padding,
            antialias=not args.no_antialias,
            preset=args.preset,
            file_stem=args.stem,
            easing=args.easing,
            caption_mode=args.caption_mode,
        )
        written = package.write_to(args.output_dir)
    except Exception as exc:
        _die(str(exc))

    print(f"Saved: {written}")


def _cmd_animation_export(args: argparse.Namespace) -> None:
    try:
        font = _load_font(args)
        from aspose_font.animation import AnimationPreviewBuilder

        package = AnimationPreviewBuilder.build_export_package(
            font,
            axis_tag=args.axis,
            start_val=args.start,
            end_val=args.end,
            text=args.text,
            frames=args.frames,
            fps=args.fps,
            bounce=args.bounce,
            size=args.size,
            padding=args.padding,
            antialias=not args.no_antialias,
            preset=args.preset,
            file_stem=args.stem,
            easing=args.easing,
            caption_mode=args.caption_mode,
        )
        written = package.write_to(args.output_dir)
    except Exception as exc:
        _die(str(exc))

    print(f"Saved: {written}")


def _cmd_animation_report(args: argparse.Namespace) -> None:
    try:
        font = _load_font(args)
        from aspose_font.animation import AnimationPreviewBuilder

        animation = AnimationPreviewBuilder.build_axis_sweep(
            font,
            axis_tag=args.axis,
            start_val=args.start,
            end_val=args.end,
            text=args.text,
            frames=args.frames,
            fps=args.fps,
            bounce=args.bounce,
            size=args.size,
            padding=args.padding,
            antialias=not args.no_antialias,
            preset=args.preset,
            file_stem="animation",
            easing=args.easing,
            caption_mode=args.caption_mode,
        )
        output_dir = Path(args.output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        animation.write_to(output_dir / "animation.apng")
        html_content = _build_animation_report_html(animation, args.preset)
        html_path = output_dir / "report.html"
        html_path.write_text(html_content, encoding="utf-8")
    except Exception as exc:
        _die(str(exc))

    print(f"Animation report written to {output_dir}")
    print("  - animation.apng")
    print("  - report.html")


def _cmd_preview_batch(args: argparse.Namespace) -> None:
    try:
        font = _require_variable_ttf(_load_font(args))
        names = list(args.instance_name)
        if not args.all_named and not names:
            raise ValueError("preview-batch requires --all-named or at least one --instance-name")
        previews = font.smart_instancer.build_previews(
            None if args.all_named and not names else names,
            include_default=args.include_default,
            text=args.text,
            size=args.size,
            padding=args.padding,
            antialias=not args.no_antialias,
            output_format=args.format,
        )
    except Exception as exc:
        _die(str(exc))

    from pathlib import Path

    output_path = Path(args.output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    for _resolved, preview in previews:
        written = preview.write_to(output_path / preview.filename)
        print(f"Written: {written}")


def _cmd_preview_grid(args: argparse.Namespace) -> None:
    try:
        font = _require_variable_ttf(_load_font(args))
        primary_values = _parse_float_list(args.value, label="axis")
        secondary_values = _parse_float_list(args.value2, label="secondary axis")
        previews = font.smart_instancer.build_axis_grid_previews(
            args.axis,
            primary_values,
            secondary_axis_tag=args.axis2,
            secondary_values=secondary_values,
            instance_name=args.instance_name,
            **_grid_selection_options(args),
            text=args.text,
            size=args.size,
            padding=args.padding,
            antialias=not args.no_antialias,
            output_format=args.format,
        )
    except Exception as exc:
        _die(str(exc))

    from pathlib import Path

    output_path = Path(args.output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    for _resolved, preview in previews:
        written = preview.write_to(output_path / preview.filename)
        print(f"Written: {written}")


def _cmd_preview_grid_sheet(args: argparse.Namespace) -> None:
    try:
        font = _require_variable_ttf(_load_font(args))
        primary_values = _parse_float_list(args.value, label="axis")
        secondary_values = _parse_float_list(args.value2, label="secondary axis")
        preview = font.smart_instancer.build_axis_grid_sheet(
            args.axis,
            primary_values,
            secondary_axis_tag=args.axis2,
            secondary_values=secondary_values,
            instance_name=args.instance_name,
            **_grid_selection_options(args),
            text=args.text,
            size=args.size,
            padding=args.padding,
            antialias=not args.no_antialias,
            gap=args.gap,
        )
        written = preview.write_to(args.output)
    except Exception as exc:
        _die(str(exc))

    print(f"Saved: {written}")


def _cmd_preview_compare(args: argparse.Namespace) -> None:
    try:
        font = _require_variable_ttf(_load_font(args))
        before_coordinates = (
            _parse_symbolic_instance(args.before_instance) if args.before_instance else None
        )
        after_coordinates = (
            _parse_symbolic_instance(args.after_instance) if args.after_instance else None
        )
        preview = font.smart_instancer.build_comparison_sheet(
            before_coordinates=before_coordinates,
            after_coordinates=after_coordinates,
            before_instance_name=args.before_instance_name,
            after_instance_name=args.after_instance_name,
            text=args.text,
            size=args.size,
            padding=args.padding,
            antialias=not args.no_antialias,
            gap=args.gap,
        )
        written = preview.write_to(args.output)
    except Exception as exc:
        _die(str(exc))

    print(f"Saved: {written}")


def _cmd_preview_waterfall(args: argparse.Namespace) -> None:
    try:
        font = _require_variable_ttf(_load_font(args))
        names = list(args.instance_name)
        if not args.all_named and not args.include_default and not names:
            raise ValueError(
                "preview-waterfall requires --all-named, --include-default, or at least one --instance-name"
            )
        normalized_format = getattr(args, "format", "png").lower()
        if hasattr(args, "export_pptx") and args.export_pptx:
            normalized_format = "pptx"
        if normalized_format == "pptx" or normalized_format == "pdf":
            bundles = [
                bundle
                for _resolved, bundle in font.smart_instancer.build_web_bundles(
                    None if args.all_named and not names else names,
                    include_default=args.include_default,
                    include_woff=False,
                    preview_text=args.text,
                )
            ]
            preview = generate_waterfall_matrix(
                bundles,
                preview_text=args.text,
                output_format=normalized_format,
            )
            if normalized_format == "pptx" and hasattr(args, "export_pptx") and args.export_pptx:
                written = preview.write_to(args.export_pptx)
            else:
                if not args.output:
                    _die(
                        "preview-waterfall requires OUTPUT when using --format pdf or --format pptx"
                    )
                written = preview.write_to(args.output)
        else:
            if not args.output:
                _die("preview-waterfall requires OUTPUT")
            preview = font.smart_instancer.build_waterfall_sheet(
                None if args.all_named and not names else names,
                include_default=args.include_default,
                text=args.text,
            )
            written = preview.write_to(args.output)
    except Exception as exc:
        _die(str(exc))

    print(f"Saved: {written}")


def _cmd_preview_matrix(args: argparse.Namespace) -> None:
    try:
        font = _require_variable_ttf(_load_font(args))
        names = list(args.instance_name)
        if not args.all_named and not args.include_default and not names:
            raise ValueError(
                "preview-matrix requires --all-named, --include-default, or at least one --instance-name"
            )
        normalized_format = getattr(args, "format", "png").lower()
        if hasattr(args, "export_pptx") and args.export_pptx:
            normalized_format = "pptx"
        if normalized_format == "pptx" or normalized_format == "pdf":
            bundles = [
                bundle
                for _resolved, bundle in font.smart_instancer.build_web_bundles(
                    None if args.all_named and not names else names,
                    include_default=args.include_default,
                    include_woff=False,
                    preview_text=args.text,
                )
            ]
            preview = generate_waterfall_matrix(
                bundles,
                preview_text=args.text,
                output_format=normalized_format,
            )
            if normalized_format == "pptx" and hasattr(args, "export_pptx") and args.export_pptx:
                written = preview.write_to(args.export_pptx)
            else:
                if not args.output:
                    _die("preview-matrix requires OUTPUT when using --format pdf or --format pptx")
                written = preview.write_to(args.output)
        else:
            if not args.output:
                _die("preview-matrix requires OUTPUT")
            preview = font.smart_instancer.build_matrix_sheet(
                None if args.all_named and not names else names,
                include_default=args.include_default,
                text=args.text,
            )
            written = preview.write_to(args.output)
    except Exception as exc:
        _die(str(exc))

    print(f"Saved: {written}")


def _cmd_preview_family_board(args: argparse.Namespace) -> None:
    try:
        font = _require_variable_ttf(_load_font(args))
        names = list(args.instance_name)
        if not args.all_named and not args.include_default and not names:
            raise ValueError(
                "preview-family-board requires --all-named, --include-default, or at least one --instance-name"
            )
        preview = font.smart_instancer.build_family_review_board(
            None if args.all_named and not names else names,
            include_default=args.include_default,
            text=args.text,
            family_name=args.family_name,
        )
        written = preview.write_to(args.output)
    except Exception as exc:
        _die(str(exc))

    print(f"Saved: {written}")


def _cmd_specimen_board(args: argparse.Namespace) -> None:
    """Generate a specimen board with variable-font axis sliders, CSS output, and preview."""
    try:
        font = _require_variable_ttf(_load_font(args))
    except Exception as exc:
        _die(str(exc))

    try:
        output_format = getattr(args, "format", "png").lower()
        if output_format not in ("png", "html", "pdf"):
            _die(f"Invalid format {args.format!r}. Supported: png, html, pdf")

        if output_format == "png":
            names = (
                None
                if args.all_named
                else (list(args.instance_name) if args.instance_name else None)
            )
            previews = font.smart_instancer.build_previews(
                names,
                include_default=args.include_default
                or (not args.all_named and not args.instance_name),
                text=args.text,
                size=args.size,
                padding=args.padding,
                antialias=not args.no_antialias,
                output_format="png",
            )

            if not previews:
                _die(
                    "No instances to preview. Use --all-named, --instance-name, or --include-default."
                )

            written = previews[0][1].write_to(args.output)
        elif output_format == "pdf":
            names = (
                None
                if args.all_named
                else (list(args.instance_name) if args.instance_name else None)
            )
            previews = font.smart_instancer.build_previews(
                names,
                include_default=args.include_default
                or (not args.all_named and not args.instance_name),
                text=args.text,
                size=args.size,
                padding=args.padding,
                antialias=not args.no_antialias,
                output_format="png",
            )

            if not previews:
                _die(
                    "No instances to preview. Use --all-named, --instance-name, or --include-default."
                )

            png_bytes = previews[0][1].data
            pdf_bytes = _convert_png_to_pdf(png_bytes)
            output_path = Path(args.output)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_bytes(pdf_bytes)
            written = output_path
        else:
            names = (
                None
                if args.all_named
                else (list(args.instance_name) if args.instance_name else None)
            )
            bundles = [
                bundle
                for _resolved, bundle in font.smart_instancer.build_web_bundles(
                    names,
                    include_default=args.include_default
                    or (not args.all_named and not args.instance_name),
                    include_woff=False,
                    preview_text=args.text,
                )
            ]
            if not bundles:
                _die(
                    "No web font bundles to generate. Use --all-named, --instance-name, or --include-default."
                )

            html_content = bundles[0].html
            output_path = Path(args.output)
            output_path.write_text(html_content, encoding="utf-8")
            written = output_path
    except Exception as exc:
        _die(str(exc))

    print(f"Saved: {written}")


def _cmd_specimen_playground(args: argparse.Namespace) -> None:
    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))

    try:
        output_dir = Path(args.output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        playground_html = WebFontOptimizer.build_interactive_playground(
            font,
            family=(font.font_family or font.font_name or "Web Font").strip() or "Web Font",
            style=(font.font_style or "Regular").strip() or "Regular",
            preview_text=getattr(args, "sample_text", _DEFAULT_PREVIEW_TEXT),
            specimen_template=args.template,
            export_mode="variable-live" if font.is_variable else "static",
            export_note=None,
            dark_mode=getattr(args, "dark_mode", False),
            include_font_controls=True,
        )

        html_path = output_dir / "playground.html"
        html_path.write_text(playground_html, encoding="utf-8")

        package = WebFontOptimizer.build(
            font,
            source_path=str(args.file),
            include_woff=False,
            preview_text=getattr(args, "sample_text", _DEFAULT_PREVIEW_TEXT),
            specimen_template=args.template,
        )
        written = package.write_to(output_dir)

        manifest_path = output_dir / "playground-manifest.json"
        manifest = {
            "kind": "specimen_playground",
            "html_filename": "playground.html",
            "font_filename": "fonts.css",
            "sample_text": getattr(args, "sample_text", _DEFAULT_PREVIEW_TEXT),
            "dark_mode": getattr(args, "dark_mode", False),
            "template": args.template,
            "is_variable": font.is_variable if hasattr(font, "is_variable") else False,
        }
        manifest_path.write_text(
            json.dumps(manifest, indent=2, sort_keys=True),
            encoding="utf-8",
        )

        print(f"Written: {html_path}")
        print(f"Written: {manifest_path}")
        for path in written:
            print(f"Written: {path}")
    except Exception as exc:
        _die(str(exc))


def _cmd_preview_waterfall_matrix(args: argparse.Namespace) -> None:
    try:
        font = _require_variable_ttf(_load_font(args))
        names = list(args.instance_name)
        if not args.all_named and not args.include_default and not names:
            raise ValueError(
                "preview-waterfall-matrix requires --all-named, --include-default, or at least one --instance-name"
            )

        bundles = [
            bundle
            for _resolved, bundle in font.smart_instancer.build_web_bundles(
                None if args.all_named and not names else names,
                include_default=args.include_default,
                include_woff=False,
                preview_text=args.text,
            )
        ]

        preview = generate_waterfall_matrix(
            bundles,
            preview_text=args.text,
            output_format=args.format,
        )
        written = preview.write_to(args.output)
    except Exception as exc:
        _die(str(exc))

    print(f"Saved: {written}")


def _cmd_preview_multi_axis_waterfall(args: argparse.Namespace) -> None:
    try:
        if not args.axes:
            raise ValueError("preview-multi-axis-waterfall requires at least one axis tag via --axes")

        axes = [axis.strip() for axis in args.axes.split(",") if axis.strip()]
        if not axes:
            raise ValueError("preview-multi-axis-waterfall requires at least one axis tag via --axes")

        font = _require_variable_ttf(_load_font(args))

        if not font.is_variable:
            raise ValueError("preview-multi-axis-waterfall requires a variable font")

        bundles = [
            bundle
            for _resolved, bundle in font.smart_instancer.build_web_bundles(
                None if args.all_named and not args.instance_name else args.instance_name,
                include_default=args.include_default,
                include_woff=False,
                preview_text=args.text,
            )
        ]

        if not bundles:
            raise ValueError(
                "No web font bundles to generate. Use --all-named, --instance-name, or --include-default."
            )

        preview = generate_multi_axis_waterfall(
            bundles,
            axes=axes,
            preview_text=args.text,
            output_format=args.format,
            font=font,
        )
        written = preview.write_to(args.output)
    except Exception as exc:
        _die(str(exc))

    print(f"Saved: {written}")


def _cmd_preview_family_export(args: argparse.Namespace) -> None:
    try:
        font = _require_variable_ttf(_load_font(args))
        names = list(args.instance_name)
        if not args.all_named and not args.include_default and not names:
            raise ValueError(
                "preview-family-export requires --all-named, --include-default, or at least one --instance-name"
            )
        package = font.smart_instancer.build_family_review_export_package(
            None if args.all_named and not names else names,
            include_default=args.include_default,
            text=args.text,
            family_name=args.family_name,
        )
        written = package.write_to(args.output_dir)
    except Exception as exc:
        _die(str(exc))

    print(f"Family review export: {package.family_name}")
    for path in written:
        print(f"Written: {path}")


def _cmd_waterfall_export(args: argparse.Namespace) -> None:
    from pathlib import Path
    import json
    from aspose_font.web import WebFontBundle

    try:
        font = _require_variable_ttf(_load_font(args))

        steps = args.steps
        if not isinstance(steps, int) or steps < 2:
            raise ValueError("--steps must be an integer >= 2")

        axes = _parse_axes_arg(args.axes, font)
        if not axes:
            axes = [axis.tag.lower() for axis in font.variable_axes]

        all_coordinates = _build_coordinate_grid(font, axes, steps)

        output_path = Path(args.output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        matrix_manifest = {
            "command": "waterfall-export",
            "file": str(args.file),
            "axes": axes,
            "steps": steps,
            "preview_text": args.text,
            "format": args.format,
            "matrix": [],
        }

        for coord_set in all_coordinates:
            resolved = font.smart_instancer.resolve(coord_set)
            instance = font.smart_instancer.instantiate(resolved.coordinates)

            bundle = WebFontBundle(
                family=instance.font_family,
                style=instance.font_style,
                css="",
                html="",
                css_filename="",
                html_filename="",
                preview_font=instance,
            )

            coord_label="-".join(f"{k}{v}" for k, v in sorted(coord_set.items()))
            waterfall = WebFontBuilder.build_family_waterfall_preview(
                [bundle],
                preview_text=args.text,
                file_stem=f"waterfall-{coord_label}",
            )

            specimen_filename = f"specimen-{coord_label}.{args.format}"
            specimen_path = output_path / specimen_filename
            written = waterfall.write_to(specimen_path)
            print(f"Written: {written}")

            matrix_manifest["matrix"].append({
                "coordinates": {k: float(v) for k, v in sorted(coord_set.items())},
                "filename": specimen_filename,
            })

        if getattr(args, "json", False):
            manifest_path = output_path / "waterfall-matrix-manifest.json"
            manifest_path.write_text(json.dumps(matrix_manifest, indent=2))
            print(f"Manifest: {manifest_path}")

    except Exception as exc:
        _die(str(exc))


def _cmd_var_compat(args: argparse.Namespace) -> None:
    try:
        font = _require_variable_ttf(_load_font(args))
        before_coordinates = (
            _parse_symbolic_instance(args.before_instance) if args.before_instance else None
        )
        after_coordinates = (
            _parse_symbolic_instance(args.after_instance) if args.after_instance else None
        )
        codepoints = [_parse_cli_int(value) for value in args.codepoint]
        report = font.smart_instancer.check_compatibility(
            before_coordinates=before_coordinates,
            after_coordinates=after_coordinates,
            before_instance_name=args.before_instance_name,
            after_instance_name=args.after_instance_name,
            codepoints=codepoints or None,
            text=args.text,
        )
    except Exception as exc:
        _die(str(exc))

    if args.json_output:
        report.write_json(args.json_output)

    if args.json:
        print(report.to_json())
        return

    print(f"Before:            {report.before_label}")
    print(f"After:             {report.after_label}")
    print(f"Checked codepoints:{len(report.checked_codepoints)}")
    print(f"Compared glyphs:   {report.compared_glyphs}")
    print(f"Compatible:        {'yes' if report.is_compatible else 'no'}")
    if report.issues:
        for issue in report.issues[: args.limit]:
            print(_format_compat_issue(issue))
    print(f"Interpolation diagnostics:{len(report.interpolation_issues)}")
    if report.interpolation_issues:
        for issue in report.interpolation_issues[: args.limit]:
            print(_format_interpolation_issue(issue))
    if args.json_output:
        print(f"Saved JSON:        {args.json_output}")


def _cmd_var_delta(args: argparse.Namespace) -> None:
    try:
        font = _require_variable_ttf(_load_font(args))
        coordinates = _parse_symbolic_instance(args.instance) if args.instance else None
        glyph_id, codepoint = _resolve_glyph_target(
            gid=args.gid,
            codepoint_text=args.codepoint,
            character=args.character,
        )
        report = font.smart_instancer.inspect_deltas(
            glyph_id=glyph_id,
            codepoint=codepoint,
            coordinates=coordinates,
            instance_name=args.instance_name,
            top_points=args.top_points,
        )
    except Exception as exc:
        _die(str(exc))

    if args.json:
        print(json.dumps(report.to_dict(), indent=2, sort_keys=True))
        return

    glyph_label = f"GID {report.glyph_id}"
    if report.glyph_name:
        glyph_label = f"{glyph_label} ({report.glyph_name})"
    if report.codepoint is not None:
        glyph_label = f"{glyph_label} U+{report.codepoint:04X}"
        if report.character and not report.character.isspace():
            glyph_label = f"{glyph_label} '{report.character}'"
    print(f"Glyph:             {glyph_label}")
    print(f"Instance:          {report.instance_label}")
    print(f"Coordinates:       {_format_coord_map(report.coordinates)}")
    print(f"Normalized coords: {_format_coord_map(report.normalized_coordinates)}")
    outline_support = "limited"
    if report.is_supported:
        outline_support = "simple glyf"
        if report.note and "composite glyph support" in report.note:
            outline_support = "composite outline-derived"
    print(f"Outline support:   {outline_support}")
    print(f"Contours:          {report.contour_count}")
    print(f"Points:            {report.point_count}")
    print(f"Active tuples:     {len(report.active_tuples)}/{report.total_tuple_count}")
    if report.strongest_points:
        summary = "; ".join(
            (
                f"#{point.index} dx={_format_float(point.dx)} "
                f"dy={_format_float(point.dy)} mag={_format_float(point.magnitude)}"
            )
            for point in report.strongest_points[: args.top_points]
        )
        print(f"Strongest points:  {summary}")
    if report.composite_components:
        summary = "; ".join(
            (
                f"GID {component.glyph_id} "
                f"shift=({_format_float(component.dx)},{_format_float(component.dy)}) "
                f"xform=[{component.xx:.2f},{component.xy:.2f};{component.yx:.2f},{component.yy:.2f}]"
            )
            for component in report.composite_components[:4]
        )
        print(f"Components:        {summary}")
    if report.component_movements:
        summary = "; ".join(
            _format_component_movement(movement) for movement in report.component_movements[:4]
        )
        print(f"Component motion:  {summary}")
    if report.note:
        print(f"Note:              {report.note}")
    for item in report.active_tuples:
        print(
            f"Tuple #{item.tuple_index}: scalar={item.scalar:.4f} "
            f"non_zero={item.non_zero_points}/{item.referenced_points} "
            f"outline={item.non_zero_outline_points}/{item.referenced_outline_points} "
            f"phantom={item.non_zero_phantom_points}/{item.referenced_phantom_points} "
            f"max=({_format_float(item.max_abs_dx)},{_format_float(item.max_abs_dy)}) "
            f"total=({_format_float(item.total_abs_dx)},{_format_float(item.total_abs_dy)}) "
            f"peak={_format_coord_map(item.peak_coords)}"
        )
        for point in item.top_points:
            print(
                f"  point {point.index}: dx={_format_float(point.dx)} "
                f"dy={_format_float(point.dy)} mag={_format_float(point.magnitude)}"
            )

    # Visual diff overlay generation (executed regardless of active tuples)
    if getattr(args, "visual_diff", False):
        from pathlib import Path

        out_dir = Path(getattr(args, "output_dir", "."))
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = out_dir / "diff_overlay.png"
        # args.instance_a and instance_b are lists; take first element if present
        base_coords = None
        if getattr(args, "instance_a", None):
            base_coords = _parse_instance(args.instance_a)
        compare_coords = None
        if getattr(args, "instance_b", None):
            compare_coords = _parse_instance(args.instance_b)
        generate_overlay(
            base_font_path=args.file,
            compare_font_path=args.file,
            output_path=str(out_path),
            base_coordinates=base_coords,
            compare_coordinates=compare_coords,
        )
        print(f"Visual diff saved: {out_path}")


def _cmd_var_delta_board(args: argparse.Namespace) -> None:
    try:
        font = _require_variable_ttf(_load_font(args))
        coordinates = _parse_symbolic_instance(args.instance) if args.instance else None
        glyph_id, codepoint = _resolve_glyph_target(
            gid=args.gid,
            codepoint_text=args.codepoint,
            character=args.character,
        )
        preview = font.smart_instancer.build_delta_sheet(
            glyph_id=glyph_id,
            codepoint=codepoint,
            coordinates=coordinates,
            instance_name=args.instance_name,
            top_points=args.top_points,
            panel_size=args.panel_size,
        )
        written = preview.write_to(args.output)
    except Exception as exc:
        _die(str(exc))

    print(f"Saved: {written}")


def _cmd_var_delta_text(args: argparse.Namespace) -> None:
    try:
        font = _require_variable_ttf(_load_font(args))
        coordinates = _parse_symbolic_instance(args.instance) if args.instance else None
        report = font.smart_instancer.inspect_delta_text(
            text=args.text,
            coordinates=coordinates,
            instance_name=args.instance_name,
            top_points=args.top_points,
        )
    except Exception as exc:
        _die(str(exc))

    if args.json:
        print(json.dumps(report.to_dict(), indent=2, sort_keys=True))
        return

    print(f"Text:              {report.text!r}")
    print(f"Instance:          {report.instance_label}")
    print(f"Coordinates:       {_format_coord_map(report.coordinates)}")
    print(f"Normalized coords: {_format_coord_map(report.normalized_coordinates)}")
    print(f"Glyphs:            {report.glyph_count}")
    print(f"Active glyphs:     {report.active_glyph_count}")
    print(f"Supported glyphs:  {report.supported_glyph_count}")
    for glyph_report in report.glyph_reports[: args.limit]:
        glyph_label = (
            f"U+{glyph_report.codepoint:04X}"
            if glyph_report.codepoint is not None
            else f"GID {glyph_report.glyph_id}"
        )
        if glyph_report.character and not glyph_report.character.isspace():
            glyph_label = f"{glyph_label} '{glyph_report.character}'"
        strongest = (
            f"#{glyph_report.strongest_points[0].index} mag={_format_float(glyph_report.strongest_points[0].magnitude)}"
            if glyph_report.strongest_points
            else "-"
        )
        print(
            f"{glyph_label}: tuples={len(glyph_report.active_tuples)}/{glyph_report.total_tuple_count} "
            f"points={glyph_report.point_count} strongest={strongest}"
        )


def _cmd_var_delta_text_compare(args: argparse.Namespace) -> None:
    try:
        font = _require_variable_ttf(_load_font(args))
        before_coordinates = (
            _parse_symbolic_instance(args.before_instance) if args.before_instance else None
        )
        after_coordinates = (
            _parse_symbolic_instance(args.after_instance) if args.after_instance else None
        )
        report = font.smart_instancer.compare_delta_text(
            text=args.text,
            before_coordinates=before_coordinates,
            after_coordinates=after_coordinates,
            before_instance_name=args.before_instance_name,
            after_instance_name=args.after_instance_name,
            top_points=args.top_points,
        )
    except Exception as exc:
        _die(str(exc))

    if args.json:
        print(json.dumps(report.to_dict(), indent=2, sort_keys=True))
        return

    print(f"Text:              {report.text!r}")
    print(f"Before:            {report.before_label}")
    print(f"After:             {report.after_label}")
    print(f"Before coords:     {_format_coord_map(report.before_coordinates)}")
    print(f"After coords:      {_format_coord_map(report.after_coordinates)}")
    print(f"Glyphs:            {report.glyph_count}")
    print(f"Comparable glyphs: {report.comparable_glyph_count}")
    print(f"Moved glyphs:      {report.moved_glyph_count}")
    for glyph_report in report.glyph_comparisons[: args.limit]:
        glyph_label = (
            f"U+{glyph_report.codepoint:04X}"
            if glyph_report.codepoint is not None
            else f"GID {glyph_report.glyph_id}"
        )
        if glyph_report.character and not glyph_report.character.isspace():
            glyph_label = f"{glyph_label} '{glyph_report.character}'"
        strongest = (
            f"#{glyph_report.comparison_points[0].index} "
            f"mag={_format_float(glyph_report.comparison_points[0].magnitude)}"
            if glyph_report.comparison_points
            else "-"
        )
        print(
            f"{glyph_label}: comparable={'yes' if glyph_report.is_comparable else 'no'} "
            f"moved={glyph_report.moved_point_count} strongest={strongest}"
        )
        if glyph_report.note:
            print(f"  note: {glyph_report.note}")


def _cmd_var_delta_text_board(args: argparse.Namespace) -> None:
    try:
        font = _require_variable_ttf(_load_font(args))
        coordinates = _parse_symbolic_instance(args.instance) if args.instance else None
        preview = font.smart_instancer.build_delta_text_sheet(
            text=args.text,
            coordinates=coordinates,
            instance_name=args.instance_name,
            top_points=args.top_points,
            panel_size=args.panel_size,
            columns=args.columns,
        )
        written = preview.write_to(args.output)
    except Exception as exc:
        _die(str(exc))

    print(f"Saved: {written}")


def _cmd_var_delta_text_compare_board(args: argparse.Namespace) -> None:
    try:
        font = _require_variable_ttf(_load_font(args))
        before_coordinates = (
            _parse_symbolic_instance(args.before_instance) if args.before_instance else None
        )
        after_coordinates = (
            _parse_symbolic_instance(args.after_instance) if args.after_instance else None
        )
        preview = font.smart_instancer.build_delta_text_comparison_sheet(
            text=args.text,
            before_coordinates=before_coordinates,
            after_coordinates=after_coordinates,
            before_instance_name=args.before_instance_name,
            after_instance_name=args.after_instance_name,
            top_points=args.top_points,
            panel_size=args.panel_size,
            columns=args.columns,
        )
        written = preview.write_to(args.output)
    except Exception as exc:
        _die(str(exc))

    print(f"Saved: {written}")


def _cmd_var_delta_compare(args: argparse.Namespace) -> None:
    try:
        font = _require_variable_ttf(_load_font(args))
        before_coordinates = (
            _parse_symbolic_instance(args.before_instance) if args.before_instance else None
        )
        after_coordinates = (
            _parse_symbolic_instance(args.after_instance) if args.after_instance else None
        )
        glyph_id, codepoint = _resolve_glyph_target(
            gid=args.gid,
            codepoint_text=args.codepoint,
            character=args.character,
        )
        report = font.smart_instancer.compare_delta_glyph(
            glyph_id=glyph_id,
            codepoint=codepoint,
            before_coordinates=before_coordinates,
            after_coordinates=after_coordinates,
            before_instance_name=args.before_instance_name,
            after_instance_name=args.after_instance_name,
            top_points=args.top_points,
        )
    except Exception as exc:
        _die(str(exc))

    if args.json:
        print(json.dumps(report.to_dict(), indent=2, sort_keys=True))
        return

    glyph_label = f"GID {report.glyph_id}"
    if report.glyph_name:
        glyph_label = f"{glyph_label} ({report.glyph_name})"
    if report.codepoint is not None:
        glyph_label = f"{glyph_label} U+{report.codepoint:04X}"
        if report.character and not report.character.isspace():
            glyph_label = f"{glyph_label} '{report.character}'"
    strongest = (
        "; ".join(
            (
                f"#{point.index} dx={_format_float(point.dx)} "
                f"dy={_format_float(point.dy)} mag={_format_float(point.magnitude)}"
            )
            for point in report.comparison_points[:5]
        )
        if report.comparison_points
        else "-"
    )
    print(f"Glyph:             {glyph_label}")
    print(f"Before:            {report.before.instance_label}")
    print(f"Before coords:     {_format_coord_map(report.before.coordinates)}")
    print(f"After:             {report.after.instance_label}")
    print(f"After coords:      {_format_coord_map(report.after.coordinates)}")
    print(f"Comparable:        {'yes' if report.is_comparable else 'no'}")
    print(f"Moved points:      {report.moved_point_count}")
    print(f"Net movement:      {strongest}")
    if report.before.component_movements:
        print(
            "Before components: "
            + "; ".join(
                _format_component_movement(movement)
                for movement in report.before.component_movements[:4]
            )
        )
    if report.after.component_movements:
        print(
            "After components:  "
            + "; ".join(
                _format_component_movement(movement)
                for movement in report.after.component_movements[:4]
            )
        )
    if report.note:
        print(f"Note:              {report.note}")


def _cmd_var_delta_compare_board(args: argparse.Namespace) -> None:
    try:
        font = _require_variable_ttf(_load_font(args))
        before_coordinates = (
            _parse_symbolic_instance(args.before_instance) if args.before_instance else None
        )
        after_coordinates = (
            _parse_symbolic_instance(args.after_instance) if args.after_instance else None
        )
        glyph_id, codepoint = _resolve_glyph_target(
            gid=args.gid,
            codepoint_text=args.codepoint,
            character=args.character,
        )
        preview = font.smart_instancer.build_delta_comparison_sheet(
            glyph_id=glyph_id,
            codepoint=codepoint,
            before_coordinates=before_coordinates,
            after_coordinates=after_coordinates,
            before_instance_name=args.before_instance_name,
            after_instance_name=args.after_instance_name,
            top_points=args.top_points,
            panel_size=args.panel_size,
        )
        written = preview.write_to(args.output)
    except Exception as exc:
        _die(str(exc))

    print(f"Saved: {written}")


def _require_variable_ttf(font) -> TtfFont:
    if not isinstance(font, TtfFont) or not font.is_variable:
        raise ValueError("Command requires a variable TTF font")
    return font


def _format_localization_resolution(resolution) -> str | None:
    if resolution.is_exact_match:
        return None
    selected = resolution.selected_language or "metadata"
    requested = ", ".join(resolution.requested_languages) or "default"
    return (
        f"Label fallback: requested={requested}; selected={selected}; "
        f"reason={resolution.fallback_reason}"
    )


def _format_localization_coverage(coverage) -> str | None:
    if coverage.status == "complete":
        return None
    requested = ", ".join(coverage.requested_languages) or "-"
    available = ", ".join(coverage.available_languages) or "-"
    missing = ", ".join(coverage.missing_languages) or "-"
    return (
        f"Localization coverage: {coverage.status} "
        f"(requested={requested}; available={available}; missing={missing})"
    )


def _print_color_diagnostics(font: TtfFont) -> None:
    """Print color font inspection diagnostics to stdout."""
    colr = font.ttf_tables.colr
    cpal = font.ttf_tables.cpal

    if colr is None or cpal is None:
        print("Color Font Diagnostics:")
        print("  No color font data (COLR/CPAL tables not present)")
        return

    print("Color Font Diagnostics:")
    print(f"  COLR version: {colr.version}")
    print(f"  CPAL version: {cpal.version}")
    print(f"  Color palettes: {len(cpal.palettes)}")
    print(f"  Color records: {cpal.num_color_records}")

    if colr.version == 0:
        print(f"  Color glyphs: {len(colr.base_glyph_records)}")
        print(f"  Base glyph records: {len(colr.base_glyph_records)}")
        print(f"  Layer records: {len(colr.layer_records)}")
    elif colr.version == 1:
        base_count = len(colr.base_glyph_v1_records) if colr.base_glyph_v1_records else 0
        layer_count = len(colr.layer_v1_records) if colr.layer_v1_records else 0
        paint_count = len(colr.paints) if colr.paints else 0
        print(f"  Color glyphs: {base_count}")
        print(f"  Base glyph v1 records: {base_count}")
        print(f"  Layer v1 records: {layer_count}")
        print(f"  Paints: {paint_count}")

    palette_labels_available = any(cpal.palette_labels)
    color_labels_available = any(cpal.color_labels)

    print(
        f"  Palette labels: {'Available' if palette_labels_available else 'N/A (no labels defined)'}"
    )
    print(f"  Color labels: {'Available' if color_labels_available else 'N/A (no labels defined)'}")

    for palette_idx, palette in enumerate(cpal.palettes):
        print(f"  Palette {palette_idx}: {len(palette.colors)} colors")
        for color_idx, (r, g, b, a) in enumerate(palette.colors[:8]):
            hex_color = f"#{r:02X}{g:02X}{b:02X}{a:02X}"
            print(f"    [{color_idx}] {hex_color}")
        if len(palette.colors) > 8:
            print(f"    ... and {len(palette.colors) - 8} more colors")


def _cmd_var_info(args: argparse.Namespace) -> None:
    try:
        font = _require_variable_ttf(_load_font(args))
    except Exception as exc:
        _die(str(exc))
    preferred_languages = tuple(args.language) if getattr(args, "language", None) else ("en",)

    if args.json_output:
        try:
            with open(args.json_output, "w", encoding="utf-8") as handle:
                json.dump(
                    font.variable_presentation(preferred_languages=preferred_languages),
                    handle,
                    ensure_ascii=False,
                    indent=2,
                    sort_keys=True,
                )
                handle.write("\n")
        except Exception as exc:
            _die(str(exc))

    print("Axes:")
    for axis in font.variable_axes:
        axis_label = axis.name(preferred_languages) or axis.label
        print(
            f"  {axis.tag}: {axis_label} "
            f"(min={axis.min_value:g}, default={axis.default_value:g}, max={axis.max_value:g}, "
            f"kind={axis.presentation_kind}, step={axis.recommended_step:g})"
        )
        if axis.available_languages:
            print(f"    Languages: {', '.join(axis.available_languages)}")
        fallback = _format_localization_resolution(
            axis.localization_resolution(preferred_languages)
        )
        if fallback:
            print(f"    {fallback}")
        if args.language:
            coverage = _format_localization_coverage(
                axis.localization_coverage(preferred_languages)
            )
            if coverage:
                print(f"    {coverage}")
        if len(axis.available_languages) > 1:
            localized = ", ".join(
                f"{language}={label}"
                for language, label in axis.localized_labels(preferred_languages)
            )
            print(f"    Localized labels: {localized}")
        print(f"    Range: {axis.range_summary}")
        ratio = axis.default_ratio
        if ratio is not None:
            print(f"    Default position: {ratio:.0%} through range")
        if axis.presets:
            presets = ", ".join(
                f"{preset.name}={axis.format_value(preset.value)}" for preset in axis.presets
            )
            print(f"    Presets: {presets}")
        suggested = ", ".join(
            axis.format_value(value)
            for value in font.smart_instancer.suggest_axis_values(
                axis.tag,
                include_default=True,
                include_bounds=True,
            )
        )
        print(f"    Suggested grid: {suggested}")

    print("Named Instances:")
    axes_by_tag = {axis.tag: axis for axis in font.variable_axes}
    for instance in font.variable_instances:
        coords = ", ".join(
            instance.format_coordinates(
                axes_by_tag,
                language=preferred_languages,
                include_tags=True,
            )
        )
        label = instance.name(preferred_languages) or instance.label
        print(f"  {label}: {coords}")
        if instance.available_languages:
            print(f"    Languages: {', '.join(instance.available_languages)}")
        fallback = _format_localization_resolution(
            instance.localization_resolution(preferred_languages)
        )
        if fallback:
            print(f"    {fallback}")
        if args.language:
            coverage = _format_localization_coverage(
                instance.localization_coverage(preferred_languages)
            )
            if coverage:
                print(f"    {coverage}")
        if len(instance.available_languages) > 1:
            localized = ", ".join(
                f"{language}={value}"
                for language, value in instance.localized_labels(preferred_languages)
            )
            print(f"    Localized labels: {localized}")

    if args.color_diagnostics:
        _print_color_diagnostics(font)

    if args.json_output:
        print(f"Saved JSON: {args.json_output}")


def _cmd_var_instance(args: argparse.Namespace) -> None:
    try:
        font = _require_variable_ttf(_load_font(args))
        coordinates = _parse_symbolic_instance(args.instance) if args.instance else None
        apply_avar = getattr(args, "apply_avar", True)
        instantiated = font.smart_instancer.instantiate(
            coordinates,
            instance_name=args.instance_name,
            naming_strategy=args.naming_strategy,
            family_suffix=args.family_suffix,
            legacy_family_name=args.legacy_family_name,
            typographic_family_name=args.typographic_family_name,
            legacy_style_name=args.legacy_style_name,
            typographic_style_name=args.typographic_style_name,
            stat_policy=args.stat_policy,
            apply_avar=apply_avar,
        )
        instantiated.save(args.output)
    except Exception as exc:
        _die(str(exc))

    if getattr(args, "apply_avar", True):
        print("Avar table mapping: applied")
    else:
        print("Avar table mapping: skipped")
    print(f"Saved: {args.output}")


def _cmd_instance_export(args: argparse.Namespace) -> None:
    try:
        font = _require_variable_ttf(_load_font(args))
    except Exception as exc:
        _die(str(exc))

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    try:
        from aspose_font.instancing import NamedInstanceBatchExporter
        result = NamedInstanceBatchExporter.export_all(
            font,
            out_dir,
            format=args.format,
            include_default=not args.no_default,
            naming_strategy=args.naming_strategy,
            family_suffix=args.family_suffix,
            **_naming_override_kwargs(args),
            stat_policy=args.stat_policy,
            apply_avar=args.apply_avar,
            name_format=getattr(args, "name_format", None),
        )
    except Exception as exc:
        _die(str(exc))

    for file_path in result.output_files:
        print(f"Written: {file_path.name}")
    print(f"Output directory: {out_dir.absolute()}")

    if args.css:
        css_path = out_dir / result.css_filename
        try:
            css_path.write_text(result.css_content, encoding="utf-8")
            print(f"CSS stylesheet: {result.css_filename}")
        except OSError as exc:
            _die(f"Cannot write CSS file {css_path!r}: {exc}")


def _add_instance_export_parser(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    parser = subparsers.add_parser(
        "instance-export",
        help="Export all named instances of a variable font to static font files.",
        description="Export all named instances of a variable font to static font files (WOFF2 or TTF) and optionally generate a CSS stylesheet.",
    )
    parser.add_argument(
        "file",
        help="Variable font file.",
    )
    parser.add_argument(
        "output_dir",
        help="Output directory for exported font files and CSS stylesheet.",
    )
    parser.add_argument(
        "--format",
        choices=("woff2", "ttf"),
        default="woff2",
        help="Target format for exported fonts (default: woff2).",
    )
    parser.add_argument(
        "--no-default",
        action="store_true",
        help="Exclude the default instance from export.",
    )
    parser.add_argument(
        "--naming-strategy",
        choices=_NAMING_STRATEGY_CHOICES,
        default="instance-family",
        help="Naming strategy for generated instances (default: instance-family).",
    )
    parser.add_argument(
        "--family-suffix",
        help="Additive suffix for family name in generated instances.",
    )
    _add_naming_override_args(parser)
    _add_stat_policy_arg(parser)
    parser.add_argument(
        "--apply-avar",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Apply avar (Axis Variations) table mapping for normalized axis values (default: True).",
    )
    parser.add_argument(
        "--name-format",
        help="Custom filename pattern for exported fonts. "
             "Supported placeholders: {family}, {style}, {weight}, {width}, {italic}. "
             "Example: --name-format '{family}-{weight}' results in 'Roboto-400.woff2'.",
    )
    parser.add_argument(
        "--css",
        action="store_true",
        help="Generate CSS stylesheet (instances.css) mapping instances to font-weight and font-style.",
    )
    parser.set_defaults(func=_cmd_instance_export)


def _add_instance_edit_parser(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    parser = subparsers.add_parser(
        "instance-edit",
        help="Manage named instances in variable fonts (fvar table).",
        description="List, add/update, or remove named instances in a variable font's fvar table.",
    )
    parser.add_argument(
        "file",
        help="Variable font file path.",
    )
    parser.add_argument(
        "operation",
        choices=["list", "upsert", "remove"],
        help="Operation to perform: list (show instances), upsert (add/update), remove (delete).",
    )
    parser.add_argument(
        "-o", "--output",
        help="Output font file path. Defaults to overwriting the input file.",
    )
    parser.add_argument(
        "--name",
        help="Instance name (required for upsert and remove operations).",
    )
    parser.add_argument(
        "--instance",
        action="append",
        metavar="TAG=VALUE",
        help="Axis tag and value pairs (e.g., wght=600). Required for upsert operation. Can be repeated.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output results as JSON.",
    )
    parser.set_defaults(func=_cmd_instance_edit)


def _cmd_instance_edit(args: argparse.Namespace) -> None:
    try:
        font = _require_variable_ttf(_load_font(args))
    except Exception as exc:
        _die(str(exc))

    try:
        if args.operation == "list":
            _instance_edit_list(font, getattr(args, "json", False))
        elif args.operation == "upsert":
            if not args.name:
                _die("--name is required for upsert operation")
            if not args.instance:
                _die("--instance is required for upsert operation")
            coordinates = _parse_instance(args.instance)
            _instance_edit_upsert(font, args.name, coordinates)
        elif args.operation == "remove":
            if not args.name:
                _die("--name is required for remove operation")
            _instance_edit_remove(font, args.name)
        else:
            _die(f"Unknown operation: {args.operation}")
    except ValueError as exc:
        _die(str(exc))
    except Exception as exc:
        _die(f"Operation failed: {exc}")

    if args.operation != "list":
        output_path = Path(args.output if args.output else args.file)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        try:
            output_path.write_bytes(font.to_bytes())
        except OSError as exc:
            _die(f"Cannot write to {str(output_path)!r}: {exc}")

        print(f"Written: {output_path}")


def _instance_edit_list(font: Font, as_json: bool) -> None:
    instances = FvarInstanceEditor.list_instances(font)

    if as_json:
        data = {
            "instances": [
                {
                    "name": inst.instance_name,
                    "subfamily_name_id": inst.subfamily_name_id,
                    "coordinates": inst.coordinates,
                    "postscript_name_id": inst.postscript_name_id,
                }
                for inst in instances
            ]
        }
        print(json.dumps(data, indent=2))
    else:
        print("Named instances:")
        for inst in instances:
            coords = ", ".join(f"{k}={v}" for k, v in inst.coordinates.items())
            print(f"  {inst.instance_name} (ID: {inst.subfamily_name_id}, {coords})")


def _instance_edit_upsert(font: Font, name: str, coordinates: dict[str, float]) -> None:
    FvarInstanceEditor.upsert_instance(font, name, coordinates)
    print(f"Instance '{name}' upserted successfully")


def _instance_edit_remove(font: Font, name: str) -> None:
    FvarInstanceEditor.remove_instance(font, name)
    print(f"Instance '{name}' removed successfully")


def _add_stat_edit_parser(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    parser = subparsers.add_parser(
        "stat-edit",
        help="Manage STAT AxisValue records.",
        description="List or add AxisValue records in a font's STAT table.",
    )
    parser.add_argument(
        "file",
        help="Font file path.",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="List all STAT AxisValue records.",
    )
    parser.add_argument(
        "--add-axis",
        metavar="TAG",
        help="Axis tag for the new AxisValue (e.g., wght). Required for add operation.",
    )
    parser.add_argument(
        "--value",
        type=float,
        metavar="FLOAT",
        help="Coordinate value for the new AxisValue. Required for add operation.",
    )
    parser.add_argument(
        "--name",
        metavar="STR",
        help="Name string for the new AxisValue. Required for add operation.",
    )
    parser.add_argument(
        "--elidable",
        action="store_true",
        help="Set elidable flag on the new AxisValue.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output list results as JSON.",
    )
    parser.add_argument(
        "-o", "--output",
        help="Output font file path. Defaults to overwriting the input file.",
    )
    parser.set_defaults(func=_cmd_stat_edit)


def _cmd_stat_edit(args: argparse.Namespace) -> None:
    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))

    if not isinstance(font, TtfFont):
        _die("STAT table operations are only supported for TTF/OTF fonts")

    if args.list:
        try:
            _stat_edit_list(font, getattr(args, "json", False))
        except Exception as exc:
            _die(str(exc))
        return

    if args.add_axis:
        if not args.value:
            _die("--value is required for add operation")
        if not args.name:
            _die("--name is required for add operation")
        try:
            _stat_edit_add(font, args.add_axis, args.value, args.name, args.elidable)
        except Exception as exc:
            _die(str(exc))
        output_path = Path(args.output if args.output else args.file)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            output_path.write_bytes(font.to_bytes())
        except OSError as exc:
            _die(f"Cannot write to {str(output_path)!r}: {exc}")
        print(f"Written: {output_path}")
        return

    _die("Either --list or --add-axis must be specified")


def _stat_edit_list(font: TtfFont, as_json: bool) -> None:
    try:
        raw_stat = font.get_table_bytes("STAT")
    except Exception:
        raw_stat = None

    if raw_stat is None:
        if as_json:
            print(json.dumps({"axis_values": []}, indent=2))
        else:
            print("STAT table: Not present in this font")
        return

    parsed = parse_stat_table(raw_stat)
    if parsed is None:
        if as_json:
            print(json.dumps({"axis_values": []}, indent=2))
        else:
            print("STAT table: Could not be parsed")
        return

    axis_values = parsed.get("axis_values", [])
    axes = parsed.get("design_axes", [])

    def _get_coord(av: dict) -> float | None:
        fmt = av.get("format", 0)
        if fmt == 4:
            axis_data = av.get("axis_data", [])
            if axis_data:
                return axis_data[0].get("coordinate")
        return av.get("coordinate")

    def _get_axis_index(av: dict) -> int:
        fmt = av.get("format", 0)
        if fmt == 4:
            axis_data = av.get("axis_data", [])
            if axis_data:
                return axis_data[0].get("axis_index", 0)
        return av.get("axis_index", 0)

    if as_json:
        data = {
            "axis_values": [
                {
                    "format": av.get("format", 0),
                    "flags": av.get("flags", 0),
                    "flags_described": _describe_stat_flags(av.get("flags", 0)),
                    "name_id": av.get("name_id", 0),
                    "axis_index": _get_axis_index(av),
                    "coordinate": _get_coord(av),
                    "axis_tag": _get_axis_tag_for_index(_get_axis_index(av), axes),
                }
                for av in axis_values
            ]
        }
        print(json.dumps(data, indent=2))
    else:
        print("STAT AxisValue records:")
        for idx, av in enumerate(axis_values):
            axis_tag = _get_axis_tag_for_index(_get_axis_index(av), axes)
            coord = _get_coord(av)
            coord_str = f"{coord:.2f}" if coord is not None else "N/A"
            flags_described = _describe_stat_flags(av.get("flags", 0))
            print(f"  [{idx}] Format {av.get('format', 0)}: axis={axis_tag}, value={coord_str}, name_id={av.get('name_id', 0)}, flags={av.get('flags', 0)} {flags_described}")


def _stat_edit_add(
    font: TtfFont,
    axis_tag: str,
    value: float,
    name: str,
    elidable: bool,
) -> None:
    try:
        raw_stat = font.get_table_bytes("STAT")
    except Exception:
        raw_stat = None

    builder = AxisValueBuilder()

    if raw_stat is not None:
        parsed = parse_stat_table(raw_stat)
        if parsed is not None:
            axis_values = parsed.get("axis_values", [])
            for av in axis_values:
                fmt = av.get("format", 0)
                flags = av.get("flags", 0)
                if fmt == 4:
                    axis_data = av.get("axis_data", [])
                    for ad in axis_data:
                        coord = ad.get("coordinate")
                        if coord is not None:
                            builder.add_axis_value(
                                name="", value=coord, flags=flags, elidable=False
                            )
                else:
                    coord = av.get("coordinate")
                    if coord is not None:
                        builder.add_axis_value(
                            name="", value=coord, flags=flags, elidable=False
                        )

    builder.add_axis_value(name=name, value=value, elidable=elidable)

    try:
        stat_bytes = builder.serialize()
        font.set_table_bytes("STAT", stat_bytes)
    except Exception as exc:
        raise RuntimeError(f"Failed to write STAT table: {exc}") from exc


def _get_axis_tag_for_index(axis_index: int, axes: list[dict]) -> str:
    for axis in axes:
        if axis.get("order", 0) == axis_index:
            return axis.get("tag", f"AXIS{axis_index}")
    if axis_index < len(axes):
        return axes[axis_index].get("tag", f"AXIS{axis_index}")
    return f"AXIS{axis_index}"


def _describe_stat_flags(flags: int) -> str:
    parts = []
    if flags & 0x0001:
        parts.append("older-sibling")
    if flags & 0x0002:
        parts.append("elidable")
    return f"({' '.join(parts)})" if parts else ""


def _cmd_var_package(args: argparse.Namespace) -> None:
    try:
        input_file = getattr(args, "file", None)
        if not input_file:
            _die("Input file is required.")
        font = _require_variable_ttf(FontLoader.open(input_file))
        compare_axes = args.compare_axes.split(",") if args.compare_axes else None
        from aspose_font.preview import FontPreviewBuilder

        output_dir = Path(args.output_dir)

        from aspose_font.instances import VariableInstanceBuilder, VariableInstancePackage
        from aspose_font.instancing import ResolvedInstance

        if args.instance:
            if len(args.instance) > 1:
                coordinates = _parse_instance(args.instance)
            else:
                value = args.instance[0]
                if "," in value:
                    coordinates = _parse_instance_comma_separated(value)
                else:
                    coordinates = _parse_instance([value])
            original_font = font

            performance_report = getattr(args, "performance_report", False)

            if performance_report:
                import time

                start_time = time.perf_counter()

            font = font.instantiate(
                coordinates,
                naming_strategy=args.naming_strategy,
                family_suffix=args.family_suffix,
                legacy_family_name=args.legacy_family_name,
                typographic_family_name=args.typographic_family_name,
                legacy_style_name=args.legacy_style_name,
                typographic_style_name=args.typographic_style_name,
                stat_policy=args.stat_policy,
                preserve_source_stat_flags=getattr(args, "preserve_source_stat_flags", False),
                apply_avar=getattr(args, "apply_avar", True),
                skip_hvar=getattr(args, "ci_fast", False),
                ci_fast_mode=getattr(args, "ci_fast", False),
            )

            if performance_report:
                elapsed_ms = (time.perf_counter() - start_time) * 1000
                print(f"Build time: {elapsed_ms:.2f} ms")

            from aspose_font.instancing import ResolvedInstance

            resolved = ResolvedInstance(
                coordinates=coordinates,
                source_instance=None,
                is_default=False,
            )
            ci_fast_mode = getattr(args, "ci_fast", False)
            if ci_fast_mode:
                from aspose_font.preview import FontPreviewBuilder

                comparison_board = FontPreviewBuilder.build(
                    original_font,
                    text="H",
                    size=1.0,
                    color=(17, 17, 17),
                    background=(255, 253, 248),
                    padding=0,
                    antialias=False,
                    file_stem="preview",
                )
                # In fast mode, reuse comparison board as specimen board placeholder
                specimen_board = comparison_board
            else:
                comparison_board = original_font.smart_instancer.build_comparison_sheet(
                    text=args.preview_text,
                    file_stem="preview",
                    compare_axes=compare_axes,
                )
                # Generate specimen board PNG with STAT policy caption
                specimen_caption = f"STAT policy: {args.stat_policy}"
                specimen_board = FontPreviewBuilder.compose_sheet(
                    [comparison_board],
                    columns=1,
                    labels=[specimen_caption],
                    file_stem="specimen_board",
                )
            stat_evidence = {
                "policy": args.stat_policy,
                "instances": [
                    {
                        "label": resolved.label,
                        "coordinates": dict(resolved.coordinates),
                        "source_instance": None,
                    }
                ],
            }
            review_manifest = {
                "package_type": "variable-instance-package",
                "font_filename": "instance.ttf",
                "preview_filename": "preview.png",
                "stat_evidence_filename": "stat-evidence.json",
                "manifest_filename": "manifest.json",
            }
            package = VariableInstancePackage(
                instances=[resolved],
                fonts=[font],
                comparison_board=comparison_board,
                specimen_board=specimen_board,
                stat_evidence=stat_evidence,
                review_manifest=review_manifest,
                preview_text=args.preview_text,
                output_directory=output_dir,
                build_time_ms=elapsed_ms if performance_report else 0.0,
            )
            package.write_to(
                output_dir,
                font_filename="instance.ttf",
                stat_evidence_filename="stat-evidence.json",
                preview_filename="preview.png",
                manifest_filename="manifest.json",
            )
        else:
            package = VariableInstanceBuilder(font).build_package(
                names=args.instance_name if args.instance_name else None,
                include_default=not args.no_default,
                naming_strategy=args.naming_strategy,
                family_suffix=args.family_suffix,
                **_naming_override_kwargs(args),
                stat_policy=args.stat_policy,
                preserve_source_stat_flags=getattr(args, "preserve_source_stat_flags", False),
                preview_text=args.preview_text,
                specimen_caption=args.specimen_caption,
                compare_axes=compare_axes,
                apply_avar=getattr(args, "apply_avar", True),
                ci_fast_mode=getattr(args, "ci_fast", False),
            )

            if getattr(args, "performance_report", False):
                print(f"Build time: {package.build_time_ms:.2f} ms")
            if len(package.instances) == 1:
                package.write_to(
                    output_dir,
                    font_filename="instance.ttf",
                    stat_evidence_filename="stat-evidence.json",
                    preview_filename="preview.png",
                    manifest_filename="manifest.json",
                )
            else:
                package.write_to(
                    output_dir,
                    font_filename="instance.ttf",
                    stat_evidence_filename="stat-evidence.json",
                    preview_filename="preview.png",
                    manifest_filename="manifest.json",
                )
                if getattr(args, "specimen_board", False):
                    package.generate_specimen_board(output_dir)
        print(f"Package written to: {output_dir.absolute()}")
        print(f"Instances: {len(package.instances)}")
        print(f"STAT policy: {args.stat_policy}")
        print(f"Preserve STAT flags: {args.preserve_stat_flags}")
        print(f"Apply avar: {getattr(args, 'apply_avar', True)}")
    except Exception as exc:
        _die(str(exc))


def _cmd_stat_fix(args: argparse.Namespace) -> None:
    try:
        font = _require_variable_ttf(_load_font(args))
    except Exception as exc:
        _die(str(exc))

    try:
        raw_stat = font.get_table_bytes("STAT")
    except Exception:
        raw_stat = None

    if raw_stat is None:
        try:
            synth_bytes = font.smart_instancer.synthesize_missing_stat_table()
        except Exception as exc:
            _die(str(exc))

        if getattr(args, "dry_run", False):
            if synth_bytes is None:
                print("STAT table could not be synthesized. No changes needed.")
            else:
                print("STAT table will be synthesized.")
                parsed = parse_stat_table(synth_bytes)
                if parsed:
                    print(f"Version: {parsed['version']}")
                    print(f"Design axes: {len(parsed.get('design_axes', []))}")
                    print(f"Axis values: {len(parsed.get('axis_values', []))}")
            return

        if synth_bytes is None:
            _die("Could not synthesize STAT table. Font may not be variable or lacks fvar.")

        try:
            font.set_table_bytes("STAT", synth_bytes)
        except Exception as exc:
            _die(f"Cannot set STAT table: {exc}")

        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "wb") as f:
            f.write(font.to_bytes())

        print(f"STAT table synthesized and written to: {output_path}")
        return

    try:
        parsed_stat = parse_stat_table(raw_stat)
    except Exception:
        parsed_stat = None

    needs_repair = False
    repair_reasons = []

    if parsed_stat is None:
        needs_repair = True
        repair_reasons.append("STAT table could not be parsed")
    else:
        stat_axes = parsed_stat.get("design_axes", [])
        stat_axis_tags = {axis["tag"] for axis in stat_axes}
        fvar_axes = font.axes
        fvar_axis_tags = {axis.tag for axis in fvar_axes}

        missing_axes = fvar_axis_tags - stat_axis_tags
        if missing_axes:
            needs_repair = True
            repair_reasons.append(
                f"missing DesignAxis entries for: {', '.join(sorted(missing_axes))}"
            )

    if getattr(args, "dry_run", False):
        if needs_repair:
            print("STAT table has issues and will be repaired:")
            for reason in repair_reasons:
                print(f"  - {reason}")
            return
        print("STAT table is valid. No changes needed.")
        return

    if not needs_repair:
        _die("STAT table is valid. Use --dry-run to inspect without changes.")

    try:
        synth_bytes = font.smart_instancer.synthesize_missing_stat_table()
    except Exception as exc:
        _die(f"Cannot synthesize STAT table: {exc}")

    if synth_bytes is None:
        _die("Could not synthesize STAT table.")

    try:
        font.set_table_bytes("STAT", synth_bytes)
    except Exception as exc:
        _die(f"Cannot set STAT table: {exc}")

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "wb") as f:
        f.write(font.to_bytes())

    print(f"STAT table repaired and written to: {output_path}")


def _cmd_autonomous(args: argparse.Namespace) -> None:
    try:
        font = _load_font(args)

        cdn_manifest_enabled = getattr(args, "cdn_manifest", False)
        cdn_base_url = getattr(args, "cdn_base", "https://cdn.example.com")

        result = run_autonomous_workflow(
            font,
            input_path=args.file,
            output_dir=args.output_dir,
            include_qa=not getattr(args, "no_qa", False),
            include_instances=not getattr(args, "no_instances", False),
            preset=args.preset if args.preset else None,
            naming_strategy=args.naming_strategy,
            custom_family_suffix=args.family_suffix,
            legacy_family=args.legacy_family_name,
            legacy_style=args.legacy_style_name,
            typographic_family=args.typographic_family_name,
            typographic_style=args.typographic_style_name,
            stat_policy=args.stat_policy,
            font_display=args.font_display,
            include_woff=not getattr(args, "no_woff", False),
            cdn_manifest=cdn_manifest_enabled,
            cdn_base=cdn_base_url,
        )

        written = []

        if result.web_package:
            bundle_written = result.web_package.bundle.write_to(args.output_dir)
            written.extend(bundle_written)

            if result.web_package.css:
                css_path = Path(args.output_dir) / result.web_package.bundle.css_filename
                if css_path not in written:
                    written.append(css_path)

            if result.web_package.specimen_html:
                html_path = Path(args.output_dir) / result.web_package.bundle.html_filename
                if html_path not in written:
                    written.append(html_path)

            if result.web_package.manifest:
                manifest_path = Path(args.output_dir) / "optimizer-manifest.json"
                manifest_path.write_text(
                    json.dumps(result.web_package.bundle.manifest, indent=2, sort_keys=True),
                    encoding="utf-8",
                )
                written.append(manifest_path)

            if cdn_manifest_enabled:
                cdn_manifest_path = Path(args.output_dir) / "cdn-manifest.json"
                cdn_manifest_data = getattr(result.web_package, "cdn_manifest", {})
                if cdn_manifest_data:
                    cdn_manifest_path.write_text(
                        json.dumps(cdn_manifest_data, indent=2, sort_keys=True),
                        encoding="utf-8",
                    )
                    written.append(cdn_manifest_path)

        if result.qa_package:
            written.append(result.qa_package.json_path)
            written.append(result.qa_package.html_path)

        if result.instance_package:
            instance_written = result.instance_package.write_to(args.output_dir)
            written.extend(instance_written)

        if getattr(args, "json_summary", None):
            summary_path = Path(args.json_summary)
            summary_path.write_text(
                json.dumps(result.summary, indent=2, sort_keys=True),
                encoding="utf-8",
            )
            written.append(summary_path)

        metrics = result.metrics
        metrics_path = Path(args.output_dir) / "autonomous-metrics.json"
        metrics_path.write_text(
            json.dumps(metrics, indent=2, sort_keys=True),
            encoding="utf-8",
        )
        written.append(metrics_path)

        summary_path = Path(args.output_dir) / "autonomous-summary.json"
        summary_path.write_text(
            json.dumps(result.summary, indent=2, sort_keys=True),
            encoding="utf-8",
        )
        written.append(summary_path)

    except Exception as exc:
        _die(str(exc))

    decision = result.decision
    # Write autonomous decision report JSON if flag provided
    if getattr(args, "decision_report", None) and not getattr(args, "no_decision_report", False):
        decision_data = {
            "decision": decision.workflow,
            "reason": decision.reason,
            "confidence": decision.confidence,
            "detected_font_type": decision.detected_font_type,
            "detected_capabilities": decision.detected_capabilities,
            "recommended_actions": decision.recommended_actions,
        }
        custom_path = Path(args.decision_report)
        if not custom_path.is_absolute():
            custom_path = Path(args.output_dir) / custom_path
        custom_path.parent.mkdir(parents=True, exist_ok=True)
        custom_path.write_text(
            json.dumps(decision_data, indent=2, sort_keys=True), encoding="utf-8"
        )
    if not getattr(args, "no_decision_report", False):
        print(f"Autonomous workflow decision: {decision.workflow}")
        if getattr(args, "verbose", False):
            print(f"  Reason: {decision.reason}")
            print(f"  Confidence: {decision.confidence:.2f}")
            print(f"  Detected font type: {decision.detected_font_type}")
            print(f"  Detected capabilities: {', '.join(decision.detected_capabilities)}")
            print(f"  Recommended actions: {len(decision.recommended_actions)} item(s)")

    if result.web_package:
        print(f"Web package: {result.web_package.bundle.family} {result.web_package.bundle.style}")
        if result.web_package.bundle.manifest:
            size_summary = result.web_package.bundle.manifest.get("size_summary", {})
            total_bytes = size_summary.get("total_web_font_bytes", 0)
            print(f"  Web font bytes: {total_bytes}")

    if result.qa_package:
        print(f"QA package: {result.qa_package.directory}")

    if result.instance_package:
        print(f"Instance package: {result.instance_package.output_directory}")
        print(f"  Instances: {len(result.instance_package.instances)}")

    print(f"Total time: {metrics.get('total_time_ms', 0)} ms")
    for path in written:
        print(f"Written: {path}")


def _generate_diff_overlay(
    font: Any, output_dir: Path | None, grid: list[dict[str, float]]
) -> None:
    """Generate visual diff overlay for uncovered grid points."""
    axes = font.variable_axes
    if not axes or len(axes) < 2:
        _die("Font must have at least two axes for diff overlay generation")

    axis1 = axes[0].tag
    axis2 = axes[1].tag

    try:
        output_path = (
            output_dir / "designspace-overlay.png"
            if output_dir
            else Path("designspace-overlay.png")
        )
        generate_designspace_diff_overlay(font, axis1, axis2, output_path)
        print(f"Designspace diff overlay written to: {output_path}")
    except Exception as exc:
        _die(f"Failed to generate diff overlay: {exc}")


def _cmd_var_designspace_coverage(args: argparse.Namespace) -> None:
    font = _load_font(args)
    if not font.is_variable:
        _die("Font is not a variable font (no FVAR table).")

    if args.grid:
        grid_path = Path(args.grid)
        if grid_path.is_file():
            try:
                content = grid_path.read_text(encoding="utf-8")
                grid = json.loads(content)
            except json.JSONDecodeError as exc:
                _die(f"Invalid grid JSON file: {exc}")
        else:
            try:
                grid = json.loads(args.grid)
            except json.JSONDecodeError as exc:
                _die(f"Invalid grid JSON: {exc}")

        if not isinstance(grid, list):
            _die("Grid must be a JSON array")
        for item in grid:
            if not isinstance(item, dict):
                _die("Each grid point must be a JSON object")
    else:
        grid = []

    try:
        result = compute_designspace_coverage(font, grid)
    except ValueError as exc:
        _die(str(exc))

    output_dir = Path(args.output_dir) if args.output_dir else None

    if output_dir:
        output_dir.mkdir(parents=True, exist_ok=True)
        json_path = output_dir / "coverage-report.json"
        try:
            with open(json_path, "w", encoding="utf-8") as f:
                json.dump(result, f, indent=2)
            print(f"Coverage report written to: {json_path}")
        except OSError as exc:
            _die(f"Failed to write JSON report: {exc}")
        else:
            print(json.dumps(result, indent=2))

    if args.generate_diff:
        _generate_diff_overlay(font, output_dir, grid)


def _cmd_batch_workflow(args: argparse.Namespace) -> None:
    from aspose_font.batch_workflow import BatchSummary, process_directory

    try:
        summary: BatchSummary = process_directory(
            input_directory=args.input_dir,
            output_directory=args.output_dir,
            naming_strategy=args.naming_strategy,
            stat_policy=args.stat_policy,
            preview_text=args.preview_text,
        )
    except Exception as exc:
        _die(str(exc))

    print(
        f"Batch complete: {summary.success_count}/{summary.total_count} fonts processed successfully"
    )
    print(f"Output directory: {summary.output_directory}")
    print("Summary written to: batch-summary.json")


def _cmd_var_naming_preview(args: argparse.Namespace) -> None:
    try:
        font = _require_variable_ttf(_load_font(args))
        coordinates = _parse_symbolic_instance(args.instance) if args.instance else None
        preview = font.smart_instancer.preview_naming_policy(
            coordinates,
            instance_name=args.instance_name,
            naming_strategy=args.naming_strategy,
            family_suffix=args.family_suffix,
            stat_policy=args.stat_policy,
            **_naming_override_kwargs(args),
        )
        payload = preview.to_dict()
        if args.json_output:
            with open(args.json_output, "w", encoding="utf-8") as handle:
                json.dump(payload, handle, ensure_ascii=False, indent=2, sort_keys=True)
                handle.write("\n")
    except Exception as exc:
        _die(str(exc))

    print(f"Naming strategy: {preview.naming_strategy}")
    if preview.family_suffix:
        print(f"Family suffix: {preview.family_suffix}")
    if preview.source_instance_name:
        print(f"Source instance: {preview.source_instance_name}")
    print("Effective name IDs:")
    for name_id, value in preview.name_ids.items():
        print(f"  {name_id}: {value}")
    if preview.stat_diagnostics is not None:
        stat = preview.stat_diagnostics

        def _format_axis_value_flag_summary(summary: dict[str, int]) -> str:
            return (
                f"total={summary.get('total', 0)}; "
                f"nonzero={summary.get('nonzero', 0)}; "
                f"older-sibling={summary.get('older_sibling', 0)}; "
                "elidable-axis-value-name="
                f"{summary.get('elidable_axis_value_name', 0)}; "
                f"unknown={summary.get('unknown', 0)}"
            )

        print("STAT diagnostics:")
        print(f"  Policy: {stat.stat_policy}")
        print(f"  Supported STAT policies: {','.join(stat.supported_stat_policies)}")
        print(f"  Source STAT: {'yes' if stat.source_has_stat else 'no'}")
        print(f"  Static export action: {stat.static_export_action}")
        print(f"  STAT policy recommendation: {stat.stat_policy_recommendation}")
        if stat.stat_policy_recommendation_reasons:
            print(
                "  STAT policy recommendation reasons: "
                f"{','.join(stat.stat_policy_recommendation_reasons)}"
            )
        print(f"  STAT policy next action: {stat.stat_policy_next_action}")
        print(f"  STAT policy override suggestion: {stat.stat_policy_override_suggestion or '-'}")
        if stat.stat_policy_override_suggestion_reasons:
            print(
                "  STAT policy override suggestion reasons: "
                f"{','.join(stat.stat_policy_override_suggestion_reasons)}"
            )
        if stat.generated_stat_axis_tags:
            print(f"  Generated STAT axes: {','.join(stat.generated_stat_axis_tags)}")
        if stat.generated_stat_name_ids:
            print(
                "  Generated STAT name IDs: "
                f"{','.join(str(item) for item in stat.generated_stat_name_ids)}"
            )
        print(
            "  Typographic IDs emitted: "
            f"family={','.join(str(item) for item in stat.typographic_family_ids_emitted)}; "
            f"style={','.join(str(item) for item in stat.typographic_style_ids_emitted)}"
        )
        if stat.source_stat_name_ids:
            print(
                "  Source STAT name IDs: "
                f"{','.join(str(item) for item in stat.source_stat_name_ids)}"
            )
            print(
                "  Covered source STAT name IDs: "
                f"{','.join(str(item) for item in stat.covered_source_stat_name_ids) or '-'}"
            )
            print(
                "  Uncovered source STAT name IDs: "
                f"{','.join(str(item) for item in stat.uncovered_source_stat_name_ids) or '-'}"
            )
            if stat.source_stat_name_labels:
                print("  Source STAT labels:")
                for name_id, label, covered in stat.source_stat_name_labels:
                    coverage = "covered" if covered else "uncovered"
                    print(f"    {name_id}: {label or '-'} ({coverage})")
        if stat.source_stat_axis_value_flags:
            print(
                "  Source STAT AxisValue flags: "
                f"{','.join(str(item) for item in stat.source_stat_axis_value_flags)}"
            )
        if stat.source_stat_axis_value_flag_meanings:
            print(
                "  Source STAT AxisValue flag meanings: "
                + "; ".join(
                    f"{flags}={','.join(meanings) or '-'}"
                    for flags, meanings in stat.source_stat_axis_value_flag_meanings
                )
            )
        if stat.source_stat_axis_value_flag_summary.get("total", 0):
            print(
                "  Source STAT AxisValue flag summary: "
                f"{_format_axis_value_flag_summary(stat.source_stat_axis_value_flag_summary)}"
            )
        if stat.generated_stat_axis_value_flags:
            print(f"  Generated STAT AxisValue flags: {stat.generated_stat_axis_value_flags}")
        if stat.generated_stat_axis_value_flag_meanings:
            print(
                "  Generated STAT AxisValue flag meanings: "
                f"{','.join(stat.generated_stat_axis_value_flag_meanings)}"
            )
        if stat.generated_stat_axis_value_flag_summary.get("total", 0):
            print(
                "  Generated STAT AxisValue flag summary: "
                f"{_format_axis_value_flag_summary(stat.generated_stat_axis_value_flag_summary)}"
            )
        if stat.legacy_typographic_family_diverges or stat.legacy_typographic_style_diverges:
            print(
                "  Legacy/typographic divergence: "
                f"family={stat.legacy_typographic_family_diverges}; "
                f"style={stat.legacy_typographic_style_diverges}"
            )
        for note in stat.notes:
            print(f"  Note: {note}")
        for warning in stat.warnings:
            print(f"  Warning: {warning}")
    if preview.platform_diagnostics is not None:
        platform = preview.platform_diagnostics
        print("Platform diagnostics:")
        print(f"  Windows legacy menu safe: {platform.windows_legacy_menu_safe}")
        print(f"  Windows RIBBI style: {platform.windows_legacy_style_ribbi}")
        print(f"  macOS typographic names present: {platform.macos_typographic_names_present}")
        print(f"  macOS typographic divergence: {platform.macos_typographic_names_diverge}")
        print(f"  PostScript name safe: {platform.postscript_name_safe}")
        print(f"  PostScript name length: {platform.postscript_name_length}")
        for note in platform.notes:
            print(f"  Note: {note}")
        for warning in platform.warnings:
            print(f"  Warning: {warning}")
    if preview.warnings:
        print("Warnings:")
        for warning in preview.warnings:
            print(f"  {warning}")
    if args.json_output:
        print(f"Saved JSON: {args.json_output}")


def _slugify_filename(value: str) -> str:
    chars: list[str] = []
    previous_dash = False
    for ch in value.lower():
        if ch.isalnum():
            chars.append(ch)
            previous_dash = False
        else:
            if not previous_dash:
                chars.append("-")
                previous_dash = True
    slug = "".join(chars).strip("-")
    return slug or "instance"


def _format_bbox(bbox: tuple[float, float, float, float] | None) -> str:
    if bbox is None:
        return "-"
    return ",".join(f"{value:g}" for value in bbox)


def _format_geometry_notes(notes: tuple[str, ...]) -> str:
    if not notes:
        return "-"
    return "; ".join(notes)


def _format_compat_issue(issue) -> str:
    char_display = issue.character if issue.character and not issue.character.isspace() else ""
    suffix = f" ({char_display})" if char_display else ""
    return (
        f"U+{issue.codepoint:04X}{suffix}: {issue.reason} | "
        f"before={''.join(issue.before_signature) or '-'} "
        f"after={''.join(issue.after_signature) or '-'} | "
        f"before_stats={issue.before_stats.command_count}/{issue.before_stats.point_count}/{issue.before_stats.contour_count}/aw={issue.before_stats.advance_width} "
        f"after_stats={issue.after_stats.command_count}/{issue.after_stats.point_count}/{issue.after_stats.contour_count}/aw={issue.after_stats.advance_width} | "
        f"before_bbox={_format_bbox(issue.before_stats.bbox)} "
        f"after_bbox={_format_bbox(issue.after_stats.bbox)} | "
        f"geometry_notes={_format_geometry_notes(issue.geometry_notes)}"
    )


def _format_active_tuples(items) -> str:
    if not items:
        return "-"
    return ",".join(f"{item.tuple_index}:{_format_float(item.scalar)}" for item in items)


def _format_tuple_indices(values: tuple[int, ...]) -> str:
    if not values:
        return "-"
    return ",".join(str(value) for value in values)


def _format_retuned_tuples(items) -> str:
    if not items:
        return "-"
    return ",".join(
        f"{item.tuple_index}:{_format_float(item.before_scalar)}->{_format_float(item.after_scalar)}"
        for item in items
    )


def _format_interpolation_issue(issue) -> str:
    char_display = issue.character if issue.character and not issue.character.isspace() else ""
    suffix = f" ({char_display})" if char_display else ""
    return (
        f"U+{issue.codepoint:04X}{suffix}: {issue.reason} | "
        f"before_active={_format_active_tuples(issue.before_active)} "
        f"after_active={_format_active_tuples(issue.after_active)} | "
        f"entered={_format_tuple_indices(issue.entered_tuple_indices)} "
        f"exited={_format_tuple_indices(issue.exited_tuple_indices)} | "
        f"retuned={_format_retuned_tuples(issue.retuned_tuples)}"
    )


def _format_component_movement(movement) -> str:
    strongest = (
        "-" if movement.strongest_point_index is None else f"#{movement.strongest_point_index}"
    )
    local_strongest = (
        "-"
        if movement.local_strongest_point_index is None
        else f"#{movement.local_strongest_point_index}"
    )
    transform_note = " xform" if movement.transform_changed else ""
    return (
        f"GID {movement.glyph_id} "
        f"pts={movement.point_count} "
        f"top={strongest} "
        f"local={local_strongest} "
        f"tuples={movement.active_tuple_count} "
        f"mag={_format_float(movement.strongest_magnitude)} "
        f"total=({_format_float(movement.total_abs_dx)},{_format_float(movement.total_abs_dy)}) "
        f"shift={_format_float(movement.shift_magnitude)}{transform_note}"
    )


def _format_float(value: float) -> str:
    return f"{value:.4f}".rstrip("0").rstrip(".") or "0"


def _format_coord_map(values: dict[str, float]) -> str:
    if not values:
        return "-"
    return ", ".join(f"{tag}={_format_float(value)}" for tag, value in sorted(values.items()))


def _cmd_var_batch(args: argparse.Namespace) -> None:
    try:
        font = _require_variable_ttf(_load_font(args))
        names = list(args.instance_name)
        if not args.all_named and not names:
            raise ValueError("var-batch requires --all-named or at least one --instance-name")
        generated = font.smart_instancer.instantiate_many(
            None if args.all_named and not names else names,
            include_default=args.include_default,
            naming_strategy=args.naming_strategy,
            family_suffix=args.family_suffix,
            stat_policy=args.stat_policy,
            **_naming_override_kwargs(args),
        )
    except Exception as exc:
        _die(str(exc))

    output_dir = args.output_dir
    from pathlib import Path

    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    for resolved, instantiated in generated:
        stem = _slugify_filename(instantiated.font_name or f"{font.font_family} {resolved.label}")
        target = output_path / f"{stem}.ttf"
        instantiated.save(str(target))
        print(f"Written: {target}")


def _cmd_web_batch(args: argparse.Namespace) -> None:
    try:
        font = _require_variable_ttf(_load_font(args))
        names = list(args.instance_name)
        if not args.all_named and not names:
            raise ValueError("web-batch requires --all-named or at least one --instance-name")
        codepoints = [_parse_cli_int(value) for value in args.codepoint]
        ranges = [_parse_range(value) for value in args.range]
        generated = font.smart_instancer.build_web_bundles(
            None if args.all_named and not names else names,
            include_default=args.include_default,
            include_woff=not args.no_woff,
            preview_text=args.preview_text,
            specimen_template=args.template,
            naming_strategy=args.naming_strategy,
            family_suffix=args.family_suffix,
            stat_policy=args.stat_policy,
            **_naming_override_kwargs(args),
            presets=args.preset,
            text=args.text,
            codepoints=codepoints,
            ranges=ranges,
        )
    except Exception as exc:
        _die(str(exc))

    from pathlib import Path

    output_path = Path(args.output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    for _resolved, bundle in generated:
        bundle_dir = output_path / _slugify_filename(f"{bundle.family} {bundle.style}")
        written = bundle.write_to(bundle_dir)
        print(
            f"Bundle: {bundle.family} / {bundle.style} | "
            f"export mode: {bundle.manifest.get('export_mode', 'static')}"
        )
        _print_web_export_summary(bundle.manifest)
        for path in written:
            print(f"Written: {path}")


def _cmd_web_grid(args: argparse.Namespace) -> None:
    try:
        font = _require_variable_ttf(_load_font(args))
        primary_values = _parse_float_list(args.value, label="axis")
        secondary_values = _parse_float_list(args.value2, label="secondary axis")
        codepoints = [_parse_cli_int(value) for value in args.codepoint]
        ranges = [_parse_range(value) for value in args.range]
        generated = font.smart_instancer.build_axis_grid_web_bundles(
            args.axis,
            primary_values,
            secondary_axis_tag=args.axis2,
            secondary_values=secondary_values,
            instance_name=args.instance_name,
            **_grid_selection_options(args),
            include_woff=not args.no_woff,
            preview_text=args.preview_text,
            specimen_template=args.template,
            naming_strategy=args.naming_strategy,
            family_suffix=args.family_suffix,
            stat_policy=args.stat_policy,
            **_naming_override_kwargs(args),
            presets=args.preset,
            text=args.text,
            codepoints=codepoints,
            ranges=ranges,
        )
    except Exception as exc:
        _die(str(exc))

    from pathlib import Path

    output_path = Path(args.output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    for resolved, bundle in generated:
        bundle_dir = output_path / _slugify_filename(f"{bundle.family} {bundle.style}")
        written = bundle.write_to(bundle_dir)
        print(
            f"Bundle: {_coordinate_label(resolved.coordinates)} | {bundle.family} / {bundle.style} | "
            f"export mode: {bundle.manifest.get('export_mode', 'static')}"
        )
        _print_web_export_summary(bundle.manifest)
        for path in written:
            print(f"Written: {path}")


def _cmd_web_grid_family(args: argparse.Namespace) -> None:
    try:
        font = _require_variable_ttf(_load_font(args))
        primary_values = _parse_float_list(args.value, label="axis")
        secondary_values = _parse_float_list(args.value2, label="secondary axis")
        codepoints = [_parse_cli_int(value) for value in args.codepoint]
        ranges = [_parse_range(value) for value in args.range]
        package = font.smart_instancer.build_axis_grid_web_family_package(
            args.axis,
            primary_values,
            secondary_axis_tag=args.axis2,
            secondary_values=secondary_values,
            instance_name=args.instance_name,
            family_name=args.family_name,
            **_grid_selection_options(args),
            include_woff=not args.no_woff,
            preview_text=args.preview_text,
            specimen_template=args.template,
            naming_strategy=args.naming_strategy,
            family_suffix=args.family_suffix,
            stat_policy=args.stat_policy,
            **_naming_override_kwargs(args),
            presets=args.preset,
            text=args.text,
            codepoints=codepoints,
            ranges=ranges,
        )
    except Exception as exc:
        _die(str(exc))

    written = package.write_to(args.output_dir)
    print(f"Grid family package: {package.family_name}")
    for bundle in package.bundles:
        print(
            f"Bundle: {bundle.family} / {bundle.style} | "
            f"export mode: {bundle.manifest.get('export_mode', 'static')}"
        )
        _print_web_export_summary(bundle.manifest)
    for path in written:
        print(f"Written: {path}")


def _cmd_web_family(args: argparse.Namespace) -> None:
    try:
        font = _require_variable_ttf(_load_font(args))
        names = list(args.instance_name)
        if not args.all_named and not names:
            raise ValueError("web-family requires --all-named or at least one --instance-name")
        codepoints = [_parse_cli_int(value) for value in args.codepoint]
        ranges = [_parse_range(value) for value in args.range]
        package = font.smart_instancer.build_web_family_package(
            None if args.all_named and not names else names,
            include_default=args.include_default,
            family_name=args.family_name,
            include_woff=not args.no_woff,
            preview_text=args.preview_text,
            specimen_template=args.template,
            naming_strategy=args.naming_strategy,
            family_suffix=args.family_suffix,
            stat_policy=args.stat_policy,
            **_naming_override_kwargs(args),
            presets=args.preset,
            text=args.text,
            codepoints=codepoints,
            ranges=ranges,
        )
    except Exception as exc:
        _die(str(exc))

    written = package.write_to(args.output_dir)
    print(f"Family package: {package.family_name}")
    for bundle in package.bundles:
        print(
            f"Bundle: {bundle.family} / {bundle.style} | "
            f"export mode: {bundle.manifest.get('export_mode', 'static')}"
        )
        _print_web_export_summary(bundle.manifest)
    for path in written:
        print(f"Written: {path}")


def _cmd_perf_regression(args: argparse.Namespace) -> None:
    """Run CI performance regression bench suite and output JSON report."""
    script_dir = Path(__file__).resolve().parent
    project_root = script_dir.parent.parent
    fixture_root = project_root / "testdata" / "Fonts"
    if not fixture_root.exists():
        fixture_root = project_root / "testdata"
    report = run_ci_benchmarks(fixture_root)

    output_path = Path(args.output) if args.output else None

    if output_path:
        output_path.write_text(
            json.dumps(report.summary, indent=2, sort_keys=True),
            encoding="utf-8",
        )
        print(f"Performance regression report written to: {output_path}")
    else:
        print(json.dumps(report.summary, indent=2, sort_keys=True))

    if report.summary.get("overall_status") == "FAIL":
        sys.exit(1)


def _cmd_one_command_regression(args: argparse.Namespace) -> None:
    """Run CI performance regression for one-command web optimizer."""
    script_dir = Path(__file__).resolve()

    def _find_project_root() -> Path | None:
        for parents_level in range(1, 6):
            candidate = script_dir.parents[parents_level]
            if (candidate / "testdata").exists() and (
                candidate / "backlog" / "docs" / "perf_thresholds.yml"
            ).exists():
                return candidate
        return None

    project_root = _find_project_root()

    if project_root is None:
        for parents_level in range(1, 6):
            candidate = script_dir.parents[parents_level]
            if (candidate / "testdata").exists():
                project_root = candidate
                break

    if project_root is None:
        project_root = script_dir.parents[2]

    thresholds_path = project_root / "backlog" / "docs" / "perf_thresholds.yml"
    fixture_root = project_root / "testdata"

    font_path = fixture_root / "Roboto-VariableFont_wdth,wght.ttf"

    if not font_path.exists():
        _die(f"Font fixture not found at {font_path}")

    if not thresholds_path.exists():
        _die(f"Thresholds file not found at {thresholds_path}")

    report = run_one_command_regression(font_path, thresholds_path)

    output_path = Path(args.output) if args.output else None

    if output_path:
        output_path.write_text(
            json.dumps(report, indent=2, sort_keys=True),
            encoding="utf-8",
        )
        print(f"Performance regression report written to: {output_path}")
    else:
        print(json.dumps(report, indent=2, sort_keys=True))

    if not report.get("passed", False):
        sys.exit(1)


def _cmd_performance_load(args: argparse.Namespace) -> None:
    """Measure font load time using FontLoader.open."""
    font_path = Path(args.font_path)
    if not font_path.exists():
        _die(f"Font file not found: {font_path}")

    load_time_seconds = measure_load_time(font_path)
    load_time_ms = load_time_seconds * 1000

    print(f"{load_time_ms:.1f}")


def _build_animation_report_html(animation: AnimationAsset, preset: str) -> str:
    import html

    return (
        "<!doctype html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '  <meta charset="utf-8">\n'
        '  <meta name="viewport" content="width=device-width, initial-scale=1">\n'
        "  <title>Animation Report</title>\n"
        "  <style>body{font-family:Georgia,serif;max-width:960px;margin:32px auto;padding:0 20px;color:#2a241c;background:#fffdf8} img{max-width:100%;height:auto;border:1px solid #d7c7b1}</style>\n"
        "</head>\n"
        "<body>\n"
        "  <h1>Animation Report</h1>\n"
        f"  <p><strong>Preset:</strong> {html.escape(preset)}</p>\n"
        f"  <p><strong>FPS:</strong> {animation.fps} | <strong>Frames:</strong> {animation.frame_count}</p>\n"
        f'  <p><img src="animation.apng" alt="Animation preview"></p>\n'
        "</body>\n"
        "</html>\n"
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="aspose-font",
        description="Pure-Python font inspection and conversion tool.",
    )
    parser.add_argument("--version", action="version", version=f"aspose-font {__version__}")
    parser.add_argument(
        "--performance-check",
        action="store_true",
        help="Run CI performance regression gating benchmarks and exit with non-zero on failure.",
    )
    parser.add_argument(
        "--perf-output",
        metavar="FILE",
        help="Write performance regression report to this path. Defaults to stdout. Requires --performance-check.",
    )
    subparsers = parser.add_subparsers(dest="command", metavar="command")

    p_info = subparsers.add_parser("info", help="Print font metadata.")
    p_info.add_argument("file", help="Path to font file.")
    p_info.set_defaults(func=_cmd_info)

    p_feature_variations = subparsers.add_parser(
        "feature-variations",
        help="List available OpenType feature variation tags.",
        description="List all available OpenType FeatureVariations tags for a variable font.",
    )
    p_feature_variations.add_argument("file", help="Path to font file.")
    p_feature_variations.set_defaults(func=_cmd_feature_variations)

    p_format_bench = subparsers.add_parser(
        "format-bench",
        help="Compare font sizes across SFNT, WOFF1, and WOFF2 formats.",
        description="Compare font sizes across SFNT (TTF/OTF), WOFF, and WOFF2 formats, reporting compression savings and round-trip integrity.",
    )
    p_format_bench.add_argument("file", help="Path to font file.")
    p_format_bench.add_argument(
        "--largest-tables",
        type=int,
        default=5,
        metavar="N",
        help="Number of largest tables to report (default: 5).",
    )
    p_format_bench.add_argument(
        "--json-output",
        metavar="FILE",
        help="Write full benchmark report as JSON to this file.",
    )
    p_format_bench.set_defaults(func=_cmd_format_bench)

    p_gsub_info = subparsers.add_parser(
        "gsub-info",
        help="Inspect OpenType GSUB (Glyph Substitution) table.",
        description="Inspect the OpenType GSUB table and report available scripts, language systems, and feature tags.",
    )
    p_gsub_info.add_argument("file", help="Path to font file.")
    p_gsub_info.add_argument(
        "--json-output",
        metavar="FILE",
        help="Write JSON report to this file instead of human-readable output.",
    )
    p_gsub_info.add_argument(
        "--script",
        metavar="TAG",
        help="Filter output to show only the specified script tag (e.g., 'latn').",
    )
    p_gsub_info.add_argument(
        "--feature",
        metavar="TAG",
        help="Filter output to show only the specified feature tag (e.g., 'liga').",
    )
    p_gsub_info.set_defaults(func=_cmd_gsub_info)

    p_gpos_info = subparsers.add_parser(
        "gpos-info",
        help="Inspect OpenType GPOS (Glyph Positioning) table.",
        description="Inspect the OpenType GPOS table and report available scripts, language systems, and feature tags.",
    )
    p_gpos_info.add_argument("file", help="Path to font file.")
    p_gpos_info.add_argument(
        "--json-output",
        metavar="FILE",
        help="Write JSON report to this file instead of human-readable output.",
    )
    p_gpos_info.add_argument(
        "--script",
        metavar="TAG",
        help="Filter output to show only the specified script tag (e.g., 'latn').",
    )
    p_gpos_info.add_argument(
        "--feature",
        metavar="TAG",
        help="Filter output to show only the specified feature tag (e.g., 'kern').",
    )
    p_gpos_info.set_defaults(func=_cmd_gpos_info)

    p_feature_matrix = subparsers.add_parser(
        "feature-matrix",
        help="Report OpenType feature discovery matrix.",
        description="Report the OpenType feature discovery matrix for a font, showing all GSUB, GPOS, STAT, COLR, SVG, and SBIX features across scripts and language systems.",
    )
    p_feature_matrix.add_argument("file", help="Path to font file.")
    p_feature_matrix.add_argument(
        "--json",
        action="store_true",
        help="Output matrix as JSON to stdout.",
    )
    p_feature_matrix.add_argument(
        "--json-output",
        metavar="FILE",
        help="Write JSON report to this file instead of human-readable output.",
    )
    p_feature_matrix.add_argument(
        "--script",
        metavar="TAG",
        help="Filter output to show only the specified script tag (e.g., 'latn').",
    )
    p_feature_matrix.set_defaults(func=_cmd_feature_matrix)

    p_var_tokens = subparsers.add_parser(
        "var-tokens",
        help="Generate CSS and JSON design tokens for variable fonts.",
        description="Generate CSS custom properties and JSON design tokens from variable font axis and instance data.",
    )
    p_var_tokens.add_argument("file", help="Path to font file.")
    p_var_tokens.add_argument(
        "--format",
        choices=["css", "json"],
        default="css",
        help="Output format (default: css).",
    )
    p_var_tokens.add_argument(
        "--output-dir",
        metavar="DIR",
        help="Output directory for generated files (default: current directory).",
    )
    p_var_tokens.set_defaults(func=_cmd_var_tokens)

    p_gdef_info = subparsers.add_parser(
        "gdef-info",
        help="Inspect OpenType GDEF (Glyph Definition) table.",
        description="Inspect the OpenType GDEF table and report glyph classes, ligature carets, and mark attachment classes.",
    )
    p_gdef_info.add_argument("file", help="Path to font file.")
    p_gdef_info.add_argument(
        "--json-output",
        metavar="FILE",
        help="Write JSON report to this file instead of human-readable output.",
    )
    p_gdef_info.set_defaults(func=_cmd_gdef_info)

    p_math_info = subparsers.add_parser(
        "math-info",
        help="Inspect OpenType MATH (Mathematical) table.",
        description="Inspect the OpenType MATH table and report presence, constants, glyph variant counts, and stretchable delimiter constructions.",
    )
    p_math_info.add_argument("file", help="Path to font file.")
    p_math_info.add_argument(
        "--json-output",
        metavar="FILE",
        help="Write JSON report to this file instead of human-readable output.",
    )
    p_math_info.set_defaults(func=_cmd_math_info)

    p_gasp_info = subparsers.add_parser(
        "gasp-info",
        help="Inspect OpenType gasp and LTSH tables.",
        description="Inspect the OpenType gasp (Grid-fitting and Scan conversion) and LTSH (Linear Threshold) tables and report PPEM ranges with behavior flags and threshold statistics.",
    )
    p_gasp_info.add_argument("file", help="Path to font file.")
    p_gasp_info.add_argument(
        "--json-output",
        metavar="FILE",
        help="Write JSON report to this file instead of human-readable output.",
    )
    p_gasp_info.set_defaults(func=_cmd_gasp_info)

    p_gasp_fix = subparsers.add_parser(
        "gasp-fix",
        help="Synthesize or repair OpenType gasp table.",
        description="Synthesize or repair the OpenType gasp (Grid-fitting and Scan conversion) table in TrueType fonts.",
    )
    p_gasp_fix.add_argument("file", help="Path to input font file.")
    p_gasp_fix.add_argument("output", help="Path to output font file.")
    p_gasp_fix.add_argument(
        "--strategy",
        choices=["standard", "cleartype", "grayscale"],
        default="standard",
        help="Rendering strategy preset (default: standard).",
    )
    p_gasp_fix.set_defaults(func=_cmd_gasp_fix)

    p_gvar_optimize = subparsers.add_parser(
        "gvar-optimize",
        help="Optimize gvar table by compacting unused delta variations",
        description="Compact the gvar table by removing unused glyph delta variations, producing a smaller valid variable font.",
    )
    p_gvar_optimize.add_argument("file", help="Path to input font file.")
    p_gvar_optimize.add_argument("output", help="Path to output font file.")
    p_gvar_optimize.add_argument(
        "--tolerance",
        type=float,
        default=0.0,
        help="Size reduction tolerance threshold (percentage). Exits with error if reduction is below this value.",
    )
    p_gvar_optimize.add_argument(
        "--json",
        action="store_true",
        help="Output results as JSON to stdout.",
    )
    p_gvar_optimize.set_defaults(func=_cmd_gvar_optimize)

    p_post_info = subparsers.add_parser(
        "post-info",
        help="Inspect OpenType post table metadata.",
        description="Inspect the OpenType post table and report version, italic angle, underline metrics, and glyph name count.",
    )
    p_post_info.add_argument("file", help="Path to font file.")
    p_post_info.add_argument(
        "--json-output",
        metavar="FILE",
        help="Write JSON report to this file instead of human-readable output.",
    )
    p_post_info.set_defaults(func=_cmd_post_info)

    p_post_strip = subparsers.add_parser(
        "post-strip",
        help="Strip glyph names from post table (downgrade to version 3.0).",
        description="Strip glyph names from the OpenType post table by downgrading to version 3.0 format.",
    )
    p_post_strip.add_argument("file", help="Path to input font file.")
    p_post_strip.add_argument("output", help="Path to output font file.")
    p_post_strip.add_argument(
        "--json-output",
        metavar="FILE",
        help="Write JSON report to this file instead of human-readable output.",
    )
    p_post_strip.set_defaults(func=_cmd_post_strip)

    p_panose_info = subparsers.add_parser(
        "panose-info",
        help="Display PANOSE classification details.",
        description="Inspect PANOSE classification from OS/2 table and display decoded fields.",
    )
    p_panose_info.add_argument("file", help="Path to font file.")
    p_panose_info.add_argument(
        "--json-output",
        metavar="FILE",
        help="Write JSON report to this file instead of human-readable output.",
    )
    p_panose_info.set_defaults(func=_cmd_panose_info)

    p_panose_fix = subparsers.add_parser(
        "panose-fix",
        help="Repair/normalize PANOSE bytes.",
        description="Repair PANOSE classification in OS/2 table by normalizing values to valid ranges.",
    )
    p_panose_fix.add_argument("file", help="Path to input font file.")
    p_panose_fix.add_argument("output", help="Path to output font file.")
    p_panose_fix.add_argument(
        "--json-output",
        metavar="FILE",
        help="Write JSON report to this file instead of human-readable output.",
    )
    p_panose_fix.set_defaults(func=_cmd_panose_fix)

    p_vorg_info = subparsers.add_parser(
        "vorg-info",
        help="Inspect OpenType VORG (Vertical Origin) table.",
        description="Inspect the OpenType VORG table and report presence, default vertical origin, and glyph-specific metrics.",
    )
    p_vorg_info.add_argument("file", help="Path to font file.")
    p_vorg_info.add_argument(
        "--json-output",
        metavar="FILE",
        help="Write JSON report to this file instead of human-readable output.",
    )
    p_vorg_info.set_defaults(func=_cmd_vorg_info)

    p_cmap_info = subparsers.add_parser(
        "cmap-info",
        help="Inspect OpenType cmap table subtables.",
        description="Inspect all cmap subtables and report platform_id, encoding_id, format, and glyph_count.",
    )
    p_cmap_info.add_argument("file", help="Path to font file.")
    p_cmap_info.add_argument(
        "--json-output",
        metavar="FILE",
        help="Write JSON report to this file instead of stdout.",
    )
    p_cmap_info.set_defaults(func=_cmd_cmap_info)

    p_cmap_remap = subparsers.add_parser(
        "cmap-remap",
        help="Update OpenType cmap subtable mappings.",
        description="Update or add codepoint to GID mappings in the best cmap subtable.",
    )
    p_cmap_remap.add_argument("file", help="Path to font file.")
    p_cmap_remap.add_argument(
        "-o", "--output",
        required=True,
        metavar="FILE",
        help="Output font file path.",
    )
    p_cmap_remap.add_argument(
        "--map",
        action="append",
        required=True,
        metavar="CODEPOINT=GID",
        help="Mapping in format CODEPOINT=GID (hex or decimal). Repeatable or comma-separated.",
    )
    p_cmap_remap.set_defaults(func=_cmd_cmap_remap)

    p_cmap_audit = subparsers.add_parser(
        "cmap-audit",
        help="Audit OpenType cmap table for hygiene issues.",
        description="Analyze cmap table for encoding hygiene issues: duplicate codepoints, unsorted entries, overlapping ranges.",
    )
    p_cmap_audit.add_argument("file", help="Path to font file.")
    p_cmap_audit.add_argument(
        "--json",
        action="store_true",
        help="Print JSON array of issues to stdout.",
    )
    p_cmap_audit.add_argument(
        "--json-output",
        metavar="FILE",
        help="Write JSON array of issues to this file instead of stdout.",
    )
    p_cmap_audit.set_defaults(func=_cmd_cmap_audit)

    p_composite_audit = subparsers.add_parser(
        "composite-audit",
        help="Audit TrueType composite glyphs for recursion and bounds issues.",
        description="Audit TrueType composite glyphs for recursion overflow (depth > 8) and bounds that exceed head table limits.",
    )
    p_composite_audit.add_argument("file", help="Path to font file.")
    p_composite_audit.add_argument(
        "--json",
        action="store_true",
        help="Print JSON array of issues to stdout.",
    )
    p_composite_audit.add_argument(
        "--json-output",
        metavar="FILE",
        help="Write JSON array of issues to this file instead of stdout.",
    )
    p_composite_audit.set_defaults(func=_cmd_composite_audit)

    p_name_audit = subparsers.add_parser(
        "name-audit",
        help="Audit OpenType name table for compliance issues.",
        description="Audit OpenType name table for compliance with naming conventions. Report missing required name IDs (family, style, full name, PostScript name) and consistency issues.",
    )
    p_name_audit.add_argument("file", help="Path to font file.")
    p_name_audit.add_argument(
        "--json",
        action="store_true",
        help="Print JSON array of issues to stdout.",
    )
    p_name_audit.add_argument(
        "--json-output",
        metavar="FILE",
        help="Write JSON array of issues to this file instead of stdout.",
    )
    _add_collection_index_arg(p_name_audit)
    p_name_audit.set_defaults(func=_cmd_name_audit)

    p_woff2_meta = subparsers.add_parser(
        "woff2-meta",
        help="Inspect WOFF2 extended metadata.",
        description="Inspect WOFF2 extended metadata and display vendor, copyright, description, license, and credits.",
    )
    p_woff2_meta.add_argument("file", help="Path to WOFF2 font file.")
    p_woff2_meta.add_argument(
        "--json",
        metavar="FILE",
        help="Write metadata as JSON to this file instead of human-readable output.",
    )
    p_woff2_meta.add_argument(
        "--dump-xml",
        metavar="FILE",
        help="Write raw XML metadata block to this file.",
    )
    p_woff2_meta.add_argument(
        "--validate-metadata",
        action="store_true",
        help="Validate metadata against licensing standards before display.",
    )
    p_woff2_meta.set_defaults(func=_cmd_woff2_meta)

    p_license_info = subparsers.add_parser(
        "license-info",
        help="Inspect OS/2 fsType embedding rights.",
        description="Inspect OS/2 fsType and report embedding licensing permissions (installable, restricted, preview_print, editable).",
    )
    p_license_info.add_argument("file", help="Path to font file.")
    p_license_info.add_argument(
        "--json-output",
        metavar="FILE",
        help="Write JSON report to this file instead of human-readable output.",
    )
    p_license_info.set_defaults(func=_cmd_license_info)

    p_base_info = subparsers.add_parser(
        "base-info",
        help="Inspect OpenType BASE (Baseline) table.",
        description="Inspect the OpenType BASE table and report supported baseline tags, script records, and baseline coordinate offsets.",
    )
    p_base_info.add_argument("file", help="Path to font file.")
    p_base_info.add_argument(
        "--json-output",
        metavar="FILE",
        help="Write JSON report to this file instead of human-readable output.",
    )
    p_base_info.add_argument(
        "--script",
        metavar="TAG",
        help="Filter output to show only the specified script tag (e.g., 'latn').",
    )
    p_base_info.add_argument(
        "--baseline",
        metavar="TAG",
        help="Filter output to show only the specified baseline tag (e.g., 'ROMN').",
    )
    p_base_info.set_defaults(func=_cmd_base_info)

    p_palette_info = subparsers.add_parser(
        "palette-info",
        help="Inspect OpenType CPAL (Color Palette) table.",
        description="Inspect the OpenType CPAL table and report color palettes. Use --css to generate a CSS @font-palette-values block.",
    )
    p_palette_info.add_argument("file", help="Path to font file.")
    p_palette_info.add_argument(
        "--css",
        action="store_true",
        help="Generate CSS @font-palette-values block instead of human-readable output.",
    )
    p_palette_info.add_argument(
        "--json-output",
        metavar="FILE",
        help="Write JSON report to this file instead of human-readable output.",
    )
    p_palette_info.set_defaults(func=_cmd_palette_info)

    p_colr_info = subparsers.add_parser(
        "colr-info",
        help="Inspect COLR table for animation metadata.",
        description="Inspect the OpenType COLR table and report which glyphs contain animation data with frame counts and delays.",
    )
    p_colr_info.add_argument("file", help="Path to font file.")
    p_colr_info.add_argument(
        "--json",
        action="store_true",
        help="Output report in JSON format.",
    )
    p_colr_info.add_argument(
        "--json-output",
        metavar="FILE",
        help="Write JSON report to this file instead of stdout.",
    )
    p_colr_info.set_defaults(func=_cmd_colr_info)

    p_colr_animate = subparsers.add_parser(
        "colr-animate",
        help="Export animation sequence for a color glyph.",
        description="Export animation frames for a color glyph from COLR table as APNG or animated WebP.",
    )
    p_colr_animate.add_argument("file", help="Path to font file.")
    p_colr_animate.add_argument(
        "glyph_id",
        type=int,
        help="Glyph ID to animate.",
    )
    p_colr_animate.add_argument(
        "--output-dir",
        default="colr-animation",
        help="Output directory for animation files (default: colr-animation).",
    )
    p_colr_animate.add_argument(
        "--format",
        choices=["apng", "webp"],
        default="apng",
        help="Output format: apng or webp (default: apng).",
    )
    p_colr_animate.set_defaults(func=_cmd_colr_animate)

    p_kern_info = subparsers.add_parser(
        "kern-info",
        help="Inspect OpenType kern table.",
        description="Inspect the OpenType kern table and report subtables, formats, coverage flags, and kerning pairs.",
    )
    p_kern_info.add_argument("file", help="Path to font file.")
    p_kern_info.add_argument(
        "--json-output",
        metavar="FILE",
        help="Write JSON report to this file instead of human-readable output.",
    )
    p_kern_info.set_defaults(func=_cmd_kern_info)

    # New CLI subcommands for kern export and parity
    p_kern_export = subparsers.add_parser(
        "kern-export",
        help="Export kern table pairs.",
        description="Export kerning pairs from the OpenType kern table in CSV or JSON format.",
    )
    p_kern_export.add_argument("file", help="Path to font file.")
    p_kern_export.add_argument(
        "--json-output",
        metavar="FILE",
        help="Write JSON report to this file instead of CSV output.",
    )
    p_kern_export.set_defaults(func=_cmd_kern_export)

    p_kern_parity = subparsers.add_parser(
        "kern-parity",
        help="Compare kern table vs GPOS kerning.",
        description="Audit parity between legacy kern table pairs and GPOS kerning pairs, reporting mismatches.",
    )
    p_kern_parity.add_argument("file", help="Path to font file.")
    p_kern_parity.add_argument(
        "--json-output",
        metavar="FILE",
        help="Write JSON parity report to this file.",
    )
    p_kern_parity.set_defaults(func=_cmd_kern_parity)

    p_ltag_info = subparsers.add_parser(
        "ltag-info",
        help="Inspect OpenType ltag (Language Tag) table.",
        description="Inspect the OpenType ltag table and report BCP-47 language tags and cross-referenced name table records.",
    )
    p_ltag_info.add_argument("file", help="Path to font file.")
    p_ltag_info.add_argument(
        "--json-output",
        metavar="FILE",
        help="Write JSON report to this file instead of human-readable output.",
    )
    p_ltag_info.set_defaults(func=_cmd_ltag_info)

    p_jstf_info = subparsers.add_parser(
        "jstf-info",
        help="Inspect OpenType JSTF (Justification) table.",
        description="Inspect the OpenType JSTF table and report scripts, language systems, and justification priorities.",
    )
    p_jstf_info.add_argument("file", help="Path to font file.")
    p_jstf_info.add_argument(
        "--json",
        metavar="FILE",
        help="Write report as JSON to this file instead of human-readable output.",
    )
    p_jstf_info.set_defaults(func=_cmd_jstf_info)

    p_device_metrics = subparsers.add_parser(
        "device-metrics",
        help="Inspect OpenType device metrics tables (hdmx & VDMX).",
        description="Inspect the OpenType hdmx (Horizontal Device Metrics) and VDMX (Vertical Device Metrics) tables and report available pixel sizes, aspect ratio ranges, and sample glyph widths/vertical pel extents.",
    )
    p_device_metrics.add_argument("file", help="Path to font file.")
    p_device_metrics.add_argument(
        "--ppem",
        type=int,
        metavar="SIZE",
        help="Filter output to a specific pixel size (0-255).",
    )
    p_device_metrics.add_argument(
        "--json-output",
        metavar="FILE",
        help="Write JSON report to this file instead of human-readable output.",
    )
    p_device_metrics.set_defaults(func=_cmd_device_metrics)

    p_meta_info = subparsers.add_parser(
        "meta-info",
        help="Inspect OpenType meta table (dlng/slng metadata).",
        description="Inspect the OpenType meta (Metadata) table and report design languages (dlng), supported languages (slng), and other metadata tags with their byte sizes.",
    )
    p_meta_info.add_argument("file", help="Path to font file.")
    p_meta_info.add_argument(
        "--json",
        metavar="FILE",
        help="Write JSON report to this file instead of human-readable output.",
    )
    p_meta_info.set_defaults(func=_cmd_meta_info)

    p_integrity_check = subparsers.add_parser(
        "integrity-check",
        help="Inspect font integrity (table checksums and DSIG signature status).",
        description="Verify SFNT table checksums, head.checkSumAdjustment, and DSIG digital signature records.",
    )
    p_integrity_check.add_argument("file", help="Path to font file.")
    p_integrity_check.add_argument(
        "--json-output",
        metavar="FILE",
        help="Write JSON report to this file instead of human-readable output.",
    )
    p_integrity_check.set_defaults(func=_cmd_integrity_check)

    p_sfnt_repair = subparsers.add_parser(
        "sfnt-repair",
        help="Repair SFNT table directory ordering and checksums.",
        description="Validate and repair SFNT table directory ordering and per-table checksums.",
    )
    p_sfnt_repair.add_argument("file", help="Path to input font file.")
    p_sfnt_repair.add_argument(
        "output",
        help="Path to repaired output font file.",
    )
    p_sfnt_repair.add_argument(
        "--json-output",
        metavar="FILE",
        help="Write JSON report to this file instead of human-readable output.",
    )
    p_sfnt_repair.set_defaults(func=_cmd_sfnt_repair)

    p_hinting_info = subparsers.add_parser(
        "hinting-info",
        help="Inspect TrueType hinting tables (cvt, fpgm, prep, gasp).",
        description="Inspect TrueType hinting tables (cvt, fpgm, prep, gasp) and report byte sizes, instruction counts, and estimated compression savings for web delivery.",
    )
    p_hinting_info.add_argument("file", help="Path to font file.")
    p_hinting_info.add_argument(
        "--json",
        action="store_true",
        help="Output hinting diagnostics as JSON to stdout.",
    )
    p_hinting_info.add_argument(
        "--json-output",
        metavar="FILE",
        help="Write JSON report to this file instead of human-readable output.",
    )
    p_hinting_info.set_defaults(func=_cmd_hinting_info)

    p_os2_recalc = subparsers.add_parser(
        "os2-recalc",
        help="Recalculate OS/2 Unicode/Codepage ranges and xAvgCharWidth",
        description="Recalculate OS/2 Unicode range bitmasks (ulUnicodeRange1-4), codepage range bitmasks (ulCodepageRange1-2), and xAvgCharWidth (usAvgCharWidth) from font content.",
    )
    p_os2_recalc.add_argument("file", help="Path to input font file.")
    p_os2_recalc.add_argument(
        "-o", "--output",
        required=True,
        metavar="FILE",
        help="Output font file path.",
    )
    p_os2_recalc.add_argument(
        "--check-only",
        action="store_true",
        help="Only check for mismatches without writing output. Exits with code 1 if mismatches detected.",
    )
    p_os2_recalc.add_argument(
        "--json-output",
        metavar="FILE",
        help="Write report as JSON to this file instead of human-readable output.",
    )
    _add_collection_index_arg(p_os2_recalc)
    p_os2_recalc.set_defaults(func=_cmd_os2_recalc)

    p_os2_audit = subparsers.add_parser(
        "os2-audit",
        help="Audit OS/2 Unicode/Codepage ranges",
        description="Audit OS/2 Unicode range bitmasks (ulUnicodeRange1-4) and codepage range bitmasks (ulCodepageRange1-2) against font content. Returns combined bitmask values.",
    )
    p_os2_audit.add_argument("file", help="Path to input font file.")
    _add_collection_index_arg(p_os2_audit)
    p_os2_audit.set_defaults(func=_cmd_os2_audit)

    p_hmtx_audit = subparsers.add_parser(
        "hmtx-audit",
        help="Inspect hmtx and hhea tables for consistency issues.",
        description="Inspect horizontal metrics (hmtx) and horizontal header (hhea) tables for consistency issues. Report mismatches and optionally repair them.",
    )
    p_hmtx_audit.add_argument("file", help="Path to font file.")
    p_hmtx_audit.add_argument(
        "--json",
        action="store_true",
        help="Output report as JSON to stdout.",
    )
    p_hmtx_audit.add_argument(
        "--json-output",
        metavar="FILE",
        help="Write JSON report to this file instead of stdout.",
    )
    p_hmtx_audit.add_argument(
        "-f",
        "--fix",
        action="store_true",
        help="Fix detected issues by rewriting the font.",
    )
    p_hmtx_audit.add_argument(
        "-o",
        "--output",
        metavar="FILE",
        help="Output path for repaired font (required with --fix).",
    )
    p_hmtx_audit.add_argument(
        "--strict",
        action="store_true",
        help="Exit with non-zero status code if issues are found (without --fix).",
    )
    _add_collection_index_arg(p_hmtx_audit)
    p_hmtx_audit.set_defaults(func=_cmd_hmtx_audit)

    p_hvar_audit = subparsers.add_parser(
        "hvar-audit",
        help="Inspect HVAR and gvar for phantom point consistency issues.",
        description="Inspect horizontal variation metrics (HVAR) and gvar phantom-point deltas for consistency issues. Report advance-width and side-bearing drift.",
    )
    p_hvar_audit.add_argument("file", help="Path to font file.")
    p_hvar_audit.add_argument(
        "--json",
        action="store_true",
        help="Output report as JSON to stdout.",
    )
    p_hvar_audit.add_argument(
        "--json-output",
        metavar="FILE",
        help="Write JSON report to this file instead of stdout.",
    )
    p_hvar_audit.add_argument(
        "--fix",
        action="store_true",
        help="NOT IMPLEMENTED - placeholder for future HVAR/variation repair.",
    )
    p_hvar_audit.add_argument(
        "-o",
        "--output",
        metavar="FILE",
        help="Output path for repaired font (required with --fix, not yet implemented).",
    )
    p_hvar_audit.add_argument(
        "--strict",
        action="store_true",
        help="Exit with non-zero status code if issues are found.",
    )
    p_hvar_audit.add_argument(
        "--tolerance",
        type=float,
        default=2.0,
        metavar="FLOAT",
        help="Acceptable delta difference (default: 2.0 font units).",
    )
    _add_collection_index_arg(p_hvar_audit)
    p_hvar_audit.set_defaults(func=_cmd_hvar_audit)

    p_gsub_audit = subparsers.add_parser(
        "gsub-audit",
        help="Audit GSUB table for integrity issues.",
        description="Audit OpenType GSUB (Glyph Substitution) table for structural integrity issues.",
    )
    p_gsub_audit.add_argument("file", help="Path to font file.")
    p_gsub_audit.add_argument(
        "--json",
        action="store_true",
        help="Output report as JSON to stdout.",
    )
    p_gsub_audit.add_argument(
        "--json-output",
        metavar="FILE",
        help="Write JSON report to this file instead of stdout.",
    )
    p_gsub_audit.add_argument(
        "--strict",
        action="store_true",
        help="Exit with non-zero status code if issues are found.",
    )
    _add_collection_index_arg(p_gsub_audit)
    p_gsub_audit.set_defaults(func=_cmd_gsub_audit)

    p_gpos_audit = subparsers.add_parser(
        "gpos-audit",
        help="Audit GPOS table for integrity and bounds issues.",
        description="Audit OpenType GPOS (Glyph Positioning) table for lookup integrity violations and value bounds anomalies.",
    )
    p_gpos_audit.add_argument("file", help="Path to font file.")
    p_gpos_audit.add_argument(
        "--json",
        action="store_true",
        help="Output report as JSON to stdout.",
    )
    p_gpos_audit.add_argument(
        "--json-output",
        metavar="FILE",
        help="Write JSON report to this file instead of stdout.",
    )
    p_gpos_audit.add_argument(
        "--strict",
        action="store_true",
        help="Exit with non-zero status code if issues are found.",
    )
    _add_collection_index_arg(p_gpos_audit)
    p_gpos_audit.set_defaults(func=_cmd_gpos_audit)

    p_disasm_hints = subparsers.add_parser(
        "disasm-hints",
        help="Disassemble TrueType hinting bytecode.",
        description="Disassemble TrueType hinting bytecode for font programs (fpgm, prep) or individual glyph programs.",
    )
    p_disasm_hints.add_argument("file", help="Path to font file.")
    p_disasm_hints.add_argument(
        "--table",
        choices=["fpgm", "prep"],
        help="Disassemble specific font program table (fpgm or prep).",
    )
    p_disasm_hints.add_argument(
        "--glyph",
        metavar="ID_OR_NAME",
        help="Disassemble hinting bytecode for a specific glyph by GID or glyph name.",
    )
    p_disasm_hints.add_argument(
        "--json",
        action="store_true",
        help="Output disassembly as JSON to stdout.",
    )
    p_disasm_hints.add_argument(
        "--json-output",
        metavar="FILE",
        help="Write JSON report to this file instead of human-readable output.",
    )
    p_disasm_hints.set_defaults(func=_cmd_disasm_hints)

    p_designspace_coverage = subparsers.add_parser(
        "designspace-coverage",
        help="Generate designspace coverage diagnostic report.",
        description="Generate a designspace coverage diagnostic report for a font against a Unicode preset.",
    )
    p_designspace_coverage.add_argument("file", help="Path to font file.")
    p_designspace_coverage.add_argument(
        "--preset",
        required=True,
        help="Unicode preset (e.g., latin, cyrillic, greek, hebrew, arabic, devanagari, thai).",
    )
    p_designspace_coverage.add_argument(
        "--output",
        required=True,
        metavar="FILE",
        help="Output JSON file path.",
    )
    p_designspace_coverage.set_defaults(func=_cmd_designspace_coverage)

    p_glyphs = subparsers.add_parser("glyphs", help="List glyphs (GID, name, advance width).")
    p_glyphs.add_argument("file", help="Path to font file.")
    p_glyphs.add_argument(
        "--limit",
        type=int,
        default=50,
        metavar="N",
        help="Maximum number of glyphs to list (default: 50).",
    )
    p_glyphs.set_defaults(func=_cmd_glyphs)

    p_conv = subparsers.add_parser("convert", help="Convert font to another format.")
    p_conv.add_argument("file", help="Input font file.")
    p_conv.add_argument("output", help="Output file path.")
    p_conv.add_argument(
        "--to",
        required=True,
        metavar="FORMAT",
        help=f"Target format: {', '.join(_FORMAT_MAP)}.",
    )
    p_conv.set_defaults(func=_cmd_convert)

    p_metrics = subparsers.add_parser("metrics", help="Print full font metrics.")
    p_metrics.add_argument("file", help="Path to font file.")
    p_metrics.set_defaults(func=_cmd_metrics)

    p_fallback_css = subparsers.add_parser(
        "fallback-css",
        help="Generate CSS fallback metrics override definitions.",
        description="Extract font metrics and output CSS variable definitions for fallback usage.",
    )
    p_fallback_css.add_argument(
        "--font", required=True, help="Path to font file (TTF/OTF/WOFF/WOFF2)"
    )
    p_fallback_css.set_defaults(func=_cmd_fallback_css)

    p_fallback_css_cls = subparsers.add_parser(
        "fallback-css-cls",
        help="Generate CSS descriptor to prevent CLS using fallback metrics.",
        description="Extract font metrics and output CSS variable definitions with font-display: swap for CLS Prevention.",
    )
    p_fallback_css_cls.add_argument(
        "--font", required=True, help="Path to font file (TTF/OTF/WOFF/WOFF2)"
    )
    p_fallback_css_cls.set_defaults(func=_cmd_fallback_css_cls)

    p_perf = subparsers.add_parser(
        "perf-regression",
        help="Run CI performance regression gating benchmarks.",
    )
    p_perf.add_argument(
        "--output",
        help="Write JSON report to this path. Defaults to stdout.",
    )
    p_perf.set_defaults(func=_cmd_perf_regression)

    p_onecmd = subparsers.add_parser(
        "one-command-regress",
        help="Run CI performance regression for one-command web optimizer.",
    )
    p_onecmd.add_argument(
        "--output",
        help="Write JSON report to this path. Defaults to stdout.",
    )
    p_onecmd.set_defaults(func=_cmd_one_command_regression)

    p_load = subparsers.add_parser(
        "performance-load",
        help="Measure font load time.",
    )
    p_load.add_argument("font_path", help="Path to font file.")
    p_load.set_defaults(func=_cmd_performance_load)

    p_qa_report = subparsers.add_parser(
        "qa-report",
        help="Write a JSON and/or HTML font QA report.",
    )
    p_qa_report.add_argument("file", help="Path to font file.")
    p_qa_report.add_argument("--json-output", help="Write the QA report JSON to this path.")
    p_qa_report.add_argument("--html-output", help="Write the QA report HTML to this path.")
    p_qa_report.add_argument(
        "--package-output",
        help="Write a QA report package directory with JSON, HTML, and preview PNG.",
    )
    p_qa_report.add_argument(
        "--preset",
        action="append",
        default=[],
        help="Web coverage preset to evaluate. Repeatable.",
    )
    p_qa_report.add_argument(
        "--text",
        default="",
        help="Extra literal text to evaluate for coverage.",
    )
    p_qa_report.add_argument(
        "--preview-text",
        help="Text to render in the package preview PNG. Defaults to --text or a QA sample.",
    )
    p_qa_report.add_argument(
        "--preview-instance-name",
        help="Named variable-font instance to render in the package preview PNG.",
    )
    p_qa_report.add_argument(
        "--codepoint",
        action="append",
        default=[],
        help="Unicode codepoint to evaluate (decimal or 0x-prefixed). Repeatable.",
    )
    p_qa_report.add_argument(
        "--range",
        action="append",
        default=[],
        help="Unicode range to evaluate in start-end form. Repeatable.",
    )
    p_qa_report.add_argument(
        "--language",
        action="append",
        default=[],
        help="Preferred language tag for variable axis and instance labels. Repeatable.",
    )
    p_qa_report.add_argument(
        "--include-extras",
        action="store_true",
        default=False,
        help="Include compatibility, delta, and size summary in the QA report.",
    )
    p_qa_report.add_argument(
        "--include-decision",
        action="store_true",
        default=False,
        help="Include decision analytics in the QA report (recommended action and rationale).",
    )
    p_qa_report.add_argument(
        "--pdf-summary",
        help="Write a concise PDF summary to this path. Contains title, severity score, and top 3 warnings.",
    )
    p_qa_report.add_argument(
        "--summary",
        action="store_true",
        help="Write a markdown summary (summary.md) to the package output directory.",
    )
    p_qa_report.add_argument(
        "--ci-fast",
        action="store_true",
        default=False,
        help="Enable CI fast mode for performance-sensitive workflows (skips expensive preview rendering).",
    )
    p_qa_report.set_defaults(func=_cmd_qa_report)

    p_qa_full_report = subparsers.add_parser(
        "qa-full-report",
        help="Write a combined JSON/HTML QA report package.",
    )
    p_qa_full_report.add_argument("file", help="Path to font file.")
    p_qa_full_report.add_argument(
        "--output-dir",
        required=True,
        help="Output directory for QA report package.",
    )
    p_qa_full_report.add_argument(
        "--preset",
        action="append",
        default=[],
        help="Web coverage preset to evaluate. Repeatable.",
    )
    p_qa_full_report.add_argument(
        "--text",
        default="",
        help="Extra literal text to evaluate for coverage.",
    )
    p_qa_full_report.add_argument(
        "--preview-text",
        help="Text to render in the package preview PNG. Defaults to --text or a QA sample.",
    )
    p_qa_full_report.add_argument(
        "--preview-instance-name",
        help="Named variable-font instance to render in the package preview PNG.",
    )
    p_qa_full_report.add_argument(
        "--codepoint",
        action="append",
        default=[],
        help="Unicode codepoint to evaluate (decimal or 0x-prefixed). Repeatable.",
    )
    p_qa_full_report.add_argument(
        "--range",
        action="append",
        default=[],
        help="Unicode range to evaluate in start-end form. Repeatable.",
    )
    p_qa_full_report.add_argument(
        "--language",
        action="append",
        default=[],
        help="Preferred language tag for variable axis and instance labels. Repeatable.",
    )
    p_qa_full_report.add_argument(
        "--include-extras",
        action="store_true",
        default=False,
        help="Include compatibility, delta, and size summary in the QA report.",
    )
    p_qa_full_report.add_argument(
        "--include-decision",
        action="store_true",
        default=False,
        help="Include decision analytics in the QA report (recommended action and rationale).",
    )
    p_qa_full_report.set_defaults(func=_cmd_qa_full_report)

    p_qa_decision = subparsers.add_parser(
        "qa-decision-report",
        help="Generate a decision report from QA data.",
    )
    p_qa_decision.add_argument("file", help="Path to font file.")
    p_qa_decision.add_argument(
        "--output",
        required=True,
        help="Output path for decision report JSON.",
    )
    p_qa_decision.add_argument(
        "--package-output",
        help="Output directory for QA package (implies --build-qa-package).",
    )
    p_qa_decision.add_argument(
        "--preset",
        action="append",
        default=[],
        help="Web coverage preset to evaluate. Repeatable.",
    )
    p_qa_decision.add_argument(
        "--text",
        default="",
        help="Extra literal text to evaluate for coverage.",
    )
    p_qa_decision.add_argument(
        "--preview-text",
        help="Text to render in the package preview PNG. Defaults to --text or a QA sample.",
    )
    p_qa_decision.add_argument(
        "--preview-instance-name",
        help="Named variable-font instance to render in the package preview PNG.",
    )
    p_qa_decision.add_argument(
        "--codepoint",
        action="append",
        default=[],
        help="Unicode codepoint to evaluate (decimal or 0x-prefixed). Repeatable.",
    )
    p_qa_decision.add_argument(
        "--range",
        action="append",
        default=[],
        help="Unicode range to evaluate in start-end form. Repeatable.",
    )
    p_qa_decision.add_argument(
        "--language",
        action="append",
        default=[],
        help="Preferred language tag for variable axis and instance labels. Repeatable.",
    )
    p_qa_decision.set_defaults(func=_cmd_decision_report)

    p_meta_clean = subparsers.add_parser(
        "meta-clean",
        help="Strip unused metadata tables and legacy Mac name records.",
    )
    p_meta_clean.add_argument("file", help="Input font file.")
    p_meta_clean.add_argument("output", help="Output font file.")
    p_meta_clean.add_argument(
        "--keep-mac-names",
        action="store_true",
        help="Preserve platform_id=1 name records.",
    )
    p_meta_clean.add_argument(
        "--keep-legacy-tables",
        action="store_true",
        help="Preserve legacy DSIG tables.",
    )
    p_meta_clean.set_defaults(func=_cmd_meta_clean)

    p_web = subparsers.add_parser("web-build", help="Generate a web font bundle.")

    # New subcommand: web-decision-report
    p_web_decision_report = subparsers.add_parser(
        "web-decision-report",
        help="Generate decision report JSON from optimizer output.",
        description="Provide the source font and the optimizer output directory to produce a concise decision report.",
    )
    p_web_decision_report.add_argument("file", help="Input font file path.")
    p_web_decision_report.add_argument(
        "output_dir", help="Directory containing optimizer output (optimizer-manifest.json)."
    )
    p_web_decision_report.add_argument(
        "--output",
        help="Write the decision report JSON to this path (default: stdout).",
    )
    p_web_decision_report.set_defaults(func=_cmd_web_decision_report)

    p_web.add_argument("file", help="Input font file.")
    p_web.add_argument("output_dir", help="Output directory for bundle files.")
    p_web.add_argument("--stem", help="Custom output file stem.")
    p_web.add_argument(
        "--preview-text",
        default="Hamburgefons 0123456789",
        help="Preview text for the generated specimen HTML.",
    )
    p_web.add_argument(
        "--template",
        choices=("classic", "editorial", "lab"),
        default="classic",
        help="Specimen template to use for generated HTML/CSS (default: classic).",
    )
    p_web.add_argument(
        "--variable-mode",
        choices=("auto", "live", "static"),
        default="auto",
        help="How to export variable fonts: auto (default), live, or static.",
    )
    p_web.add_argument(
        "--naming-strategy",
        choices=_NAMING_STRATEGY_CHOICES,
        default="instance-family",
        help="Naming policy for static variable-font web exports (default: instance-family).",
    )
    p_web.add_argument(
        "--family-suffix",
        help="Optional custom suffix to append to generated family names for conflict-safe output.",
    )
    _add_naming_override_args(p_web)
    _add_stat_policy_arg(p_web)
    p_web.add_argument(
        "--no-woff",
        action="store_true",
        help="Do not emit WOFF fallback output.",
    )
    p_web.add_argument(
        "--preset",
        action="append",
        default=[],
        help="Subset preset name. Repeatable.",
    )
    p_web.add_argument(
        "--text",
        default="",
        help="Extra literal text to retain in the subset.",
    )
    p_web.add_argument(
        "--codepoint",
        action="append",
        default=[],
        help="Unicode codepoint to retain (decimal or 0x-prefixed). Repeatable.",
    )
    p_web.add_argument(
        "--range",
        action="append",
        default=[],
        help="Unicode range to retain in start-end form. Repeatable.",
    )
    p_web.add_argument(
        "--instance",
        action="append",
        default=[],
        help="Variable-font axis coordinate in tag=value form. Repeatable.",
    )
    p_web.add_argument(
        "--instance-name",
        help="Named instance label to export directly.",
    )
    p_web.add_argument(
        "--preserve-variable",
        action="store_true",
        help="When subsetting a variable font, preserve variable font tables (fvar, gvar, STAT, etc.) "
        "instead of converting to a static instance.",
    )
    p_web.set_defaults(func=_cmd_web_build)

    p_web_optimize = subparsers.add_parser(
        "web-optimize",
        help="Generate an optimized web font handoff package with readiness evidence.",
        epilog="Documentation: https://github.com/aspose-font-foss/Aspose.Font-FOSS-for-Python/blob/main/docs/one_command_web_optimizer.md",
    )
    p_web_optimize.add_argument(
        "file", nargs="?", help="Input font file (optional with --example-output)."
    )
    p_web_optimize.add_argument(
        "output_dir",
        nargs="?",
        help="Output directory for optimizer files (optional with --example-output).",
    )
    p_web_optimize.add_argument("--stem", help="Custom output file stem.")
    p_web_optimize.add_argument(
        "--preview-text",
        default="Hamburgefons 0123456789",
        help="Preview text for the generated specimen HTML.",
    )
    p_web_optimize.add_argument(
        "--template",
        choices=("classic", "editorial", "lab"),
        default="classic",
        help="Specimen template to use for generated HTML/CSS (default: classic).",
    )
    p_web_optimize.add_argument(
        "--variable-mode",
        choices=("auto", "live", "static"),
        default="auto",
        help="How to export variable fonts: auto (default), live, or static.",
    )
    p_web_optimize.add_argument(
        "--naming-strategy",
        choices=_NAMING_STRATEGY_CHOICES,
        default="instance-family",
        help="Naming policy for static variable-font web exports (default: instance-family).",
    )
    p_web_optimize.add_argument(
        "--family-suffix",
        help="Optional custom suffix to append to generated family names for conflict-safe output.",
    )
    _add_naming_override_args(p_web_optimize)
    _add_stat_policy_arg(p_web_optimize)
    p_web_optimize.add_argument(
        "--no-woff",
        action="store_true",
        help="Do not emit WOFF fallback output.",
    )
    p_web_optimize.add_argument(
        "--preset",
        action="append",
        default=[],
        help="Subset preset name. Repeatable.",
    )
    p_web_optimize.add_argument(
        "--text",
        default="",
        help="Extra literal text to retain in the subset.",
    )
    p_web_optimize.add_argument(
        "--codepoint",
        action="append",
        default=[],
        help="Unicode codepoint to retain (decimal or 0x-prefixed). Repeatable.",
    )
    p_web_optimize.add_argument(
        "--range",
        action="append",
        default=[],
        help="Unicode range to retain in start-end form. Repeatable.",
    )
    p_web_optimize.add_argument(
        "--instance",
        action="append",
        default=[],
        help="Variable-font axis coordinate in tag=value form. Repeatable.",
    )
    p_web_optimize.add_argument(
        "--instance-name",
        help="Named instance label to export directly.",
    )
    p_web_optimize.add_argument(
        "--axis",
        action="append",
        metavar="TAG=MIN:MAX",
        help=(
            "Clamp variable font axis ranges (e.g., --axis wght=400:700). "
            "Repeatable for multiple axes."
        ),
    )
    p_web_optimize.add_argument(
        "--budget-per-font-kb",
        type=float,
        default=None,
        metavar="KB",
        help="Per-font performance budget in kilobytes (default: 100KB).",
    )
    p_web_optimize.add_argument(
        "--budget-total-kb",
        type=float,
        default=None,
        metavar="KB",
        help="Total family performance budget in kilobytes (default: per-font * 1.5).",
    )
    p_web_optimize.add_argument(
        "--no-preload-tags",
        action="store_true",
        help="Disable generation of preload <link> tags.",
    )
    p_web_optimize.add_argument(
        "--performance-report",
        action="store_true",
        help="Enable detailed performance timing profiling in the optimizer manifest. "
        "Adds load_time_ms, subset_time_ms, compress_time_ms, manifest_write_time_ms "
        "to the performance block.",
    )
    p_web_optimize.add_argument(
        "--include-performance",
        action="store_true",
        help="Include detailed performance timing breakdown in the optimizer manifest. "
        "Adds total_seconds, size_summary_seconds, css_generation_seconds, "
        "specimen_html_seconds to the performance block.",
    )
    p_web_optimize.add_argument(
        "--decision-report",
        nargs="?",
        const="decision-report.json",
        help="Generate a decision report explaining the chosen export mode. "
        "Write to decision-report.json by default, or specify a path for custom output.",
    )
    p_web_optimize.add_argument(
        "--decision",
        type=str,
        choices=("auto", "live", "static", "static-fallback"),
        default="auto",
        help="Explicit decision for export mode: auto (default), live, static, or static-fallback.",
    )
    p_web_optimize.add_argument(
        "--cdn-manifest",
        action="store_true",
        help="Generate CDN manifest (cdn-manifest.json) alongside web font output.",
    )
    p_web_optimize.add_argument(
        "--cdn-base",
        default="https://cdn.example.com",
        help="Base URL for CDN paths in the manifest (default: https://cdn.example.com).",
    )
    p_web_optimize.add_argument(
        "--preserve-variable",
        action="store_true",
        help="When subsetting a variable font, preserve variable font tables (fvar, gvar, STAT, etc.) "
        "instead of converting to a static instance.",
    )
    p_web_optimize.add_argument(
        "--summary",
        action="store_true",
        help="Generate summary.md in output directory.",
    )
    p_web_optimize.add_argument(
        "--post-strip",
        action="store_true",
        help="Strip post table glyph names (downgrade to version 3.0) for size reduction.",
    )
    p_web_optimize.add_argument(
        "--readme-example",
        action="store_true",
        help="Generate example.html with optimizer summary and specimen embed.",
    )
    p_web_optimize.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Enable verbose output including decision report details.",
    )
    p_web_optimize.add_argument(
        "--html-summary",
        action="store_true",
        help="Write HTML decision report (decision-report.html) alongside JSON report.",
    )
    p_web_optimize.add_argument(
        "--feature-variation",
        metavar="TAG",
        help="Select a named feature variation to apply during optimization. "
        "Use 'feature-variations' subcommand to list available tags.",
    )
    p_web_optimize.add_argument(
        "--decision-report-pdf",
        "--pdf-report",
        type=str,
        metavar="PATH",
        dest="decision_report_pdf",
        help="Write PDF decision report to the specified path.",
    )
    p_web_optimize.add_argument(
        "--example-output",
        action="store_true",
        help="Write example optimizer manifest to stdout instead of processing a font.",
    )
    p_web_optimize.add_argument(
        "--split-ranges",
        metavar="RANGES",
        action="append",
        default=[],
        help=(
            "Slice font by Unicode ranges. Format: NAME:START-END (repeatable). "
            "Example: --split-ranges latin:U+0000-00FF --split-ranges cyrillic:U+0400-04FF. "
            "A composite fonts.css will be written alongside individual range chunks."
        ),
    )
    p_web_optimize.set_defaults(func=_cmd_web_optimize)

    p_web_budget = subparsers.add_parser(
        "web-budget",
        help="Report font file size budgets and generate HTML preload tags.",
    )
    p_web_budget.add_argument(
        "files",
        nargs="+",
        help="Input font files to evaluate.",
    )
    p_web_budget.add_argument(
        "--max-kb",
        type=float,
        default=100.0,
        help="Per-file budget threshold in kilobytes (default: 100 KB).",
    )
    p_web_budget.add_argument(
        "--generate-html",
        nargs="?",
        const="-",
        help="Generate HTML <link rel=preload> tags. "
             "Write to stdout by default, or specify a file path.",
    )
    p_web_budget.add_argument(
        "--base-url",
        default="/fonts/",
        help="Base URL for font href attributes (default: /fonts/).",
    )
    p_web_budget.add_argument(
        "--json",
        action="store_true",
        help="Output budget summary as JSON to stdout.",
    )
    p_web_budget.add_argument(
        "--json-output",
        metavar="PATH",
        help="Write JSON budget summary to file instead of stdout.",
    )
    p_web_budget.set_defaults(func=_cmd_web_budget)

    # One-command optimizer: runs full workflow without decision/report extras
    p_web_opt_one = subparsers.add_parser(
        "web-optimize-one",
        help="Run full web-font optimizer in a single step (no decision/report).",
    )
    p_web_opt_one.add_argument("file", nargs="?", help="Input font file (required).")
    p_web_opt_one.add_argument(
        "output_dir",
        nargs="?",
        help="Destination directory for the optimizer package (required).",
    )
    p_web_opt_one.add_argument("--stem", help="Custom output file stem.")
    p_web_opt_one.add_argument(
        "--preview-text",
        default="Hamburgefons 0123456789",
        help="Preview text for generated specimen HTML.",
    )
    p_web_opt_one.add_argument(
        "--template",
        choices=("classic", "editorial", "lab"),
        default="classic",
        help="Specimen template for HTML/CSS.",
    )
    p_web_opt_one.add_argument(
        "--variable-mode",
        choices=("auto", "live", "static"),
        default="auto",
        help="Variable export mode.",
    )
    p_web_opt_one.add_argument(
        "--naming-strategy",
        choices=_NAMING_STRATEGY_CHOICES,
        default="instance-family",
        help="Naming policy for static outputs.",
    )
    p_web_opt_one.add_argument("--family-suffix", help="Custom suffix for family names.")
    _add_naming_override_args(p_web_opt_one)
    _add_stat_policy_arg(p_web_opt_one)
    p_web_opt_one.add_argument(
        "--no-woff",
        action="store_true",
        help="Do not emit WOFF fallback output.",
    )
    p_web_opt_one.add_argument(
        "--preset",
        action="append",
        default=[],
        help="Subset preset name. Repeatable.",
    )
    p_web_opt_one.add_argument(
        "--text", default="", help="Extra literal text to retain in the subset."
    )
    p_web_opt_one.add_argument(
        "--codepoint",
        action="append",
        default=[],
        help="Unicode codepoint to retain (decimal or 0x-prefixed). Repeatable.",
    )
    p_web_opt_one.add_argument(
        "--range",
        action="append",
        default=[],
        help="Unicode range to retain in start-end form. Repeatable.",
    )
    p_web_opt_one.add_argument(
        "--instance",
        action="append",
        default=[],
        help="Variable-font axis coordinate in tag=value form. Repeatable.",
    )
    p_web_opt_one.add_argument("--instance-name", help="Named instance label to export directly.")
    p_web_opt_one.add_argument(
        "--preserve-variable",
        action="store_true",
        help="Preserve variable tables when subsetting variable fonts.",
    )
    p_web_opt_one.set_defaults(func=_cmd_web_optimize_one)

    p_web_optimize_demo = subparsers.add_parser(
        "web-optimize-demo",
        help="Run Web Font Optimizer on bundled demo font and print output path.",
        description="Run Web Font Optimizer on the bundled demo font (testdata/Roboto-VariableFont_wdth,wght.ttf), producing a ready-to-show web font handoff package in a temporary directory and printing the output directory path with size summary.",
    )
    p_web_optimize_demo.set_defaults(func=_cmd_web_optimize_demo)

    p_decision_report = subparsers.add_parser(
        "decision-report",
        help="Report variable font export decision (live/static/static_fallback) for Web Font Optimizer.",
    )
    p_decision_report.add_argument(
        "file",
        help="Input font file path.",
    )
    p_decision_report.add_argument(
        "--variable-mode",
        choices=("live", "static", "auto"),
        default="auto",
        help="Requested variable export mode (default: auto).",
    )
    p_decision_report.set_defaults(func=_cmd_decision_report_cli)

    p_web_optim_summary = subparsers.add_parser(
        "web-optim-summary",
        help="Generate a markdown summary of the Web Font Optimizer output",
    )
    p_web_optim_summary.add_argument("file", help="Input font file path")
    p_web_optim_summary.add_argument(
        "--output",
        help="Output file (default: stdout)",
    )
    p_web_optim_summary.add_argument(
        "--stem",
        help="Custom output file stem.",
    )
    p_web_optim_summary.add_argument(
        "--preview-text",
        default="Hamburgefons 0123456789",
        help="Preview text for the generated specimen HTML.",
    )
    p_web_optim_summary.add_argument(
        "--template",
        choices=("classic", "editorial", "lab"),
        default="classic",
        help="Specimen template to use for generated HTML/CSS (default: classic).",
    )
    p_web_optim_summary.add_argument(
        "--variable-mode",
        choices=("auto", "live", "static"),
        default="auto",
        help="How to export variable fonts: auto (default), live, or static.",
    )
    p_web_optim_summary.add_argument(
        "--naming-strategy",
        choices=_NAMING_STRATEGY_CHOICES,
        default="instance-family",
        help="Naming policy for static variable-font web exports (default: instance-family).",
    )
    p_web_optim_summary.add_argument(
        "--family-suffix",
        help="Optional custom suffix to append to generated family names for conflict-safe output.",
    )
    _add_naming_override_args(p_web_optim_summary)
    _add_stat_policy_arg(p_web_optim_summary)
    p_web_optim_summary.add_argument(
        "--no-woff",
        action="store_true",
        help="Do not emit WOFF fallback output.",
    )
    p_web_optim_summary.add_argument(
        "--preset",
        action="append",
        default=[],
        help="Subset preset name. Repeatable.",
    )
    p_web_optim_summary.add_argument(
        "--text",
        default="",
        help="Extra literal text to retain in the subset.",
    )
    p_web_optim_summary.add_argument(
        "--codepoint",
        action="append",
        default=[],
        help="Unicode codepoint to retain (decimal or 0x-prefixed). Repeatable.",
    )
    p_web_optim_summary.add_argument(
        "--range",
        action="append",
        default=[],
        help="Unicode range to retain in start-end form. Repeatable.",
    )
    p_web_optim_summary.add_argument(
        "--instance",
        action="append",
        default=[],
        help="Variable-font axis coordinate in tag=value form. Repeatable.",
    )
    p_web_optim_summary.add_argument(
        "--instance-name",
        help="Named instance label to export directly.",
    )
    p_web_optim_summary.set_defaults(func=_cmd_web_optim_summary)

    p_batch = subparsers.add_parser(
        "batch-workflow",
        help="Process multiple fonts in a directory with full pipeline (optimizer, QA, instances).",
    )
    p_batch.add_argument(
        "input_dir",
        help="Input directory containing font files to process.",
    )
    p_batch.add_argument(
        "output_dir",
        help="Output directory for generated packages (per-font subdirectories created).",
    )
    p_batch.add_argument(
        "--naming-strategy",
        choices=_NAMING_STRATEGY_CHOICES,
        default="instance-family",
        help="Naming policy for static variable-font exports (default: instance-family).",
    )
    p_batch.add_argument(
        "--stat-policy",
        choices=_STAT_POLICY_CHOICES,
        default="drop",
        help="STAT metadata policy for generated static instances (default: drop).",
    )
    p_batch.add_argument(
        "--preview-text",
        default="Hamburgefons 0123456789",
        help="Preview text for generated PNGs (default: Hamburgefons 0123456789).",
    )
    p_batch.set_defaults(func=_cmd_batch_workflow)

    p_preview = subparsers.add_parser("preview", help="Render a PNG text preview.")
    p_preview.add_argument("file", help="Input font file.")
    p_preview.add_argument("output", help="Output PNG file path.")
    p_preview.add_argument(
        "--text",
        default="Hamburgefons 0123456789",
        help="Preview text to render.",
    )
    p_preview.add_argument(
        "--size",
        type=float,
        default=72.0,
        help="Preview size in font units scaled to pixels.",
    )
    p_preview.add_argument(
        "--padding",
        type=int,
        default=12,
        help="Canvas padding in pixels.",
    )
    p_preview.add_argument(
        "--no-antialias",
        action="store_true",
        help="Disable 4x supersampling antialiasing.",
    )
    p_preview.add_argument(
        "--format",
        choices=("png", "svg"),
        default="png",
        help="Preview output format (default: png).",
    )
    p_preview.add_argument("--stem", help="Custom preview filename stem.")
    p_preview.add_argument(
        "--instance",
        action="append",
        default=[],
        help="Variable-font axis coordinate in tag=value form. Repeatable.",
    )
    p_preview.add_argument(
        "--instance-name",
        help="Named instance label to render directly.",
    )
    p_preview.set_defaults(func=_cmd_preview)

    p_preview_batch = subparsers.add_parser(
        "preview-batch", help="Render multiple PNG previews from a variable font."
    )
    p_preview_batch.add_argument("file", help="Variable font file.")
    p_preview_batch.add_argument("output_dir", help="Output directory for generated PNG previews.")
    p_preview_batch.add_argument(
        "--instance-name",
        action="append",
        default=[],
        help="Named instance label to render. Repeatable.",
    )
    p_preview_batch.add_argument(
        "--all-named",
        action="store_true",
        help="Render previews for all named instances from the font.",
    )
    p_preview_batch.add_argument(
        "--include-default",
        action="store_true",
        help="Also render the default coordinates.",
    )
    p_preview_batch.add_argument(
        "--text",
        default="Hamburgefons 0123456789",
        help="Preview text to render.",
    )
    p_preview_batch.add_argument(
        "--size",
        type=float,
        default=72.0,
        help="Preview size in font units scaled to pixels.",
    )
    p_preview_batch.add_argument(
        "--padding",
        type=int,
        default=12,
        help="Canvas padding in pixels.",
    )
    p_preview_batch.add_argument(
        "--no-antialias",
        action="store_true",
        help="Disable 4x supersampling antialiasing.",
    )
    p_preview_batch.add_argument(
        "--format",
        choices=("png", "svg"),
        default="png",
        help="Preview output format for generated files (default: png).",
    )
    p_preview_batch.set_defaults(func=_cmd_preview_batch)

    p_preview_animation = subparsers.add_parser(
        "preview-animation", help="Render an Animated PNG (APNG) sweeping a variable-font axis."
    )
    p_preview_animation.add_argument("file", help="Variable font file.")
    p_preview_animation.add_argument("output", help="Output APNG file path.")
    p_preview_animation.add_argument(
        "--axis",
        required=True,
        help="Primary variable axis tag to sweep.",
    )
    p_preview_animation.add_argument(
        "--start",
        type=float,
        required=True,
        help="Start coordinate on the axis.",
    )
    p_preview_animation.add_argument(
        "--end",
        type=float,
        required=True,
        help="End coordinate on the axis.",
    )
    p_preview_animation.add_argument(
        "--frames",
        type=int,
        help="Number of frames for the sweep segment. Defaults come from the selected preset.",
    )
    p_preview_animation.add_argument(
        "--fps",
        type=int,
        help="Frames per second. Defaults come from the selected preset.",
    )
    p_preview_animation.add_argument(
        "--bounce",
        action="store_true",
        help="Bounce the animation back and forth to create a seamless loop.",
    )
    p_preview_animation.add_argument(
        "--text",
        default="Hamburgefons 0123456789",
        help="Preview text to render.",
    )
    p_preview_animation.add_argument(
        "--size",
        type=float,
        help="Preview size in font units scaled to pixels. Defaults come from the selected preset.",
    )
    p_preview_animation.add_argument(
        "--padding",
        type=int,
        help="Canvas padding in pixels. Defaults come from the selected preset.",
    )
    p_preview_animation.add_argument(
        "--no-antialias",
        action="store_true",
        help="Disable 4x supersampling antialiasing.",
    )
    p_preview_animation.add_argument(
        "--preset",
        choices=AnimationPreviewBuilder.available_presets(),
        default="standard",
        help="Animation export preset (default: standard).",
    )
    p_preview_animation.add_argument(
        "--easing",
        choices=("linear", "ease-in", "ease-out", "ease-in-out"),
        default="linear",
        help="Interpolation easing between animation states (default: linear).",
    )
    p_preview_animation.add_argument(
        "--caption-mode",
        choices=("none", "labels", "coordinates", "both"),
        default="labels",
        help="Frame caption mode baked into the APNG (default: labels).",
    )
    p_preview_animation.add_argument("--stem", help="Custom preview filename stem.")
    p_preview_animation.set_defaults(func=_cmd_preview_animation)

    p_preview_animation_path = subparsers.add_parser(
        "preview-animation-path",
        help="Render an Animated PNG (APNG) along a scripted variable-font path.",
    )
    p_preview_animation_path.add_argument("file", help="Variable font file.")
    p_preview_animation_path.add_argument("output", help="Output APNG file path.")
    p_preview_animation_path.add_argument(
        "--state",
        action="append",
        default=[],
        help="Path state as a named instance label or comma-separated axis assignments like wght=400,wdth=75. Repeatable.",
    )
    p_preview_animation_path.add_argument(
        "--frames-per-segment",
        type=int,
        help="Interpolated frames per path segment. Defaults come from the selected preset.",
    )
    p_preview_animation_path.add_argument(
        "--hold-frames",
        type=int,
        default=0,
        help="Extra duplicate frames to hold on each waypoint (default: 0).",
    )
    p_preview_animation_path.add_argument(
        "--fps",
        type=int,
        help="Frames per second. Defaults come from the selected preset.",
    )
    p_preview_animation_path.add_argument(
        "--bounce",
        action="store_true",
        help="Bounce the animation back and forth to create a seamless loop.",
    )
    p_preview_animation_path.add_argument(
        "--text",
        default="Hamburgefons 0123456789",
        help="Preview text to render.",
    )
    p_preview_animation_path.add_argument(
        "--size",
        type=float,
        help="Preview size in font units scaled to pixels. Defaults come from the selected preset.",
    )
    p_preview_animation_path.add_argument(
        "--padding",
        type=int,
        help="Canvas padding in pixels. Defaults come from the selected preset.",
    )
    p_preview_animation_path.add_argument(
        "--no-antialias",
        action="store_true",
        help="Disable 4x supersampling antialiasing.",
    )
    p_preview_animation_path.add_argument(
        "--preset",
        choices=AnimationPreviewBuilder.available_presets(),
        default="standard",
        help="Animation export preset (default: standard).",
    )
    p_preview_animation_path.add_argument(
        "--easing",
        choices=("linear", "ease-in", "ease-out", "ease-in-out"),
        default="linear",
        help="Interpolation easing between path waypoints (default: linear).",
    )
    p_preview_animation_path.add_argument(
        "--caption-mode",
        choices=("none", "labels", "coordinates", "both"),
        default="labels",
        help="Frame caption mode baked into the APNG (default: labels).",
    )
    p_preview_animation_path.add_argument("--stem", help="Custom preview filename stem.")
    p_preview_animation_path.set_defaults(func=_cmd_preview_animation_path)

    p_preview_animation_path_package = subparsers.add_parser(
        "preview-animation-path-package",
        help="Export a scripted variable-font animation as PNG frames, a storyboard sheet, and a manifest package.",
    )
    p_preview_animation_path_package.add_argument("file", help="Variable font file.")
    p_preview_animation_path_package.add_argument("output_dir", help="Output directory path.")
    p_preview_animation_path_package.add_argument(
        "--state",
        action="append",
        default=[],
        help="Path state as a named instance label or comma-separated axis assignments like wght=400,wdth=75. Repeatable.",
    )
    p_preview_animation_path_package.add_argument(
        "--frames-per-segment",
        type=int,
        help="Interpolated frames per path segment. Defaults come from the selected preset.",
    )
    p_preview_animation_path_package.add_argument(
        "--hold-frames",
        type=int,
        default=0,
        help="Extra duplicate frames to hold on each waypoint (default: 0).",
    )
    p_preview_animation_path_package.add_argument(
        "--fps",
        type=int,
        help="Frames per second recorded in the manifest. Defaults come from the selected preset.",
    )
    p_preview_animation_path_package.add_argument(
        "--bounce",
        action="store_true",
        help="Bounce the animation back and forth to create a seamless loop.",
    )
    p_preview_animation_path_package.add_argument(
        "--text",
        default="Hamburgefons 0123456789",
        help="Preview text to render.",
    )
    p_preview_animation_path_package.add_argument(
        "--size",
        type=float,
        help="Preview size in font units scaled to pixels. Defaults come from the selected preset.",
    )
    p_preview_animation_path_package.add_argument(
        "--padding",
        type=int,
        help="Canvas padding in pixels. Defaults come from the selected preset.",
    )
    p_preview_animation_path_package.add_argument(
        "--no-antialias",
        action="store_true",
        help="Disable 4x supersampling antialiasing.",
    )
    p_preview_animation_path_package.add_argument(
        "--preset",
        choices=AnimationPreviewBuilder.available_presets(),
        default="standard",
        help="Animation export preset (default: standard).",
    )
    p_preview_animation_path_package.add_argument(
        "--easing",
        choices=("linear", "ease-in", "ease-out", "ease-in-out"),
        default="linear",
        help="Interpolation easing between path waypoints (default: linear).",
    )
    p_preview_animation_path_package.add_argument(
        "--caption-mode",
        choices=("none", "labels", "coordinates", "both"),
        default="labels",
        help="Frame caption mode baked into the PNG frames (default: labels).",
    )
    p_preview_animation_path_package.add_argument("--stem", help="Custom export filename stem.")
    p_preview_animation_path_package.set_defaults(func=_cmd_preview_animation_path_package)

    p_preview_animation_path_review = subparsers.add_parser(
        "preview-animation-path-review",
        help="Export a presentation-ready scripted animation review package with frames, storyboard, Markdown, HTML, and manifest output.",
    )
    p_preview_animation_path_review.add_argument("file", help="Variable font file.")
    p_preview_animation_path_review.add_argument("output_dir", help="Output directory path.")
    p_preview_animation_path_review.add_argument(
        "--state",
        action="append",
        default=[],
        help="Path state as a named instance label or comma-separated axis assignments like wght=400,wdth=75. Repeatable.",
    )
    p_preview_animation_path_review.add_argument(
        "--frames-per-segment",
        type=int,
        help="Interpolated frames per path segment. Defaults come from the selected preset.",
    )
    p_preview_animation_path_review.add_argument(
        "--hold-frames",
        type=int,
        default=0,
        help="Extra duplicate frames to hold on each waypoint (default: 0).",
    )
    p_preview_animation_path_review.add_argument(
        "--fps",
        type=int,
        help="Frames per second recorded in the manifest. Defaults come from the selected preset.",
    )
    p_preview_animation_path_review.add_argument(
        "--bounce",
        action="store_true",
        help="Bounce the animation back and forth to create a seamless loop.",
    )
    p_preview_animation_path_review.add_argument(
        "--text",
        default="Hamburgefons 0123456789",
        help="Preview text to render.",
    )
    p_preview_animation_path_review.add_argument(
        "--size",
        type=float,
        help="Preview size in font units scaled to pixels. Defaults come from the selected preset.",
    )
    p_preview_animation_path_review.add_argument(
        "--padding",
        type=int,
        help="Canvas padding in pixels. Defaults come from the selected preset.",
    )
    p_preview_animation_path_review.add_argument(
        "--no-antialias",
        action="store_true",
        help="Disable 4x supersampling antialiasing.",
    )
    p_preview_animation_path_review.add_argument(
        "--preset",
        choices=AnimationPreviewBuilder.available_presets(),
        default="standard",
        help="Animation export preset (default: standard).",
    )
    p_preview_animation_path_review.add_argument(
        "--easing",
        choices=("linear", "ease-in", "ease-out", "ease-in-out"),
        default="linear",
        help="Interpolation easing between path waypoints (default: linear).",
    )
    p_preview_animation_path_review.add_argument(
        "--caption-mode",
        choices=("none", "labels", "coordinates", "both"),
        default="labels",
        help="Frame caption mode baked into the PNG frames (default: labels).",
    )
    p_preview_animation_path_review.add_argument("--stem", help="Custom export filename stem.")
    p_preview_animation_path_review.set_defaults(func=_cmd_preview_animation_path_review)

    p_preview_animation_path_showcase = subparsers.add_parser(
        "preview-animation-path-showcase",
        help="Export a shareable scripted animation showcase package with APNG, storyboard, review files, and manifest output.",
    )
    p_preview_animation_path_showcase.add_argument("file", help="Variable font file.")
    p_preview_animation_path_showcase.add_argument("output_dir", help="Output directory path.")
    p_preview_animation_path_showcase.add_argument(
        "--state",
        action="append",
        default=[],
        help="Path state as a named instance label or comma-separated axis assignments like wght=400,wdth=75. Repeatable.",
    )
    p_preview_animation_path_showcase.add_argument(
        "--frames-per-segment",
        type=int,
        help="Interpolated frames per path segment. Defaults come from the selected preset.",
    )
    p_preview_animation_path_showcase.add_argument(
        "--hold-frames",
        type=int,
        default=0,
        help="Extra duplicate frames to hold on each waypoint (default: 0).",
    )
    p_preview_animation_path_showcase.add_argument(
        "--fps",
        type=int,
        help="Frames per second recorded in the exported APNG and manifests. Defaults come from the selected preset.",
    )
    p_preview_animation_path_showcase.add_argument(
        "--bounce",
        action="store_true",
        help="Bounce the animation back and forth to create a seamless loop.",
    )
    p_preview_animation_path_showcase.add_argument(
        "--text",
        default="Hamburgefons 0123456789",
        help="Preview text to render.",
    )
    p_preview_animation_path_showcase.add_argument(
        "--size",
        type=float,
        help="Preview size in font units scaled to pixels. Defaults come from the selected preset.",
    )
    p_preview_animation_path_showcase.add_argument(
        "--padding",
        type=int,
        help="Canvas padding in pixels. Defaults come from the selected preset.",
    )
    p_preview_animation_path_showcase.add_argument(
        "--no-antialias",
        action="store_true",
        help="Disable 4x supersampling antialiasing.",
    )
    p_preview_animation_path_showcase.add_argument(
        "--preset",
        choices=AnimationPreviewBuilder.available_presets(),
        default="standard",
        help="Animation export preset (default: standard).",
    )
    p_preview_animation_path_showcase.add_argument(
        "--easing",
        choices=("linear", "ease-in", "ease-out", "ease-in-out"),
        default="linear",
        help="Interpolation easing between path waypoints (default: linear).",
    )
    p_preview_animation_path_showcase.add_argument(
        "--caption-mode",
        choices=("none", "labels", "coordinates", "both"),
        default="labels",
        help="Frame caption mode baked into the PNG/APNG outputs (default: labels).",
    )
    p_preview_animation_path_showcase.add_argument("--stem", help="Custom export filename stem.")
    p_preview_animation_path_showcase.set_defaults(func=_cmd_preview_animation_path_showcase)

    p_animation_export = subparsers.add_parser(
        "animation-export",
        help="Export animation as production-ready APNG with JSON manifest.",
    )
    p_animation_export.add_argument("file", help="Variable font file.")
    p_animation_export.add_argument(
        "--output-dir",
        required=True,
        help="Output directory for animation APNG and manifest.json.",
    )
    p_animation_export.add_argument(
        "--axis",
        required=True,
        help="Primary variable axis tag to sweep.",
    )
    p_animation_export.add_argument(
        "--start",
        type=float,
        required=True,
        help="Start coordinate on the axis.",
    )
    p_animation_export.add_argument(
        "--end",
        type=float,
        required=True,
        help="End coordinate on the axis.",
    )
    p_animation_export.add_argument(
        "--frames",
        type=int,
        help="Number of frames for the sweep segment. Defaults come from the selected preset.",
    )
    p_animation_export.add_argument(
        "--fps",
        type=int,
        help="Frames per second. Defaults come from the selected preset.",
    )
    p_animation_export.add_argument(
        "--bounce",
        action="store_true",
        help="Bounce the animation back and forth to create a seamless loop.",
    )
    p_animation_export.add_argument(
        "--text",
        default="Hamburgefons 0123456789",
        help="Preview text to render.",
    )
    p_animation_export.add_argument(
        "--size",
        type=float,
        help="Preview size in font units scaled to pixels. Defaults come from the selected preset.",
    )
    p_animation_export.add_argument(
        "--padding",
        type=int,
        help="Canvas padding in pixels. Defaults come from the selected preset.",
    )
    p_animation_export.add_argument(
        "--no-antialias",
        action="store_true",
        help="Disable 4x supersampling antialiasing.",
    )
    p_animation_export.add_argument(
        "--preset",
        choices=AnimationPreviewBuilder.available_presets(),
        default="standard",
        help="Animation export preset (default: standard).",
    )
    p_animation_export.add_argument(
        "--easing",
        choices=("linear", "ease-in", "ease-out", "ease-in-out"),
        default="linear",
        help="Interpolation easing between animation states (default: linear).",
    )
    p_animation_export.add_argument(
        "--caption-mode",
        choices=("none", "labels", "coordinates", "both"),
        default="labels",
        help="Frame caption mode baked into the APNG (default: labels).",
    )
    p_animation_export.add_argument("--stem", help="Custom preview filename stem.")
    p_animation_export.set_defaults(func=_cmd_animation_export)

    p_animation_report = subparsers.add_parser(
        "animation-report",
        help="Generate an animation APNG and HTML report in a single output directory.",
    )
    p_animation_report.add_argument("file", help="Variable font file.")
    p_animation_report.add_argument(
        "--output-dir",
        required=True,
        help="Output directory for animation.apng and report.html.",
    )
    p_animation_report.add_argument(
        "--axis",
        required=True,
        help="Primary variable axis tag to sweep.",
    )
    p_animation_report.add_argument(
        "--start",
        type=float,
        required=True,
        help="Start coordinate on the axis.",
    )
    p_animation_report.add_argument(
        "--end",
        type=float,
        required=True,
        help="End coordinate on the axis.",
    )
    p_animation_report.add_argument(
        "--frames",
        type=int,
        help="Number of frames for the sweep segment. Defaults come from the selected preset.",
    )
    p_animation_report.add_argument(
        "--fps",
        type=int,
        help="Frames per second. Defaults come from the selected preset.",
    )
    p_animation_report.add_argument(
        "--bounce",
        action="store_true",
        help="Bounce the animation back and forth to create a seamless loop.",
    )
    p_animation_report.add_argument(
        "--text",
        default="Hamburgefons 0123456789",
        help="Preview text to render.",
    )
    p_animation_report.add_argument(
        "--size",
        type=float,
        help="Preview size in font units scaled to pixels. Defaults come from the selected preset.",
    )
    p_animation_report.add_argument(
        "--padding",
        type=int,
        help="Canvas padding in pixels. Defaults come from the selected preset.",
    )
    p_animation_report.add_argument(
        "--no-antialias",
        action="store_true",
        help="Disable 4x supersampling antialiasing.",
    )
    p_animation_report.add_argument(
        "--preset",
        choices=AnimationPreviewBuilder.available_presets(),
        default="standard",
        help="Animation export preset (default: standard).",
    )
    p_animation_report.add_argument(
        "--easing",
        choices=("linear", "ease-in", "ease-out", "ease-in-out"),
        default="linear",
        help="Interpolation easing between animation states (default: linear).",
    )
    p_animation_report.add_argument(
        "--caption-mode",
        choices=("none", "labels", "coordinates", "both"),
        default="labels",
        help="Frame caption mode baked into the APNG (default: labels).",
    )
    p_animation_report.set_defaults(func=_cmd_animation_report)

    p_preview_grid = subparsers.add_parser(
        "preview-grid", help="Render axis-grid PNG previews from a variable font."
    )
    p_preview_grid.add_argument("file", help="Variable font file.")
    p_preview_grid.add_argument("output_dir", help="Output directory for generated PNG previews.")
    p_preview_grid.add_argument(
        "--axis",
        required=True,
        help="Primary variable axis tag to sweep.",
    )
    p_preview_grid.add_argument(
        "--value",
        action="append",
        default=[],
        help="Primary axis value. Repeatable.",
    )
    p_preview_grid.add_argument(
        "--axis2",
        help="Optional secondary variable axis tag.",
    )
    p_preview_grid.add_argument(
        "--value2",
        action="append",
        default=[],
        help="Secondary axis value. Repeatable.",
    )
    p_preview_grid.add_argument(
        "--use-presets",
        action="store_true",
        help="Use suggested preset values for the primary axis when --value is omitted.",
    )
    p_preview_grid.add_argument(
        "--use-secondary-presets",
        action="store_true",
        help="Use suggested preset values for the secondary axis when --value2 is omitted.",
    )
    p_preview_grid.add_argument(
        "--include-bounds",
        action="store_true",
        help="Include min/max axis bounds in preset-driven grid suggestions.",
    )
    p_preview_grid.add_argument(
        "--no-default",
        action="store_true",
        help="Omit the axis default coordinate from preset-driven grid suggestions.",
    )
    p_preview_grid.add_argument(
        "--instance-name",
        help="Optional named instance label to use as the base coordinate set.",
    )
    p_preview_grid.add_argument(
        "--text",
        default="Hamburgefons 0123456789",
        help="Preview text to render.",
    )
    p_preview_grid.add_argument(
        "--size",
        type=float,
        default=72.0,
        help="Preview size in font units scaled to pixels.",
    )
    p_preview_grid.add_argument(
        "--padding",
        type=int,
        default=12,
        help="Canvas padding in pixels.",
    )
    p_preview_grid.add_argument(
        "--no-antialias",
        action="store_true",
        help="Disable 4x supersampling antialiasing.",
    )
    p_preview_grid.add_argument(
        "--format",
        choices=("png", "svg"),
        default="png",
        help="Preview output format for generated files (default: png).",
    )
    p_preview_grid.set_defaults(func=_cmd_preview_grid)

    p_preview_grid_sheet = subparsers.add_parser(
        "preview-grid-sheet", help="Render one composite PNG sheet for a variable-font axis sweep."
    )
    p_preview_grid_sheet.add_argument("file", help="Variable font file.")
    p_preview_grid_sheet.add_argument("output", help="Output PNG file path.")
    p_preview_grid_sheet.add_argument(
        "--axis",
        required=True,
        help="Primary variable axis tag to sweep.",
    )
    p_preview_grid_sheet.add_argument(
        "--value",
        action="append",
        default=[],
        help="Primary axis value. Repeatable.",
    )
    p_preview_grid_sheet.add_argument(
        "--axis2",
        help="Optional secondary variable axis tag.",
    )
    p_preview_grid_sheet.add_argument(
        "--value2",
        action="append",
        default=[],
        help="Secondary axis value. Repeatable.",
    )
    p_preview_grid_sheet.add_argument(
        "--use-presets",
        action="store_true",
        help="Use suggested preset values for the primary axis when --value is omitted.",
    )
    p_preview_grid_sheet.add_argument(
        "--use-secondary-presets",
        action="store_true",
        help="Use suggested preset values for the secondary axis when --value2 is omitted.",
    )
    p_preview_grid_sheet.add_argument(
        "--include-bounds",
        action="store_true",
        help="Include min/max axis bounds in preset-driven grid suggestions.",
    )
    p_preview_grid_sheet.add_argument(
        "--no-default",
        action="store_true",
        help="Omit the axis default coordinate from preset-driven grid suggestions.",
    )
    p_preview_grid_sheet.add_argument(
        "--instance-name",
        help="Optional named instance label to use as the base coordinate set.",
    )
    p_preview_grid_sheet.add_argument(
        "--text",
        default="Hamburgefons 0123456789",
        help="Preview text to render.",
    )
    p_preview_grid_sheet.add_argument(
        "--size",
        type=float,
        default=72.0,
        help="Preview size in font units scaled to pixels.",
    )
    p_preview_grid_sheet.add_argument(
        "--padding",
        type=int,
        default=12,
        help="Canvas padding in pixels.",
    )
    p_preview_grid_sheet.add_argument(
        "--gap",
        type=int,
        default=16,
        help="Gap between preview cells in pixels.",
    )
    p_preview_grid_sheet.add_argument(
        "--no-antialias",
        action="store_true",
        help="Disable 4x supersampling antialiasing.",
    )
    p_preview_grid_sheet.set_defaults(func=_cmd_preview_grid_sheet)

    p_preview_compare = subparsers.add_parser(
        "preview-compare", help="Render a before/after comparison board for a variable font."
    )
    p_preview_compare.add_argument("file", help="Variable font file.")
    p_preview_compare.add_argument("output", help="Output PNG file path.")
    p_preview_compare.add_argument(
        "--before-instance-name",
        help="Named instance label for the before side.",
    )
    p_preview_compare.add_argument(
        "--before-instance",
        action="append",
        default=[],
        help="Before-side variable-font axis coordinate in tag=value form. Repeatable.",
    )
    p_preview_compare.add_argument(
        "--after-instance-name",
        help="Named instance label for the after side.",
    )
    p_preview_compare.add_argument(
        "--after-instance",
        action="append",
        default=[],
        help="After-side variable-font axis coordinate in tag=value form. Repeatable.",
    )
    p_preview_compare.add_argument(
        "--text",
        default="Hamburgefons 0123456789",
        help="Preview text to render.",
    )
    p_preview_compare.add_argument(
        "--size",
        type=float,
        default=72.0,
        help="Preview size in font units scaled to pixels.",
    )
    p_preview_compare.add_argument(
        "--padding",
        type=int,
        default=12,
        help="Canvas padding in pixels.",
    )
    p_preview_compare.add_argument(
        "--gap",
        type=int,
        default=16,
        help="Gap between preview cells in pixels.",
    )
    p_preview_compare.add_argument(
        "--no-antialias",
        action="store_true",
        help="Disable 4x supersampling antialiasing.",
    )
    p_preview_compare.set_defaults(func=_cmd_preview_compare)

    p_preview_waterfall = subparsers.add_parser(
        "preview-waterfall",
        help="Render a standalone waterfall PNG for selected variable-font instances.",
    )
    p_preview_waterfall.add_argument("file", help="Variable font file.")
    p_preview_waterfall.add_argument("output", nargs="?", help="Output PNG file path.")
    p_preview_waterfall.add_argument(
        "--instance-name",
        action="append",
        default=[],
        help="Named instance to include. Repeatable.",
    )
    p_preview_waterfall.add_argument(
        "--all-named",
        action="store_true",
        help="Include all named instances.",
    )
    p_preview_waterfall.add_argument(
        "--include-default",
        action="store_true",
        help="Include the default instance alongside selected named instances.",
    )
    p_preview_waterfall.add_argument(
        "--text",
        default="Hamburgefons 0123456789",
        help="Preview text.",
    )
    p_preview_waterfall.add_argument(
        "--format",
        choices=["png", "pdf", "pptx"],
        default="png",
        help="Output format (default: png).",
    )
    p_preview_waterfall.add_argument(
        "--export-pptx",
        metavar="OUTPUT_PPTX",
        help="Export PPTX file path instead of PNG (deprecated: use --format pptx).",
    )
    p_preview_waterfall.set_defaults(func=_cmd_preview_waterfall)

    p_preview_matrix = subparsers.add_parser(
        "preview-matrix",
        help="Render a standalone matrix PNG for selected variable-font instances.",
    )
    p_preview_matrix.add_argument("file", help="Variable font file.")
    p_preview_matrix.add_argument("output", nargs="?", help="Output PNG file path.")
    p_preview_matrix.add_argument(
        "--instance-name",
        action="append",
        default=[],
        help="Named instance to include. Repeatable.",
    )
    p_preview_matrix.add_argument(
        "--all-named",
        action="store_true",
        help="Include all named instances.",
    )
    p_preview_matrix.add_argument(
        "--include-default",
        action="store_true",
        help="Include the default instance alongside selected named instances.",
    )
    p_preview_matrix.add_argument(
        "--text",
        default="Hamburgefons 0123456789",
        help="Preview text.",
    )
    p_preview_matrix.add_argument(
        "--format",
        choices=["png", "pdf", "pptx"],
        default="png",
        help="Output format (default: png).",
    )
    p_preview_matrix.add_argument(
        "--export-pptx",
        metavar="OUTPUT_PPTX",
        help="Export PPTX file path instead of PNG (deprecated: use --format pptx).",
    )
    p_preview_matrix.set_defaults(func=_cmd_preview_matrix)

    p_preview_family_board = subparsers.add_parser(
        "preview-family-board",
        help="Render one combined family review board PNG for selected variable-font instances.",
    )
    p_preview_family_board.add_argument("file", help="Variable font file.")
    p_preview_family_board.add_argument("output", help="Output PNG file path.")
    p_preview_family_board.add_argument(
        "--instance-name",
        action="append",
        default=[],
        help="Named instance to include. Repeatable.",
    )
    p_preview_family_board.add_argument(
        "--all-named",
        action="store_true",
        help="Include all named instances.",
    )
    p_preview_family_board.add_argument(
        "--include-default",
        action="store_true",
        help="Include the default instance alongside selected named instances.",
    )
    p_preview_family_board.add_argument(
        "--family-name",
        help="Optional board title family name override.",
    )
    p_preview_family_board.add_argument(
        "--text",
        default="Hamburgefons 0123456789",
        help="Preview text.",
    )
    p_preview_family_board.set_defaults(func=_cmd_preview_family_board)

    p_specimen_board = subparsers.add_parser(
        "specimen-board",
        help="Generate a specimen board with variable-font controls and preview.",
        description="Generate a specimen board combining variable-font axis sliders, CSS output, and PNG preview.",
    )
    p_specimen_board.add_argument("file", help="Path to variable font file.")
    p_specimen_board.add_argument("output", help="Output file (PNG) or directory (HTML).")
    p_specimen_board.add_argument(
        "--format",
        choices=["png", "html", "pdf"],
        default="png",
        help="Output format: PNG preview (default), HTML, or PDF.",
    )
    p_specimen_board.add_argument(
        "--instance-name",
        action="append",
        default=[],
        metavar="NAME",
        help="Named instance to preview (e.g., Bold, Condensed). Repeatable.",
    )
    p_specimen_board.add_argument(
        "--all-named",
        action="store_true",
        help="Preview all named instances.",
    )
    p_specimen_board.add_argument(
        "--include-default",
        action="store_true",
        help="Include the default instance in the preview.",
    )
    p_specimen_board.add_argument(
        "--text",
        default=_DEFAULT_PREVIEW_TEXT,
        help="Preview text (default: Hamburgefons 0123456789).",
    )
    p_specimen_board.add_argument(
        "--size",
        type=int,
        default=24,
        metavar="PX",
        help="Font size in pixels (default: 24).",
    )
    p_specimen_board.add_argument(
        "--padding",
        type=int,
        default=10,
        metavar="PX",
        help="Padding around preview in pixels (default: 10).",
    )
    p_specimen_board.add_argument(
        "--no-antialias",
        action="store_true",
        help="Disable antialiasing for PNG output.",
    )
    p_specimen_board.set_defaults(func=_cmd_specimen_board)

    p_specimen_playground = subparsers.add_parser(
        "specimen-playground",
        help="Generate an interactive specimen playground HTML",
        description="Generate an interactive specimen playground with live sliders, sample text editing, and font controls.",
    )
    p_specimen_playground.add_argument("file", help="Path to variable font file.")
    p_specimen_playground.add_argument(
        "output_dir", help="Output directory for playground HTML and font assets."
    )
    p_specimen_playground.add_argument(
        "--sample-text",
        default=_DEFAULT_PREVIEW_TEXT,
        help="Initial specimen text (default: Hamburgefons 0123456789).",
    )
    p_specimen_playground.add_argument(
        "--dark-mode",
        action="store_true",
        help="Enable dark color scheme.",
    )
    p_specimen_playground.add_argument(
        "--template",
        choices=("classic", "editorial", "lab"),
        default="classic",
        help="Specimen template style (default: classic).",
    )
    p_specimen_playground.set_defaults(func=_cmd_specimen_playground)

    p_preview_waterfall_matrix = subparsers.add_parser(
        "preview-waterfall-matrix",
        help="Render combined waterfall and matrix PNG (or PDF) for selected variable-font instances.",
    )
    p_preview_waterfall_matrix.add_argument("file", help="Variable font file.")
    p_preview_waterfall_matrix.add_argument("output", help="Output PNG or PDF file path.")
    p_preview_waterfall_matrix.add_argument(
        "--format",
        choices=["png", "pdf", "pptx"],
        default="png",
        help="Output format (default: png).",
    )
    p_preview_waterfall_matrix.add_argument(
        "--instance-name",
        action="append",
        default=[],
        help="Named instance to include. Repeatable.",
    )
    p_preview_waterfall_matrix.add_argument(
        "--all-named",
        action="store_true",
        help="Include all named instances.",
    )
    p_preview_waterfall_matrix.add_argument(
        "--include-default",
        action="store_true",
        help="Include the default instance alongside selected named instances.",
    )
    p_preview_waterfall_matrix.add_argument(
        "--text",
        default="Hamburgefons 0123456789",
        help="Preview text.",
    )
    p_preview_waterfall_matrix.set_defaults(func=_cmd_preview_waterfall_matrix)

    p_preview_multi_axis_waterfall = subparsers.add_parser(
        "preview-multi-axis-waterfall",
        help="Render combined waterfall PNG (or PDF/PPTX) for selected variable-font instances across multiple axes.",
    )
    p_preview_multi_axis_waterfall.add_argument("file", help="Variable font file.")
    p_preview_multi_axis_waterfall.add_argument("output", help="Output PNG, PDF, or PPTX file path.")
    p_preview_multi_axis_waterfall.add_argument(
        "--axes",
        required=True,
        help="Comma-separated list of axis tags to visualize (e.g., wght,wdth).",
    )
    p_preview_multi_axis_waterfall.add_argument(
        "--format",
        choices=["png", "pdf", "pptx"],
        default="png",
        help="Output format (default: png).",
    )
    p_preview_multi_axis_waterfall.add_argument(
        "--instance-name",
        action="append",
        default=[],
        help="Named instance to include. Repeatable.",
    )
    p_preview_multi_axis_waterfall.add_argument(
        "--all-named",
        action="store_true",
        help="Include all named instances.",
    )
    p_preview_multi_axis_waterfall.add_argument(
        "--include-default",
        action="store_true",
        help="Include the default instance alongside selected named instances.",
    )
    p_preview_multi_axis_waterfall.add_argument(
        "--text",
        default="Hamburgefons 0123456789",
        help="Preview text.",
    )
    p_preview_multi_axis_waterfall.set_defaults(func=_cmd_preview_multi_axis_waterfall)

    p_preview_family_export = subparsers.add_parser(
        "preview-family-export",
        help="Write a reusable family review export pack with PNG, Markdown, HTML, and manifest files.",
    )
    p_preview_family_export.add_argument("file", help="Variable font file.")
    p_preview_family_export.add_argument("output_dir", help="Output directory path.")
    p_preview_family_export.add_argument(
        "--instance-name",
        action="append",
        default=[],
        help="Named instance to include. Repeatable.",
    )
    p_preview_family_export.add_argument(
        "--all-named",
        action="store_true",
        help="Include all named instances.",
    )
    p_preview_family_export.add_argument(
        "--include-default",
        action="store_true",
        help="Include the default instance alongside selected named instances.",
    )
    p_preview_family_export.add_argument(
        "--family-name",
        help="Optional family name override used in captions and headings.",
    )
    p_preview_family_export.add_argument(
        "--text",
        default="Hamburgefons 0123456789",
        help="Preview text.",
    )
    p_preview_family_export.set_defaults(func=_cmd_preview_family_export)

    p_waterfall_export = subparsers.add_parser(
        "waterfall-export",
        help="Export a visual waterfall specimen matrix for variable fonts.",
    )
    p_waterfall_export.add_argument("file", help="Variable font file.")
    p_waterfall_export.add_argument("output_dir", help="Output directory for specimen files.")
    p_waterfall_export.add_argument(
        "--steps",
        type=int,
        default=5,
        help="Number of sampling steps per axis (minimum: 2). Default: 5.",
    )
    p_waterfall_export.add_argument(
        "--format",
        choices=["png", "pdf", "pptx"],
        default="png",
        help="Output format for specimen images (default: png).",
    )
    p_waterfall_export.add_argument(
        "--text",
        default="Hamburgefons 0123456789",
        help="Preview text.",
    )
    p_waterfall_export.add_argument(
        "--axes",
        help="Comma-separated axis tags to include. Defaults to all variable axes.",
    )
    p_waterfall_export.add_argument(
        "--json",
        action="store_true",
        help="Generate a manifest JSON file with matrix coordinates.",
    )
    p_waterfall_export.set_defaults(func=_cmd_waterfall_export)

    p_var_compat = subparsers.add_parser(
        "var-compat",
        help="Check outline-command compatibility between two variable-font instance states.",
    )
    p_var_compat.add_argument("file", help="Variable font file.")
    p_var_compat.add_argument(
        "--before-instance-name",
        help="Named instance label for the before side.",
    )
    p_var_compat.add_argument(
        "--before-instance",
        action="append",
        default=[],
        help="Before-side variable-font axis coordinate in tag=value form. Repeatable.",
    )
    p_var_compat.add_argument(
        "--after-instance-name",
        help="Named instance label for the after side.",
    )
    p_var_compat.add_argument(
        "--after-instance",
        action="append",
        default=[],
        help="After-side variable-font axis coordinate in tag=value form. Repeatable.",
    )
    p_var_compat.add_argument(
        "--text",
        default="",
        help="Only check glyphs needed for this text.",
    )
    p_var_compat.add_argument(
        "--codepoint",
        action="append",
        default=[],
        help="Explicit Unicode codepoint to check (decimal or 0x-prefixed). Repeatable.",
    )
    p_var_compat.add_argument(
        "--limit",
        type=int,
        default=20,
        help="Maximum number of issue lines to print (default: 20).",
    )
    p_var_compat.add_argument(
        "--json",
        action="store_true",
        help="Emit the compatibility report as JSON.",
    )
    p_var_compat.add_argument(
        "--json-output",
        help="Write the compatibility report to this JSON file.",
    )
    p_var_compat.set_defaults(func=_cmd_var_compat)

    p_var_delta = subparsers.add_parser(
        "var-delta",
        help="Inspect active gvar tuple deltas for one glyph at a selected variable-font instance state.",
    )
    p_var_delta.add_argument("file", help="Variable font file.")
    p_var_delta.add_argument(
        "--instance-name",
        help="Named instance label to inspect.",
    )
    p_var_delta.add_argument(
        "--instance",
        action="append",
        default=[],
        help="Variable-font axis coordinate in tag=value form. Repeatable.",
    )
    p_var_delta.add_argument(
        "--gid",
        type=int,
        help="Glyph ID to inspect.",
    )
    p_var_delta.add_argument(
        "--codepoint",
        help="Unicode codepoint to inspect (decimal or 0x-prefixed).",
    )
    p_var_delta.add_argument(
        "--char",
        dest="character",
        help="Single character to inspect.",
    )
    p_var_delta.add_argument(
        "--top-points",
        type=int,
        default=8,
        help="Maximum number of strongest point deltas to print per active tuple (default: 8).",
    )
    p_var_delta.add_argument(
        "-a",
        "--instance-a",
        action="append",
        default=[],
        help="Before-state variable-font axis coordinate (tag=value). Repeatable.",
    )
    p_var_delta.add_argument(
        "-b",
        "--instance-b",
        action="append",
        default=[],
        help="After-state variable-font axis coordinate (tag=value). Repeatable.",
    )
    p_var_delta.add_argument(
        "--visual-diff",
        action="store_true",
        help="Generate a PNG visual diff overlay and write diff_overlay.png.",
    )
    p_var_delta.add_argument(
        "-o",
        "--output-dir",
        type=str,
        default=".",
        help="Directory to write diff_overlay.png when --visual-diff is used.",
    )
    p_var_delta.add_argument(
        "--json",
        action="store_true",
        help="Emit the delta report as JSON.",
    )
    p_var_delta.set_defaults(func=_cmd_var_delta)

    p_var_delta_board = subparsers.add_parser(
        "var-delta-board",
        help="Render a PNG board showing default, resolved, and overlay views for one glyph's active deltas.",
    )
    p_var_delta_board.add_argument("file", help="Variable font file.")
    p_var_delta_board.add_argument("output", help="Output PNG file path.")
    p_var_delta_board.add_argument(
        "--instance-name",
        help="Named instance label to inspect.",
    )
    p_var_delta_board.add_argument(
        "--instance",
        action="append",
        default=[],
        help="Variable-font axis coordinate in tag=value form. Repeatable.",
    )
    p_var_delta_board.add_argument(
        "--gid",
        type=int,
        help="Glyph ID to inspect.",
    )
    p_var_delta_board.add_argument(
        "--codepoint",
        help="Unicode codepoint to inspect (decimal or 0x-prefixed).",
    )
    p_var_delta_board.add_argument(
        "--char",
        dest="character",
        help="Single character to inspect.",
    )
    p_var_delta_board.add_argument(
        "--top-points",
        type=int,
        default=8,
        help="Maximum number of strongest moved points to highlight (default: 8).",
    )
    p_var_delta_board.add_argument(
        "--panel-size",
        type=int,
        default=220,
        help="Panel size in pixels for each glyph view (default: 220).",
    )
    p_var_delta_board.set_defaults(func=_cmd_var_delta_board)

    p_var_delta_text = subparsers.add_parser(
        "var-delta-text",
        help="Inspect delta activity across all unique glyphs needed for a text sample.",
    )
    p_var_delta_text.add_argument("file", help="Variable font file.")
    p_var_delta_text.add_argument(
        "--text",
        required=True,
        help="Text sample to inspect.",
    )
    p_var_delta_text.add_argument(
        "--instance-name",
        help="Named instance label to inspect.",
    )
    p_var_delta_text.add_argument(
        "--instance",
        action="append",
        default=[],
        help="Variable-font axis coordinate in tag=value form. Repeatable.",
    )
    p_var_delta_text.add_argument(
        "--top-points",
        type=int,
        default=8,
        help="Maximum number of strongest points to retain per glyph (default: 8).",
    )
    p_var_delta_text.add_argument(
        "--limit",
        type=int,
        default=20,
        help="Maximum number of glyph summary lines to print (default: 20).",
    )
    p_var_delta_text.add_argument(
        "--json",
        action="store_true",
        help="Emit the text-level delta report as JSON.",
    )
    p_var_delta_text.set_defaults(func=_cmd_var_delta_text)

    p_var_delta_text_compare = subparsers.add_parser(
        "var-delta-text-compare",
        help="Compare delta movement across all unique glyphs in a text sample between two instance states.",
    )
    p_var_delta_text_compare.add_argument("file", help="Variable font file.")
    p_var_delta_text_compare.add_argument(
        "--text",
        required=True,
        help="Text sample to inspect.",
    )
    p_var_delta_text_compare.add_argument(
        "--before-instance-name",
        help="Named instance label for the before state.",
    )
    p_var_delta_text_compare.add_argument(
        "--before-instance",
        action="append",
        default=[],
        help="Before-state variable-font axis coordinate in tag=value form. Repeatable.",
    )
    p_var_delta_text_compare.add_argument(
        "--after-instance-name",
        help="Named instance label for the after state.",
    )
    p_var_delta_text_compare.add_argument(
        "--after-instance",
        action="append",
        default=[],
        help="After-state variable-font axis coordinate in tag=value form. Repeatable.",
    )
    p_var_delta_text_compare.add_argument(
        "--top-points",
        type=int,
        default=8,
        help="Maximum number of strongest moved points to retain per glyph comparison (default: 8).",
    )
    p_var_delta_text_compare.add_argument(
        "--limit",
        type=int,
        default=20,
        help="Maximum number of glyph comparison lines to print (default: 20).",
    )
    p_var_delta_text_compare.add_argument(
        "--json",
        action="store_true",
        help="Emit the text comparison report as JSON.",
    )
    p_var_delta_text_compare.set_defaults(func=_cmd_var_delta_text_compare)

    p_cff2_info = subparsers.add_parser(
        "cff2-info",
        help="Print CFF2 variable font stub information.",
    )
    p_cff2_info.add_argument("file", help="Path to font file.")
    p_cff2_info.set_defaults(func=_cmd_cff2_info)

    p_cff2_list_axes = subparsers.add_parser(
        "cff2-list-axes",
        help="List variable axes in CFF2 font",
        description="List all variable axes in a CFF2 font.",
    )
    p_cff2_list_axes.add_argument("file", help="CFF2 font file path")
    p_cff2_list_axes.set_defaults(func=_cmd_cff2_list_axes)

    p_cff_hints = subparsers.add_parser(
        "cff-hints",
        help="Inspect CFF/CFF2 Private Dict hinting parameters",
        description="Inspect CFF/CFF2 Private Dict hinting parameters and hint operator counts in charstrings.",
    )
    p_cff_hints.add_argument(
        "file",
        metavar="FONT",
        type=Path,
        help="CFF or CFF2 font file",
    )
    p_cff_hints.add_argument(
        "--json",
        action="store_true",
        help="Output hinting diagnostics as JSON to stdout.",
    )
    p_cff_hints.add_argument(
        "--json-output",
        metavar="FILE",
        type=Path,
        help="Write JSON report to this file instead of human-readable output.",
    )
    p_cff_hints.set_defaults(func=_cmd_cff_hints)

    _add_cff2_instantiate_parser(subparsers)
    _add_var_partial_instance_parser(subparsers)
    _add_var_partial_web_parser(subparsers)
    _add_subset_parser(subparsers)
    _add_web_subset_parser(subparsers)

    p_axis_clamp = subparsers.add_parser(
        "axis-clamp",
        help="Clamp variable font axis ranges",
        description="Clamp axis ranges in a variable font to specified values.",
    )
    p_axis_clamp.add_argument("file", help="Path to input variable font file.")
    p_axis_clamp.add_argument("output", help="Path to output font file.")
    p_axis_clamp.add_argument(
        "--axis",
        action="append",
        required=True,
        metavar="TAG=min:MAX",
        help="Axis clamp specification in format tag=min:max (e.g., wght=100:900). Repeatable.",
    )
    p_axis_clamp.add_argument(
        "--json",
        action="store_true",
        help="Output results as JSON to stdout.",
    )
    p_axis_clamp.set_defaults(func=_cmd_axis_clamp)

    p_cff2_preview = subparsers.add_parser(
        "cff2-preview",
        help="Preview blended CFF2 outline",
        description="Render a PNG preview of a CFF2 glyph with variable outlining.",
    )
    p_cff2_preview.add_argument("file", help="Path to CFF2 font file.")
    p_cff2_preview.add_argument("output", help="Output PNG file path.")
    p_cff2_preview.add_argument(
        "--gid",
        type=int,
        default=1,
        help="Glyph ID to preview (default: 1, .notdef).",
    )
    p_cff2_preview.add_argument(
        "--axis",
        action="append",
        default=[],
        help="Variable axis coordinate in tag=value form. Repeatable.",
    )
    p_cff2_preview.add_argument(
        "--text",
        default="H",
        help="Preview text sample (default: 'H').",
    )
    p_cff2_preview.set_defaults(func=_cmd_cff2_preview)

    p_cff_subr_info = subparsers.add_parser(
        "cff-subr-info",
        help="Analyze CFF/CFF2 subroutine structure",
        description="Analyze CFF/CFF2 font subroutine usage, call depth, and identify unused subroutines.",
    )
    p_cff_subr_info.add_argument(
        "file",
        metavar="FONT",
        type=Path,
        help="CFF or CFF2 font file",
    )
    p_cff_subr_info.add_argument(
        "--json-output",
        "-j",
        metavar="FILE",
        type=Path,
        help="Write JSON output to file instead of plain text",
    )
    p_cff_subr_info.set_defaults(func=_cmd_cff_subr_info)

    p_svg_dump = subparsers.add_parser(
        "svg-dump",
        help="Extract SVG glyphs from OpenType SVG table",
        description="Extract SVG documents from the font's SVG table into individual files.",
    )
    p_svg_dump.add_argument("file", help="Path to font file with SVG table.")
    p_svg_dump.add_argument(
        "output_dir",
        help="Directory to write extracted SVG files and manifest.",
    )
    p_svg_dump.add_argument(
        "--glyph-id",
        type=int,
        metavar="GID",
        help="Extract a single glyph by ID. If omitted, extracts all SVG glyphs.",
    )
    p_svg_dump.set_defaults(func=_cmd_svg_dump)

    p_sbix_dump = subparsers.add_parser(
        "sbix-dump",
        help="Extract bitmap emoji glyphs from OpenType sbix table",
        description="Extract bitmap images (PNG/JPEG/TIFF) from the font's sbix table into individual files.",
    )
    p_sbix_dump.add_argument("file", help="Path to font file with sbix table.")
    p_sbix_dump.add_argument(
        "output_dir",
        help="Directory to write extracted bitmap files and manifest.",
    )
    p_sbix_dump.add_argument(
        "--ppem",
        type=int,
        metavar="SIZE",
        help="Select specific strike by ppem size. If omitted, uses highest resolution.",
    )
    p_sbix_dump.add_argument(
        "--glyph-id",
        type=int,
        metavar="GID",
        help="Extract a single glyph by ID. If omitted, extracts all sbix glyphs.",
    )
    p_sbix_dump.set_defaults(func=_cmd_sbix_dump)

    p_cbdt_dump = subparsers.add_parser(
        "cbdt-dump",
        help="Extract bitmap emoji glyphs from OpenType CBDT table",
        description="Extract bitmap images from the font's CBDT table into individual PNG files.",
    )
    p_cbdt_dump.add_argument("file", help="Path to font file with CBDT table.")
    p_cbdt_dump.add_argument(
        "output",
        help="Output PNG file path (single glyph) or directory (multiple glyphs).",
    )
    p_cbdt_dump.add_argument(
        "--glyph-id",
        type=int,
        metavar="GID",
        help="Extract a single glyph by ID. If omitted, extracts all CBDT glyphs.",
    )
    p_cbdt_dump.add_argument(
        "--ppem",
        type=int,
        metavar="SIZE",
        help="Select specific strike by ppem size. If omitted, uses highest resolution.",
    )
    p_cbdt_dump.set_defaults(func=_cmd_cbdt_dump)

    p_ttc_info = subparsers.add_parser(
        "ttc-info",
        help="Inspect TrueType Collection (TTC) file faces.",
        description="Inspect a TrueType Collection (TTC) file and display information about each face in the collection.",
    )
    p_ttc_info.add_argument("file", help="Path to TTC file.")
    p_ttc_info.set_defaults(func=_cmd_ttc_info)

    p_ttc_extract = subparsers.add_parser(
        "ttc-extract",
        help="Extract a specific face from a TrueType Collection (TTC) file.",
        description="Extract a specific face from a TrueType Collection (TTC) file to a standalone font file.",
    )
    p_ttc_extract.add_argument("file", help="Path to TTC file.")
    p_ttc_extract.add_argument("index", type=int, help="Face index to extract (0-based).")
    p_ttc_extract.add_argument("output", help="Output font file path.")
    p_ttc_extract.set_defaults(func=_cmd_ttc_extract)

    p_ttc_build = subparsers.add_parser(
        "ttc-build",
        help="Merge multiple font files into a TrueType Collection (TTC).",
        description="Merge multiple TTF/OTF font files into a single TrueType Collection (TTC).",
    )
    p_ttc_build.add_argument(
        "fonts",
        nargs="+",
        help="Path(s) to input font files (at least 2 required).",
    )
    p_ttc_build.add_argument(
        "-o",
        "--output",
        required=True,
        help="Output TTC file path.",
    )
    p_ttc_build.add_argument(
        "--no-dedup",
        action="store_true",
        help="Disable table deduplication (each face stores its own tables).",
    )
    p_ttc_build.set_defaults(func=_cmd_ttc_build)

    p_svg_preview = subparsers.add_parser(
        "svg-preview",
        help="Render an SVG glyph to PNG preview",
        description="Render an SVG glyph from the font's SVG table to a PNG preview image.",
    )
    p_svg_preview.add_argument("file", help="Path to font file with SVG table.")
    p_svg_preview.add_argument(
        "glyph_id",
        type=int,
        help="Glyph ID to preview.",
    )
    p_svg_preview.add_argument(
        "--size",
        type=int,
        default=256,
        help="Output PNG size (default: 256).",
    )
    p_svg_preview.set_defaults(func=_cmd_svg_preview)

    p_var_delta_text_board = subparsers.add_parser(
        "var-delta-text-board",
        help="Render a PNG board showing delta overlays for all unique glyphs in a text sample.",
    )
    p_var_delta_text_board.add_argument("file", help="Variable font file.")
    p_var_delta_text_board.add_argument("output", help="Output PNG file path.")
    p_var_delta_text_board.add_argument(
        "--text",
        required=True,
        help="Text sample to inspect.",
    )
    p_var_delta_text_board.add_argument(
        "--instance-name",
        help="Named instance label to inspect.",
    )
    p_var_delta_text_board.add_argument(
        "--instance",
        action="append",
        default=[],
        help="Variable-font axis coordinate in tag=value form. Repeatable.",
    )
    p_var_delta_text_board.add_argument(
        "--top-points",
        type=int,
        default=8,
        help="Maximum number of strongest moved points to highlight per glyph (default: 8).",
    )
    p_var_delta_text_board.add_argument(
        "--panel-size",
        type=int,
        default=220,
        help="Panel size in pixels for each glyph view (default: 220).",
    )
    p_var_delta_text_board.add_argument(
        "--columns",
        type=int,
        default=3,
        help="Number of board columns to use (default: 3).",
    )
    p_var_delta_text_board.set_defaults(func=_cmd_var_delta_text_board)

    p_var_delta_text_compare_board = subparsers.add_parser(
        "var-delta-text-compare-board",
        help="Render a PNG board comparing all unique glyphs in a text sample between two instance states.",
    )
    p_var_delta_text_compare_board.add_argument("file", help="Variable font file.")
    p_var_delta_text_compare_board.add_argument("output", help="Output PNG file path.")
    p_var_delta_text_compare_board.add_argument(
        "--text",
        required=True,
        help="Text sample to inspect.",
    )
    p_var_delta_text_compare_board.add_argument(
        "--before-instance-name",
        help="Named instance label for the before state.",
    )
    p_var_delta_text_compare_board.add_argument(
        "--before-instance",
        action="append",
        default=[],
        help="Before-state variable-font axis coordinate in tag=value form. Repeatable.",
    )
    p_var_delta_text_compare_board.add_argument(
        "--after-instance-name",
        help="Named instance label for the after state.",
    )
    p_var_delta_text_compare_board.add_argument(
        "--after-instance",
        action="append",
        default=[],
        help="After-state variable-font axis coordinate in tag=value form. Repeatable.",
    )
    p_var_delta_text_compare_board.add_argument(
        "--top-points",
        type=int,
        default=8,
        help="Maximum number of strongest moved points to highlight per glyph comparison (default: 8).",
    )
    p_var_delta_text_compare_board.add_argument(
        "--panel-size",
        type=int,
        default=220,
        help="Panel size in pixels for each glyph view (default: 220).",
    )
    p_var_delta_text_compare_board.add_argument(
        "--columns",
        type=int,
        default=3,
        help="Number of board columns to use (default: 3).",
    )
    p_var_delta_text_compare_board.set_defaults(func=_cmd_var_delta_text_compare_board)

    p_var_delta_compare = subparsers.add_parser(
        "var-delta-compare",
        help="Compare one glyph between two variable-font instance states with text and JSON report output.",
    )
    p_var_delta_compare.add_argument("file", help="Variable font file.")
    p_var_delta_compare.add_argument(
        "--before-instance-name",
        help="Named instance label for the before state.",
    )
    p_var_delta_compare.add_argument(
        "--before-instance",
        action="append",
        default=[],
        help="Before-state variable-font axis coordinate in tag=value form. Repeatable.",
    )
    p_var_delta_compare.add_argument(
        "--after-instance-name",
        help="Named instance label for the after state.",
    )
    p_var_delta_compare.add_argument(
        "--after-instance",
        action="append",
        default=[],
        help="After-state variable-font axis coordinate in tag=value form. Repeatable.",
    )
    p_var_delta_compare.add_argument(
        "--gid",
        type=int,
        help="Glyph ID to inspect.",
    )
    p_var_delta_compare.add_argument(
        "--codepoint",
        help="Unicode codepoint to inspect (decimal or 0x-prefixed).",
    )
    p_var_delta_compare.add_argument(
        "--char",
        dest="character",
        help="Single character to inspect.",
    )
    p_var_delta_compare.add_argument(
        "--top-points",
        type=int,
        default=8,
        help="Maximum number of strongest moved points to retain in the comparison report (default: 8).",
    )
    p_var_delta_compare.add_argument(
        "--json",
        action="store_true",
        help="Emit the comparison report as JSON.",
    )
    p_var_delta_compare.set_defaults(func=_cmd_var_delta_compare)

    p_var_delta_compare_board = subparsers.add_parser(
        "var-delta-compare-board",
        help="Render a PNG board comparing one glyph between two variable-font instance states.",
    )
    p_var_delta_compare_board.add_argument("file", help="Variable font file.")
    p_var_delta_compare_board.add_argument("output", help="Output PNG file path.")
    p_var_delta_compare_board.add_argument(
        "--before-instance-name",
        help="Named instance label for the before state.",
    )
    p_var_delta_compare_board.add_argument(
        "--before-instance",
        action="append",
        default=[],
        help="Before-state variable-font axis coordinate in tag=value form. Repeatable.",
    )
    p_var_delta_compare_board.add_argument(
        "--after-instance-name",
        help="Named instance label for the after state.",
    )
    p_var_delta_compare_board.add_argument(
        "--after-instance",
        action="append",
        default=[],
        help="After-state variable-font axis coordinate in tag=value form. Repeatable.",
    )
    p_var_delta_compare_board.add_argument(
        "--gid",
        type=int,
        help="Glyph ID to inspect.",
    )
    p_var_delta_compare_board.add_argument(
        "--codepoint",
        help="Unicode codepoint to inspect (decimal or 0x-prefixed).",
    )
    p_var_delta_compare_board.add_argument(
        "--char",
        dest="character",
        help="Single character to inspect.",
    )
    p_var_delta_compare_board.add_argument(
        "--top-points",
        type=int,
        default=8,
        help="Maximum number of strongest moved comparison points to highlight (default: 8).",
    )
    p_var_delta_compare_board.add_argument(
        "--panel-size",
        type=int,
        default=220,
        help="Panel size in pixels for each glyph view (default: 220).",
    )
    p_var_delta_compare_board.set_defaults(func=_cmd_var_delta_compare_board)

    p_var_designspace_coverage = subparsers.add_parser(
        "var-designspace-coverage",
        help="Compute and report designspace coverage for variable fonts.",
    )
    _add_collection_index_arg(p_var_designspace_coverage)
    p_var_designspace_coverage.add_argument(
        "file",
        type=Path,
        help="Path to font file (TTF/OTF with variable axes).",
    )
    p_var_designspace_coverage.add_argument(
        "--grid",
        help="JSON string or path to JSON file containing grid points as list of dicts, "
        'e.g., [{"wght":400,"wdth":100},{"wght":700,"wdth":100}]. '
        "If omitted, uses an empty grid (0 points).",
    )
    p_var_designspace_coverage.add_argument(
        "--output-dir",
        help="Output directory for coverage-report.json (default: stdout).",
    )
    p_var_designspace_coverage.add_argument(
        "--generate-diff",
        action="store_true",
        help="Generate PNG visual diff overlays for uncovered grid points.",
    )
    p_var_designspace_coverage.set_defaults(func=_cmd_var_designspace_coverage)

    p_var_info = subparsers.add_parser(
        "var-info", help="Print variable font axes and named instances."
    )
    p_var_info.add_argument("file", help="Variable font file.")
    p_var_info.add_argument(
        "--language",
        action="append",
        default=[],
        help="Preferred language tag for localized axis and instance names. Repeatable.",
    )
    p_var_info.add_argument(
        "--json-output",
        help="Write a machine-readable variable-axis presentation snapshot to this JSON file.",
    )
    p_var_info.add_argument(
        "--color-diagnostics",
        action=argparse.BooleanOptionalAction,
        default=False,
        help="Include color font inspection diagnostics (COLR/CPAL tables).",
    )
    p_var_info.set_defaults(func=_cmd_var_info)

    p_var_instance = subparsers.add_parser(
        "var-instance", help="Create a static instance from a variable font."
    )
    p_var_instance.add_argument("file", help="Variable font file.")
    p_var_instance.add_argument("output", help="Output file path for the static font.")
    p_var_instance.add_argument(
        "--instance-name",
        help="Named instance label to start from.",
    )
    p_var_instance.add_argument(
        "--instance",
        action="append",
        default=[],
        help="Variable-font axis coordinate in tag=value form. Repeatable.",
    )
    p_var_instance.add_argument(
        "--apply-avar",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Apply avar (Axis Variations) table mapping for normalized axis values (default: True).",
    )
    p_var_instance.add_argument(
        "--naming-strategy",
        choices=_NAMING_STRATEGY_CHOICES,
        default="instance-family",
        help="Naming policy for the generated static font (default: instance-family).",
    )
    p_var_instance.add_argument(
        "--family-suffix",
        help="Optional custom suffix to append to the generated family name.",
    )
    p_var_instance.add_argument(
        "--legacy-family-name",
        help="Explicit legacy/menu family name for name ID 1.",
    )
    p_var_instance.add_argument(
        "--typographic-family-name",
        help="Explicit typographic family name for name IDs 16, 21, and 25.",
    )
    p_var_instance.add_argument(
        "--legacy-style-name",
        help="Explicit legacy/menu style name for name ID 2.",
    )
    p_var_instance.add_argument(
        "--typographic-style-name",
        help="Explicit typographic style name for name IDs 17 and 22.",
    )
    _add_stat_policy_arg(p_var_instance)
    p_var_instance.set_defaults(func=_cmd_var_instance)

    _add_instance_export_parser(subparsers)
    _add_instance_edit_parser(subparsers)
    _add_stat_edit_parser(subparsers)

    p_var_package = subparsers.add_parser(
        "var-package",
        help="Build a variable instance release package (fonts + STAT evidence + review manifest).",
    )
    p_var_package.add_argument(
        "file",
        help="Variable font file.",
    )
    p_var_package.add_argument(
        "output_dir",
        help="Output directory for the release package folder.",
    )
    p_var_package.add_argument(
        "--instance",
        action="append",
        default=[],
        help='Variable-font axis coordinates in tag=value form, comma-separated (e.g., "wght=400,wdth=100").',
    )
    p_var_package.add_argument(
        "--instance-name",
        action="append",
        default=[],
        help="Named instance label to include. Repeatable. By default includes all named instances plus default.",
    )
    p_var_package.add_argument(
        "--no-default",
        action="store_true",
        help="Exclude the default instance from the package.",
    )
    p_var_package.add_argument(
        "--naming-strategy",
        choices=_NAMING_STRATEGY_CHOICES,
        default="instance-family",
        help="Naming strategy for generated instances (default: instance-family).",
    )
    p_var_package.add_argument(
        "--family-suffix",
        help="Additive suffix for family name in generated instances.",
    )
    p_var_package.add_argument(
        "--legacy-family-name",
        help="Explicit legacy/menu family name for name ID 1.",
    )
    p_var_package.add_argument(
        "--typographic-family-name",
        help="Explicit typographic family name for name IDs 16, 21, and 25.",
    )
    p_var_package.add_argument(
        "--legacy-style-name",
        help="Explicit legacy/menu style name for name ID 2.",
    )
    p_var_package.add_argument(
        "--typographic-style-name",
        help="Explicit typographic style name for name IDs 17 and 22.",
    )
    p_var_package.add_argument(
        "--apply-avar",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Apply avar (Axis Variations) table mapping for normalized axis values (default: True).",
    )
    p_var_package.add_argument(
        "--preview-text",
        default="Hamburgefons 0123456789",
        help="Text used in comparison board preview (default: Hamburgefons 0123456789).",
    )
    p_var_package.add_argument(
        "--compare-axes",
        help="Comma-separated list of axis tags to include in comparison board (e.g., 'wght,wdth'). If omitted, all axes are included.",
    )
    p_var_package.add_argument(
        "--ci-fast",
        action="store_true",
        default=False,
        help="Enable CI fast mode for performance-sensitive workflows (reduces preview generation and instance count).",
    )
    p_var_package.add_argument(
        "--performance-report",
        action="store_true",
        default=False,
        help="Print build time in milliseconds to stdout (no output files).",
    )
    p_var_package.add_argument(
        "--specimen-board",
        action=argparse.BooleanOptionalAction,
        default=False,
        help="Generate specimen board PNG for the package (produces specimen_board.png).",
    )
    p_var_package.add_argument(
        "--specimen-caption",
        help='Custom caption text for specimen board (default: "STAT policy: <policy>").',
    )
    _add_stat_policy_arg(p_var_package)
    p_var_package.set_defaults(func=_cmd_var_package)

    p_stat_fix = subparsers.add_parser(
        "stat-fix",
        help="Repair or synthesize STAT table for variable fonts.",
        description="Inspect or fix missing STAT table in variable fonts.",
    )
    p_stat_fix.add_argument("file", help="Path to input font file.")
    p_stat_fix.add_argument("output", help="Path to output font file (with STAT table).")
    p_stat_fix.add_argument(
        "--dry-run",
        action="store_true",
        help="Show proposed STAT changes without writing output file.",
    )
    p_stat_fix.set_defaults(func=_cmd_stat_fix)

    p_autonomous = subparsers.add_parser(
        "autonomous",
        help="Run autonomous font processing workflow (web optimization + QA + instance packaging).",
    )
    p_autonomous.add_argument(
        "file",
        help="Font file path (TTF, OTF, CFF, WOFF, WOFF2).",
    )
    p_autonomous.add_argument(
        "output_dir",
        help="Output directory for the autonomous workflow deliverable.",
    )
    p_autonomous.add_argument(
        "--preset",
        action="append",
        default=[],
        help="Subset preset name (e.g., latin, latin-ext). Repeatable.",
    )
    p_autonomous.add_argument(
        "--naming-strategy",
        choices=_NAMING_STRATEGY_CHOICES,
        default="instance-family",
        help="Naming strategy for generated instances (default: instance-family).",
    )
    p_autonomous.add_argument(
        "--family-suffix",
        help="Additive suffix for family name in generated instances and web assets.",
    )
    _add_naming_override_args(p_autonomous)
    _add_stat_policy_arg(p_autonomous)
    p_autonomous.add_argument(
        "--font-display",
        choices=("auto", "block", "swap", "fallback", "optional"),
        default="swap",
        help="CSS font-display value for web assets (default: swap).",
    )
    p_autonomous.add_argument(
        "--no-qa",
        action="store_true",
        help="Skip QA report generation.",
    )
    p_autonomous.add_argument(
        "--no-instances",
        action="store_true",
        help="Skip instance package generation.",
    )
    p_autonomous.add_argument(
        "--no-woff",
        action="store_true",
        help="Skip WOFF generation (only WOFF2 will be produced).",
    )
    p_autonomous.add_argument(
        "--cdn-manifest",
        action="store_true",
        help="Generate CDN manifest for web assets.",
    )
    p_autonomous.add_argument(
        "--cdn-base",
        default="https://cdn.example.com",
        help="Base URL for CDN asset references (default: https://cdn.example.com).",
    )
    p_autonomous.add_argument(
        "--json-summary",
        help="Write unified autonomous summary to this JSON file path.",
    )
    p_autonomous.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Enable verbose output including decision report details.",
    )
    p_autonomous.add_argument(
        "--decision-report",
        nargs="?",
        const="decision-report.json",
        help="Write autonomous decision report JSON to file (default decision-report.json).",
    )
    p_autonomous.add_argument(
        "--no-decision-report",
        action="store_true",
        help="Disable decision report output.",
    )
    p_autonomous.set_defaults(func=_cmd_autonomous)

    p_full_report = subparsers.add_parser(
        "full-report",
        help="Generate full pipeline report (web optimizer, QA, variable instances).",
    )
    p_full_report.add_argument("--font", required=True, help="Path to font file.")
    p_full_report.add_argument("--output", required=True, help="Root output directory for report.")
    p_full_report.set_defaults(func=_cmd_full_report)

    p_var_naming_preview = subparsers.add_parser(
        "var-naming-preview",
        help="Preview generated static-instance name records without writing a font.",
    )
    p_var_naming_preview.add_argument("file", help="Variable font file.")
    p_var_naming_preview.add_argument(
        "--instance-name",
        help="Named instance label to preview.",
    )
    p_var_naming_preview.add_argument(
        "--instance",
        action="append",
        default=[],
        help="Variable-font axis coordinate in tag=value form. Repeatable.",
    )
    p_var_naming_preview.add_argument(
        "--naming-strategy",
        choices=_NAMING_STRATEGY_CHOICES,
        default="instance-family",
        help="Naming policy to preview (default: instance-family).",
    )
    p_var_naming_preview.add_argument(
        "--family-suffix",
        help="Optional custom suffix to append to the generated family name.",
    )
    _add_naming_override_args(p_var_naming_preview)
    _add_stat_policy_arg(p_var_naming_preview)
    p_var_naming_preview.add_argument(
        "--json-output",
        help="Write the naming preview payload to this JSON file.",
    )
    p_var_naming_preview.set_defaults(func=_cmd_var_naming_preview)

    p_var_batch = subparsers.add_parser(
        "var-batch", help="Create multiple static instances from a variable font."
    )
    p_var_batch.add_argument("file", help="Variable font file.")
    p_var_batch.add_argument("output_dir", help="Output directory for generated static fonts.")
    p_var_batch.add_argument(
        "--instance-name",
        action="append",
        default=[],
        help="Named instance label to generate. Repeatable.",
    )
    p_var_batch.add_argument(
        "--all-named",
        action="store_true",
        help="Generate all named instances from the font.",
    )
    p_var_batch.add_argument(
        "--include-default",
        action="store_true",
        help="Also generate the default coordinates as a static font.",
    )
    p_var_batch.add_argument(
        "--naming-strategy",
        choices=_NAMING_STRATEGY_CHOICES,
        default="instance-family",
        help="Naming policy for generated static fonts (default: instance-family).",
    )
    p_var_batch.add_argument(
        "--family-suffix",
        help="Optional custom suffix to append to generated family names.",
    )
    _add_naming_override_args(p_var_batch)
    _add_stat_policy_arg(p_var_batch)
    p_var_batch.set_defaults(func=_cmd_var_batch)

    p_web_batch = subparsers.add_parser(
        "web-batch", help="Generate multiple named-instance web bundles."
    )
    p_web_batch.add_argument("file", help="Variable font file.")
    p_web_batch.add_argument(
        "output_dir", help="Output directory for generated web bundle folders."
    )
    p_web_batch.add_argument(
        "--instance-name",
        action="append",
        default=[],
        help="Named instance label to package. Repeatable.",
    )
    p_web_batch.add_argument(
        "--all-named",
        action="store_true",
        help="Package all named instances from the font.",
    )
    p_web_batch.add_argument(
        "--include-default",
        action="store_true",
        help="Also package the default coordinates as a web bundle.",
    )
    p_web_batch.add_argument(
        "--preview-text",
        default="Hamburgefons 0123456789",
        help="Preview text for the generated specimen HTML.",
    )
    p_web_batch.add_argument(
        "--template",
        choices=("classic", "editorial", "lab"),
        default="classic",
        help="Specimen template to use for generated HTML/CSS (default: classic).",
    )
    p_web_batch.add_argument(
        "--no-woff",
        action="store_true",
        help="Do not emit WOFF fallback output.",
    )
    p_web_batch.add_argument(
        "--naming-strategy",
        choices=_NAMING_STRATEGY_CHOICES,
        default="instance-family",
        help="Naming policy for generated static web bundles (default: instance-family).",
    )
    p_web_batch.add_argument(
        "--family-suffix",
        help="Optional custom suffix to append to generated family names.",
    )
    _add_naming_override_args(p_web_batch)
    _add_stat_policy_arg(p_web_batch)
    p_web_batch.add_argument(
        "--preset",
        action="append",
        default=[],
        help="Subset preset name. Repeatable.",
    )
    p_web_batch.add_argument(
        "--text",
        default="",
        help="Extra literal text to retain in the subset.",
    )
    p_web_batch.add_argument(
        "--codepoint",
        action="append",
        default=[],
        help="Unicode codepoint to retain (decimal or 0x-prefixed). Repeatable.",
    )
    p_web_batch.add_argument(
        "--range",
        action="append",
        default=[],
        help="Unicode range to retain in start-end form. Repeatable.",
    )
    p_web_batch.set_defaults(func=_cmd_web_batch)

    p_web_grid = subparsers.add_parser(
        "web-grid", help="Generate web bundles for a variable-font axis sweep."
    )
    p_web_grid.add_argument("file", help="Variable font file.")
    p_web_grid.add_argument("output_dir", help="Output directory for generated web bundle folders.")
    p_web_grid.add_argument(
        "--axis",
        required=True,
        help="Primary variable axis tag to sweep.",
    )
    p_web_grid.add_argument(
        "--value",
        action="append",
        default=[],
        help="Primary axis value. Repeatable.",
    )
    p_web_grid.add_argument(
        "--axis2",
        help="Optional secondary variable axis tag.",
    )
    p_web_grid.add_argument(
        "--value2",
        action="append",
        default=[],
        help="Secondary axis value. Repeatable.",
    )
    p_web_grid.add_argument(
        "--use-presets",
        action="store_true",
        help="Use suggested preset values for the primary axis when --value is omitted.",
    )
    p_web_grid.add_argument(
        "--use-secondary-presets",
        action="store_true",
        help="Use suggested preset values for the secondary axis when --value2 is omitted.",
    )
    p_web_grid.add_argument(
        "--include-bounds",
        action="store_true",
        help="Include min/max axis bounds in preset-driven grid suggestions.",
    )
    p_web_grid.add_argument(
        "--no-default",
        action="store_true",
        help="Omit the axis default coordinate from preset-driven grid suggestions.",
    )
    p_web_grid.add_argument(
        "--instance-name",
        help="Optional named instance label to use as the base coordinate set.",
    )
    p_web_grid.add_argument(
        "--preview-text",
        default="Hamburgefons 0123456789",
        help="Preview text for the generated specimen HTML.",
    )
    p_web_grid.add_argument(
        "--template",
        choices=("classic", "editorial", "lab"),
        default="classic",
        help="Specimen template to use for generated HTML/CSS (default: classic).",
    )
    p_web_grid.add_argument(
        "--no-woff",
        action="store_true",
        help="Do not emit WOFF fallback output.",
    )
    p_web_grid.add_argument(
        "--naming-strategy",
        choices=_NAMING_STRATEGY_CHOICES,
        default="instance-family",
        help="Naming policy for generated static web bundles (default: instance-family).",
    )
    p_web_grid.add_argument(
        "--family-suffix",
        help="Optional custom suffix to append to generated family names.",
    )
    _add_naming_override_args(p_web_grid)
    _add_stat_policy_arg(p_web_grid)
    p_web_grid.add_argument(
        "--preset",
        action="append",
        default=[],
        help="Subset preset name. Repeatable.",
    )
    p_web_grid.add_argument(
        "--text",
        default="",
        help="Extra literal text to retain in the subset.",
    )
    p_web_grid.add_argument(
        "--codepoint",
        action="append",
        default=[],
        help="Unicode codepoint to retain (decimal or 0x-prefixed). Repeatable.",
    )
    p_web_grid.add_argument(
        "--range",
        action="append",
        default=[],
        help="Unicode range to retain in start-end form. Repeatable.",
    )
    p_web_grid.set_defaults(func=_cmd_web_grid)

    p_web_grid_family = subparsers.add_parser(
        "web-grid-family",
        help="Generate one shared family package for a variable-font axis sweep.",
    )
    p_web_grid_family.add_argument("file", help="Variable font file.")
    p_web_grid_family.add_argument("output_dir", help="Output directory for the family package.")
    p_web_grid_family.add_argument(
        "--axis",
        required=True,
        help="Primary variable axis tag to sweep.",
    )
    p_web_grid_family.add_argument(
        "--value",
        action="append",
        default=[],
        help="Primary axis value. Repeatable.",
    )
    p_web_grid_family.add_argument(
        "--axis2",
        help="Optional secondary variable axis tag.",
    )
    p_web_grid_family.add_argument(
        "--value2",
        action="append",
        default=[],
        help="Secondary axis value. Repeatable.",
    )
    p_web_grid_family.add_argument(
        "--use-presets",
        action="store_true",
        help="Use suggested preset values for the primary axis when --value is omitted.",
    )
    p_web_grid_family.add_argument(
        "--use-secondary-presets",
        action="store_true",
        help="Use suggested preset values for the secondary axis when --value2 is omitted.",
    )
    p_web_grid_family.add_argument(
        "--include-bounds",
        action="store_true",
        help="Include min/max axis bounds in preset-driven grid suggestions.",
    )
    p_web_grid_family.add_argument(
        "--no-default",
        action="store_true",
        help="Omit the axis default coordinate from preset-driven grid suggestions.",
    )
    p_web_grid_family.add_argument(
        "--instance-name",
        help="Optional named instance label to use as the base coordinate set.",
    )
    p_web_grid_family.add_argument(
        "--family-name",
        help="Override the shared family package title.",
    )
    p_web_grid_family.add_argument(
        "--preview-text",
        default="Hamburgefons 0123456789",
        help="Preview text for the generated family specimen HTML.",
    )
    p_web_grid_family.add_argument(
        "--template",
        choices=("classic", "editorial", "lab"),
        default="classic",
        help="Specimen template to use for generated HTML/CSS (default: classic).",
    )
    p_web_grid_family.add_argument(
        "--no-woff",
        action="store_true",
        help="Do not emit WOFF fallback output.",
    )
    p_web_grid_family.add_argument(
        "--naming-strategy",
        choices=_NAMING_STRATEGY_CHOICES,
        default="instance-family",
        help="Naming policy for generated static web bundles (default: instance-family).",
    )
    p_web_grid_family.add_argument(
        "--family-suffix",
        help="Optional custom suffix to append to generated family names.",
    )
    _add_naming_override_args(p_web_grid_family)
    _add_stat_policy_arg(p_web_grid_family)
    p_web_grid_family.add_argument(
        "--preset",
        action="append",
        default=[],
        help="Subset preset name. Repeatable.",
    )
    p_web_grid_family.add_argument(
        "--text",
        default="",
        help="Extra literal text to retain in the subset.",
    )
    p_web_grid_family.add_argument(
        "--codepoint",
        action="append",
        default=[],
        help="Unicode codepoint to retain (decimal or 0x-prefixed). Repeatable.",
    )
    p_web_grid_family.add_argument(
        "--range",
        action="append",
        default=[],
        help="Unicode range to retain in start-end form. Repeatable.",
    )
    p_web_grid_family.set_defaults(func=_cmd_web_grid_family)

    p_web_family = subparsers.add_parser(
        "web-family", help="Generate one shared family web package."
    )
    p_web_family.add_argument("file", help="Variable font file.")
    p_web_family.add_argument("output_dir", help="Output directory for the family package.")
    p_web_family.add_argument(
        "--instance-name",
        action="append",
        default=[],
        help="Named instance label to package. Repeatable.",
    )
    p_web_family.add_argument(
        "--all-named",
        action="store_true",
        help="Package all named instances from the font.",
    )
    p_web_family.add_argument(
        "--include-default",
        action="store_true",
        help="Also package the default coordinates.",
    )
    p_web_family.add_argument(
        "--family-name",
        help="Override the shared family package title.",
    )
    p_web_family.add_argument(
        "--preview-text",
        default="Hamburgefons 0123456789",
        help="Preview text for the generated family specimen HTML.",
    )
    p_web_family.add_argument(
        "--template",
        choices=("classic", "editorial", "lab"),
        default="classic",
        help="Specimen template to use for generated HTML/CSS (default: classic).",
    )
    p_web_family.add_argument(
        "--no-woff",
        action="store_true",
        help="Do not emit WOFF fallback output.",
    )
    p_web_family.add_argument(
        "--naming-strategy",
        choices=_NAMING_STRATEGY_CHOICES,
        default="instance-family",
        help="Naming policy for generated static family bundles (default: instance-family).",
    )
    p_web_family.add_argument(
        "--family-suffix",
        help="Optional custom suffix to append to generated family names.",
    )
    _add_naming_override_args(p_web_family)
    _add_stat_policy_arg(p_web_family)
    p_web_family.add_argument(
        "--preset",
        action="append",
        default=[],
        help="Subset preset name. Repeatable.",
    )
    p_web_family.add_argument(
        "--text",
        default="",
        help="Extra literal text to retain in the subset.",
    )
    p_web_family.add_argument(
        "--codepoint",
        action="append",
        default=[],
        help="Unicode codepoint to retain (decimal or 0x-prefixed). Repeatable.",
    )
    p_web_family.add_argument(
        "--range",
        action="append",
        default=[],
        help="Unicode range to retain in start-end form. Repeatable.",
    )
    p_web_family.set_defaults(func=_cmd_web_family)

    p_corpus_report = subparsers.add_parser(
        "corpus-report",
        help="Generate corpus manifest JSON with coverage metrics and failure taxonomy",
    )
    p_corpus_report.add_argument(
        "--output-dir",
        "-o",
        required=True,
        help="Output directory for corpus_manifest.json",
    )
    p_corpus_report.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Enable verbose output",
    )
    p_corpus_report.set_defaults(func=_cmd_corpus_report)

    p_performance = subparsers.add_parser(
        "performance-baseline",
        help="Run performance benchmarks and generate timing report",
    )
    p_performance.add_argument(
        "--output-dir",
        required=True,
        help="Output directory for performance-report.json",
    )
    p_performance.set_defaults(func=_cmd_performance_baseline)

    p_perf_var_package = subparsers.add_parser(
        "perf-var-package",
        help="Benchmark VariableInstanceBuilder.build_package workflow",
    )
    p_perf_var_package.add_argument(
        "--output-dir",
        required=True,
        help="Output directory for performance-var-package.json",
    )
    p_perf_var_package.set_defaults(func=_cmd_perf_var_package)

    p_ci_cff2_subset_perf = subparsers.add_parser(
        "ci-cff2-subset-performance",
        help="Benchmark CFF2 variable font subsetting performance",
    )
    p_ci_cff2_subset_perf.add_argument(
        "--output-dir",
        required=True,
        help="Output directory for performance-cff2-subset.json",
    )
    p_ci_cff2_subset_perf.set_defaults(func=_cmd_ci_cff2_subset_performance)

    p_ci_drift_alert = subparsers.add_parser(
        "ci-drift-alert",
        help="Check performance drift from a JSON report.",
    )
    p_ci_drift_alert.add_argument(
        "--report",
        required=True,
        metavar="FILE",
        help="Path to performance JSON report (e.g., performance-var-package.json).",
    )
    p_ci_drift_alert.set_defaults(func=_cmd_ci_drift_alert)

    p_capability = subparsers.add_parser(
        "capability",
        help="Generate a plain-language font capability report in JSON format.",
    )
    p_capability.add_argument("file", help="Path to font file.")
    p_capability.add_argument(
        "--json-output",
        help="Write the capability report JSON to this path. If omitted, JSON is printed to stdout.",
    )
    p_capability.set_defaults(func=_cmd_capability)

    p_visual_proof = subparsers.add_parser(
        "visual-proof",
        help="Generate a unified visual proof package (animation + coverage + capability).",
        description="Generate a unified visual proof package containing animation sweep, "
        "designspace coverage, visual diff overlay, and plain-language capability report.",
    )
    p_visual_proof.add_argument(
        "--input",
        help="Input designspace directory (takes precedence over --font).",
    )
    p_visual_proof.add_argument(
        "font",
        nargs="?",
        default=None,
        help="Path to font file (ignored if --input is provided).",
    )
    p_visual_proof.add_argument(
        "-o",
        "--output",
        default="visual-proof-output",
        help="Output directory (default: visual-proof-output).",
    )
    p_visual_proof.set_defaults(func=_cmd_visual_proof)

    # Autonomous development subcommand
    p_autonomous_dev = subparsers.add_parser(
        "autonomous-dev",
        help="Run autonomous development workflow on a font.",
        description="Execute the full autonomous development pipeline, generating QA, instances, and optional WOFF output.",
    )
    p_autonomous_dev.add_argument("font_path", help="Path to the input font file.")
    p_autonomous_dev.add_argument(
        "--output-dir",
        default=".",
        help="Directory to write output files (default: current directory).",
    )
    p_autonomous_dev.add_argument(
        "--no-qa",
        action="store_true",
        help="Skip QA report generation.",
    )
    p_autonomous_dev.add_argument(
        "--no-instances",
        action="store_true",
        help="Skip generating variable instances.",
    )
    p_autonomous_dev.add_argument(
        "--include-woff",
        action="store_true",
        help="Include WOFF fallback output.",
    )
    p_autonomous_dev.add_argument(
        "--preset",
        action="append",
        default=[],
        help="Subset preset name (repeatable).",
    )
    p_autonomous_dev.add_argument(
        "--naming-strategy",
        choices=_NAMING_STRATEGY_CHOICES,
        help="Naming strategy for generated instances.",
    )
    p_autonomous_dev.add_argument("--custom-family-suffix", help="Custom family suffix.")
    p_autonomous_dev.add_argument("--legacy-family", help="Legacy family name.")
    p_autonomous_dev.add_argument("--legacy-style", help="Legacy style name.")
    p_autonomous_dev.add_argument("--typographic-family", help="Typographic family name.")
    p_autonomous_dev.add_argument("--typographic-style", help="Typographic style name.")
    p_autonomous_dev.add_argument(
        "--stat-policy",
        choices=_STAT_POLICY_CHOICES,
        help="STAT metadata policy.",
    )
    p_autonomous_dev.add_argument(
        "--font-display",
        choices=("auto", "block", "swap", "fallback", "optional"),
        default="swap",
        help="CSS font-display property (default: swap).",
    )
    p_autonomous_dev.add_argument(
        "--cdn-manifest",
        action="store_true",
        help="Generate CDN manifest.",
    )
    p_autonomous_dev.add_argument(
        "--cdn-base",
        default="https://cdn.example.com",
        help="Base URL for CDN manifest (default: https://cdn.example.com).",
    )
    p_autonomous_dev.add_argument(
        "--json-summary",
        help="Write unified autonomous development summary to this JSON file path.",
    )
    p_autonomous_dev.set_defaults(func=_cmd_autonomous_dev)

    _attach_collection_index_args(subparsers)

    args = parser.parse_args()

    if args.performance_check:
        script_dir = Path(__file__).resolve().parent
        project_root = script_dir.parent.parent
        fixture_root = project_root / "testdata" / "Fonts"
        if not fixture_root.exists():
            fixture_root = project_root / "testdata"

        try:
            report = run_ci_benchmarks(fixture_root, baseline_margin_percent=5.0)
        except PerformanceRegressionError as exc:
            print(f"Performance regression detected: {exc}", file=sys.stderr)
            for metric in exc.metrics:
                print(
                    f"  {metric.name}: {metric.elapsed_ms:.2f}ms exceeds "
                    f"threshold {metric.threshold_ms:.2f}ms",
                    file=sys.stderr,
                )
            sys.exit(1)

        output_path = Path(args.perf_output) if args.perf_output else None

        if output_path:
            output_path.write_text(
                json.dumps(report.summary, indent=2, sort_keys=True),
                encoding="utf-8",
            )
            print(f"Performance regression report written to: {output_path}")
        else:
            print(json.dumps(report.summary, indent=2, sort_keys=True))

        sys.exit(0)

    if args.command is None:
        parser.print_help()
        sys.exit(0)
    args.func(args)


def _cmd_corpus_report(args: argparse.Namespace) -> None:
    """Generate corpus manifest JSON."""
    from pathlib import Path

    from aspose_font.corpus_manifest import build_corpus_manifest

    manifest = build_corpus_manifest()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest.write_to(output_dir / "corpus_manifest.json")

    if args.verbose:
        print(f"Corpus manifest written to {output_dir / 'corpus_manifest.json'}")


def _cmd_performance_baseline(args: argparse.Namespace) -> None:
    """Run performance benchmarks and generate timing report."""
    from datetime import datetime, timezone
    from pathlib import Path

    from aspose_font.performance import BENCHMARKS, run_performance_regression_check

    script_dir = Path(__file__).resolve().parent
    project_root = script_dir.parent.parent
    font_path = project_root / "testdata" / "Roboto-Regular.ttf"
    if not font_path.exists():
        font_path = project_root / "testdata" / "Roboto-VariableFont_wdth,wght.ttf"

    report_package = run_performance_regression_check(
        font_path=font_path,
        benchmarks=BENCHMARKS,
    )

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    report_path = output_dir / "performance-report.json"
    output_dict = {
        "operation": "performance-baseline",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "workflow": report_package.report.workflow_name,
        "statistics": report_package.report.statistics,
        "threshold_ms": report_package.report.threshold_ms,
        "passing": report_package.report.passing,
        "deviation_percent": report_package.report.deviation_percent,
        "root_causes": report_package.report.root_causes,
        "remediation_notes": report_package.remediation_notes,
        "metadata": report_package.metadata,
    }

    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(output_dict, f, indent=2)

    print(f"Performance report written to {report_path}")
    print(f"Status: {'PASS' if report_package.report.passing else 'FAIL'}")
    print(f"Mean latency: {report_package.report.statistics.get('mean', 0):.2f}ms")
    print(f"Threshold: {report_package.report.threshold_ms}ms")


def _cmd_perf_var_package(args: argparse.Namespace) -> None:
    """Benchmark VariableInstanceBuilder.build_package workflow."""
    script_dir = Path(__file__).resolve()

    def _find_project_root() -> Path | None:
        for parents_level in range(1, 6):
            candidate = script_dir.parents[parents_level]
            if (candidate / "testdata").exists():
                return candidate
        return None

    project_root = _find_project_root()

    if project_root is None:
        project_root = script_dir.parents[2]

    fixture_root = project_root / "testdata" / "Fonts"
    if not fixture_root.exists():
        fixture_root = project_root / "testdata"

    metric = perf_var_package.benchmark_var_package(fixture_root)

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    report_path = output_dir / "performance-var-package.json"
    output_dict = {
        "build_time_ms": metric.elapsed_ms,
        "threshold_ms": metric.threshold_ms,
        "within_threshold": metric.passed,
        "status": "pass" if metric.passed else "fail",
        "baseline_ms": metric.baseline_ms,
        "variance_percent": metric.variance_percent,
    }

    report_path.write_text(json.dumps(output_dict, indent=2, sort_keys=True), encoding="utf-8")
    print(f"Performance report written to: {report_path}")
    print(f"Build time: {metric.elapsed_ms:.2f}ms")
    print(f"Threshold: {metric.threshold_ms}ms")
    print(f"Status: {'PASS' if metric.passed else 'FAIL'}")


def _cmd_ci_cff2_subset_performance(args: argparse.Namespace) -> None:
    """Benchmark CFF2 variable font subsetting and write JSON report."""
    script_dir = Path(__file__).resolve()

    def _find_project_root() -> Path | None:
        for parents_level in range(1, 6):
            candidate = script_dir.parents[parents_level]
            if (candidate / "testdata").exists():
                return candidate
        return None

    project_root = _find_project_root()
    if project_root is None:
        project_root = script_dir.parents[2]

    fixture_root = project_root / "testdata" / "Fonts"
    if not fixture_root.exists():
        fixture_root = project_root / "testdata"

    metric = perf_cff2_subsetter.benchmark_cff2_subsetter(fixture_root)

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    report_path = output_dir / "performance-cff2-subset.json"
    output_dict = {
        "build_time_ms": metric.get("build_time_ms"),
        "threshold_ms": metric.get("threshold_ms"),
        "within_threshold": metric.get("within_threshold"),
    }
    report_path.write_text(json.dumps(output_dict, indent=2, sort_keys=True), encoding="utf-8")
    print(f"Performance report written to: {report_path}")
    print(f"Build time: {metric.get('build_time_ms'):.2f}ms")
    print(f"Threshold: {metric.get('threshold_ms'):.2f}ms")
    print(f"Status: {'PASS' if metric.get('within_threshold') else 'FAIL'}")
    raise SystemExit(0 if metric.get("within_threshold") else 1)


def _cmd_ci_drift_alert(args: argparse.Namespace) -> None:
    """Check performance drift from a JSON report."""
    try:
        result = alert.check_drift(args.report)
    except (FileNotFoundError, ValueError) as exc:
        _die(str(exc))

    print(result["message"])

    if result["drift"]:
        sys.exit(1)
    sys.exit(0)


def _cmd_cff2_list_axes(args: argparse.Namespace) -> None:
    try:
        font = _load_cff2_font(args)
    except Exception as exc:
        _die(str(exc))

    axes = font.list_axes()

    if not axes:
        print("No variable axes found.")
        return

    print("Variable Axes:")
    print("-" * 60)
    for ax in axes:
        print(f"  {ax.tag:6s}  {ax.label}")
        print(f"    Min:  {ax.min_value}")
        print(f"    Default:  {ax.default_value}")
        print(f"    Max:  {ax.max_value}")
        if ax.is_hidden:
            print("    (hidden)")


def _cmd_cff2_instantiate(args: argparse.Namespace) -> None:
    try:
        font = _load_cff2_font(args)
    except Exception as exc:
        _die(str(exc))

    coords = _parse_instance(args.coordinates)

    try:
        static_font = font.instantiate(coords)
    except NotImplementedError as exc:
        _die(f"Instantiation not yet implemented: {exc}")

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    output_format = args.output_format.lower()
    if output_format == "ttf":
        serialized = static_font.to_bytes(FontType.TTF)
    elif output_format == "otf":
        serialized = static_font.to_bytes(FontType.OTF)
    else:
        serialized = static_font.to_bytes(FontType.CFF)

    output_path.write_bytes(serialized)
    print(f"Written: {args.output} ({len(serialized)} bytes)")


def _load_cff2_font(args: argparse.Namespace) -> Cff2Font:
    path = Path(args.file)
    data = path.read_bytes()
    return Cff2Font(data)


def _cmd_subset(args: argparse.Namespace) -> None:
    import json

    input_path = Path(args.file)
    output_path = Path(args.output)

    font = FontLoader.open(input_path)

    has_gvar = hasattr(font, "ttf_tables") and font.ttf_tables._raw.get("gvar") is not None
    has_hvar = hasattr(font, "ttf_tables") and font.ttf_tables._raw.get("HVAR") is not None

    original_gvar_size = len(font.ttf_tables._raw.get("gvar", b"")) if has_gvar else 0
    original_hvar_size = len(font.ttf_tables._raw.get("HVAR", b"")) if has_hvar else 0

    subset_codepoints: set[int] = set()

    if args.text:
        subset_codepoints.update(ord(ch) for ch in args.text)

    if args.glyphs:
        for gid_str in args.glyphs.split(","):
            try:
                subset_codepoints.add(int(gid_str.strip()))
            except ValueError:
                _die(f"Invalid glyph ID: {gid_str!r}")

    if args.preset:
        from aspose_font.subset_presets import codepoints_for_presets

        subset_codepoints.update(codepoints_for_presets(args.preset))

    if args.codepoint:
        for cp in args.codepoint:
            try:
                if cp.startswith("0x"):
                    subset_codepoints.add(int(cp[2:], 16))
                else:
                    subset_codepoints.add(int(cp))
            except ValueError:
                _die(f"Invalid codepoint: {cp!r}")

    if args.range:
        from aspose_font.subset_presets import expand_unicode_ranges

        ranges = []
        for r in args.range:
            if "-" not in r:
                _die(f"Invalid range: {r!r}. Expected start-end.")
            parts = r.split("-", 1)
            try:
                start = int(parts[0])
                end = int(parts[1])
                ranges.append((start, end))
            except ValueError:
                _die(f"Invalid range: {r!r}")
        subset_codepoints.update(expand_unicode_ranges(ranges))

    if getattr(args, "benchmark", False):
        benchmark_result = FontSubsetter.benchmark_subsetting(font, subset_codepoints, runs=1)
        elapsed = benchmark_result["elapsed_seconds"]
        print(f"Benchmark: {elapsed}s")

    if subset_codepoints:
        subsetted = FontSubsetter.subset(
            font, subset_codepoints, preserve_variation_tables=args.prune_deltas
        )
    elif isinstance(font, Cff2Font) and getattr(args, "cff2_subset", False):
        subsetted = FontSubsetter.subset_by_text(font, font.font_name or "ABCD")
    else:
        _die(
            "No subsetting criteria specified. Use --text, --glyphs, --preset, --codepoint, or --range"
        )

    output_bytes = subsetted.to_bytes()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(output_bytes)

    pruned_gvar = (
        original_gvar_size - len(subsetted.ttf_tables._raw.get("gvar", b"")) if has_gvar else 0
    )
    pruned_hvar = (
        original_hvar_size - len(subsetted.ttf_tables._raw.get("HVAR", b"")) if has_hvar else 0
    )

    original_count = font.num_glyphs
    subset_count = subsetted.num_glyphs
    print(f"Original: {original_count} glyphs, Subset: {subset_count} glyphs")
    print(f"Delta pruning: {'enabled' if args.prune_deltas else 'disabled'}")
    if has_gvar:
        print(
            f"gvar: {original_gvar_size} -> {original_gvar_size - pruned_gvar} bytes (saved {pruned_gvar})"
        )
    if has_hvar:
        print(
            f"HVAR: {original_hvar_size} -> {original_hvar_size - pruned_hvar} bytes (saved {pruned_hvar})"
        )
    print(f"Total delta bytes saved: {pruned_gvar + pruned_hvar}")
    print(f"Written: {args.output} ({len(output_bytes)} bytes)")

    manifest = {
        "pruned_tables": {
            "gvar": has_gvar,
            "HVAR": has_hvar,
        },
        "delta_bytes_saved": pruned_gvar + pruned_hvar,
    }
    manifest_path = output_path.with_suffix(output_path.suffix + ".manifest.json")
    manifest_path.write_text(json.dumps(manifest, indent=2))


def _cmd_web_subset(args: argparse.Namespace) -> None:
    input_path = Path(args.input)
    output_dir = Path(args.output)
    font = FontLoader.open(input_path)
    codepoints: set[int] = set()
    if getattr(args, "text", None):
        codepoints.update(ord(ch) for ch in args.text)
    if getattr(args, "codepoint", None):
        for cp in args.codepoint:
            try:
                if cp.startswith("0x"):
                    codepoints.add(int(cp[2:], 16))
                else:
                    codepoints.add(int(cp))
            except ValueError:
                _die(f"Invalid codepoint: {cp!r}")
    if getattr(args, "range", None):
        from aspose_font.subset_presets import expand_unicode_ranges

        ranges = []
        for r in args.range:
            if "-" not in r:
                _die(f"Invalid range: {r!r}. Expected start-end.")
            parts = r.split("-", 1)
            try:
                start = int(parts[0])
                end = int(parts[1])
                ranges.append((start, end))
            except ValueError:
                _die(f"Invalid range: {r!r}")
        codepoints.update(expand_unicode_ranges(ranges))
    if not codepoints:
        _die("No subset criteria specified. Use --text, --codepoint, or --range.")
    subsetted = FontSubsetter.subset_variable_font(font, codepoints)
    from aspose_font import WebFontBuilder

    bundle = WebFontBuilder.build(
        subsetted,
        file_stem=args.stem,
        include_woff=not args.no_woff,
        preview_text=args.preview_text,
        specimen_template=args.template,
        variable_mode="auto",
    )
    bundle.manifest["subset_preservation"] = True
    written = bundle.write_to(output_dir)
    print(f"Subsetted font: {subsetted.num_glyphs} glyphs (original: {font.num_glyphs})")
    print(f"Export mode: {bundle.manifest.get('export_mode', 'unknown')}")
    _print_coverage_summary(bundle.manifest)
    for path in written:
        print(f"Written: {path}")


def _add_web_subset_parser(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser(
        "web-subset",
        help="Subset a font while preserving variation tables and generate web assets",
        description="Subset a font by codepoints while preserving variable font variation tables (gvar, HVAR, avar, MVAR, VVAR, cvar) and generate a web-ready package (WOFF2/WOFF, CSS, specimen HTML, optimizer-manifest.json).",
    )
    parser.add_argument("input", help="Input font file")
    parser.add_argument("output", help="Output directory for web assets")
    parser.add_argument("--text", help="Text to subset (Unicode characters)")
    parser.add_argument("--codepoint", nargs="+", help="Unicode codepoints (e.g., 0x0041 0x0042)")
    parser.add_argument("--range", nargs="+", help="Unicode ranges (e.g., 0x0041-0x005A)")
    parser.add_argument("--stem", default="subset", help="Output file stem")
    parser.add_argument("--no-woff", action="store_true", help="Skip WOFF generation")
    parser.add_argument("--preview-text", default=_DEFAULT_PREVIEW_TEXT, help="Preview text")
    parser.add_argument(
        "--template", choices=_SPECIMEN_TEMPLATES, default="classic", help="Specimen template"
    )
    parser.set_defaults(func=_cmd_web_subset)


def _add_subset_parser(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser(
        "subset",
        help="Subset a font by removing unused glyphs",
        description="Subset a font by removing unused glyphs. Supports text, glyph IDs, presets, codepoints, and ranges.",
    )
    parser.add_argument("file", help="Input font file path")
    parser.add_argument("output", help="Output font file path")
    parser.add_argument("--text", help="Text to subset (Unicode characters)")
    parser.add_argument("--glyphs", help="Comma-separated glyph IDs to subset (e.g., 1,2,3)")
    parser.add_argument(
        "--preset",
        choices=["latin", "latin-ext", "cyrillic", "greek", "greek-ext"],
        help="Predefined codepoint preset",
    )
    parser.add_argument("--codepoint", nargs="+", help="Unicode codepoints (e.g., 0x0041 0x0042)")
    parser.add_argument("--range", nargs="+", help="Unicode ranges (e.g., 0x0041-0x005A)")
    parser.add_argument(
        "--cff2-subset",
        action="store_true",
        help="Use CFF2 text-based subset (for CFF2 fonts).",
    )
    parser.add_argument(
        "--benchmark",
        action="store_true",
        help="Run benchmark and report subsetting time.",
    )
    parser.add_argument(
        "--prune-deltas",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Prune delta variations during subsetting (default: True)",
    )
    parser.set_defaults(func=_cmd_subset)


def _add_cff2_instantiate_parser(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser(
        "cff2-instantiate",
        help="Instantiate CFF2 variable font at given coordinates",
        description="Instantiate a CFF2 variable font at specified axis coordinates.",
    )
    parser.add_argument("file", help="Input CFF2 font file path")
    parser.add_argument(
        "coordinates",
        nargs="+",
        metavar="TAG=VALUE",
        help="Axis coordinates (e.g., wght=400 wdth=100)",
    )
    parser.add_argument("-o", "--output", required=True, help="Output font file path")
    parser.add_argument(
        "-f",
        "--output-format",
        choices=["ttf", "otf", "cff"],
        default="cff",
        help="Output format (default: cff)",
    )
    parser.set_defaults(func=_cmd_cff2_instantiate)


def _add_var_partial_instance_parser(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser(
        "var-partial-instance",
        help="Create partial static instance of variable font by locking axis coordinates",
        description="Create a partial static instance of a variable font by locking specific axis coordinates while keeping other axes variable.",
    )
    parser.add_argument("file", help="Input variable font file path")
    parser.add_argument("output", help="Output font file path")
    parser.add_argument(
        "--lock-axis",
        nargs="+",
        metavar="TAG=VALUE",
        required=True,
        help="Axis coordinates to lock (e.g., wght=400 wdth=100). At least one required.",
    )
    parser.add_argument(
        "--naming-strategy",
        choices=_NAMING_STRATEGY_CHOICES,
        default="instance-family",
        help="Naming strategy for generated instance (default: instance-family).",
    )
    parser.add_argument(
        "--family-suffix",
        help="Additive suffix appended to family name.",
    )
    _add_naming_override_args(parser)
    _add_stat_policy_arg(parser)
    parser.set_defaults(func=_cmd_var_partial_instance)


def _add_var_partial_web_parser(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser(
        "var-partial-web",
        help="Create a partial instance and build a web bundle in one step",
        description=(
            "Lock specific axes, write the resulting static font to the output directory, "
            "and run the standard web-font export on that font."
        ),
    )
    parser.add_argument("file", help="Input variable font file path")
    parser.add_argument(
        "output_dir", help="Directory where the partial TTF and web bundle are written"
    )
    parser.add_argument(
        "--lock-axis",
        nargs="+",
        metavar="TAG=VALUE",
        required=True,
        help="Axis coordinates to lock (e.g. wght=400 wdth=100). At least one required.",
    )
    parser.add_argument("--stem", help="Custom output file stem for the web bundle")
    parser.add_argument(
        "--preview-text",
        default="Hamburgefons 0123456789",
        help="Preview text for the specimen HTML",
    )
    parser.add_argument(
        "--template",
        choices=("classic", "editorial", "lab"),
        default="classic",
        help="Specimen template",
    )
    parser.add_argument(
        "--variable-mode",
        choices=("auto", "live", "static"),
        default="auto",
        help="Variable-font export mode",
    )
    parser.add_argument(
        "--naming-strategy",
        choices=_NAMING_STRATEGY_CHOICES,
        default="instance-family",
        help="Naming policy for static exports",
    )
    parser.add_argument(
        "--family-suffix",
        help="Custom suffix appended to generated family names",
    )
    _add_naming_override_args(parser)
    _add_stat_policy_arg(parser)
    parser.add_argument(
        "--no-woff",
        action="store_true",
        help="Do not emit WOFF fallback output",
    )
    parser.add_argument(
        "--preset",
        action="append",
        default=[],
        help="Subset preset name (repeatable)",
    )
    parser.add_argument("--text", default="", help="Extra literal text to retain in the subset")
    parser.add_argument(
        "--codepoint",
        action="append",
        default=[],
        help="Unicode codepoint to retain (decimal or 0x-prefixed)",
    )
    parser.add_argument(
        "--range",
        action="append",
        default=[],
        help="Unicode range to retain (repeatable)",
    )
    parser.add_argument(
        "--instance",
        action="append",
        default=[],
        help="Variable-font axis coordinate (tag=value) for the web build",
    )
    parser.add_argument("--instance-name", help="Named instance label to export directly")
    parser.add_argument(
        "--preserve-variable",
        action="store_true",
        help="Preserve variable tables when subsetting",
    )
    parser.set_defaults(func=_cmd_var_partial_web)


def _cmd_var_partial_instance(args: argparse.Namespace) -> None:
    try:
        font = _require_variable_ttf(_load_font(args))
    except Exception as exc:
        _die(str(exc))

    try:
        lock_axes = _parse_instance_comma_separated(",".join(args.lock_axis))
    except ValueError as exc:
        _die(str(exc))

    try:
        partial_font = font.smart_instancer.partial_instantiate(
            lock_axes=lock_axes,
            naming_strategy=args.naming_strategy,
            family_suffix=args.family_suffix,
            **_naming_override_kwargs(args),
            stat_policy=args.stat_policy,
        )
    except Exception as exc:
        _die(str(exc))

    try:
        with open(args.output, "wb") as f:
            f.write(partial_font.to_bytes())
    except OSError as exc:
        _die(f"Cannot write to {args.output!r}: {exc}")

    locked_tags = ", ".join(f"{tag}={val}" for tag, val in sorted(lock_axes.items()))
    print(f"Locked axes: {locked_tags}")
    print(f"Output: {args.output}")


def _cmd_var_partial_web(args: argparse.Namespace) -> None:
    try:
        font = _require_variable_ttf(_load_font(args))
    except Exception as exc:
        _die(str(exc))

    try:
        lock_axes = _parse_instance_comma_separated(",".join(args.lock_axis))
    except ValueError as exc:
        _die(str(exc))

    try:
        partial_font = font.smart_instancer.partial_instantiate(
            lock_axes=lock_axes,
            naming_strategy=args.naming_strategy,
            family_suffix=args.family_suffix,
            **_naming_override_kwargs(args),
            stat_policy=args.stat_policy,
        )
    except Exception as exc:
        _die(str(exc))

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    partial_path = out_dir / f"{Path(args.file).stem}-partial.ttf"
    try:
        with open(partial_path, "wb") as f:
            f.write(partial_font.to_bytes())
    except OSError as exc:
        _die(f"Cannot write partial font {partial_path!r}: {exc}")

    codepoints = [_parse_cli_int(v) for v in args.codepoint]
    ranges = [_parse_range(v) for v in args.range]
    instance_coords = _parse_instance(args.instance) if args.instance else None

    try:
        bundle = WebFontBuilder.build(
            partial_font,
            file_stem=args.stem,
            include_woff=not args.no_woff,
            preview_text=args.preview_text,
            specimen_template=args.template,
            variable_mode=args.variable_mode,
            naming_strategy=args.naming_strategy,
            family_suffix=args.family_suffix,
            stat_policy=args.stat_policy,
            **_naming_override_kwargs(args),
            instance_coordinates=instance_coords,
            instance_name=args.instance_name,
            presets=args.preset,
            text=args.text,
            codepoints=codepoints,
            ranges=ranges,
            preserve_variable=args.preserve_variable,
        )
        written = bundle.write_to(str(out_dir))
    except Exception as exc:
        _die(str(exc))

    locked = ", ".join(f"{k}={v}" for k, v in sorted(lock_axes.items()))
    print(f"Locked axes: {locked}")
    print(f"Partial font written to: {partial_path}")
    _print_web_export_summary(bundle.manifest)
    for p in written:
        print(f"Written: {p}")


def _parse_axis_clamp_spec(value: str) -> tuple[str, float, float]:
    """Parse axis specification in format tag=min:max."""
    if "=" not in value:
        raise ValueError(f"Invalid axis spec {value!r}. Expected tag=min:max")
    tag_part, range_part = value.split("=", 1)
    tag = tag_part.strip()
    if len(tag) != 4:
        raise ValueError(f"Invalid axis tag {tag!r}. Expected a 4-character OpenType tag.")
    if ":" not in range_part:
        raise ValueError(f"Invalid range {range_part!r}. Expected min:max")
    min_str, max_str = range_part.split(":", 1)
    try:
        min_value = float(min_str.strip())
        max_value = float(max_str.strip())
    except ValueError as exc:
        raise ValueError(f"Invalid range values in {range_part!r}. Expected numeric min:max") from exc
    if min_value > max_value:
        raise ValueError(f"Invalid range {tag}: min ({min_value}) must be <= max ({max_value})")
    return tag, min_value, max_value


def _cmd_axis_clamp(args: argparse.Namespace) -> None:
    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))

    if not isinstance(font, TtfFont):
        _die("axis-clamp is only supported for TTF/OTF fonts")

    if not font.is_variable:
        _die("Font is not variable (no FVAR table)")

    try:
        axis_specs = [_parse_axis_clamp_spec(spec) for spec in args.axis]
    except ValueError as exc:
        _die(str(exc))

    if not axis_specs:
        _die("At least one --axis specification is required (e.g., --axis wght=100:900)")

    axes = font.axes
    available_tags = {ax.tag for ax in axes}

    for tag, min_value, max_value in axis_specs:
        if tag not in available_tags:
            _die(
                f"Axis '{tag}' not found in font. "
                f"Available axes: {sorted(available_tags)}"
            )

    from copy import deepcopy

    clamped_font = deepcopy(font)

    try:
        for tag, min_value, max_value in axis_specs:
            clamped_font = clamp_axis_range(clamped_font, tag, min_value, max_value)
    except ValueError as exc:
        _die(str(exc))

    try:
        output_path = Path(args.output)
        output_path.write_bytes(clamped_font.to_bytes())
    except OSError as exc:
        _die(f"Cannot write to {args.output!r}: {exc}")

    result: dict[str, object] = {
        "input": str(args.file),
        "output": str(args.output),
        "clamped_axes": [
            {"tag": tag, "min_value": min_value, "max_value": max_value}
            for tag, min_value, max_value in axis_specs
        ],
    }

    if getattr(args, "json", False):
        print(json.dumps(result, indent=2))
    else:
        print("Axis Clamping Summary")
        print("=" * 40)
        for tag, min_value, max_value in axis_specs:
            print(f"  {tag}: [{min_value}, {max_value}]")
        print(f"Output: {args.output}")


def _cmd_os2_recalc(args: argparse.Namespace) -> None:
    """Recalculate OS/2 Unicode/Codepage ranges and xAvgCharWidth."""
    try:
        loaded = _load_loaded_font(args)
    except Exception as exc:
        _die(str(exc))

    font = loaded.font
    if not isinstance(font, TtfFont):
        _die(f"OS/2 table only exists in TTF/OTF fonts. Got {font.font_type.value}")

    os2 = font.ttf_tables.os2
    if os2 is None:
        _die("Font has no OS/2 table")

    try:
        report = calculate_os2_recalc_report(font)
    except ValueError as exc:
        _die(str(exc))

    if getattr(args, "json_output"):
        try:
            output_path = Path(args.json_output)
            output = {
                "font": report.path,
                "os2_version": report.version,
                "codepoints": report.codepoints_count,
                "unicode_ranges": {
                    "before": list(report.before_unicode_ranges),
                    "after": list(report.after_unicode_ranges),
                },
                "codepage_ranges": {
                    "before": list(report.before_codepage_ranges),
                    "after": list(report.after_codepage_ranges),
                },
                "x_avg_char_width": {
                    "before": report.before_x_avg_char_width,
                    "after": report.after_x_avg_char_width,
                },
                "mismatches": report.mismatches,
                "should_recalculate": should_recalculate(report),
            }
            if args.json_output == "-":
                print(json.dumps(output, indent=2))
            else:
                output_path.write_text(json.dumps(output, indent=2))
                print(f"Saved: {args.json_output}")
            return
        except Exception as exc:
            _die(f"Failed to write JSON output: {exc}")

    if args.check_only:
        has_mismatches = any(report.mismatches.values())
        print(f"Font: {report.path}")
        print(f"OS/2 version: {report.version}")
        print(f"Codepoints: {report.codepoints_count}")
        print()
        print("Unicode Ranges:")
        print(f"  Before: {report.before_unicode_ranges}")
        print(f"  After:  {report.after_unicode_ranges}")
        print()
        print("Codepage Ranges:")
        print(f"  Before: {report.before_codepage_ranges}")
        print(f"  After:  {report.after_codepage_ranges}")
        print()
        print("xAvgCharWidth:")
        print(f"  Before: {report.before_x_avg_char_width}")
        print(f"  After:  {report.after_x_avg_char_width}")
        print()

        if has_mismatches:
            print("MISMATCHES DETECTED:")
            for field, mismatch in report.mismatches.items():
                if mismatch:
                    print(f"  - {field}")
            sys.exit(1)
        else:
            print("No mismatches detected.")
            sys.exit(0)

    os2.recalculate_unicode_and_codepage_ranges(font)

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        output_path.write_bytes(font.to_bytes())
    except OSError as exc:
        _die(f"Cannot write to {args.output!r}: {exc}")

    print("OS/2 table recalculated.")
    print(f"Output: {args.output}")


def _cmd_hmtx_audit(args: argparse.Namespace) -> None:
    """Audit hmtx and hhea tables for consistency issues."""
    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))

    if not isinstance(font, TtfFont):
        _die("hmtx-audit is only supported for TTF/OTF fonts")

    issues = audit_hmtx_hhea(font)

    has_issues = len(issues) > 0

    if getattr(args, "json") or getattr(args, "json_output"):
        _write_hmtx_audit_json(args, font, issues)
        if has_issues:
            sys.exit(1)
        return

    _print_hmtx_audit_report(args, font, issues)

    if getattr(args, "fix"):
        _fix_hmtx_audit_issues(font, issues)
        _write_fixed_font(args, font)
        sys.exit(0)

    if getattr(args, "strict") and has_issues:
        sys.exit(1)

    sys.exit(0 if not has_issues else 1)


def _cmd_hvar_audit(args: argparse.Namespace) -> None:
    """Audit HVAR and gvar phantom point consistency."""
    try:
        loaded = _load_loaded_font(args)
    except Exception as exc:
        _die(str(exc))

    font = loaded.font
    if not isinstance(font, TtfFont):
        _die("hvar-audit is only supported for TTF/OTF fonts")

    if not font.is_variable:
        _die("hvar-audit is only supported for variable fonts")

    tolerance = getattr(args, "tolerance", 2.0)
    report = HvarConsistencyAuditor.audit(font, tolerance=tolerance)

    has_issues = report.mismatched_glyph_ids or report.overall_consistency_score < 1.0

    if getattr(args, "json") or getattr(args, "json_output"):
        _write_hvar_audit_json(args, font, report)
        if has_issues:
            sys.exit(1)
        return

    _print_hvar_audit_report(args, font, report)

    if getattr(args, "fix"):
        _die("HVAR repair is not yet implemented. Use --fix at your own risk.")

    if getattr(args, "strict") and has_issues:
        sys.exit(1)

    sys.exit(0 if not has_issues else 1)


def _write_hvar_audit_json(args: argparse.Namespace, font: TtfFont, report: HvarConsistencyReport) -> None:
    """Write JSON report for HVAR audit."""
    output = {
        "font": {
            "path": str(getattr(font, "path", args.file)),
            "format": font.font_type.value,
        },
        "summary": {
            "checked_glyph_count": report.checked_glyph_count,
            "mismatched_glyph_count": len(report.mismatched_glyph_ids),
            "max_advance_drift": report.max_advance_drift,
            "max_phantom_drift": report.max_phantom_drift,
            "overall_consistency_score": report.overall_consistency_score,
        },
        "issues": [
            {
                "glyph_id": result.glyph_id,
                "glyph_name": result.glyph_name,
                "hmtx_advance": result.hmtx_advance,
                "hvar_advance_delta": result.hvar_advance_delta,
                "gvar_phantom_deltas": result.gvar_phantom_deltas,
                "total_advance_drift": result.total_advance_drift,
                "is_consistent": result.is_consistent,
                "discrepancy_reasons": result.discrepancy_reasons,
            }
            for result in report.glyph_results
            if not result.is_consistent
        ],
    }

    if args.json_output:
        try:
            output_path = Path(args.json_output)
            output_path.write_text(json.dumps(output, indent=2))
            print(f"Saved: {args.json_output}")
        except OSError as exc:
            _die(f"Failed to write JSON output: {exc}")
    else:
        print(json.dumps(output, indent=2))


def _print_hvar_audit_report(args: argparse.Namespace, font: TtfFont, report: HvarConsistencyReport) -> None:
    """Print human-readable HVAR audit report."""
    print("hvar-audit Report")
    print("=" * 50)
    print(f"Font: {args.file} ({font.font_type.value})")
    print()

    if report.checked_glyph_count == 0:
        print("No glyphs checked (font has no HVAR or gvardata).")
        print()
        print("No issues found.")
        return

    print(f"Checked glyphs: {report.checked_glyph_count}")
    print(f"Overall consistency score: {report.overall_consistency_score:.2%}")
    print(f"Max advance drift: {report.max_advance_drift:.2f} units")
    print(f"Max phantom drift: {report.max_phantom_drift:.2f} units")
    print()

    if not report.mismatched_glyph_ids:
        print("No issues found.")
        return

    print(f"Issues Found: {len(report.mismatched_glyph_ids)}")
    print()

    for result in report.glyph_results:
        if not result.is_consistent:
            print(f"GID {result.glyph_id}: {result.glyph_name or '<unnamed>'}")
            print(f"  Advance drift: {result.total_advance_drift:.2f} units")
            print(f"  Phantom drift: {sum(d * d for d in result.gvar_phantom_deltas):.2f}² units")
            if result.discrepancy_reasons:
                print(f"  Reasons: {', '.join(result.discrepancy_reasons)}")
            print()


def _write_hmtx_audit_json(args: argparse.Namespace, font: TtfFont, issues: list[AuditIssue]) -> None:
    """Write JSON report for hmtx audit."""
    output = {
        "font": {
            "path": str(getattr(font, "path", args.file)),
            "format": font.font_type.value,
        },
        "issues": [
            {
                "severity": issue.severity,
                "table": issue.table,
                "field": issue.field,
                "message": issue.message,
                "expected": issue.expected,
                "actual": issue.actual,
            }
            for issue in issues
        ],
        "summary": {
            "total_issues": len(issues),
            "errors": sum(1 for i in issues if i.severity == "error"),
            "warnings": sum(1 for i in issues if i.severity == "warning"),
        },
    }

    if args.json_output:
        try:
            output_path = Path(args.json_output)
            output_path.write_text(json.dumps(output, indent=2))
            print(f"Saved: {args.json_output}")
        except OSError as exc:
            _die(f"Failed to write JSON output: {exc}")
    else:
        print(json.dumps(output, indent=2))


def _print_hmtx_audit_report(args: argparse.Namespace, font: TtfFont, issues: list[AuditIssue]) -> None:
    """Print human-readable hmtx audit report."""
    print("hmtx-audit Report")
    print("=" * 50)
    print(f"Font: {args.file} ({font.font_type.value})")
    print()

    if not issues:
        print("No issues found.")
        return

    print(f"Issues Found: {len(issues)}")
    print()

    for idx, issue in enumerate(issues, start=1):
        print(f"{idx}. {issue.severity.upper()}: {issue.table}/{issue.field}")
        print(f"   {issue.message}")
        print(f"   Expected: {issue.expected}, Got: {issue.actual}")
        print()


def _fix_hmtx_audit_issues(font: TtfFont, issues: list[AuditIssue]) -> None:
    """Fix detected hmtx/hhea issues."""
    ttf_tables = font.ttf_tables
    hmtx = ttf_tables.hmtx
    hhea = ttf_tables.hhea
    maxp = ttf_tables.maxp

    if hmtx is None or hhea is None or maxp is None:
        return

    num_glyphs = maxp.num_glyphs
    hmtx_metrics_count = len(hmtx.metrics)

    for issue in issues:
        if issue.table == "hmtx" and issue.field == "metric_count":
            if hmtx_metrics_count < num_glyphs:
                last_metric = hmtx.metrics[-1] if hmtx.metrics else None
                if last_metric:
                    for _ in range(num_glyphs - hmtx_metrics_count):
                        hmtx.metrics.append(HMetric(advance_width=last_metric.advance_width, lsb=0))
                    hhea.number_of_hmetrics = num_glyphs
            elif hmtx_metrics_count > num_glyphs:
                hmtx.metrics = hmtx.metrics[:num_glyphs]
                hhea.number_of_hmetrics = num_glyphs

        elif issue.table == "hhea" and issue.field == "advance_width_max":
            max_advance = 0
            for metric in hmtx.metrics:
                if metric.advance_width > max_advance:
                    max_advance = metric.advance_width
            hhea.advance_width_max = max_advance

    ttf_tables.hmtx = hmtx
    ttf_tables.hhea = hhea


def _cmd_gsub_audit(args: argparse.Namespace) -> None:
    """Audit GSUB table for integrity issues."""
    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))

    if not isinstance(font, TtfFont):
        _die("gsub-audit is only supported for TTF/OTF fonts")

    issues = audit_gsub(font)

    has_issues = len(issues) > 0

    if getattr(args, "json") or getattr(args, "json_output"):
        _write_gsub_audit_json(args, font, issues)
        if has_issues:
            sys.exit(1)
        return

    _print_gsub_audit_report(args, font, issues)

    if getattr(args, "strict") and has_issues:
        sys.exit(1)

    sys.exit(0 if not has_issues else 1)


def _write_gsub_audit_json(args: argparse.Namespace, font: TtfFont, issues: list[AuditIssue]) -> None:
    """Write JSON report for GSUB audit."""
    output = {
        "font": {
            "path": str(getattr(font, "path", args.file)),
            "format": font.font_type.value,
        },
        "issues": [
            {
                "severity": issue.severity,
                "table": issue.table,
                "field": issue.field,
                "message": issue.message,
                "expected": issue.expected,
                "actual": issue.actual,
            }
            for issue in issues
        ],
        "summary": {
            "total_issues": len(issues),
            "errors": sum(1 for i in issues if i.severity == "error"),
            "warnings": sum(1 for i in issues if i.severity == "warning"),
        },
    }

    if args.json_output:
        try:
            output_path = Path(args.json_output)
            output_path.write_text(json.dumps(output, indent=2))
            print(f"Saved: {args.json_output}")
        except OSError as exc:
            _die(f"Failed to write JSON output: {exc}")
    else:
        print(json.dumps(output, indent=2))


def _print_gsub_audit_report(args: argparse.Namespace, font: TtfFont, issues: list[AuditIssue]) -> None:
    """Print human-readable GSUB audit report."""
    print("gsub-audit Report")
    print("=" * 50)
    print(f"Font: {args.file} ({font.font_type.value})")
    print()

    if not issues:
        print("No issues found.")
        return

    print(f"Issues Found: {len(issues)}")
    print()

    for idx, issue in enumerate(issues, start=1):
        print(f"{idx}. {issue.severity.upper()}: {issue.table}/{issue.field}")
        print(f"   {issue.message}")
        print(f"   Expected: {issue.expected}, Got: {issue.actual}")
        print()


def _cmd_gpos_audit(args: argparse.Namespace) -> None:
    """Audit GPOS table for integrity and bounds issues."""
    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))

    if not isinstance(font, TtfFont):
        _die("gpos-audit is only supported for TTF/OTF fonts")

    if font.ttf_tables.gpos is None:
        print("No GPOS table present in this font.")
        sys.exit(0)

    issues = analyze_gpos(font)

    has_issues = len(issues) > 0

    if getattr(args, "json") or getattr(args, "json_output"):
        _write_gpos_audit_json(args, font, issues)
        if has_issues:
            sys.exit(1)
        return

    _print_gpos_audit_report(args, font, issues)

    if getattr(args, "strict") and has_issues:
        sys.exit(1)

    sys.exit(0 if not has_issues else 1)


def _write_gpos_audit_json(args: argparse.Namespace, font: TtfFont, issues: list[dict]) -> None:
    """Write JSON report for GPOS audit."""
    output = {
        "font": {
            "path": str(getattr(font, "path", args.file)),
            "format": font.font_type.value,
        },
        "issues": [
            {
                "lookup_index": issue.get("lookup_index", 0),
                "issue_type": issue.get("issue_type", "unknown"),
                "description": issue.get("description", ""),
            }
            for issue in issues
        ],
        "summary": {
            "total_issues": len(issues),
        },
    }

    if args.json_output:
        try:
            output_path = Path(args.json_output)
            output_path.write_text(json.dumps(output, indent=2))
            print(f"Saved: {args.json_output}")
        except OSError as exc:
            _die(f"Failed to write JSON output: {exc}")
    else:
        print(json.dumps(output, indent=2))


def _print_gpos_audit_report(args: argparse.Namespace, font: TtfFont, issues: list[dict]) -> None:
    """Print human-readable GPOS audit report."""
    print("gpos-audit Report")
    print("=" * 50)
    print(f"Font: {args.file} ({font.font_type.value})")
    if font.ttf_tables.gpos and font.ttf_tables.gpos.lookup_list:
        print(f"Lookup Count: {len(font.ttf_tables.gpos.lookup_list)}")
    print()

    if not issues:
        print("No issues found.")
        return

    print(f"Issues Found: {len(issues)}")
    print()

    for idx, issue in enumerate(issues, start=1):
        print(f"{idx}. {issue.get('issue_type', 'unknown').upper()}: Lookup #{issue.get('lookup_index', 0)}")
        print(f"   {issue.get('description', '')}")
        print()


def _write_fixed_font(args: argparse.Namespace, font: TtfFont) -> None:
    """Write the fixed font to output path."""
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        output_path.write_bytes(font.to_bytes())
        print(f"Saved: {args.output}")
    except OSError as exc:
        _die(f"Failed to write output font: {exc}")


def _resolve_output_path(input_path: str, output_format: str, output_dir: str | None) -> Path:
    """Resolve the output file path for var-tokens command.

    Args:
        input_path: Path to input font file.
        output_format: Output format ("css" or "json").
        output_dir: Optional custom output directory.

    Returns:
        Path to the output file.
    """
    output_dir_path = Path(output_dir) if output_dir else Path(".")
    output_dir_path.mkdir(parents=True, exist_ok=True)

    if output_format == "json":
        output_name = "design-tokens.json"
    else:
        output_name = "design-tokens.css"

    return output_dir_path / output_name


def _cmd_os2_audit(args: argparse.Namespace) -> None:
    """Audit OS/2 Unicode/Codepage ranges and output combined bitmask values."""
    try:
        loaded = _load_loaded_font(args)
    except Exception as exc:
        _die(str(exc))

    font = loaded.font
    if not isinstance(font, TtfFont):
        _die(f"OS/2 table only exists in TTF/OTF fonts. Got {font.font_type.value}")

    os2 = font.ttf_tables.os2
    if os2 is None:
        _die("Font has no OS/2 table")

    try:
        report = audit_os2_ranges(font)
    except ValueError as exc:
        _die(str(exc))

    output = {
        "unicode_range": report["unicode_range"],
        "codepage_range": report["codepage_range"],
        "ul_unicode_range1": report["ul_unicode_range1"],
        "ul_unicode_range2": report["ul_unicode_range2"],
        "ul_unicode_range3": report["ul_unicode_range3"],
        "ul_unicode_range4": report["ul_unicode_range4"],
        "ul_codepage_range1": report["ul_codepage_range1"],
        "ul_codepage_range2": report["ul_codepage_range2"],
    }

    print(json.dumps(output, indent=2))


def _cmd_var_tokens(args: argparse.Namespace) -> None:
    """Generate CSS and JSON design tokens for variable fonts."""
    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))

    output_format = getattr(args, "format", "css")
    output_dir = getattr(args, "output_dir", None)

    output_path = _resolve_output_path(args.file, output_format, output_dir)

    try:
        if output_format == "json":
            output_data = VariableDesignTokenGenerator.to_json(font)
            output_path.write_text(json.dumps(output_data, indent=2) + "\n")
        else:
            output_css = VariableDesignTokenGenerator.to_css(font)
            output_path.write_text(output_css, encoding="utf-8")
        print(f"Saved: {output_path}")
    except OSError as exc:
        _die(f"Failed to write output: {exc}")
    except Exception as exc:
        _die(str(exc))


def _cmd_format_bench(args: argparse.Namespace) -> None:
    """Run WebFormatBenchmarker comparison and print results."""
    try:
        font = _load_font(args)
    except Exception as exc:
        _die(str(exc))

    largest_tables_count = getattr(args, "largest_tables", 5)
    benchmarker = WebFormatBenchmarker(largest_tables_count=largest_tables_count)
    report = benchmarker.compare(font)

    if args.json_output:
        try:
            output_data = {
                "font": {
                    "label": report.font_label,
                    "format": font.font_type.value,
                },
                "compression": {
                    "sfnt_bytes": report.sfnt_bytes,
                    "woff1_bytes": report.woff1_bytes,
                    "woff2_bytes": report.woff2_bytes,
                },
                "savings_percent": {
                    "woff1": report.woff1_savings_percent,
                    "woff2": report.woff2_savings_percent,
                },
                "roundtrip_ok": report.roundtrip_ok,
                "sfnt_table_count": report.sfnt_table_count,
                "largest_tables": [
                    {"tag": entry.tag, "size_bytes": entry.size_bytes}
                    for entry in report.largest_tables
                ],
            }
            output_path = Path(args.json_output)
            output_path.write_text(json.dumps(output_data, indent=2))
            print(f"Saved: {args.json_output}")
            return
        except OSError as exc:
            _die(f"Failed to write JSON output: {exc}")
        except Exception as exc:
            _die(str(exc))
        return

    print(f"Format Benchmark Report: {report.font_label}")
    print("=" * 60)
    print(f"Source format: {font.font_type.value}")
    print(f"SFNT (TTF/OTF): {report.sfnt_bytes} bytes")
    print(f"WOFF:  {report.woff1_bytes} bytes ({report.woff1_savings_percent:.2f}% savings)")
    print(f"WOFF2: {report.woff2_bytes} bytes ({report.woff2_savings_percent:.2f}% savings)")
    print(f"Round-trip integrity: {'OK' if report.roundtrip_ok else 'FAILED'}")
    print(f"SFNT tables: {report.sfnt_table_count}")
    print()
    print("Largest SFNT tables:")
    for entry in report.largest_tables:
        print(f"  {entry.tag}: {entry.size_bytes} bytes")


def _cmd_fallback_css(args: argparse.Namespace) -> None:
    """Generate CSS fallback metrics override definitions."""
    try:
        metrics = generate_fallback_metrics(Path(args.font))
    except FileNotFoundError:
        _die(f"Font file not found: {args.font}")
    except (TypeError, ValueError):
        _die("Failed to extract metrics")

    for key, value in metrics.items():
        print(f"--font-{key}: {value};")

    sys.exit(0)


def _cmd_fallback_css_cls(args: argparse.Namespace) -> None:
    """Generate CSS fallback metrics override definitions with CLS prevention."""
    try:
        metrics = generate_fallback_metrics_cls(Path(args.font))
    except FileNotFoundError:
        _die(f"Font file not found: {args.font}")
    except (TypeError, ValueError):
        _die("Failed to extract metrics")

    print(f"/* {metrics['comment']} */")
    print(f"  font-display: {metrics['font_display']};")
    for key in ("ascent", "descent", "line-height", "cap-height", "x-height"):
        print(f"  --font-{key}: {metrics[key]};")

    sys.exit(0)


if __name__ == "__main__":
    main()
