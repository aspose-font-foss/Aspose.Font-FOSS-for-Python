"""Tests for CFF/CFF2 CharString Count and FDSelect Auditor (FONT-710)."""

from __future__ import annotations

from pathlib import Path

from aspose_font import CffFont, FontLoader, FontType, TtfFont
from aspose_font.cff_auditor import audit_cff_charstrings, audit_fdselect, cff_audit


def test_cff_audit_charstring_count_open_sans(opensans_cff: CffFont):
    """Test that audit_cff_charstrings returns correct count for known CFF font."""
    count = audit_cff_charstrings(opensans_cff)
    assert count > 0
    assert count == len(opensans_cff.charstrings)


def test_cff_audit_fdselect_valid_for_non_cid(opensans_cff: CffFont):
    """Test that audit_fdselect returns True for non-CID fonts (no FDSelect)."""
    result = audit_fdselect(opensans_cff)
    assert result is True


def test_cff_audit_combined_returns_dict(opensans_cff: CffFont):
    """Test that cff_audit returns correct dict structure."""
    result = cff_audit(opensans_cff)
    assert isinstance(result, dict)
    assert "charstring_count" in result
    assert "fdselect_valid" in result
    assert isinstance(result["charstring_count"], int)
    assert isinstance(result["fdselect_valid"], bool)
    assert result["charstring_count"] == len(opensans_cff.charstrings)
    assert result["fdselect_valid"] is True


def test_cff_audit_charstring_count_zero_for_non_cff():
    """Test that audit_cff_charstrings returns 0 for non-CFF fonts (e.g., Type1)."""
    path = Path(__file__).resolve().parents[1] / "testdata" / "Arial.pfa"
    if path.exists():
        font = FontLoader.open(str(path), font_type=FontType.TYPE1_PFA)
        count = audit_cff_charstrings(font)
        assert count == 0


def test_cff_audit_cff2_not_applicable():
    """Test that CFF2 fonts are correctly identified as non-CID (return True for FDSelect)."""
    from aspose_font.cff2 import Cff2Font
    data = b"CFF2" + b"\x00" * 100
    font = Cff2Font(data)

    count = audit_cff_charstrings(font)
    assert count >= 0

    result = audit_fdselect(font)
    assert result is True


def test_cff_audit_fdselect_with_roboto(roboto: TtfFont):
    """Test FDSelect audit on a font loaded as TTF."""
    count = audit_cff_charstrings(roboto)
    result = audit_fdselect(roboto)
    # roboto is a variable font, may not have embedded CFF
    # just verify the audit functions don't crash
    assert count >= 0
    assert result is True
