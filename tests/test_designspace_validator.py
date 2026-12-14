"""Tests for DesignspaceValidator (FONT-581)."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from aspose_font.variation_validator import DesignspaceValidator


def _create_valid_designspace() -> str:
    """Create a minimal valid designspace XML string."""
    root = ET.Element('designspace')
    root.set('format', '4.0')

    axes = ET.SubElement(root, 'axes')
    axis1 = ET.SubElement(axes, 'axis')
    axis1.set('tag', 'wght')
    axis1.set('minimum', '100')
    axis1.set('default', '400')
    axis1.set('maximum', '900')
    axis1.set('name', 'Weight')

    axis2 = ET.SubElement(axes, 'axis')
    axis2.set('tag', 'wdth')
    axis2.set('minimum', '50')
    axis2.set('default', '100')
    axis2.set('maximum', '200')
    axis2.set('name', 'Width')

    ET.SubElement(root, 'sources')
    ET.SubElement(root, 'instances')

    return ET.tostring(root, encoding='unicode')


def _create_invalid_designspace_missing_axes() -> str:
    """Create an invalid designspace XML without axes element."""
    root = ET.Element('designspace')
    ET.SubElement(root, 'sources')
    ET.SubElement(root, 'instances')
    return ET.tostring(root, encoding='unicode')


def _create_invalid_designspace_bad_bounds() -> str:
    """Create an invalid designspace with inconsistent axis bounds."""
    root = ET.Element('designspace')
    axes = ET.SubElement(root, 'axes')
    axis = ET.SubElement(axes, 'axis')
    axis.set('tag', 'wght')
    axis.set('minimum', '900')
    axis.set('default', '400')
    axis.set('maximum', '100')
    return ET.tostring(root, encoding='unicode')


def _create_invalid_designspace_instance_out_of_bounds() -> str:
    """Create an invalid designspace with instance coordinates outside axis bounds."""
    root = ET.Element('designspace')

    axes = ET.SubElement(root, 'axes')
    axis = ET.SubElement(axes, 'axis')
    axis.set('tag', 'wght')
    axis.set('minimum', '100')
    axis.set('default', '400')
    axis.set('maximum', '900')

    instances = ET.SubElement(root, 'instances')
    instance = ET.SubElement(instances, 'instance')
    instance.set('name', 'Bold')

    location = ET.SubElement(instance, 'location')
    dimension = ET.SubElement(location, 'dimension')
    dimension.set('name', 'wght')
    dimension.set('x', '1000')

    return ET.tostring(root, encoding='unicode')


def _create_invalid_designspace_duplicate_axis_tag() -> str:
    """Create an invalid designspace with duplicate axis tags."""
    root = ET.Element('designspace')
    axes = ET.SubElement(root, 'axes')

    axis1 = ET.SubElement(axes, 'axis')
    axis1.set('tag', 'wght')
    axis1.set('minimum', '100')
    axis1.set('default', '400')
    axis1.set('maximum', '900')

    axis2 = ET.SubElement(axes, 'axis')
    axis2.set('tag', 'wght')
    axis2.set('minimum', '200')
    axis2.set('default', '500')
    axis2.set('maximum', '1000')

    return ET.tostring(root, encoding='unicode')


def _create_invalid_designspace_missing_axis_attributes() -> str:
    """Create an invalid designspace with missing axis attributes."""
    root = ET.Element('designspace')
    axes = ET.SubElement(root, 'axes')
    axis = ET.SubElement(axes, 'axis')
    axis.set('tag', 'wght')
    axis.set('minimum', '100')
    # Missing default and maximum attributes intentionally
    axis.set('name', 'Weight')

    return ET.tostring(root, encoding='unicode')


def _create_valid_designspace_with_avar() -> str:
    """Create a valid designspace with avar mappings."""
    root = ET.Element('designspace')
    root.set('format', '4.0')

    axes = ET.SubElement(root, 'axes')
    axis1 = ET.SubElement(axes, 'axis')
    axis1.set('tag', 'wght')
    axis1.set('minimum', '100')
    axis1.set('default', '400')
    axis1.set('maximum', '900')

    avar = ET.SubElement(root, 'avar')
    mapping1 = ET.SubElement(avar, 'mapping')
    mapping1.set('source', '100')
    mapping1.set('target', '150')
    mapping2 = ET.SubElement(avar, 'mapping')
    mapping2.set('source', '400')
    mapping2.set('target', '450')
    mapping3 = ET.SubElement(avar, 'mapping')
    mapping3.set('source', '900')
    mapping3.set('target', '950')

    return ET.tostring(root, encoding='unicode')


def _create_invalid_designspace_avar_bad_mapping() -> str:
    """Create an invalid designspace with malformed avar mappings."""
    root = ET.Element('designspace')
    root.set('format', '4.0')

    axes = ET.SubElement(root, 'axes')
    axis = ET.SubElement(axes, 'axis')
    axis.set('tag', 'wght')
    axis.set('minimum', '100')
    axis.set('default', '400')
    axis.set('maximum', '900')

    avar = ET.SubElement(root, 'avar')
    mapping = ET.SubElement(avar, 'mapping')
    mapping.set('source', 'abc')
    mapping.set('target', 'def')

    return ET.tostring(root, encoding='unicode')


class TestDesignspaceValidator:
    """Test DesignspaceValidator class."""

    def test_validate_valid_designspace_returns_empty_errors(self, tmp_path: Path) -> None:
        """Valid designspace file should return no errors."""
        valid_xml = _create_valid_designspace()
        valid_path = tmp_path / "valid.designspace"
        valid_path.write_text(valid_xml)

        validator = DesignspaceValidator()
        result = validator.validate(str(valid_path))

        assert result.is_valid()
        assert len(result.errors) == 0

    def test_validate_missing_axes_returns_errors(self, tmp_path: Path) -> None:
        """Designspace without axes element should return error."""
        invalid_xml = _create_invalid_designspace_missing_axes()
        invalid_path = tmp_path / "no_axes.designspace"
        invalid_path.write_text(invalid_xml)

        validator = DesignspaceValidator()
        result = validator.validate(str(invalid_path))

        assert not result.is_valid()
        assert len(result.errors) >= 1
        assert any("Missing required <axes>" in err for err in result.errors)

    def test_validate_bad_axis_bounds_returns_errors(self, tmp_path: Path) -> None:
        """Designspace with inconsistent axis bounds should return error."""
        invalid_xml = _create_invalid_designspace_bad_bounds()
        invalid_path = tmp_path / "bad_bounds.designspace"
        invalid_path.write_text(invalid_xml)

        validator = DesignspaceValidator()
        result = validator.validate(str(invalid_path))

        assert not result.is_valid()
        assert len(result.errors) >= 1
        assert any("bounds inconsistent" in err for err in result.errors)

    def test_validate_instance_out_of_bounds_returns_errors(self, tmp_path: Path) -> None:
        """Designspace with instance coordinates outside axis bounds should return error."""
        invalid_xml = _create_invalid_designspace_instance_out_of_bounds()
        invalid_path = tmp_path / "out_of_bounds.designspace"
        invalid_path.write_text(invalid_xml)

        validator = DesignspaceValidator()
        result = validator.validate(str(invalid_path))

        assert not result.is_valid()
        assert len(result.errors) >= 1
        assert any("outside bounds" in err for err in result.errors)

    def test_validate_duplicate_axis_tag_returns_errors(self, tmp_path: Path) -> None:
        """Designspace with duplicate axis tags should return error."""
        invalid_xml = _create_invalid_designspace_duplicate_axis_tag()
        invalid_path = tmp_path / "duplicate_tag.designspace"
        invalid_path.write_text(invalid_xml)

        validator = DesignspaceValidator()
        result = validator.validate(str(invalid_path))

        assert not result.is_valid()
        assert len(result.errors) >= 1
        assert any("Duplicate axis tag" in err for err in result.errors)

    def test_validate_missing_axis_attributes_returns_errors(self, tmp_path: Path) -> None:
        """Designspace with missing axis attributes should return error."""
        invalid_xml = _create_invalid_designspace_missing_axis_attributes()
        invalid_path = tmp_path / "missing_attrs.designspace"
        invalid_path.write_text(invalid_xml)

        validator = DesignspaceValidator()
        result = validator.validate(str(invalid_path))

        assert not result.is_valid()
        assert len(result.errors) >= 1
        assert any("missing required attributes" in err for err in result.errors)

    def test_validate_nonexistent_file_raises(self) -> None:
        """Validator should raise FileNotFoundError for non-existent file."""
        validator = DesignspaceValidator()
        with pytest.raises(FileNotFoundError, match="Designspace file not found"):
            validator.validate("/nonexistent/path/to/file.designspace")

    def test_validate_valid_designspace_with_avar_returns_empty_errors(self, tmp_path: Path) -> None:
        """Valid designspace with avar mappings should return no errors."""
        valid_xml = _create_valid_designspace_with_avar()
        valid_path = tmp_path / "valid_with_avar.designspace"
        valid_path.write_text(valid_xml)

        validator = DesignspaceValidator()
        result = validator.validate(str(valid_path))

        assert result.is_valid()
        assert len(result.errors) == 0

    def test_validate_avar_bad_mapping_returns_errors(self, tmp_path: Path) -> None:
        """Designspace with non-numeric avar mappings should return error."""
        invalid_xml = _create_invalid_designspace_avar_bad_mapping()
        invalid_path = tmp_path / "bad_avar.designspace"
        invalid_path.write_text(invalid_xml)

        validator = DesignspaceValidator()
        result = validator.validate(str(invalid_path))

        assert not result.is_valid()
        assert len(result.errors) >= 1
        assert any("non-numeric values" in err for err in result.errors)

    def test_result_contains_warnings(self, tmp_path: Path) -> None:
        """Validation result should include warnings (e.g., empty labelname)."""
        root = ET.Element('designspace')
        axes = ET.SubElement(root, 'axes')
        axis = ET.SubElement(axes, 'axis')
        axis.set('tag', 'wght')
        axis.set('minimum', '100')
        axis.set('default', '400')
        axis.set('maximum', '900')

        labelname = ET.SubElement(axis, 'labelname')
        localization = ET.SubElement(labelname, 'localization')
        localization.set('xml:lang', 'en')
        localization.text = ''

        xml_str = ET.tostring(root, encoding='unicode')
        invalid_path = tmp_path / "warnings.designspace"
        invalid_path.write_text(xml_str)

        validator = DesignspaceValidator()
        result = validator.validate(str(invalid_path))

        assert len(result.warnings) >= 1
        assert any("empty label" in w for w in result.warnings)

    def test_instance_with_unknown_axis_returns_warning(self, tmp_path: Path) -> None:
        """Instance with coordinate for unknown axis should return warning."""
        root = ET.Element('designspace')

        axes = ET.SubElement(root, 'axes')
        axis = ET.SubElement(axes, 'axis')
        axis.set('tag', 'wght')
        axis.set('minimum', '100')
        axis.set('default', '400')
        axis.set('maximum', '900')

        instances = ET.SubElement(root, 'instances')
        instance = ET.SubElement(instances, 'instance')
        instance.set('name', 'Test')

        location = ET.SubElement(instance, 'location')
        dimension = ET.SubElement(location, 'dimension')
        dimension.set('name', 'XXXX')
        dimension.set('x', '500')

        xml_str = ET.tostring(root, encoding='unicode')
        test_path = tmp_path / "unknown_axis.designspace"
        test_path.write_text(xml_str)

        validator = DesignspaceValidator()
        result = validator.validate(str(test_path))

        assert len(result.warnings) >= 1
        assert any("unknown axis" in w for w in result.warnings)

    def test_source_missing_familyname_returns_warning(self, tmp_path: Path) -> None:
        """Source without familyname should return warning."""
        root = ET.Element('designspace')

        axes = ET.SubElement(root, 'axes')
        axis = ET.SubElement(axes, 'axis')
        axis.set('tag', 'wght')
        axis.set('minimum', '100')
        axis.set('default', '400')
        axis.set('maximum', '900')

        sources = ET.SubElement(root, 'sources')
        source = ET.SubElement(sources, 'source')
        source.set('name', 'TestSource')

        xml_str = ET.tostring(root, encoding='unicode')
        test_path = tmp_path / "no_familyname.designspace"
        test_path.write_text(xml_str)

        validator = DesignspaceValidator()
        result = validator.validate(str(test_path))

        assert len(result.warnings) >= 1
        assert any("missing 'familyname'" in w for w in result.warnings)

    def test_avar_mapping_missing_attributes_returns_errors(self, tmp_path: Path) -> None:
        """Avar mapping with missing source/target attributes should return error."""
        root = ET.Element('designspace')

        axes = ET.SubElement(root, 'axes')
        axis = ET.SubElement(axes, 'axis')
        axis.set('tag', 'wght')
        axis.set('minimum', '100')
        axis.set('default', '400')
        axis.set('maximum', '900')

        avar = ET.SubElement(root, 'avar')
        mapping = ET.SubElement(avar, 'mapping')
        mapping.set('source', '100')

        xml_str = ET.tostring(root, encoding='unicode')
        test_path = tmp_path / "bad_avar_attr.designspace"
        test_path.write_text(xml_str)

        validator = DesignspaceValidator()
        result = validator.validate(str(test_path))

        assert not result.is_valid()
        assert len(result.errors) >= 1
        assert any("missing 'source' or 'target'" in err for err in result.errors)

    def test_instance_missing_location_returns_error(self, tmp_path: Path) -> None:
        """Instance without location element should return error."""
        root = ET.Element('designspace')

        axes = ET.SubElement(root, 'axes')
        axis = ET.SubElement(axes, 'axis')
        axis.set('tag', 'wght')
        axis.set('minimum', '100')
        axis.set('default', '400')
        axis.set('maximum', '900')

        instances = ET.SubElement(root, 'instances')
        instance = ET.SubElement(instances, 'instance')
        instance.set('name', 'Test')

        xml_str = ET.tostring(root, encoding='unicode')
        test_path = tmp_path / "no_location.designspace"
        test_path.write_text(xml_str)

        validator = DesignspaceValidator()
        result = validator.validate(str(test_path))

        assert not result.is_valid()
        assert len(result.errors) >= 1
        assert any("missing <location>" in err for err in result.errors)
