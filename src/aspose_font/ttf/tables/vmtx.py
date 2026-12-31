"""TTF vmtx table parser."""

from __future__ import annotations

from dataclasses import dataclass

from aspose_font._io import BinaryReader, BinaryWriter


@dataclass(slots=True)
class VMetric:
    advance_height: int
    top_side_bearing: int


@dataclass
class VmtxTable:
    metrics: list[VMetric]

    @classmethod
    def from_reader(
        cls,
        r: BinaryReader,
        num_glyphs: int,
        number_of_vmetrics: int,
        table_length: int,
    ) -> "VmtxTable":
        rr = BinaryReader(r.read_bytes(table_length))
        metrics: list[VMetric] = []
        for _ in range(number_of_vmetrics):
            metrics.append(VMetric(advance_height=rr.read_u16(), top_side_bearing=rr.read_i16()))

        last_ah = metrics[-1].advance_height if metrics else 0
        for _ in range(num_glyphs - number_of_vmetrics):
            metrics.append(VMetric(advance_height=last_ah, top_side_bearing=rr.read_i16()))

        return cls(metrics=metrics)

    def to_bytes(self, number_of_vmetrics: int) -> bytes:
        w = BinaryWriter()
        for metric in self.metrics[:number_of_vmetrics]:
            w.write_u16(metric.advance_height)
            w.write_i16(metric.top_side_bearing)
        for metric in self.metrics[number_of_vmetrics:]:
            w.write_i16(metric.top_side_bearing)
        return w.to_bytes()

    def get_metric(self, gid: int) -> VMetric:
        return self.metrics[gid]
