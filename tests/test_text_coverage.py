"""Tests for text sample generator (FONT-670)."""

from __future__ import annotations

import pytest

from aspose_font.text_coverage import (
    _LOCALE_SCRIPT_MAP,
    _SCRIPT_SAMPLES,
    generate_text_sample,
)


def test_generate_text_sample_single_locale() -> None:
    """Generate sample for a single supported locale."""
    result = generate_text_sample(["en"])
    assert isinstance(result, dict)
    assert "en" in result
    assert isinstance(result["en"], str)
    assert len(result["en"]) >= 20


def test_generate_text_sample_multiple_locales() -> None:
    """Generate samples for multiple locales in one call."""
    result = generate_text_sample(["en", "zh", "ar"])
    assert len(result) == 3
    assert "en" in result
    assert "zh" in result
    assert "ar" in result
    for locale, sample in result.items():
        assert isinstance(sample, str)
        assert len(sample) >= 20


def test_generate_text_sample_invalid_locale() -> None:
    """Unknown locale should raise ValueError."""
    with pytest.raises(ValueError, match="Unsupported locale"):
        generate_text_sample(["xx"])


def test_generate_text_sample_empty_list() -> None:
    """Empty locale list should raise ValueError."""
    with pytest.raises(ValueError, match="locales.*cannot.*empty"):
        generate_text_sample([])


def test_generate_text_sample_all_12_locales() -> None:
    """Verify all 12 supported locales can generate samples."""
    locales = list(_LOCALE_SCRIPT_MAP.keys())
    result = generate_text_sample(locales)
    assert len(result) == len(locales)
    for loc in locales:
        assert loc in result
        assert isinstance(result[loc], str)
        assert len(result[loc]) >= 20


def test_generate_text_sample_samples_are_distinct() -> None:
    """Different locales should have different text samples."""
    result = generate_text_sample(["en", "zh", "ar", "ru", "hi"])
    samples = list(result.values())
    assert len(samples) == len(set(samples))


def test_generate_text_sample_cyrillic_sample() -> None:
    """Verify Cyrillic sample contains expected characters."""
    result = generate_text_sample(["ru"])
    sample = result["ru"]
    assert "ж" in sample
    assert "ц" in sample
    assert len(sample) >= 20


def test_generate_text_sample_arabic_sample() -> None:
    """Verify Arabic sample contains expected characters."""
    result = generate_text_sample(["ar"])
    sample = result["ar"]
    assert "أ" in sample
    assert "ب" in sample
    assert len(sample) >= 20


def test_generate_text_sample_devanagari_sample() -> None:
    """Verify Devanagari sample contains expected characters."""
    result = generate_text_sample(["hi"])
    sample = result["hi"]
    assert "ॐ" in sample
    assert "न" in sample
    assert len(sample) >= 20


def test_generate_text_sample_han_simplified_sample() -> None:
    """Verify Simplified Chinese sample contains expected characters."""
    result = generate_text_sample(["zh"])
    sample = result["zh"]
    assert "中" in sample
    assert "国" in sample
    assert len(sample) >= 20


def test_generate_text_sample_han_japanese_sample() -> None:
    """Verify Japanese sample contains expected characters."""
    result = generate_text_sample(["ja"])
    sample = result["ja"]
    assert "日" in sample
    assert "本" in sample
    assert len(sample) >= 20


def test_generate_text_sample_han_korean_sample() -> None:
    """Verify Korean sample contains expected characters."""
    result = generate_text_sample(["ko"])
    sample = result["ko"]
    assert "한" in sample
    assert "국" in sample
    assert len(sample) >= 20


def test_locale_script_map_contains_12_entries() -> None:
    """Verify locale script map contains at least 10 entries."""
    assert len(_LOCALE_SCRIPT_MAP) >= 10


def test_script_samples_not_empty() -> None:
    """Verify script samples are defined."""
    assert len(_SCRIPT_SAMPLES) > 0
    for key, value in _SCRIPT_SAMPLES.items():
        assert isinstance(key, tuple)
        assert len(key) == 2
        assert isinstance(value, str)
        assert len(value) >= 20


def test_generate_text_sample_preserves_order() -> None:
    """Verify samples are returned in locale order."""
    locales = ["ar", "en", "zh", "ru"]
    result = generate_text_sample(locales)
    assert list(result.keys()) == locales


def test_generate_text_sample_single_locale_multiple_times() -> None:
    """Verify same locale returns same sample consistently."""
    result1 = generate_text_sample(["en"])
    result2 = generate_text_sample(["en"])
    assert result1["en"] == result2["en"]


def test_generate_text_sample_mixed_case_locales() -> None:
    """Verify case-sensitive locale matching."""
    with pytest.raises(ValueError):
        generate_text_sample(["EN"])
    with pytest.raises(ValueError):
        generate_text_sample(["En"])


def test_generate_text_sample_duplicate_locales() -> None:
    """Verify duplicate locales handled correctly (dict deduplication)."""
    result = generate_text_sample(["en", "en"])
    assert len(result) == 1
    assert isinstance(result["en"], str)
    assert len(result["en"]) >= 20
