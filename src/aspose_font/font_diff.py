"""Font file comparison engine for detecting table and glyph differences."""

from __future__ import annotations

import json
import tempfile
from dataclasses import dataclass
from pathlib import Path

from aspose_font._font_base import Font
from aspose_font.loader import FontLoader


@dataclass
class TableDifference:
    """Represents a change in a font table between two font files."""
    tag: str
    before_size: int | None
    after_size: int | None
    content_changed: bool

    def to_dict(self) -> dict[str, object]:
        return {
            "tag": self.tag,
            "before_size": self.before_size,
            "after_size": self.after_size,
            "content_changed": self.content_changed,
        }


@dataclass
class GlyphDifference:
    """Represents a change in a glyph's outline between two font files."""
    glyph_id: int
    glyph_name: str
    codepoints: list[int]
    commands_changed: bool
    advance_width_changed: bool

    def to_dict(self) -> dict[str, object]:
        return {
            "glyph_id": self.glyph_id,
            "glyph_name": self.glyph_name,
            "codepoints": self.codepoints,
            "commands_changed": self.commands_changed,
            "advance_width_changed": self.advance_width_changed,
        }


@dataclass
class FontDiffResult:
    """Result of comparing two font files."""
    tables_changed: list[TableDifference]
    glyphs_changed: list[GlyphDifference]
    stats: dict[str, object]

    def to_dict(self) -> dict[str, object]:
        return {
            "tables_changed": [t.to_dict() for t in self.tables_changed],
            "glyphs_changed": [g.to_dict() for g in self.glyphs_changed],
            "stats": self.stats,
        }

    def to_json(self, *, indent: int = 2, sort_keys: bool = True) -> str:
        return json.dumps(self.to_dict(), indent=indent, sort_keys=sort_keys)

    def write_json(
        self,
        target: str | Path,
        *,
        indent: int = 2,
        sort_keys: bool = True,
    ) -> None:
        Path(target).write_text(
            f"{self.to_json(indent=indent, sort_keys=sort_keys)}\n",
            encoding="utf-8",
        )


