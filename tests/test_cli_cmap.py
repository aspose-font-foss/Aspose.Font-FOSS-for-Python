"""Tests for cmap-info and cmap-remap CLI commands (FONT-591)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from aspose_font import FontLoader
from aspose_font.cmap_editor import CmapEditor

ROBOTO = str(Path(__file__).resolve().parents[1] / "testdata" / "Roboto-VariableFont_wdth,wght.ttf")
CLI = [sys.executable, "-m", "aspose_font.cli"]


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        CLI + list(args),
        capture_output=True,
        text=True,
    )


def test_cmap_info_command_prints_human_readable() -> None:
    """Verify cmap-info prints human-readable output for valid font."""
    result = run("cmap-info", ROBOTO)
    assert result.returncode == 0
    out = result.stdout
    assert "cmap subtable inspection" in out
    assert "Subtable [" in out
    assert "platform_id:" in out
    assert "encoding_id:" in out
    assert "format:" in out
    assert "glyph_count:" in out


def test_cmap_info_output_contains_required_fields(tmp_path: Path) -> None:
    """Verify cmap-info output contains platform_id, encoding_id, format, glyph_count."""
    json_path = tmp_path / "cmap.json"
    result = run("cmap-info", ROBOTO, "--json-output", str(json_path))
    assert result.returncode == 0
    assert json_path.exists()
    with open(json_path, encoding="utf-8") as f:
        data = json.load(f)
    assert isinstance(data, list)
    assert len(data) > 0
    for entry in data:
        assert "platform_id" in entry
        assert "encoding_id" in entry
        assert "format" in entry
        assert "glyph_count" in entry
        assert isinstance(entry["platform_id"], int)
        assert isinstance(entry["encoding_id"], int)
        assert isinstance(entry["format"], int)
        assert isinstance(entry["glyph_count"], int)


def test_cmap_info_handles_font_without_cmap_exits_nonzero(tmp_path: Path) -> None:
    """Verify cmap-info exits non-zero with 'cmap' error for font without cmap table."""
    head = bytes(12) + (0x5F0F3CF5).to_bytes(4, "big") + bytes(54 - 16)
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
    maxp_offset = head_offset + len(head)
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
    font_path = tmp_path / "no-cmap.ttf"
    font_path.write_bytes(minimal_ttf)

    result = run("cmap-info", str(font_path))
    assert result.returncode != 0
    combined = result.stdout + result.stderr
    assert "cmap" in combined.lower()


def test_cmap_remap_adds_new_mapping(tmp_path: Path) -> None:
    """Add mapping, verify via CmapEditor.inspect."""
    import tempfile

    with tempfile.NamedTemporaryFile(suffix=".ttf", dir=tmp_path, delete=False) as tmp:
        tmp_path_out = tmp.name
        tmp_path_out = tmp_path / "remapped.ttf"

    import shutil
    shutil.copy(ROBOTO, tmp_path_out)

    result = run("cmap-remap", str(tmp_path_out), "--map", "0xE001=5", "--output", str(tmp_path_out))
    assert result.returncode == 0

    font = FontLoader.open(tmp_path_out)
    gid = font.encoding.unicode_to_gid(0xE001)
    assert gid is not None
    assert int(gid) == 5


def test_cmap_remap_updates_existing_mapping(tmp_path: Path) -> None:
    """Modify existing codepoint to GID mapping."""
    import os
    import tempfile

    with tempfile.NamedTemporaryFile(suffix=".ttf", dir=tmp_path, delete=False) as tmp:
        tmp_path_out = tmp.name
    os.unlink(tmp_path_out)
    tmp_path_out = tmp_path / "remapped2.ttf"

    import shutil
    shutil.copy(ROBOTO, tmp_path_out)

    font_before = FontLoader.open(tmp_path_out)
    cmap_before = CmapEditor.inspect(font_before)
    first_codepoint = cmap_before[0].codepoints[0] if cmap_before[0].codepoints else 0xE001
    original_gid = int(font_before.encoding.unicode_to_gid(first_codepoint))

    new_gid = original_gid + 1 if original_gid + 1 < font_before.num_glyphs else original_gid

    result = run("cmap-remap", str(tmp_path_out), "--map", f"0x{first_codepoint:X}={new_gid}", "--output", str(tmp_path_out))
    assert result.returncode == 0

    font_after = FontLoader.open(tmp_path_out)
    new_gid_value = font_after.encoding.unicode_to_gid(first_codepoint)
    assert new_gid_value is not None
    assert int(new_gid_value) == new_gid


def test_cmap_remap_multiple_mappings(tmp_path: Path) -> None:
    """Test batch update with comma-separated mappings."""
    import os
    import tempfile

    with tempfile.NamedTemporaryFile(suffix=".ttf", dir=tmp_path, delete=False) as tmp:
        tmp_path_out = tmp.name
    os.unlink(tmp_path_out)
    tmp_path_out = tmp_path / "remapped3.ttf"

    import shutil
    shutil.copy(ROBOTO, tmp_path_out)

    mappings = {
        0xE001: 5,
        0xE002: 10,
        0xE003: 15,
    }

    map_str = ",".join(f"0x{codepoint:X}={gid}" for codepoint, gid in mappings.items())

    result = run("cmap-remap", str(tmp_path_out), "--map", map_str, "--output", str(tmp_path_out))
    assert result.returncode == 0

    font = FontLoader.open(tmp_path_out)
    for codepoint, target_gid in mappings.items():
        gid = font.encoding.unicode_to_gid(codepoint)
        assert gid is not None
        assert int(gid) == target_gid


def test_cmap_remap_handles_font_without_cmap_exits_nonzero(tmp_path: Path) -> None:
    """Verify cmap-remap exits non-zero with 'cmap' error for font without cmap table."""
    head = bytes(12) + (0x5F0F3CF5).to_bytes(4, "big") + bytes(54 - 16)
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
    maxp_offset = head_offset + len(head)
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
    font_path = tmp_path / "no-cmap.ttf"
    font_path.write_bytes(minimal_ttf)
    output_path = tmp_path / "output.ttf"

    result = run("cmap-remap", str(font_path), "--map", "0xE001=5", "--output", str(output_path))
    assert result.returncode != 0
    combined = result.stdout + result.stderr
    assert "cmap" in combined.lower()


def test_cmap_remap_invalid_mapping_exits_nonzero() -> None:
    """Verify invalid mapping format produces error."""
    result = run("cmap-remap", ROBOTO, "--map", "invalid", "--output", "output.ttf")
    assert result.returncode != 0
