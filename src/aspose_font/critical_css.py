"""Pure-Python critical web font CSS and preload snippet builder (FONT-695)."""

from __future__ import annotations

import html
from pathlib import Path

from aspose_font.converter import FontConverter
from aspose_font.loader import FontLoader
from aspose_font.serializer import TtfSerializer
from aspose_font.subsetter import FontSubsetter
from aspose_font.ttf.font import TtfFont
from aspose_font.woff.woff1 import WoffFont
from aspose_font.woff.woff2 import Woff2Font


def _determine_format(filename: str) -> str:
    """Determine font format from filename extension."""
    suffix = Path(filename).suffix.lower()
    formats = {
        ".woff2": "woff2",
        ".woff": "woff",
        ".ttf": "truetype",
        ".otf": "truetype",
        ".eot": "eot",
    }
    return formats.get(suffix, "truetype")


def generate_css(font_path: str, text: str, subset_format: str = "woff2") -> str:
    """Generate CSS @font-face for subsetted font containing only glyphs needed for text.

    Args:
        font_path: Path to source font file.
        text: Sample text to determine required glyphs.
        subset_format: Output format for subset (woff2, woff, or truetype).

    Returns:
        CSS @font-face string referencing the subset font.

    Raises:
        ValueError: If font cannot be loaded or subset_format is unsupported.

    Example:
        >>> css = generate_css("Roboto-Regular.ttf", "Hello World")
        >>> assert "@font-face" in css
    """
    supported_formats = ("woff2", "woff", "truetype")
    if subset_format not in supported_formats:
        raise ValueError(
            f"Unsupported subset_format '{subset_format}'. "
            f"Supported formats: {', '.join(supported_formats)}"
        )

    try:
        font = FontLoader.open(font_path)
    except Exception as exc:
        raise ValueError(f"Cannot load font from '{font_path}': {exc}") from exc

    subsetted = FontSubsetter.subset_by_text(font, text)

    try:
        if isinstance(subsetted, TtfFont):
            _ = TtfSerializer.serialize(subsetted)
        elif isinstance(subsetted, WoffFont):
            _ = FontConverter.convert(subsetted, "ttf").to_bytes()
        elif isinstance(subsetted, Woff2Font):
            _ = FontConverter.convert(subsetted, "ttf").to_bytes()
        elif hasattr(subsetted, "to_bytes"):
            _ = subsetted.to_bytes()
        else:
            _ = subsetted.to_bytes()
    except Exception as exc:
        raise ValueError(f"Cannot serialize subsetted font: {exc}") from exc

    if subset_format == "woff2":
        subset_filename = "subset-woff2.woff2"
    elif subset_format == "woff":
        subset_filename = "subset-woff.woff"
    else:
        subset_filename = f"subset.{subset_format}"
    src_url = f"url('./{subset_filename}')"
    format_val = f"format('{subset_format}')"

    family = font.font_family or "SubsettedFont"
    css = (
        f"@font-face {{\n"
        f"  font-family: '{family}';\n"
        f"  src: {src_url} {format_val};\n"
        "  font-display: swap;\n"
        "}"
    )

    return css


def generate_preload(font_path: str, as_type: str = "font", base_url: str = "/fonts/") -> str:
    """Generate HTML <link rel="preload"> tag for font file.

    Args:
        font_path: Path to font file (used to determine filename).
        as_type: Value for 'as' attribute (defaults to "font").
        base_url: URL prefix for font resource.

    Returns:
        HTML preload tag string.

    Example:
        >>> tag = generate_preload("Roboto-Regular.woff2")
        >>> assert 'rel="preload"' in tag
        >>> assert 'crossorigin="anonymous"' in tag
    """
    filename = Path(font_path).name
    href = base_url.rstrip("/") + "/" + filename.lstrip("/")

    tag = (
        f'<link rel="preload" '
        f'href="{html.escape(href, quote=True)}" '
        f'as="{html.escape(as_type, quote=True)}" '
        f'crossorigin="anonymous" />'
    )

    return tag
