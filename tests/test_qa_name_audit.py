"""Tests for NameTableAuditor integration in FontQaReporter (FONT-703)."""

from __future__ import annotations

from pathlib import Path

from aspose_font import FontLoader
from aspose_font.qa import FontQaReporter

ROBOTO = str(Path(__file__).resolve().parents[1] / "testdata" / "Roboto-VariableFont_wdth,wght.ttf")


def test_name_table_audit_section_exists(roboto: FontLoader) -> None:
    """Verify name_table_audit section exists in QA report payload."""
    font = FontLoader.open(ROBOTO)
    report = FontQaReporter.build(font)
    payload = report.to_dict()

    assert "name_table_audit" in payload


def test_name_table_audit_has_status(roboto: FontLoader) -> None:
    """Verify name_table_audit has status field."""
    font = FontLoader.open(ROBOTO)
    report = FontQaReporter.build(font)
    name_table_audit = report.payload["name_table_audit"]

    assert "status" in name_table_audit
    assert name_table_audit["status"] in ("valid", "issues_found")


def test_name_table_audit_has_issue_counts(roboto: FontLoader) -> None:
    """Verify name_table_audit has issue count fields."""
    font = FontLoader.open(ROBOTO)
    report = FontQaReporter.build(font)
    name_table_audit = report.payload["name_table_audit"]

    assert "issue_count" in name_table_audit
    assert "blocker_count" in name_table_audit
    assert "warning_count" in name_table_audit

    assert isinstance(name_table_audit["issue_count"], int)
    assert isinstance(name_table_audit["blocker_count"], int)
    assert isinstance(name_table_audit["warning_count"], int)


def test_name_table_audit_has_issues_list(roboto: FontLoader) -> None:
    """Verify name_table_audit has issues list field."""
    font = FontLoader.open(ROBOTO)
    report = FontQaReporter.build(font)
    name_table_audit = report.payload["name_table_audit"]

    assert "issues" in name_table_audit
    assert isinstance(name_table_audit["issues"], list)


def test_name_table_audit_has_summary_total_issues(roboto: FontLoader) -> None:
    """Verify name_table_audit has summary.total_issues field."""
    font = FontLoader.open(ROBOTO)
    report = FontQaReporter.build(font)
    name_table_audit = report.payload["name_table_audit"]

    assert "summary" in name_table_audit
    assert isinstance(name_table_audit["summary"], dict)
    assert "total_issues" in name_table_audit["summary"]
    assert isinstance(name_table_audit["summary"]["total_issues"], int)


def test_name_table_audit_clean_font(roboto: FontLoader) -> None:
    """Verify clean font has no issues in name_table_audit."""
    font = FontLoader.open(ROBOTO)
    report = FontQaReporter.build(font)
    name_table_audit = report.payload["name_table_audit"]

    assert name_table_audit["status"] == "valid"
    assert name_table_audit["issue_count"] == 0
    assert name_table_audit["blocker_count"] == 0
    assert name_table_audit["warning_count"] == 0
    assert name_table_audit["issues"] == []
    assert name_table_audit["summary"]["total_issues"] == 0


def test_name_table_audit_missing_postscript_name(tmp_path: Path) -> None:
    """Verify font missing PostScript name (name ID 4) reports issue."""
    font = FontLoader.open(ROBOTO)
    name_table = font.ttf_tables.name

    original_records = name_table.records
    name_table.records = [r for r in name_table.records if r.name_id != 4]

    report = FontQaReporter.build(font)
    name_table_audit = report.payload["name_table_audit"]

    assert name_table_audit["status"] == "issues_found"
    assert name_table_audit["issue_count"] >= 1
    assert any("PostScript name" in issue or "name ID 4" in issue for issue in name_table_audit["issues"])
    assert name_table_audit["summary"]["total_issues"] >= 1

    name_table.records = original_records


def test_name_table_audit_with_other_qa_sections(roboto: FontLoader) -> None:
    """Verify name_table_audit integrates with other QA report sections."""
    font = FontLoader.open(ROBOTO)
    report = FontQaReporter.build(font)
    payload = report.to_dict()

    assert "name_table_audit" in payload
    assert "horizontal_metrics_audit" in payload
    assert "cmap_hygiene" in payload
    assert "vertical_metrics_audit" in payload


def test_name_table_audit_empty_postscript_name(tmp_path: Path) -> None:
    """Verify font with empty PostScript name (whitespace) reports issue."""
    font = FontLoader.open(ROBOTO)
    name_table = font.ttf_tables.name

    original_records = list(name_table.records)
    for record in name_table.records:
        if record.name_id == 4:
            record.value = "   "

    report = FontQaReporter.build(font)
    name_table_audit = report.payload["name_table_audit"]

    assert name_table_audit["status"] == "issues_found"
    assert name_table_audit["issue_count"] >= 1
    assert any("PostScript name" in issue and ("empty" in issue.lower() or "whitespace" in issue.lower()) for issue in name_table_audit["issues"])

    for record in name_table.records:
        if record.name_id == 4:
            record.value = original_records[name_table.records.index(record)].value
    name_table.records = original_records


def test_name_table_audit_missing_family_name(tmp_path: Path) -> None:
    """Verify font missing family name (name ID 1) reports blocker issue."""
    font = FontLoader.open(ROBOTO)
    name_table = font.ttf_tables.name

    original_records = list(name_table.records)
    name_table.records = [r for r in name_table.records if r.name_id != 1]

    report = FontQaReporter.build(font)
    name_table_audit = report.payload["name_table_audit"]

    assert name_table_audit["status"] == "issues_found"
    assert name_table_audit["issue_count"] >= 1
    assert any("family" in issue.lower() or "name ID 1" in issue for issue in name_table_audit["issues"])
    assert name_table_audit["blocker_count"] >= 1

    name_table.records = original_records


def test_name_table_audit_missing_style_name(tmp_path: Path) -> None:
    """Verify font missing style name (name ID 2) reports blocker issue."""
    font = FontLoader.open(ROBOTO)
    name_table = font.ttf_tables.name

    original_records = list(name_table.records)
    name_table.records = [r for r in name_table.records if r.name_id != 2]

    report = FontQaReporter.build(font)
    name_table_audit = report.payload["name_table_audit"]

    assert name_table_audit["status"] == "issues_found"
    assert name_table_audit["issue_count"] >= 1
    assert any("style" in issue.lower() or "name ID 2" in issue for issue in name_table_audit["issues"])
    assert name_table_audit["blocker_count"] >= 1

    name_table.records = original_records
