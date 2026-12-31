"""CFF and CFF2 CharString Count and FDSelect Auditor.

This module provides functions to audit CFF/CFF2 font data for:
- CharString count validation
- FDSelect table mapping integrity (for CID-keyed fonts)
"""

from __future__ import annotations

from aspose_font.cff.dict_ import TopDict
from aspose_font.cff.font import CffFont
from aspose_font.cff2.font import Cff2Font


def audit_cff_charstrings(font) -> int:
    """Return the total number of CharString objects in the font's CFF table.

    Args:
        font: A Font instance (CffFont, Cff2Font, or TtfFont with embedded CFF).

    Returns:
        The number of CharString objects, or 0 if CFF tables are not available.
    """
    if isinstance(font, CffFont):
        return len(font.charstrings)
    if isinstance(font, Cff2Font):
        return len(font.charstrings)
    if hasattr(font, "cff_font") and font.cff_font is not None:
        return len(font.cff_font.charstrings)
    return 0


def audit_fdselect(font) -> bool:
    """Verify FDSelect table maps every glyph ID to a valid Font Dictionary index.

    Args:
        font: A Font instance.

    Returns:
        True if font is not CID-keyed (no FDSelect needed) or if FDSelect is valid.
        False if FDSelect data is corrupted, present but missing for CID font, or
        any FD index is out of range.
    """
    if isinstance(font, CffFont):
        return _audit_cff_fdselect(font)
    if isinstance(font, Cff2Font):
        return _audit_cff2_fdselect(font)
    if hasattr(font, "cff_font") and font.cff_font is not None:
        return _audit_cff_fdselect(font.cff_font)
    return True


def cff_audit(font) -> dict[str, int | bool]:
    """Return combined audit result for CharString count and FDSelect.

    Args:
        font: A Font instance.

    Returns:
        A dict with keys:
        - "charstring_count": int (number of CharStrings)
        - "fdselect_valid": bool (FDSelect mapping integrity)
    """
    return {
        "charstring_count": audit_cff_charstrings(font),
        "fdselect_valid": audit_fdselect(font),
    }


def _audit_cff_fdselect(font: CffFont) -> bool:
    """Audit FDSelect for a CFF font.

    Returns True if:
    - Font is not CID-keyed (no FDSelect)
    - Font is CID-keyed and FDSelect is valid

    Returns False if:
    - Font is CID-keyed but has no FDSelect (corrupted)
    - FDSelect parsing fails
    - Any FD index is out of range
    """
    top_dict = font.top_dict
    if not _has_cid_keyed_charset(font):
        return True

    fd_array_count = _get_fd_array_count(top_dict)
    if fd_array_count <= 0:
        return True

    num_glyphs = len(font.charstrings)

    raw_data = font._data
    fdselect_offset = top_dict.charstrings_offset + 4

    if fdselect_offset <= 0 or fdselect_offset >= len(raw_data):
        return False

    try:
        fd_indices = _parse_fdselect(raw_data, fdselect_offset, num_glyphs)
    except Exception:
        return False

    if fd_indices is None:
        return False

    if len(fd_indices) != num_glyphs:
        return False

    for fd_index in fd_indices:
        if fd_index < 0 or fd_index >= fd_array_count:
            return False

    return True


def _audit_cff2_fdselect(font: Cff2Font) -> bool:
    """Audit FDSelect for a CFF2 font.

    CFF2 fonts do not use FDSelect (not CID-keyed), so always return True.
    """
    return True


def _has_cid_keyed_charset(font: CffFont) -> bool:
    """Check if font uses CID-keyed charset (fdselectPresent flag).

    CID-keyed fonts have the ROS (Registry-Ordering-Supplement) operator
    in the TopDict.

    Args:
        font: A CffFont instance.

    Returns:
        True if font is CID-keyed (has ROS operator).
    """
    top_dict = font.top_dict
    raw_dict = getattr(top_dict, "_raw", None)
    if raw_dict is None:
        return False
    return raw_dict.get(_ROS_OPERATOR, None) is not None


def _parse_fdselect(data: bytes, offset: int, num_glyphs: int) -> list[int] | None:
    """Parse FDSelect table and return list of FD indices.

    Args:
        data: Raw CFF data bytes.
        offset: Byte offset to FDSelect data.
        num_glyphs: Number of glyphs in the font.

    Returns:
        List of FD indices (one per glyph), or None if parsing fails.
        Returns None if data is insufficient.
    """
    if offset < 0 or offset >= len(data):
        return None
    if num_glyphs <= 0:
        return []

    try:
        from aspose_font._io import BinaryReader

        r = BinaryReader(data)
        r.seek(offset)

        fmt = r.read_u8()
        if fmt == 0:
            if r.remaining() < num_glyphs:
                return None
            return list(r.read_bytes(num_glyphs))
        elif fmt == 1:
            if r.remaining() < num_glyphs * 2:
                return None
            return [r.read_u16() for _ in range(num_glyphs)]
        elif fmt == 2:
            n_ranges = r.read_u16()
            if n_ranges == 0:
                return None

            fd_indices: list[int] = []
            current_gid = 0
            for _ in range(n_ranges):
                first = r.read_u16()
                last = r.read_u16()
                fd_index = r.read_u8()
                for gid in range(first, last + 1):
                    if gid >= num_glyphs:
                        break
                    fd_indices.append(fd_index)
                    current_gid = gid + 1

            if current_gid < num_glyphs:
                return None
            return fd_indices
        else:
            return None
    except Exception:
        return None


def _get_fd_array_count(top_dict: TopDict) -> int:
    """Get FDArray count from TopDict.

    For CID-keyed fonts, FDArray count is stored as the third element
    in the ROS operator value (Registry, Ordering,Supplement/CIDCount).

    Args:
        top_dict: A TopDict instance.

    Returns:
        FDArray count, or 0 if not CID-keyed.
    """
    raw_dict = getattr(top_dict, "_raw", None)
    if raw_dict is None:
        return 0

    ro_values = raw_dict.get(_ROS_OPERATOR, None)
    if ro_values is None or len(ro_values) < 3:
        return 0

    cid_count = int(ro_values[2])
    return cid_count


_ROS_OPERATOR = (12, 3)
