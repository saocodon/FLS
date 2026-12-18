"""Explicitly simulated CNC message-display responses."""
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.engine.cnc_fixture import CncFixtureSet


def execute_dispb(memory: MemoryStore, fixture: CncFixtureSet | None, profile_name: str,
                  act: bool, cycle: int, read_byte=None) -> tuple[str, ...] | None:
    """Update A9000+ status from a fixture-selected subset of requested messages."""
    if not act:
        return None
    if fixture is None or 'display' not in fixture.options:
        raise ValueError("DISPB thiếu fixture hoặc option display")
    count = {'A': 250, 'B': 250, 'C': 500, 'D': 750}[profile_name.upper()]
    request = (bytes(read_byte(Address('A', n)) for n in range(count)) if read_byte else
               memory.snapshot_bytes('A', 0, count))
    response = fixture.lookup(41, None, request, cycle)
    if response is None:
        if fixture.display_capacity is None or sum(value.bit_count() for value in request) > fixture.display_capacity:
            raise ValueError("DISPB thiếu fixture cho tập yêu cầu message")
        shown_data = request
    else:
        if response.delay_cycles != 0 or response.completion != 0 or len(response.data) != count:
            raise ValueError("DISPB fixture có trạng thái hoặc độ dài không hợp lệ")
        shown_data = response.data
    if any(shown & ~requested for shown, requested in zip(shown_data, request)):
        raise ValueError("DISPB fixture chứa message không được yêu cầu")
    memory.write_bytes(Address('A', 9000), shown_data)
    return tuple(f'A{byte}.{bit}' for byte, value in enumerate(shown_data)
                 for bit in range(8) if value & (1 << bit))
