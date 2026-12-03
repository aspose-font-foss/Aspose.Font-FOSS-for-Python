"""OS/2 Unicode & Codepage Range Recalculator (FONT-606)."""

from __future__ import annotations

from aspose_font._font_base import Font

# Unicode Range Bit Mappings (OpenType specification)
# Bit 0-31: Basic Latin, Latin-1 Supplement, Latin Extended-A/B, etc.
# Bit 32-63: Cyrillic, Greek, Turkish, Hebrew, Arabic, Thai, etc.
# Bit 64-95: CJK/Radicals, Hangul, Punctuation, Superscripts, etc.
# Bit 96-127: Private Use, Specials, etc.

# Ranges defined as (start, end, bit_position)
# Note: bit_position corresponds to the bit within the ulUnicodeRange* fields (0-127 total)
_UNICODE_RANGES: list[tuple[int, int, int]] = [
    (0x0000, 0x007F, 0),
    (0x0080, 0x00FF, 1),
    (0x0100, 0x017F, 2),
    (0x0180, 0x024F, 3),
    (0x0250, 0x02AF, 4),
    (0x02B0, 0x02FF, 5),
    (0x0300, 0x036F, 6),
    (0x0370, 0x03FF, 7),
    (0x0400, 0x04FF, 8),
    (0x0500, 0x052F, 9),
    (0x0530, 0x058F, 10),
    (0x0590, 0x05FF, 11),
    (0x0600, 0x06FF, 12),
    (0x0700, 0x074F, 13),
    (0x0750, 0x077F, 14),
    (0x0780, 0x07BF, 15),
    (0x07C0, 0x07FF, 16),
    (0x0800, 0x083F, 17),
    (0x0840, 0x085F, 18),
    (0x0860, 0x086F, 19),
    (0x0870, 0x089F, 20),
    (0x08A0, 0x08FF, 21),
    (0x0900, 0x097F, 22),
    (0x0980, 0x09FF, 23),
    (0x0A00, 0x0A7F, 24),
    (0x0A80, 0x0AFF, 25),
    (0x0B00, 0x0B7F, 26),
    (0x0B80, 0x0BFF, 27),
    (0x0C00, 0x0C7F, 28),
    (0x0C80, 0x0CFF, 29),
    (0x0D00, 0x0D7F, 30),
    (0x0D80, 0x0DFF, 31),
    (0x0E00, 0x0E7F, 32),
    (0x0E80, 0x0EFF, 33),
    (0x0F00, 0x0FFF, 34),
    (0x1000, 0x109F, 35),
    (0x10A0, 0x10FF, 36),
    (0x1100, 0x11FF, 37),
    (0x1200, 0x137F, 38),
    (0x1380, 0x139F, 39),
    (0x13A0, 0x13FF, 40),
    (0x1400, 0x167F, 41),
    (0x1680, 0x169F, 42),
    (0x16A0, 0x16FF, 43),
    (0x1700, 0x171F, 44),
    (0x1720, 0x173F, 45),
    (0x1740, 0x175F, 46),
    (0x1760, 0x177F, 47),
    (0x1780, 0x17FF, 48),
    (0x1800, 0x18AF, 49),
    (0x1900, 0x194F, 50),
    (0x1950, 0x197F, 51),
    (0x1980, 0x19DF, 52),
    (0x19E0, 0x19FF, 53),
    (0x1A00, 0x1A1F, 54),
    (0x1A20, 0x1AA7, 55),
    (0x1AB0, 0x1AFF, 56),
    (0x1B00, 0x1B7F, 57),
    (0x1B80, 0x1BBF, 58),
    (0x1BC0, 0x1BFF, 59),
    (0x1C00, 0x1C4F, 60),
    (0x1C50, 0x1C7F, 61),
    (0x1C80, 0x1C8F, 62),
    (0x1C90, 0x1C9F, 63),
    (0x1CD0, 0x1CFF, 64),
    (0x1D00, 0x1D7F, 65),
    (0x1D80, 0x1DBF, 66),
    (0x1DC0, 0x1DFF, 67),
    (0x1E00, 0x1EFF, 68),
    (0x1F00, 0x1FFF, 69),
    (0x2000, 0x206F, 70),
    (0x2070, 0x209F, 71),
    (0x20A0, 0x20CF, 72),
    (0x20D0, 0x20FF, 73),
    (0x2100, 0x214F, 74),
    (0x2150, 0x218F, 75),
    (0x2190, 0x21FF, 76),
    (0x2200, 0x22FF, 77),
    (0x2300, 0x23FF, 78),
    (0x2400, 0x243F, 79),
    (0x2440, 0x245F, 80),
    (0x2460, 0x24FF, 81),
    (0x2500, 0x257F, 82),
    (0x2580, 0x259F, 83),
    (0x25A0, 0x25FF, 84),
    (0x2600, 0x26FF, 85),
    (0x2700, 0x27BF, 86),
    (0x27C0, 0x27EF, 87),
    (0x27F0, 0x27FF, 88),
    (0x2800, 0x28FF, 89),
    (0x2900, 0x297F, 90),
    (0x2980, 0x29FF, 91),
    (0x2A00, 0x2AFF, 92),
    (0x2B00, 0x2BFF, 93),
    (0x2C00, 0x2C5F, 94),
    (0x2C60, 0x2C7F, 95),
    (0x2C80, 0x2CFF, 96),
    (0x2D00, 0x2D2F, 97),
    (0x2D30, 0x2D7F, 98),
    (0x2D80, 0x2DFF, 99),
    (0x2E00, 0x2E7F, 100),
    (0x2E80, 0x2EFF, 101),
    (0x2F00, 0x2FDF, 102),
    (0x2FF0, 0x2FFF, 103),
    (0x3000, 0x303F, 104),
    (0x3040, 0x309F, 105),
    (0x30A0, 0x30FF, 106),
    (0x3100, 0x312F, 107),
    (0x3130, 0x318F, 108),
    (0x3190, 0x319F, 109),
    (0x31A0, 0x31BF, 110),
    (0x31C0, 0x31EF, 111),
    (0x31F0, 0x31FF, 112),
    (0x3200, 0x32FF, 113),
    (0x3300, 0x33FF, 114),
    (0x3400, 0x4DBF, 115),
    (0x4DC0, 0x4DFF, 116),
    (0x4E00, 0x9FFF, 117),
    (0xA000, 0xA48F, 118),
    (0xA490, 0xA4CF, 119),
    (0xA4D0, 0xA4FF, 120),
    (0xA500, 0xA63F, 121),
    (0xA640, 0xA69F, 122),
    (0xA6A0, 0xA6FF, 123),
    (0xA700, 0xA71F, 124),
    (0xA720, 0xA7FF, 125),
    (0xA800, 0xA82F, 126),
    (0xA830, 0xA83F, 127),
]


