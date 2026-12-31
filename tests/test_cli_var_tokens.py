"""Tests for CLI var-tokens subcommand (FONT-644)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.fixture
def roboto_path(testdata_dir: Path) -> Path:
    return testdata_dir / "Roboto-VariableFont_wdth,wght.ttf"


@pytest.fixture
def roboto_static_path(testdata_dir: Path) -> Path:
    return testdata_dir / "Fonts" / "Roboto-Regular.ttf"


class TestVarTokensCLI:
    """Test var-tokens CLI subcommand."""

    def test_var_tokens_css_output_defaults_to_current_dir(
        self, roboto_path: Path, tmp_path: Path, monkeypatch
    ) -> None:
        """Test CSS output file generation with defaults."""
        monkeypatch.chdir(tmp_path)
        result = subprocess.run(
            [sys.executable, "-m", "aspose_font.cli", "var-tokens", str(roboto_path)],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0
        output_file = tmp_path / "design-tokens.css"
        assert output_file.exists()
        content = output_file.read_text(encoding="utf-8")
        assert ":root {" in content
        assert "--font-axis-wght-min:" in content
        assert "font-variation-settings:" in content
        assert "Saved:" in result.stdout
        assert "design-tokens.css" in result.stdout

    def test_var_tokens_json_output(self, roboto_path: Path, tmp_path: Path, monkeypatch) -> None:
        """Test JSON output file generation."""
        monkeypatch.chdir(tmp_path)
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "aspose_font.cli",
                "var-tokens",
                str(roboto_path),
                "--format",
                "json",
            ],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0
        output_file = tmp_path / "design-tokens.json"
        assert output_file.exists()
        content = output_file.read_text(encoding="utf-8")
        data = json.loads(content)
        assert data["specification"] == "w3c-design-tokens"
        assert "axes" in data
        assert "instances" in data
        assert "Saved:" in result.stdout
        assert "design-tokens.json" in result.stdout

    def test_var_tokens_custom_output_dir(self, roboto_path: Path, tmp_path: Path) -> None:
        """Test custom output directory via --output-dir."""
        output_dir = tmp_path / "outputs"
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "aspose_font.cli",
                "var-tokens",
                str(roboto_path),
                "--output-dir",
                str(output_dir),
            ],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0
        output_file = output_dir / "design-tokens.css"
        assert output_file.exists()
        assert "Saved:" in result.stdout
        assert str(output_file) in result.stdout

    def test_var_tokens_static_font_css_empty_output(self, roboto_static_path: Path, tmp_path: Path, monkeypatch) -> None:
        """Test static font produces empty CSS (matching engine behavior)."""
        monkeypatch.chdir(tmp_path)
        result = subprocess.run(
            [sys.executable, "-m", "aspose_font.cli", "var-tokens", str(roboto_static_path)],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0
        output_file = tmp_path / "design-tokens.css"
        assert output_file.exists()
        content = output_file.read_text(encoding="utf-8")
        assert content == ""

    def test_var_tokens_static_font_json_structure(self, roboto_static_path: Path, tmp_path: Path, monkeypatch) -> None:
        """Test static font produces empty JSON structure (matching engine behavior)."""
        monkeypatch.chdir(tmp_path)
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "aspose_font.cli",
                "var-tokens",
                str(roboto_static_path),
                "--format",
                "json",
            ],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0
        output_file = tmp_path / "design-tokens.json"
        assert output_file.exists()
        content = output_file.read_text(encoding="utf-8")
        data = json.loads(content)
        assert data["specification"] == "w3c-design-tokens"
        assert data["axes"] == []
        assert data["instances"] == []

    def test_var_tokens_css_output_matches_engine(self, roboto_path: Path, tmp_path: Path, monkeypatch) -> None:
        """Test that CSS output exactly matches VariableDesignTokenGenerator.to_css()."""
        monkeypatch.chdir(tmp_path)
        from aspose_font import FontLoader, VariableDesignTokenGenerator

        expected_css = VariableDesignTokenGenerator.to_css(FontLoader.open(str(roboto_path)))

        result = subprocess.run(
            [sys.executable, "-m", "aspose_font.cli", "var-tokens", str(roboto_path)],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0
        output_file = tmp_path / "design-tokens.css"
        actual_css = output_file.read_text(encoding="utf-8")

        assert actual_css == expected_css

    def test_var_tokens_json_output_matches_engine(self, roboto_path: Path, tmp_path: Path, monkeypatch) -> None:
        """Test that JSON output exactly matches VariableDesignTokenGenerator.to_json()."""
        monkeypatch.chdir(tmp_path)
        from aspose_font import FontLoader, VariableDesignTokenGenerator

        expected_json = VariableDesignTokenGenerator.to_json(FontLoader.open(str(roboto_path)))

        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "aspose_font.cli",
                "var-tokens",
                str(roboto_path),
                "--format",
                "json",
            ],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0
        output_file = tmp_path / "design-tokens.json"
        actual_json = json.loads(output_file.read_text(encoding="utf-8"))

        assert actual_json == expected_json

    def test_var_tokens_cli_exit_code_zero_on_success(self, roboto_path: Path, tmp_path: Path, monkeypatch) -> None:
        """Test CLI exits with status code 0 on success."""
        monkeypatch.chdir(tmp_path)
        result = subprocess.run(
            [sys.executable, "-m", "aspose_font.cli", "var-tokens", str(roboto_path)],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0

    def test_var_tokens_error_on_nonexistent_font(self, tmp_path: Path, monkeypatch) -> None:
        """Test CLI exits with non-zero code on missing font file."""
        monkeypatch.chdir(tmp_path)
        result = subprocess.run(
            [sys.executable, "-m", "aspose_font.cli", "var-tokens", "nonexistent.ttf"],
            capture_output=True,
            text=True,
        )
        assert result.returncode != 0
        assert "Saved:" not in result.stdout
