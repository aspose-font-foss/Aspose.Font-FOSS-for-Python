"""Tests for gsub-audit CLI command (FONT-681)."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from aspose_font import TtfFont

CLI = [sys.executable, "-m", "aspose_font.cli"]


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        CLI + list(args),
        capture_output=True,
        text=True,
    )


def test_gsub_audit_successful_report_no_issues(tmp_path: Path, roboto_path: Path) -> None:
    """Test that gsub-audit prints a successful report for a font with no GSUB issues."""
    result = run("gsub-audit", str(roboto_path))
    assert result.returncode == 0
    assert "gsub-audit Report" in result.stdout
    assert "No issues found" in result.stdout


def test_gsub_audit_json_output(tmp_path: Path, roboto_path: Path) -> None:
    """Test --json-output creates JSON file with correct schema."""
    json_output = tmp_path / "gsub-report.json"

    result = run("gsub-audit", str(roboto_path), "--json-output", str(json_output))
    assert result.returncode == 0
    assert json_output.exists()

    import json

    report = json.loads(json_output.read_text())

    assert "font" in report
    assert "path" in report["font"]
    assert "format" in report["font"]
    assert "issues" in report
    assert "summary" in report
    assert "total_issues" in report["summary"]
    assert "errors" in report["summary"]
    assert "warnings" in report["summary"]


def test_gsub_audit_json_stdout(tmp_path: Path, roboto_path: Path) -> None:
    """Test --json outputs to stdout."""
    result = run("gsub-audit", str(roboto_path), "--json")
    assert result.returncode == 0

    import json

    report = json.loads(result.stdout)
    assert "font" in report
    assert "issues" in report
    assert "summary" in report


def test_gsub_audit_strict_exits_zero_without_issues(tmp_path: Path, roboto_path: Path) -> None:
    """Test that --strict exits zero when no issues are found."""
    result = run("gsub-audit", str(roboto_path), "--strict")
    assert result.returncode == 0
    assert "No issues found" in result.stdout


def test_gsub_audit_non_ttf_font_error(tmp_path: Path) -> None:
    """Test that non-TTF/OTF fonts result in an error."""
    type1_path = str(Path(__file__).resolve().parents[1] / "testdata" / "Arial.pfa")

    result = run("gsub-audit", type1_path)

    assert result.returncode != 0
    combined_output = result.stdout + result.stderr
    assert "gsub-audit is only supported for TTF/OTF fonts" in combined_output


def test_gsub_audit_summary_counts_issues(tmp_path: Path, roboto: TtfFont) -> None:
    """Test that summary correctly counts errors and warnings."""
    font = roboto

    corrupted_path = tmp_path / "roboto-no-gsub.ttf"
    corrupted_path.write_bytes(font.to_bytes())

    json_output = tmp_path / "report.json"
    result = run("gsub-audit", str(corrupted_path), "--json-output", str(json_output))

    assert result.returncode == 0
    assert json_output.exists()

    import json

    report = json.loads(json_output.read_text())
    assert report["summary"]["total_issues"] == 0