# Codepage range bit mappings
# Bit 0-31: Windows codepages
# Bit 32-63: Unicode range support (same as ulUnicodeRange1-4)
_CODEPAGE_RANGES: list[tuple[int, int, int]] = [
    # ulCodepageRange1 (bits 0-31) - Windows codepages
    (0x0000, 0x00FF, 0),  # 1252 (ANSI Latin 1) - bits 0, 3
    (0x0100, 0x017F, 1),  # 1250 (ANSI Latin Extended)
    (0x0400, 0x04FF, 2),  # 1251 (Cyrillic)
    (0x0000, 0x00FF, 3),  # 1252 (duplicate - Latin 1)
    (0x0370, 0x03FF, 4),  # 1253 (Greek)
    (0x0080, 0x00FF, 5),  # 1254 (Turkish)
    (0x0590, 0x05FF, 6),  # 1255 (Hebrew)
    (0x0600, 0x06FF, 7),  # 1256 (Arabic)
    (0x0100, 0x01FF, 8),  # 1257 (Baltic)
    (0x0102, 0x0103, 9),  # 1258 (Vietnamese) - specific characters
    (0x0E00, 0x0E7F, 10),  # 874 (Thai)
    (0x3000, 0x30FF, 11),  # 932 (Japanese)
    (0xAC00, 0xD7AF, 12),  # 949 (Korean)
    (0x4E00, 0x9FFF, 13),  # 936 (Chinese Simplified)
    (0x4E00, 0x9FFF, 14),  # 950 (Chinese Traditional)
    (0xAC00, 0xD7AF, 15),  # 1361 (Korean Johab)
]


def _get_unicode_range_for_codepoint(codepoint: int) -> tuple[int, int, int] | None:
    """Find the Unicode range that contains a codepoint."""
    for start, end, bit in _UNICODE_RANGES:
        if start <= codepoint <= end:
            return start, end, bit
    return None


