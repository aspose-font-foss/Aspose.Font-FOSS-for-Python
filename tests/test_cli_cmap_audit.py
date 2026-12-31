"""Tests for cmap-audit CLI command (FONT-693)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from aspose_font import FontLoader
from aspose_font._io import BinaryWriter
from aspose_font.ttf.tables.cmap import CmapSubtable, CmapTable

ROBOTO = str(Path(__file__).resolve().parents[1] / "testdata" / "Roboto-VariableFont_wdth,wght.ttf")
CLI = [sys.executable, "-m", "aspose_font.cli"]


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        CLI + list(args),
        capture_output=True,
        text=True,
    )


def test_cmap_audit_clean_font_exit_zero(tmp_path: Path) -> None:
    """Verify cmap-audit exits 0 and reports 0 issues for clean font (synthetic)."""
    clean_font = _create_clean_font(tmp_path)
    result = run("cmap-audit", str(clean_font))
    assert result.returncode == 0
    assert "No issues found" in result.stdout


def test_cmap_audit_detects_issues_exits_nonzero(tmp_path: Path) -> None:
    """Verify cmap-audit exits 1 and reports issues for synthetic font."""
    synthetic_font = _create_synthetic_duplicate_font(tmp_path)
    result = run("cmap-audit", str(synthetic_font))
    assert result.returncode == 1
    assert "Issues Found:" in result.stdout


def test_cmap_audit_json_output_format(tmp_path: Path) -> None:
    """Verify JSON output contains required fields."""
    clean_font = _create_clean_font(tmp_path)
    json_path = tmp_path / "cmap_audit.json"
    result = run("cmap-audit", str(clean_font), "--json-output", str(json_path))
    assert result.returncode == 0
    assert json_path.exists()
    with open(json_path, encoding="utf-8") as f:
        data = json.load(f)
    assert isinstance(data, dict)
    assert "font" in data
    assert "issues" in data
    assert "summary" in data
    assert "total_issues" in data["summary"]


def test_cmap_audit_json_flag_stdout(tmp_path: Path) -> None:
    """Verify --json flag prints JSON to stdout."""
    synthetic_font = _create_synthetic_duplicate_font(tmp_path)
    result = run("cmap-audit", str(synthetic_font), "--json")
    assert result.returncode == 1
    data = json.loads(result.stdout)
    assert isinstance(data, dict)
    assert "issues" in data
    assert data["summary"]["total_issues"] >= 1


def _create_clean_font(tmp_path: Path) -> Path:
    """Create synthetic font with no issues (single subtable, sorted codepoints)."""
    font = FontLoader.open(ROBOTO)

    subtables: list[CmapSubtable] = [
        CmapSubtable(platform_id=3, encoding_id=1, format=4, _mapping={0x0041: 1, 0x0042: 2, 0x0043: 3}),
    ]

    raw_bytes = _build_cmap_raw(subtables)
    cmap_table = CmapTable(subtables=subtables, _raw=raw_bytes)
    font.ttf_tables.cmap = cmap_table

    output_path = tmp_path / "clean-font.ttf"
    font_bytes = font.to_bytes()
    output_path.write_bytes(font_bytes)

    return output_path


def _create_synthetic_duplicate_font(tmp_path: Path) -> Path:
    """Create synthetic font with duplicate codepoints across subtables."""
    font = FontLoader.open(ROBOTO)

    subtables: list[CmapSubtable] = [
        CmapSubtable(platform_id=3, encoding_id=1, format=4, _mapping={0x0041: 1, 0x0042: 2}),
        CmapSubtable(platform_id=3, encoding_id=10, format=4, _mapping={0x0041: 3, 0x0043: 4}),
    ]

    raw_bytes = _build_cmap_raw(subtables)
    cmap_table = CmapTable(subtables=subtables, _raw=raw_bytes)
    font.ttf_tables.cmap = cmap_table

    output_path = tmp_path / "synthetic-dup.ttf"
    font_bytes = font.to_bytes()
    output_path.write_bytes(font_bytes)

    return output_path


def _build_cmap_raw(subtables: list[CmapSubtable]) -> bytes:
    """Build raw cmap table bytes from subtables."""
    w = BinaryWriter()
    w.write_u16(0)
    w.write_u16(len(subtables))

    offset = 4 + len(subtables) * 8
    for subtable in subtables:
        w.write_u16(subtable.platform_id)
        w.write_u16(subtable.encoding_id)
        w.write_u32(offset)
        offset += 4

    for subtable in subtables:
        w.write_u16(subtable.format)
        mapping = subtable._mapping
        pairs = sorted((cp, gid & 0xFFFF) for cp, gid in mapping.items() if 0 <= cp <= 0xFFFF)
        cps = [cp for cp, _ in pairs]
        gids = [gid for _, gid in pairs]
        seg_count = len(cps) + 1
        seg_count_x2 = seg_count * 2
        max_power = 1 << (seg_count.bit_length() - 1)
        search_range = max_power * 2
        entry_selector = 0
        while (1 << entry_selector) < max_power:
            entry_selector += 1
        range_shift = seg_count_x2 - search_range

        w.write_u16(16 + seg_count * 8 + len(gids) * 2)
        w.write_u16(0)
        w.write_u16(seg_count_x2)
        w.write_u16(search_range)
        w.write_u16(entry_selector)
        w.write_u16(range_shift)

        for cp in cps:
            w.write_u16(cp)
        w.write_u16(0xFFFF)
        w.write_u16(0)

        for cp in cps:
            w.write_u16(cp)
        w.write_u16(0xFFFF)

        for _ in cps:
            w.write_i16(0)
        w.write_i16(1)

        ro = 2 * seg_count
        for _ in cps:
            w.write_u16(ro)
        w.write_u16(0)

        for gid in gids:
            w.write_u16(gid)

    return w.to_bytes()
