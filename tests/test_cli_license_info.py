"""Tests for license-info CLI command (FONT-678)."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

CLI = [sys.executable, "-m", "aspose_font.cli"]


def test_license_info_command_exists() -> None:
    """Verify license-info command is registered in CLI."""
    result = subprocess.run(CLI + ["--help"], capture_output=True, text=True)
    assert result.returncode == 0
    assert "license-info" in result.stdout


def test_license_info_command_prints_rights() -> None:
    """Test that license-info prints embedding rights for a real font."""
    roboto = Path(__file__).resolve().parents[1] / "testdata" / "Roboto-VariableFont_wdth,wght.ttf"
    result = subprocess.run(CLI + ["license-info", str(roboto)], capture_output=True, text=True)
    assert result.returncode == 0
    out = result.stdout
    assert "OS/2 fsType inspection" in out
    assert "installable:" in out
    assert "restricted:" in out
    assert "preview_print:" in out
    assert "editable:" in out


def test_license_info_with_known_fstype() -> None:
    """Test license-info with a mock font where os2.fsType = 0b0101."""
    head_bytes = bytes(12) + (0x5F0F3CF5).to_bytes(4, "big") + bytes(54 - 16)
    maxp_bytes = (0x00010000).to_bytes(4, "big") + (1).to_bytes(2, "big") + bytes(26)
    panose = b"\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00"
    os2_bytes = (
        (0x0002).to_bytes(2, "big")     # 0-1: version
        + (500).to_bytes(2, "big")      # 2-3: xAvgCharWidth
        + (400).to_bytes(2, "big")      # 4-5: usWeightClass
        + (5).to_bytes(2, "big")        # 6-7: usWidthClass
        + (0x000A).to_bytes(2, "big")   # 8-9: fsType = 0b1010 (installable=True, preview_print=True, editable=False)
        + bytes(22)                     # 10-31: skip 11*i16
        + panose                        # 32-41: panose (10 bytes)
        + bytes(16)                     # 42-57: ulUnicodeRange1-4 (4*u32)
        + b"TEST"                       # 58-61: achVendID
        + (0).to_bytes(2, "big")        # 62-63: fsSelection
        + (0).to_bytes(2, "big")        # 64-65: skip
        + (0).to_bytes(2, "big")        # 66-67: skip
        + (0).to_bytes(2, "big")        # 68-69: sTypoAscender
        + (0).to_bytes(2, "big")        # 70-71: sTypoDescender
        + (0).to_bytes(2, "big")        # 72-73: sTypoLineGap
        + (750).to_bytes(2, "big")      # 74-75: usWinAscent
        + (250).to_bytes(2, "big")      # 76-77: usWinDescent
        + (0).to_bytes(4, "big")        # 78-81: ulCodepageRange1 (version>=2)
        + (0).to_bytes(4, "big")        # 82-85: ulCodepageRange2 (version>=2)
        + (0).to_bytes(2, "big")        # 86-87: xAvgCharWidth (version>=2)
    )
    loca_bytes = (0).to_bytes(4, "big") + (126).to_bytes(4, "big")
    glyf_bytes = bytes(100)

    num_tables = 5
    offset_table = (
        b"\x00\x01\x00\x00"
        + num_tables.to_bytes(2, "big")
        + (0).to_bytes(2, "big")
        + (0).to_bytes(2, "big")
        + (0).to_bytes(2, "big")
    )
    head_offset = 12 + num_tables * 16
    maxp_offset = head_offset + len(head_bytes)
    os2_offset = maxp_offset + len(maxp_bytes)
    loca_offset = os2_offset + len(os2_bytes)
    glyf_offset = loca_offset + len(loca_bytes)

    directory = (
        b"head" + (0).to_bytes(4, "big") + head_offset.to_bytes(4, "big") + len(head_bytes).to_bytes(4, "big")
        + b"maxp" + (0).to_bytes(4, "big") + maxp_offset.to_bytes(4, "big") + len(maxp_bytes).to_bytes(4, "big")
        + b"OS/2" + (0).to_bytes(4, "big") + os2_offset.to_bytes(4, "big") + len(os2_bytes).to_bytes(4, "big")
        + b"loca" + (0).to_bytes(4, "big") + loca_offset.to_bytes(4, "big") + len(loca_bytes).to_bytes(4, "big")
        + b"glyf" + (0).to_bytes(4, "big") + glyf_offset.to_bytes(4, "big") + len(glyf_bytes).to_bytes(4, "big")
    )

    minimal_ttf = offset_table + directory + head_bytes + maxp_bytes + os2_bytes + loca_bytes + glyf_bytes

    import tempfile
    with tempfile.NamedTemporaryFile(suffix=".ttf", delete=False) as f:
        f.write(minimal_ttf)
        font_path = f.name

    try:
        result = subprocess.run(CLI + ["license-info", font_path], capture_output=True, text=True)
        assert result.returncode == 0
        out = result.stdout
        assert "installable: True" in out
        assert "restricted: False" in out
        assert "preview_print: True" in out
        assert "editable: False" in out
    finally:
        Path(font_path).unlink(missing_ok=True)


def test_license_info_exits_nonzero_without_os2() -> None:
    """Test that fonts without OS/2 table exit with non-zero status."""
    head = bytes(12) + (0x5F0F3CF5).to_bytes(4, "big") + bytes(54 - 16)
    maxp = (0x00010000).to_bytes(4, "big") + (1).to_bytes(2, "big") + bytes(26)
    loca = (0).to_bytes(4, "big") + (126).to_bytes(4, "big")
    glyf = bytes(100)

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
    loca_offset = maxp_offset + len(maxp)
    glyf_offset = loca_offset + len(loca)

    directory = (
        b"head" + (0).to_bytes(4, "big") + head_offset.to_bytes(4, "big") + len(head).to_bytes(4, "big")
        + b"maxp" + (0).to_bytes(4, "big") + maxp_offset.to_bytes(4, "big") + len(maxp).to_bytes(4, "big")
        + b"loca" + (0).to_bytes(4, "big") + loca_offset.to_bytes(4, "big") + len(loca).to_bytes(4, "big")
        + b"glyf" + (0).to_bytes(4, "big") + glyf_offset.to_bytes(4, "big") + len(glyf).to_bytes(4, "big")
    )

    minimal_ttf = offset_table + directory + head + maxp + loca + glyf

    import tempfile
    with tempfile.NamedTemporaryFile(suffix=".ttf", delete=False) as f:
        f.write(minimal_ttf)
        font_path = f.name

    try:
        result = subprocess.run(CLI + ["license-info", font_path], capture_output=True, text=True)
        assert result.returncode != 0
        combined_output = result.stdout + result.stderr
        assert "OS/2 table" in combined_output
    finally:
        Path(font_path).unlink(missing_ok=True)
