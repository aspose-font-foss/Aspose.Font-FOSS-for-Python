"""Pure-Python Optical Size and Fluid Typography CSS Generator (FONT-651)."""

from pathlib import Path

from aspose_font import FontLoader


def generate_optical_css(font_path: str, min_size: int, max_size: int) -> str:
    """Generate CSS @font-face rule with optical size and fluid typography support.

    Args:
        font_path: Path to font file (TTF/OTF/WOFF/WOFF2).
        min_size: Minimum font size in pixels for clamp expression.
        max_size: Maximum font size in pixels for clamp expression.

    Returns:
        CSS string with @font-face rule containing font-variation-settings for opsz
        and fluid font-size using clamp() expression.

    Raises:
        TypeError: If min_size or max_size are not integers.
        ValueError: If min_size > max_size or font lacks opsz axis.
        FileNotFoundError: If font_path does not exist.

    Example:
        >>> css = generate_optical_css("path/to/font.ttf", 16, 48)
        >>> assert 'font-variation-settings: "opsz" var(--opsz)' in css
        >>> assert 'clamp(16px' in css
        >>> assert '48px)' in css
    """
    if not isinstance(min_size, int):
        raise TypeError(f"min_size must be int, got {type(min_size).__name__}")
    if not isinstance(max_size, int):
        raise TypeError(f"max_size must be int, got {type(max_size).__name__}")
    if min_size <= 0:
        raise ValueError(f"min_size must be > 0, got {min_size}")
    if max_size <= 0:
        raise ValueError(f"max_size must be > 0, got {max_size}")
    if min_size > max_size:
        raise ValueError(f"min_size ({min_size}) must be <= max_size ({max_size})")

    font_file = Path(font_path)
    if not font_file.exists():
        raise FileNotFoundError(f"Font file not found: {font_path}")

    font = FontLoader.open(font_path)

    axis_tag = None
    font_name = font.font_name or "OpticalSizeFont"

    if hasattr(font, "variable_axes"):
        for ax in font.variable_axes:
            if hasattr(ax, "tag") and ax.tag == "opsz":
                axis_tag = ax.tag
                break

    if axis_tag is None:
        raise ValueError("Font does not contain an 'opsz' (optical size) axis")

    css_lines = [
        "@font-face {",
        f"  font-family: '{font_name}';",
        f"  src: url('./{font_file.name}') format('{font.font_type.name.lower()}');",
        '  font-variation-settings: "opsz" var(--opsz);',
        f"  font-size: clamp({min_size}px, 1rem + 2vw, {max_size}px);",
        "  font-optical-sizing: auto;",
        "}",
    ]

    return "\n".join(css_lines)
