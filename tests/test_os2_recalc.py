"""Tests for OS/2 Unicode & Codepage Range Recalculator (FONT-606)."""

from pathlib import Path

import pytest

from aspose_font import FontLoader
from aspose_font._font_base import FontType
from aspose_font.converter import FontConverter
from aspose_font.ttf.font import TtfFont
from aspose_font.ttf.tables import (
    calculate_codepage_ranges,
    calculate_unicode_ranges,
    get_codepage_bit_position,
    get_unicode_range_bit_position,
)

TESTDATA_DIR = Path(__file__).resolve().parent.parent / "testdata"


class TestGetUnicodeRangeBitPosition:
    """Tests for get_unicode_range_bit_position()."""

    def test_basic_latin_returns_bit_0(self):
        assert get_unicode_range_bit_position(0x0041) == 0

    def test_latin_supplement_returns_bit_1(self):
        assert get_unicode_range_bit_position(0x00E9) == 1

    def test_cyrillic_returns_bit_8(self):
        assert get_unicode_range_bit_position(0x0410) == 8

    def test_greek_returns_bit_7(self):
        assert get_unicode_range_bit_position(0x0391) == 7

    def test_hebrew_returns_bit_11(self):
        assert get_unicode_range_bit_position(0x05D0) == 11

    def test_arabic_returns_bit_12(self):
        assert get_unicode_range_bit_position(0x0627) == 12

    def test_thai_returns_bit_32(self):
        assert get_unicode_range_bit_position(0x0E01) == 32

    def test_cjk_returns_bit_117(self):
        assert get_unicode_range_bit_position(0x4E00) == 117

    def test_outside_range_returns_none(self):
        assert get_unicode_range_bit_position(0x110000) is None

    def test_empty_set_returns_zeros(self):
        ranges = calculate_unicode_ranges(set())
        assert ranges == (0, 0, 0, 0)


class TestGetCodepageBitPosition:
    """Tests for get_codepage_bit_position()."""

    def test_latin1_returns_bit_0(self):
        assert get_codepage_bit_position(0x0041) == 0

    def test_cyrillic_returns_bit_2(self):
        assert get_codepage_bit_position(0x0410) == 2

    def test_greek_returns_bit_4(self):
        assert get_codepage_bit_position(0x0391) == 4

    def test_hebrew_returns_bit_6(self):
        assert get_codepage_bit_position(0x05D0) == 6

    def test_arabic_returns_bit_7(self):
        assert get_codepage_bit_position(0x0627) == 7

    def test_outside_range_returns_none(self):
        assert get_codepage_bit_position(0x110000) is None


class TestCalculateUnicodeRanges:
    """Tests for calculate_unicode_ranges()."""

    def test_empty_codepoints_returns_zeros(self):
        ranges = calculate_unicode_ranges(set())
        assert ranges == (0, 0, 0, 0)

    def test_single_latin_char_sets_bit_0(self):
        ranges = calculate_unicode_ranges({0x0041})
        assert ranges[0] == 1

    def test_latin_plus_cyrillic(self):
        codepoints = {0x0041, 0x0410}
        ranges = calculate_unicode_ranges(codepoints)
        assert (ranges[0] & 1) != 0
        assert (ranges[0] & (1 << 8)) != 0

    def test_full_latin_superset(self):
        codepoints = {0x0041, 0x00E9, 0x0100, 0x024F}
        ranges = calculate_unicode_ranges(codepoints)
        assert (ranges[0] & 0b11) == 0b11

    def test_multiple_codepoints_multiple_ranges(self):
        codepoints = {0x0041, 0x0410, 0x0391}
        ranges = calculate_unicode_ranges(codepoints)
        assert (ranges[0] & 1) != 0
        assert (ranges[0] & (1 << 8)) != 0
        assert (ranges[0] & (1 << 7)) != 0


class TestCalculateCodepageRanges:
    """Tests for calculate_codepage_ranges()."""

    def test_empty_codepoints_returns_zeros(self):
        ranges = calculate_codepage_ranges(set())
        assert ranges == (0, 0)

    def test_latin1_codepoints(self):
        codepoints = {0x0041, 0x00E9, 0x00FF}
        ranges = calculate_codepage_ranges(codepoints)
        assert ranges[0] > 0

    def test_cyrillic_codepoints(self):
        codepoints = {0x0410, 0x0411, 0x044F}
        ranges = calculate_codepage_ranges(codepoints)
        assert (ranges[0] & (1 << 2)) != 0




