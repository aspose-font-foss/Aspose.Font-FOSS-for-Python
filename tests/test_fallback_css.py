"""Tests for CSS fallback metrics override generator (FONT-660)."""

import subprocess
import sys
from pathlib import Path

import pytest

from aspose_font.fallback_metrics import generate_fallback_metrics


class TestFallbackMetrics:
    """Unit tests for generate_fallback_metrics function."""

    def test_returns_dict_with_required_keys(self, roboto_static_path: Path) -> None:
        """Verify returned dictionary contains all required keys."""
        metrics = generate_fallback_metrics(roboto_static_path)

        required_keys = {"ascent", "descent", "line-height", "cap-height", "x-height"}
        assert required_keys.issubset(metrics.keys())

    def test_values_are_numeric(self, roboto_static_path: Path) -> None:
        """Verify all metric values are numeric types."""
        metrics = generate_fallback_metrics(roboto_static_path)

        for key, value in metrics.items():
            assert isinstance(value, (int, float)), f"{key} must be numeric, got {type(value)}"

    def test_ascent_positive_integer(self, roboto_static_path: Path) -> None:
        """Verify ascent is a positive integer."""
        metrics = generate_fallback_metrics(roboto_static_path)
        assert metrics["ascent"] > 0
        assert isinstance(metrics["ascent"], int)

    def test_descent_is_integer(self, roboto_static_path: Path) -> None:
        """Verify descent is an integer."""
        metrics = generate_fallback_metrics(roboto_static_path)
        assert isinstance(metrics["descent"], int)

    def test_line_height_calculated(self, roboto_static_path: Path) -> None:
        """Verify line-height is sum of ascent, descent, and line_gap."""
        metrics = generate_fallback_metrics(roboto_static_path)
        # line-height should be >= |ascent| + |descent|
        assert metrics["line-height"] >= abs(metrics["ascent"]) + abs(metrics["descent"])

    def test_cap_height_reasonable(self, roboto_static_path: Path) -> None:
        """Verify cap-height is positive and less than or equal to ascent."""
        metrics = generate_fallback_metrics(roboto_static_path)
        assert 0 < metrics["cap-height"] <= metrics["ascent"]

    def test_x_height_reasonable(self, roboto_static_path: Path) -> None:
        """Verify x-height is positive and less than or equal to cap-height."""
        metrics = generate_fallback_metrics(roboto_static_path)
        assert 0 < metrics["x-height"] <= metrics["cap-height"]

    def test_nonexistent_font_raises_file_not_found(self) -> None:
        """Verify FileNotFoundError for non-existent font."""
        with pytest.raises(FileNotFoundError):
            generate_fallback_metrics(Path("nonexistent.ttf"))


class TestFallbackMetricsIntegration:
    """Integration tests for CLI fallback-css command."""

    def test_cli_output_format(self, roboto_static_path: Path, tmp_path: Path) -> None:
        """Verify CLI output matches expected CSS variable format."""
        result = subprocess.run(
            [sys.executable, "-m", "aspose_font.cli", "fallback-css", "--font", str(roboto_static_path)],
            capture_output=True,
            text=True
        )

        assert result.returncode == 0
        assert "--font-ascent:" in result.stdout
        assert "--font-descent:" in result.stdout
        assert "--font-line-height:" in result.stdout
        assert "--font-cap-height:" in result.stdout
        assert "--font-x-height:" in result.stdout

    def test_cli_exits_with_zero_on_success(self, roboto_static_path: Path) -> None:
        """Verify CLI exits with code 0 on successful metric extraction."""
        result = subprocess.run(
            [sys.executable, "-m", "aspose_font.cli", "fallback-css", "--font", str(roboto_static_path)],
            capture_output=True
        )
        assert result.returncode == 0

    def test_cli_error_on_nonexistent_font(self) -> None:
        """Verify CLI exits with non-zero code for missing font."""
        result = subprocess.run(
            [sys.executable, "-m", "aspose_font.cli", "fallback-css", "--font", "nonexistent.ttf"],
            capture_output=True,
            text=True
        )
        assert result.returncode != 0
        assert "not found" in result.stderr.lower()
