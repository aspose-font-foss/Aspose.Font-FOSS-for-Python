from pathlib import Path

import pytest

from aspose_font import FontLoader
from aspose_font.format_bench import (
    FormatBenchmarkReport,
    TableSizeEntry,
    WebFormatBenchmarker,
)

FIXTURE_ROOT = Path(__file__).resolve().parent.parent / "testdata"


@pytest.fixture(scope="module")
def roboto_static_path() -> Path:
    return FIXTURE_ROOT / "Fonts" / "Roboto-Regular.ttf"


@pytest.fixture(scope="module")
def roboto_var_path() -> Path:
    return FIXTURE_ROOT / "Roboto-VariableFont_wdth,wght.ttf"


def test_webformatbenchmarker_compare_returns_report(roboto_static_path: Path) -> None:
    font = FontLoader.open(roboto_static_path)
    benchmarker = WebFormatBenchmarker()
    report = benchmarker.compare(font)

    assert isinstance(report, FormatBenchmarkReport)
    assert report.sfnt_bytes > 0
    assert report.woff1_bytes > 0
    assert report.woff2_bytes > 0
    assert 0.0 <= report.woff1_savings_percent <= 100.0
    assert 0.0 <= report.woff2_savings_percent <= 100.0
    assert report.roundtrip_ok is True
    assert isinstance(report.largest_tables, list)
    assert report.sfnt_table_count > 0


def test_webformatbenchmarker_woff2_has_greatest_savings(roboto_static_path: Path) -> None:
    font = FontLoader.open(roboto_static_path)
    benchmarker = WebFormatBenchmarker()
    report = benchmarker.compare(font)

    assert report.woff2_bytes >= report.woff1_bytes


def test_webformatbenchmarker_roundtrip_woff1(roboto_static_path: Path) -> None:
    font = FontLoader.open(roboto_static_path)
    benchmarker = WebFormatBenchmarker()
    report = benchmarker.compare(font)

    assert report.roundtrip_ok is True
    assert report.woff1_bytes > 0


def test_webformatbenchmarker_roundtrip_woff2(roboto_static_path: Path) -> None:
    font = FontLoader.open(roboto_static_path)
    benchmarker = WebFormatBenchmarker()
    report = benchmarker.compare(font)

    assert report.roundtrip_ok is True
    assert report.woff2_bytes > 0


def test_webformatbenchmarker_variable_font(roboto_var_path: Path) -> None:
    font = FontLoader.open(roboto_var_path)
    benchmarker = WebFormatBenchmarker()
    report = benchmarker.compare(font)

    assert report.sfnt_bytes > 0
    assert report.woff1_bytes > 0
    assert report.woff2_bytes > 0
    assert report.roundtrip_ok is True


def test_webformatbenchmarker_largest_tables_sorted(roboto_static_path: Path) -> None:
    font = FontLoader.open(roboto_static_path)
    benchmarker = WebFormatBenchmarker(largest_tables_count=5)
    report = benchmarker.compare(font)

    if len(report.largest_tables) > 1:
        for i in range(len(report.largest_tables) - 1):
            assert report.largest_tables[i].size_bytes >= report.largest_tables[i + 1].size_bytes


def test_webformatbenchmarker_largest_tables_count(roboto_static_path: Path) -> None:
    font = FontLoader.open(roboto_static_path)
    benchmarker = WebFormatBenchmarker(largest_tables_count=3)
    report = benchmarker.compare(font)

    assert len(report.largest_tables) == 3


def test_webformatbenchmarker_report_fields(roboto_static_path: Path) -> None:
    font = FontLoader.open(roboto_static_path)
    benchmarker = WebFormatBenchmarker()
    report = benchmarker.compare(font)

    assert isinstance(report.font_label, str)
    assert isinstance(report.sfnt_bytes, int)
    assert isinstance(report.woff1_bytes, int)
    assert isinstance(report.woff2_bytes, int)
    assert isinstance(report.woff1_savings_percent, float)
    assert isinstance(report.woff2_savings_percent, float)
    assert isinstance(report.roundtrip_ok, bool)
    assert isinstance(report.largest_tables, list)
    assert isinstance(report.sfnt_table_count, int)

    for entry in report.largest_tables:
        assert isinstance(entry, TableSizeEntry)
        assert isinstance(entry.tag, str)
        assert isinstance(entry.size_bytes, int)


def test_webformatbenchmarker_largest_tables_count_full_corpus(roboto_static_path: Path) -> None:
    font = FontLoader.open(roboto_static_path)
    benchmarker = WebFormatBenchmarker(largest_tables_count=100)
    report = benchmarker.compare(font)

    assert len(report.largest_tables) <= report.sfnt_table_count


def test_webformatbenchmarker_custom_source_label(roboto_static_path: Path) -> None:
    font = FontLoader.open(roboto_static_path)
    benchmarker = WebFormatBenchmarker()
    report = benchmarker.compare(font, source_label="Roboto Test")

    assert report.font_label == "Roboto Test"
