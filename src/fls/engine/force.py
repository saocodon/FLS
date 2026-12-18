"""Bit-level force overlay. Raw process memory remains untouched."""
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Force:
    address: object
    value: bool
    command_id: int
    cycle: int


class ForceTable:
    def __init__(self, system_flag_area: str = "Z"):
        if system_flag_area not in {"R", "Z"}: raise ValueError("Vùng cờ hệ thống phải là R hoặc Z")
        self.system_flag_area = system_flag_area
        self._forces: dict[object, Force] = {}
        self._byte_masks: dict[tuple[str, int], tuple[int, int]] = {}

    def set(self, address, value: bool, command_id: int = 0, cycle: int = 0) -> Force:
        signal_areas = {"X", "Y", "F", "G", "M", "N", "R", "E"}
        protected = (address.area == "S" or
                     (address.area in {"X", "Y"} and 1000 <= address.byte <= 1127) or
                     (address.area == self.system_flag_area and
                      (address.area == "Z" or address.byte >= 9000)) or
                     (address.area in {"A", "K", "T", "C"} and address.byte >= 900))
        if address.bit is None or address.area not in signal_areas or protected:
            raise ValueError("Chỉ được force bit tín hiệu, không force vùng hệ thống")
        item = Force(address, bool(value), command_id, cycle)
        key = (address.area, address.byte)
        on_mask, off_mask = self._byte_masks.get(key, (0, 0))
        mask = 1 << address.bit
        previous = self._forces.get(address)
        if previous is not None:
            if previous.value: on_mask &= ~mask
            else: off_mask &= ~mask
        if value: on_mask |= mask
        else: off_mask |= mask
        if on_mask or off_mask: self._byte_masks[key] = (on_mask, off_mask)
        else: self._byte_masks.pop(key, None)
        self._forces[address] = item
        return item

    def release(self, address) -> bool:
        item = self._forces.pop(address, None)
        if item is None: return False
        key = (address.area, address.byte)
        on_mask, off_mask = self._byte_masks.get(key, (0, 0))
        mask = 1 << address.bit
        if item.value: on_mask &= ~mask
        else: off_mask &= ~mask
        if on_mask or off_mask: self._byte_masks[key] = (on_mask, off_mask)
        else: self._byte_masks.pop(key, None)
        return True

    def release_all(self) -> int:
        count = len(self._forces)
        self._forces.clear()
        self._byte_masks.clear()
        return count

    def get(self, address) -> bool | None:
        item = self._forces.get(address)
        return item.value if item else None

    def apply_byte(self, area: str, byte: int, value: int) -> int:
        on_mask, off_mask = self._byte_masks.get((area, byte), (0, 0))
        return (value | on_mask) & ~off_mask & 0xFF

    def items(self) -> tuple[Force, ...]:
        return tuple(self._forces.values())
