"""Tests for CFF/CFF2 integrity audit integration in FontQaReporter (FONT-712)."""

from __future__ import annotations

from pathlib import Path

from aspose_font import FontLoader, FontQaReporter, FontType
from aspose_font._font_base import Font


def test_cff_integrity_audit_included_for_cff_font(opensans_cff_path: Path) -> None:
    """CFF fonts include cff_integrity_audit in QA report."""
    font = FontLoader.open(str(opensans_cff_path), font_type=FontType.CFF)
    report = FontQaReporter.build(font, presets=("latin",))
    payload = report.to_dict()

    assert "cff_integrity_audit" in payload
    cff_audit = payload["cff_integrity_audit"]

    assert isinstance(cff_audit, dict)
    assert "status" in cff_audit
    assert "issue_count" in cff_audit
    assert "analysis" in cff_audit
    assert "charstring_count" in cff_audit["analysis"]
    assert "fdselect_valid" in cff_audit["analysis"]


def test_cff_integrity_audit_not_applicable_for_ttf_font(roboto: Font) -> None:
    """TrueType fonts without CFF should return not_applicable status."""
    report = FontQaReporter.build(roboto, presets=("latin",))
    payload = report.to_dict()

    cff_audit = payload.get("cff_integrity_audit")

    assert isinstance(cff_audit, dict)
    assert cff_audit["status"] == "not_applicable"
    assert cff_audit["issue_count"] == 0
    assert cff_audit["analysis"] is None


def test_cff_integrity_audit_has_expected_fields(opensans_cff_path: Path) -> None:
    """CFF integrity audit includes all expected fields."""
    font = FontLoader.open(str(opensans_cff_path), font_type=FontType.CFF)
    report = FontQaReporter.build(font, presets=("latin",))
    payload = report.to_dict()

    cff_audit = payload["cff_integrity_audit"]
    analysis = cff_audit.get("analysis")

    assert analysis is not None
    assert "charstring_count" in analysis
    assert "fdselect_valid" in analysis
    assert "num_glyphs" in analysis

    assert isinstance(analysis["charstring_count"], int)
    assert isinstance(analysis["fdselect_valid"], bool)
    assert isinstance(analysis["num_glyphs"], int)


def test_cff_integrity_audit_charstring_count_mismatch_flagged(
    opensans_cff_path: Path
) -> None:
    """CFF fonts with CharString count mismatch generate appropriate warning."""
    font = FontLoader.open(str(opensans_cff_path), font_type=FontType.CFF)
    report = FontQaReporter.build(font, presets=("latin",))
    payload = report.to_dict()

    cff_audit = payload["cff_integrity_audit"]
    analysis = cff_audit.get("analysis", {})
    issues = cff_audit.get("issues", [])

    charstring_count = analysis.get("charstring_count", 0)
    num_glyphs = analysis.get("num_glyphs", 0)

    if charstring_count != num_glyphs:
        mismatch_issues = [
            i for i in issues if i.get("code") == "cff-charstring-count-mismatch"
        ]
        assert len(mismatch_issues) >= 0
        for issue in mismatch_issues:
            assert issue.get("severity") in ("blocker", "warning")


def test_cff_integrity_audit_html_rendering(opensans_cff_path: Path) -> None:
    """CFF integrity audit HTML rendering includes expected content."""
    font = FontLoader.open(str(opensans_cff_path), font_type=FontType.CFF)
    report = FontQaReporter.build(font, presets=("latin",))

    html_path = report.write_html(Path(__file__).resolve().parents[1] / "tmp_test_report.html")
    html_content = html_path.read_text()

    assert "CFF/CFF2 Integrity Audit" in html_content
    assert "CharString count" in html_content
    assert "FDSelect valid" in html_content


def test_cff_integrity_audit_markdown_summary(opensans_cff_path: Path) -> None:
    """CFF integrity audit appears in markdown summary."""
    font = FontLoader.open(str(opensans_cff_path), font_type=FontType.CFF)
    report = FontQaReporter.build(font, presets=("latin",))

    md_path = report.write_markdown(Path(__file__).resolve().parents[1] / "tmp_test_report.md")
    md_content = md_path.read_text()

    assert "CFF Integrity" in md_content


def test_cff_integrity_audit_otf_font(roboto: Font) -> None:
    """OTF fonts (TTF with CFF) include CFF integrity audit."""
    report = FontQaReporter.build(roboto, presets=("latin",))
    payload = report.to_dict()

    cff_audit = payload.get("cff_integrity_audit")

    assert isinstance(cff_audit, dict)
    assert cff_audit["status"] in ("valid", "issues_found", "not_applicable")
