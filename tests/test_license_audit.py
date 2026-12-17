"""Tests for OS/2 fsType Licensing and Embedding Rights Analyzer (FONT-677)."""


import pytest

from aspose_font import CffFont, TtfFont, license_audit


class MockOs2Table:
    """Mock OS/2 table for testing without requiring a full font load."""

    def __init__(self, fs_type: int) -> None:
        self.fs_type = fs_type


class TestFsTypeAnalyzer:
    """Tests for FsTypeAnalyzer."""

    def test_fs_type_zero_all_permissions(self):
        """Test that fsType=0 grants all permissions."""
        os2 = MockOs2Table(fs_type=0)
        analyzer = license_audit.FsTypeAnalyzer(os2)
        result = analyzer.analyze_fs_type()

        assert result["installable"] is True
        assert result["restricted"] is True
        assert result["preview_print"] is True
        assert result["editable"] is True

    def test_fs_type_bit_0_set_no_installable(self):
        """Test that bit 0 set denies installable permission."""
        os2 = MockOs2Table(fs_type=0x0001)
        analyzer = license_audit.FsTypeAnalyzer(os2)
        result = analyzer.analyze_fs_type()

        assert result["installable"] is False
        assert result["restricted"] is True
        assert result["preview_print"] is True
        assert result["editable"] is True

    def test_fs_type_bit_1_set_no_restricted(self):
        """Test that bit 1 set denies restricted embedding."""
        os2 = MockOs2Table(fs_type=0x0002)
        analyzer = license_audit.FsTypeAnalyzer(os2)
        result = analyzer.analyze_fs_type()

        assert result["installable"] is True
        assert result["restricted"] is False
        assert result["preview_print"] is True
        assert result["editable"] is True

    def test_fs_type_bit_2_set_no_preview_print(self):
        """Test that bit 2 set denies preview/print embedding."""
        os2 = MockOs2Table(fs_type=0x0004)
        analyzer = license_audit.FsTypeAnalyzer(os2)
        result = analyzer.analyze_fs_type()

        assert result["installable"] is True
        assert result["restricted"] is True
        assert result["preview_print"] is False
        assert result["editable"] is True

    def test_fs_type_bit_3_set_no_editable(self):
        """Test that bit 3 set denies editable embedding."""
        os2 = MockOs2Table(fs_type=0x0008)
        analyzer = license_audit.FsTypeAnalyzer(os2)
        result = analyzer.analyze_fs_type()

        assert result["installable"] is True
        assert result["restricted"] is True
        assert result["preview_print"] is True
        assert result["editable"] is False

    def test_combined_bits_analysis(self):
        """Test combined bits with fsType=0b0101 (5)."""
        os2 = MockOs2Table(fs_type=0x0005)
        analyzer = license_audit.FsTypeAnalyzer(os2)
        result = analyzer.analyze_fs_type()

        assert result["installable"] is False
        assert result["restricted"] is True
        assert result["preview_print"] is False
        assert result["editable"] is True

    def test_all_bits_set_no_permissions(self):
        """Test that all bits 0-3 set denies all permissions."""
        os2 = MockOs2Table(fs_type=0x000F)
        analyzer = license_audit.FsTypeAnalyzer(os2)
        result = analyzer.analyze_fs_type()

        assert result["installable"] is False
        assert result["restricted"] is False
        assert result["preview_print"] is False
        assert result["editable"] is False

    def test_non_os2_object_raises_error(self):
        """Test that analyzing non-OS/2 object raises ValueError."""
        with pytest.raises(ValueError, match="OS/2 object must have 'fs_type' attribute"):
            license_audit.FsTypeAnalyzer(object())

    def test_to_dict_returns_correct_structure(self):
        """Test that FsTypeAnalysis.to_dict returns expected structure."""
        os2 = MockOs2Table(fs_type=0)
        analyzer = license_audit.FsTypeAnalyzer(os2)
        result = analyzer.analyze_fs_type()

        assert isinstance(result, dict)
        assert set(result.keys()) == {"installable", "restricted", "preview_print", "editable"}
        assert all(isinstance(v, bool) for v in result.values())


class TestLicenseAuditIntegration:
    """Integration tests for license_audit in FontQaReporter."""

    def test_qa_report_includes_license_audit_for_ttf(self, roboto: TtfFont) -> None:
        """Test that FontQaReporter includes license_audit in report for TTF."""
        from aspose_font import qa

        report = qa.FontQaReporter.build(roboto)
        assert "license_audit" in report.to_dict()
        audit = report.to_dict()["license_audit"]
        assert audit["status"] == "valid"
        assert "rights" in audit
        assert "subsetting_allowed" in audit
        assert isinstance(audit["subsetting_allowed"], bool)

    def test_qa_report_missing_os2_handled_gracefully(self, opensans_cff: CffFont) -> None:
        """Test that non-TTF fonts (e.g., CFF) return valid with empty rights."""
        from aspose_font import qa

        audit = qa.FontQaReporter._check_license_audit(opensans_cff)
        assert audit["status"] == "valid"
        assert audit["rights"] == {}
        assert audit["subsetting_allowed"] is False
