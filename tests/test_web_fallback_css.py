"""Integration tests for WebFontOptimizer CLS Fallback CSS Override (FONT-662)."""

from __future__ import annotations

import json
from pathlib import Path

from aspose_font import TtfFont, WebFontOptimizer


class TestWebOptimizerFallbackCSS:
    """Integration tests for emit_fallback_css parameter."""

    def test_web_optimizer_emit_fallback_css_creates_file(
        self, roboto_static: TtfFont, tmp_path: Path
    ) -> None:
        """Verify fallback.css is created when emit_fallback_css=True."""
        package = WebFontOptimizer.build(
            roboto_static,
            source_path=Path("testdata/Fonts/Roboto-Regular.ttf"),
            emit_fallback_css=True,
            presets=("latin",),
            include_woff=False,
        )

        written = package.write_to(tmp_path)

        fallback_css_path = tmp_path / "fallback.css"
        assert fallback_css_path in written
        assert fallback_css_path.exists()

    def test_web_optimizer_emit_fallback_css_includes_metrics(
        self, roboto_static: TtfFont, tmp_path: Path
    ) -> None:
        """Verify CSS contains expected metrics."""
        package = WebFontOptimizer.build(
            roboto_static,
            source_path=Path("testdata/Fonts/Roboto-Regular.ttf"),
            emit_fallback_css=True,
            presets=("latin",),
            include_woff=False,
        )

        content = package.fallback_css_data
        assert content is not None
        assert "--font-ascent:" in content
        assert "--font-descent:" in content
        assert "--font-line-height:" in content
        assert "--font-cap-height:" in content
        assert "--font-x-height:" in content

    def test_web_optimizer_emit_fallback_css_includes_font_display_swap(
        self, roboto_static: TtfFont, tmp_path: Path
    ) -> None:
        """Verify CLS prevention metrics include font-display: swap and comment."""
        package = WebFontOptimizer.build(
            roboto_static,
            source_path=Path("testdata/Fonts/Roboto-Regular.ttf"),
            emit_fallback_css=True,
            presets=("latin",),
            include_woff=False,
        )

        assert package.fallback_metrics is not None
        assert package.fallback_metrics.get("font_display") == "swap"
        assert package.fallback_metrics.get("comment") == "CLS prevention"

        content = package.fallback_css_data
        assert content is not None
        assert "CLS prevention" in content
        assert ":root" in content

    def test_web_optimizer_emit_fallback_css_includes_manifest_entry(
        self, roboto_static: TtfFont, tmp_path: Path
    ) -> None:
        """Verify manifest contains fallback_metrics entry."""
        package = WebFontOptimizer.build(
            roboto_static,
            source_path=Path("testdata/Fonts/Roboto-Regular.ttf"),
            emit_fallback_css=True,
            presets=("latin",),
            include_woff=False,
        )

        assert "fallback_metrics" in package.manifest
        assert package.manifest["fallback_metrics"] == package.fallback_metrics

        manifest_path = tmp_path / "optimizer-manifest.json"
        manifest_path.write_text(json.dumps(package.manifest, indent=2), encoding="utf-8")

        manifest_data = json.loads(manifest_path.read_text(encoding="utf-8"))
        assert "fallback_metrics" in manifest_data
        assert manifest_data["fallback_metrics"]["font_display"] == "swap"

    def test_web_optimizer_emit_fallback_css_default_false(
        self, roboto_static: TtfFont, tmp_path: Path
    ) -> None:
        """Verify default behavior unchanged when emit_fallback_css=False."""
        package = WebFontOptimizer.build(
            roboto_static,
            source_path=Path("testdata/Fonts/Roboto-Regular.ttf"),
            presets=("latin",),
            include_woff=False,
        )

        assert package.fallback_css_data is None
        assert package.fallback_metrics is None

        written = package.write_to(tmp_path)

        fallback_css_path = tmp_path / "fallback.css"
        assert fallback_css_path not in written
        assert not fallback_css_path.exists()

        assert package.manifest.get("fallback_metrics") is None

    def test_web_optimizer_emit_fallback_css_with_custom_path(
        self, roboto_static: TtfFont, tmp_path: Path
    ) -> None:
        """Verify filename can be customized via fallback_css_filename."""
        package = WebFontOptimizer.build(
            roboto_static,
            source_path=Path("testdata/Fonts/Roboto-Regular.ttf"),
            emit_fallback_css=True,
            fallback_css_filename="custom-fallback.css",
            presets=("latin",),
            include_woff=False,
        )

        written = package.write_to(tmp_path)

        fallback_css_path = tmp_path / "custom-fallback.css"
        assert fallback_css_path in written
        assert fallback_css_path.exists()

        content = fallback_css_path.read_text(encoding="utf-8")
        assert "--font-ascent:" in content
