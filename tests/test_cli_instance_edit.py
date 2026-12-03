"""Tests for CLI instance-edit subcommand (FONT-610)."""

import subprocess
import sys
from pathlib import Path

ROBOTO = str(Path(__file__).resolve().parents[1] / "testdata" / "Roboto-VariableFont_wdth,wght.ttf")


def run(*args: str) -> subprocess.CompletedProcess[str]:
    """Run aspose-font CLI with given arguments."""
    return subprocess.run(
        [sys.executable, "-m", "aspose_font.cli", "instance-edit"] + list(args),
        capture_output=True,
        text=True,
    )


class TestInstanceEditCommand:
    """Test instance-edit CLI command operations."""

    def test_list_shows_all_named_instances(self) -> None:
        """Verify list operation shows all Roboto named instances."""
        result = run(ROBOTO, "list")

        assert result.returncode == 0
        assert "Regular" in result.stdout
        assert "Bold" in result.stdout
        assert "wght=" in result.stdout or "wdth=" in result.stdout

    def test_list_output_json_format(self) -> None:
        """Verify --json flag produces valid JSON output."""
        result = run(ROBOTO, "list", "--json")

        assert result.returncode == 0
        import json

        data = json.loads(result.stdout)
        assert "instances" in data
        assert isinstance(data["instances"], list)
        assert len(data["instances"]) >= 1

    def test_upsert_adds_new_instance(self, tmp_path: Path) -> None:
        """Verify upsert creates new instance and persists it."""
        temp_font = tmp_path / "roboto-temp.ttf"
        original = Path(ROBOTO)
        temp_font.write_bytes(original.read_bytes())

        result = run(
            str(temp_font),
            "upsert",
            "--name", "TestInstance",
            "--instance", "wght=550",
            "--instance", "wdth=90",
            "-o", str(temp_font)
        )

        assert result.returncode == 0

        result2 = run(str(temp_font), "list")
        assert result2.returncode == 0
        assert "TestInstance" in result2.stdout

    def test_upsert_updates_existing_instance(self, tmp_path: Path) -> None:
        """Verify upsert updates existing instance."""
        temp_font = tmp_path / "roboto-temp.ttf"
        original = Path(ROBOTO)
        temp_font.write_bytes(original.read_bytes())

        result1 = run(str(temp_font), "list", "--json")
        assert result1.returncode == 0
        import json

        data1 = json.loads(result1.stdout)
        existing = next((i for i in data1["instances"] if i["name"] == "Regular"), None)
        assert existing is not None

        new_wght = existing["coordinates"]["wght"] + 10
        result2 = run(
            str(temp_font),
            "upsert",
            "--name", "Regular",
            "--instance", f"wght={new_wght}",
            "-o", str(temp_font)
        )

        assert result2.returncode == 0

    def test_remove_deletes_instance(self, tmp_path: Path) -> None:
        """Verify remove deletes instance and it no longer appears in list."""
        temp_font = tmp_path / "roboto-temp.ttf"
        original = Path(ROBOTO)
        temp_font.write_bytes(original.read_bytes())

        result1 = run(str(temp_font), "list", "--json")
        assert result1.returncode == 0
        import json

        data1 = json.loads(result1.stdout)

        removable = None
        for inst in data1["instances"]:
            if inst["name"] != "Regular":
                removable = inst["name"]
                break

        if removable is None:
            temp_font2 = tmp_path / "roboto-temp2.ttf"
            temp_font2.write_bytes(original.read_bytes())
            result_create = run(
                str(temp_font2),
                "upsert",
                "--name", "ToRemove",
                "--instance", "wght=700",
                "-o", str(temp_font2)
            )
            assert result_create.returncode == 0

            result_remove = run(
                str(temp_font2),
                "remove",
                "--name", "ToRemove",
                "-o", str(temp_font2)
            )
            assert result_remove.returncode == 0

            result_verify = run(str(temp_font2), "list")
            assert result_verify.returncode == 0
            assert "ToRemove" not in result_verify.stdout
            return

        result2 = run(
            str(temp_font),
            "remove",
            "--name", removable,
            "-o", str(temp_font)
        )

        assert result2.returncode == 0

        result3 = run(str(temp_font), "list", "--json")
        assert result3.returncode == 0
        data3 = json.loads(result3.stdout)
        instance_names = [inst["name"] for inst in data3["instances"]]
        assert removable not in instance_names

    def test_upsert_validates_coordinates_out_of_bounds(self, tmp_path: Path) -> None:
        """Verify upsert rejects coordinates outside fvar axis bounds."""
        temp_font = tmp_path / "roboto-temp.ttf"
        original = Path(ROBOTO)
        temp_font.write_bytes(original.read_bytes())

        result = run(
            str(temp_font),
            "upsert",
            "--name", "OutOfBounds",
            "--instance", "wght=1000",
            "-o", str(temp_font)
        )

        assert result.returncode != 0
        assert result.stderr != ""

    def test_remove_nonexistent_instance_fails(self, tmp_path: Path) -> None:
        """Verify remove fails for non-existent instance."""
        temp_font = tmp_path / "roboto-temp.ttf"
        original = Path(ROBOTO)
        temp_font.write_bytes(original.read_bytes())

        result = run(
            str(temp_font),
            "remove",
            "--name", "NonExistentInstance12345",
            "-o", str(temp_font)
        )

        assert result.returncode != 0

    def test_list_non_variable_font_fails(self, tmp_path: Path) -> None:
        """Verify list fails on static font."""
        static_font = tmp_path / "opensans-static.ttf"
        static_source = Path(__file__).resolve().parents[1] / "testdata" / "Fonts" / "OpenSans-Regular.ttf"
        if static_source.exists():
            static_font.write_bytes(static_source.read_bytes())

            result = run(str(static_font), "list")

            assert result.returncode != 0
            assert "variable" in result.stderr.lower() or "no fvar" in result.stderr.lower()


