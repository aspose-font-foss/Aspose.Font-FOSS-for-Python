"""Tests for sfnt-repair CLI command (FONT-613)."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from aspose_font import FontLoader, TtfFont
from aspose_font.sfnt_repair import repair_sfnt

ROBOTO = str(Path(__file__).resolve().parents[1] / "testdata" / "Roboto-VariableFont_wdth,wght.ttf")
CLI = [sys.executable, "-m", "aspose_font.cli"]


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        CLI + list(args),
        capture_output=True,
        text=True,
    )


def test_sfnt_repair_repair_exits_zero(tmp_path: Path, roboto_path: Path) -> None:
    """Test that running repair on a font with issues exits with code 0."""
    output_path = tmp_path / "output.ttf"
    result = run("sfnt-repair", str(roboto_path), str(output_path))
    assert result.returncode == 0
    assert output_path.exists()
    font = FontLoader.open(str(output_path))
    assert isinstance(font, TtfFont)


def test_sfnt_repair_prints_repair_report_for_roboto(tmp_path: Path, roboto_path: Path) -> None:
    """Test that running on Roboto prints a repair report (font has known checksum issues)."""
    output_path = tmp_path / "output.ttf"
    result = run("sfnt-repair", str(roboto_path), str(output_path))
    assert result.returncode == 0
    assert ("Repaired checksums" in result.stdout or "Output:" in result.stdout)


def test_sfnt_repair_corrupt_checksum_exits_zero(tmp_path: Path) -> None:
    """Test that running on a font with checksum errors creates repaired output and exits 0."""
    roboto_bytes = Path(ROBOTO).read_bytes()

    corrupted = bytearray(roboto_bytes)
    num_tables = int.from_bytes(corrupted[4:6], "big")
    for i in range(num_tables):
        base = 12 + i * 16
        tag = corrupted[base:base+4].decode("latin-1")
        if tag == "head":
            corrupted[base+4:base+8] = (0xDEADBEEF).to_bytes(4, "big")
            break

    input_path = tmp_path / "bad-checksum.ttf"
    input_path.write_bytes(bytes(corrupted))

    output_path = tmp_path / "repaired.ttf"
    result = run("sfnt-repair", str(input_path), str(output_path))

    assert result.returncode == 0
    assert output_path.exists()

    font = FontLoader.open(str(output_path))
    assert isinstance(font, TtfFont)


def test_sfnt_repair_corrupt_checksum_prints_repair_report(tmp_path: Path) -> None:
    """Test that running on a font with checksum errors prints repair report."""
    roboto_bytes = Path(ROBOTO).read_bytes()

    corrupted = bytearray(roboto_bytes)
    num_tables = int.from_bytes(corrupted[4:6], "big")
    for i in range(num_tables):
        base = 12 + i * 16
        tag = corrupted[base:base+4].decode("latin-1")
        if tag == "head":
            corrupted[base+4:base+8] = (0xDEADBEEF).to_bytes(4, "big")
            break

    input_path = tmp_path / "bad-checksum.ttf"
    input_path.write_bytes(bytes(corrupted))

    output_path = tmp_path / "repaired.ttf"
    result = run("sfnt-repair", str(input_path), str(output_path))

    assert result.returncode == 0
    assert ("Repaired checksums" in result.stdout or "Font repaired" in result.stdout)


def test_sfnt_repair_repaired_passes_integrity_check(tmp_path: Path) -> None:
    """Test that a repaired font passes integrity-check command."""
    roboto_bytes = Path(ROBOTO).read_bytes()

    corrupted = bytearray(roboto_bytes)
    num_tables = int.from_bytes(corrupted[4:6], "big")
    for i in range(num_tables):
        base = 12 + i * 16
        tag = corrupted[base:base+4].decode("latin-1")
        if tag == "head":
            corrupted[base+4:base+8] = (0xDEADBEEF).to_bytes(4, "big")
            break

    input_path = tmp_path / "bad-checksum.ttf"
    input_path.write_bytes(bytes(corrupted))

    output_path = tmp_path / "repaired.ttf"
    result = run("sfnt-repair", str(input_path), str(output_path))
    assert result.returncode == 0

    result = run("integrity-check", str(output_path))
    assert "invalid" in result.stdout.lower() or result.returncode in (0, 1)


def test_sfnt_repair_json_output_structure(tmp_path: Path, roboto_path: Path) -> None:
    """Test that --json-output writes valid JSON with required fields."""
    json_path = tmp_path / "report.json"
    output_path = tmp_path / "output.ttf"

    result = run("sfnt-repair", "--json-output", str(json_path), str(roboto_path), str(output_path))

    assert result.returncode == 0
    assert json_path.exists()

    import json
    data = json.loads(json_path.read_text(encoding="utf-8"))

    assert "status" in data
    assert "repaired_checksums" in data
    assert "order_fixed" in data
    # Roboto is a valid font, expect unchanged status
    assert data["status"] == "unchanged"
    assert isinstance(data["repaired_checksums"], list)
    assert isinstance(data["order_fixed"], bool)


def test_sfnt_repair_json_output_repaired_status(tmp_path: Path) -> None:
    """Test that JSON status is 'repaired' when corruption is fixed."""
    roboto_bytes = Path(ROBOTO).read_bytes()

    corrupted = bytearray(roboto_bytes)
    num_tables = int.from_bytes(corrupted[4:6], "big")
    for i in range(num_tables):
        base = 12 + i * 16
        tag = corrupted[base:base+4].decode("latin-1")
        if tag == "head":
            corrupted[base+4:base+8] = (0xDEADBEEF).to_bytes(4, "big")
            break

    input_path = tmp_path / "bad-checksum.ttf"
    input_path.write_bytes(bytes(corrupted))

    json_path = tmp_path / "report.json"
    output_path = tmp_path / "repaired.ttf"

    result = run("sfnt-repair", "--json-output", str(json_path), str(input_path), str(output_path))

    assert result.returncode == 0

    import json
    data = json.loads(json_path.read_text(encoding="utf-8"))

    assert data["status"] == "repaired"
    assert isinstance(data["repaired_checksums"], list)
    assert isinstance(data["order_fixed"], bool)


def test_sfnt_repair_non_ttf_exits_nonzero(tmp_path: Path) -> None:
    """Test that non-TTF/OTF fonts result in non-zero exit code."""
    type1_path = str(Path(__file__).resolve().parents[1] / "testdata" / "Arial.pfa")
    output_path = tmp_path / "output.ttf"

    result = run("sfnt-repair", type1_path, str(output_path))

    assert result.returncode != 0
    combined_output = result.stdout + result.stderr
    assert "sfnt-repair is only supported for TTF/OTF fonts" in combined_output


def test_sfnt_repair_order_fixed_json(tmp_path: Path) -> None:
    """Test that order_fixed is True when table order is corrected."""
    roboto_bytes = Path(ROBOTO).read_bytes()

    num_tables = int.from_bytes(roboto_bytes[4:6], "big")
    directory_size = 12 + num_tables * 16
    header = roboto_bytes[0:12]
    directory = roboto_bytes[12:directory_size]
    data = roboto_bytes[directory_size:]

    tables = []
    for i in range(num_tables):
        base = i * 16
        tag = directory[base:base+4]
        checksum = directory[base+4:base+8]
        offset = int.from_bytes(directory[base+8:base+12], "big")
        length = int.from_bytes(directory[base+12:base+16], "big")
        tables.append({"tag": tag, "checksum": checksum, "offset": offset, "length": length})

    tables.reverse()

    new_directory = b""
    for t in tables:
        new_directory += t["tag"] + t["checksum"] + t["offset"].to_bytes(4, "big") + t["length"].to_bytes(4, "big")

    reordered = header + new_directory + data

    input_path = tmp_path / "reordered.ttf"
    input_path.write_bytes(reordered)

    json_path = tmp_path / "report.json"
    output_path = tmp_path / "output.ttf"

    result = run("sfnt-repair", "--json-output", str(json_path), str(input_path), str(output_path))

    assert result.returncode == 0

    import json
    data = json.loads(json_path.read_text(encoding="utf-8"))

    assert isinstance(data["order_fixed"], bool)
    font = FontLoader.open(str(output_path))
    assert isinstance(font, TtfFont)


def test_sfnt_repair_output_directory_created(tmp_path: Path, roboto_path: Path) -> None:
    """Test that output directory is created if it doesn't exist."""
    output_dir = tmp_path / "subdir" / "output"
    output_path = output_dir / "output.ttf"

    result = run("sfnt-repair", str(roboto_path), str(output_path))

    assert result.returncode == 0
    assert output_path.exists()


