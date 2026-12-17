"""Tests for OpenType CSS Feature Utility Generator (FONT-683)."""

import pytest

from aspose_font.feature_css import generate_feature_css


class TestGenerateFeatureCssBasic:
    """Basic functionality tests."""

    def test_single_feature_returns_correct_css(self) -> None:
        """Test that a single feature produces correct CSS output."""
        css = generate_feature_css({"liga": 1})
        assert css == 'font-feature-settings: "liga" 1;'

    def test_multiple_features_preserve_order(self) -> None:
        """Test that multiple features preserve insertion order."""
        css = generate_feature_css({"liga": 1, "kern": 0, "smcp": 1})
        assert css == 'font-feature-settings: "liga" 1, "kern" 0, "smcp" 1;'

    def test_empty_mapping_returns_empty_declaration(self) -> None:
        """Test that empty mapping returns valid CSS with empty value."""
        css = generate_feature_css({})
        assert css == "font-feature-settings: ;"

    def test_feature_values_with_zero_and_one(self) -> None:
        """Test that 0 and 1 values are correctly formatted."""
        css = generate_feature_css({"liga": 0, "kern": 1})
        assert css == 'font-feature-settings: "liga" 0, "kern" 1;'

    def test_different_feature_tags(self) -> None:
        """Test various valid OpenType feature tags."""
        tags = ["smcp", "tnum", "cpsp", "liga", "kern", "calt", "locl"]
        features = {tag: 1 for tag in tags}
        css = generate_feature_css(features)
        for tag in tags:
            assert f'"{tag}"' in css

    def test_multiple_features_ordering(self) -> None:
        """Test that multiple features maintain their order in output."""
        css = generate_feature_css({"liga": 1, "kern": 2, "calt": 3})
        assert css == 'font-feature-settings: "liga" 1, "kern" 2, "calt" 3;'


class TestGenerateFeatureCssTagValidation:
    """Feature tag validation tests."""

    def test_tag_with_wrong_length_raises_value_error(self) -> None:
        """Test that tags with wrong length raise ValueError."""
        with pytest.raises(ValueError, match="must be exactly 4 characters"):
            generate_feature_css({"lig": 1})
        with pytest.raises(ValueError, match="must be exactly 4 characters"):
            generate_feature_css({"ligah": 1})
        with pytest.raises(ValueError, match="must be exactly 4 characters"):
            generate_feature_css({"l": 1})

    def test_tag_with_non_alphabetic_characters_raises_value_error(self) -> None:
        """Test that tags with non-alphabetic characters raise ValueError."""
        with pytest.raises(ValueError, match="must contain only alphabetic characters"):
            generate_feature_css({"lig-": 1})
        with pytest.raises(ValueError, match="must contain only alphabetic characters"):
            generate_feature_css({"lig.": 1})
        with pytest.raises(ValueError, match="must contain only alphabetic characters"):
            generate_feature_css({"lig_": 1})
        with pytest.raises(ValueError, match="must contain only alphabetic characters"):
            generate_feature_css({"li a": 1})

    def test_non_string_tag_raises_value_error(self) -> None:
        """Test that non-string tags raise ValueError."""
        with pytest.raises(ValueError, match="must be a string"):
            generate_feature_css({123: 1})
        with pytest.raises(ValueError, match="must be a string"):
            generate_feature_css({None: 1})

    def test_tag_too_short_3_chars(self) -> None:
        """Test that 3-character tags raise ValueError."""
        with pytest.raises(ValueError, match="must be exactly 4 characters"):
            generate_feature_css({"abc": 1})

    def test_tag_too_long_5_chars(self) -> None:
        """Test that 5-character tags raise ValueError."""
        with pytest.raises(ValueError, match="must be exactly 4 characters"):
            generate_feature_css({"abcde": 1})

    def test_tag_with_numbers_rejected(self) -> None:
        """Test that tags containing numbers raise ValueError (only alphabetic)."""
        with pytest.raises(ValueError, match="must contain only alphabetic characters"):
            generate_feature_css({"ss01": 1})
        with pytest.raises(ValueError, match="must contain only alphabetic characters"):
            generate_feature_css({"ss02": 1})

    def test_tag_with_special_chars_raises_value_error(self) -> None:
        """Test that tags with special characters raise ValueError."""
        with pytest.raises(ValueError, match="must contain only alphabetic characters"):
            generate_feature_css({"ab-c": 1})

    def test_tag_with_spaces_raises_value_error(self) -> None:
        """Test that tags with spaces raise ValueError."""
        with pytest.raises(ValueError, match="must be exactly 4 characters"):
            generate_feature_css({" abcd": 1})


class TestGenerateFeatureCssValueValidation:
    """Feature value validation tests."""

    def test_non_integer_value_raises_value_error(self) -> None:
        """Test that non-integer values raise ValueError."""
        with pytest.raises(ValueError, match="must be an integer"):
            generate_feature_css({"liga": "1"})
        with pytest.raises(ValueError, match="must be an integer"):
            generate_feature_css({"liga": 1.5})
        with pytest.raises(ValueError, match="must be an integer"):
            generate_feature_css({"liga": None})
        with pytest.raises(ValueError, match="must be an integer"):
            generate_feature_css({"liga": [1]})

    def test_boolean_value_raises_value_error(self) -> None:
        """Test that boolean values raise ValueError (not accepted as int)."""
        with pytest.raises(ValueError, match="bool"):
            generate_feature_css({"liga": True})
        with pytest.raises(ValueError, match="bool"):
            generate_feature_css({"liga": False})

    def test_negative_integer_value_accepted(self) -> None:
        """Test that negative integers are accepted (OpenType allows them)."""
        css = generate_feature_css({"liga": -1})
        assert css == 'font-feature-settings: "liga" -1;'

    def test_large_integer_value_accepted(self) -> None:
        """Test that large integer values are accepted."""
        css = generate_feature_css({"liga": 2147483647})
        assert css == 'font-feature-settings: "liga" 2147483647;'

    def test_zero_value_accepted(self) -> None:
        """Test that zero value is accepted."""
        css = generate_feature_css({"liga": 0})
        assert css == 'font-feature-settings: "liga" 0;'

    def test_positive_large_integer(self) -> None:
        """Test that very large positive integers are accepted."""
        css = generate_feature_css({"liga": 999999999})
        assert css == 'font-feature-settings: "liga" 999999999;'


