"""Tests for Pure-Python cmap Subtable Inspector & Remapper Engine (FONT-590)."""
from __future__ import annotations

from pathlib import Path

import pytest

from aspose_font import FontLoader
from aspose_font._exceptions import FontParseException
from aspose_font.cmap_editor import CmapEditor, SubtableInfo

FIXTURE_ROBOTO = Path(__file__).resolve().parent.parent / "testdata" / "Roboto-VariableFont_wdth,wght.ttf"


class TestCmapEditorInspect:
    """Tests for CmapEditor.inspect()."""

    def test_inspect_returns_list_of_subtables(self) -> None:
        """Verify inspect returns list of SubtableInfo objects."""
        font = FontLoader.open(FIXTURE_ROBOTO)

        result = CmapEditor.inspect(font)

        assert isinstance(result, list)
        for item in result:
            assert isinstance(item, SubtableInfo)

    def test_inspect_platform_encoding_format(self) -> None:
        """Check all required fields are present in subtable info."""
        font = FontLoader.open(FIXTURE_ROBOTO)

        result = CmapEditor.inspect(font)

        assert len(result) > 0
        for info in result:
            assert isinstance(info.platform_id, int)
            assert isinstance(info.encoding_id, int)
            assert isinstance(info.format, int)
            assert isinstance(info.glyph_count, int)
            assert isinstance(info.codepoints, list)

    def test_inspect_glyph_count_and_codepoints(self) -> None:
        """Verify counts match actual mapping."""
        font = FontLoader.open(FIXTURE_ROBOTO)

        result = CmapEditor.inspect(font)

        assert len(result) > 0
        for info in result:
            assert info.glyph_count > 0
            assert len(info.codepoints) > 0
            assert info.codepoints == sorted(info.codepoints)

    def test_inspect_no_cmap_raises(self) -> None:
        """Create font without cmap, verify FontParseException."""
        font = FontLoader.open(FIXTURE_ROBOTO)

        font.ttf_tables._raw.pop("cmap", None)
        font.ttf_tables.cmap = None

        with pytest.raises(FontParseException, match="no cmap table"):
            CmapEditor.inspect(font)


class TestCmapEditorRemap:
    """Tests for CmapEditor.remap()."""

    def test_remap_adds_new_mapping(self) -> None:
        """Add mapping for unused codepoint, verify via encoding.unicode_to_gid."""
        font = FontLoader.open(FIXTURE_ROBOTO)

        cmap_before = CmapEditor.inspect(font)
        total_codepoints_before = sum(len(info.codepoints) for info in cmap_before)

        unused_codepoint = 0xE001
        target_gid = 5

        CmapEditor.remap(font, {unused_codepoint: target_gid})

        cmap_after = CmapEditor.inspect(font)
        total_codepoints_after = sum(len(info.codepoints) for info in cmap_after)

        assert total_codepoints_after == total_codepoints_before + 1
        assert font.encoding.unicode_to_gid(unused_codepoint) == target_gid

    def test_remap_updates_existing_mapping(self) -> None:
        """Change existing codepoint→GID mapping."""
        font = FontLoader.open(FIXTURE_ROBOTO)

        cmap_before = CmapEditor.inspect(font)
        original_gid = None
        for info in cmap_before:
            if info.codepoints:
                gid_value = font.encoding.unicode_to_gid(info.codepoints[0])
                if gid_value is not None:
                    original_gid = int(gid_value)
                    break

        if original_gid is None:
            pytest.skip("Could not find existing mapping to modify")

        new_gid = original_gid + 1 if original_gid + 1 < font.num_glyphs else original_gid

        first_codepoint = cmap_before[0].codepoints[0] if cmap_before[0].codepoints else 0xE001
        CmapEditor.remap(font, {first_codepoint: new_gid})

        result_gid = font.encoding.unicode_to_gid(first_codepoint)
        assert result_gid is not None
        assert int(result_gid) == new_gid

    def test_remap_preserves_other_subtables(self) -> None:
        """Ensure non-best subtables unchanged."""
        font = FontLoader.open(FIXTURE_ROBOTO)

        cmap_before = CmapEditor.inspect(font)
        best_subtable_before = font.ttf_tables.cmap.best_subtable()
        other_subtables_before = [s for s in font.ttf_tables.cmap.subtables if s is not best_subtable_before]

        CmapEditor.remap(font, {0xE001: 5})

        cmap_after = CmapEditor.inspect(font)
        best_subtable_after = font.ttf_tables.cmap.best_subtable()

        assert len(cmap_before) == len(cmap_after)
        assert len(other_subtables_before) == len([
            s for s in font.ttf_tables.cmap.subtables if s is not best_subtable_after
        ])

    def test_remap_multiple_mappings(self) -> None:
        """Test batch update with dict of multiple entries."""
        font = FontLoader.open(FIXTURE_ROBOTO)

        mappings = {
            0xE001: 5,
            0xE002: 10,
            0xE003: 15,
        }

        CmapEditor.remap(font, mappings)

        for codepoint, target_gid in mappings.items():
            assert font.encoding.unicode_to_gid(codepoint) == target_gid

    def test_remap_no_cmap_raises(self) -> None:
        """Verify FontParseException when font has no cmap."""
        font = FontLoader.open(FIXTURE_ROBOTO)

        font.ttf_tables._raw.pop("cmap", None)
        font.ttf_tables.cmap = None

        with pytest.raises(FontParseException, match="no cmap table"):
            CmapEditor.remap(font, {0xE001: 5})


