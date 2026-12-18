"""Paged live/raw/sampled I/O projections for simulator observation frames."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class IoRow:
    address: str
    raw: int | None
    effective: int | None
    sampled: int | None
    bits: str


class IoTableModel:
    def __init__(self, area: str = "X", start: int = 0, end: int = 727, page_size: int = 32):
        if area.upper() not in {"X", "Y", "F", "M"}:
            raise ValueError("I/O table area must be X, Y, F, or M")
        if start < 0 or end < start or page_size <= 0:
            raise ValueError("I/O page range is invalid")
        self.area, self.start, self.end, self.page_size = area.upper(), start, end, page_size
        self.page = 0
        self._values: dict[int, tuple[int, int, int | None]] = {}

    @property
    def page_count(self) -> int:
        return (self.end - self.start + self.page_size) // self.page_size

    @property
    def page_start(self) -> int:
        return self.start + self.page * self.page_size

    @property
    def page_end(self) -> int:
        return min(self.end, self.page_start + self.page_size - 1)

    def set_area(self, area: str) -> None:
        area = area.upper()
        if area not in {"X", "Y", "F", "M"}:
            raise ValueError("I/O table area must be X, Y, F, or M")
        self.area = area
        self.page = 0

    def set_page(self, page: int) -> int:
        self.page = min(max(int(page), 0), self.page_count - 1)
        return self.page

    def update(self, values: dict[str, tuple[int, int, int | None]]) -> None:
        prefix = self.area
        parsed = {}
        for key, triple in values.items():
            if not key.startswith(prefix) or not key[len(prefix):].isdigit():
                continue
            if len(triple) != 3:
                raise ValueError("I/O frame values must contain raw, effective, and sampled bytes")
            raw, effective, sampled = triple
            if not 0 <= raw <= 255 or not 0 <= effective <= 255 or (
                    sampled is not None and not 0 <= sampled <= 255):
                raise ValueError("I/O frame byte values must be in 0..255")
            parsed[int(key[len(prefix):])] = (raw, effective, sampled)
        self._values.update(parsed)

    def rows(self) -> tuple[IoRow, ...]:
        rows = []
        for byte in range(self.page_start, self.page_end + 1):
            raw, effective, sampled = self._values.get(byte, (None, None, None))
            bit_text = "????????" if effective is None else "".join(
                "1" if effective & (1 << bit) else "0" for bit in range(7, -1, -1))
            rows.append(IoRow(f"{self.area}{byte}", raw, effective, sampled, bit_text))
        return tuple(rows)
