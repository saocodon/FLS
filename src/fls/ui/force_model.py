"""Stable, pageable view of active force overlays and their live values."""
from __future__ import annotations

from dataclasses import dataclass

from fls.domain.addresses import Address


@dataclass(frozen=True, slots=True)
class ForceRow:
    address: str
    value: bool
    raw: bool | None
    effective: bool | None


class ForceTableModel:
    def __init__(self, page_size: int = 64):
        if page_size <= 0:
            raise ValueError("Force table page size must be positive")
        self.page_size = page_size
        self.page = 0
        self._rows: tuple[ForceRow, ...] = ()

    @property
    def page_count(self) -> int:
        return max(1, (len(self._rows) + self.page_size - 1) // self.page_size)

    def update(self, forces: tuple[tuple[str, bool], ...],
               values: dict[str, tuple[int, int, int | None]]) -> None:
        result = []
        for address_text, forced in forces:
            address = Address.parse(address_text, bit_required=True)
            byte_values = values.get(f"{address.area}{address.byte}")
            raw = bool(byte_values[0] & (1 << address.bit)) if byte_values else None
            effective = bool(byte_values[1] & (1 << address.bit)) if byte_values else None
            result.append(ForceRow(str(address), bool(forced), raw, effective))
        self._rows = tuple(sorted(result, key=lambda row: Address.parse(row.address, bit_required=True)))
        self.page = min(self.page, self.page_count - 1)

    def set_page(self, page: int) -> int:
        self.page = min(max(int(page), 0), self.page_count - 1)
        return self.page

    def rows(self) -> tuple[ForceRow, ...]:
        start = self.page * self.page_size
        return self._rows[start:start + self.page_size]