class TestInstanceEditRequiredArgs:
    """Test required argument validation for instance-edit command."""

    def test_upsert_requires_name(self, tmp_path: Path) -> None:
        """Verify upsert operation requires --name argument."""
        temp_font = tmp_path / "roboto-temp.ttf"
        original = Path(ROBOTO)
        temp_font.write_bytes(original.read_bytes())

        result = run(
            str(temp_font),
            "upsert",
            "--instance", "wght=500",
            "-o", str(temp_font)
        )

        assert result.returncode != 0
        assert "--name is required" in result.stderr

    def test_upsert_requires_instance(self, tmp_path: Path) -> None:
        """Verify upsert operation requires --instance argument."""
        temp_font = tmp_path / "roboto-temp.ttf"
        original = Path(ROBOTO)
        temp_font.write_bytes(original.read_bytes())

        result = run(
            str(temp_font),
            "upsert",
            "--name", "Test",
            "-o", str(temp_font)
        )

        assert result.returncode != 0
        assert "--instance is required" in result.stderr

    def test_remove_requires_name(self, tmp_path: Path) -> None:
        """Verify remove operation requires --name argument."""
        temp_font = tmp_path / "roboto-temp.ttf"
        original = Path(ROBOTO)
        temp_font.write_bytes(original.read_bytes())

        result = run(
            str(temp_font),
            "remove",
            "-o", str(temp_font)
        )

        assert result.returncode != 0
        assert "--name is required" in result.stderr

    def test_invalid_operation_fails(self, tmp_path: Path) -> None:
        """Verify invalid operation name fails."""
        temp_font = tmp_path / "roboto-temp.ttf"
        original = Path(ROBOTO)
        temp_font.write_bytes(original.read_bytes())

        result = run(
            str(temp_font),
            "invalid-op",
            "-o", str(temp_font)
        )

        assert result.returncode != 0