def _get_codepage_ranges_for_codepoint(codepoint: int) -> list[tuple[int, int, int]]:
    """Find all codepage ranges that contain a codepoint."""
    results = []
    for start, end, bit in _CODEPAGE_RANGES:
        if start <= codepoint <= end:
            results.append((start, end, bit))
    return results


def get_unicode_range_bit_position(codepoint: int) -> int | None:
    """Determine which Unicode range bit a codepoint belongs to.

    Args:
        codepoint: Unicode codepoint integer

    Returns:
        Bit position (0-127) if codepoint is in a defined Unicode range,
        None if codepoint is outside defined ranges or in an undefined range.
    """
    result = _get_unicode_range_for_codepoint(codepoint)
    if result is None:
        return None
    return result[2]


def get_codepage_bit_position(codepoint: int) -> int | None:
    """Determine which codepage range bit a codepoint belongs to.

    Args:
        codepoint: Unicode codepoint integer

    Returns:
        Bit position (0-63) if codepoint belongs to a Windows codepage,
        None otherwise.
    """
    results = _get_codepage_ranges_for_codepoint(codepoint)
    if not results:
        return None
    return results[0][2]


def calculate_unicode_ranges(codepoints: set[int]) -> tuple[int, int, int, int]:
    """Calculate ulUnicodeRange1-4 bitmasks from a set of Unicode codepoints.

    Args:
        codepoints: Set of Unicode codepoint integers (0x0000 to 0x10FFFF)

    Returns:
        Tuple of 4 integers representing ulUnicodeRange1, ulUnicodeRange2,
        ulUnicodeRange3, ulUnicodeRange4 bitmasks.
    """
    range_bits = [[], [], [], []]

    for codepoint in codepoints:
        if codepoint < 0 or codepoint > 0x10FFFF:
            continue

        bit_pos = get_unicode_range_bit_position(codepoint)
        if bit_pos is not None:
            range_idx = bit_pos // 32
            bit_offset = bit_pos % 32
            range_bits[range_idx].append(bit_offset)

    result = [0, 0, 0, 0]
    for i, bits in enumerate(range_bits):
        for bit in bits:
            result[i] |= 1 << bit

    return tuple(result)


def calculate_codepage_ranges(codepoints: set[int]) -> tuple[int, int]:
    """Calculate ulCodepageRange1-2 bitmasks from a set of Unicode codepoints.

    Args:
        codepoints: Set of Unicode codepoint integers

    Returns:
        Tuple of 2 integers representing ulCodepageRange1, ulCodepageRange2 bitmasks.

    Note:
        ulCodepageRange1 (bits 0-31): Windows codepage coverage
        ulCodepageRange2 (bits 32-63): Windows codepage coverage延伸 (not Unicode range bits)
    """
    codepage_bits: list[int] = []

    for codepoint in codepoints:
        if codepoint < 0 or codepoint > 0x10FFFF:
            continue

        codepage_results = _get_codepage_ranges_for_codepoint(codepoint)
        codepage_bits.extend(r[2] for r in codepage_results)

    ul_codepage_range1 = 0
    ul_codepage_range2 = 0

    for bit in codepage_bits:
        if bit < 32:
            ul_codepage_range1 |= 1 << bit
        elif bit < 64:
            ul_codepage_range2 |= 1 << (bit - 32)

    return ul_codepage_range1, ul_codepage_range2


def calculate_x_avg_char_width_from_font(font: Font) -> int:
    """Calculate xAvgCharWidth (usAvgCharWidth) from font metrics.

    Args:
        font: Font instance with hmtx table access

    Returns:
        Average character width as signed 16-bit integer

    Algorithm:
    - Extract all non-zero advance widths from hmtx metrics
    - Calculate arithmetic mean
    - Round to nearest integer
    - Clamp to 16-bit signed range (-32768 to 32767)
    """
    hmtx = font.ttf_tables.hmtx
    if hmtx is None or not hmtx.metrics:
        return 0

    advances = [m.advance_width for m in hmtx.metrics if m.advance_width > 0]
    if not advances:
        return 0

    avg = sum(advances) / len(advances)
    result = round(avg)

    if result < -32768:
        result = -32768
    elif result > 32767:
        result = 32767

    return result
