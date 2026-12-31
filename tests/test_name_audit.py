"""Tests for name_auditor module (FONT-701)."""

from __future__ import annotations

from pathlib import Path

from aspose_font import FontLoader
from aspose_font.name_auditor import NameTableAuditor

ROBOTO = str(Path(__file__).resolve().parents[1] / "testdata" / "Roboto-VariableFont_wdth,wght.ttf")


def test_audit_clean_font_returns_empty_list() -> None:
    """Audit of font with all required names returns empty list."""
    font = FontLoader.open(ROBOTO)

    auditor = NameTableAuditor()
    issues = auditor.audit(font)

    assert issues == []


def test_audit_missing_postscript_name() -> None:
    """Audit of font missing PostScript name (name ID 4) reports issue."""
    font = FontLoader.open(ROBOTO)

    name_table = font.ttf_tables.name
    original_postscript_name = [r for r in name_table.records if r.name_id == 4]
    name_table.records = [r for r in name_table.records if r.name_id != 4]

    auditor = NameTableAuditor()
    issues = auditor.audit(font)

    assert len(issues) >= 1
    assert any("PostScript name" in issue or "name ID 4" in issue for issue in issues)

    name_table.records.extend(original_postscript_name)


def test_audit_missing_family_name() -> None:
    """Audit of font missing family name (name ID 1) reports issue."""
    font = FontLoader.open(ROBOTO)

    name_table = font.ttf_tables.name
    original_family_name = [r for r in name_table.records if r.name_id == 1]
    name_table.records = [r for r in name_table.records if r.name_id != 1]

    auditor = NameTableAuditor()
    issues = auditor.audit(font)

    assert len(issues) >= 1
    assert any("family" in issue.lower() or "name ID 1" in issue for issue in issues)

    name_table.records.extend(original_family_name)


def test_audit_missing_style_name() -> None:
    """Audit of font missing style name (name ID 2) reports issue."""
    font = FontLoader.open(ROBOTO)

    name_table = font.ttf_tables.name
    original_style_name = [r for r in name_table.records if r.name_id == 2]
    name_table.records = [r for r in name_table.records if r.name_id != 2]

    auditor = NameTableAuditor()
    issues = auditor.audit(font)

    assert len(issues) >= 1
    assert any("style" in issue.lower() or "name ID 2" in issue for issue in issues)

    name_table.records.extend(original_style_name)


def test_audit_missing_full_name() -> None:
    """Audit of font missing full name (name ID 3) reports issue."""
    font = FontLoader.open(ROBOTO)

    name_table = font.ttf_tables.name
    original_full_name = [r for r in name_table.records if r.name_id == 3]
    name_table.records = [r for r in name_table.records if r.name_id != 3]

    auditor = NameTableAuditor()
    issues = auditor.audit(font)

    assert len(issues) >= 1
    assert any("full_name" in issue.lower() or "name ID 3" in issue for issue in issues)

    name_table.records.extend(original_full_name)


def test_audit_empty_postscript_name() -> None:
    """Audit of font with empty PostScript name reports issue."""
    font = FontLoader.open(ROBOTO)

    name_table = font.ttf_tables.name
    for record in name_table.records:
        if record.name_id == 4:
            original_value = record.value
            record.value = "   "

    auditor = NameTableAuditor()
    issues = auditor.audit(font)

    assert len(issues) >= 1
    assert any("PostScript name" in issue and ("empty" in issue.lower() or "whitespace" in issue.lower()) for issue in issues)

    for record in name_table.records:
        if record.name_id == 4:
            record.value = original_value


def test_audit_non_ttf_font_returns_issue() -> None:
    """Audit of non-TTF font (CFF) returns issue about name table."""
    from pathlib import Path

    cff_path = str(Path(__file__).resolve().parents[1] / "testdata" / "OpenSans-Regular.cff")
    from aspose_font import FontLoader

    font = FontLoader.open(cff_path)

    auditor = NameTableAuditor()
    issues = auditor.audit(font)

    assert len(issues) >= 1
    assert any("name table" in issue.lower() for issue in issues)
