"""Tests for name-audit CLI command (FONT-701)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from aspose_font import FontLoader
from aspose_font.ttf.tables.name import NameRecord

ROBOTO = str(Path(__file__).resolve().parents[1] / "testdata" / "Roboto-VariableFont_wdth,wght.ttf")
CLI = [sys.executable, "-m", "aspose_font.cli"]


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        CLI + list(args),
        capture_output=True,
        text=True,
    )


def test_name_audit_clean_font_exit_zero(tmp_path: Path) -> None:
    """Verify name-audit exits 0 and reports 0 issues for clean font (synthetic)."""
    clean_font = _create_clean_font(tmp_path)
    result = run("name-audit", str(clean_font))
    assert result.returncode == 0
    assert "No issues found" in result.stdout


def test_name_audit_missing_postscript_name_exits_nonzero(tmp_path: Path) -> None:
    """Verify name-audit exits 1 and reports issues for font missing PostScript name."""
    synthetic_font = _create_missing_postscript_name_font(tmp_path)
    result = run("name-audit", str(synthetic_font))
    assert result.returncode == 1
    assert "Issues Found:" in result.stdout
    assert "postscript_name" in result.stdout


def test_name_audit_json_output_format(tmp_path: Path) -> None:
    """Verify JSON output contains required fields."""
    clean_font = _create_clean_font(tmp_path)
    json_path = tmp_path / "name_audit.json"
    result = run("name-audit", str(clean_font), "--json-output", str(json_path))
    assert result.returncode == 0
    assert json_path.exists()
    with open(json_path, encoding="utf-8") as f:
        data = json.load(f)
    assert isinstance(data, dict)
    assert "font" in data
    assert "issues" in data
    assert "summary" in data
    assert "total_issues" in data["summary"]


def test_name_audit_json_flag_stdout(tmp_path: Path) -> None:
    """Verify --json flag prints JSON to stdout."""
    synthetic_font = _create_missing_postscript_name_font(tmp_path)
    result = run("name-audit", str(synthetic_font), "--json")
    assert result.returncode == 1
    data = json.loads(result.stdout)
    assert isinstance(data, dict)
    assert "issues" in data
    assert data["summary"]["total_issues"] >= 1


def _create_clean_font(tmp_path: Path) -> Path:
    """Create synthetic font with all required names."""
    font = FontLoader.open(ROBOTO)

    name_table = font.ttf_tables.name
    name_table.records = [
        NameRecord(platform_id=3, encoding_id=1, language_id=0x0409, name_id=1, value="TestFamily"),
        NameRecord(platform_id=3, encoding_id=1, language_id=0x0409, name_id=2, value="Regular"),
        NameRecord(platform_id=3, encoding_id=1, language_id=0x0409, name_id=3, value="TestFamily Regular"),
        NameRecord(platform_id=3, encoding_id=1, language_id=0x0409, name_id=4, value="TestFamily-Regular"),
    ]

    output_path = tmp_path / "clean-font.ttf"
    font_bytes = font.to_bytes()
    output_path.write_bytes(font_bytes)

    return output_path


def _create_missing_postscript_name_font(tmp_path: Path) -> Path:
    """Create synthetic font missing PostScript name (name ID 4)."""
    font = FontLoader.open(ROBOTO)

    name_table = font.ttf_tables.name
    name_table.records = [
        NameRecord(platform_id=3, encoding_id=1, language_id=0x0409, name_id=1, value="TestFamily"),
        NameRecord(platform_id=3, encoding_id=1, language_id=0x0409, name_id=2, value="Regular"),
        NameRecord(platform_id=3, encoding_id=1, language_id=0x0409, name_id=3, value="TestFamily Regular"),
    ]

    output_path = tmp_path / "missing-ps-font.ttf"
    font_bytes = font.to_bytes()
    output_path.write_bytes(font_bytes)

    return output_path
