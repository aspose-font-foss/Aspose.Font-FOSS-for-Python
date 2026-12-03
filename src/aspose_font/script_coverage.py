"""Unicode script and language support analyzer (FONT-578)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from aspose_font._font_base import Font
from aspose_font.subset_presets import codepoints_for_presets
from aspose_font.ttf.font import TtfFont

if TYPE_CHECKING:
    pass


@dataclass(frozen=True, slots=True)
class ScriptCoverage:
    """Coverage metrics for one Unicode script family."""

    script_family: str
    script_label: str
    codepoints_total: int
    codepoints_present: int
    percentage: float
    missing_codepoints: tuple[int, ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "script_family": self.script_family,
            "script_label": self.script_label,
            "codepoints_total": self.codepoints_total,
            "codepoints_present": self.codepoints_present,
            "percentage": self.percentage,
            "missing_codepoints": list(self.missing_codepoints),
        }


def analyze_script_coverage(font: Font) -> list[ScriptCoverage]:
    """Analyze font's Unicode script coverage.

    Args:
        font: The font to analyze.

    Returns:
        List of ScriptCoverage objects for each common script family.
    """
    script_families = (
        ("latin", "Latin"),
        ("latin-ext", "Latin Extended"),
        ("cyrillic", "Cyrillic"),
        ("greek", "Greek"),
        ("hebrew", "Hebrew"),
        ("arabic", "Arabic"),
        ("devanagari", "Devanagari"),
        ("thai", "Thai"),
    )

    results: list[ScriptCoverage] = []

    for script_family, script_label in script_families:
        try:
            codepoints = codepoints_for_presets(script_family)
        except ValueError:
            continue

        codepoints_total = len(codepoints)
        if codepoints_total == 0:
            continue

        covered_codepoints, missing_codepoints = _scan_codepoints(font, codepoints)
        codepoints_present = len(covered_codepoints)
        percentage = (codepoints_present / codepoints_total * 100) if codepoints_total > 0 else 0.0

        results.append(
            ScriptCoverage(
                script_family=script_family,
                script_label=script_label,
                codepoints_total=codepoints_total,
                codepoints_present=codepoints_present,
                percentage=percentage,
                missing_codepoints=tuple(sorted(missing_codepoints)),
            )
        )

    return results


def _scan_codepoints(
    font: Font,
    codepoints: set[int],
) -> tuple[tuple[int, ...], tuple[int, ...]]:
    covered: list[int] = []
    missing: list[int] = []

    try:
        available_codepoints = set(font.encoding.get_all_codepoints())
    except Exception:
        available_codepoints = None

    for cp in codepoints:
        if available_codepoints is not None and cp not in available_codepoints:
            missing.append(cp)
            continue

        try:
            gid = font.encoding.unicode_to_gid(cp)
            if gid is not None:
                if isinstance(font, TtfFont) and font.is_variable:
                    if 0 <= int(gid) < font.num_glyphs:
                        covered.append(cp)
                    else:
                        missing.append(cp)
                else:
                    if 0 <= int(gid) < font.num_glyphs:
                        covered.append(cp)
                    else:
                        missing.append(cp)
            else:
                missing.append(cp)
        except Exception:
            missing.append(cp)

    return tuple(sorted(covered)), tuple(sorted(missing))


__all__ = [
    "ScriptCoverage",
    "analyze_script_coverage",
]
