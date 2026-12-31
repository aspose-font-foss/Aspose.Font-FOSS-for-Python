# Test FontQaReporter designspace validation integration

import pathlib

from aspose_font.loader import FontLoader
from aspose_font.qa import FontQaReporter


def test_designspace_validation_valid(tmp_path: pathlib.Path):
    # Load a variable font from testdata
    font_path = pathlib.Path(__file__).resolve().parents[1] / "src" / "aspose_font" / "testdata" / "Roboto-VariableFont_wdth,wght.ttf"
    # Some repositories may have testdata under tests/testdata; adjust if needed
    if not font_path.exists():
        font_path = pathlib.Path(__file__).resolve().parents[1] / "testdata" / "Roboto-VariableFont_wdth,wght.ttf"
    font = FontLoader.open(str(font_path))

    designspace_xml = """<?xml version='1.0' encoding='UTF-8'?>
    <designspace>
      <axes>
        <axis tag='wght' minimum='100' default='400' maximum='900'/>
        <axis tag='wdth' minimum='75' default='100' maximum='125'/>
      </axes>
    </designspace>"""
    ds_path = tmp_path / "valid.designspace"
    ds_path.write_text(designspace_xml, encoding="utf-8")

    report = FontQaReporter.build(font, designspace_path=ds_path)
    payload = report.payload
    dv = payload.get("designspace_validation")
    assert dv is not None
    assert dv["errors"] == []
    assert dv["warnings"] == []
    assert dv["is_valid"] is True


def test_designspace_validation_invalid(tmp_path: pathlib.Path):
    # Load a variable font (same as above)
    font_path = pathlib.Path(__file__).resolve().parents[1] / "src" / "aspose_font" / "testdata" / "Roboto-VariableFont_wdth,wght.ttf"
    if not font_path.exists():
        font_path = pathlib.Path(__file__).resolve().parents[1] / "testdata" / "Roboto-VariableFont_wdth,wght.ttf"
    font = FontLoader.open(str(font_path))

    # Invalid designspace missing <axes>
    designspace_xml = """<?xml version='1.0' encoding='UTF-8'?>
    <designspace>
    </designspace>"""
    ds_path = tmp_path / "invalid.designspace"
    ds_path.write_text(designspace_xml, encoding="utf-8")

    report = FontQaReporter.build(font, designspace_path=ds_path)
    dv = report.payload.get("designspace_validation")
    assert dv is not None
    assert "Missing required <axes> element" in dv["errors"]
    assert dv["is_valid"] is False
