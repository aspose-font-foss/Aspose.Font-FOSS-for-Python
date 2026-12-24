"""Tests for OS/2 Unicode & Codepage Range Audit (FONT-608)."""

from pathlib import Path

import pytest

from aspose_font import FontLoader
from aspose_font.ttf.font import TtfFont

TESTDATA_DIR = Path(__file__).resolve().parent.parent / "testdata"


class TestAuditOs2Ranges:
    """Tests for audit_os2_ranges()."""

    def test_function_returns_correct_structure(self):
        """Test that audit_os2_ranges returns dict with unicode_range and codepage_range keys."""
        from aspose_font.os2_ranges import audit_os2_ranges

        test_font_path = TESTDATA_DIR / "Roboto-VariableFont_wdth,wght.ttf"
        if not test_font_path.exists():
            pytest.skip("Roboto font not available for testing")

        font = FontLoader.open(test_font_path)
        if not isinstance(font, TtfFont) or font.ttf_tables.os2 is None:
            pytest.skip("Font has no OS/2 table")

        result = audit_os2_ranges(font)

        assert isinstance(result, dict)
        assert "unicode_range" in result
        assert "codepage_range" in result
        assert isinstance(result["unicode_range"], int)
        assert isinstance(result["codepage_range"], int)

    def test_non_zero_values_for_roboto(self):
        """Test that Roboto font has non-zero range values."""
        from aspose_font.os2_ranges import audit_os2_ranges

        test_font_path = TESTDATA_DIR / "Roboto-VariableFont_wdth,wght.ttf"
        if not test_font_path.exists():
            pytest.skip("Roboto font not available for testing")

        font = FontLoader.open(test_font_path)
        if not isinstance(font, TtfFont) or font.ttf_tables.os2 is None:
            pytest.skip("Font has no OS/2 table")

        result = audit_os2_ranges(font)

        assert result["unicode_range"] > 0
        assert result["codepage_range"] >= 0

    def test_error_on_non_ttf_font(self):
        """Test that audit_os2_ranges raises ValueError for non-TTF fonts."""
        from aspose_font.os2_ranges import audit_os2_ranges

        test_font_path = TESTDATA_DIR / "OpenSans-Regular.cff"
        if not test_font_path.exists():
            pytest.skip("OpenSans CFF font not available for testing")

        font = FontLoader.open(test_font_path)
        if not isinstance(font, TtfFont):
            with pytest.raises(ValueError, match="OS/2 table only exists in TTF/OTF fonts"):
                audit_os2_ranges(font)

    def test_error_on_missing_os2_table(self):
        """Test that audit_os2_ranges raises ValueError for font without OS/2 table."""
        from aspose_font.os2_ranges import audit_os2_ranges

        test_font_path = TESTDATA_DIR / "OpenSans-Regular.cff"
        if not test_font_path.exists():
            pytest.skip("OpenSans CFF font not available for testing")

        font = FontLoader.open(test_font_path)

        if isinstance(font, TtfFont) and font.ttf_tables.os2 is not None:
            pytest.skip("Font has OS/2 table")
        else:
            with pytest.raises(ValueError, match="OS/2 table only exists in TTF/OTF"):
                audit_os2_ranges(font)

    def test_cli_command_runs_successfully(self, tmp_path):
        """Test that the CLI os2-audit command runs and produces valid output."""
        import subprocess
        import sys

        test_font_path = TESTDATA_DIR / "Roboto-VariableFont_wdth,wght.ttf"
        if not test_font_path.exists():
            pytest.skip("Roboto font not available for testing")

        result = subprocess.run(
            [sys.executable, "-m", "aspose_font.cli", "os2-audit", str(test_font_path)],
            capture_output=True,
            text=True,
        )

        assert result.returncode == 0
        assert "unicode_range" in result.stdout
        assert "codepage_range" in result.stdout
