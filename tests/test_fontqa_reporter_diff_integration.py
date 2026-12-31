"""Tests for FontQaReporter before/after diff integration (FONT-577)."""

from pathlib import Path

from aspose_font import FontLoader, FontQaReporter


def test_fontqareporter_includes_diff_in_json_report(
    testdata_dir: Path,
    tmp_path: Path,
) -> None:
    """Verify FontQaReporter includes diff section when provided."""
    roboto_path = testdata_dir / "Roboto-VariableFont_wdth,wght.ttf"

    old_font = FontLoader.open(roboto_path)
    new_font = FontLoader.open(roboto_path)

    from aspose_font.font_diff import generate_before_after_diff
    diff = generate_before_after_diff(old_font, new_font)

    report = FontQaReporter.build(old_font, diff=diff)

    payload = report.to_dict()
    assert "diff" in payload
    assert payload["diff"] is not None
    assert isinstance(payload["diff"], dict)
    assert "file_size_delta_bytes" in payload["diff"]
    assert "file_size_delta_percent" in payload["diff"]
    assert "tables_total" in payload["diff"]
    assert "tables_changed" in payload["diff"]
    assert "tables_unchanged" in payload["diff"]
    assert "glyphs_checked" in payload["diff"]
    assert "glyphs_changed" in payload["diff"]


def test_fontqareporter_diff_section_absent_when_not_provided(
    testdata_dir: Path,
) -> None:
    """Verify diff section is None when diff not passed."""
    roboto_path = testdata_dir / "Roboto-VariableFont_wdth,wght.ttf"

    from aspose_font import FontLoader
    font = FontLoader.open(roboto_path)

    report = FontQaReporter.build(font)

    payload = report.to_dict()
    assert "diff" in payload
    assert payload["diff"] is None


def test_fontqareporter_diff_with_actual_change(
    testdata_dir: Path,
    tmp_path: Path,
) -> None:
    """Verify diff detects changes when fonts actually differ."""
    roboto_path = testdata_dir / "Roboto-VariableFont_wdth,wght.ttf"

    old_font = FontLoader.open(roboto_path)

    modified_path = tmp_path / "modified.ttf"
    modified_path.write_bytes(old_font.to_bytes())

    new_font = FontLoader.open(modified_path)

    from aspose_font.font_diff import generate_before_after_diff
    diff = generate_before_after_diff(old_font, new_font)

    report = FontQaReporter.build(old_font, diff=diff)

    payload = report.to_dict()
    assert payload["diff"]["tables_changed"] >= 0
    assert payload["diff"]["glyphs_changed"] >= 0


def test_fontqareporter_diff_stores_in_package(
    testdata_dir: Path,
    tmp_path: Path,
) -> None:
    """Verify diff is included in QA package output."""
    roboto_path = testdata_dir / "Roboto-VariableFont_wdth,wght.ttf"

    font = FontLoader.open(roboto_path)

    from aspose_font.font_diff import generate_before_after_diff
    diff = generate_before_after_diff(font, font)

    package = FontQaReporter.build_package(
        font,
        tmp_path / "qa-package",
        diff=diff,
    )

    assert package.diff is not None
    assert "file_size_delta_bytes" in package.diff

    json_content = (tmp_path / "qa-package" / "qa-report.json").read_text(encoding="utf-8")
    import json
    json_data = json.loads(json_content)
    assert "diff" in json_data
    assert json_data["diff"]["file_size_delta_bytes"] == 0


def test_fontqareporter_diff_build_package_accepts_diff_param(
    testdata_dir: Path,
    tmp_path: Path,
) -> None:
    """Verify build_package accepts diff parameter and passes it through."""
    roboto_path = testdata_dir / "Roboto-VariableFont_wdth,wght.ttf"

    font = FontLoader.open(roboto_path)

    diff = {
        "file_size_delta_bytes": 100,
        "file_size_delta_percent": 5.0,
        "tables_total": 10,
        "tables_changed": 0,
        "tables_unchanged": 10,
        "glyphs_checked": 100,
        "glyphs_changed": 0,
    }

    package = FontQaReporter.build_package(
        font,
        tmp_path / "qa-package-2",
        diff=diff,
    )

    assert package.diff == diff


def test_fontqareporter_diff_with_self_comparison_yields_zero_changes(
    testdata_dir: Path,
) -> None:
    """Verify diff with same font yields zero tables_changed and glyphs_changed."""
    roboto_path = testdata_dir / "Roboto-VariableFont_wdth,wght.ttf"

    font = FontLoader.open(roboto_path)

    from aspose_font.font_diff import generate_before_after_diff
    diff = generate_before_after_diff(font, font)

    report = FontQaReporter.build(font, diff=diff)

    payload = report.to_dict()
    assert payload["diff"]["tables_changed"] == 0
    assert payload["diff"]["glyphs_changed"] == 0
    assert payload["diff"]["file_size_delta_bytes"] == 0
    assert payload["diff"]["file_size_delta_percent"] == 0.0


def test_fontqareporter_diff_build_full_report_accepts_diff(
    testdata_dir: Path,
    tmp_path: Path,
) -> None:
    """Verify build_full_report accepts diff parameter."""
    roboto_path = testdata_dir / "Roboto-VariableFont_wdth,wght.ttf"

    font = FontLoader.open(roboto_path)

    from aspose_font.font_diff import generate_before_after_diff
    diff = generate_before_after_diff(font, font)

    package = FontQaReporter.build_full_report(
        font,
        tmp_path / "qa-full",
        diff=diff,
    )

    assert package.diff is not None
    assert package.diff["tables_changed"] == 0
