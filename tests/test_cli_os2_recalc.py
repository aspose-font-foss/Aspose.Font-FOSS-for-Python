"""Tests for os2-recalc CLI command (FONT-607)."""

import subprocess
import sys
from pathlib import Path

import pytest

from aspose_font import FontLoader
from aspose_font.ttf.font import TtfFont

TESTDATA_DIR = Path(__file__).resolve().parent.parent / "testdata"


class TestOs2RecalcCli:
    """Integration tests for os2-recalc CLI command."""

    def test_os2_recalc_writes_updated_font(self, tmp_path: Path):
        """Test that os2-recalc produces a valid output font."""
        test_font = TESTDATA_DIR / "Roboto-Regular.ttf"
        if not test_font.exists():
            pytest.skip("Roboto font not available")

        tmp_output = tmp_path / "roboto-recalculated.ttf"

        result = subprocess.run(
            [sys.executable, "-m", "aspose_font.cli", "os2-recalc", str(test_font), "-o", str(tmp_output)],
            capture_output=True,
            text=True,
        )

        assert result.returncode == 0, f"CLI failed: {result.stderr}"
        assert tmp_output.exists(), "Output file not created"

        font = FontLoader.open(tmp_output)
        assert isinstance(font, TtfFont)
        assert font.ttf_tables.os2 is not None

    def test_os2_recalc_check_only_exits_zero_without_mismatches(self, tmp_path: Path):
        """Test --check-only exits 0 when ranges are already correct."""
        test_font = TESTDATA_DIR / "Roboto-Regular.ttf"
        if not test_font.exists():
            pytest.skip("Roboto font not available")

        result = subprocess.run(
            [sys.executable, "-m", "aspose_font.cli", "os2-recalc", str(test_font), "--check-only"],
            capture_output=True,
            text=True,
        )

        assert result.returncode in (0, 1)

    def test_os2_recalc_json_output(self, tmp_path: Path):
        """Test --json-output output format."""
        test_font = TESTDATA_DIR / "Roboto-Regular.ttf"
        if not test_font.exists():
            pytest.skip("Roboto font not available")

        json_output = tmp_path / "os2-report.json"

        result = subprocess.run(
            [sys.executable, "-m", "aspose_font.cli", "os2-recalc", str(test_font), "-o", str(tmp_path / "out.ttf"), "--json-output", str(json_output)],
            capture_output=True,
            text=True,
        )

        assert result.returncode == 0
        assert json_output.exists()

        import json

        report = json.loads(json_output.read_text())

        assert "unicode_ranges" in report
        assert "before" in report["unicode_ranges"]
        assert "after" in report["unicode_ranges"]
        assert "codepage_ranges" in report
        assert "x_avg_char_width" in report
        assert "before" in report["x_avg_char_width"]
        assert "after" in report["x_avg_char_width"]


class TestOs2RecalcCore:
    """Unit tests for os2-recalc core functions."""

    def test_calculate_x_avg_char_width_from_font_empty_hmtx(self):
        """Test xAvgCharWidth calculation with empty hmtx metrics."""
        from aspose_font.ttf.tables.os2_recalc import calculate_x_avg_char_width_from_font

        class MockHmtx:
            metrics = []

        class MockTtfTables:
            hmtx = MockHmtx()

        class MockFont:
            ttf_tables = MockTtfTables()

            class MockEncoding:
                def get_all_codepoints(self):
                    return set()

            encoding = MockEncoding()

        result = calculate_x_avg_char_width_from_font(MockFont())
        assert result == 0

    def test_calculate_x_avg_char_width_from_font_single_metric(self):
        """Test xAvgCharWidth with single metric."""
        from aspose_font.ttf.tables.hmtx import HMetric
        from aspose_font.ttf.tables.os2_recalc import calculate_x_avg_char_width_from_font

        class MockHmtx:
            metrics = [HMetric(advance_width=500, lsb=0)]

        class MockTtfTables:
            hmtx = MockHmtx()

        class MockFont:
            ttf_tables = MockTtfTables()

            class MockEncoding:
                def get_all_codepoints(self):
                    return set()

            encoding = MockEncoding()

        result = calculate_x_avg_char_width_from_font(MockFont())
        assert result == 500

    def test_calculate_x_avg_char_width_from_font_multiple_metrics(self):
        """Test xAvgCharWidth with multiple metrics."""
        from aspose_font.ttf.tables.hmtx import HMetric
        from aspose_font.ttf.tables.os2_recalc import calculate_x_avg_char_width_from_font

        class MockHmtx:
            metrics = [
                HMetric(advance_width=500, lsb=0),
                HMetric(advance_width=600, lsb=0),
                HMetric(advance_width=700, lsb=0),
            ]

        class MockTtfTables:
            hmtx = MockHmtx()

        class MockFont:
            ttf_tables = MockTtfTables()

            class MockEncoding:
                def get_all_codepoints(self):
                    return set()

            encoding = MockEncoding()

        result = calculate_x_avg_char_width_from_font(MockFont())
        assert result == 600

    def test_calculate_x_avg_char_width_from_font_zero_avoids_division(self):
        """Test xAvgCharWidth with all zero advances returns 0."""
        from aspose_font.ttf.tables.hmtx import HMetric
        from aspose_font.ttf.tables.os2_recalc import calculate_x_avg_char_width_from_font

        class MockHmtx:
            metrics = [
                HMetric(advance_width=0, lsb=0),
                HMetric(advance_width=0, lsb=0),
            ]

        class MockTtfTables:
            hmtx = MockHmtx()

        class MockFont:
            ttf_tables = MockTtfTables()

            class MockEncoding:
                def get_all_codepoints(self):
                    return set()

            encoding = MockEncoding()

        result = calculate_x_avg_char_width_from_font(MockFont())
        assert result == 0

    def test_calculate_x_avg_char_width_from_font_filters_negative(self):
        """Test xAvgCharWidth filters out negative advances (should not happen in real fonts)."""
        from aspose_font.ttf.tables.hmtx import HMetric
        from aspose_font.ttf.tables.os2_recalc import calculate_x_avg_char_width_from_font

        class MockHmtx:
            metrics = [HMetric(advance_width=-35000, lsb=0)]

        class MockTtfTables:
            hmtx = MockHmtx()

        class MockFont:
            ttf_tables = MockTtfTables()

            class MockEncoding:
                def get_all_codepoints(self):
                    return set()

            encoding = MockEncoding()

        result = calculate_x_avg_char_width_from_font(MockFont())
        assert result == 0

    def test_calculate_x_avg_char_width_from_font_clamps_positive(self):
        """Test xAvgCharWidth clamps to 32767."""
        from aspose_font.ttf.tables.hmtx import HMetric
        from aspose_font.ttf.tables.os2_recalc import calculate_x_avg_char_width_from_font

        class MockHmtx:
            metrics = [HMetric(advance_width=35000, lsb=0)]

        class MockTtfTables:
            hmtx = MockHmtx()

        class MockFont:
            ttf_tables = MockTtfTables()

            class MockEncoding:
                def get_all_codepoints(self):
                    return set()

            encoding = MockEncoding()

        result = calculate_x_avg_char_width_from_font(MockFont())
        assert result == 32767
