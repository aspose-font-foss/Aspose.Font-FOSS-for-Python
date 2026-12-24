"""Tests for CLI fallback-css-cls command (FONT-661)."""

import subprocess
import sys
from pathlib import Path


class TestFallbackCssClsCLI:
    """Integration tests for CLI fallback-css-cls command."""

    def test_cli_output_contains_font_display_swap(
        self, roboto_static_path: Path, tmp_path: Path
    ) -> None:
        """Verify CLI output contains font-display: swap; declaration."""
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "aspose_font.cli",
                "fallback-css-cls",
                "--font",
                str(roboto_static_path),
            ],
            capture_output=True,
            text=True,
        )

        assert result.returncode == 0
        assert "font-display: swap;" in result.stdout

    def test_cli_output_contains_css_variables(
        self, roboto_static_path: Path, tmp_path: Path
    ) -> None:
        """Verify CLI output contains CSS variable definitions."""
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "aspose_font.cli",
                "fallback-css-cls",
                "--font",
                str(roboto_static_path),
            ],
            capture_output=True,
            text=True,
        )

        assert result.returncode == 0
        assert "--font-ascent:" in result.stdout
        assert "--font-descent:" in result.stdout
        assert "--font-line-height:" in result.stdout
        assert "--font-cap-height:" in result.stdout
        assert "--font-x-height:" in result.stdout

    def test_cli_output_contains_comment(
        self, roboto_static_path: Path, tmp_path: Path
    ) -> None:
        """Verify CLI output contains CLS prevention comment."""
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "aspose_font.cli",
                "fallback-css-cls",
                "--font",
                str(roboto_static_path),
            ],
            capture_output=True,
            text=True,
        )

        assert result.returncode == 0
        assert "/* CLS prevention */" in result.stdout

    def test_cli_exits_with_zero_on_success(
        self, roboto_static_path: Path, tmp_path: Path
    ) -> None:
        """Verify CLI exits with code 0 on successful metric extraction."""
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "aspose_font.cli",
                "fallback-css-cls",
                "--font",
                str(roboto_static_path),
            ],
            capture_output=True,
        )
        assert result.returncode == 0

    def test_cli_error_on_nonexistent_font(self) -> None:
        """Verify CLI exits with non-zero code for missing font."""
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "aspose_font.cli",
                "fallback-css-cls",
                "--font",
                "nonexistent.ttf",
            ],
            capture_output=True,
            text=True,
        )
        assert result.returncode != 0
        assert "not found" in result.stderr.lower()
