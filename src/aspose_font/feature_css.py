"""Pure-Python OpenType CSS Feature Utility Generator (FONT-683).

Generates CSS `font-feature-settings` declarations from OpenType feature tags.
Feature tags must be exactly 4 alphabetic characters (a-z, A-Z).
"""

from __future__ import annotations

from collections.abc import Mapping


def generate_feature_css(features: Mapping[str, int]) -> str:
    """Generate font-feature-settings CSS declaration from feature mapping.

    Args:
        features: Mapping of feature tag (4 alphabetic chars) to integer value.

    Returns:
        CSS declaration string: font-feature-settings: "tag" value, ...;

    Raises:
        ValueError: If any feature tag is invalid (not exactly 4 alphabetic chars)
                    or any value is not an integer.

    Example:
        >>> css = generate_feature_css({"liga": 1, "kern": 0})
        >>> assert css == 'font-feature-settings: "liga" 1, "kern" 0;'
        >>> css = generate_feature_css({"smcp": 1})
        >>> assert css == 'font-feature-settings: "smcp" 1;'
    """
    if not isinstance(features, Mapping):
        raise ValueError(f"features must be a Mapping, got {type(features).__name__}")

    if len(features) == 0:
        return "font-feature-settings: ;"

    parts: list[str] = []
    for tag, value in features.items():
        _validate_feature_tag(tag)
        _validate_feature_value(value)
        parts.append(f'"{tag}" {value}')

    return "font-feature-settings: " + ", ".join(parts) + ";"


def _validate_feature_tag(tag: str) -> None:
    """Validate that feature tag is exactly 4 alphabetic characters.

    Args:
        tag: The feature tag string to validate.

    Raises:
        ValueError: If tag is not exactly 4 alphabetic characters.
    """
    if not isinstance(tag, str):
        raise ValueError(f"feature tag must be a string, got {type(tag).__name__}")

    if len(tag) != 4:
        raise ValueError(
            f"feature tag must be exactly 4 characters, got {len(tag)}: '{tag}'"
        )

    if not tag.isalpha():
        raise ValueError(
            f"feature tag must contain only alphabetic characters, got: '{tag}'"
        )


def _validate_feature_value(value: int) -> None:
    """Validate that feature value is an integer.

    Args:
        value: The feature value to validate.

    Raises:
        ValueError: If value is not an integer type (excluding bool).
    """
    if isinstance(value, bool):
        raise ValueError(
            "feature value must be an integer, got bool (use int instead)"
        )

    if not isinstance(value, int):
        raise ValueError(
            f"feature value must be an integer, got {type(value).__name__}: {value}"
        )
