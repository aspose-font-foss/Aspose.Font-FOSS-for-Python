"""Tests for CLI post-info and post-strip subcommands (FONT-604)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from aspose_font._io import BinaryWriter
from aspose_font.ttf.tables.post import _STANDARD_NAMES

ROBOTO = str(Path(__file__).resolve().parents[1] / "testdata" / "Roboto-VariableFont_wdth,wght.ttf")
CLI = [sys.executable, "-m", "aspose_font.cli"]


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        CLI + list(args),
        capture_output=True,
        text=True,
    )


def _make_post_v2_bytes(glyph_names: list[str]) -> bytes:
    """Create a version 2.0 post table with given glyph names."""
    bw = BinaryWriter()
    bw.write_u32(0x00020000)
    bw.write_i32(0)
    bw.write_i16(-100)
    bw.write_i16(50)
    bw.write_u32(0)
    bw.write_bytes(b"\x00" * 16)

    names = glyph_names
    bw.write_u16(len(names))

    name_index_map: dict[str, int] = {}
    custom_names: list[str] = []

    for name in names:
        if name not in name_index_map:
            if name in _STANDARD_NAMES:
                idx = _STANDARD_NAMES.index(name)
                name_index_map[name] = idx
            else:
                idx = 258 + len(custom_names)
                name_index_map[name] = idx
                custom_names.append(name)

    for name in names:
        bw.write_u16(name_index_map[name])

    for name in custom_names:
        name_bytes = name.encode("latin-1", errors="replace")
        bw.write_u8(len(name_bytes))
        bw.write_bytes(name_bytes)

    return bw.to_bytes()


def _make_minimal_ttf_with_post_v2(glyph_names: list[str]) -> bytes:
    """Create minimal TTF with post v2.0 table."""
    head = bytes(12) + (0x5F0F3CF5).to_bytes(4, "big") + bytes(54 - 16)
    maxp = (0x00010000).to_bytes(4, "big") + (1).to_bytes(2, "big") + bytes(26)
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
    post_offset = maxp_offset + len(maxp)

    directory = (
        b"head"
        + (0).to_bytes(4, "big")
        + head_offset.to_bytes(4, "big")
        + len(head).to_bytes(4, "big")
        + b"maxp"
        + (0).to_bytes(4, "big")
        + maxp_offset.to_bytes(4, "big")
        + len(maxp).to_bytes(4, "big")
        + b"post"
        + (0).to_bytes(4, "big")
        + post_offset.to_bytes(4, "big")
        + len(_make_post_v2_bytes(glyph_names)).to_bytes(4, "big")
    )
    post_table = _make_post_v2_bytes(glyph_names)

    minimal_ttf = offset_table + directory + head + maxp + post_table
    return minimal_ttf


def _make_minimal_ttf_with_post_v3() -> bytes:
    """Create minimal TTF with post v3.0 table."""
    head = bytes(12) + (0x5F0F3CF5).to_bytes(4, "big") + bytes(54 - 16)
    maxp = (0x00010000).to_bytes(4, "big") + (1).to_bytes(2, "big") + bytes(26)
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
    post_offset = maxp_offset + len(maxp)

    post_v3 = (
        (0x00030000).to_bytes(4, "big")
        + (0).to_bytes(4, "big")
        + (-100).to_bytes(2, "big", signed=True)
        + (50).to_bytes(2, "big", signed=True)
        + (0).to_bytes(4, "big")
        + b"\x00" * 16
    )

    directory = (
        b"head"
        + (0).to_bytes(4, "big")
        + head_offset.to_bytes(4, "big")
        + len(head).to_bytes(4, "big")
        + b"maxp"
        + (0).to_bytes(4, "big")
        + maxp_offset.to_bytes(4, "big")
        + len(maxp).to_bytes(4, "big")
        + b"post"
        + (0).to_bytes(4, "big")
        + post_offset.to_bytes(4, "big")
        + len(post_v3).to_bytes(4, "big")
    )
    minimal_ttf = offset_table + directory + head + maxp + post_v3
    return minimal_ttf


def test_post_info_command_prints_metrics() -> None:
    """Test that post-info prints post table metrics."""
    result = run("post-info", ROBOTO)
    assert result.returncode == 0
    out = result.stdout
    assert "post table inspection" in out
    assert "version:" in out
    assert "italic_angle:" in out
    assert "underline_position:" in out
    assert "underline_thickness:" in out
    assert "is_fixed_pitch:" in out
    assert "glyph names:" in out


def test_post_info_json_output(tmp_path: Path) -> None:
    """Test that --json-output flag creates valid JSON report."""
    json_path = tmp_path / "post.json"
    result = run("post-info", ROBOTO, "--json-output", str(json_path))
    assert result.returncode == 0
    assert json_path.exists()
    with open(json_path, encoding="utf-8") as f:
        data = json.load(f)
    assert "version" in data
    assert "version_formatted" in data
    assert "italic_angle" in data
    assert "underline_position" in data
    assert "underline_thickness" in data
    assert "is_fixed_pitch" in data
    assert "glyph_names_count" in data
    assert "glyph_names_are_present" in data


def test_post_info_handles_missing_post_table(tmp_path: Path) -> None:
    """Test that fonts without post table print notice and exit 0."""
    maxp = (0x00010000).to_bytes(4, "big") + (1).to_bytes(2, "big") + bytes(26)
    num_tables = 2
    offset_table = (
        b"\x00\x01\x00\x00"
        + num_tables.to_bytes(2, "big")
        + (0).to_bytes(2, "big")
        + (0).to_bytes(2, "big")
        + (0).to_bytes(2, "big")
    )
    head_offset = 12 + num_tables * 16
    maxp_offset = head_offset + len(maxp)
    head = bytes(12) + (0x5F0F3CF5).to_bytes(4, "big") + bytes(54 - 16)
    directory = (
        b"head"
        + (0).to_bytes(4, "big")
        + head_offset.to_bytes(4, "big")
        + len(head).to_bytes(4, "big")
        + b"maxp"
        + (0).to_bytes(4, "big")
        + maxp_offset.to_bytes(4, "big")
        + len(maxp).to_bytes(4, "big")
    )
    minimal_ttf = offset_table + directory + head + maxp
    font_path = tmp_path / "no-post.ttf"
    font_path.write_bytes(minimal_ttf)

    result = run("post-info", str(font_path))
    assert result.returncode == 0
    assert "post table:" in result.stdout
    assert "Not present" in result.stdout


def test_post_info_handles_version_30_font(tmp_path: Path) -> None:
    """Test that post v3.0 fonts report no glyph names."""
    minimal_ttf = _make_minimal_ttf_with_post_v3()
    font_path = tmp_path / "post-v3.ttf"
    font_path.write_bytes(minimal_ttf)

    result = run("post-info", str(font_path))
    assert result.returncode == 0
    assert "version: 3.0" in result.stdout
    assert "glyph names: none" in result.stdout


def test_post_info_json_output_contains_expected_structure(tmp_path: Path) -> None:
    """Test that JSON output has all expected fields."""
    json_path = tmp_path / "post.json"
    result = run("post-info", ROBOTO, "--json-output", str(json_path))
    assert result.returncode == 0
    with open(json_path, encoding="utf-8") as f:
        data = json.load(f)
    assert data["version_formatted"] in ("2.0", "3.0")


def test_post_strip_downgrades_to_v30(tmp_path: Path) -> None:
    """Test that post-strip downgrades post v2.0 to v3.0."""
    minimal_ttf = _make_minimal_ttf_with_post_v2(["glyph0", "glyph1", "CustomGlyph"])
    input_path = tmp_path / "input.ttf"
    input_path.write_bytes(minimal_ttf)
    output_path = tmp_path / "output.ttf"

    result = run("post-strip", str(input_path), str(output_path))
    assert result.returncode == 0
    assert output_path.exists()

    with open(output_path, "rb") as f:
        data = f.read()
    assert b"post" in data

    # Parse SFNT directory to find post table offset
    num_tables = int.from_bytes(data[4:6], "big")
    post_offset = None
    for i in range(num_tables):
        dir_offset = 12 + i * 16
        tag = data[dir_offset : dir_offset + 4]
        if tag == b"post":
            post_offset = int.from_bytes(data[dir_offset + 8 : dir_offset + 12], "big")
            post_length = int.from_bytes(data[dir_offset + 12 : dir_offset + 16], "big")
            break

    assert post_offset is not None
    post_data = data[post_offset : post_offset + post_length]
    version = int.from_bytes(post_data[:4], "big")
    assert version == 0x00030000


def test_post_strip_output_file_created(tmp_path: Path) -> None:
    """Test that post-strip creates output file."""
    minimal_ttf = _make_minimal_ttf_with_post_v2(["glyph0", "glyph1"])
    input_path = tmp_path / "input.ttf"
    input_path.write_bytes(minimal_ttf)
    output_path = tmp_path / "output.ttf"

    result = run("post-strip", str(input_path), str(output_path))
    assert result.returncode == 0
    assert output_path.exists()


def test_post_strip_json_output(tmp_path: Path) -> None:
    """Test that post-strip --json-output creates valid JSON report."""
    minimal_ttf = _make_minimal_ttf_with_post_v2(["glyph0", "glyph1"])
    input_path = tmp_path / "input.ttf"
    input_path.write_bytes(minimal_ttf)
    output_path = tmp_path / "output.ttf"
    json_path = tmp_path / "report.json"

    result = run("post-strip", str(input_path), str(output_path), "--json-output", str(json_path))
    assert result.returncode == 0
    assert json_path.exists()
    with open(json_path, encoding="utf-8") as f:
        data = json.load(f)
    assert "action" in data
    assert "original_version" in data
    assert "new_version" in data
    assert "bytes_saved" in data
    assert "glyph_names_removed" in data
    assert data["new_version"] == 0x00030000


def test_post_strip_handles_already_v30(tmp_path: Path) -> None:
    """Test that post-strip handles already v3.0 fonts gracefully."""
    minimal_ttf = _make_minimal_ttf_with_post_v3()
    input_path = tmp_path / "input.ttf"
    input_path.write_bytes(minimal_ttf)
    output_path = tmp_path / "output.ttf"

    result = run("post-strip", str(input_path), str(output_path))
    assert result.returncode == 0
    assert "already version 3.0" in result.stdout or "No changes applied" in result.stdout
    assert "bytes saved: 0" in result.stdout


def test_post_strip_creates_parent_directories(tmp_path: Path) -> None:
    """Test that post-strip creates parent directories if needed."""
    minimal_ttf = _make_minimal_ttf_with_post_v2(["glyph0", "glyph1"])
    input_path = tmp_path / "input.ttf"
    input_path.write_bytes(minimal_ttf)
    output_path = tmp_path / "nested" / "dir" / "output.ttf"

    result = run("post-strip", str(input_path), str(output_path))
    assert result.returncode == 0
    assert output_path.exists()


def test_post_strip_bytes_saved_reported_correctly(tmp_path: Path) -> None:
    """Test that bytes_saved is positive for v2.0 to v3.0 downgrade."""
    minimal_ttf = _make_minimal_ttf_with_post_v2(["glyph0", "glyph1", "Custom1", "Custom2"])
    input_path = tmp_path / "input.ttf"
    input_path.write_bytes(minimal_ttf)
    output_path = tmp_path / "output.ttf"
    json_path = tmp_path / "report.json"

    result = run("post-strip", str(input_path), str(output_path), "--json-output", str(json_path))
    assert result.returncode == 0
    with open(json_path, encoding="utf-8") as f:
        data = json.load(f)
    assert data["bytes_saved"] > 0
    assert data["glyph_names_removed"] == 4
