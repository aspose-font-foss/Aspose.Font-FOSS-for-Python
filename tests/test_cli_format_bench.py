"""Tests for format-bench CLI command (FONT-641)."""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROBOTO = str(Path(__file__).resolve().parents[1] / "testdata" / "Roboto-VariableFont_wdth,wght.ttf")
CLI = [sys.executable, "-m", "aspose_font.cli"]


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        CLI + list(args),
        capture_output=True,
        text=True,
    )


def test_format_bench_command_prints_size_comparison() -> None:
    """Test that format-bench prints size comparison for all formats."""
    result = run("format-bench", ROBOTO)
    assert result.returncode == 0
    out = result.stdout
    assert "Format Benchmark Report:" in out
    assert "SFNT (TTF/OTF):" in out
    assert "WOFF:" in out
    assert "WOFF2:" in out
    assert "Round-trip integrity:" in out


def test_format_bench_accepts_json_output_flag(tmp_path: Path) -> None:
    """Test that --json-output writes valid JSON report."""
    json_path = tmp_path / "bench.json"
    result = run("format-bench", ROBOTO, "--json-output", str(json_path))
    assert result.returncode == 0
    assert json_path.exists()
    with open(json_path, encoding="utf-8") as f:
        data = json.load(f)
    assert "font" in data
    assert "compression" in data
    assert "savings_percent" in data
    assert "roundtrip_ok" in data
    assert "largest_tables" in data
    assert "sfnt_table_count" in data


def test_format_bench_largest_tables_default_5() -> None:
    """Test that default --largest-tables shows 5 tables."""
    result = run("format-bench", ROBOTO)
    assert result.returncode == 0
    out = result.stdout
    largest_start = out.find("Largest SFNT tables:")
    assert largest_start != -1
    tables_section = out[largest_start:]
    table_lines = [line for line in tables_section.split("\n") if line.startswith("  ") and ": " in line]
    assert len(table_lines) == 5


def test_format_bench_largest_tables_custom_count() -> None:
    """Test that --largest-tables N limits reported tables."""
    result = run("format-bench", ROBOTO, "--largest-tables", "3")
    assert result.returncode == 0
    out = result.stdout
    largest_start = out.find("Largest SFNT tables:")
    assert largest_start != -1
    tables_section = out[largest_start:]
    table_lines = [line for line in tables_section.split("\n") if line.startswith("  ") and ": " in line]
    assert len(table_lines) == 3


def test_format_bench_json_output_contains_expected_fields(tmp_path: Path) -> None:
    """Test that JSON output has expected structure."""
    json_path = tmp_path / "bench.json"
    result = run("format-bench", ROBOTO, "--json-output", str(json_path))
    assert result.returncode == 0
    with open(json_path, encoding="utf-8") as f:
        data = json.load(f)
    assert "font" in data
    font_info = data["font"]
    assert "label" in font_info
    assert "format" in font_info
    assert data["font"]["label"] == "Roboto Regular"
    compression = data["compression"]
    assert "sfnt_bytes" in compression
    assert "woff1_bytes" in compression
    assert "woff2_bytes" in compression
    assert compression["sfnt_bytes"] > 0
    assert compression["woff1_bytes"] > 0
    assert compression["woff2_bytes"] >= 0


def test_format_bench_roundtrip_integrity() -> None:
    """Test that round-trip integrity is reported."""
    result = run("format-bench", ROBOTO)
    assert result.returncode == 0
    out = result.stdout
    assert "Round-trip integrity:" in out
    assert "OK" in out


def test_format_bench_nonexistent_file_exits_with_error() -> None:
    """Test that missing font file returns non-zero exit code."""
    result = run("format-bench", "nonexistent.ttf")
    assert result.returncode != 0
    combined = result.stdout + result.stderr
    assert "Error:" in combined


def test_format_bench_json_with_largest_tables(tmp_path: Path) -> None:
    """Test that JSON output respects --largest-tables flag."""
    json_path = tmp_path / "bench.json"
    result = run("format-bench", ROBOTO, "--json-output", str(json_path), "--largest-tables", "2")
    assert result.returncode == 0
    with open(json_path, encoding="utf-8") as f:
        data = json.load(f)
    assert len(data["largest_tables"]) == 2
    assert data["largest_tables"][0]["tag"] == "gvar"
    assert data["largest_tables"][1]["tag"] == "glyf"


def test_format_bench_savings_percentages(tmp_path: Path) -> None:
    """Test that savings percentages are reported correctly."""
    result = run("format-bench", ROBOTO)
    assert result.returncode == 0
    out = result.stdout
    assert "% savings" in out
    woff1_line = [line for line in out.split("\n") if "WOFF:" in line][0]
    match = re.search(r'\(([\d.]+)% savings\)', woff1_line)
    assert match is not None
    savings = float(match.group(1))
    assert 20.0 < savings < 80.0

    json_path = tmp_path / "bench.json"
    json_result = run("format-bench", ROBOTO, "--json-output", str(json_path))
    assert json_result.returncode == 0
    data = json.loads(json_path.read_text(encoding="utf-8"))
    compression = data["compression"]
    expected_savings = (1.0 - compression["woff1_bytes"] / compression["sfnt_bytes"]) * 100.0
    assert savings == pytest.approx(expected_savings, abs=0.05)


def test_format_bench_sfnt_table_count() -> None:
    """Test that SFNT table count is reported."""
    result = run("format-bench", ROBOTO)
    assert result.returncode == 0
    out = result.stdout
    assert "SFNT tables:" in out
    assert "22" in out
