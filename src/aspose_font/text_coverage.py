"""Text sample generator for locale/script coverage (FONT-670)."""

from __future__ import annotations

from types import MappingProxyType
from typing import Dict, List

from aspose_font._font_base import Font

_LOCALE_SCRIPT_MAP = MappingProxyType({
    "en": ("latin", "Standard"),
    "en-US": ("latin", "Standard"),
    "en-GB": ("latin", "Standard"),
    "de": ("latin", "Standard"),
    "fr": ("latin", "Standard"),
    "es": ("latin", "Standard"),
    "ru": ("cyrillic", "Standard"),
    "zh": ("han", "Simplified"),
    "ja": ("han", "Japanese"),
    "ko": ("han", "Korean"),
    "ar": ("arabic", "Standard"),
    "hi": ("devanagari", "Standard"),
})

_SCRIPT_SAMPLES = MappingProxyType({
    ("latin", "Standard"): (
        "The quick brown fox jumps over the lazy dog. "
        "0123456789 !@#$%^&*()"
    ),
    ("cyrillic", "Standard"): (
        "В чащах юга жил бы цитрус? Да, но фальшивый экземпляр! "
        "0123456789"
    ),
    ("arabic", "Standard"): (
        "أبجد هوز حطي كلمن سعفص قرشت ثخذ ضظغ "
        "0123456789"
    ),
    ("devanagari", "Standard"): (
        "ॐ नमः शिवाय असतो मा सदगमय (Om Namah Shivaya) "
        "0123456789"
    ),
    ("han", "Simplified"): (
        "中国的首都是北京。孔子是伟大的思想家和教育家。 "
        "0123456789"
    ),
    ("han", "Japanese"): (
        "日本の首都は東京です。太郎は学生です。 "
        "0123456789"
    ),
    ("han", "Korean"): (
        "한국의 수도는 서울입니다. 박정희는 대통령이었습니다. "
        "0123456789"
    ),
})


def generate_text_sample(locales: List[str]) -> Dict[str, str]:
    """Generate representative text samples for specified locales.

    Args:
        locales: List of locale identifiers (e.g., "en", "zh", "ar").

    Returns:
        Dictionary mapping each locale to its representative text sample.

    Raises:
        ValueError: If any locale is unsupported or the list is empty.
    """
    if not locales:
        raise ValueError("locales list cannot be empty")

    for loc in locales:
        if loc not in _LOCALE_SCRIPT_MAP:
            raise ValueError(
                f"Unsupported locale: {loc!r}. Available locales: {', '.join(_LOCALE_SCRIPT_MAP)}"
            )

    result: Dict[str, str] = {}
    for loc in locales:
        script_family, style = _LOCALE_SCRIPT_MAP[loc]
        result[loc] = _SCRIPT_SAMPLES[(script_family, style)]

    return result


def verify_pre_subset_coverage(font: Font, locales: List[str]) -> bool:
    """Verify that all glyphs required for locale-specific text samples exist in the font.

    Args:
        font: Font object to check against.
        locales: List of locale identifiers (e.g., "en", "zh", "ar").

    Returns:
        True if all glyphs for the generated samples exist in the font; False otherwise.

    Raises:
        ValueError: If locales is empty or contains unsupported locales.
    """
    if not locales:
        raise ValueError("locales list cannot be empty")

    for loc in locales:
        if loc not in _LOCALE_SCRIPT_MAP:
            raise ValueError(
                f"Unsupported locale: {loc!r}. Available locales: {', '.join(_LOCALE_SCRIPT_MAP)}"
            )

    try:
        samples = generate_text_sample(locales)
    except ValueError:
        raise

    for sample_text in samples.values():
        for char in sample_text:
            codepoint = ord(char)
            try:
                gid = font.encoding.unicode_to_gid(codepoint)
                if gid is None or gid == 0:
                    return False
            except Exception:
                return False

    return True


__all__ = [
    "generate_text_sample",
    "verify_pre_subset_coverage",
    "_LOCALE_SCRIPT_MAP",
    "_SCRIPT_SAMPLES",
]
