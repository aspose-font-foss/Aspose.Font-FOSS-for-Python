"""Variable font axis design tokens and CSS generator."""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any


@dataclass
class AxisToken:
    tag: str
    min_value: float
    default_value: float
    max_value: float
    css_property_prefix: str


@dataclass
class InstanceToken:
    name: str
    css_class: str
    variation_settings: dict[str, float]


class VariableDesignTokenGenerator:
    """Generate CSS custom properties and JSON design tokens for variable fonts."""

    @staticmethod
    def to_css(font: Any, prefix: str = "font") -> str:
        """Generate CSS block with :root custom properties and instance utility classes.

        Args:
            font: A Font instance with variable_axes property.
            prefix: CSS class prefix (default: "font").

        Returns:
            CSS string with axis range custom properties and instance utility classes.
            Returns empty string for static fonts.
        """
        if not font.is_variable:
            return ""

        axis_tokens = VariableDesignTokenGenerator._generate_axis_css_tokens(font, prefix)
        instance_tokens = VariableDesignTokenGenerator._generate_instance_css_tokens(font, prefix)

        css_parts = [":root {"]
        for axis in axis_tokens:
            css_parts.append(f"  {axis.css_property_prefix}-min: {axis.min_value};")
            css_parts.append(f"  {axis.css_property_prefix}-default: {axis.default_value};")
            css_parts.append(f"  {axis.css_property_prefix}-max: {axis.max_value};")
        css_parts.append("}")

        for instance in instance_tokens:
            css_parts.append(f"{instance.css_class} {{")
            settings_str = ", ".join(
                f"'{tag}' {value}" for tag, value in instance.variation_settings.items()
            )
            css_parts.append(f"  font-variation-settings: {settings_str};")
            css_parts.append("}")

        return "\n".join(css_parts)

    @staticmethod
    def to_json(font: Any) -> dict[str, object]:
        """Return JSON-serializable dict with axis ranges and instance coordinates.

        Args:
            font: A Font instance with variable_axes property.

        Returns:
            Dict conforming to W3C design tokens specification.
            Returns empty structure for static fonts.
        """
        if not font.is_variable:
            return {
                "specification": "w3c-design-tokens",
                "version": "1.0",
                "font": {
                    "name": "",
                    "family": "",
                },
                "axes": [],
                "instances": [],
            }

        font_name = ""
        font_family = ""
        if hasattr(font, "font_name") and font.font_name:
            font_name = font.font_name
        elif hasattr(font, "family_name") and font.family_name:
            font_family = font.family_name

        axes: list[dict[str, object]] = []
        for axis in font.variable_axes:
            css_property = f"--font-axis-{axis.tag}"
            axes.append({
                "tag": axis.tag,
                "min": axis.min_value,
                "default": axis.default_value,
                "max": axis.max_value,
                "cssProperty": css_property,
                "cssPropertyMin": f"{css_property}-min",
                "cssPropertyDefault": f"{css_property}-default",
                "cssPropertyMax": f"{css_property}-max",
            })

        instances: list[dict[str, object]] = []
        for instance in font.variable_instances:
            instance_name = (
                instance.name() if hasattr(instance, "name") and callable(getattr(instance, "name", None)) else None
            )
            if instance_name is None:
                instance_name = "Unnamed"
            css_class = f".{VariableDesignTokenGenerator._sanitize_instance_name(instance_name)}"
            instances.append({
                "name": instance_name,
                "cssClass": css_class,
                "coordinates": dict(sorted(instance.coordinates.items())),
            })

        return {
            "specification": "w3c-design-tokens",
            "version": "1.0",
            "font": {
                "name": font_name,
                "family": font_family,
            },
            "axes": axes,
            "instances": instances,
        }

    @staticmethod
    def _generate_axis_css_tokens(font: Any, prefix: str) -> list[AxisToken]:
        """Generate axis token data for CSS output.

        Args:
            font: A Font instance with variable_axes property.
            prefix: CSS class prefix.

        Returns:
            List of AxisToken instances.
        """
        tokens: list[AxisToken] = []
        for axis in font.variable_axes:
            css_property_prefix = f"--{prefix}-axis-{axis.tag}"
            tokens.append(AxisToken(
                tag=axis.tag,
                min_value=axis.min_value,
                default_value=axis.default_value,
                max_value=axis.max_value,
                css_property_prefix=css_property_prefix,
            ))
        return tokens

    @staticmethod
    def _generate_instance_css_tokens(font: Any, prefix: str) -> list[InstanceToken]:
        """Generate instance token data for CSS output.

        Args:
            font: A Font instance with variable_instances property.
            prefix: CSS class prefix.

        Returns:
            List of InstanceToken instances.
        """
        tokens: list[InstanceToken] = []
        axis_map = {axis.tag: axis for axis in font.variable_axes}

        for instance in font.variable_instances:
            instance_name = VariableDesignTokenGenerator._get_instance_name(instance)
            css_class = f".{VariableDesignTokenGenerator._sanitize_instance_name(instance_name)}"

            coords: dict[str, float] = {}
            for axis_tag, value in instance.coordinates.items():
                if axis_tag in axis_map:
                    coords[axis_tag] = value
                else:
                    coords[axis_tag] = value

            tokens.append(InstanceToken(
                name=instance_name,
                css_class=css_class,
                variation_settings=coords,
            ))
        return tokens

    @staticmethod
    def _get_instance_name(instance: Any) -> str:
        """Get the instance name from a NamedInstance object.

        Args:
            instance: A NamedInstance object or similar.

        Returns:
            Instance name string.
        """
        if hasattr(instance, "name") and callable(getattr(instance, "name", None)):
            name = instance.name()
            if name:
                return name
        if hasattr(instance, "label") and instance.label:
            return instance.label
        if hasattr(instance, "postscript_name") and instance.postscript_name:
            return instance.postscript_name
        return "Unnamed"

    @staticmethod
    def _sanitize_instance_name(name: str) -> str:
        """Convert instance name to CSS-safe class name.

        Args:
            name: Raw instance name string.

        Returns:
            CSS-safe class name (lowercase, kebab-case).
        """
        name = name.strip()
        name = name.replace(" ", "-")
        name = re.sub(r"[^a-z0-9-]", "", name.lower())
        name = re.sub(r"-+", "-", name)
        return name
