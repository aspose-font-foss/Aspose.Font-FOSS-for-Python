"""Glyph contact sheet generator for SVG preview grids."""

from __future__ import annotations

import html
import math
from typing import Sequence


def generate_contact_sheet(
    glyph_names: Sequence[str], columns: int = 10, as_html: bool = False
) -> str:
    """Generate an SVG contact sheet grid for glyph names.

    Creates a grid of 50×50 px cells, each containing a placeholder rect
    and a text label with the glyph name.

    Args:
        glyph_names: Non-empty sequence of glyph identifier strings.
        columns: Number of columns in the grid (default 10).
        as_html: If True, wrap SVG in minimal HTML document.

    Returns:
        SVG string or HTML string with embedded SVG.

    Raises:
        ValueError: If glyph_names is empty or contains non-string items.
    """
    if not glyph_names:
        raise ValueError("glyph_names must be a non-empty sequence")

    for name in glyph_names:
        if not isinstance(name, str):
            raise ValueError(
                f"All glyph names must be strings; found {type(name).__name__}"
            )

    cell_size = 50
    num_glyphs = len(glyph_names)
    rows = math.ceil(num_glyphs / columns)
    svg_width = columns * cell_size
    svg_height = rows * cell_size

    svg_elements: list[str] = []

    for index, name in enumerate(glyph_names):
        row = index // columns
        col = index % columns
        x = col * cell_size
        y = row * cell_size

        svg_elements.append(
            f'  <rect x="{x}" y="{y}" width="{cell_size}" '
            f'height="{cell_size}" fill="#e0e0e0"/>'
        )
        svg_elements.append(
            f'  <text x="{x + cell_size // 2}" y="{y + cell_size // 2}" '
            f'text-anchor="middle" dominant-baseline="middle" '
            f'font-family="sans-serif" font-size="10">{html.escape(name)}</text>'
        )

    svg_lines = [
        (
            f'<svg width="{svg_width}" height="{svg_height}" '
            f'viewBox="0 0 {svg_width} {svg_height}" '
            f'xmlns="http://www.w3.org/2000/svg">'
        ),
    ]
    svg_lines.extend(svg_elements)
    svg_lines.append("</svg>")

    svg_content = "\n".join(svg_lines)

    if as_html:
        html_lines = [
            "<html>",
            "<head>",
            '<meta charset="utf-8">',
            "<title>Glyph Contact Sheet</title>",
            "</head>",
            "<body>",
            svg_content,
            "</body>",
            "</html>",
        ]
        return "\n".join(html_lines)

    return svg_content
