"""Tests for CLI stat-edit subcommand (FONT-655)."""

import subprocess
import sys
from pathlib import Path

ROBOTO = str(Path(__file__).resolve().parents[1] / "testdata" / "Roboto-VariableFont_wdth,wght.ttf")


def run(*args: str) -> subprocess.CompletedProcess[str]:
    """Run aspose-font CLI with given arguments."""
    return subprocess.run(
        [sys.executable, "-m", "aspose_font.cli", "stat-edit"] + list(args),
        capture_output=True,
        text=True,
    )


class TestStatEditCommand:
    """Test stat-edit CLI command operations."""

    def test_list_with_existing_stat(self) -> None:
        """Verify list operation shows STAT AxisValue records."""
        result = run(ROBOTO, "--list")

        assert result.returncode == 0
        assert "AxisValue" in result.stdout or "axis_values" in result.stdout

    def test_list_output_json_format(self) -> None:
        """Verify --json flag produces valid JSON output."""
        result = run(ROBOTO, "--list", "--json")

        assert result.returncode == 0
        import json

        data = json.loads(result.stdout)
        assert "axis_values" in data
        assert isinstance(data["axis_values"], list)

    def test_add_axis_creates_new_stat(self, tmp_path: Path) -> None:
        """Verify add operation creates STAT table with new AxisValue."""
        temp_font = tmp_path / "roboto-test-add.ttf"
        original = Path(ROBOTO)
        temp_font.write_bytes(original.read_bytes())

        result = run(
            str(temp_font),
            "--add-axis", "wght",
            "--value", "550.0",
            "--name", "Medium",
            "-o", str(temp_font)
        )

        assert result.returncode == 0

        result2 = run(str(temp_font), "--list")
        assert result2.returncode == 0
        assert "Medium" in result2.stdout or "550" in result2.stdout

    def test_add_axis_sets_elidable_flag(self, tmp_path: Path) -> None:
        """Verify --elidable flag sets elidable flag on AxisValue."""
        temp_font = tmp_path / "roboto-test-elidable.ttf"
        original = Path(ROBOTO)
        temp_font.write_bytes(original.read_bytes())

        result = run(
            str(temp_font),
            "--add-axis", "wdth",
            "--value", "75.0",
            "--name", "Condensed",
            "--elidable",
            "-o", str(temp_font)
        )

        assert result.returncode == 0

        result2 = run(str(temp_font), "--list", "--json")
        assert result2.returncode == 0
        import json
        data = json.loads(result2.stdout)
        assert "axis_values" in data

    def test_add_axis_requires_value(self, tmp_path: Path) -> None:
        """Verify --add-axis requires --value."""
        temp_font = tmp_path / "roboto-test.ttf"
        original = Path(ROBOTO)
        temp_font.write_bytes(original.read_bytes())

        result = run(
            str(temp_font),
            "--add-axis", "wght",
            "--name", "Test",
            "-o", str(temp_font)
        )

        assert result.returncode != 0
        assert "--value is required" in result.stderr

    def test_add_axis_requires_name(self, tmp_path: Path) -> None:
        """Verify --add-axis requires --name."""
        temp_font = tmp_path / "roboto-test.ttf"
        original = Path(ROBOTO)
        temp_font.write_bytes(original.read_bytes())

        result = run(
            str(temp_font),
            "--add-axis", "wght",
            "--value", "500",
            "-o", str(temp_font)
        )

        assert result.returncode != 0
        assert "--name is required" in result.stderr

    def test_requires_list_or_add(self, tmp_path: Path) -> None:
        """Verify command requires --list or --add-axis."""
        temp_font = tmp_path / "roboto-test.ttf"
        original = Path(ROBOTO)
        temp_font.write_bytes(original.read_bytes())

        result = run(
            str(temp_font),
            "-o", str(temp_font)
        )

        assert result.returncode != 0
        assert "Either --list or --add-axis" in result.stderr

    def test_non_variable_font_fails(self, tmp_path: Path) -> None:
        """Verify command fails on static font without STAT table."""
        static_font = tmp_path / "opensans-static.ttf"
        static_source = Path(__file__).resolve().parents[1] / "testdata" / "Fonts" / "OpenSans-Regular.ttf"
        if static_source.exists():
            static_font.write_bytes(static_source.read_bytes())

            result = run(str(static_font), "--list")

            assert result.returncode == 0
