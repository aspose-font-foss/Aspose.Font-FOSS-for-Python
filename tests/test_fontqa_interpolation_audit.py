"""Tests for interpolation audit in FontQaReporter."""

from pathlib import Path

import pytest

from aspose_font import FontLoader, TtfFont
from aspose_font.qa import FontQaReporter


def _testdata_dir() -> Path:
    return Path(__file__).resolve().parents[1] / "testdata"


@pytest.fixture
def roboto_path() -> Path:
    return _testdata_dir() / "Roboto-VariableFont_wdth,wght.ttf"


@pytest.fixture
def roboto(roboto_path: Path) -> TtfFont:
    font = FontLoader.open(str(roboto_path))
    assert isinstance(font, TtfFont)
    return font


def test_interpolation_issues_returns_list(roboto: TtfFont) -> None:
    """Verify _check_interpolation_issues returns a list."""
    result = FontQaReporter._check_interpolation_issues(roboto)

    assert isinstance(result, list)


def test_interpolation_issues_empty_for_valid_font(roboto: TtfFont) -> None:
    """Verify font with valid instances returns empty list."""
    result = FontQaReporter._check_interpolation_issues(roboto)

    assert result == []


def test_interpolation_issues_detects_out_of_bounds(roboto: TtfFont) -> None:
    """Verify out-of-bounds coordinates are detected."""
    import copy

    from aspose_font.ttf.tables.fvar import AxisRecord, NamedInstance

    font_copy = copy.deepcopy(roboto)
    assert font_copy.is_variable
    assert font_copy.fvar is not None

    axes = [
        AxisRecord(tag="wght", min_value=100.0, default_value=400.0,
                  max_value=800.0, flags=0, name_id=256),
        AxisRecord(tag="wdth", min_value=75.0, default_value=100.0,
                  max_value=100.0, flags=0, name_id=257),
    ]

    instances = [
        NamedInstance(name_id=257, coordinates={"wght": 400.0, "wdth": 100.0}, postscript_name_id=None),
        NamedInstance(name_id=258, coordinates={"wght": 950.0, "wdth": 100.0}, postscript_name_id=None),
    ]

    font_copy.fvar.axes = axes
    font_copy.fvar.instances = instances
    font_copy._variable_axes_cache = None

    result = FontQaReporter._check_interpolation_issues(font_copy)

    assert len(result) == 1
    assert "wght=950.0" in result[0]
    assert "outside bounds" in result[0]


def test_interpolation_issues_empty_for_static_font() -> None:
    """Verify static font returns empty list."""
    static_paths = [
        _testdata_dir() / "Arial.pfa",
        _testdata_dir() / "OpenSans-Regular.pfb",
    ]

    for path in static_paths:
        if path.exists():
            font = FontLoader.open(str(path))
            result = FontQaReporter._check_interpolation_issues(font)
            assert result == []
            break


def test_interpolation_issues_in_qa_report(roboto: TtfFont) -> None:
    """Verify interpolation_issues appears in full QA report."""
    report = FontQaReporter.build(roboto)
    payload = report.payload

    assert "interpolation_issues" in payload
    assert isinstance(payload["interpolation_issues"], list)


def test_interpolation_issues_html_output(roboto: TtfFont, tmp_path: Path) -> None:
    """Verify interpolation_issues section appears in HTML output when there are issues."""
    import copy

    from aspose_font.ttf.tables.fvar import AxisRecord, NamedInstance

    font_copy = copy.deepcopy(roboto)
    assert font_copy.is_variable

    axes = [
        AxisRecord(tag="wght", min_value=100.0, default_value=400.0,
                  max_value=800.0, flags=0, name_id=256),
        AxisRecord(tag="wdth", min_value=75.0, default_value=100.0,
                  max_value=100.0, flags=0, name_id=257),
    ]

    instances = [
        NamedInstance(name_id=258, coordinates={"wght": 950.0, "wdth": 100.0}, postscript_name_id=None),
    ]

    font_copy.fvar.axes = axes
    font_copy.fvar.instances = instances
    font_copy._variable_axes_cache = None

    report = FontQaReporter.build(font_copy)
    html_path = report.write_html(tmp_path / "qa.html")
    html = html_path.read_text(encoding="utf-8")

    assert "Interpolation Audit" in html
    assert "Issue count" in html


def test_interpolation_issues_multiple_violations(roboto: TtfFont) -> None:
    """Verify multiple out-of-bounds coordinates are all detected."""
    import copy

    from aspose_font.ttf.tables.fvar import AxisRecord, NamedInstance

    font_copy = copy.deepcopy(roboto)
    assert font_copy.is_variable

    axes = [
        AxisRecord(tag="wght", min_value=100.0, default_value=400.0,
                  max_value=800.0, flags=0, name_id=256),
        AxisRecord(tag="wdth", min_value=75.0, default_value=100.0,
                  max_value=100.0, flags=0, name_id=257),
    ]

    instances = [
        NamedInstance(name_id=258, coordinates={"wght": 900.0, "wdth": 150.0}, postscript_name_id=None),
    ]

    font_copy.fvar.axes = axes
    font_copy.fvar.instances = instances
    font_copy._variable_axes_cache = None

    result = FontQaReporter._check_interpolation_issues(font_copy)

    assert len(result) == 2
    wght_found = any("wght=900.0" in msg for msg in result)
    wdth_found = any("wdth=150.0" in msg for msg in result)
    assert wght_found and wdth_found


def test_interpolation_issues_coordinate_at_boundary_accepted(roboto: TtfFont) -> None:
    """Verify coordinates at exact min/max bounds are accepted."""
    import copy

    from aspose_font.ttf.tables.fvar import AxisRecord, NamedInstance

    font_copy = copy.deepcopy(roboto)
    assert font_copy.is_variable

    axes = [
        AxisRecord(tag="wght", min_value=100.0, default_value=400.0,
                  max_value=900.0, flags=0, name_id=256),
    ]

    instances = [
        NamedInstance(name_id=257, coordinates={"wght": 100.0}, postscript_name_id=None),
        NamedInstance(name_id=258, coordinates={"wght": 900.0}, postscript_name_id=None),
    ]

    font_copy.fvar.axes = axes
    font_copy.fvar.instances = instances
    font_copy._variable_axes_cache = None

    result = FontQaReporter._check_interpolation_issues(font_copy)

    assert result == []
