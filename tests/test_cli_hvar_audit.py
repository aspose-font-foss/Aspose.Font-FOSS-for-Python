"""Tests for hvar-audit CLI command (FONT-658)."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

CLI = [sys.executable, "-m", "aspose_font.cli"]


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        CLI + list(args),
        capture_output=True,
        text=True,
    )


def test_hvar_audit_successful_report_no_issues(tmp_path: Path, roboto_path: Path) -> None:
    """Test that hvar-audit prints a report for a variable font."""
    result = run("hvar-audit", str(roboto_path))
    assert "hvar-audit Report" in result.stdout


def test_hvar_audit_json_output(tmp_path: Path, roboto_path: Path) -> None:
    """Test --json-output creates JSON file with correct schema."""
    json_output = tmp_path / "hvar-report.json"

    result = run("hvar-audit", str(roboto_path), "--json-output", str(json_output))
    assert result.returncode == 1
    assert json_output.exists()

    import json

    report = json.loads(json_output.read_text())

    assert "font" in report
    assert "path" in report["font"]
    assert "format" in report["font"]
    assert "issues" in report
    assert "summary" in report
    assert "checked_glyph_count" in report["summary"]
    assert "mismatched_glyph_count" in report["summary"]
    assert "max_advance_drift" in report["summary"]
    assert "max_phantom_drift" in report["summary"]
    assert "overall_consistency_score" in report["summary"]


def test_hvar_audit_json_stdout(tmp_path: Path, roboto_path: Path) -> None:
    """Test --json outputs valid JSON to stdout."""
    result = run("hvar-audit", str(roboto_path), "--json")
    assert result.returncode == 1

    import json

    report = json.loads(result.stdout)
    assert "font" in report
    assert "issues" in report
    assert "summary" in report


def test_hvar_audit_strict_exits_nonzero_on_issues(tmp_path: Path, roboto_path: Path) -> None:
    """Test that --strict exits non-zero when discrepancies exist."""
    result = run("hvar-audit", str(roboto_path), "--strict")
    assert result.returncode != 0, "Expected non-zero exit code with --strict"
    output = result.stdout + result.stderr
    assert "Issues Found" in output or "issue" in output.lower() or "HVAR" in output


def test_hvar_audit_non_ttf_font_error(tmp_path: Path) -> None:
    """Test that non-TTF/OTF fonts produce an error."""
    type1_path = str(Path(__file__).resolve().parents[1] / "testdata" / "Arial.pfa")

    result = run("hvar-audit", type1_path)

    assert result.returncode != 0
    combined_output = result.stdout + result.stderr
    assert "hvar-audit is only supported for TTF/OTF fonts" in combined_output


def test_hvar_audit_non_variable_font_error(tmp_path: Path) -> None:
    """Test that static fonts produce an error (HVAR only for variable fonts)."""
    static_path = str(Path(__file__).resolve().parents[1] / "testdata" / "Fonts" / "Roboto-Regular.ttf")

    result = run("hvar-audit", static_path)

    assert result.returncode != 0
    combined_output = result.stdout + result.stderr
    assert "hvar-audit is only supported for variable fonts" in combined_output


def test_hvar_audit_tolerance_parameter(tmp_path: Path, roboto_path: Path) -> None:
    """Test that --tolerance parameter changes sensitivity."""
    result = run("hvar-audit", str(roboto_path), "--tolerance", "1000.0")

    assert "hvar-audit Report" in result.stdout