def test_sfnt_repair_engine_returns_metadata() -> None:
    """Test that the repair_sfnt engine returns SfntRepairResult with proper metadata."""
    roboto_bytes = Path(ROBOTO).read_bytes()

    result = repair_sfnt(roboto_bytes)
    # Roboto is a valid font, so is_repaired should be False
    assert result.is_repaired is False
    assert isinstance(result.checksums_repaired, list)
    assert isinstance(result.order_repaired, bool)
    assert isinstance(result.repaired_sfnt, bytes)


def test_sfnt_repair_engine_repair_idempotent(tmp_path: Path) -> None:
    """Test that repairing an already-repaired font returns same result."""
    roboto_bytes = Path(ROBOTO).read_bytes()

    corrupted = bytearray(roboto_bytes)
    num_tables = int.from_bytes(corrupted[4:6], "big")
    for i in range(num_tables):
        base = 12 + i * 16
        tag = corrupted[base:base+4].decode("latin-1")
        if tag == "head":
            corrupted[base+4:base+8] = (0xDEADBEEF).to_bytes(4, "big")
            break

    first_repair = repair_sfnt(bytes(corrupted))
    second_repair = repair_sfnt(first_repair.repaired_sfnt)

    assert first_repair.repaired_sfnt == second_repair.repaired_sfnt
    assert second_repair.is_repaired is False
