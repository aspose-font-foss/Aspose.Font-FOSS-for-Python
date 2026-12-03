"""Tests for FONT-605 WebFontOptimizer post-table stripping & telemetry."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from aspose_font import FontLoader
from aspose_font.ttf.font import TtfFont
from aspose_font.web import WebFontOptimizer


@pytest.fixture
def font_with_post_v3(tmp_path: Path) -> TtfFont:
    """Load Roboto font which has a post v3.0 table (already stripped)."""
    roboto_path = Path(__file__).resolve().parents[1] / "testdata" / "Roboto-VariableFont_wdth,wght.ttf"
    font = FontLoader.open(str(roboto_path))
    assert isinstance(font, TtfFont)
    assert font.ttf_tables.post is not None
    assert font.ttf_tables.post.version == 0x00030000
    assert font.ttf_tables.post.glyph_names is None
    return font


@pytest.fixture
def font_with_cff(tmp_path: Path):
    """Load OpenSans CFF font for testing non-TTF handling."""
    cff_path = Path(__file__).resolve().parents[1] / "testdata" / "OpenSans-Regular.cff"
    font = FontLoader.open(str(cff_path))
    return font


class TestWebFontOptimizerPostTelemetry:
    """Tests for post-stripping telemetry in WebFontOptimizer."""

    def test_post_strip_default_false_no_telemetry(self, font_with_post_v3: TtfFont) -> None:
        """When post_strip=False, post_telemetry should be None."""
        package = WebFontOptimizer.build(font_with_post_v3, post_strip=False)

        assert package.post_telemetry is None
        assert package.manifest.get("post_telemetry") is None

    def test_post_strip_true_records_telemetry_v30(self, font_with_post_v3: TtfFont) -> None:
        """When post_strip=True on v3.0 font, telemetry should report 0 bytes saved."""
        package = WebFontOptimizer.build(font_with_post_v3, post_strip=True)

        assert package.post_telemetry is not None
        assert isinstance(package.post_telemetry, dict)

        telemetry = package.post_telemetry

        assert "original_version" in telemetry
        assert telemetry["original_version"] == 0x00030000

        assert "new_version" in telemetry
        assert telemetry["new_version"] == 0x00030000

        assert "original_post_size" in telemetry
        assert isinstance(telemetry["original_post_size"], int)
        assert telemetry["original_post_size"] == 32

        assert "new_post_size" in telemetry
        assert telemetry["new_post_size"] == 32

        assert "bytes_saved" in telemetry
        assert isinstance(telemetry["bytes_saved"], int)
        assert telemetry["bytes_saved"] == 0

        assert "glyph_names_removed" in telemetry
        assert isinstance(telemetry["glyph_names_removed"], int)
        assert telemetry["glyph_names_removed"] == 0

        assert "note" in telemetry
        assert "Already version 3.0" in telemetry["note"]

        assert "post_telemetry" in package.manifest
        assert package.manifest["post_telemetry"] == telemetry

    def test_post_strip_applies_to_manifest(self, font_with_post_v3: TtfFont, tmp_path: Path) -> None:
        """post_telemetry should be written to optimizer-manifest.json."""
        package = WebFontOptimizer.build(font_with_post_v3, post_strip=True)

        output_dir = tmp_path / "output"
        output_dir.mkdir()
        package.write_to(output_dir)

        manifest_path = output_dir / "optimizer-manifest.json"
        assert manifest_path.exists()

        manifest_data = json.loads(manifest_path.read_text(encoding="utf-8"))
        assert "post_telemetry" in manifest_data

        telemetry = manifest_data["post_telemetry"]
        assert telemetry["original_version"] == 0x00030000
        assert telemetry["new_version"] == 0x00030000
        assert telemetry["bytes_saved"] == 0

    def test_post_strip_handles_v30_already(self, font_with_post_v3: TtfFont) -> None:
        """When font is already v3.0, telemetry should report 0 bytes saved."""
        package_v3 = WebFontOptimizer.build(font_with_post_v3, post_strip=True)
        assert package_v3.post_telemetry is not None
        assert package_v3.post_telemetry["bytes_saved"] == 0
        assert package_v3.post_telemetry["glyph_names_removed"] == 0
        assert package_v3.post_telemetry["original_version"] == 0x00030000

    def test_post_strip_not_supported_for_cff(self, font_with_cff) -> None:
        """post_strip should record note for CFF fonts in manifest applied_post_strip."""
        package = WebFontOptimizer.build(font_with_cff, post_strip=True)

        assert package.post_telemetry is None
        assert "applied_post_strip" in package.manifest
        applied = package.manifest["applied_post_strip"]
        assert isinstance(applied, list)
        assert len(applied) >= 1
        assert applied[0]["action"] in ("post_not_supported", "post_not_present")
        assert "note" in applied[0]

    def test_post_strip_manifest_contains_applied_actions(self, font_with_post_v3: TtfFont) -> None:
        """When post stripping, manifest should contain applied_post_strip."""
        package = WebFontOptimizer.build(font_with_post_v3, post_strip=True)

        assert "applied_post_strip" in package.manifest
        applied = package.manifest["applied_post_strip"]
        assert isinstance(applied, list)
        assert len(applied) >= 1
        assert applied[0]["action"] == "post_already_v30"
