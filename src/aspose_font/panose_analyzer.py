"""PANOSE classification decoder and estimator."""

from __future__ import annotations

from typing import Any, Dict, Tuple


class PanoseAnalyzer:
    """PANOSE classification decoder and estimator."""

    FIELD_NAMES: list[str] = [
        'family_type',
        'serif_style',
        'weight',
        'proportion',
        'contrast',
        'stroke_var',
        'arm_style',
        'letter_form',
        'midline',
        'x_height',
    ]

    FIELD_RANGES: Dict[str, Tuple[int, int]] = {
        'family_type': (0, 5),
        'serif_style': (0, 9),
        'weight': (0, 9),
        'proportion': (0, 9),
        'contrast': (0, 9),
        'stroke_var': (0, 9),
        'arm_style': (0, 13),
        'letter_form': (0, 15),
        'midline': (0, 8),
        'x_height': (0, 10),
    }

    @classmethod
    def decode_panose(cls, panose_bytes: bytes) -> Dict[str, Any]:
        """Decode raw 10-byte PANOSE data into structured dictionary.

        Args:
            panose_bytes: Exactly 10 bytes of PANOSE data from OS/2 table

        Returns:
            Dictionary with all 10 PANOSE fields and 'raw' tuple

        Raises:
            ValueError: If panose_bytes length is not exactly 10
        """
        if len(panose_bytes) != 10:
            raise ValueError(f"PANOSE must be exactly 10 bytes, got {len(panose_bytes)}")

        values = tuple(int(b) for b in panose_bytes)
        raw = values

        result: Dict[str, Any] = {
            'family_type': values[0],
            'serif_style': values[1],
            'weight': values[2],
            'proportion': values[3],
            'contrast': values[4],
            'stroke_var': values[5],
            'arm_style': values[6],
            'letter_form': values[7],
            'midline': values[8],
            'x_height': values[9],
            'raw': raw,
        }

        return result

    @classmethod
    def is_all_zeros(cls, panose_bytes: bytes) -> bool:
        """Check if PANOSE bytes are all zeros.

        Args:
            panose_bytes: 10 bytes of PANOSE data

        Returns:
            True if all bytes are zero
        """
        return all(b == 0 for b in panose_bytes)

    @classmethod
    def is_monospace_proportion(cls, panose_bytes: bytes) -> bool:
        """Check if PANOSE proportion indicates monospace.

        Args:
            panose_bytes: 10 bytes of PANOSE data

        Returns:
            True if proportion is 6, 7, or 8
        """
        if len(panose_bytes) != 10:
            raise ValueError(f"PANOSE must be exactly 10 bytes, got {len(panose_bytes)}")

        proportion = panose_bytes[3]
        return proportion in (6, 7, 8)

    @classmethod
    def fix_panose(cls, panose_bytes: bytes) -> bytes:
        """Normalize PANOSE bytes to reasonable defaults.

        Args:
            panose_bytes: 10 bytes of PANOSE data

        Returns:
            Normalized 10 bytes with:
            - All-zero PANOSE replaced with defaults (family_type=2, weight=5, proportion=4)
            - All values clamped to valid ranges
        """
        if len(panose_bytes) != 10:
            raise ValueError(f"PANOSE must be exactly 10 bytes, got {len(panose_bytes)}")

        values = list(panose_bytes)

        if cls.is_all_zeros(panose_bytes):
            return bytes([2, 8, 5, 4, 5, 2, 2, 2, 2, 2])

        ranges = cls.FIELD_RANGES
        for i, value in enumerate(values):
            min_val, max_val = ranges[cls.FIELD_NAMES[i]]
            values[i] = max(min_val, min(value, max_val))

        return bytes(values)


def analyze_panose(os2_table: bytes) -> dict:
    """Analyze OS/2 table and extract decoded PANOSE classification.

    Args:
        os2_table: OS/2 table bytes

    Returns:
        Dictionary with all 10 PANOSE fields and 'raw' tuple

    Raises:
        ValueError: If OS/2 table is too short or PANOSE missing
    """
    if len(os2_table) < 46:
        raise ValueError(f"OS/2 table too short: {len(os2_table)} bytes (need at least 46)")

    panose_bytes = os2_table[36:46]

    return PanoseAnalyzer.decode_panose(panose_bytes)


def fix_panose(os2_table: bytes) -> bytes:
    """Normalize PANOSE in OS/2 table.

    Args:
        os2_table: OS/2 table bytes

    Returns:
        New OS/2 table bytes with normalized PANOSE (bytes 36-45)

    Raises:
        ValueError: If OS/2 table is too short
    """
    if len(os2_table) < 46:
        raise ValueError(f"OS/2 table too short: {len(os2_table)} bytes (need at least 46)")

    panose_bytes = os2_table[36:46]
    fixed_panose = PanoseAnalyzer.fix_panose(panose_bytes)

    result = bytearray(os2_table)
    result[36:46] = fixed_panose

    return bytes(result)
