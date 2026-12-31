"""Pure-Python cmap Hygiene and Subtable Consistency Analyzer (FONT-692)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(slots=True)
class CmapHygieneIssue:
    """Represents a single hygiene issue found in cmap tables."""

    type: str
    subtable_index: int | None
    message: str
    codepoint: int | None = None
    second_subtable_index: int | None = None


class CmapHygieneAnalyzer:
    """Analyzer for OpenType cmap table hygiene issues.

    Detects:
    - Duplicate code points across all subtables
    - Unsorted code point entries within subtables
    - Overlapping code point ranges between subtables
    """

    def __init__(self) -> None:
        """Initialize analyzer."""

    def analyze(self, cmap_table: object) -> list[CmapHygieneIssue]:
        """Analyze cmap table for hygiene issues.

        Args:
            cmap_table: Object with 'subtables' attribute (list of CmapSubtable)
                       Expected: aspose_font.ttf.tables.cmap.CmapTable

        Returns:
            List of CmapHygieneIssue objects, sorted by type then message
        """
        subtables: list[Any] = getattr(cmap_table, "subtables", [])

        issues: list[CmapHygieneIssue] = []

        for i, subtable in enumerate(subtables):
            mapping = getattr(subtable, "_mapping", {})
            codepoints = list(mapping.keys())

            if not codepoints:
                continue

            if codepoints != sorted(codepoints):
                issues.append(
                    CmapHygieneIssue(
                        type="unsorted_entries",
                        subtable_index=i,
                        message=f"Subtable {i} has unsorted codepoint entries",
                    )
                )

        codepoint_to_subtables: dict[int, list[tuple[int, int]]] = {}
        for i, subtable in enumerate(subtables):
            mapping = getattr(subtable, "_mapping", {})
            for codepoint, gid in mapping.items():
                if codepoint not in codepoint_to_subtables:
                    codepoint_to_subtables[codepoint] = []
                codepoint_to_subtables[codepoint].append((i, gid))

        for codepoint, subtable_entries in codepoint_to_subtables.items():
            if len(subtable_entries) > 1:
                subtable_indices = sorted(set(idx for idx, _ in subtable_entries))
                if len(subtable_indices) > 1:
                    for j in range(1, len(subtable_indices)):
                        issues.append(
                            CmapHygieneIssue(
                                type="duplicate_codepoint",
                                subtable_index=subtable_indices[0],
                                message=f"Codepoint 0x{codepoint:04X} is mapped in multiple subtables",
                                codepoint=codepoint,
                                second_subtable_index=subtable_indices[j],
                            )
                        )

        all_subtable_codepoints: list[set[int]] = []
        for subtable in subtables:
            mapping = getattr(subtable, "_mapping", {})
            all_subtable_codepoints.append(set(mapping.keys()))

        for i in range(len(all_subtable_codepoints)):
            for j in range(i + 1, len(all_subtable_codepoints)):
                overlap = all_subtable_codepoints[i] & all_subtable_codepoints[j]
                for codepoint in sorted(overlap):
                    issues.append(
                        CmapHygieneIssue(
                            type="overlap",
                            subtable_index=i,
                            message=f"Codepoint 0x{codepoint:04X} overlaps between subtables {i} and {j}",
                            codepoint=codepoint,
                            second_subtable_index=j,
                        )
                    )

        issues.sort(key=lambda x: (x.type, x.message))

        return issues
