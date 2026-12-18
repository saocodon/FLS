"""Fixture-backed AXCTL/53 request, reset and completion semantics."""
from __future__ import annotations

from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.engine.cnc_fixture import CncFixtureSet
from fls.domain.program import CncRequest
from fls.instructions.registry import AXCTL_COMMANDS


def _group_location(group_number: int, supported_paths: int) -> tuple[int, int]:
    """Return (path, local DI/DO group index) from Table 4.11.5."""
    if group_number in {1, 2, 3, 4}:
        path, local = 1, group_number
    else:
        prefix, local = divmod(group_number, 1000)
        path = prefix + 1
    if not 1 <= path <= supported_paths or not 1 <= local <= 4:
        raise ValueError(f"AXCTL group {group_number} is outside configured CNC paths")
    return path, local


def execute_axctl(memory: MemoryStore, group_number: int, control: Address,
                  fixtures: CncFixtureSet | None, profile_name: str, instruction_index: int,
                  act: bool, reset: bool, cycle: int, pending: dict, completed: dict) -> bool:
    """Execute AXCTL control for one scan and return W1 for the connected WRT.

    CNC motion is never synthesized. A successful or failed deterministic
    response fixture is required before completion; RST always wins over ACT.
    """
    if control.bit is not None:
        raise ValueError("AXCTL control data requires a byte address")
    if fixtures is None or "axis-control" not in fixtures.options:
        raise ValueError("AXCTL requires an explicit axis-control fixture")
    path, local_group = _group_location(group_number, fixtures.supported_paths)
    group_byte = (path - 1) * 1000 + 142 + (local_group - 1) * 12
    reset_signal = Address("G", group_byte, 6)
    # The manual specifies ECLR=1 while RST is asserted; release it otherwise.
    memory.write_bit(reset_signal, bool(reset))
    if reset:
        pending.pop(instruction_index, None)
        completed.pop(instruction_index, None)
        return False
    if not act:
        pending.pop(instruction_index, None)
        completed.pop(instruction_index, None)
        return False

    control_data = memory.snapshot_bytes(control.area, control.byte, 8)
    if control_data[0] != 0:
        raise ValueError("AXCTL control data byte +0 is reserved and must be zero")
    if control_data[1] not in AXCTL_COMMANDS:
        raise ValueError(f"AXCTL command {control_data[1]:02X}H is not listed in manual 4.11.5")
    key = (group_number, control_data)
    if completed.get(instruction_index) == key:
        return True
    current_pending = pending.get(instruction_index)
    if current_pending is not None and (not isinstance(current_pending, CncRequest) or
            (current_pending.fixture_revision, current_pending.route, current_pending.request,
             current_pending.function_code) != (fixtures.revision, (group_number,), control_data, group_number)):
        pending.pop(instruction_index, None)

    response = fixtures.lookup(53, group_number, control_data, cycle)
    if response is None:
        future = any(item.sub_id == 53 and item.function_code == group_number and
                     item.request == control_data and item.effective_cycle > cycle
                     for item in fixtures.responses)
        if future:
            future_response = min((item for item in fixtures.responses
                                   if item.sub_id == 53 and item.function_code == group_number and
                                   item.request == control_data and item.effective_cycle > cycle),
                                  key=lambda item: item.effective_cycle)
            if current_pending is None or (current_pending.fixture_revision, current_pending.route,
                    current_pending.request, current_pending.function_code) != (
                    fixtures.revision, (group_number,), control_data, group_number):
                pending[instruction_index] = CncRequest(53, instruction_index, fixtures.revision,
                    group_number, control_data, (group_number,), cycle, future_response.effective_cycle,
                    fixtures.provenance or future_response.provenance)
            return False
        raise ValueError("AXCTL has no matching axis-control response fixture")
    if response.data:
        raise ValueError("AXCTL fixture response must not write undocumented data bytes")

    error_area = "R" if profile_name.upper() in {"A", "B"} else "Z"
    error_flag = Address(error_area, 9000 if error_area == "R" else 0, 0)
    memory._offset(error_flag, write=True)
    # The fixture's completion value is a simulator outcome. AXCTL's manual
    # exposes the operation-error bit and W1, not a CNC completion-code field.
    memory.write_bit(error_flag, response.completion != 0)
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True
