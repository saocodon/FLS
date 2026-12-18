"""Fixture-backed EXIN/42 external-data-input handshake (manual 4.11.2)."""
from __future__ import annotations

from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.engine.cnc_fixture import CncFixtureSet
from fls.domain.program import CncRequest


def extended_exin_enabled(profile_context) -> bool:
    """CNC parameter 6300#7 (EEX) selects the six-byte control format."""
    if profile_context is None:
        return False
    raw = profile_context.parameters.get("6300", "0")
    try:
        value = int(str(raw), 0)
    except ValueError:
        try:
            value = int(str(raw), 10)
        except ValueError as exc:
            raise ValueError("CNC parameter 6300 must be an integer for EXIN/EEX") from exc
    return bool(value & (1 << 7))


def execute_exin(memory: MemoryStore, control: Address, fixtures: CncFixtureSet | None,
                 profile_name: str, profile_context, instruction_index: int, act: bool,
                 cycle: int, pending: dict, completed: dict) -> bool:
    """Run one EXIN handshake scan; return the W1 state for the following WRT.

    External data is copied to the selected G interface only after a matching,
    due fixture response exists and every target byte has been range-checked.
    A completed request remains complete until ACT falls, preventing replay.
    """
    if not act:
        pending.pop(instruction_index, None)
        completed.pop(instruction_index, None)
        return False
    if control.bit is not None:
        raise ValueError("EXIN control data requires a byte address")
    if fixtures is None or "external-input" not in fixtures.options:
        raise ValueError("EXIN requires an explicit external-input fixture")

    extended = extended_exin_enabled(profile_context)
    width = 6 if extended else 4
    control_bytes = memory.snapshot_bytes(control.area, control.byte, width)
    selector = control_bytes[0]
    path = 1 if selector in {0, 1} else selector
    if not 1 <= path <= fixtures.supported_paths:
        raise ValueError(f"EXIN path {path} is outside configured CNC fixture paths")
    request = control_bytes[1:width]
    route = (path, int(extended))
    key = (path, request, extended)
    if completed.get(instruction_index) == key:
        return True
    current_pending = pending.get(instruction_index)
    if current_pending is not None and (not isinstance(current_pending, CncRequest) or
            (current_pending.fixture_revision, current_pending.route, current_pending.request,
             current_pending.function_code) != (fixtures.revision, route, request, None)):
        pending.pop(instruction_index, None)

    response = fixtures.lookup(42, None, request, cycle)
    if response is None:
        future = any(item.sub_id == 42 and item.function_code is None and
                     item.request == request and item.effective_cycle > cycle
                     for item in fixtures.responses)
        if future:
            future_response = min((item for item in fixtures.responses
                                   if item.sub_id == 42 and item.function_code is None and
                                   item.request == request and item.effective_cycle > cycle),
                                  key=lambda item: item.effective_cycle)
            if current_pending is None or (current_pending.fixture_revision, current_pending.route,
                    current_pending.request, current_pending.function_code) != (
                    fixtures.revision, route, request, None):
                pending[instruction_index] = CncRequest(42, instruction_index, fixtures.revision,
                    None, request, route, cycle, future_response.effective_cycle,
                    fixtures.provenance or future_response.provenance)
            return False
        raise ValueError("EXIN has no matching external-input response fixture")
    expected_size = 5 if extended else 3
    if response.delay_cycles and response.effective_cycle == 0:
        raise ValueError("EXIN delayed fixture must specify its effective virtual cycle")
    if response.completion == 0 and len(response.data) != expected_size:
        raise ValueError(f"EXIN success fixture must return exactly {expected_size} interface bytes")
    if response.completion != 0 and response.data:
        raise ValueError("EXIN error response must not carry interface data")

    base = (path - 1) * 1000
    targets = [Address("G", base + offset) for offset in range(3)]
    if extended:
        targets.extend((Address("G", base + 210), Address("G", base + 211)))
    flag_area = "R" if profile_name.upper() in {"A", "B"} else "Z"
    error_flag = Address(flag_area, 9000 if flag_area == "R" else 0, 0)
    # Validate every write before changing memory, so an invalid tail cannot
    # leave the PMC interface partly updated.
    for address in targets:
        memory._offset(address, write=True)
    memory._offset(error_flag, write=True)
    if response.completion == 0:
        for address, value in zip(targets, response.data):
            memory.write(address, value)
    memory.write_bit(error_flag, response.completion != 0)
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True
