from __future__ import annotations

from dataclasses import dataclass

from aspose_font._font_base import Font, FontType
from aspose_font.converter import FontConverter
from aspose_font.loader import FontLoader
from aspose_font.ttf.font import TtfFont
from aspose_font.woff.woff1 import WoffFont
from aspose_font.woff.woff2 import Woff2Font


@dataclass(slots=True, frozen=True)
class TableSizeEntry:
    tag: str
    size_bytes: int


@dataclass(slots=True, frozen=True)
class FormatBenchmarkReport:
    font_label: str
    sfnt_bytes: int
    woff1_bytes: int
    woff2_bytes: int
    woff1_savings_percent: float
    woff2_savings_percent: float
    roundtrip_ok: bool
    largest_tables: list[TableSizeEntry]
    sfnt_table_count: int


class WebFormatBenchmarker:
    def __init__(self, largest_tables_count: int = 5):
        self.largest_tables_count = largest_tables_count

    def compare(self, font: Font, source_label: str | None = None) -> FormatBenchmarkReport:
        font_label = source_label or font.font_name or "unnamed"

        sfnt_bytes = self._serialize_sfnt(font)

        woff1_bytes, woff1_rt = self._serialize_woff1(font)
        woff2_bytes, woff2_rt = self._serialize_woff2(font)

        roundtrip_ok = woff1_rt and woff2_rt

        sfnt_table_count, largest_tables = self._get_sfnt_tables(font)

        sfnt_size = len(sfnt_bytes)
        woff1_size = len(woff1_bytes)
        woff2_size = len(woff2_bytes)

        woff1_savings = (1.0 - woff1_size / sfnt_size) * 100.0 if sfnt_size > 0 else 0.0
        woff2_savings = (1.0 - woff2_size / sfnt_size) * 100.0 if sfnt_size > 0 else 0.0

        return FormatBenchmarkReport(
            font_label=font_label,
            sfnt_bytes=sfnt_size,
            woff1_bytes=woff1_size,
            woff2_bytes=woff2_size,
            woff1_savings_percent=round(woff1_savings, 2),
            woff2_savings_percent=round(woff2_savings, 2),
            roundtrip_ok=roundtrip_ok,
            largest_tables=largest_tables,
            sfnt_table_count=sfnt_table_count,
        )

    def _serialize_sfnt(self, font: Font) -> bytes:
        return font.to_bytes()

    def _serialize_woff1(self, font: Font) -> tuple[bytes, bool]:
        try:
            woff1_font = FontConverter.convert(font, FontType.WOFF)
            woff1_bytes = woff1_font.to_bytes()

            rt_font = FontLoader.open(woff1_bytes)
            roundtrip_ok = isinstance(rt_font, WoffFont)

            return woff1_bytes, roundtrip_ok
        except Exception:
            return b"", False

    def _serialize_woff2(self, font: Font) -> tuple[bytes, bool]:
        try:
            woff2_font = FontConverter.convert(font, FontType.WOFF2)
            woff2_bytes = woff2_font.to_bytes()

            rt_font = FontLoader.open(woff2_bytes)
            roundtrip_ok = isinstance(rt_font, Woff2Font)

            return woff2_bytes, roundtrip_ok
        except Exception:
            return b"", False

    def _get_sfnt_tables(self, font: Font) -> tuple[int, list[TableSizeEntry]]:
        if isinstance(font, TtfFont):
            raw_tables = font.ttf_tables._raw
        else:
            sfnt = font.to_bytes()
            from aspose_font._io import BinaryReader

            r = BinaryReader(sfnt)
            r.seek(12)
            num_tables = r.read_u16()
            raw_tables = {}
            for _ in range(num_tables):
                tag = r.read_tag()
                r.read_u32()
                offset = r.read_u32()
                length = r.read_u32()
                raw_tables[tag] = sfnt[offset : offset + length]

        table_sizes = [
            TableSizeEntry(tag=tag, size_bytes=len(data)) for tag, data in raw_tables.items()
        ]
        table_sizes.sort(key=lambda x: x.size_bytes, reverse=True)
        largest = table_sizes[: self.largest_tables_count]

        return len(table_sizes), largest
