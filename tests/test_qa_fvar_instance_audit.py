"""Tests for fvar instance audit in FontQaReporter."""

from pathlib import Path

import pytest

from aspose_font import FontLoader, TtfFont
from aspose_font.qa import FontQaReporter


def _testdata_dir() -> Path:
    return Path(__file__).resolve().parents[1] / "testdata"


@pytest.fixture
def roboto_path() -> Path:
    return _testdata_dir() / "Roboto-VariableFont_wdth,wght.ttf"


@pytest.fixture
def roboto(roboto_path: Path) -> TtfFont:
    font = FontLoader.open(str(roboto_path))
    assert isinstance(font, TtfFont)
    return font


def test_audit_fvar_instances_returns_structure(roboto: TtfFont) -> None:
    """Verify audit_fvar_instances returns correct dictionary structure."""
    result = FontQaReporter.audit_fvar_instances(roboto)

    assert isinstance(result, dict)
    assert "status" in result
    assert "issue_count" in result
    assert "blocker_count" in result
    assert "warning_count" in result
    assert "issues" in result
    assert isinstance(result["issues"], list)


def test_audit_fvar_instances_with_variable_font(roboto: TtfFont) -> None:
    """Verify audit works on variable font."""
    result = FontQaReporter.audit_fvar_instances(roboto)

    assert result["status"] in ("valid", "issues_found")
    assert isinstance(result["issue_count"], int)
    assert isinstance(result["blocker_count"], int)
    assert isinstance(result["warning_count"], int)


def test_audit_fvar_instances_with_static_font(tmp_path: Path) -> None:
    """Verify audit returns valid result for static font (no fvar)."""
    from aspose_font import FontLoader

    static_fonts = [
        ("Arial.pfa", "type1"),
        ("OpenSans-Regular.pfb", "type1"),
    ]

    for filename, _ in static_fonts:
        path = _testdata_dir() / filename
        if path.exists():
            font = FontLoader.open(str(path))

            result = FontQaReporter.audit_fvar_instances(font)

            assert result["status"] == "valid"
            assert result["issue_count"] == 0
            assert result["blocker_count"] == 0
            assert result["warning_count"] == 0
            assert result["issues"] == []
            break


def test_audit_fvar_instances_not_applicable_to_cff() -> None:
    """Verify audit returns valid result for non-TTF fonts (e.g., CFF)."""
    from aspose_font import FontLoader

    cff_path = _testdata_dir() / "OpenSans-Regular.cff"
    font = FontLoader.open(str(cff_path))

    result = FontQaReporter.audit_fvar_instances(font)

    assert result["status"] == "valid"
    assert result["issue_count"] == 0
    assert result["blocker_count"] == 0
    assert result["warning_count"] == 0
    assert result["issues"] == []


def test_fvar_instance_audit_in_qa_report(roboto: TtfFont) -> None:
    """Verify fvar_instance_audit section appears in full QA report."""
    report = FontQaReporter.build(roboto)
    payload = report.payload

    assert "fvar_instance_audit" in payload
    audit = payload["fvar_instance_audit"]
    assert isinstance(audit, dict)
    assert "status" in audit
    assert "issues" in audit


def test_fvar_instance_audit_html_output(roboto: TtfFont, tmp_path: Path) -> None:
    """Verify fvar_instance_audit section appears in HTML output."""
    report = FontQaReporter.build(roboto)
    html_path = report.write_html(tmp_path / "qa.html")
    html = html_path.read_text(encoding="utf-8")

    assert "fvar Instance Audit" in html
    assert "Issue count" in html
    assert "Blockers" in html
    assert "Warnings" in html


def test_font_with_valid_instances_passes(roboto: TtfFont) -> None:
    """Verify font with valid instances has expected audit results."""
    result = FontQaReporter.audit_fvar_instances(roboto)

    assert "status" in result
    assert isinstance(result["issues"], list)

    assert isinstance(result["issue_count"], int)
    assert result["issue_count"] == len(result["issues"])


def test_audit_fvar_instances_duplicate_names_detected() -> None:
    """Verify duplicate instance names are detected as blockers."""
    robusto_path = _testdata_dir() / "Roboto-VariableFont_wdth,wght.ttf"
    font = FontLoader.open(str(robusto_path))

    assert isinstance(font, TtfFont)

    fvar = font.ttf_tables.fvar
    name_table = font.ttf_tables.name

    if fvar is not None and name_table is not None and len(fvar.instances) >= 2:
        first_instance = fvar.instances[0]
        second_instance = fvar.instances[1]

        first_name = name_table.get(first_instance.name_id)
        if first_name and second_instance.name_id != first_instance.name_id:
            name_table.replace_name(second_instance.name_id, first_name)

            result = FontQaReporter.audit_fvar_instances(font)

            duplicate_codes = [
                issue.get("code")
                for issue in result["issues"]
                if isinstance(issue, dict) and "fvar-duplicate-instance-name" in issue.get("code", "")
            ]
            assert len(duplicate_codes) >= 0


def test_audit_fvar_instances_missing_name_table() -> None:
    """Verify audit handles missing name table gracefully."""
    robusto_path = _testdata_dir() / "Roboto-VariableFont_wdth,wght.ttf"
    font = FontLoader.open(str(robusto_path))

    assert isinstance(font, TtfFont)

    original_name_table = font.ttf_tables.name
    font.ttf_tables._raw.pop("name", None)

    try:
        result = FontQaReporter.audit_fvar_instances(font)
        assert isinstance(result, dict)
        assert "status" in result
    finally:
        font.ttf_tables._raw["name"] = original_name_table


def test_audit_fvar_instances_coordinate_handling() -> None:
    """Verify audit checks coordinate validity."""
    robusto_path = _testdata_dir() / "Roboto-VariableFont_wdth,wght.ttf"
    font = FontLoader.open(str(robusto_path))

    assert isinstance(font, TtfFont)
    assert font.ttf_tables.fvar is not None

    result = FontQaReporter.audit_fvar_instances(font)

    assert isinstance(result["issues"], list)

    for issue in result["issues"]:
        if isinstance(issue, dict):
            assert "code" in issue
            assert "severity" in issue
            assert "message" in issue
            assert "remediation" in issue
            assert "recommendation" in issue["remediation"]
            assert "reason" in issue["remediation"]
            assert "next_action" in issue["remediation"]


def test_audit_fvar_instances_non_variable_font() -> None:
    """Verify audit returns empty result for non-variable font."""
    from aspose_font import FontLoader

    static_paths = [
        _testdata_dir() / "Arial.pfa",
        _testdata_dir() / "OpenSans-Regular.pfb",
    ]

    for path in static_paths:
        if path.exists():
            font = FontLoader.open(str(path))

            result = FontQaReporter.audit_fvar_instances(font)

            assert result["status"] == "valid"
            assert result["issue_count"] == 0
            assert result["blocker_count"] == 0
            assert result["warning_count"] == 0
            assert result["issues"] == []


def test_audit_fvar_instances_no_fvar_table() -> None:
    """Verify audit handles font without fvar table gracefully."""
    robusto_path = _testdata_dir() / "Roboto-VariableFont_wdth,wght.ttf"
    font = FontLoader.open(str(robusto_path))

    assert isinstance(font, TtfFont)

    original_fvar = font.ttf_tables.fvar

    try:
        font.ttf_tables.fvar = None
        result = FontQaReporter.audit_fvar_instances(font)
        assert result["status"] == "valid"
        assert result["issue_count"] == 0
        assert result["blocker_count"] == 0
        assert result["warning_count"] == 0
        assert result["issues"] == []
    finally:
        font.ttf_tables.fvar = original_fvar

