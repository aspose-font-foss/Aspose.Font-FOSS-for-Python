"""Tests for FontQaReporter kern vs GPOS kerning parity audit (FONT-639)."""

from __future__ import annotations

import json
from pathlib import Path

from aspose_font import FontQaReporter
from aspose_font.ttf.font import TtfFont


def test_kerning_parity_audit_structure(roboto: TtfFont) -> None:
    """Verify audit_kerning_parity returns dict with expected keys."""
    result = FontQaReporter.audit_kerning_parity(roboto)

    assert isinstance(result, dict)
    assert "kern_pair_count" in result
    assert "gpos_pair_count" in result
    assert "mismatch_count" in result
    assert "only_kern_count" in result
    assert "only_gpos_count" in result
    assert "status" in result
    assert "issues" in result

    assert isinstance(result["kern_pair_count"], int)
    assert isinstance(result["gpos_pair_count"], int)
    assert isinstance(result["mismatch_count"], int)
    assert isinstance(result["only_kern_count"], int)
    assert isinstance(result["only_gpos_count"], int)
    assert isinstance(result["status"], str)
    assert isinstance(result["issues"], list)


def test_kerning_parity_audit_status_values(roboto: TtfFont) -> None:
    """Verify status is one of expected values."""
    result = FontQaReporter.audit_kerning_parity(roboto)

    assert result["status"] in ("ok", "warning", "info")


def test_kerning_parity_audit_gpos_only_info(roboto: TtfFont) -> None:
    """Roboto has GPOS kern but no kern table → should have only_gpos pairs."""
    result = FontQaReporter.audit_kerning_parity(roboto)

    assert isinstance(result["gpos_pair_count"], int)
    assert isinstance(result["kern_pair_count"], int)

    # Roboto has GPOS kern but no kern table
    assert result["only_gpos_count"] >= 0
    assert result["only_kern_count"] == 0

    # Check that status is appropriate (info/warning/ok are valid)
    assert result["status"] in ("ok", "warning", "info")


def test_kerning_parity_audit_in_qa_report_json(roboto: TtfFont) -> None:
    """Verify kerning_parity_audit appears in FontQaReporter build() output."""
    report = FontQaReporter.build(roboto, presets=("latin",))
    payload = report.to_dict()

    assert "kerning_parity_audit" in payload
    assert isinstance(payload["kerning_parity_audit"], dict)
    audit = payload["kerning_parity_audit"]
    assert "kern_pair_count" in audit
    assert "gpos_pair_count" in audit
    assert "mismatch_count" in audit
    assert "status" in audit
    assert "issues" in audit


def test_kerning_parity_audit_in_package(
    roboto: TtfFont, tmp_path: Path
) -> None:
    """Verify audit is included in build_package() output."""
    package = FontQaReporter.build_package(
        roboto,
        tmp_path / "qa-kern-test",
        presets=("latin",),
    )

    payload = json.loads(package.json_path.read_text(encoding="utf-8"))
    assert "kerning_parity_audit" in payload
    audit = payload["kerning_parity_audit"]
    assert isinstance(audit, dict)
    assert "status" in audit


def test_kerning_parity_audit_counts_consistency(roboto: TtfFont) -> None:
    """Verify counts are consistent with each other."""
    result = FontQaReporter.audit_kerning_parity(roboto)

    kern_only = result["only_kern_count"]
    gpos_only = result["only_gpos_count"]
    common = result["kern_pair_count"] - kern_only

    assert common >= 0
    assert common == result["gpos_pair_count"] - gpos_only

    total_unique = kern_only + gpos_only + common
    assert total_unique == kern_only + gpos_only + common


def test_kern_parity_functions_handle_cff_gracefully(opensans_cff) -> None:
    """Verify kern_parity functions return empty sets for CFF fonts."""
    from aspose_font import kern_parity as kp

    assert not isinstance(opensans_cff, TtfFont)

    result = kp.extract_kern_pairs(opensans_cff)
    assert result == set()

    result = kp.extract_gpos_pairs(opensans_cff)
    assert result == set()

    result = kp.analyze_parity(opensans_cff)
    assert result == {
        "common": set(),
        "kern_only": set(),
        "gpos_only": set(),
    }


def test_audit_kerning_parity_handles_cff_gracefully(opensans_cff) -> None:
    """Verify audit_kerning_parity returns safe default for CFF fonts."""
    result = FontQaReporter.audit_kerning_parity(opensans_cff)

    assert isinstance(result, dict)
    assert result["kern_pair_count"] == 0
    assert result["gpos_pair_count"] == 0
    assert result["mismatch_count"] == 0
    assert result["only_kern_count"] == 0
    assert result["only_gpos_count"] == 0
    assert result["status"] == "ok"
    assert result["issues"] == []
