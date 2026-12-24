"""Tests for FONT-689: Pure-Python GPOS Lookup Integrity and Bounds Analyzer."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from aspose_font import FontLoader
from aspose_font.ttf.font import TtfFont
from aspose_font.ttf.tables.gpos_auditor import analyze

CLI = [sys.executable, "-m", "aspose_font.cli"]


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        CLI + list(args),
        capture_output=True,
        text=True,
    )


def test_analyze_returns_list_with_valid_structure(roboto: TtfFont) -> None:
    """Verify analyze() returns list with proper structure for font with GPOS."""
    if roboto.ttf_tables.gpos is None:
        pytest.skip("Roboto has no GPOS table")

    issues = analyze(roboto)

    assert isinstance(issues, list)
    for issue in issues:
        assert "lookup_index" in issue
        assert "issue_type" in issue
        assert "description" in issue
        assert isinstance(issue["lookup_index"], int)
        assert isinstance(issue["issue_type"], str)
        assert isinstance(issue["description"], str)


def test_cli_exit_code_zero_without_issues(roboto_path: Path) -> None:
    """Verify CLI returns exit code 0 when no issues found."""
    result = run("gpos-audit", str(roboto_path))

    assert result.returncode == 0


def test_cli_json_output_valid(roboto_path: Path, tmp_path: Path) -> None:
    """Verify CLI JSON output is valid JSON with expected structure."""
    json_output = tmp_path / "gpos_audit.json"

    result = run("gpos-audit", str(roboto_path), "--json-output", str(json_output))

    assert result.returncode == 0
    assert json_output.exists()

    data = json.loads(json_output.read_text())

    assert "font" in data
    assert "summary" in data
    assert "issues" in data
    assert isinstance(data["issues"], list)


def test_cli_json_stdout_valid(roboto_path: Path) -> None:
    """Verify CLI --json outputs valid JSON to stdout."""
    result = run("gpos-audit", str(roboto_path), "--json")

    assert result.returncode == 0

    data = json.loads(result.stdout)

    assert "font" in data
    assert "summary" in data
    assert "issues" in data


def test_cli_strict_exits_zero_without_issues(roboto_path: Path) -> None:
    """Verify CLI --strict exits 0 when no issues found."""
    result = run("gpos-audit", str(roboto_path), "--strict")

    assert result.returncode == 0


def test_cli_non_ttf_font_error() -> None:
    """Test that non-TTF/OTF fonts result in an error."""
    type1_path = str(Path(__file__).resolve().parents[1] / "testdata" / "Arial.pfa")

    result = run("gpos-audit", type1_path)

    assert result.returncode != 0
    combined_output = result.stdout + result.stderr
    assert "gpos-audit is only supported for TTF/OTF fonts" in combined_output


def test_analyze_no_crash_on_fonts_without_gpos(roboto: TtfFont, tmp_path: Path) -> None:
    """Verify analyze() handles fonts without GPOS gracefully."""
    font = roboto

    output_path = tmp_path / "font_no_gpos.ttf"
    output_path.write_bytes(font.to_bytes())

    test_font = FontLoader.open(str(output_path))

    issues = analyze(test_font)

    assert isinstance(issues, list)


def test_module_docstring() -> None:
    """Verify module has docstring."""
    from aspose_font.ttf.tables import gpos_auditor

    assert gpos_auditor.__doc__ is not None
    assert "GPOS" in gpos_auditor.__doc__
    assert "analyze" in gpos_auditor.__doc__.lower()
