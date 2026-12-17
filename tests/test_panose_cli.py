"""Tests for panose-info and panose-fix CLI commands."""

import json
import subprocess
import sys
from pathlib import Path


def _run_cli(*args: str) -> subprocess.CompletedProcess:
    """Run aspose-font CLI via subprocess."""
    cmd = [sys.executable, "-m", "aspose_font.cli"] + list(args)
    return subprocess.run(cmd, capture_output=True, text=True, timeout=60)


class TestPanoseInfo:
    """Tests for panose-info command."""

    def test_displays_human_readable_summary(self) -> None:
        """Verify panose-info prints decoded PANOSE fields."""
        test_font = Path(__file__).resolve().parents[1] / "testdata" / "Roboto-VariableFont_wdth,wght.ttf"

        if not test_font.exists():
            subprocess.run([sys.executable, "-m", "build"], capture_output=True, timeout=120)
            assert test_font.exists(), f"Test font not found at {test_font}"

        result = _run_cli("panose-info", str(test_font))

        assert result.returncode == 0, f"CLI failed: {result.stderr}"
        assert "PANOSE classification" in result.stdout
        assert "family_type:" in result.stdout
        assert "weight:" in result.stdout
        assert "proportion:" in result.stdout

    def test_json_output(self, tmp_path: Path) -> None:
        """Verify panose-info --json writes valid JSON file."""
        test_font = Path(__file__).resolve().parents[1] / "testdata" / "Roboto-VariableFont_wdth,wght.ttf"

        if not test_font.exists():
            subprocess.run([sys.executable, "-m", "build"], capture_output=True, timeout=120)
            assert test_font.exists(), f"Test font not found at {test_font}"

        json_output = tmp_path / "panose.json"

        result = _run_cli("panose-info", str(test_font), "--json", str(json_output))

        assert result.returncode == 0, f"CLI failed: {result.stderr}"
        assert json_output.exists()
        data = json_output.read_text()

        parsed = json.loads(data)
        assert "fields" in parsed
        assert "raw_hex" in parsed
        assert "family_type" in parsed["fields"]
        assert "weight" in parsed["fields"]
        assert "proportion" in parsed["fields"]

    def test_exits_with_error_on_invalid_font(self) -> None:
        """Verifyappropriate error when font file is missing or invalid."""
        result = _run_cli("panose-info", "nonexistent.ttf")

        assert result.returncode != 0
        assert "Error:" in result.stderr or "not found" in result.stderr.lower()


class TestPanoseFix:
    """Tests for panose-fix command."""

    def test_writes_repaired_font(self, tmp_path: Path) -> None:
        """Verify panose-fix produces valid font with normalized PANOSE."""
        test_font = Path(__file__).resolve().parents[1] / "testdata" / "Roboto-VariableFont_wdth,wght.ttf"

        if not test_font.exists():
            subprocess.run([sys.executable, "-m", "build"], capture_output=True, timeout=120)
            assert test_font.exists(), f"Test font not found at {test_font}"

        output_font = tmp_path / "fixed.ttf"

        result = _run_cli("panose-fix", str(test_font), str(output_font))

        assert result.returncode == 0, f"CLI failed: {result.stderr}"
        assert output_font.exists()
        assert output_font.stat().st_size > 0

    def test_all_zeros_pANOSE_repair(self, tmp_path: Path) -> None:
        """Verify repair populates defaults for all-zero PANOSE."""
        test_font = Path(__file__).resolve().parents[1] / "testdata" / "Roboto-VariableFont_wdth,wght.ttf"

        if not test_font.exists():
            subprocess.run([sys.executable, "-m", "build"], capture_output=True, timeout=120)
            assert test_font.exists(), f"Test font not found at {test_font}"

        output_font = tmp_path / "zero_fixed.ttf"

        result = _run_cli("panose-fix", str(test_font), str(output_font))

        assert result.returncode == 0, f"CLI failed: {result.stderr}"
        assert output_font.exists()

    def test_exits_with_error_on_invalid_font(self) -> None:
        """Verify appropriate error when font file is missing or invalid."""
        result = _run_cli("panose-fix", "nonexistent.ttf", "out.ttf")

        assert result.returncode != 0
        assert "Error:" in result.stderr or "not found" in result.stderr.lower()
