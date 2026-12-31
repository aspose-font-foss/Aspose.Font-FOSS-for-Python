"""TTF OS/2 table parser."""

from __future__ import annotations

from aspose_font._font_base import Font
from aspose_font._io import BinaryReader
from aspose_font.ttf.tables.os2_recalc import calculate_codepage_ranges, calculate_unicode_ranges


class Os2Table:
    version: int
    fs_type: int
    s_typo_ascender: int
    s_typo_descender: int
    s_typo_line_gap: int
    us_win_ascent: int
    us_win_descent: int
    fs_selection: int
    panose: bytes
    ach_vend_id: str
    ul_unicode_range1: int
    ul_unicode_range2: int
    ul_unicode_range3: int
    ul_unicode_range4: int
    ul_codepage_range1: int
    ul_codepage_range2: int
    x_avg_char_width: int
    _raw: bytes

    def __init__(
        self,
        version: int,
        fs_type: int,
        s_typo_ascender: int,
        s_typo_descender: int,
        s_typo_line_gap: int,
        us_win_ascent: int,
        us_win_descent: int,
        fs_selection: int,
        panose: bytes,
        ach_vend_id: str,
        ul_unicode_range1: int,
        ul_unicode_range2: int,
        ul_unicode_range3: int,
        ul_unicode_range4: int,
        ul_codepage_range1: int,
        ul_codepage_range2: int,
        x_avg_char_width: int,
        _raw: bytes,
    ) -> None:
        self.version = version
        self.fs_type = fs_type
        self.s_typo_ascender = s_typo_ascender
        self.s_typo_descender = s_typo_descender
        self.s_typo_line_gap = s_typo_line_gap
        self.us_win_ascent = us_win_ascent
        self.us_win_descent = us_win_descent
        self.fs_selection = fs_selection
        self.panose = panose
        self.ach_vend_id = ach_vend_id
        self.ul_unicode_range1 = ul_unicode_range1
        self.ul_unicode_range2 = ul_unicode_range2
        self.ul_unicode_range3 = ul_unicode_range3
        self.ul_unicode_range4 = ul_unicode_range4
        self.ul_codepage_range1 = ul_codepage_range1
        self.ul_codepage_range2 = ul_codepage_range2
        self.x_avg_char_width = x_avg_char_width
        self._raw = _raw

    @classmethod
    def from_reader(cls, r: BinaryReader, table_length: int) -> "Os2Table":
        raw = r.read_bytes(table_length)
        rr = BinaryReader(raw)
        version = rr.read_u16()
        rr.read_i16()
        rr.read_u16()
        rr.read_u16()
        fs_type = rr.read_u16()
        for _ in range(11):
            rr.read_i16()
        panose = rr.read_bytes(10)

        if version >= 1:
            ul_unicode_range1 = rr.read_u32()
            ul_unicode_range2 = rr.read_u32()
            ul_unicode_range3 = rr.read_u32()
            ul_unicode_range4 = rr.read_u32()
        else:
            ul_unicode_range1 = 0
            ul_unicode_range2 = 0
            ul_unicode_range3 = 0
            ul_unicode_range4 = 0

        ach_vend_id = rr.read_tag()
        fs_selection = rr.read_u16()
        rr.read_u16()
        rr.read_u16()
        s_typo_ascender = rr.read_i16()
        s_typo_descender = rr.read_i16()
        s_typo_line_gap = rr.read_i16()
        us_win_ascent = rr.read_u16()
        us_win_descent = rr.read_u16()

        if version >= 2:
            ul_codepage_range1 = rr.read_u32()
            ul_codepage_range2 = rr.read_u32()
            x_avg_char_width = rr.read_i16()
        else:
            ul_codepage_range1 = 0
            ul_codepage_range2 = 0
            x_avg_char_width = 0

        return cls(
            version=version,
            fs_type=fs_type,
            s_typo_ascender=s_typo_ascender,
            s_typo_descender=s_typo_descender,
            s_typo_line_gap=s_typo_line_gap,
            us_win_ascent=us_win_ascent,
            us_win_descent=us_win_descent,
            fs_selection=fs_selection,
            panose=panose,
            ach_vend_id=ach_vend_id,
            ul_unicode_range1=ul_unicode_range1,
            ul_unicode_range2=ul_unicode_range2,
            ul_unicode_range3=ul_unicode_range3,
            ul_unicode_range4=ul_unicode_range4,
            ul_codepage_range1=ul_codepage_range1,
            ul_codepage_range2=ul_codepage_range2,
            x_avg_char_width=x_avg_char_width,
            _raw=raw,
        )

    def to_bytes(self) -> bytes:
        return self._raw

    def recalculate_unicode_and_codepage_ranges(self, font: Font) -> None:
        """Recalculate Unicode and codepage range bitmasks from font's cmap.

        Args:
            font: Font instance with cmap access

        This method:
        1. Extracts all Unicode codepoints from the font's encoding
        2. Calls calculate_unicode_ranges() to compute ulUnicodeRange1-4
        3. Calls calculate_codepage_ranges() to compute ulCodepageRange1-2
        4. Calculates xAvgCharWidth from hmtx metrics
        5. Updates the _raw bytes with new values
        """
        codepoints = set(font.encoding.get_all_codepoints())

        ul_unicode_range1, ul_unicode_range2, ul_unicode_range3, ul_unicode_range4 = (
            calculate_unicode_ranges(codepoints)
        )
        ul_codepage_range1, ul_codepage_range2 = calculate_codepage_ranges(codepoints)

        self.ulUnicodeRange1 = ul_unicode_range1
        self.ulUnicodeRange2 = ul_unicode_range2
        self.ulUnicodeRange3 = ul_unicode_range3
        self.ulUnicodeRange4 = ul_unicode_range4
        self.ulCodepageRange1 = ul_codepage_range1
        self.ulCodepageRange2 = ul_codepage_range2

        raw = bytearray(self._raw)
        offset = 8
        version = self.version

        if version >= 1:
            raw[offset : offset + 4] = ul_unicode_range1.to_bytes(4, "big")
            raw[offset + 4 : offset + 8] = ul_unicode_range2.to_bytes(4, "big")
            raw[offset + 8 : offset + 12] = ul_unicode_range3.to_bytes(4, "big")
            raw[offset + 12 : offset + 16] = ul_unicode_range4.to_bytes(4, "big")
            offset += 16

        offset += 12

        if version >= 2:
            raw[offset : offset + 4] = ul_codepage_range1.to_bytes(4, "big")
            raw[offset + 4 : offset + 8] = ul_codepage_range2.to_bytes(4, "big")
            offset += 8

            x_avg_char_width = _calculate_x_avg_char_width_from_font(font)
            raw[offset : offset + 2] = x_avg_char_width.to_bytes(2, "big", signed=True)
            self.x_avg_char_width = x_avg_char_width

        self._raw = bytes(raw)


def _calculate_x_avg_char_width_from_font(font: Font) -> int:
    """Calculate xAvgCharWidth (usAvgCharWidth) from font metrics.

    Args:
        font: Font instance with hmtx table access

    Returns:
        Average character width as signed 16-bit integer
    """
    hmtx = font.ttf_tables.hmtx
    if hmtx is None or not hmtx.metrics:
        return 0

    metrics = hmtx.metrics
    if not metrics:
        return 0

    advances = [m.advance_width for m in metrics if m.advance_width > 0]
    if not advances:
        return 0

    avg = sum(advances) / len(advances)
    result = round(avg)

    if result < -32768:
        result = -32768
    elif result > 32767:
        result = 32767

    return result
