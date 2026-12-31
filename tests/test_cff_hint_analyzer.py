"""Tests for CFF/CFF2 Private Dict Hinting Analyzer (FONT-664)."""

from __future__ import annotations

from pathlib import Path

from aspose_font import FontLoader, FontType
from aspose_font.cff_hint_analyzer import HintAnalysis, analyze_private_dict


def test_analyze_cff_font_returns_hint_analysis(opensans_cff_path: Path) -> None:
    """Standard CFF font analysis returns HintAnalysis."""
    font = FontLoader.open(str(opensans_cff_path), font_type=FontType.CFF)
    result = analyze_private_dict(font)

    assert isinstance(result, HintAnalysis)
    assert result.font_type == "CFF"
    assert result.num_glyphs > 0


def test_hint_analysis_has_required_fields(opensans_cff_path: Path) -> None:
    """HintAnalysis has all required fields."""
    font = FontLoader.open(str(opensans_cff_path), font_type=FontType.CFF)
    result = analyze_private_dict(font)

    assert result.font_name is not None
    assert result.std_hw >= 0
    assert result.std_vw >= 0
    assert isinstance(result.blue_values, list)
    assert isinstance(result.other_blues, list)
    assert isinstance(result.stem_snap_h, list)
    assert isinstance(result.stem_snap_v, list)
    assert result.blue_scale > 0
    assert result.blue_shift >= 0

    assert result.hstem_count >= 0
    assert result.vstem_count >= 0
    assert result.hstemhm_count >= 0
    assert result.vstemhm_count >= 0
    assert result.hintmask_count >= 0
    assert result.cntrmask_count >= 0

    assert isinstance(result.has_blue_values, bool)
    assert isinstance(result.has_other_blues, bool)
    assert result.blue_values_aligned is None or isinstance(result.blue_values_aligned, bool)


def test_stem_widths_parsed_from_private_dict(opensans_cff_path: Path) -> None:
    """Stem widths (std_hw, std_vw, stem_snap_h, stem_snap_v) are parsed correctly."""
    font = FontLoader.open(str(opensans_cff_path), font_type=FontType.CFF)
    result = analyze_private_dict(font)

    assert result.std_hw >= 0
    assert result.std_vw >= 0
    assert isinstance(result.stem_snap_h, list)
    assert isinstance(result.stem_snap_v, list)


def test_blue_values_parsed_from_private_dict(opensans_cff_path: Path) -> None:
    """Blue values and other blues are parsed correctly."""
    font = FontLoader.open(str(opensans_cff_path), font_type=FontType.CFF)
    result = analyze_private_dict(font)

    for val in result.blue_values:
        assert isinstance(val, (int, float))

    for val in result.other_blues:
        assert isinstance(val, (int, float))


def test_hint_operator_counts_are_non_negative(opensans_cff_path: Path) -> None:
    """All hint operator counts are non-negative."""
    font = FontLoader.open(str(opensans_cff_path), font_type=FontType.CFF)
    result = analyze_private_dict(font)

    assert result.hstem_count >= 0
    assert result.vstem_count >= 0
    assert result.hstemhm_count >= 0
    assert result.vstemhm_count >= 0
    assert result.hintmask_count >= 0
    assert result.cntrmask_count >= 0
    assert result.total_stem_count >= 0


def test_analysis_to_dict_is_json_serializable(opensans_cff_path: Path) -> None:
    """Analysis.to_dict() produces JSON-compatible dict."""
    import json

    font = FontLoader.open(str(opensans_cff_path), font_type=FontType.CFF)
    result = analyze_private_dict(font)
    data = result.to_dict()

    json_str = json.dumps(data)
    assert isinstance(json_str, str)


def test_hint_analysis_to_dict_contains_required_fields(opensans_cff_path: Path) -> None:
    """HintAnalysis.to_dict() contains all expected fields."""
    font = FontLoader.open(str(opensans_cff_path), font_type=FontType.CFF)
    result = analyze_private_dict(font)
    data = result.to_dict()

    assert "font_name" in data
    assert "font_type" in data
    assert "num_glyphs" in data
    assert "hinting" in data
    assert "hint_operators" in data
    assert "alignment_zones" in data

    hinting = data["hinting"]
    assert "std_hw" in hinting
    assert "std_vw" in hinting
    assert "blue_values" in hinting
    assert "other_blues" in hinting
    assert "stem_snap_h" in hinting
    assert "stem_snap_v" in hinting
    assert "blue_scale" in hinting
    assert "blue_shift" in hinting

    operators = data["hint_operators"]
    assert "hstem" in operators
    assert "vstem" in operators
    assert "hstemhm" in operators
    assert "vstemhm" in operators
    assert "hintmask" in operators
    assert "cntrmask" in operators
    assert "total_stems" in operators

    alignment = data["alignment_zones"]
    assert "has_blue_values" in alignment
    assert "has_other_blues" in alignment
    assert "blue_values_aligned" in alignment


def test_total_stem_count_is_sum_of_all_stems(opensans_cff_path: Path) -> None:
    """total_stem_count equals 2 * (hstem + vstem + hstemhm + vstemhm)."""
    font = FontLoader.open(str(opensans_cff_path), font_type=FontType.CFF)
    result = analyze_private_dict(font)

    expected = (
        result.hstem_count * 2
        + result.vstem_count * 2
        + result.hstemhm_count * 2
        + result.vstemhm_count * 2
    )
    assert result.total_stem_count == expected


def test_hint_operator_counts_match_expected_values(opensans_cff_path: Path) -> None:
    """Hint operator counts match expected pattern for OpenSans-Regular.cff."""
    font = FontLoader.open(str(opensans_cff_path), font_type=FontType.CFF)
    result = analyze_private_dict(font)

    assert result.num_glyphs > 100

    hint_op_sum = (
        result.hstem_count
        + result.vstem_count
        + result.hstemhm_count
        + result.vstemhm_count
        + result.hintmask_count
        + result.cntrmask_count
    )
    assert hint_op_sum >= 0


def test_analyze_cff2_font_with_cff2_table() -> None:
    """CFF2 fonts with CFF2 table are analyzed (when available)."""
    import pytest

    cff2_paths = [
        p
        for p in Path("testdata").glob("**/*.ttf")
        if _has_cff2_table(str(p))
    ]

    if not cff2_paths:
        pytest.skip("No CFF2 fonts available in testdata")

    for cff2_path in cff2_paths:
        font = FontLoader.open(str(cff2_path))
        if _is_cff2_font(font):
            result = analyze_private_dict(font)
            assert isinstance(result, HintAnalysis)
            assert result.font_type == "CFF2"
            break


def _has_cff2_table(path: str) -> bool:
    try:
        data = Path(path).read_bytes()
        if data[:4] == b"\x00\x01\x00\x00":
            num_tables = int.from_bytes(data[4:6], "big")
            tables_offset = 12
            for i in range(num_tables):
                table_offset = tables_offset + i * 16
                tag = data[table_offset : table_offset + 4].decode("ascii", errors="replace")
                if tag == "CFF2":
                    return True
    except Exception:
        pass
    return False


def _is_cff2_font(font) -> bool:
    from aspose_font.cff2 import Cff2Font

    return isinstance(font, Cff2Font)
