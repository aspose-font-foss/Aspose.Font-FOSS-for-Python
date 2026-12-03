"""Performance regression test for animation export workflow (FONT-343)."""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from aspose_font import FontLoader
from aspose_font.animation import AnimationPreviewBuilder
from aspose_font.ttf.font import TtfFont


@pytest.fixture(scope="module")
def roboto_variable(testdata_dir: Path) -> TtfFont:
    """Load Roboto variable font for animation export testing."""
    font_path = testdata_dir / "Roboto-VariableFont_wdth,wght.ttf"
    font = FontLoader.open(str(font_path))
    assert isinstance(font, TtfFont)
    return font


def test_animation_export_performance(roboto_variable: TtfFont, tmp_path: Path) -> None:
    """Verify AnimationPreviewBuilder.build_export_package completes within CI threshold.

    This test enables CI to detect performance regressions in the animation export
    workflow. The measurement is repeated 3 times and uses the maximum to account for
    CI variance (following the pattern from test_fontqareporter_build_timing).

    Threshold: 1500ms (CI regression gate for full animation export)
    Baseline: ~1100-1200ms on local machine; CI runners may be slower with GC variance
    Repeats: 3 measurements, taking the maximum for stability

    Acceptance Criteria:
    1. Test measures elapsed time for full animation export
    2. Test repeats workflow 3 times and uses maximum for assertion
    3. Test asserts max time is ≤ 1500ms threshold
    4. Test passes on CI and local pytest runs
    """
    repeat_count = 3
    elapsed_list: list[float] = []

    for _ in range(repeat_count):
        start = time.perf_counter()

        package = AnimationPreviewBuilder.build_export_package(
            roboto_variable,
            axis_tag="wdth",
            start_val=75.0,
            end_val=100.0,
            frames=3,
            fps=10,
            text="Test",
            preset="standard",
        )

        output_dir = package.write_to(tmp_path)

        elapsed_ms = (time.perf_counter() - start) * 1000
        elapsed_list.append(elapsed_ms)

        assert output_dir.is_dir()
        assert (output_dir / package.animation.filename).exists()
        assert (output_dir / package.manifest_name).exists()

    max_elapsed_ms = max(elapsed_list)
    threshold_ms = 1500.0

    assert max_elapsed_ms <= threshold_ms, (
        f"Animation export performance degraded: {max_elapsed_ms:.1f}ms (max of {repeat_count} runs) "
        f"exceeds {threshold_ms}ms threshold. Individual runs: {[f'{e:.1f}ms' for e in elapsed_list]}."
    )