class TestGenerateFeatureCssEdgeCases:
    """Edge case tests."""

    def test_mixed_case_tags(self) -> None:
        """Test that mixed-case tags are accepted."""
        css = generate_feature_css({"LiGa": 1})
        assert css == 'font-feature-settings: "LiGa" 1;'

    def test_all_uppercase_tags(self) -> None:
        """Test that uppercase tags are accepted."""
        css = generate_feature_css({"LIGA": 1})
        assert css == 'font-feature-settings: "LIGA" 1;'

    def test_all_lowercase_tags(self) -> None:
        """Test that lowercase tags are accepted."""
        css = generate_feature_css({"liga": 1})
        assert css == 'font-feature-settings: "liga" 1;'

    def test_mapping_input_with_dict(self) -> None:
        """Test that dict input works correctly."""
        css = generate_feature_css({"liga": 1, "kern": 0})
        assert css == 'font-feature-settings: "liga" 1, "kern" 0;'

    def test_mapping_input_with_ordereddict(self) -> None:
        """Test that OrderedDict input preserves order."""
        from collections import OrderedDict
        ordered = OrderedDict([("kern", 0), ("liga", 1)])
        css = generate_feature_css(ordered)
        assert css == 'font-feature-settings: "kern" 0, "liga" 1;'

    def test_float_that_looks_like_int_accepted(self) -> None:
        """Test that float values that look like integers raise ValueError."""
        with pytest.raises(ValueError, match="must be an integer"):
            generate_feature_css({"liga": 1.0})

    def test_tuple_values_raises_value_error(self) -> None:
        """Test that tuple values raise ValueError."""
        with pytest.raises(ValueError, match="must be an integer"):
            generate_feature_css({"liga": (1, 2)})

    def test_dict_values_raises_value_error(self) -> None:
        """Test that dict values raise ValueError."""
        with pytest.raises(ValueError, match="must be an integer"):
            generate_feature_css({"liga": {"value": 1}})

    def test_bytes_values_raises_value_error(self) -> None:
        """Test that bytes values raise ValueError."""
        with pytest.raises(ValueError, match="must be an integer"):
            generate_feature_css({"liga": b"1"})


class TestGenerateFeatureCssIntegration:
    """Integration tests with font feature discovery."""

    def test_integration_with_feature_discovery(self) -> None:
        """Test that generated CSS matches OpenType feature tags."""
        feature_tags = ["liga", "kern", "calt", "smcp", "onum"]
        features = {tag: 1 for tag in feature_tags}
        css = generate_feature_css(features)

        for tag in feature_tags:
            assert f'"{tag}"' in css
            assert f'{tag}" 1' in css

    def test_real_opentype_feature_tags(self) -> None:
        """Test with real OpenType feature tags used in production fonts."""
        feature_tags = ["liga", "kern", "calt", "smcp", "onum", "lnum", "tnum"]
        features = {tag: 1 for tag in feature_tags}
        css = generate_feature_css(features)

        for tag in feature_tags:
            assert f'"{tag}"' in css

    def test_mixed_realistic_feature_values(self) -> None:
        """Test with realistic feature value combinations."""
        features = {
            "liga": 1,
            "kern": 1,
            "calt": 0,
            "smcp": 1,
            "onum": 0,
        }
        css = generate_feature_css(features)
        assert '"liga" 1' in css
        assert '"kern" 1' in css
        assert '"calt" 0' in css
        assert '"smcp" 1' in css
        assert '"onum" 0' in css

    def test_preserves_insertion_order_multiple_features(self) -> None:
        """Test that insertion order is preserved for many features."""
        tags = ["aaaa", "bbbb", "cccc", "dddd", "eeee", "ffff", "gggg", "hhhh"]
        features = {tag: i for i, tag in enumerate(tags)}
        css = generate_feature_css(features)

        expected_order = ", ".join([f'"{tag}" {i}' for i, tag in enumerate(tags)])
        assert f'font-feature-settings: {expected_order};' == css


class TestGenerateFeatureCssNonMappingInput:
    """Tests for non-Mapping inputs."""

    def test_list_input_raises_value_error(self) -> None:
        """Test that list input raises ValueError."""
        with pytest.raises(ValueError, match="must be a Mapping"):
            generate_feature_css([("liga", 1)])

    def test_string_input_raises_value_error(self) -> None:
        """Test that string input raises ValueError."""
        with pytest.raises(ValueError, match="must be a Mapping"):
            generate_feature_css("liga")

    def test_none_input_raises_value_error(self) -> None:
        """Test that None input raises ValueError."""
        with pytest.raises(ValueError, match="must be a Mapping"):
            generate_feature_css(None)

    def test_number_input_raises_value_error(self) -> None:
        """Test that number input raises ValueError."""
        with pytest.raises(ValueError, match="must be a Mapping"):
            generate_feature_css(123)
