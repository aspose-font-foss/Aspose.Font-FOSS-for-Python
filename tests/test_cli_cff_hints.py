"""Tests for CLI cff-hints subcommand (FONT-665)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


def _run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    """Run the CLI with the given arguments."""
    return subprocess.run(
        [sys.executable, "-m", "aspose_font.cli"] + list(args),
        capture_output=True,
        text=True,
    )


class TestCffHints:
    """Integration tests for cff-hints CLI subcommand."""

    def test_cff_hints_font_without_cff(self, roboto_path: Path) -> None:
        """Test cff-hints with a non-CFF font (e.g., TTF)."""
        result = _run_cli("cff-hints", str(roboto_path))
        assert result.returncode == 0
        assert "CFF/CFF2 data: Not present" in result.stdout

    def test_cff_hints_cff_font_basic(self, opensans_cff_path: Path) -> None:
        """Test cff-hints with a basic CFF font outputs human-readable summary."""
        result = _run_cli("cff-hints", str(opensans_cff_path))
        assert result.returncode == 0
        assert "Font:" in result.stdout
        assert "Format:" in result.stdout
        assert "Glyphs:" in result.stdout
        assert "Private Dict Hinting Parameters:" in result.stdout
        assert "StdHW:" in result.stdout
        assert "StdVW:" in result.stdout

    def test_cff_hints_json_output(self, opensans_cff_path: Path) -> None:
        """Test cff-hints with --json flag outputs valid JSON to stdout."""
        result = _run_cli("cff-hints", str(opensans_cff_path), "--json")
        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert "font_name" in data
        assert "font_type" in data
        assert "num_glyphs" in data
        assert "hinting" in data
        assert "hint_operators" in data
        assert "alignment_zones" in data

    def test_cff_hints_json_output_file(self, opensans_cff_path: Path, tmp_path: Path) -> None:
        """Test cff-hints with --json-output flag writes JSON to file."""
        output_file = tmp_path / "report.json"
        result = _run_cli("cff-hints", str(opensans_cff_path), "--json-output", str(output_file))
        assert result.returncode == 0
        assert "Saved:" in result.stdout
        assert str(output_file) in result.stdout
        assert output_file.exists()
        data = json.loads(output_file.read_text(encoding="utf-8"))
        assert "hinting" in data
        assert "hint_operators" in data

    def test_cff_hints_cff2_font(self, tmp_path: Path) -> None:
        """Test cff-hints with a CFF2 font if available."""
        import pytest

        ttf_dir = tmp_path.resolve().parents[1] / "testdata"
        cff2_paths = [
            p for p in ttf_dir.glob("**/*.ttf")
            if b"CFF2" in p.read_bytes()
        ]
        if not cff2_paths:
            pytest.skip("No CFF2 test fonts available")

        result = _run_cli("cff-hints", str(cff2_paths[0]))
        assert result.returncode == 0
        assert "Format: CFF2" in result.stdout
