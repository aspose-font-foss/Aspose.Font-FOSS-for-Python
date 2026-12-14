"""Pure-Python kerning pair parity analyzer (FONT-637)."""

from __future__ import annotations

from aspose_font import Font
from aspose_font.ttf.font import TtfFont
from aspose_font.ttf.tables.gpos import GposTable
from aspose_font.ttf.tables.kern import KernTable


def _extract_pair_set_from_kern(kern: KernTable | None) -> set[tuple[int, int]]:
    """Extract set of (left_gid, right_gid) tuples from KernTable.

    Args:
        kern: KernTable instance or None

    Returns:
        Set of (int, int) tuples representing kerning pairs
    """
    if kern is None:
        return set()
    return {(int(p.left), int(p.right)) for p in kern.get_all_pairs()}


def _extract_pair_set_from_gpos(gpos: GposTable | None) -> set[tuple[int, int]]:
    """Extract set of (left_gid, right_gid) tuples from GposTable.

    Args:
        gpos: GposTable instance or None

    Returns:
        Set of (int, int) tuples representing GPOS kerning pairs
    """
    if gpos is None:
        return set()
    return {(int(p.left), int(p.right)) for p in gpos.get_kern_pairs()}


def extract_kern_pairs(font: Font) -> set[tuple[int, int]]:
    """Return set of (left_gid, right_gid) tuples from kern table.

    Args:
        font: Font object with ttf_tables attribute

    Returns:
        Set of (int, int) tuples representing kerning pairs, or empty set
        if kern table is not present.
    """
    if not isinstance(font, TtfFont):
        return set()
    kern = font.ttf_tables.kern
    return _extract_pair_set_from_kern(kern)


def extract_gpos_pairs(font: Font) -> set[tuple[int, int]]:
    """Return set of (left_gid, right_gid) tuples from GPOS kern lookup.

    Args:
        font: Font object with ttf_tables attribute

    Returns:
        Set of (int, int) tuples representing GPOS kerning pairs, or empty
        set if gpos table is not present or has no kern feature.
    """
    if not isinstance(font, TtfFont):
        return set()
    gpos = font.ttf_tables.gpos
    return _extract_pair_set_from_gpos(gpos)


def analyze_parity(font: Font) -> dict[str, set[tuple[int, int]]]:
    """Return parity analysis comparing kern and GPOS pair sets.

    Args:
        font: Font object with ttf_tables attribute

    Returns:
        Dict with keys 'common', 'kern_only', 'gpos_only', each mapping
        to a set of (int, int) pair tuples.

    The returned sets are mutually exclusive and their union equals
    the union of kern and GPOS pair sets.
    """
    kern_pairs = extract_kern_pairs(font)
    gpos_pairs = extract_gpos_pairs(font)

    common = kern_pairs & gpos_pairs
    kern_only = kern_pairs - gpos_pairs
    gpos_only = gpos_pairs - kern_pairs

    return {
        "common": common,
        "kern_only": kern_only,
        "gpos_only": gpos_only,
    }


__all__ = ["extract_kern_pairs", "extract_gpos_pairs", "analyze_parity"]
