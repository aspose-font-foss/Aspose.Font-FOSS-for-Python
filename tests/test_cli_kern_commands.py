"""Tests for kern-export and kern-parity CLI commands (FONT-638)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROBOTO = str(Path(__file__).resolve().parents[1] / "testdata" / "Roboto-VariableFont_wdth,wght.ttf")
CLI = [sys.executable, "-m", "aspose_font.cli"]


def _create_font_with_kern_table(tmp_path: Path) -> Path:
    """Create a minimal TTF font with a kern table for testing."""
    # Build a minimal TrueType offset table with head and maxp (required) and a kern table.
    head = bytes(12) + (0x5F0F3CF5).to_bytes(4, "big") + bytes(54 - 16)
    maxp = (0x00010000).to_bytes(4, "big") + (1).to_bytes(2, "big") + bytes(26)
    # Prepare dummy tables for head and maxp.
    num_tables = 3
    offset_table = (
        b"\x00\x01\x00\x00"
        + num_tables.to_bytes(2, "big")
        + (0).to_bytes(2, "big")
        + (0).to_bytes(2, "big")
        + (0).to_bytes(2, "big")
    )
    head_offset = 12 + num_tables * 16
    maxp_offset = head_offset + len(head)
    kern_offset = maxp_offset + len(maxp)
    directory = (
        b"head"
        + (0).to_bytes(4, "big")
        + head_offset.to_bytes(4, "big")
        + len(head).to_bytes(4, "big")
        + b"maxp"
        + (0).to_bytes(4, "big")
        + maxp_offset.to_bytes(4, "big")
        + len(maxp).to_bytes(4, "big")
        + b"kern"
        + (0).to_bytes(4, "big")
        + kern_offset.to_bytes(4, "big")
        + (0).to_bytes(4, "big")
    )
    # Simple kern table: version=0 (OpenType), nSubtables=1
    kern_header = (0).to_bytes(2, "big") + (1).to_bytes(2, "big")
    # Subtable header: version=0, length=12, coverage=0, nPairs=1, searchRange=0, entrySelector=0, rangeShift=0
    sub_header = (
        (0).to_bytes(2, "big")
        + (12).to_bytes(2, "big")
        + (0).to_bytes(2, "big")
        + (1).to_bytes(2, "big")
        + (0).to_bytes(2, "big")
        + (0).to_bytes(2, "big")
        + (0).to_bytes(2, "big")
    )
    # One pair: left=1, right=2, value=-30
    pair = (1).to_bytes(2, "big") + (2).to_bytes(2, "big") + (-30 & 0xFFFF).to_bytes(2, "big")
    kern_data = kern_header + sub_header + pair
    # Update directory length for kern
    directory = directory[:-4] + len(kern_data).to_bytes(4, "big")
    minimal_ttf = offset_table + directory + head + maxp + kern_data
    font_path = tmp_path / "with-kern.ttf"
    font_path.write_bytes(minimal_ttf)
    return font_path


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        CLI + list(args),
        capture_output=True,
        text=True,
    )


def test_kern_export_csv(tmp_path: Path) -> None:
    font_path = _create_font_with_kern_table(tmp_path)
    result = run("kern-export", str(font_path))
    assert result.returncode == 0
    # Expect at least one CSV line "1,2,-30"
    assert "1,2,-30" in result.stdout


def test_kern_export_json(tmp_path: Path) -> None:
    font_path = _create_font_with_kern_table(tmp_path)
    json_path = tmp_path / "kern.json"
    result = run("kern-export", str(font_path), "--json-output", str(json_path))
    assert result.returncode == 0
    assert json_path.exists()
    data = json.loads(json_path.read_text())
    assert data["total_pairs"] == 1
    assert data["pairs"][0]["left"] == 1


def test_kern_parity_output() -> None:
    # Use Roboto which may have both kern and GPOS tables; the test only checks command runs.
    result = run("kern-parity", ROBOTO)
    assert result.returncode == 0
    assert "kern pairs" in result.stdout.lower()
    assert "gpos pairs" in result.stdout.lower()


def test_kern_parity_json(tmp_path: Path) -> None:
    json_path = tmp_path / "parity.json"
    result = run("kern-parity", ROBOTO, "--json-output", str(json_path))
    assert result.returncode == 0
    assert json_path.exists()
    data = json.loads(json_path.read_text())
    for key in ["kern_pair_count", "gpos_pair_count", "matching_count", "mismatched_count"]:
        assert key in data
