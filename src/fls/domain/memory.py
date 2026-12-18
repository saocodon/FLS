"""Bounded shared byte storage with explicit width and signedness."""
from dataclasses import dataclass
from .addresses import Address


@dataclass(frozen=True, slots=True)
class AreaSpec:
    start: int
    end: int
    writable: bool = True
    intervals: tuple[tuple[int, int], ...] = ()
    protected_intervals: tuple[tuple[int, int], ...] = ()

    def contains(self, byte: int, width: int = 1) -> bool:
        end = byte + width - 1
        if width <= 0 or self.start > byte or end > self.end: return False
        ranges = self.intervals or ((self.start, self.end),)
        return any(start <= byte and end <= stop for start, stop in ranges)


class MemoryStore:
    def __init__(self, areas: dict[str, AreaSpec]):
        self.specs = {k.upper(): v for k, v in areas.items()}
        self.data = {k: bytearray(v.end - v.start + 1) for k, v in self.specs.items()}

    def _offset(self, address: Address, width: int = 1, *, write: bool = False) -> tuple[bytearray, int]:
        spec = self.specs.get(address.area)
        if spec is None or not spec.contains(address.byte, width):
            raise ValueError(f"Địa chỉ {address} ngoài vùng bộ nhớ")
        if write and not spec.writable:
            raise PermissionError(f"Vùng {address.area} chỉ đọc")
        if write and any(address.byte <= last and first <= address.byte + width - 1
                         for first, last in spec.protected_intervals):
            raise PermissionError(f"Vùng {address.area}{address.byte} được PMC quản lý và không thể ghi")
        return self.data[address.area], address.byte - spec.start

    def write_bytes(self, address: Address, data: bytes) -> None:
        if address.bit is not None or not data:
            raise ValueError("Cần địa chỉ byte và dữ liệu không rỗng")
        buf, offset = self._offset(address, len(data), write=True)
        buf[offset:offset + len(data)] = data

    def write_many(self, writes: tuple[tuple[Address, bytes], ...] | list[tuple[Address, bytes]]) -> None:
        """Validate every byte range before committing a multi-destination operation."""
        prepared = []
        for address, data in writes:
            if address.bit is not None or not data:
                raise ValueError("Atomic byte writes require byte addresses and non-empty data")
            buffer, offset = self._offset(address, len(data), write=True)
            prepared.append((buffer, offset, bytes(data)))
        backups = [(buffer, offset, bytes(buffer[offset:offset + len(data)]))
                   for buffer, offset, data in prepared]
        try:
            for buffer, offset, data in prepared:
                buffer[offset:offset + len(data)] = data
        except Exception:
            for buffer, offset, previous in backups:
                buffer[offset:offset + len(previous)] = previous
            raise

    def read(self, address: Address, width: int = 1, *, signed: bool = False) -> int:
        if address.bit is not None:
            if width != 1:
                raise ValueError("Địa chỉ bit chỉ đọc một bit")
            return self.read_bit(address)
        if width == 1:
            spec = self.specs.get(address.area)
            if spec is None or not spec.contains(address.byte):
                raise ValueError(f"Address {address} outside memory area")
            value = self.data[address.area][address.byte - spec.start]
            return value - 256 if signed and value >= 128 else value
        buf, offset = self._offset(address, width)
        return int.from_bytes(buf[offset:offset + width], "little", signed=signed)

    def snapshot_bytes(self, area: str, start: int, length: int) -> bytes:
        """Copy one whole profile-approved byte interval without per-byte Address objects."""
        area = area.upper()
        spec = self.specs.get(area)
        if length <= 0 or spec is None:
            raise ValueError("Vùng snapshot bộ nhớ không hợp lệ")
        end = start + length - 1
        ranges = spec.intervals or ((spec.start, spec.end),)
        if not any(first <= start and end <= last for first, last in ranges):
            raise ValueError("Snapshot phải nằm trọn trong một khoảng địa chỉ hợp lệ")
        data = self.data[area]
        offset = start - spec.start
        return bytes(memoryview(data)[offset:offset + length])

    def write(self, address: Address, value: int, width: int = 1, *, signed: bool = False) -> None:
        if address.bit is not None:
            if width != 1:
                raise ValueError("Địa chỉ bit chỉ ghi một bit")
            if value not in (0, 1):
                raise ValueError("Giá trị bit phải bằng 0 hoặc 1")
            self.write_bit(address, bool(value))
            return
        buf, offset = self._offset(address, width, write=True)
        buf[offset:offset + width] = value.to_bytes(width, "little", signed=signed)

    def read_bit(self, address: Address) -> int:
        if address.bit is None:
            raise ValueError("Cần địa chỉ bit")
        spec = self.specs.get(address.area)
        if spec is None or not spec.contains(address.byte):
            raise ValueError(f"Address {address} outside memory area")
        return (self.data[address.area][address.byte - spec.start] >> address.bit) & 1

    def write_bit(self, address: Address, value: bool) -> None:
        if address.bit is None:
            raise ValueError("Cần địa chỉ bit")
        buf, offset = self._offset(Address(address.area, address.byte), write=True)
        current = buf[offset]
        mask = 1 << address.bit
        buf[offset] = (current | mask) if value else (current & ~mask)

    def read_bcd(self, address: Address, width: int) -> int:
        raw = self.read(address, width)
        digits = []
        for shift in range(width * 2):
            digit = (raw >> (shift * 4)) & 0xF
            if digit > 9:
                raise ValueError("BCD không hợp lệ")
            digits.append(str(digit))
        return int("".join(reversed(digits)))