class FontDiff:
    """Font file comparison engine for table-level and glyph-level comparison."""

    @staticmethod
    def compare_fonts(
        old_path: str | Path,
        new_path: str | Path,
    ) -> FontDiffResult:
        """Compare two font files and return structural differences.

        Args:
            old_path: Path to the old font file
            new_path: Path to the new font file

        Returns:
            FontDiffResult containing tables_changed, glyphs_changed, and stats
        """
        old_font = FontLoader.open(old_path)
        new_font = FontLoader.open(new_path)

        old_tables = old_font.ttf_tables._raw
        new_tables = new_font.ttf_tables._raw

        all_tags = set(old_tables.keys()) | set(new_tables.keys())

        tables_changed: list[TableDifference] = []

        for tag in sorted(all_tags):
            old_data = old_tables.get(tag)
            new_data = new_tables.get(tag)

            before_size = len(old_data) if old_data is not None else None
            after_size = len(new_data) if new_data is not None else None

            content_changed = False
            if old_data is not None and new_data is not None:
                content_changed = old_data != new_data
            elif old_data is None:
                content_changed = True
            elif new_data is None:
                content_changed = True

            if before_size != after_size or content_changed:
                tables_changed.append(
                    TableDifference(
                        tag=tag,
                        before_size=before_size,
                        after_size=after_size,
                        content_changed=content_changed,
                    )
                )

        glyphs_changed: list[GlyphDifference] = []
        old_encoding = old_font.encoding
        new_encoding = new_font.encoding

        old_codepoints = set(old_encoding.get_all_codepoints())
        new_codepoints = set(new_encoding.get_all_codepoints())
        common_codepoints = old_codepoints & new_codepoints

        for codepoint in sorted(common_codepoints):
            try:
                old_gid = old_encoding.unicode_to_gid(codepoint)
                new_gid = new_encoding.unicode_to_gid(codepoint)

                old_glyph = old_font.glyph_accessor.get_glyph_by_id(old_gid)
                new_glyph = new_font.glyph_accessor.get_glyph_by_id(new_gid)

                if old_glyph is None and new_glyph is None:
                    continue

                glyph_changed = False
                commands_changed = False
                advance_width_changed = False

                if old_glyph is not None and new_glyph is not None:
                    old_path_glyph = old_glyph.path
                    new_path_glyph = new_glyph.path

                    if old_path_glyph is not None and new_path_glyph is not None:
                        old_commands = tuple(old_path_glyph)
                        new_commands = tuple(new_path_glyph)

                        if old_commands != new_commands:
                            commands_changed = True
                            glyph_changed = True
                    elif old_path_glyph is None and new_path_glyph is not None:
                        commands_changed = True
                        glyph_changed = True
                    elif old_path_glyph is not None and new_path_glyph is None:
                        commands_changed = True
                        glyph_changed = True

                    if old_glyph.advance_width != new_glyph.advance_width:
                        advance_width_changed = True
                        glyph_changed = True

                    if old_glyph.glyph_name != new_glyph.glyph_name:
                        glyph_changed = True
                else:
                    glyph_changed = True
                    commands_changed = True

                if glyph_changed:
                    codepoints_for_glyph = [codepoint]

                    glyphs_changed.append(
                        GlyphDifference(
                            glyph_id=int(old_gid) if old_gid else int(new_gid),
                            glyph_name=old_glyph.glyph_name if old_glyph else new_glyph.glyph_name if new_glyph else "unknown",
                            codepoints=codepoints_for_glyph,
                            commands_changed=commands_changed,
                            advance_width_changed=advance_width_changed,
                        )
                    )
            except Exception:
                continue

        return FontDiffResult(
            tables_changed=tables_changed,
            glyphs_changed=glyphs_changed,
            stats={
                "tables_total": len(all_tags),
                "tables_unchanged": len(all_tags) - len(tables_changed),
                "tables_changed": len(tables_changed),
                "glyphs_checked": len(common_codepoints),
                "glyphs_changed": len(glyphs_changed),
            },
        )


def write_diff_report(diff: FontDiffResult, out_path: str | Path) -> None:
    """Write a font diff result to a JSON file.

    Args:
        diff: The FontDiffResult to write
        out_path: Path where the JSON report will be written
    """
    Path(out_path).write_text(diff.to_json(), encoding="utf-8")


def generate_before_after_diff(
    old_font: Font,
    new_font: Font,
) -> dict[str, object]:
    """Generate a before/after diff summary for two font objects.

    Args:
        old_font: The "before" font object (unoptimized)
        new_font: The "after" font object (optimized)

    Returns:
        Dictionary with keys:
        - file_size_delta_bytes: int (new_size - old_size in bytes)
        - file_size_delta_percent: float (percentage change)
        - tables_total: int (total unique table tags)
        - tables_changed: int (number of changed tables)
        - tables_unchanged: int (number of unchanged tables)
        - glyphs_checked: int (common codepoints)
        - glyphs_changed: int (number of changed glyphs)

    Note: Returns the 'stats' dict from FontDiffResult for consistency.
    """
    old_bytes = old_font.to_bytes()
    new_bytes = new_font.to_bytes()

    old_path = None
    new_path = None

    try:
        with tempfile.NamedTemporaryFile(suffix=".ttf", delete=False) as old_tmp, \
                tempfile.NamedTemporaryFile(suffix=".ttf", delete=False) as new_tmp:
            old_tmp.write(old_bytes)
            new_tmp.write(new_bytes)
            old_path = old_tmp.name
            new_path = new_tmp.name

        result = FontDiff.compare_fonts(old_path, new_path)

        return {
            "file_size_delta_bytes": len(new_bytes) - len(old_bytes),
            "file_size_delta_percent": round(
                (len(new_bytes) - len(old_bytes)) / len(old_bytes) * 100, 2
            ) if old_bytes else 0.0,
            **result.stats,
        }
    finally:
        if old_path is not None:
            Path(old_path).unlink(missing_ok=True)
        if new_path is not None:
            Path(new_path).unlink(missing_ok=True)