class TestOs2TableRecalc:
    """Integration tests for Os2Table.recalculate_unicode_and_codepage_ranges()."""

    def test_recalculate_updates_range_fields(self):
        test_font_path = TESTDATA_DIR / "Roboto-Regular.ttf"
        if not test_font_path.exists():
            pytest.skip("Roboto font not available for testing")

        font = FontLoader.open(test_font_path)
        if not isinstance(font, TtfFont) or font.ttf_tables.os2 is None:
            pytest.skip("Font has no OS/2 table")

        os2 = font.ttf_tables.os2

        os2.recalculate_unicode_and_codepage_ranges(font)

        new_ranges = (
            os2.ul_unicode_range1,
            os2.ul_unicode_range2,
            os2.ul_unicode_range3,
            os2.ul_unicode_range4,
            os2.ul_codepage_range1,
            os2.ul_codepage_range2,
        )

        assert sum(new_ranges) > 0
        assert sum(new_ranges[:4]) > 0

    def test_subsets_have_updated_ranges(self):
        test_font_path = TESTDATA_DIR / "Roboto-Regular.ttf"
        if not test_font_path.exists():
            pytest.skip("Roboto font not available for testing")

        font = FontLoader.open(test_font_path)
        if not isinstance(font, TtfFont):
            pytest.skip("Font is not TTF")

        from aspose_font.subsetter import subset

        subsetted = subset(font, preset="latin")
        os2 = subsetted.ttf_tables.os2

        if os2 is None:
            pytest.skip("Subset has no OS/2 table")

        assert os2.ul_unicode_range1 > 0 or os2.ul_unicode_range2 > 0


class TestConverterIntegration:
    """Tests for OS/2 range calculation in font conversion."""

    def test_ttf_to_cff_calculates_unicode_ranges(self):
        test_font_path = TESTDATA_DIR / "Roboto-Regular.ttf"
        if not test_font_path.exists():
            pytest.skip("Roboto font not available for testing")

        font = FontLoader.open(test_font_path)
        if not isinstance(font, TtfFont):
            pytest.skip("Font is not TTF")

        converted = FontConverter.convert(font, FontType.CFF)
        os2 = converted.ttf_tables.os2

        if os2 is None:
            pytest.skip("Converted font has no OS/2 table")

        assert os2.ul_unicode_range1 > 0 or os2.ul_unicode_range2 > 0

    def test_cff_to_ttf_calculates_unicode_ranges(self):
        test_font_path = TESTDATA_DIR / "OpenSans-Regular.cff"
        if not test_font_path.exists():
            pytest.skip("OpenSans CFF font not available for testing")

        font = FontLoader.open(test_font_path)
        converted = FontConverter.convert(font, FontType.TTF)
        os2 = converted.ttf_tables.os2

        if os2 is None:
            pytest.skip("Converted font has no OS/2 table")

        assert os2.ul_unicode_range1 > 0 or os2.ul_unicode_range2 > 0


class TestSubsetterIntegration:
    """Tests for OS/2 range calculation in font subsetting."""

    def test_subset_updates_unicode_ranges(self):
        test_font_path = TESTDATA_DIR / "Roboto-Regular.ttf"
        if not test_font_path.exists():
            pytest.skip("Roboto font not available for testing")

        font = FontLoader.open(test_font_path)
        if not isinstance(font, TtfFont):
            pytest.skip("Font is not TTF")

        from aspose_font.subsetter import subset

        subsetted = subset(font, preset="latin")
        os2 = subsetted.ttf_tables.os2

        if os2 is None:
            pytest.skip("Subset has no OS/2 table")

        assert os2.ul_unicode_range1 > 0 or os2.ul_unicode_range2 > 0

    def test_subsets_codepoints_affect_ranges(self):
        test_font_path = TESTDATA_DIR / "Roboto-Regular.ttf"
        if not test_font_path.exists():
            pytest.skip("Roboto font not available for testing")

        font = FontLoader.open(test_font_path)
        if not isinstance(font, TtfFont):
            pytest.skip("Font is not TTF")

        os2_full = font.ttf_tables.os2
        if os2_full is None:
            pytest.skip("Font has no OS/2 table")

        from aspose_font.subsetter import subset

        full_range_sum = (
            os2_full.ul_unicode_range1
            + os2_full.ul_unicode_range2
            + os2_full.ul_unicode_range3
            + os2_full.ul_unicode_range4
        )

        subsetted = subset(font, preset="latin")
        os2_subset = subsetted.ttf_tables.os2

        if os2_subset is None:
            pytest.skip("Subset has no OS/2 table")

        subset_range_sum = (
            os2_subset.ul_unicode_range1
            + os2_subset.ul_unicode_range2
            + os2_subset.ul_unicode_range3
            + os2_subset.ul_unicode_range4
        )

        assert subset_range_sum <= full_range_sum
