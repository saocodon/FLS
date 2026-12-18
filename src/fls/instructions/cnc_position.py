"""Fixture-backed CNC position comparators PSGN2/SUB63 and PSGNL/SUB50."""
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.engine.cnc_fixture import CncFixtureSet


def _position_fixture(fixture: CncFixtureSet | None, path: int = 1) -> tuple[int, ...]:
    if fixture is None or "position" not in fixture.options:
        raise ValueError("PSGN yêu cầu position fixture có tọa độ trục")
    if not 1 <= path <= fixture.supported_paths:
        raise ValueError("PSGN path is outside the configured CNC paths")
    if fixture.path_axis_coordinates is not None:
        return fixture.path_axis_coordinates[path - 1]
    if path == 1 and fixture.axis_coordinates is not None:
        return fixture.axis_coordinates
    raise ValueError(f"PSGN fixture has no axis coordinates for path {path}")


def _error_flag(memory: MemoryStore, profile_name: str) -> Address:
    return Address("R", 9000, 0) if profile_name.upper() in {"A", "B"} else Address("Z", 0, 0)


def _signed32(memory: MemoryStore, read_byte, area: str, start: int) -> int:
    memory._offset(Address(area, start), 4)
    raw = bytes(read_byte(Address(area, start + offset)) for offset in range(4))
    return int.from_bytes(raw, "little", signed=True)


def execute_position_signal(op: str, args: tuple, memory: MemoryStore, read_byte,
                            fixture: CncFixtureSet | None, profile_name: str, act: bool) -> bool:
    """Evaluate one position window; never infer machine coordinates from memory."""
    if not act:
        return False
    error = _error_flag(memory, profile_name)
    memory._offset(error, 1, write=True)

    if op == "PSGN2":
        control, = args
        if control.bit is not None:
            raise ValueError("PSGN2 control data phải là địa chỉ byte")
        memory._offset(control, 2)
        first = bytes(read_byte(Address(control.area, control.byte + n)) for n in range(2))
        extended = first == b"\0\0"
        size = 12 if extended else 9
        memory._offset(control, size)
        raw = memory.snapshot_bytes(control.area, control.byte, size)
        if extended:
            path = raw[2] or 1
            axis = raw[3]
            low = int.from_bytes(raw[4:8], "little", signed=True)
            high = int.from_bytes(raw[8:12], "little", signed=True)
        else:
            path, axis = 1, raw[0]
            low = int.from_bytes(raw[1:5], "little", signed=True)
            high = int.from_bytes(raw[5:9], "little", signed=True)
        if fixture is None or not 1 <= path <= fixture.supported_paths or (not extended and fixture.supported_paths > 1):
            memory.write_bit(error, True)
            return False
        coordinates = _position_fixture(fixture, path)
        if not 1 <= axis <= len(coordinates):
            memory.write_bit(error, True)
            return False
        if low > high:
            raise ValueError("PSGN2 yêu cầu Position a ≤ Position b")
        memory.write_bit(error, False)
        return low <= coordinates[axis - 1] <= high

    if op == "PSGNL":
        control, output = args
        if control.bit is not None or output.bit is not None:
            raise ValueError("PSGNL control data và output phải là địa chỉ byte")
        memory._offset(control, 29)
        memory._offset(output, 1, write=True)
        if (control.area == output.area and control.byte <= output.byte < control.byte + 29):
            raise ValueError("PSGNL output không được chồng lấn control data")
        data = memory.snapshot_bytes(control.area, control.byte, 29)
        axis = data[0]
        if fixture is not None and fixture.supported_paths > 1:
            memory.write_bytes(output, b"\0")
            memory.write_bit(error, True)
            return False
        coordinates = _position_fixture(fixture)
        if not 1 <= axis <= len(coordinates):
            memory.write_bytes(output, b"\0")
            memory.write_bit(error, True)
            return False
        boundaries = tuple(int.from_bytes(data[1 + 4 * i:5 + 4 * i], "little", signed=True)
                           for i in range(7))
        if any(left >= right for left, right in zip(boundaries, boundaries[1:])):
            raise ValueError("PSGNL yêu cầu Position a < b < c < d < e < f < g")
        value = coordinates[axis - 1]
        bit = 7 - next((index for index, limit in enumerate(boundaries) if value <= limit), 7)
        memory.write_bytes(output, bytes((1 << bit,)))
        memory.write_bit(error, False)
        return True

    raise ValueError(f"Unknown position signal instruction {op}")