class TestCmapEditorStripLegacy:
    """Tests for CmapEditor.strip_legacy_subtables()."""

    def test_strip_removes_non_unicode_subtables(self) -> None:
        """Create test font with mixed subtables."""
        font = FontLoader.open(FIXTURE_ROBOTO)

        cmap_before = CmapEditor.inspect(font)

        CmapEditor.strip_legacy_subtables(font)

        cmap_after = CmapEditor.inspect(font)

        assert len(cmap_after) <= len(cmap_before)
        assert all(info.platform_id == 3 for info in cmap_after)

    def test_strip_keeps_windows_unicode(self) -> None:
        """Verify platform_id=3 subtables remain."""
        font = FontLoader.open(FIXTURE_ROBOTO)

        CmapEditor.strip_legacy_subtables(font)

        cmap_after = CmapEditor.inspect(font)

        for info in cmap_after:
            assert info.platform_id == 3
            assert info.encoding_id in {0, 1, 10}

    def test_strip_with_no_windows_raises(self) -> None:
        """Font has only Mac subtables → expect exception."""
        font = FontLoader.open(FIXTURE_ROBOTO)

        original_subtables = font.ttf_tables.cmap.subtables
        windows_subtables = [
            s for s in original_subtables if s.platform_id == 3 and s.encoding_id in {0, 1, 10}
        ]

        if len(windows_subtables) == len(original_subtables):
            pytest.skip("Roboto has only Windows Unicode subtables; cannot test stripping all Windows")

        font.ttf_tables.cmap.subtables = [
            s for s in original_subtables if s.platform_id != 3 or s.encoding_id not in {0, 1, 10}
        ]

        with pytest.raises(FontParseException, match="Stripping would remove all subtables"):
            CmapEditor.strip_legacy_subtables(font)


class TestCmapEditorEdgeCases:
    """Edge case tests."""

    def test_remap_empty_mapping_noop(self) -> None:
        """Empty dict should not modify anything."""
        font = FontLoader.open(FIXTURE_ROBOTO)

        cmap_before = CmapEditor.inspect(font)
        codepoints_before = [cp for info in cmap_before for cp in info.codepoints]

        CmapEditor.remap(font, {})

        cmap_after = CmapEditor.inspect(font)
        codepoints_after = [cp for info in cmap_after for cp in info.codepoints]

        assert codepoints_before == codepoints_after

    def test_inspect_cff_font(self) -> None:
        """CFF fonts typically don't have cmap table; verify appropriate error."""
        from pathlib import Path
        cff_path = Path(__file__).resolve().parent.parent / "testdata" / "OpenSans-Regular.cff"

        font = FontLoader.open(str(cff_path))

        with pytest.raises(FontParseException, match="no cmap table"):
            CmapEditor.inspect(font)

    def test_inspect_sorts_codepoints(self) -> None:
        """Verify codepoints are returned sorted."""
        font = FontLoader.open(FIXTURE_ROBOTO)

        result = CmapEditor.inspect(font)

        for info in result:
            assert info.codepoints == sorted(info.codepoints)

    def test_remap_preserves_existing_codepoints(self) -> None:
        """Existing codepoints not in mappings remain unchanged."""
        font = FontLoader.open(FIXTURE_ROBOTO)

        cmap_before = CmapEditor.inspect(font)
        codepoints_before = set(cp for info in cmap_before for cp in info.codepoints)

        new_mappings = {0xE001: 5, 0xE002: 10}
        CmapEditor.remap(font, new_mappings)

        cmap_after = CmapEditor.inspect(font)
        codepoints_after = set(cp for info in cmap_after for cp in info.codepoints)

        assert codepoints_before.issubset(codepoints_after)
        assert len(codepoints_after) == len(codepoints_before) + len(new_mappings)
