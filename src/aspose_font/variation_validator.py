"""Validator for variable font designspace (.designspace) XML files."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path


@dataclass
class DesignspaceValidationResult:
    """Validation result with error and warning messages."""

    errors: list[str]
    warnings: list[str]

    def is_valid(self) -> bool:
        return len(self.errors) == 0


class DesignspaceValidator:
    """Validator for variable font designspace (.designspace) XML files."""

    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def validate(self, designspace_path: str) -> DesignspaceValidationResult:
        """
        Validate a designspace XML file.

        Args:
            designspace_path: Path to .designspace file

        Returns:
            DesignspaceValidationResult with errors/warnings

        Raises:
            FileNotFoundError: If path doesn't exist
            ET.ParseError: If XML is malformed
        """
        path = Path(designspace_path)
        if not path.exists():
            raise FileNotFoundError(f"Designspace file not found: {designspace_path}")

        self.errors = []
        self.warnings = []

        tree = ET.parse(path)
        root = tree.getroot()

        if root.tag != 'designspace':
            self.errors.append(f"Root element must be 'designspace', got '{root.tag}'")
            return DesignspaceValidationResult(self.errors, self.warnings)

        self._validate_axes(root)
        self._validate_sources(root)
        self._validate_instances(root)
        self._validate_avar_consistency(root)

        return DesignspaceValidationResult(self.errors, self.warnings)

    def _validate_axes(self, root: ET.Element) -> None:
        """Validate axes element and check for required structure."""
        axes_elem = root.find('axes')
        if axes_elem is None:
            self.errors.append("Missing required <axes> element")
            return

        axis_elements = axes_elem.findall('axis')
        if not axis_elements:
            self.errors.append("No <axis> elements found in <axes>")
            return

        axis_tags: set[str] = set()
        for i, axis in enumerate(axis_elements):
            tag = axis.get('tag')
            if not tag:
                self.errors.append(f"Axis {i+1}: missing 'tag' attribute")
                continue

            if tag in axis_tags:
                self.errors.append(f"Duplicate axis tag: '{tag}'")
            axis_tags.add(tag)

            self._validate_axis_bounds(axis, tag, i + 1)

    def _validate_axis_bounds(self, axis: ET.Element, tag: str, index: int) -> None:
        """Validate axis min/default/max bounds."""
        min_val = axis.get('minimum')
        default_val = axis.get('default')
        max_val = axis.get('maximum')

        if not all([min_val, default_val, max_val]):
            self.errors.append(
                f"Axis '{tag}' (index {index}): missing required attributes "
                f"(minimum, default, maximum)"
            )
            return

        try:
            min_f = float(min_val)
            default_f = float(default_val)
            max_f = float(max_val)
        except ValueError:
            self.errors.append(
                f"Axis '{tag}': non-numeric value in min/default/max attributes"
            )
            return

        if not (min_f <= default_f <= max_f):
            self.errors.append(
                f"Axis '{tag}': bounds inconsistent (min={min_f}, default={default_f}, "
                f"max={max_f}); expected min ≤ default ≤ max"
            )

        labelname = axis.find('labelname')
        if labelname is not None:
            localizations = labelname.findall('localization')
            for loc in localizations:
                lang = loc.get('xml:lang', loc.get('lang', 'unknown'))
                label = loc.text
                if not label:
                    self.warnings.append(
                        f"Axis '{tag}': localization for '{lang}' has empty label"
                    )

    def _validate_sources(self, root: ET.Element) -> None:
        """Validate sources element (optional in some designspace versions)."""
        sources_elem = root.find('sources')
        if sources_elem is None:
            return

        source_elements = sources_elem.findall('source')
        for i, source in enumerate(source_elements):
            name = source.get('name', f'index {i}')
            if source.get('familyname') is None:
                self.warnings.append(f"Source '{name}': missing 'familyname' attribute")

    def _validate_instances(self, root: ET.Element) -> None:
        """Validate instances element and coordinate bounds."""
        instances_elem = root.find('instances')
        if instances_elem is None:
            return

        instance_elements = instances_elem.findall('instance')
        if not instance_elements:
            return

        axis_elements = root.findall('.//axis')
        axis_ranges: dict[str, tuple[float, float, float]] = {}

        for axis in axis_elements:
            tag = axis.get('tag')
            if not tag:
                continue
            try:
                min_val = float(axis.get('minimum', 0))
                default_val = float(axis.get('default', 0))
                max_val = float(axis.get('maximum', 0))
                axis_ranges[tag] = (min_val, default_val, max_val)
            except ValueError:
                continue

        for i, instance in enumerate(instance_elements):
            name = instance.get('name', f'index {i}')
            location = instance.find('location')
            if location is None:
                self.errors.append(f"Instance '{name}': missing <location> element")
                continue

            self._validate_instance_location(instance, name, axis_ranges)

    def _validate_instance_location(
        self,
        instance: ET.Element,
        name: str,
        axis_ranges: dict[str, tuple[float, float, float]]
    ) -> None:
        """Validate instance coordinate bounds."""
        location = instance.find('location')
        if location is None:
            return

        position = location.find('position')
        if position is not None:
            x = position.get('x')
            y = position.get('y')
            if x is not None:
                self._check_coordinate_bounds('x', float(x), axis_ranges, name, instance)
            if y is not None:
                self._check_coordinate_bounds('y', float(y), axis_ranges, name, instance)

        for dim in location.findall('dimension'):
            dim_name = dim.get('name')
            x_val = dim.get('x')
            y_val = dim.get('y')
            if x_val is not None:
                self._check_coordinate_bounds(dim_name or 'unnamed', float(x_val), axis_ranges, name, instance)
            if y_val is not None:
                self._check_coordinate_bounds(dim_name or 'unnamed', float(y_val), axis_ranges, name, instance)

    def _check_coordinate_bounds(
        self,
        axis_name: str,
        value: float,
        axis_ranges: dict[str, tuple[float, float, float]],
        instance_name: str,
        instance_elem: ET.Element
    ) -> None:
        """Check if instance coordinate is within axis bounds."""
        if axis_name not in axis_ranges:
            self.warnings.append(
                f"Instance '{instance_name}': unknown axis '{axis_name}' (value={value})"
            )
            return

        min_val, default_val, max_val = axis_ranges[axis_name]
        if not (min_val <= value <= max_val):
            self.errors.append(
                f"Instance '{instance_name}': coordinate '{axis_name}={value}' "
                f"outside bounds [{min_val}, {max_val}]"
            )

    def _validate_avar_consistency(self, root: ET.Element) -> None:
        """Validate avar table consistency with axes (if avar element exists)."""
        avar_elem = root.find('avar')
        if avar_elem is None:
            return

        mapping_elements = avar_elem.findall('mapping')
        for mapping in mapping_elements:
            source = mapping.get('source')
            target = mapping.get('target')
            if source is None or target is None:
                self.errors.append("avar <mapping>: missing 'source' or 'target' attribute")
                continue

            try:
                float(source)
                float(target)
            except ValueError:
                self.errors.append(
                    f"avar <mapping>: non-numeric values (source={source}, target={target})"
                )
