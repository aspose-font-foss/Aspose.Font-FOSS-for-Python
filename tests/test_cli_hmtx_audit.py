"""Tests for hmtx-audit CLI command (FONT-616)."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from aspose_font import FontLoader, TtfFont

CLI = [sys.executable, "-m", "aspose_font.cli"]


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        CLI + list(args),
        capture_output=True,
        text=True,
    )


def test_hmtx_audit_successful_report_no_issues(tmp_path: Path, roboto_path: Path) -> None:
    """Test that hmtx-audit prints a successful report for a font with no issues."""
    result = run("hmtx-audit", str(roboto_path))
    assert result.returncode == 0
    assert "hmtx-audit Report" in result.stdout
    assert "No issues found" in result.stdout


def test_hmtx_audit_json_output(tmp_path: Path, roboto_path: Path) -> None:
    """Test --json output format."""
    json_output = tmp_path / "hmtx-report.json"

    result = run("hmtx-audit", str(roboto_path), "--json-output", str(json_output))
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


def test_hmtx_audit_json_stdout(tmp_path: Path, roboto_path: Path) -> None:
    """Test --json outputs to stdout."""
    result = run("hmtx-audit", str(roboto_path), "--json")
    assert result.returncode == 0

    import json

    report = json.loads(result.stdout)
    assert "font" in report
    assert "issues" in report
    assert "summary" in report


def test_hmtx_audit_fix_advance_width_max(tmp_path: Path, roboto: TtfFont) -> None:
    """Test that --fix repairs hhea.advance_width_max mismatch."""
    font = roboto

    original_metrics = font.ttf_tables.hmtx.metrics
    max_advance = max(m.advance_width for m in original_metrics)

    # Set hhea.advance_width_max lower than actual max
    font.ttf_tables.hhea.advance_width_max = max_advance - 100

    # Serialize - this should be readable since we only changed hhea
    corrupted_path = tmp_path / "bad-advance-width.ttf"
    corrupted_path.write_bytes(font.to_bytes())

    # Verify we can read it back
    read_back = FontLoader.open(str(corrupted_path))
    assert isinstance(read_back, TtfFont)
    assert read_back.ttf_tables.hhea.advance_width_max == max_advance - 100

    output_path = tmp_path / "fixed.ttf"

    result = run("hmtx-audit", str(corrupted_path), "--fix", "-o", str(output_path))

    assert result.returncode == 0, f"CLI failed: {result.stderr}"
    assert output_path.exists(), "Output file not created"

    fixed_font = FontLoader.open(str(output_path))
    assert isinstance(fixed_font, TtfFont)
    assert fixed_font.ttf_tables.hhea is not None
    assert fixed_font.ttf_tables.hmtx is not None

    max_advance_fixed = max(m.advance_width for m in fixed_font.ttf_tables.hmtx.metrics)
    assert fixed_font.ttf_tables.hhea.advance_width_max >= max_advance_fixed


def test_hmtx_audit_strict_exits_nonzero_on_issues(tmp_path: Path, roboto: TtfFont) -> None:
    """Test that --strict exits non-zero when issues are found."""
    font = roboto

    original_metrics = font.ttf_tables.hmtx.metrics
    max_advance = max(m.advance_width for m in original_metrics)

    # Create issue: advance_width_max lower than actual max
    font.ttf_tables.hhea.advance_width_max = max_advance - 100

    corrupted_path = tmp_path / "bad-metrics.ttf"
    corrupted_path.write_bytes(font.to_bytes())

    result = run("hmtx-audit", str(corrupted_path), "--strict")

    assert result.returncode != 0, "Expected non-zero exit code with --strict"
    output = result.stdout + result.stderr
    assert "Issues Found" in output or "issue" in output.lower() or "ERROR" in output


def test_hmtx_audit_strict_exits_zero_without_issues(tmp_path: Path, roboto_path: Path) -> None:
    """Test that --strict exits zero when no issues are found."""
    result = run("hmtx-audit", str(roboto_path), "--strict")
    assert result.returncode == 0
    assert "No issues found" in result.stdout


def test_hmtx_audit_non_ttf_font_error(tmp_path: Path) -> None:
    """Test that non-TTF/OTF fonts result in an error."""
    type1_path = str(Path(__file__).resolve().parents[1] / "testdata" / "Arial.pfa")

    result = run("hmtx-audit", type1_path)

    assert result.returncode != 0
    combined_output = result.stdout + result.stderr
    assert "hmtx-audit is only supported for TTF/OTF fonts" in combined_output


def test_hmtx_audit_fix_requires_output(tmp_path: Path, roboto_path: Path) -> None:
    """Test that --fix without -o produces an error from the CLI."""
    result = run("hmtx-audit", str(roboto_path), "--fix")

    assert result.returncode != 0


def test_hmtx_audit_output_directory_created(tmp_path: Path, roboto_path: Path) -> None:
    """Test that output directory is created if it doesn't exist."""
    output_dir = tmp_path / "subdir" / "output"
    output_path = output_dir / "output.ttf"

    result = run("hmtx-audit", str(roboto_path), "--fix", "-o", str(output_path))

    assert result.returncode == 0
    assert output_path.exists()


def test_hmtx_audit_summary_counts_issues(tmp_path: Path, roboto: TtfFont) -> None:
    """Test that summary correctly counts errors and warnings."""
    font = roboto

    original_metrics = font.ttf_tables.hmtx.metrics
    max_advance = max(m.advance_width for m in original_metrics)

    # Create issue: advance_width_max lower than actual max
    font.ttf_tables.hhea.advance_width_max = max_advance - 100

    corrupted_path = tmp_path / "bad-metrics.ttf"
    corrupted_path.write_bytes(font.to_bytes())

    json_output = tmp_path / "report.json"
    result = run("hmtx-audit", str(corrupted_path), "--json-output", str(json_output))

    assert result.returncode != 0, "Expected non-zero exit code with issues"
    assert json_output.exists(), "JSON output file not created"

    import json

    report = json.loads(json_output.read_text())
    assert report["summary"]["total_issues"] >= 1
    assert report["summary"]["errors"] >= 1
