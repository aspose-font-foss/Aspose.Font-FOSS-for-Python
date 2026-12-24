"""Unreachable Glyph and Orphan Bloat Analyzer Core Engine (FONT-624)."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Union

from aspose_font._font_base import Font


def _detect_font_format(data: bytes) -> bool:
    """Detect if data is a valid font format via magic bytes."""
    if len(data) < 4:
        return False

    valid_magic = {
        b"\x00\x01\x00\x00",
        b"OTTO",
        b"true",
        b"typ1",
        b"wOff",
        b"wOF2",
    }

    magic = data[:4]
    if magic in valid_magic:
        return True

    if len(data) >= 82 and data[34:36] == b"\x50\x4c":
        return True

    if magic[:2] == b"%!":
        return True

    if len(data) >= 2 and magic[0] == 0x80 and magic[1] == 0x01:
        return True

    return False


def _parse_cmap_glyphs(font: Font) -> set[int]:
    """Extract all GIDs referenced by cmap (Unicode mapping)."""
    reachable: set[int] = set()

    if font.ttf_tables.cmap is None:
        return reachable

    for subtable in font.ttf_tables.cmap.subtables:
        for codepoint in subtable._mapping.keys():
            gid = subtable._mapping[codepoint]
            reachable.add(gid)

    return reachable


def _parse_gsub_glyphs(font: Font) -> set[int]:
    """Extract all GIDs referenced by GSUB table (ligatures, single substitutions)."""
    reachable: set[int] = set()

    if not hasattr(font.ttf_tables, "gsub") or font.ttf_tables.gsub is None:
        return reachable

    gsub: object = font.ttf_tables.gsub

    if not hasattr(gsub, "lookup_list") or gsub.lookup_list is None:
        return reachable

    for lookup in gsub.lookup_list:
        try:
            if hasattr(lookup, "coverage_offset"):
                coverage = _parse_coverage_table(gsub._raw, lookup.coverage_offset)
                reachable.update(coverage)

            if hasattr(lookup, "substitute_glyph_ids"):
                reachable.update(lookup.substitute_glyph_ids)

            if hasattr(lookup, "component_glyph_ids"):
                for comp in lookup.component_glyph_ids:
                    reachable.add(comp)

            if hasattr(lookup, "ligature_set_offsets"):
                if hasattr(lookup, "subtable_offset"):
                    for set_offset in lookup.ligature_set_offsets:
                        if set_offset == 0:
                            continue
                        abs_offset = lookup.subtable_offset + set_offset
                        if abs_offset >= len(gsub._raw):
                            continue
                        lig_set = _parse_ligature_set_safe(gsub._raw, abs_offset)
                        if lig_set is None:
                            continue
                        for lig_offset in lig_set.ligature_offsets:
                            if lig_offset == 0:
                                continue
                            abs_lig = abs_offset + 4 + lig_offset
                            if abs_lig >= len(gsub._raw):
                                continue
                            lig = _parse_ligature_safe(gsub._raw, abs_lig)
                            if lig is None:
                                continue
                            reachable.add(lig.ligature_glyph_id)
                            for comp in lig.component_glyph_ids:
                                reachable.add(comp)
        except Exception:
            continue

    return reachable


def _parse_gpos_glyphs(font: Font) -> set[int]:
    """Extract all GIDs referenced by GPOS table (mark attachment, positioning)."""
    reachable: set[int] = set()

    if not hasattr(font.ttf_tables, "gpos") or font.ttf_tables.gpos is None:
        return reachable

    gpos: object = font.ttf_tables.gpos

    if not hasattr(gpos, "lookup_list") or gpos.lookup_list is None:
        return reachable

    for lookup in gpos.lookup_list:
        try:
            if hasattr(lookup, "coverage_offset"):
                coverage = _parse_coverage_table(gpos._raw, lookup.coverage_offset)
                reachable.update(coverage)

            if hasattr(lookup, "class1_records"):
                for row in lookup.class1_records:
                    for record in row:
                        if hasattr(record, "left_glyph_id"):
                            reachable.add(int(record.left_glyph_id))
                        if hasattr(record, "right_glyph_id"):
                            reachable.add(int(record.right_glyph_id))

            if hasattr(lookup, "records"):
                for record in lookup.records:
                    if hasattr(record, "left_glyph_id"):
                        reachable.add(int(record.left_glyph_id))
                    if hasattr(record, "right_glyph_id"):
                        reachable.add(int(record.right_glyph_id))
        except Exception:
            continue

    return reachable


def _parse_glyf_composite_components(font: Font) -> set[int]:
    """Extract all component GIDs from composite glyphs in glyf table."""
    reachable: set[int] = set()

    if font.ttf_tables.glyf is None:
        return reachable

    if font.ttf_tables.loca is None:
        return reachable

    try:
        glyf_data = font.ttf_tables.glyf._data
        for gid in range(font.num_glyphs):
            try:
                offset = font.ttf_tables.loca.glyph_offset(gid)
                length = font.ttf_tables.loca.glyph_length(gid)

                if length < 10 or offset + length > len(glyf_data):
                    continue

                raw = glyf_data[offset : offset + length]
                contour_count = int.from_bytes(raw[0:2], "big")

                if contour_count >= 0:
                    continue

                pos = 10
                while pos + 4 <= len(raw):
                    flags = int.from_bytes(raw[pos : pos + 2], "big")
                    pos += 2
                    component_gid = int.from_bytes(raw[pos : pos + 2], "big")
                    pos += 2
                    reachable.add(component_gid)

                    if flags & 0x0001:
                        pos += 4
                    else:
                        pos += 2

                    if flags & 0x0008:
                        pos += 2
                    elif flags & 0x0040:
                        pos += 4
                    elif flags & 0x0080:
                        pos += 8

                    if not (flags & 0x0020):
                        break

            except Exception:
                continue

    except Exception:
        pass

    return reachable


def _parse_gvar_glyphs(font: Font) -> set[int]:
    """Extract all GIDs with variation data in gvar table."""
    reachable: set[int] = set()

    if not hasattr(font.ttf_tables, "gvar") or font.ttf_tables.gvar is None:
        return reachable

    try:
        gvar = font.ttf_tables.gvar
        if hasattr(gvar, "glyph_offsets") and gvar.glyph_offsets:
            for gid in range(len(gvar.glyph_offsets) - 1):
                if gvar.glyph_offsets[gid] != gvar.glyph_offsets[gid + 1]:
                    reachable.add(gid)
    except Exception:
        pass

    return reachable


def _parse_coverage_table(raw: bytes, offset: int) -> set[int]:
    """Parse coverage table and return set of GIDs."""
    reachable: set[int] = set()

    try:
        from aspose_font._io import BinaryReader

        if offset >= len(raw):
            return reachable

        reader = BinaryReader(raw)
        reader.seek(offset)
        fmt = reader.read_u16()

        if fmt == 1:
            count = reader.read_u16()
            for _ in range(count):
                reachable.add(reader.read_u16())
        elif fmt == 2:
            count = reader.read_u16()
            for _ in range(count):
                start = reader.read_u16()
                end = reader.read_u16()
                start_index = reader.read_u16()
                for i in range(end - start + 1):
                    reachable.add(start_index + i)
    except Exception:
        pass

    return reachable


def _parse_ligature_set_safe(raw: bytes, offset: int) -> object | None:
    """Parse ligature set from raw bytes with safety checks."""
    try:
        from aspose_font._io import BinaryReader

        if offset >= len(raw) or offset + 2 > len(raw):
            return None

        reader = BinaryReader(raw)
        reader.seek(offset)
        lig_count = reader.read_u16()

        if lig_count == 0:
            return None

        if offset + 2 + lig_count * 2 > len(raw):
            return None

        offsets = [reader.read_u16() for _ in range(lig_count)]

        return type("LigatureSet", (), {"ligature_count": lig_count, "ligature_offsets": offsets})()

    except Exception:
        return None


def _parse_ligature_safe(raw: bytes, offset: int) -> object | None:
    """Parse ligature from raw bytes with safety checks."""
    try:
        from aspose_font._io import BinaryReader

        if offset >= len(raw) or offset + 4 > len(raw):
            return None

        reader = BinaryReader(raw)
        reader.seek(offset)
        lig_gid = reader.read_u16()
        comp_count = reader.read_u16()

        if comp_count == 0:
            return None

        if offset + 4 + (comp_count - 1) * 2 > len(raw):
            return None

        comp_gids = [reader.read_u16() for _ in range(comp_count - 1)]

        return type("Ligature", (), {"ligature_glyph_id": lig_gid, "component_glyph_ids": comp_gids})()

    except Exception:
        return None


def _estimate_orphan_bloat(font: Font, unreachable_gids: list[int]) -> int:
    """Estimate orphan bloat in bytes based on Glyph overhead."""
    if not unreachable_gids:
        return 0

    num_glyphs = font.num_glyphs

    if num_glyphs <= 0:
        return 0

    loca = font.ttf_tables.loca
    hmtx = font.ttf_tables.hmtx

    glyf_total = 0
    loca_total = 0
    hmtx_total = 0

    if loca is not None and font.ttf_tables.glyf is not None:
        try:
            glyf_data = font.ttf_tables.glyf._data
            for gid in unreachable_gids:
                if gid < num_glyphs:
                    offset = loca.glyph_offset(gid)
                    length = loca.glyph_length(gid)
                    if length > 0 and offset + length <= len(glyf_data):
                        glyf_total += length
                    loca_total += 4
        except Exception:
            pass

    if hmtx is not None:
        try:
            for gid in unreachable_gids:
                if hasattr(hmtx, "metrics") and gid < len(hmtx.metrics):
                    hmtx_total += 4
        except Exception:
            pass

    return glyf_total + loca_total + hmtx_total


def analyze(font_path: Union[str, Path]) -> dict:
    """Analyze font for unreachable glyphs and orphan bloat.

    Args:
        font_path: Path to font file (TTF/OTF/WOFF/WOFF2/EOT supported)

    Returns:
        dict with keys:
            - unreachable_glyphs: list[int] - Sorted list of glyph IDs not reachable
            - orphan_bloat_bytes: int - Estimated bytes saved by removing unreachable glyphs
            - total_glyph_count: int - Total glyphs in font
            - reachable_glyph_count: int - Glyphs that are reachable
            - analysis_timestamp: str - ISO 8601 timestamp

    Raises:
        ValueError: If file is not a valid font or read fails
        FileNotFoundError: If path doesn't exist
    """
    if not isinstance(font_path, Path):
        font_path = Path(font_path)

    if not font_path.exists():
        raise FileNotFoundError(f"Font file not found: {font_path}")

    try:
        data = font_path.read_bytes()
    except OSError as e:
        raise ValueError(f"Cannot read font file: {e}")

    if len(data) < 4:
        raise ValueError("File too small to be a valid font")

    if not _detect_font_format(data):
        raise ValueError("File is not a valid font format")

    try:
        from aspose_font.loader import FontLoader

        font = FontLoader.load(str(font_path)).font
    except Exception as e:
        raise ValueError(f"Invalid font file: {e}")

    total_glyphs = font.num_glyphs

    reachable_glyphs: set[int] = set()

    reachable_glyphs.add(0)

    try:
        cmap_reachable = _parse_cmap_glyphs(font)
        reachable_glyphs.update(cmap_reachable)
    except Exception:
        pass

    try:
        gsub_reachable = _parse_gsub_glyphs(font)
        reachable_glyphs.update(gsub_reachable)
    except Exception:
        pass

    try:
        gpos_reachable = _parse_gpos_glyphs(font)
        reachable_glyphs.update(gpos_reachable)
    except Exception:
        pass

    try:
        glyf_composite_reachable = _parse_glyf_composite_components(font)
        reachable_glyphs.update(glyf_composite_reachable)
    except Exception:
        pass

    try:
        gvar_reachable = _parse_gvar_glyphs(font)
        reachable_glyphs.update(gvar_reachable)
    except Exception:
        pass

    all_glyphs = set(range(total_glyphs))
    reachable_glyphs = {gid for gid in reachable_glyphs if gid < total_glyphs}
    unreachable_glyphs = sorted(all_glyphs - reachable_glyphs)

    orphan_bloat = _estimate_orphan_bloat(font, unreachable_glyphs)

    return {
        "unreachable_glyphs": unreachable_glyphs,
        "orphan_bloat_bytes": orphan_bloat,
        "total_glyph_count": total_glyphs,
        "reachable_glyph_count": len(reachable_glyphs),
        "analysis_timestamp": datetime.now(timezone.utc).isoformat(),
    }
