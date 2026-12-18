"""External PMC input ownership, sampled images and deterministic pulses."""
from dataclasses import dataclass
from bisect import bisect_right
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore


@dataclass(frozen=True, slots=True)
class Pulse:
    address: Address
    start_cycle: int
    duration_cycles: int
    on_value: bool = True

    @property
    def stop_cycle(self) -> int:
        return self.start_cycle + self.duration_cycles


class SampledImage:
    """Immutable, compact byte image with dict-compatible ``get``/index access."""

    def __init__(self, segments=None):
        self._segments = segments or {}
        self._starts = {area: tuple(start for start, _ in parts)
                        for area, parts in self._segments.items()}
        self._length = sum(len(data) for parts in self._segments.values() for _, data in parts)

    def get(self, key, default=None):
        try:
            area, byte = key
            parts = self._segments[area]
            starts = self._starts[area]
        except (TypeError, KeyError):
            return default
        index = bisect_right(starts, byte) - 1
        if index < 0:
            return default
        start, data = parts[index]
        offset = byte - start
        return data[offset] if offset < len(data) else default

    def __getitem__(self, key):
        value = self.get(key)
        if value is None:
            raise KeyError(key)
        return value

    def __iter__(self):
        for area, parts in self._segments.items():
            for start, data in parts:
                for byte in range(start, start + len(data)):
                    yield area, byte

    def __len__(self):
        return self._length


class InputController:
    def __init__(self, memory: MemoryStore, cycle_ms: int = 8):
        if cycle_ms not in (4, 8): raise ValueError("Chu kỳ cơ sở chỉ hỗ trợ 4 hoặc 8 ms")
        self.memory, self.cycle_ms = memory, cycle_ms
        self.pulses: list[Pulse] = []
        self.pressed: dict[str, Address] = {}
        self._press_state: dict[Address, tuple[bool, set[str]]] = {}
        self.sampled = SampledImage()
        self.sample_cycle: int | None = None

    def set_input(self, address: Address, value: bool) -> None:
        self._validate(address)
        if address in self._press_state:
            raise ValueError("Đầu vào đang được giữ bởi thao tác nhấn")
        if any(p.address == address and p.stop_cycle > (self.sample_cycle or 0) for p in self.pulses):
            raise ValueError("Đầu vào đang thuộc quyền điều khiển của một xung")
        self.memory.write_bit(address, value)

    def press(self, address: Address, token: str) -> None:
        self._validate(address)
        if token in self.pressed: return
        if any(p.address == address and p.stop_cycle > (self.sample_cycle or 0) for p in self.pulses):
            raise ValueError("Đầu vào đang thuộc quyền điều khiển của một xung")
        state = self._press_state.get(address)
        if state is None: state = (bool(self.memory.read_bit(address)), set())
        state[1].add(token)
        self._press_state[address] = state
        self.pressed[token] = address
        self.memory.write_bit(address, True)

    def release_press(self, token: str) -> bool:
        address = self.pressed.pop(token, None)
        if address is None: return False
        old, tokens = self._press_state[address]
        tokens.discard(token)
        if tokens:
            self._press_state[address] = (old, tokens)
        else:
            self._press_state.pop(address, None)
            self.memory.write_bit(address, old)
        return True

    def release_all_presses(self) -> None:
        for token in tuple(self.pressed): self.release_press(token)

    def schedule_pulse(self, address: Address, start_cycle: int, duration_cycles: int,
                       *, now_cycle: int = 0, on_value: bool = True) -> Pulse:
        self._validate(address)
        if start_cycle < now_cycle or duration_cycles <= 0:
            raise ValueError("Xung cần thời điểm bắt đầu từ chu kỳ kế tiếp và độ dài dương")
        if address in self._press_state:
            raise ValueError("Đầu vào đang được giữ bởi thao tác nhấn")
        candidate = Pulse(address, start_cycle, duration_cycles, on_value)
        if any(p.address == address and max(p.start_cycle, candidate.start_cycle) < min(p.stop_cycle, candidate.stop_cycle)
               for p in self.pulses):
            raise ValueError("Xung trên cùng bit đang chồng lấn")
        self.pulses.append(candidate)
        self.pulses.sort(key=lambda p: (p.start_cycle, p.address.area, p.address.byte, p.address.bit or 0))
        return candidate

    def begin_cycle(self, cycle: int) -> dict[Address, bool]:
        for pulse in self.pulses:
            if cycle == pulse.start_cycle: self.memory.write_bit(pulse.address, pulse.on_value)
            elif cycle == pulse.stop_cycle: self.memory.write_bit(pulse.address, not pulse.on_value)
        segments = {}
        for area in ("X", "F", "M"):
            spec = self.memory.specs.get(area)
            if spec:
                segments[area] = tuple(
                    (start, self.memory.snapshot_bytes(area, start, end - start + 1))
                    for start, end in spec.intervals or ((spec.start, spec.end),))
        self.sampled = SampledImage(segments)
        self.sample_cycle = cycle
        self.pulses = [p for p in self.pulses if p.stop_cycle >= cycle]
        return self.sampled

    def stop(self) -> None:
        for pulse in self.pulses:
            if pulse.start_cycle <= (self.sample_cycle or 0) < pulse.stop_cycle:
                self.memory.write_bit(pulse.address, not pulse.on_value)
        self.pulses.clear()
        self.release_all_presses()
        self.sampled = SampledImage()
        self.sample_cycle = None

    @staticmethod
    def _validate(address: Address) -> None:
        if address.bit is None or address.area not in {"X", "F", "M"}:
            raise ValueError("Chỉ được kích thích bit X/F/M")
