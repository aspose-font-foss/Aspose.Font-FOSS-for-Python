"""Pure-Python Variable Font Axis Extreme Bounds Sampler.

Provides core logic for sampling extreme bounds of variable-font axes
and validating interpolation sanity across the designspace.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from aspose_font.ttf.tables.fvar import NamedInstance

if TYPE_CHECKING:
    from aspose_font.ttf.font import TtfFont


def sample_extreme_bounds(font: TtfFont) -> dict[str, tuple[float, float]]:
    """Extract min/max coordinate values for each axis from the font's FVAR table.

    Args:
        font: A TtfFont instance with a valid FVAR table (must be variable).

    Returns:
        Dictionary mapping axis tag (e.g., "wght", "wdth") to a tuple of
        (min_value, max_value) in coordinate space.

    Raises:
        ValueError: If font is not variable (no FVAR table).
    """
    if not font.is_variable:
        raise ValueError("Font is not variable (no FVAR table)")

    axes = font.axes
    return {ax.tag: (ax.min_value, ax.max_value) for ax in axes}


def validate_interpolation(font: TtfFont) -> list[str]:
    """Validate that all named instance coordinates lie within axis bounds.

    Args:
        font: A TtfFont instance with valid FVAR table.

    Returns:
        Empty list if all checks pass. Otherwise, list of error messages
        describing violations (e.g., "Instance 'Bold' has coordinate
        wght=950 outside bounds [100.0, 800.0]").
    """
    if not font.is_variable:
        raise ValueError("Font is not variable (no FVAR table)")

    errors: list[str] = []
    axes = font.axes
    instances = font.named_instances

    axis_bounds = {ax.tag: (ax.min_value, ax.default_value, ax.max_value) for ax in axes}

    for instance in instances:
        instance_name = _get_instance_name(font, instance)
        for axis_tag, coord_value in instance.coordinates.items():
            if axis_tag not in axis_bounds:
                continue
            min_val, default_val, max_val = axis_bounds[axis_tag]
            if coord_value < min_val or coord_value > max_val:
                errors.append(
                    f"Instance '{instance_name}' has coordinate {axis_tag}={coord_value} "
                    f"outside bounds [{min_val}, {max_val}]"
                )

    return errors


def _get_instance_name(font: TtfFont, instance: NamedInstance) -> str:
    """Get the display name for a named instance."""
    name_table = font._tables.name
    if name_table is not None:
        name = name_table.localized_names(instance.name_id)
        if name:
            first_lang = sorted(name.keys())[0] if name else "en"
            return name.get(first_lang, f"Instance-{instance.name_id}")
    return f"Instance-{instance.name_id}"
