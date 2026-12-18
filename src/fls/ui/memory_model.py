"""Validated byte-page and numeric views for the memory monitor."""
from __future__ import annotations

from dataclasses import dataclass


def validate_width(width: int) -> int:
    if width not in (1, 2, 4):
        raise ValueError("Numeric view width must be 1, 2, or 4 bytes")
    return width


def format_numeric(data: bytes, *, signed: bool = False, base: int = 10) -> str:
    validate_width(len(data))
    if base not in (10, 16):
        raise ValueError("Numeric view base must be decimal or hexadecimal")
    value = int.from_bytes(data, "little", signed=signed)
    return f"0x{value & ((1 << (8 * len(data))) - 1):0{len(data) * 2}X}" if base == 16 else str(value)


def parse_numeric(text: str, *, width: int, signed: bool = False, base: int = 10) -> bytes:
    validate_width(width)
    if base not in (10, 16):
        raise ValueError("Numeric view base must be decimal or hexadecimal")
    value = int(text.strip(), base)
    low = -(1 << (width * 8 - 1)) if signed else 0
    high = (1 << (width * 8 - (1 if signed else 0))) - 1
    if not low <= value <= high:
        raise ValueError(f"Value must fit in {width} {'signed' if signed else 'unsigned'} byte(s)")
    return value.to_bytes(width, "little", signed=signed)


@dataclass(frozen=True, slots=True)
class MemoryRow:
    address: str
    raw_hex: str
    unsigned: int
    signed: int


class PagedMemoryModel:
    """Fixed-size pages over a validated memory area interval."""

    def __init__(self, area: str, start: int, end: int, page_size: int = 64):
        if not area or start < 0 or end < start or page_size <= 0:
            raise ValueError("Memory page requires a valid area, range, and positive page size")
        self.area = area.upper()
        self.start, self.end, self.page_size = start, end, page_size
        self.page = 0
        self._data = bytes(min(page_size, end - start + 1))

    @property
    def page_count(self) -> int:
        return (self.end - self.start + self.page_size) // self.page_size

    @property
    def page_start(self) -> int:
        return self.start + self.page * self.page_size

    @property
    def page_length(self) -> int:
        return min(self.page_size, self.end - self.page_start + 1)

    def set_page(self, page: int) -> int:
        self.page = min(max(int(page), 0), self.page_count - 1)
        self._data = bytes(self.page_length)
        return self.page

    def set_page_bytes(self, start: int, data: bytes) -> None:
        if start != self.page_start or len(data) != self.page_length:
            raise ValueError("Page response does not match the selected memory page")
        self._data = bytes(data)

    def rows(self) -> tuple[MemoryRow, ...]:
        return tuple(MemoryRow(f"{self.area}{self.page_start + offset}", f"{value:02X}", value,
                               value - 256 if value >= 128 else value)
                     for offset, value in enumerate(self._data))


class MemoryTableModel(PagedMemoryModel):
    """Explicitly named alias used by the memory table view."""


def byte_format(value: int, radix: int = 16) -> str:
    if not 0 <= value <= 255:
        raise ValueError("Byte value must be between 0 and 255")
    if radix == 16:
        return f"{value:02X}"
    if radix == 10:
        return str(value)
    if radix == 2:
        return f"{value:08b}"
    raise ValueError("Byte format radix must be 2, 10, or 16")
