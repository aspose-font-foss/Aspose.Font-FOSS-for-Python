"""Pure-Python OpenType name Table Compliance and PostScript Name Auditor (FONT-701)."""

from __future__ import annotations

from typing import List

from aspose_font._font_base import Font
from aspose_font.ttf.tables.name import NameTable

NAME_ID_FAMILY = 1
NAME_ID_STYLE = 2
NAME_ID_FULL_NAME = 3
NAME_ID_POSTSCRIPT_NAME = 4
NAME_ID_TYPOGRAPHIC_FAMILY = 16
NAME_ID_TYPOGRAPHIC_STYLE = 17


def _name_id_label(name_id: int) -> str:
    """Return human-readable label for name ID."""
    labels = {
        1: "family",
        2: "style",
        3: "full_name",
        4: "postscript_name",
        16: "typographic_family",
        17: "typographic_style",
    }
    return labels.get(name_id, f"name_{name_id}")


class NameTableAuditor:
    """Auditor for OpenType name table compliance and PostScript name consistency.

    This class validates that the OpenType name table contains required naming
    records and that they follow OpenType naming conventions.

    Usage:
        auditor = NameTableAuditor()
        issues = auditor.audit(font)
        for issue in issues:
            print(issue)
    """

    def audit(self, font: Font) -> List[str]:
        """Audit the font's name table for compliance issues.

        Args:
            font: The font to audit. Must be a TTF/OTF font with a name table.

        Returns:
            A list of issue description strings. Empty list means no issues found.
        """
        issues: List[str] = []

        if not hasattr(font, "ttf_tables"):
            issues.append("Font does not have a name table (not a TTF/OTF font)")
            return issues

        name_table = getattr(font.ttf_tables, "name", None)
        if name_table is None:
            issues.append("Missing required OpenType name table")
            return issues

        self._audit_required_names(name_table, issues)
        self._audit_postscript_name(name_table, issues)
        self._audit_family_style_consistency(name_table, issues)

        return issues

    def _audit_required_names(self, name_table: NameTable, issues: List[str]) -> None:
        """Check that all required name IDs are present."""
        required_name_ids = (
            NAME_ID_FAMILY,
            NAME_ID_STYLE,
            NAME_ID_FULL_NAME,
        )

        for name_id in required_name_ids:
            if name_table.get(name_id) is None:
                issues.append(f"Missing required name ID {name_id} ({_name_id_label(name_id)})")

    def _audit_postscript_name(self, name_table: NameTable, issues: List[str]) -> None:
        """Check that PostScript name exists and is valid."""
        postscript_name = name_table.get(NAME_ID_POSTSCRIPT_NAME)

        if postscript_name is None:
            issues.append(f"Missing required name ID {NAME_ID_POSTSCRIPT_NAME} ({_name_id_label(NAME_ID_POSTSCRIPT_NAME)})")
            return

        if not postscript_name.strip():
            issues.append(f"PostScript name (name ID {NAME_ID_POSTSCRIPT_NAME}) is empty or whitespace-only")

    def _audit_family_style_consistency(self, name_table: NameTable, issues: List[str]) -> None:
        """Check that family and style names are present and non-empty."""
        family_name = name_table.get(NAME_ID_FAMILY)
        style_name = name_table.get(NAME_ID_STYLE)

        if family_name and not family_name.strip():
            issues.append(f"Family name (name ID {NAME_ID_FAMILY}) is empty or whitespace-only")

        if style_name and not style_name.strip():
            issues.append(f"Style name (name ID {NAME_ID_STYLE}) is empty or whitespace-only")
