from pathlib import Path
from typing import Optional


class FamilyBundler:
    @staticmethod
    def generate_css(
        fonts: list[Path],
        family_name: str,
        font_weight: Optional[int] = None,
        font_style: Optional[str] = None,
        output_path: Optional[Path] = None,
    ) -> str:
        if not fonts:
            raise ValueError("fonts list must contain at least one font path")

        rules = []
        for font_path in fonts:
            rule = FamilyBundler._build_css_rule(font_path, family_name, font_weight, font_style)
            rules.append(rule)

        css_output = "\n\n".join(rules)

        if output_path is not None:
            output_path.write_text(css_output, encoding="utf-8")

        return css_output

    @staticmethod
    def _detect_format(path: Path) -> str:
        suffix = path.suffix.lower()
        if suffix == ".woff2":
            return "woff2"
        if suffix == ".woff":
            return "woff"
        if suffix in (".ttf", ".otf"):
            return "truetype"
        return "truetype"

    @staticmethod
    def _build_css_rule(
        font_path: Path,
        family_name: str,
        font_weight: Optional[int],
        font_style: Optional[str],
    ) -> str:
        src_url = f"url('./{font_path.name}')"
        format_val = f"format('{FamilyBundler._detect_format(font_path)}')"

        lines = [
            "@font-face {",
            f"  font-family: '{family_name}';",
            f"  src: {src_url} {format_val};",
        ]

        if font_weight is not None:
            lines.append(f"  font-weight: {font_weight};")
        if font_style is not None:
            lines.append(f"  font-style: {font_style};")

        lines.append("  font-display: swap;")
        lines.append("}")

        return "\n".join(lines)
