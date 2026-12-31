"""CFF/CFF2 Private Dict Hinting Analyzer (FONT-664).

Analyzes hinting parameters from CFF/CFF2 Private Dict and counts
hint operators (stems, hintmasks, cntrmasks) in charstrings.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from aspose_font.cff.font import CffFont


class CffHintAnalyzer:
    """Analyzer for CFF/CFF2 Private Dict hinting parameters.

    Provides static methods to analyze hinting parameters from CFF/CFF2 fonts.
    """

    @staticmethod
    def analyze_private_dict(font: CffFont) -> HintAnalysis:
        """Analyze hinting parameters from a CFF or CFF2 font's Private Dict.

        Args:
            font: CffFont or Cff2Font instance

        Returns:
            HintAnalysis with all hinting parameters and operator counts
        """
        return analyze_private_dict(font)


@dataclass
class HintAnalysis:
    """Analysis result for a CFF/CFF2 Private Dict hinting parameters."""

    font_name: str
    font_type: str
    num_glyphs: int

    std_hw: float
    std_vw: float
    blue_values: list[float]
    other_blues: list[float]
    stem_snap_h: list[float]
    stem_snap_v: list[float]
    blue_scale: float
    blue_shift: int

    hstem_count: int
    vstem_count: int
    hstemhm_count: int
    vstemhm_count: int
    hintmask_count: int
    cntrmask_count: int
    total_stem_count: int

    has_blue_values: bool
    has_other_blues: bool
    blue_values_aligned: bool | None

    def to_dict(self) -> dict:
        """Return JSON-serializable dict."""
        return {
            "font_name": self.font_name,
            "font_type": self.font_type,
            "num_glyphs": self.num_glyphs,
            "hinting": {
                "std_hw": self.std_hw,
                "std_vw": self.std_vw,
                "blue_values": self.blue_values,
                "other_blues": self.other_blues,
                "stem_snap_h": self.stem_snap_h,
                "stem_snap_v": self.stem_snap_v,
                "blue_scale": self.blue_scale,
                "blue_shift": self.blue_shift,
            },
            "hint_operators": {
                "hstem": self.hstem_count,
                "vstem": self.vstem_count,
                "hstemhm": self.hstemhm_count,
                "vstemhm": self.vstemhm_count,
                "hintmask": self.hintmask_count,
                "cntrmask": self.cntrmask_count,
                "total_stems": self.total_stem_count,
            },
            "alignment_zones": {
                "has_blue_values": self.has_blue_values,
                "has_other_blues": self.has_other_blues,
                "blue_values_aligned": self.blue_values_aligned,
            },
        }


class _HintCounter:
    """Type2 interpreter-like walker that counts hint operators."""

    def __init__(self) -> None:
        self.hstem_count = 0
        self.vstem_count = 0
        self.hstemhm_count = 0
        self.vstemhm_count = 0
        self.hintmask_count = 0
        self.cntrmask_count = 0

    def analyze_charstring(self, data: bytes) -> None:
        self._walk_charstring(data)

    def _walk_charstring(self, data: bytes) -> None:
        pos = 0
        size = len(data)

        while pos < size:
            b0 = data[pos]
            pos += 1

            if b0 == 1:
                self.hstem_count += 1
            elif b0 == 3:
                self.vstem_count += 1
            elif b0 == 18:
                self.hstemhm_count += 1
            elif b0 == 23:
                self.vstemhm_count += 1
            elif b0 == 19:
                self.hintmask_count += 1
                pos = self._skip_hintmask(data, pos)
            elif b0 == 20:
                self.cntrmask_count += 1
                pos = self._skip_hintmask(data, pos)
            elif b0 == 11:
                return
            elif b0 == 14:
                return

            if b0 == 28:
                pos += 2
            elif b0 == 255:
                pos += 4
            elif 247 <= b0 <= 250:
                pos += 1
            elif 251 <= b0 <= 254:
                pos += 1

    def _skip_hintmask(self, data: bytes, pos: int) -> int:
        return pos


def analyze_private_dict(font: CffFont) -> HintAnalysis:
    """Analyze hinting parameters from a CFF or CFF2 font's Private Dict.

    Args:
        font: CffFont or Cff2Font instance

    Returns:
        HintAnalysis with all hinting parameters and operator counts
    """
    from aspose_font.cff.font import CffFont as CffFontType

    if isinstance(font, CffFontType):
        font_type = "CFF"
    else:
        font_type = "CFF2"

    private_dict = font.private_dict

    counter = _HintCounter()

    num_glyphs = font.num_glyphs
    for i in range(num_glyphs):
        try:
            charstring = font.charstrings[i]
            counter.analyze_charstring(charstring)
        except (IndexError, TypeError):
            continue

    total_stem_count = (
        counter.hstem_count * 2
        + counter.vstem_count * 2
        + counter.hstemhm_count * 2
        + counter.vstemhm_count * 2
    )

    blue_values_aligned = _check_blue_values_aligned(private_dict.blue_values)

    return HintAnalysis(
        font_name=font.font_name or "",
        font_type=font_type,
        num_glyphs=num_glyphs,
        std_hw=private_dict.std_hw,
        std_vw=private_dict.std_vw,
        blue_values=private_dict.blue_values,
        other_blues=private_dict.other_blues,
        stem_snap_h=private_dict.stem_snap_h,
        stem_snap_v=private_dict.stem_snap_v,
        blue_scale=private_dict.blue_scale,
        blue_shift=private_dict.blue_shift,
        hstem_count=counter.hstem_count,
        vstem_count=counter.vstem_count,
        hstemhm_count=counter.hstemhm_count,
        vstemhm_count=counter.vstemhm_count,
        hintmask_count=counter.hintmask_count,
        cntrmask_count=counter.cntrmask_count,
        total_stem_count=total_stem_count,
        has_blue_values=len(private_dict.blue_values) > 0,
        has_other_blues=len(private_dict.other_blues) > 0,
        blue_values_aligned=blue_values_aligned,
    )


def _check_blue_values_aligned(blue_values: list[float]) -> bool | None:
    """Check if blue values are properly paired (even number, ascending pairs).

    Args:
        blue_values: List of blue value numbers (should be even count, paired as [val, val, ...])

    Returns:
        True if all pairs are properly ordered (first <= second), False if any pair is out of order,
        None if blue_values is empty or has odd count (incomplete data)
    """
    if len(blue_values) == 0:
        return None

    if len(blue_values) % 2 != 0:
        return None

    for i in range(0, len(blue_values), 2):
        if blue_values[i] > blue_values[i + 1]:
            return False

    return True
