"""Window data helpers; machine positions come exclusively from fixtures."""
import struct

from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.engine.cnc_fixture import CncFixtureSet, CncResponse
from fls.domain.program import CncRequest
from fls.domain.profile import is_legacy_controller


def execute_windr28(memory: MemoryStore, control: Address, fixture: CncFixtureSet | None,
                    profile_name: str, act: bool, cycle: int, instruction_index: int = 0,
                    pending: dict | None = None, completed: dict | None = None) -> bool:
    """Apply high-speed machine-coordinate response for function 28 (§5.5.3)."""
    if not act:
        if pending is not None:
            pending.pop(instruction_index, None)
        if completed is not None:
            completed.pop(instruction_index, None)
        return False
    if control.bit is not None:
        raise ValueError("WINDR cần địa chỉ byte cho vùng điều khiển")
    function_code = memory.read(control, 2)
    if function_code == 442:
        return execute_windr_edge_tool_life(memory, control, fixture, cycle,
                                            instruction_index,
                                            pending if pending is not None else {},
                                            completed if completed is not None else {})
    if function_code == 330:
        return execute_windr_free_pot(memory, control, fixture, cycle,
                                      instruction_index,
                                      pending if pending is not None else {},
                                      completed if completed is not None else {})
    if function_code == 397:
        return execute_windr_oversize_free_pot(memory, control, fixture, cycle,
                                               instruction_index,
                                               pending if pending is not None else {},
                                               completed if completed is not None else {})
    if function_code == 366:
        return execute_windr_search_tool_data(memory, control, fixture, cycle,
                                              instruction_index,
                                              pending if pending is not None else {},
                                              completed if completed is not None else {})
    if function_code == 427:
        return execute_windr_free_pot_by_data(memory, control, fixture, cycle,
                                              instruction_index,
                                              pending if pending is not None else {},
                                              completed if completed is not None else {})
    if function_code == 424:
        return execute_windr_magazine_property(memory, control, fixture, cycle,
                                               instruction_index,
                                               pending if pending is not None else {},
                                               completed if completed is not None else {})
    if function_code == 426:
        return execute_windr_pot_property(memory, control, fixture, cycle,
                                          instruction_index,
                                          pending if pending is not None else {},
                                          completed if completed is not None else {})
    if function_code == 334:
        return execute_windr_tool_management_data(memory, control, fixture, profile_name,
                                                  cycle, instruction_index,
                                                  pending if pending is not None else {},
                                                  completed if completed is not None else {})
    if function_code == 440:
        return execute_windr_edge_data(memory, control, fixture, profile_name, cycle,
                                       instruction_index,
                                       pending if pending is not None else {},
                                       completed if completed is not None else {})
    if function_code == 15:
        return execute_windr_workpiece_offset(memory, control, fixture, profile_name, cycle)
    if function_code in {19, 155}:
        return execute_windr_setting_data(memory, control, fixture, profile_name,
                                          cycle, instruction_index,
                                          pending if pending is not None else {},
                                          completed if completed is not None else {})
    if function_code == 421:
        return execute_windr_tool_data_by_search(memory, control, fixture, profile_name,
                                                 cycle, instruction_index,
                                                 pending if pending is not None else {},
                                                 completed if completed is not None else {})
    if function_code == 429:
        return execute_windr_tool_geometry(memory, control, fixture, cycle,
                                           instruction_index,
                                           pending if pending is not None else {},
                                           completed if completed is not None else {})
    if function_code == 434:
        return execute_windr_free_tool_numbers(memory, control, fixture, cycle)
    if function_code == 409:
        return execute_windr_total_tool_life(memory, control, fixture, cycle,
                                              instruction_index,
                                              pending if pending is not None else {},
                                              completed if completed is not None else {})
    if function_code == 433:
        return execute_windr_detailed_alarms(memory, control, fixture, cycle,
                                             instruction_index,
                                             pending if pending is not None else {},
                                             completed if completed is not None else {})
    if function_code == 437:
        return execute_windr_macro_extended(memory, control, fixture, cycle,
                                            instruction_index,
                                            pending if pending is not None else {},
                                            completed if completed is not None else {})
    if function_code == 395:
        if fixture is None or "window" not in fixture.options:
            raise ValueError("WINDR/395 requires an explicit window fixture")
        memory._offset(control, 10, write=False)
        number = memory.read(Address(control.area, control.byte + 6), 2, signed=True)
        attribute = memory.read(Address(control.area, control.byte + 8), 2, signed=True)
        if attribute != 0:
            raise ValueError("WINDR/395 requires data attribute M=0")
        request = struct.pack("<hh", number, attribute)
        response = fixture.lookup(51, 395, request, cycle)
        if response is None:
            raise ValueError("WINDR/395 has no matching pitch-error fixture")
        if response.delay_cycles != 0 or response.completion not in {0, 3}:
            raise ValueError("WINDR/395 fixture has invalid high-speed timing/completion")
        if (response.completion == 0 and len(response.data) != 1) or (
                response.completion != 0 and response.data):
            raise ValueError("WINDR/395 fixture payload does not match its completion")
        total = 10 + len(response.data)
        memory._offset(control, total, write=True)
        updated = bytearray(memory.snapshot_bytes(control.area, control.byte, total))
        updated[2:4] = struct.pack("<H", response.completion)
        updated[4:6] = struct.pack("<H", len(response.data))
        if response.data:
            updated[10:] = response.data
        memory.write_bytes(control, bytes(updated))
        return True
    if function_code in {200, 201, 227, 228}:
        return execute_windr_tool_life_extended(memory, control, fixture, cycle)
    if function_code == 59:
        memory._offset(control, 12, write=False)
        number = struct.unpack("<i", memory.snapshot_bytes(control.area, control.byte + 6, 4))[0]
        decimal_places = memory.read(Address(control.area, control.byte + 10), 2, signed=True)
        return execute_windr59(memory, control, fixture, number, decimal_places, cycle)
    if function_code == 321:
        return execute_windr321(memory, control, fixture, cycle)
    header = memory.snapshot_bytes(control.area, control.byte, 10)
    code, _, length, number, axis = struct.unpack('<HHHhh', header)
    if code == 206:
        return execute_windr206(memory, control, fixture, number, cycle,
                                instruction_index, pending if pending is not None else {},
                                completed if completed is not None else {})
    if code == 413:
        return execute_windr413(memory, control, fixture, number, axis, cycle,
                                instruction_index, pending if pending is not None else {},
                                completed if completed is not None else {})
    if code == 33:
        return execute_windr33(memory, control, fixture, number, axis, cycle,
                               instruction_index, pending if pending is not None else {},
                               completed if completed is not None else {})
    if code == 32:
        return execute_windr32(memory, control, fixture, number, axis, cycle)
    if code == 156:
        return execute_windr156(memory, control, fixture, number, axis, cycle)
    if code == 0:
        if number != 0 or axis != 0:
            raise ValueError("WINDR/0 requires data number and attribute equal to zero")
        if fixture is None or "window" not in fixture.options:
            raise ValueError("WINDR/0 requires an explicit window fixture")
        request = struct.pack('<hh', number, axis)
        response = fixture.lookup(51, 0, request, cycle)
        if response is None:
            raise ValueError("WINDR/0 has no matching CNC system-information fixture")
        if response.delay_cycles != 0 or response.completion != 0 or len(response.data) != 14:
            raise ValueError("WINDR/0 requires a 14-byte high-speed success response")
        try:
            response.data.decode("ascii")
        except UnicodeDecodeError as exc:
            raise ValueError("WINDR/0 system identity fixture must contain ASCII bytes") from exc
        memory._offset(control, 24, write=True)
        updated = bytearray(memory.snapshot_bytes(control.area, control.byte, 24))
        updated[2:4] = struct.pack('<H', 0)
        updated[4:6] = struct.pack('<H', 14)
        updated[10:24] = response.data
        memory.write_bytes(control, bytes(updated))
        return True
    if code == 160:
        if axis != 0 or number < 0:
            raise ValueError("WINDR/160 requires a nonnegative group number and M=0")
        if fixture is None or "window" not in fixture.options:
            raise ValueError("WINDR/160 requires an explicit window fixture")
        request = struct.pack("<hh", number, axis)
        if "tool-life-management" not in fixture.options:
            response = CncResponse(51, 160, request, b"", 6, 0,
                                   "manual 5.6.13 tool-life-management option absent")
        else:
            response = fixture.lookup(51, 160, request, cycle)
            if response is None:
                raise ValueError("WINDR/160 has no matching tool-life-counter-type fixture")
        if response.delay_cycles != 0 or response.completion not in {0, 3, 6}:
            raise ValueError("WINDR/160 fixture has invalid speed or completion")
        if response.completion == 0:
            if len(response.data) != 2 or struct.unpack("<H", response.data)[0] not in {0, 1, 2}:
                raise ValueError("WINDR/160 counter type must be 0, 1, or 2 in two bytes")
        elif response.data:
            raise ValueError("WINDR/160 error response cannot contain result data")
        total = 10 + len(response.data)
        memory._offset(control, total, write=True)
        updated = bytearray(memory.snapshot_bytes(control.area, control.byte, total))
        updated[2:4] = struct.pack("<H", response.completion)
        updated[4:6] = struct.pack("<H", len(response.data))
        if response.data:
            updated[10:] = response.data
        memory.write_bytes(control, bytes(updated))
        return True
    if code in {43, 44, 45, 46, 47, 48, 49}:
        # §5.6.6–5.6.12: tool offsets, status, and tool number by group/tool.
        if number < 0 or axis < 0:
            raise ValueError(f"WINDR/{code} requires nonnegative group and tool/order numbers")
        if fixture is None or "window" not in fixture.options:
            raise ValueError(f"WINDR/{code} requires an explicit window fixture")
        request = struct.pack("<hh", number, axis)
        if "tool-life-management" not in fixture.options:
            response = CncResponse(51, code, request, b"", 6, 0,
                                   "manual 5.6 tool-life-management option absent")
        else:
            response = fixture.lookup(51, code, request, cycle)
            if response is None:
                raise ValueError(f"WINDR/{code} has no matching tool-life fixture")
        if response.delay_cycles != 0:
            raise ValueError(f"WINDR/{code} is high-speed and requires a same-scan fixture")
        if response.completion not in {0, 3, 4, 5, 6}:
            raise ValueError(f"WINDR/{code} fixture has an undocumented completion code")
        if response.completion == 0:
            if len(response.data) != 4:
                raise ValueError(f"WINDR/{code} success fixture must return one unsigned 4-byte value")
            if code in {47, 48} and struct.unpack("<I", response.data)[0] not in {0, 1, 2, 3}:
                raise ValueError(f"WINDR/{code} tool status must be 0, 1, 2, or 3")
        elif response.data:
            raise ValueError(f"WINDR/{code} error response cannot contain result data")
        total = 10 + len(response.data)
        memory._offset(control, total, write=True)
        updated = bytearray(memory.snapshot_bytes(control.area, control.byte, total))
        updated[2:4] = struct.pack("<H", response.completion)
        updated[4:6] = struct.pack("<H", len(response.data))
        if response.data:
            updated[10:] = response.data
        memory.write_bytes(control, bytes(updated))
        return True
    if code in {40, 41, 42}:
        # §5.6.3–5.6.5: per-group count, life value, and life counter.
        if axis != 0:
            raise ValueError(f"WINDR/{code} requires data attribute M=0")
        if number < 0:
            raise ValueError(f"WINDR/{code} requires a nonnegative tool group number")
        if fixture is None or "window" not in fixture.options:
            raise ValueError(f"WINDR/{code} requires an explicit window fixture")
        request = struct.pack("<hh", number, axis)
        if "tool-life-management" not in fixture.options:
            response = CncResponse(51, code, request, b"", 6, 0,
                                   f"manual 5.6 tool-life-management option absent")
        else:
            response = fixture.lookup(51, code, request, cycle)
            if response is None:
                raise ValueError(f"WINDR/{code} has no matching tool-life fixture")
        if response.delay_cycles != 0:
            raise ValueError(f"WINDR/{code} is high-speed and requires a same-scan fixture")
        if response.completion not in {0, 3, 6}:
            raise ValueError(f"WINDR/{code} fixture has an undocumented completion code")
        if (response.completion == 0 and len(response.data) != 4) or (
                response.completion != 0 and response.data):
            raise ValueError(f"WINDR/{code} fixture payload does not match its completion")
        total = 10 + len(response.data)
        memory._offset(control, total, write=True)
        updated = bytearray(memory.snapshot_bytes(control.area, control.byte, total))
        updated[2:4] = struct.pack("<H", response.completion)
        updated[4:6] = struct.pack("<H", len(response.data))
        if response.data:
            updated[10:] = response.data
        memory.write_bytes(control, bytes(updated))
        return True
    if code == 39:
        # §5.6.2 returns one unsigned 32-bit count of configured tool groups.
        if number != 0 or axis != 0:
            raise ValueError("WINDR/39 requires data number and attribute equal to zero")
        if fixture is None or "window" not in fixture.options:
            raise ValueError("WINDR/39 requires an explicit window fixture")
        request = struct.pack("<hh", number, axis)
        if "tool-life-management" not in fixture.options:
            response = CncResponse(51, 39, request, b"", 6, 0,
                                   "manual 5.6.2 tool-life-management option absent")
        else:
            response = fixture.lookup(51, 39, request, cycle)
            if response is None:
                raise ValueError("WINDR/39 has no matching tool-group-count fixture")
        if response.delay_cycles != 0:
            raise ValueError("WINDR/39 is high-speed and requires a same-scan fixture")
        if response.completion not in {0, 6}:
            raise ValueError("WINDR/39 fixture has an undocumented completion code")
        if (response.completion == 0 and len(response.data) != 4) or (
                response.completion != 0 and response.data):
            raise ValueError("WINDR/39 fixture payload does not match its completion")
        total = 10 + len(response.data)
        memory._offset(control, total, write=True)
        updated = bytearray(memory.snapshot_bytes(control.area, control.byte, total))
        updated[2:4] = struct.pack("<H", response.completion)
        updated[4:6] = struct.pack("<H", len(response.data))
        if response.data:
            updated[10:] = response.data
        memory.write_bytes(control, bytes(updated))
        return True
    if code == 38:
        # §5.6.1: one tool may be registered in several groups (up to 32).
        # The fixture carries one unsigned 32-bit group number per result.
        if number != 0:
            raise ValueError("WINDR/38 requires data number N=0")
        if fixture is None or "window" not in fixture.options:
            raise ValueError("WINDR/38 requires an explicit window fixture")
        if "tool-life-management" not in fixture.options:
            response = CncResponse(51, 38, struct.pack("<hh", number, axis), b"", 6, 0,
                                   "manual 5.6.1 tool-life-management option absent")
        elif axis < 0:
            response = CncResponse(51, 38, struct.pack("<hh", number, axis), b"", 4, 0,
                                   "manual 5.6.1 invalid tool number")
        else:
            request = struct.pack("<hh", number, axis)
            response = fixture.lookup(51, 38, request, cycle)
            if response is None:
                if any(item.sub_id == 51 and item.function_code == 38 and
                       item.request == request and item.effective_cycle > cycle
                       for item in fixture.responses):
                    raise ValueError("WINDR/38 is high-speed and cannot wait for a delayed fixture")
                raise ValueError("WINDR/38 has no matching tool-group fixture")
        if response.delay_cycles != 0:
            raise ValueError("WINDR/38 is high-speed and requires a same-scan fixture")
        if response.completion not in {0, 4, 5, 6}:
            raise ValueError("WINDR/38 fixture has an undocumented completion code")
        if response.completion == 0:
            if not 4 <= len(response.data) <= 128 or len(response.data) % 4:
                raise ValueError("WINDR/38 success fixture must contain 1..32 four-byte group numbers")
        elif response.data:
            raise ValueError("WINDR/38 error response cannot contain result data")
        total = 10 + len(response.data)
        memory._offset(control, total, write=True)
        updated = bytearray(memory.snapshot_bytes(control.area, control.byte, total))
        updated[2:4] = struct.pack("<H", response.completion)
        updated[4:6] = struct.pack("<H", len(response.data))
        if response.data:
            updated[10:] = response.data
        memory.write_bytes(control, bytes(updated))
        return True
    if code in {21, 23, 24, 25, 76, 90, 151}:
        request = struct.pack('<hh', number, axis)
        if fixture is None or 'window' not in fixture.options:
            raise ValueError(f"WINDR/{code} requires an explicit window fixture")
        if code not in {21, 151} and (number != 0 or axis != 0):
            raise ValueError(f"WINDR/{code} requires data number and attribute equal to zero")
        if code == 21 and not 0 <= axis <= 8:
            raise ValueError("WINDR/21 decimal-place attribute must be 0..8")
        if code == 151 and axis != 0:
            raise ValueError("WINDR/151 requires data attribute equal to zero")
        macro_option = code == 21 and "custom-macro-variables" in fixture.options
        extended_macro_range = "custom-macro-common-variable-addition" in fixture.options
        valid_macro_number = ((100 <= number <= (199 if extended_macro_range else 149)) or
                              (500 <= number <= (999 if extended_macro_range else 549)))
        if code == 151 and number not in {-1, 0, 1}:
            response = CncResponse(51, 151, request, b'', 3, 0,
                                   "manual 5.4.27 invalid data-number result")
        elif code == 21 and not macro_option:
            response = CncResponse(51, 21, request, b'', 1, 0,
                                   "manual 5.4.12 custom-macro option absent")
        elif code == 21 and not valid_macro_number:
            response = CncResponse(51, 21, request, b'', 3, 0,
                                   "manual 5.4.12 invalid common-variable number")
        else:
            response = fixture.lookup(51, code, request, cycle)
            if response is None:
                future = any(item.sub_id == 51 and item.function_code == code and
                             item.request == request and item.effective_cycle > cycle
                             for item in fixture.responses)
                if future:
                    raise ValueError(f"WINDR/{code} is high-speed and cannot wait for a delayed fixture")
                raise ValueError(f"WINDR/{code} has no matching CNC status fixture")
        if response.delay_cycles != 0:
            raise ValueError(f"WINDR/{code} is high-speed and requires a same-scan fixture")
        allowed = {21: {0, 1, 3, 4}, 23: {0}, 24: {0, 5}, 25: {0},
                   76: {0}, 90: {0}, 151: {0, 3}}[code]
        if response.completion not in allowed:
            raise ValueError(f"WINDR/{code} fixture has an undocumented completion code")
        widths = {21: 6, 23: 4, 24: 4, 25: 4, 76: 14, 90: 8}
        expected = (12 if number == -1 else 6) if code == 151 else widths.get(code, 0)
        if response.completion != 0 and response.data:
            raise ValueError(f"WINDR/{code} error response cannot contain result data")
        if response.completion == 0 and len(response.data) != expected:
            raise ValueError(f"WINDR/{code} fixture must return exactly {expected} data bytes")
        total = 10 + len(response.data)
        memory._offset(control, total, write=True)
        updated = bytearray(memory.snapshot_bytes(control.area, control.byte, total))
        updated[2:4] = struct.pack('<H', response.completion)
        updated[4:6] = struct.pack('<H', len(response.data))
        if response.data:
            updated[10:] = response.data
        memory.write_bytes(control, bytes(updated))
        return True
    if code == 13:
        request = struct.pack("<hh", number, axis)
        if fixture is None or "window" not in fixture.options:
            raise ValueError("WINDR/13 requires an explicit window fixture")
        if fixture.tool_offset_count is None or fixture.tool_offset_system is None:
            raise ValueError("WINDR/13 requires explicit tool-offset count and CNC system")
        allowed_types = {
            "machining-center": {0, 1, 2, 3},
            "lathe": set(range(0, 10)) | set(range(11, 15)),
            "milling-turning": {1009, 1010, 1011, 1012, 1014, 1015, 1017, 1018,
                                1019, 1023, 1024},
        }[fixture.tool_offset_system]
        invalid_number = not 1 <= number <= fixture.tool_offset_count
        invalid_type = axis not in allowed_types
        if invalid_number and invalid_type:
            raise ValueError("WINDR/13 invalid offset number and type have undocumented priority")
        if invalid_number:
            response = CncResponse(51, 13, request, b"", 3, 0,
                                   "manual 5.4.2 invalid offset-number result")
        elif invalid_type:
            response = CncResponse(51, 13, request, b"", 4, 0,
                                   "manual 5.4.2 invalid offset-type result")
        else:
            response = fixture.lookup(51, 13, request, cycle)
            if response is None:
                future = any(item.sub_id == 51 and item.function_code == 13 and
                             item.request == request and item.effective_cycle > cycle
                             for item in fixture.responses)
                if future:
                    raise ValueError("WINDR/13 is high-speed and cannot wait for a delayed fixture")
                raise ValueError("WINDR/13 has no matching tool-offset fixture")
        if response.delay_cycles != 0 or response.completion not in {0, 3, 4}:
            raise ValueError("WINDR/13 fixture has an invalid high-speed completion")
        if (response.completion == 0 and len(response.data) != 4) or (
                response.completion != 0 and response.data):
            raise ValueError("WINDR/13 requires exactly four signed result bytes")
        if response.completion == 0 and fixture.tool_offset_system == "lathe" and axis in {8, 9} and response.data[1:] != b"\0\0\0":
            raise ValueError("WINDR/13 virtual-tool-tip upper three bytes must be zero")
        total = 14
        memory._offset(control, total, write=True)
        updated = bytearray(memory.snapshot_bytes(control.area, control.byte, total))
        updated[2:4] = struct.pack("<H", response.completion)
        updated[4:6] = struct.pack("<H", len(response.data))
        if response.data:
            updated[10:14] = response.data
        memory.write_bytes(control, bytes(updated))
        return True
    if code in {17, 154}:
        request = struct.pack("<hh", number, axis)
        if fixture is None or "window" not in fixture.options:
            raise ValueError(f"WINDR/{code} requires an explicit window fixture")
        if fixture.axis_coordinates is not None:
            axis_count = len(fixture.axis_coordinates)
        elif fixture.path_axis_coordinates is not None:
            axis_count = len(fixture.path_axis_coordinates[0])
        else:
            axis_count = 0
        invalid_axis = axis != 0 and (axis_count == 0 or (axis != -1 and not 1 <= axis <= axis_count))
        macro_executor_parameter = 9000 <= number <= 9011
        if invalid_axis and macro_executor_parameter:
            raise ValueError(f"WINDR/{code} invalid-axis and reserved-parameter completion priority is undocumented")
        if macro_executor_parameter:
            response = CncResponse(51, code, request, b"", 3, 0,
                                   "manual 5.4.6 macro-executor parameter is not readable")
            selected_axes = 0
        elif invalid_axis:
            response = CncResponse(51, code, request, b"", 4, 0,
                                   "manual 5.4.6 invalid axis-selection result")
            selected_axes = 0
        else:
            selected_axes = axis_count if axis == -1 else 1
            response = fixture.lookup(51, code, request, cycle)
            if response is None:
                future = any(item.sub_id == 51 and item.function_code == code and
                             item.request == request and item.effective_cycle > cycle
                             for item in fixture.responses)
                if future:
                    raise ValueError(f"WINDR/{code} is high-speed and cannot wait for a delayed fixture")
                raise ValueError(f"WINDR/{code} has no matching CNC-parameter fixture")
        if response.delay_cycles != 0 or response.completion not in {0, 3, 4}:
            raise ValueError(f"WINDR/{code} fixture has an invalid high-speed completion")
        if response.completion != 0 and response.data:
            raise ValueError(f"WINDR/{code} error response cannot contain parameter data")
        if response.completion == 0:
            widths = dict(fixture.parameter_widths or ())
            width = widths.get(number)
            if width is None:
                raise ValueError(f"WINDR/{code} requires the fixture's CNC parameter width for N={number}")
            if selected_axes < 1 or len(response.data) != width * selected_axes:
                raise ValueError(f"WINDR/{code} parameter payload width does not match selected axes")
        total = 10 + len(response.data)
        memory._offset(control, total, write=True)
        updated = bytearray(memory.snapshot_bytes(control.area, control.byte, total))
        updated[2:4] = struct.pack("<H", response.completion)
        updated[4:6] = struct.pack("<H", len(response.data))
        if response.data:
            updated[10:] = response.data
        memory.write_bytes(control, bytes(updated))
        return True
    if code not in {26, 27, 28, 29, 30, 31, 34, 50, 74, 75, 91, 138, 153, 206, 207, 211, 226, 232, 428}:
        raise ValueError(f"WINDR function {code} chưa có handler")
    if number != 0 and code not in {30, 31, 34, 153, 207, 211, 226, 232, 428}:
        raise ValueError(f"WINDR/{code} yêu cầu data number bằng 0")
    if fixture is None or 'window' not in fixture.options:
        raise ValueError(f"WINDR/{code} thiếu fixture hoặc option window")
    if code in {26, 50} and axis != 0:
        raise ValueError(f"WINDR/{code} yêu cầu data attribute bằng 0")
    request = (struct.pack('<hh', number, axis) if code in {30, 31, 34}
               else struct.pack('<h', axis))
    response = fixture.lookup(51, code, request, cycle)
    if code in {26, 50} and response is None:
        future = any(item.sub_id == 51 and item.function_code == code and
                     item.request == struct.pack('<h', axis) and item.effective_cycle > cycle
                     for item in fixture.responses)
        if future:
            raise ValueError(f"WINDR/{code} is high-speed and cannot wait for a delayed fixture")
        kind = "actual-velocity" if code == 26 else "actual-spindle-speed"
        raise ValueError(f"WINDR/{code} has no matching {kind} fixture")
    if code in {26, 50}:
        if response.delay_cycles != 0 or response.completion != 0 or len(response.data) != 4:
            raise ValueError(f"WINDR/{code} fixture must return one 4-byte unsigned value in the current scan")
        memory._offset(control, 14, write=True)
        updated = bytearray(memory.snapshot_bytes(control.area, control.byte, 14))
        updated[2:4] = struct.pack('<H', 0)
        updated[4:6] = struct.pack('<H', 4)
        updated[10:14] = response.data
        memory.write_bytes(control, bytes(updated))
        return True
    if code == 138:
        if fixture.spindle_count is None:
            raise ValueError("WINDR/138 requires the fixture's serial spindle count")
        spindles = fixture.spindle_count
        if 1 <= axis <= spindles or 11 <= axis <= 10 + spindles:
            selected_spindles = 1
        elif -3 <= axis <= -1 and (-axis + 1) <= spindles:
            selected_spindles = -axis + 1
        elif -13 <= axis <= -11 and (-axis - 9) <= spindles:
            selected_spindles = -axis - 9
        else:
            response = CncResponse(51, 138, struct.pack('<h', axis), b'', 4, 0,
                                   "manual 5.5.12 invalid spindle-selection result")
            selected_spindles = 0
        if response is None:
            future = any(item.sub_id == 51 and item.function_code == 138 and
                         item.request == struct.pack('<h', axis) and item.effective_cycle > cycle
                         for item in fixture.responses)
            if future:
                raise ValueError("WINDR/138 is high-speed and cannot wait for a delayed fixture")
            raise ValueError("WINDR/138 has no matching spindle-speed fixture")
        expected_size = selected_spindles * 4
        if response.delay_cycles != 0 or response.completion not in (0, 4):
            raise ValueError("WINDR/138 fixture has an invalid high-speed completion")
        if (response.completion == 0 and len(response.data) != expected_size) or (
                response.completion == 4 and response.data):
            raise ValueError("WINDR/138 fixture data length does not match spindle selection")
        memory._offset(control, 10 + len(response.data), write=True)
        updated = bytearray(memory.snapshot_bytes(control.area, control.byte, 10 + len(response.data)))
        updated[2:4] = struct.pack('<H', response.completion)
        updated[4:6] = struct.pack('<H', len(response.data))
        if response.data:
            updated[10:] = response.data
        memory.write_bytes(control, bytes(updated))
        return True
    if code == 153:
        if axis != 0:
            raise ValueError("WINDR/153 requires data attribute M=0")
        if fixture.spindle_count is None:
            raise ValueError("WINDR/153 requires the fixture's serial spindle count")
        if 0 <= number < fixture.spindle_count:
            spindle_count = 1
        elif -3 <= number <= -1 and -number + 1 <= fixture.spindle_count:
            spindle_count = -number + 1
        else:
            raise ValueError("WINDR/153 data number does not select configured serial spindles")
        request = struct.pack('<h', number)
        response = fixture.lookup(51, 153, request, cycle)
        if response is None:
            future = any(item.sub_id == 51 and item.function_code == 153 and
                         item.request == request and item.effective_cycle > cycle
                         for item in fixture.responses)
            if future:
                raise ValueError("WINDR/153 is high-speed and cannot wait for a delayed fixture")
            raise ValueError("WINDR/153 has no matching spindle-load fixture")
        expected_size = spindle_count * 2
        if response.delay_cycles != 0 or response.completion != 0 or len(response.data) != expected_size:
            raise ValueError("WINDR/153 fixture must return unsigned 2-byte load per selected spindle")
        memory._offset(control, 10 + expected_size, write=True)
        updated = bytearray(memory.snapshot_bytes(control.area, control.byte, 10 + expected_size))
        updated[2:4] = struct.pack('<H', 0)
        updated[4:6] = struct.pack('<H', expected_size)
        updated[10:] = response.data
        memory.write_bytes(control, bytes(updated))
        return True
    if code == 207:
        if fixture.axis_coordinates is not None:
            axis_count = len(fixture.axis_coordinates)
        elif fixture.path_axis_coordinates is not None:
            axis_count = len(fixture.path_axis_coordinates[0])
        else:
            raise ValueError("WINDR/207 requires the fixture's controlled-axis count")
        invalid_number = number not in {11, 14, 15}
        invalid_axis = axis != -1 and not 1 <= axis <= axis_count
        request = struct.pack('<hh', number, axis)
        if invalid_number and invalid_axis:
            raise ValueError("WINDR/207 combined invalid data number and axis has no documented priority")
        if invalid_number:
            response = CncResponse(51, 207, request, b'', 3, 0,
                                   "manual 5.5.16 invalid data-number result")
        elif invalid_axis:
            response = CncResponse(51, 207, request, b'', 4, 0,
                                   "manual 5.5.16 invalid data-attribute result")
        else:
            response = fixture.lookup(51, 207, request, cycle)
            if response is None:
                future = any(item.sub_id == 51 and item.function_code == 207 and
                             item.request == request and item.effective_cycle > cycle
                             for item in fixture.responses)
                if future:
                    raise ValueError("WINDR/207 is high-speed and cannot wait for a delayed fixture")
                raise ValueError("WINDR/207 has no matching servo-data fixture")
        if response.delay_cycles != 0 or response.completion not in {0, 3, 4}:
            raise ValueError("WINDR/207 fixture has an invalid high-speed completion")
        width = 4 if number == 11 else 2
        selected = axis_count if axis == -1 else 1
        expected_size = width * selected
        if (response.completion == 0 and len(response.data) != expected_size) or (
                response.completion != 0 and response.data):
            raise ValueError("WINDR/207 fixture data width does not match number and axis selection")
        length = 10 + len(response.data)
        memory._offset(control, length, write=True)
        updated = bytearray(memory.snapshot_bytes(control.area, control.byte, length))
        updated[2:4] = struct.pack('<H', response.completion)
        updated[4:6] = struct.pack('<H', len(response.data))
        if response.data:
            updated[10:] = response.data
        memory.write_bytes(control, bytes(updated))
        return True
    if code == 211:
        if fixture.axis_coordinates is not None:
            axis_count = len(fixture.axis_coordinates)
        elif fixture.path_axis_coordinates is not None:
            axis_count = len(fixture.path_axis_coordinates[0])
        else:
            axis_count = 0
        spindle_count = fixture.spindle_count or 0
        if "abnormal-load-detection" not in fixture.options:
            raise ValueError("WINDR/211 requires the abnormal-load-detection option fixture")
        if number == 0:
            available = axis_count
            invalid_attribute = available == 0 or (axis != -1 and not 1 <= axis <= available)
        elif number == 1:
            available = spindle_count
            invalid_attribute = available == 0 or not (1 <= axis <= available or
                (-3 <= axis <= -1 and -axis + 1 <= available))
        else:
            raise ValueError("WINDR/211 supports data number 0 (servo) or 1 (spindle)")
        request = struct.pack('<hh', number, axis)
        if invalid_attribute:
            response = CncResponse(51, 211, request, b"", 4, 0,
                                   "manual 5.5.17 invalid data-attribute result")
            selected = 0
        else:
            selected = available if axis == -1 else (-axis + 1 if number == 1 and axis < 0 else 1)
            response = fixture.lookup(51, 211, request, cycle)
            if response is None:
                future = any(item.sub_id == 51 and item.function_code == 211 and
                             item.request == request and item.effective_cycle > cycle
                             for item in fixture.responses)
                if future:
                    raise ValueError("WINDR/211 is high-speed and cannot wait for a delayed fixture")
                raise ValueError("WINDR/211 has no matching estimated-disturbance-torque fixture")
        if response.delay_cycles != 0 or response.completion not in {0, 4}:
            raise ValueError("WINDR/211 fixture has an invalid high-speed completion")
        expected_size = selected * 2
        if (response.completion == 0 and len(response.data) != expected_size) or (
                response.completion == 4 and response.data):
            raise ValueError("WINDR/211 fixture data width does not match axis/spindle selection")
        length = 10 + len(response.data)
        memory._offset(control, length, write=True)
        updated = bytearray(memory.snapshot_bytes(control.area, control.byte, length))
        updated[2:4] = struct.pack('<H', response.completion)
        updated[4:6] = struct.pack('<H', len(response.data))
        if response.data:
            updated[10:] = response.data
        memory.write_bytes(control, bytes(updated))
        return True
    if code == 226:
        if fixture.fine_torque_axes is None:
            raise ValueError("WINDR/226 requires the CNC target-axis fixture for parameters 6360..6363")
        if axis != 0:
            raise ValueError("WINDR/226 requires data attribute M=0")
        selected_axes = fixture.fine_torque_axes
        valid_number = number == -1 or number in selected_axes
        option_enabled = "fine-torque-sensing" in fixture.options
        if not valid_number and not option_enabled:
            raise ValueError("WINDR/226 invalid-axis and missing-option completion priority is undocumented")
        request = struct.pack('<hh', number, axis)
        if not option_enabled:
            response = CncResponse(51, 226, request, b"", 6, 0,
                                   "manual 5.5.18 fine-torque option absent")
        elif not valid_number:
            response = CncResponse(51, 226, request, b"", 3, 0,
                                   "manual 5.5.18 invalid target-axis result")
        else:
            response = fixture.lookup(51, 226, request, cycle)
            if response is None:
                future = any(item.sub_id == 51 and item.function_code == 226 and
                             item.request == request and item.effective_cycle > cycle
                             for item in fixture.responses)
                if future:
                    raise ValueError("WINDR/226 is high-speed and cannot wait for a delayed fixture")
                raise ValueError("WINDR/226 has no matching fine-torque fixture response")
        if response.delay_cycles != 0 or response.completion not in {0, 1, 3, 6}:
            raise ValueError("WINDR/226 fixture has an invalid high-speed completion")
        expected_size = 6 * (len(selected_axes) if number == -1 else 1)
        if (response.completion == 0 and len(response.data) != expected_size) or (
                response.completion != 0 and response.data):
            raise ValueError("WINDR/226 data width does not match selected target axes")
        length = 10 + len(response.data)
        memory._offset(control, length, write=True)
        updated = bytearray(memory.snapshot_bytes(control.area, control.byte, length))
        updated[2:4] = struct.pack('<H', response.completion)
        updated[4:6] = struct.pack('<H', len(response.data))
        if response.data:
            updated[10:] = response.data
        memory.write_bytes(control, bytes(updated))
        return True
    if code == 428:
        if fixture.axis_coordinates is not None:
            axis_count = len(fixture.axis_coordinates)
        elif fixture.path_axis_coordinates is not None:
            axis_count = len(fixture.path_axis_coordinates[0])
        else:
            raise ValueError("WINDR/428 requires the fixture's CNC-path axis count")
        invalid_number = number not in {0, 1}
        invalid_axis = axis != -1 and not 1 <= axis <= axis_count
        if invalid_number and invalid_axis:
            raise ValueError("WINDR/428 combined invalid data number and axis has undocumented priority")
        request = struct.pack('<hh', number, axis)
        if invalid_number:
            response = CncResponse(51, 428, request, b"", 3, 0,
                                   "manual 5.5.23 invalid data-number result")
        elif invalid_axis:
            response = CncResponse(51, 428, request, b"", 4, 0,
                                   "manual 5.5.23 invalid data-attribute result")
        else:
            response = fixture.lookup(51, 428, request, cycle)
            if response is None:
                future = any(item.sub_id == 51 and item.function_code == 428 and
                             item.request == request and item.effective_cycle > cycle
                             for item in fixture.responses)
                if future:
                    raise ValueError("WINDR/428 is high-speed and cannot wait for a delayed fixture")
                raise ValueError("WINDR/428 has no matching actual-machine-position fixture")
        if response.delay_cycles != 0 or response.completion not in {0, 3, 4, 13}:
            raise ValueError("WINDR/428 fixture has an invalid high-speed completion")
        expected_size = 4 * (axis_count if axis == -1 else 1)
        if (response.completion == 0 and len(response.data) != expected_size) or (
                response.completion != 0 and response.data):
            raise ValueError("WINDR/428 fixture width does not match axis selection")
        length = 10 + len(response.data)
        memory._offset(control, length, write=True)
        updated = bytearray(memory.snapshot_bytes(control.area, control.byte, length))
        updated[2:4] = struct.pack('<H', response.completion)
        updated[4:6] = struct.pack('<H', len(response.data))
        if response.data:
            updated[10:] = response.data
        memory.write_bytes(control, bytes(updated))
        return True
    if code == 232:
        if fixture.fine_torque_axes is None:
            raise ValueError("WINDR/232 requires the CNC target-axis fixture for parameters 6360..6363")
        target_axes = fixture.fine_torque_axes
        range_request = number in target_axes
        item_count = 0
        if range_request:
            memory._offset(control, 16, write=False)
            range_values = memory.snapshot_bytes(control.area, control.byte + 10, 6)
            start = struct.unpack('<i', range_values[:4])[0]
            item_count = struct.unpack('<h', range_values[4:])[0]
            request = struct.pack('<hhH', number, axis, 6) + range_values
            attribute_valid = axis in {0, 1}
            length_valid = length == 6
            count = len(target_axes)
            maximum = {1: 524287, 2: 262143, 3: 131071, 4: 131071}[count]
            if axis == 1 and fixture.fine_torque_sample_preservation:
                maximum //= 2
            range_valid = 0 <= start <= maximum and 1 <= item_count <= 120
            if not length_valid and (not attribute_valid or not range_valid):
                raise ValueError("WINDR/232 combined invalid range request has undocumented error priority")
            invalid_reason = 2 if not length_valid else 4 if not attribute_valid else (
                5 if not range_valid else None)
        elif number == 0:
            request = struct.pack('<hh', number, axis)
            invalid_reason = None if axis in {0, 1} else 4
        elif 101 <= number <= 104:
            request = struct.pack('<hh', number, axis)
            number_valid = number - 100 in target_axes
            attribute_valid = axis in {0, 1}
            if not number_valid and not attribute_valid:
                raise ValueError("WINDR/232 invalid target and attribute have undocumented error priority")
            invalid_reason = 3 if not number_valid else 4 if not attribute_valid else None
        else:
            request = struct.pack('<hh', number, axis)
            if axis not in {0, 1}:
                raise ValueError("WINDR/232 invalid number and attribute have undocumented error priority")
            invalid_reason = 3
        option_enabled = "fine-torque-sensing" in fixture.options
        if invalid_reason is not None and not option_enabled:
            raise ValueError("WINDR/232 invalid request and missing-option completion priority is undocumented")
        if not option_enabled:
            response = CncResponse(51, 232, request, b"", 6, 0,
                                   "manual 5.5.19 fine-torque option absent")
        elif invalid_reason is not None:
            response = CncResponse(51, 232, request, b"", invalid_reason, 0,
                                   "manual 5.5.19 invalid request result")
        else:
            response = fixture.lookup(51, 232, request, cycle)
            if response is None:
                future = any(item.sub_id == 51 and item.function_code == 232 and
                             item.request == request and item.effective_cycle > cycle
                             for item in fixture.responses)
                if future:
                    raise ValueError("WINDR/232 is high-speed and cannot wait for a delayed fixture")
                raise ValueError("WINDR/232 has no matching fine-torque store fixture response")
        if response.delay_cycles != 0 or response.completion not in {0, 1, 2, 3, 4, 5, 6}:
            raise ValueError("WINDR/232 fixture has an invalid high-speed completion")
        if response.completion != 0 and response.data:
            raise ValueError("WINDR/232 error response cannot contain result data")
        if response.completion == 0:
            if number == 0:
                if len(response.data) != 4:
                    raise ValueError("WINDR/232 store counter requires a four-byte result")
                counter = struct.unpack('<i', response.data)[0]
                if not 0 <= counter <= 524288:
                    raise ValueError("WINDR/232 store counter is outside the documented 0..524288 range")
            if 101 <= number <= 104 and len(response.data) not in {0, 2}:
                raise ValueError("WINDR/232 latest value must return zero or two bytes")
            if range_request and (len(response.data) % 2 or len(response.data) > item_count * 2):
                raise ValueError("WINDR/232 range fixture exceeds requested item count or has odd width")
        range_output = range_request and response.completion == 0
        output_length = (6 + len(response.data)) if range_output else len(response.data)
        total_bytes = (16 + len(response.data)) if range_output else 10 + len(response.data)
        memory._offset(control, total_bytes, write=True)
        updated = bytearray(memory.snapshot_bytes(control.area, control.byte, total_bytes))
        updated[2:4] = struct.pack('<H', response.completion)
        updated[4:6] = struct.pack('<H', output_length)
        data_offset = 16 if range_output else 10
        if response.data:
            updated[data_offset:data_offset + len(response.data)] = response.data
        memory.write_bytes(control, bytes(updated))
        return True
    if code in {27, 29, 30, 31, 34, 74, 75, 91}:
        if fixture.axis_coordinates is not None:
            axis_count = len(fixture.axis_coordinates)
        elif fixture.path_axis_coordinates is not None:
            axis_count = len(fixture.path_axis_coordinates[0])
        else:
            raise ValueError(f"WINDR/{code} requires the fixture's controlled-axis count")
        invalid_axis = (not 1 <= axis <= axis_count) if code == 34 else (
            axis != -1 and not 1 <= axis <= axis_count)
        invalid_number = (code == 34 and number != 2) or (code in {30, 31} and number not in {0, 1})
        if invalid_number and invalid_axis:
            raise ValueError(f"WINDR/{code} combined invalid data number and axis has no documented priority")
        if code == 34 and number != 2:
            response = CncResponse(51, code, request, b'', 3, 0,
                                   "manual 5.5.7 invalid data-number result")
        elif code in {30, 31} and number not in {0, 1}:
            response = CncResponse(51, code, request, b'', 3, 0,
                                   f"manual 5.5.{code - 25} invalid data-number result")
        elif invalid_axis:
            section = {27: "5.5.2", 29: "5.5.4", 30: "5.5.5", 31: "5.5.6", 34: "5.5.7",
                       74: "5.5.9", 75: "5.5.10", 91: "5.5.11"}[code]
            response = CncResponse(51, code, request, b'', 4, 0,
                                   f"manual {section} invalid axis result")
        elif response is None:
            future = any(item.sub_id == 51 and item.function_code == code and
                         item.request == request and item.effective_cycle > cycle
                         for item in fixture.responses)
            if future:
                raise ValueError(f"WINDR/{code} is high-speed and cannot wait for a delayed fixture")
            kind = {27: "absolute-coordinate", 29: "skip-position",
                    30: "servo-delay", 31: "acceleration/deceleration-delay",
                    34: "feed-motor-load-current", 74: "relative-coordinate",
                    75: "remaining-travel", 91: "per-axis-actual-velocity"}[code]
            raise ValueError(f"WINDR/{code} has no matching {kind} fixture")
        expected_size = (2 if code == 34 else axis_count * 4 if axis == -1 else 4)
        valid_completions = (0, 3, 4) if code in {30, 31, 34} else (0, 4)
        if response.delay_cycles != 0 or response.completion not in valid_completions:
            raise ValueError(f"WINDR/{code} fixture has an invalid high-speed completion")
        if (response.completion == 0 and len(response.data) != expected_size) or (
                response.completion != 0 and response.data):
            raise ValueError(f"WINDR/{code} fixture data length does not match its axis selection")
        memory._offset(control, 10 + len(response.data), write=True)
        updated = bytearray(memory.snapshot_bytes(control.area, control.byte, 10 + len(response.data)))
        updated[2:4] = struct.pack('<H', response.completion)
        updated[4:6] = struct.pack('<H', len(response.data))
        if response.data:
            updated[10:] = response.data
        memory.write_bytes(control, bytes(updated))
        return True
    if code != 28:
        raise ValueError(f"WINDR function {code} has no handler")
    if response is None:
        if fixture.axis_coordinates is None:
            raise ValueError("WINDR/28 thiếu fixture cho trục yêu cầu")
        coordinates = fixture.axis_coordinates
        if axis == -1:
            data, completion = b''.join(struct.pack('<i', value) for value in coordinates), 0
        elif 1 <= axis <= len(coordinates):
            data, completion = struct.pack('<i', coordinates[axis - 1]), 0
        else:
            data, completion = b'', 4
        response = CncResponse(51, 28, struct.pack('<h', axis), data, completion, 0, fixture.provenance)
    if response.delay_cycles != 0:
        raise ValueError("WINDR/28 là high-speed và phải hoàn tất trong scan")
    if response.completion not in (0, 4):
        raise ValueError("WINDR/28 fixture có completion code không hợp lệ")
    if response.completion == 0:
        if (axis != -1 and axis < 1) or len(response.data) == 0 or len(response.data) % 4:
            raise ValueError("WINDR/28 fixture có axis hoặc độ dài dữ liệu không hợp lệ")
        if axis != -1 and len(response.data) != 4:
            raise ValueError("WINDR/28 một trục cần đúng 4 byte")
    elif response.data:
        raise ValueError("WINDR/28 lỗi không được chứa tọa độ thành công")
    flag = Address('R', 9000, 0) if profile_name.upper() in {'A', 'B'} else Address('Z', 0, 0)
    length = 10 + len(response.data)
    memory._offset(control, length, write=True)
    memory._offset(Address(flag.area, flag.byte), 1, write=True)
    updated = bytearray(memory.snapshot_bytes(control.area, control.byte, length))
    updated[2:4] = struct.pack('<H', response.completion)
    if response.completion == 0:
        updated[4:6] = struct.pack('<H', len(response.data))
        updated[10:] = response.data
    memory.write_bytes(control, bytes(updated))
    memory.write_bit(flag, response.completion != 0)
    return True


def execute_windr_edge_tool_life(memory: MemoryStore, control: Address,
                                 fixture: CncFixtureSet | None, cycle: int,
                                 instruction_index: int, pending: dict,
                                 completed: dict) -> bool:
    """Read edge-specific aggregate tool-life data (§5.7.28)."""
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDR/442 requires an explicit window fixture")
    memory._offset(control, 22, write=False)
    head = memory.snapshot_bytes(control.area, control.byte, 22)
    code, _, _, tool_type, life_count_type = struct.unpack("<HHHih", head[:12])
    edge_position = struct.unpack_from("<i", head, 14)[0]
    reserved = struct.unpack_from("<I", head, 18)[0]
    if reserved != 0:
        raise ValueError("WINDR/442 reserved input field at +18 must be zero")
    invalid = set()
    if not 1 <= tool_type <= 99_999_999:
        invalid.add((3, 1))
    if life_count_type not in {0, 1}:
        invalid.add((4, 0))
    if edge_position < 0:
        invalid.add((3, 96))
    if "multi-edge-tools" not in fixture.options:
        invalid.add((6, 0))
    if len(invalid) > 1:
        raise ValueError("WINDR/442 combined invalid fields have undocumented completion priority")
    expected = next(iter(invalid), None)
    request = struct.pack("<ihiI", tool_type, life_count_type, edge_position, reserved)
    route = (tool_type, life_count_type, edge_position)
    key = (fixture.revision, route, request)
    if completed.get(instruction_index) == key:
        return True
    current = pending.get(instruction_index)
    if current is not None and (not isinstance(current, CncRequest) or
            (current.fixture_revision, current.route, current.request, current.function_code) !=
            (fixture.revision, route, request, code)):
        pending.pop(instruction_index, None)
        current = None
    response = fixture.lookup(51, 442, request, cycle)
    if response is None:
        future = [item for item in fixture.responses if item.sub_id == 51 and
                  item.function_code == 442 and item.request == request and item.effective_cycle > cycle]
        if not future:
            raise ValueError("WINDR/442 has no matching edge tool-life fixture")
        due = min(future, key=lambda item: item.effective_cycle)
        if due.delay_cycles <= 0:
            raise ValueError("WINDR/442 is low-speed and requires a delayed response fixture")
        if current is None:
            pending[instruction_index] = CncRequest(51, instruction_index, fixture.revision,
                442, request, route, cycle, due.effective_cycle, fixture.provenance or due.provenance)
        return False
    if current is None or response.delay_cycles <= 0 or response.effective_cycle != current.due_cycle or \
            response.delay_cycles != current.due_cycle - current.submitted_cycle:
        raise ValueError("WINDR/442 response timing does not match a pending request")
    if response.completion not in {0, 3, 4, 5, 6}:
        raise ValueError("WINDR/442 fixture has an undocumented completion code")
    if expected is not None and response.completion != expected[0]:
        raise ValueError(f"WINDR/442 request requires completion {expected[0]}")
    if response.completion in {3, 5}:
        allowed_details = {3: {1, 28, 96}, 5: {95}}[response.completion]
        if response.detailed_completion not in allowed_details or response.data:
            raise ValueError("WINDR/442 error requires its documented detailed code and no data")
        if expected is not None and response.detailed_completion != expected[1]:
            raise ValueError(f"WINDR/442 request requires detailed completion {expected[1]}")
    elif response.detailed_completion != 0:
        raise ValueError("WINDR/442 detailed completion must be zero for this completion")
    if response.completion == 0:
        if len(response.data) != 32:
            raise ValueError("WINDR/442 success fixture must include edge/reserved fields and 24 data bytes")
        returned_edge, returned_reserved = struct.unpack_from("<iI", response.data)
        values = response.data[8:]
        returned_type, _, _, _, _, _, status, returned_count_type = struct.unpack("<IIIIIHBB", values)
        if ((edge_position != 0 and returned_edge != edge_position) or
                (edge_position == 0 and returned_edge <= 0) or returned_reserved != 0 or
                returned_type != tool_type or status not in {0, 1} or
                returned_count_type not in {0, 1, 2}):
            raise ValueError("WINDR/442 fixture contradicts the requested edge or documented result layout")
    elif response.data:
        raise ValueError("WINDR/442 error response cannot contain output data")
    total = 46
    memory._offset(control, total, write=True)
    updated = bytearray(memory.snapshot_bytes(control.area, control.byte, total))
    updated[2:4] = struct.pack("<H", response.completion)
    updated[4:6] = struct.pack("<H", 24)
    updated[12:14] = struct.pack("<H", response.detailed_completion)
    if response.data:
        updated[14:46] = response.data
    memory.write_bytes(control, bytes(updated))
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True


def execute_windr_free_pot(memory: MemoryStore, control: Address,
                           fixture: CncFixtureSet | None, cycle: int,
                           instruction_index: int, pending: dict,
                           completed: dict) -> bool:
    """Search the nearest free tool-management pot (Â§5.7.2, pp. 764-765)."""
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDR/330 requires an explicit window fixture")
    memory._offset(control, 18, write=False)
    original = memory.snapshot_bytes(control.area, control.byte, 18)
    code, _, _, magazine, direction, pot = struct.unpack("<HHHhhh", original[:12])
    detail_in = struct.unpack_from("<H", original, 12)[0]
    if code != 330 or detail_in != 0:
        raise ValueError("WINDR/330 requires detailed completion input=0")
    directions = {0, 10, 20, 30, 1, 11, -1, -11, 2, 12, -2, -12}
    expected = None
    if direction not in directions:
        expected = (4, 0)
    elif "tool-pair" not in fixture.options:
        expected = (6, 0)
    elif magazine < 0:
        expected = (3, 21)
    elif pot < 0:
        expected = (3, 22)
    request = original[:2] + original[4:12]
    route = (magazine, direction, pot)
    key = (fixture.revision, route, request)
    if completed.get(instruction_index) == key:
        return True
    current = pending.get(instruction_index)
    if current is not None and (not isinstance(current, CncRequest) or
            (current.fixture_revision, current.route, current.request, current.function_code) !=
            (fixture.revision, route, request, code)):
        pending.pop(instruction_index, None)
        current = None
    response = fixture.lookup(51, 330, request, cycle)
    if response is None:
        future = [item for item in fixture.responses if item.sub_id == 51 and
                  item.function_code == 330 and item.request == request and item.effective_cycle > cycle]
        if not future:
            raise ValueError("WINDR/330 has no matching free-pot fixture")
        due = min(future, key=lambda item: item.effective_cycle)
        if due.delay_cycles <= 0:
            raise ValueError("WINDR/330 is low-speed and requires a delayed response fixture")
        if current is None:
            pending[instruction_index] = CncRequest(51, instruction_index, fixture.revision,
                330, request, route, cycle, due.effective_cycle, fixture.provenance or due.provenance)
        return False
    if current is None or response.delay_cycles <= 0 or response.effective_cycle != current.due_cycle or \
            response.delay_cycles != current.due_cycle - current.submitted_cycle:
        raise ValueError("WINDR/330 response timing does not match a pending request")
    if response.completion not in {0, 3, 4, 6, 8, 13}:
        raise ValueError("WINDR/330 fixture has an undocumented completion code")
    if expected is not None and response.completion != expected[0]:
        raise ValueError(f"WINDR/330 request requires completion {expected[0]}")
    if response.completion == 3:
        if response.detailed_completion not in {21, 22} or response.data:
            raise ValueError("WINDR/330 completion 3 requires detailed code 21/22 and no data")
        if expected is not None and response.detailed_completion != expected[1]:
            raise ValueError(f"WINDR/330 request requires detailed completion {expected[1]}")
    elif response.detailed_completion != 0:
        raise ValueError("WINDR/330 detailed completion must be zero unless completion is 3")
    if response.completion == 0:
        if len(response.data) != 4:
            raise ValueError("WINDR/330 success fixture must contain a 4-byte magazine/pot result")
        result_magazine, result_pot = struct.unpack("<hh", response.data)
        if result_magazine < 0 or result_pot < 0:
            raise ValueError("WINDR/330 fixture returned a negative magazine or pot")
    elif response.data:
        raise ValueError("WINDR/330 error response cannot contain output data")
    memory._offset(control, 18, write=True)
    updated = bytearray(original)
    updated[2:4] = struct.pack("<H", response.completion)
    updated[4:6] = struct.pack("<H", 4)
    updated[12:14] = struct.pack("<H", response.detailed_completion)
    if response.data:
        updated[14:18] = response.data
    memory.write_bytes(control, bytes(updated))
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True


def execute_windr_free_tool_numbers(memory: MemoryStore, control: Address,
                                    fixture: CncFixtureSet | None, cycle: int) -> bool:
    """Read free multi-edge/tool-offset numbers (Â§5.7.24, pp. 830-831)."""
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDR/434 requires an explicit window fixture")
    memory._offset(control, 30, write=False)
    original = memory.snapshot_bytes(control.area, control.byte, 30)
    code, _, _, number, attribute, number2 = struct.unpack("<HHHhhh", original[:12])
    detail_in = struct.unpack_from("<H", original, 12)[0]
    if code != 434 or (number, attribute, number2, detail_in) != (0, 0, 0, 0):
        raise ValueError("WINDR/434 requires N=M=N2=0 and detailed completion input=0")
    request = original[:2] + original[4:12]
    if "tool-pair" not in fixture.options:
        response = fixture.lookup(51, 434, request, cycle)
        if response is None or response.completion != 6 or response.data or response.delay_cycles != 0:
            raise ValueError("WINDR/434 requires a high-speed completion-6 fixture when tool-pair option is absent")
    else:
        response = fixture.lookup(51, 434, request, cycle)
        if response is None:
            raise ValueError("WINDR/434 has no matching free-tool-number fixture")
    if response.delay_cycles != 0 or response.completion not in {0, 6}:
        raise ValueError("WINDR/434 fixture has an undocumented completion or non-high-speed timing")
    if response.completion == 0:
        if len(response.data) != 16:
            raise ValueError("WINDR/434 success fixture must contain eight signed 16-bit values")
        values = struct.unpack("<8h", response.data)
        if any(value < -2 for value in values):
            raise ValueError("WINDR/434 free-number values must use -2, -1, or a positive number")
        if values[5:] != (-2, -2, -2):
            raise ValueError("WINDR/434 reserved values must all be -2")
    elif response.data:
        raise ValueError("WINDR/434 completion 6 cannot contain data")
    memory._offset(control, 30, write=True)
    updated = bytearray(original)
    updated[2:4] = struct.pack("<H", response.completion)
    updated[4:6] = struct.pack("<H", 16)
    updated[12:14] = b"\0\0"
    if response.data:
        updated[14:30] = response.data
    memory.write_bytes(control, bytes(updated))
    return True


def execute_windr_oversize_free_pot(memory: MemoryStore, control: Address,
                                    fixture: CncFixtureSet | None, cycle: int,
                                    instruction_index: int, pending: dict,
                                    completed: dict) -> bool:
    """Search an oversize-compatible free pot (Â§5.7.10, pp. 790-791)."""
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDR/397 requires an explicit window fixture")
    memory._offset(control, 20, write=False)
    original = memory.snapshot_bytes(control.area, control.byte, 20)
    code, _, _, magazine, direction, pot = struct.unpack("<HHHhhh", original[:12])
    detail_in = struct.unpack_from("<H", original, 12)[0]
    geometry = struct.unpack_from("<h", original, 14)[0]
    if code != 397 or detail_in != 0:
        raise ValueError("WINDR/397 requires detailed completion input=0")
    directions = {0, 10, 20, 30, 1, 11, -1, -11, 2, 12, -2, -12}
    expected = None
    if direction not in directions:
        expected = (4, 0)
    elif "tool-pair" not in fixture.options or "oversize-tools" not in fixture.options:
        expected = (6, 0)
    elif magazine < 0:
        expected = (3, 21)
    elif pot < 0:
        expected = (3, 22)
    elif geometry < 0:
        expected = (3, 26)
    request = original[:2] + original[4:12] + original[14:16]
    route = (magazine, direction, pot, geometry)
    key = (fixture.revision, route, request)
    if completed.get(instruction_index) == key:
        return True
    current = pending.get(instruction_index)
    if current is not None and (not isinstance(current, CncRequest) or
            (current.fixture_revision, current.route, current.request, current.function_code) !=
            (fixture.revision, route, request, code)):
        pending.pop(instruction_index, None)
        current = None
    response = fixture.lookup(51, 397, request, cycle)
    if response is None:
        future = [item for item in fixture.responses if item.sub_id == 51 and
                  item.function_code == 397 and item.request == request and item.effective_cycle > cycle]
        if not future:
            raise ValueError("WINDR/397 has no matching oversize free-pot fixture")
        due = min(future, key=lambda item: item.effective_cycle)
        if due.delay_cycles <= 0:
            raise ValueError("WINDR/397 is low-speed and requires a delayed response fixture")
        if current is None:
            pending[instruction_index] = CncRequest(51, instruction_index, fixture.revision,
                397, request, route, cycle, due.effective_cycle, fixture.provenance or due.provenance)
        return False
    if current is None or response.delay_cycles <= 0 or response.effective_cycle != current.due_cycle or \
            response.delay_cycles != current.due_cycle - current.submitted_cycle:
        raise ValueError("WINDR/397 response timing does not match a pending request")
    if response.completion not in {0, 3, 4, 6, 8, 13}:
        raise ValueError("WINDR/397 fixture has an undocumented completion code")
    if expected is not None and response.completion != expected[0]:
        raise ValueError(f"WINDR/397 request requires completion {expected[0]}")
    if response.completion == 3:
        if response.detailed_completion not in {21, 22, 26} or response.data:
            raise ValueError("WINDR/397 completion 3 requires detailed code 21/22/26 and no data")
        if expected is not None and response.detailed_completion != expected[1]:
            raise ValueError(f"WINDR/397 request requires detailed completion {expected[1]}")
    elif response.detailed_completion != 0:
        raise ValueError("WINDR/397 detailed completion must be zero unless completion is 3")
    if response.completion == 0:
        if len(response.data) != 4:
            raise ValueError("WINDR/397 success fixture must contain a 4-byte magazine/pot result")
        result_magazine, result_pot = struct.unpack("<hh", response.data)
        if result_magazine < 0 or result_pot < 0:
            raise ValueError("WINDR/397 fixture returned a negative magazine or pot")
    elif response.data:
        raise ValueError("WINDR/397 error response cannot contain output data")
    memory._offset(control, 20, write=True)
    updated = bytearray(original)
    updated[2:4] = struct.pack("<H", response.completion)
    updated[4:6] = struct.pack("<H", 4)
    updated[12:14] = struct.pack("<H", response.detailed_completion)
    if response.data:
        updated[16:20] = response.data
    memory.write_bytes(control, bytes(updated))
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True


def execute_windr_search_tool_data(memory: MemoryStore, control: Address,
                                   fixture: CncFixtureSet | None, cycle: int,
                                   instruction_index: int, pending: dict,
                                   completed: dict) -> bool:
    """Search tool data by a customized data field (Â§5.7.8, pp. 787-788)."""
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDR/366 requires an explicit window fixture")
    memory._offset(control, 18, write=False)
    original = memory.snapshot_bytes(control.area, control.byte, 18)
    code, _, _, custom_number, low_word, high_word = struct.unpack("<HHHhhh", original[:12])
    detail_in = struct.unpack_from("<H", original, 12)[0]
    if code != 366 or detail_in != 0:
        raise ValueError("WINDR/366 requires detailed completion input=0")
    maximum = 40 if "custom-data-extension-5-40" in fixture.options else (
        20 if "custom-data-extension-5-20" in fixture.options else 4)
    expected = None
    if custom_number < 0:
        expected = (3, 1)
    elif custom_number > maximum:
        expected = (3, 2)
    elif "tool-life-management" not in fixture.options:
        expected = (6, 0)
    request = original[:2] + original[4:12]
    route = (custom_number, low_word, high_word)
    key = (fixture.revision, route, request)
    if completed.get(instruction_index) == key:
        return True
    current = pending.get(instruction_index)
    if current is not None and (not isinstance(current, CncRequest) or
            (current.fixture_revision, current.route, current.request, current.function_code) !=
            (fixture.revision, route, request, code)):
        pending.pop(instruction_index, None)
        current = None
    response = fixture.lookup(51, 366, request, cycle)
    if response is None:
        future = [item for item in fixture.responses if item.sub_id == 51 and
                  item.function_code == 366 and item.request == request and item.effective_cycle > cycle]
        if not future:
            raise ValueError("WINDR/366 has no matching customized-data search fixture")
        due = min(future, key=lambda item: item.effective_cycle)
        if due.delay_cycles <= 0:
            raise ValueError("WINDR/366 is low-speed and requires a delayed response fixture")
        if current is None:
            pending[instruction_index] = CncRequest(51, instruction_index, fixture.revision,
                366, request, route, cycle, due.effective_cycle, fixture.provenance or due.provenance)
        return False
    if current is None or response.delay_cycles <= 0 or response.effective_cycle != current.due_cycle or \
            response.delay_cycles != current.due_cycle - current.submitted_cycle:
        raise ValueError("WINDR/366 response timing does not match a pending request")
    if response.completion not in {0, 3, 6}:
        raise ValueError("WINDR/366 fixture has an undocumented completion code")
    if expected is not None and response.completion != expected[0]:
        raise ValueError(f"WINDR/366 request requires completion {expected[0]}")
    if response.completion == 3:
        if response.detailed_completion not in {1, 2, 3}:
            raise ValueError("WINDR/366 completion 3 requires detailed code 1, 2 or 3")
        if expected is not None and response.detailed_completion != expected[1]:
            raise ValueError(f"WINDR/366 request requires detailed completion {expected[1]}")
    elif response.detailed_completion != 0:
        raise ValueError("WINDR/366 detailed completion must be zero unless completion is 3")
    if response.completion == 0 and len(response.data) != 4:
        raise ValueError("WINDR/366 success fixture must return a 4-byte magazine/pot result")
    if response.completion == 3 and response.detailed_completion == 3 and response.data:
        raise ValueError("WINDR/366 data-not-found result must have no output data")
    if response.completion and response.data:
        raise ValueError("WINDR/366 error response cannot contain output data")
    memory._offset(control, 18, write=True)
    updated = bytearray(original)
    updated[2:4] = struct.pack("<H", response.completion)
    updated[4:6] = struct.pack("<H", len(response.data))
    updated[12:14] = struct.pack("<H", response.detailed_completion)
    if response.data:
        updated[14:18] = response.data
    memory.write_bytes(control, bytes(updated))
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True


def execute_windr_free_pot_by_data(memory: MemoryStore, control: Address,
                                   fixture: CncFixtureSet | None, cycle: int,
                                   instruction_index: int, pending: dict,
                                   completed: dict) -> bool:
    """Search a free pot constrained by search-kind data (Â§5.7.20, pp. 820-822)."""
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDR/427 requires an explicit window fixture")
    memory._offset(control, 38, write=False)
    original = memory.snapshot_bytes(control.area, control.byte, 38)
    code, _, _, magazine, direction, pot = struct.unpack("<HHHhhh", original[:12])
    detail_in = struct.unpack_from("<H", original, 12)[0]
    search_kind = struct.unpack_from("<h", original, 14)[0]
    reserved1 = struct.unpack_from("<H", original, 16)[0]
    search_data = original[18:22]
    reserved2 = original[22:34]
    if code != 427 or detail_in != 0 or reserved1 != 0 or reserved2 != bytes(12):
        raise ValueError("WINDR/427 requires detailed completion and reserved fields to be zero")
    directions = {0, 10, 20, 30, 1, 11, -1, -11, 2, 12, -2, -12}
    expected = None
    if direction not in directions:
        expected = (4, 0)
    elif magazine < 0:
        expected = (3, 21)
    elif pot < 0:
        expected = (3, 22)
    elif not 0 <= search_kind <= 16:
        expected = (3, 100)
    elif search_kind == 1 and not 1 <= struct.unpack("<I", search_data)[0] <= 20:
        expected = (3, 101)
    elif "tool-pair" not in fixture.options:
        expected = (6, 0)
    request = original[:2] + original[4:12] + original[14:22]
    route = (magazine, direction, pot, search_kind, search_data)
    key = (fixture.revision, route, request)
    if completed.get(instruction_index) == key:
        return True
    current = pending.get(instruction_index)
    if current is not None and (not isinstance(current, CncRequest) or
            (current.fixture_revision, current.route, current.request, current.function_code) !=
            (fixture.revision, route, request, code)):
        pending.pop(instruction_index, None)
        current = None
    response = fixture.lookup(51, 427, request, cycle)
    if response is None:
        future = [item for item in fixture.responses if item.sub_id == 51 and
                  item.function_code == 427 and item.request == request and item.effective_cycle > cycle]
        if not future:
            raise ValueError("WINDR/427 has no matching specified-data free-pot fixture")
        due = min(future, key=lambda item: item.effective_cycle)
        if due.delay_cycles <= 0:
            raise ValueError("WINDR/427 is low-speed and requires a delayed response fixture")
        if current is None:
            pending[instruction_index] = CncRequest(51, instruction_index, fixture.revision,
                427, request, route, cycle, due.effective_cycle, fixture.provenance or due.provenance)
        return False
    if current is None or response.delay_cycles <= 0 or response.effective_cycle != current.due_cycle or \
            response.delay_cycles != current.due_cycle - current.submitted_cycle:
        raise ValueError("WINDR/427 response timing does not match a pending request")
    if response.completion not in {0, 3, 4, 6, 13}:
        raise ValueError("WINDR/427 fixture has undocumented completion")
    if expected is not None and response.completion != expected[0]:
        raise ValueError(f"WINDR/427 request requires completion {expected[0]}")
    if response.completion == 3:
        if response.detailed_completion not in {21,22,100,101} or response.data:
            raise ValueError("WINDR/427 completion 3 requires detailed code 21/22/100/101 and no data")
        if expected is not None and response.detailed_completion != expected[1]:
            raise ValueError(f"WINDR/427 request requires detailed completion {expected[1]}")
    elif response.detailed_completion != 0:
        raise ValueError("WINDR/427 detailed completion must be zero unless completion is 3")
    if response.completion == 0:
        if len(response.data) != 4:
            raise ValueError("WINDR/427 success fixture must return magazine and pot")
        result_magazine, result_pot = struct.unpack("<hh", response.data)
        if result_magazine < 0 or result_pot < 0:
            raise ValueError("WINDR/427 fixture returned negative magazine/pot")
    elif response.data:
        raise ValueError("WINDR/427 error response cannot contain data")
    memory._offset(control, 38, write=True)
    updated = bytearray(original)
    updated[2:4] = struct.pack("<H", response.completion)
    updated[4:6] = struct.pack("<H", 4)
    updated[12:14] = struct.pack("<H", response.detailed_completion)
    if response.data:
        updated[34:38] = response.data
    memory.write_bytes(control, bytes(updated))
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True


def execute_windr_total_tool_life(memory: MemoryStore, control: Address,
                                  fixture: CncFixtureSet | None, cycle: int,
                                  instruction_index: int, pending: dict,
                                  completed: dict) -> bool:
    """Read aggregated tool-life data with detailed completion (§5.7.11)."""
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDR/409 requires an explicit window fixture")
    memory._offset(control, 14, write=False)
    header = memory.snapshot_bytes(control.area, control.byte, 12)
    code, _, _, tool_type, life_count_type = struct.unpack("<HHHih", header)
    expected_error = None
    if not 1 <= tool_type <= 99_999_999:
        expected_error = (3, 1)
    if life_count_type not in {0, 1}:
        if expected_error is not None:
            raise ValueError("WINDR/409 invalid tool type and life-count type have undocumented priority")
        expected_error = (4, 0)
    request = struct.pack("<ih", tool_type, life_count_type)
    route = (tool_type, life_count_type)
    key = (fixture.revision, route, request)
    if completed.get(instruction_index) == key:
        return True
    current = pending.get(instruction_index)
    if current is not None and (not isinstance(current, CncRequest) or
            (current.fixture_revision, current.route, current.request, current.function_code) !=
            (fixture.revision, route, request, code)):
        pending.pop(instruction_index, None)
        current = None
    response = fixture.lookup(51, 409, request, cycle)
    if response is None:
        future = [item for item in fixture.responses if item.sub_id == 51 and
                  item.function_code == 409 and item.request == request and item.effective_cycle > cycle]
        if not future:
            raise ValueError("WINDR/409 has no matching total-tool-life fixture")
        due = min(future, key=lambda item: item.effective_cycle)
        if due.delay_cycles <= 0:
            raise ValueError("WINDR/409 is low-speed and requires a delayed response fixture")
        if current is None:
            pending[instruction_index] = CncRequest(51, instruction_index, fixture.revision,
                409, request, route, cycle, due.effective_cycle, fixture.provenance or due.provenance)
        return False
    if current is None or response.delay_cycles <= 0 or response.effective_cycle != current.due_cycle or \
            response.delay_cycles != current.due_cycle - current.submitted_cycle:
        raise ValueError("WINDR/409 response timing does not match a pending request")
    if response.completion not in {0, 3, 4, 6}:
        raise ValueError("WINDR/409 fixture has an undocumented completion code")
    if expected_error is not None and response.completion != expected_error[0]:
        raise ValueError(f"WINDR/409 request requires completion {expected_error[0]}")
    if response.completion == 3:
        if response.detailed_completion not in {1, 28} or response.data:
            raise ValueError("WINDR/409 completion 3 requires detailed code 1/28 and no data")
        if expected_error == (3, 1) and response.detailed_completion != 1:
            raise ValueError("WINDR/409 invalid tool-type request requires detailed code 1")
        if expected_error is None and response.detailed_completion != 28:
            raise ValueError("WINDR/409 missing tool-type request requires detailed code 28")
    elif response.detailed_completion != 0:
        raise ValueError("WINDR/409 detailed completion must be zero unless completion is 3")
    if response.completion == 0:
        if len(response.data) != 24:
            raise ValueError("WINDR/409 success fixture must contain exactly 24 output bytes")
        returned_type, _, _, _, _, _, life_status, returned_count_type = struct.unpack(
            "<IIIIIHBB", response.data)
        if returned_type != tool_type or life_status not in {0, 1} or returned_count_type != life_count_type:
            raise ValueError("WINDR/409 fixture fields contradict requested type or documented status")
    elif response.data:
        raise ValueError("WINDR/409 error response cannot contain output data")
    total = 38
    memory._offset(control, total, write=True)
    updated = bytearray(memory.snapshot_bytes(control.area, control.byte, total))
    updated[2:4] = struct.pack("<H", response.completion)
    updated[4:6] = struct.pack("<H", 24)
    updated[12:14] = struct.pack("<H", response.detailed_completion)
    if response.data:
        updated[14:38] = response.data
    memory.write_bytes(control, bytes(updated))
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True


def execute_windr_detailed_alarms(memory: MemoryStore, control: Address,
                                  fixture: CncFixtureSet | None, cycle: int,
                                  instruction_index: int, pending: dict,
                                  completed: dict) -> bool:
    """Read up to 30 detailed CNC alarms using the delayed §5.4.32 response."""
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDR/433 requires an explicit window fixture")
    memory._offset(control, 10, write=False)
    head = memory.snapshot_bytes(control.area, control.byte, 10)
    code, _, _, max_alarms, alarm_type = struct.unpack("<HHHhh", head)
    invalid_fields = set()
    if not 1 <= max_alarms <= 30:
        invalid_fields.add(3)
    if alarm_type != -1 and not 0 <= alarm_type <= 20:
        invalid_fields.add(4)
    if len(invalid_fields) > 1:
        raise ValueError("WINDR/433 combined invalid count and alarm type have undocumented priority")
    expected_error = next(iter(invalid_fields), None)
    request = struct.pack("<hh", max_alarms, alarm_type)
    route = (max_alarms, alarm_type)
    key = (fixture.revision, route, request)
    if completed.get(instruction_index) == key:
        return True
    current = pending.get(instruction_index)
    if current is not None and (not isinstance(current, CncRequest) or
            (current.fixture_revision, current.route, current.request, current.function_code) !=
            (fixture.revision, route, request, code)):
        pending.pop(instruction_index, None)
        current = None
    response = fixture.lookup(51, 433, request, cycle)
    if response is None:
        future = [item for item in fixture.responses if item.sub_id == 51 and
                  item.function_code == 433 and item.request == request and item.effective_cycle > cycle]
        if not future:
            raise ValueError("WINDR/433 has no matching detailed-alarm fixture")
        due = min(future, key=lambda item: item.effective_cycle)
        if due.delay_cycles <= 0:
            raise ValueError("WINDR/433 is low-speed and requires a delayed response fixture")
        if current is None:
            pending[instruction_index] = CncRequest(51, instruction_index, fixture.revision,
                433, request, route, cycle, due.effective_cycle, fixture.provenance or due.provenance)
        return False
    if current is None or response.delay_cycles <= 0 or response.effective_cycle != current.due_cycle or \
            response.delay_cycles != current.due_cycle - current.submitted_cycle:
        raise ValueError("WINDR/433 response timing does not match a pending request")
    if response.completion not in {0, 1, 3, 4}:
        raise ValueError("WINDR/433 fixture has an undocumented completion code")
    if expected_error is not None and response.completion != expected_error:
        raise ValueError(f"WINDR/433 request requires completion {expected_error}")
    if response.completion == 0:
        expected_size = 2 + 8 * max_alarms
        if len(response.data) != expected_size:
            raise ValueError(f"WINDR/433 success fixture must contain {expected_size} data bytes")
        count = struct.unpack_from("<H", response.data)[0]
        if count > max_alarms:
            raise ValueError("WINDR/433 fixture alarm count exceeds requested maximum")
        for index in range(max_alarms):
            axis_bits, item_type, alarm_no = struct.unpack_from("<Ihh", response.data, 2 + 8 * index)
            if index < count:
                if item_type < 0 or item_type > 20 or not 0 <= alarm_no <= 32767:
                    raise ValueError("WINDR/433 fixture contains an invalid alarm record")
                if alarm_type != -1 and item_type != alarm_type:
                    raise ValueError("WINDR/433 alarm record type does not match filter M")
            elif axis_bits != 0 or item_type != -1 or alarm_no != -1:
                raise ValueError("WINDR/433 unused result records must use the manual zero/-1 fill values")
    elif response.data:
        raise ValueError("WINDR/433 error response cannot contain result data")
    total = 10 + len(response.data)
    memory._offset(control, total, write=True)
    updated = bytearray(memory.snapshot_bytes(control.area, control.byte, total))
    updated[2:4] = struct.pack("<H", response.completion)
    output_length = 2 + 8 * max_alarms if 1 <= max_alarms <= 30 else 0
    updated[4:6] = struct.pack("<H", output_length)
    if response.data:
        updated[10:] = response.data
    memory.write_bytes(control, bytes(updated))
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True


def execute_windr_macro_extended(memory: MemoryStore, control: Address,
                                 fixture: CncFixtureSet | None, cycle: int,
                                 instruction_index: int, pending: dict,
                                 completed: dict) -> bool:
    """Read an extended custom-macro variable using low-speed response (§5.4.14)."""
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDR/437 requires an explicit window fixture")
    memory._offset(control, 12, write=False)
    header = memory.snapshot_bytes(control.area, control.byte, 12)
    code, _, _, number, decimals = struct.unpack("<HHHiH", header)
    if decimals > 8:
        raise ValueError("WINDR/437 decimal-place selector M must be 0..8")
    request = header[:2] + header[6:12]
    route = (number, decimals)
    expected_errors = set()
    if "custom-macro-variables" not in fixture.options:
        expected_errors.add(6)
    if 100 <= number <= 999:
        addition = "custom-macro-common-variable-addition" in fixture.options
        embedded = "embedded-macros" in fixture.options
        common_ranges = [(100, 199 if addition else 149), (500, 999 if addition else 549)]
        if embedded:
            common_ranges.append((200, 499))
        if not any(lo <= number <= hi for lo, hi in common_ranges):
            expected_errors.add(3)
    if len(expected_errors) > 1:
        raise ValueError("WINDR/437 option and variable-number errors have undocumented priority")
    expected_completion = next(iter(expected_errors), None)
    key = (fixture.revision, route, request)
    if completed.get(instruction_index) == key:
        return True
    current = pending.get(instruction_index)
    if current is not None and (not isinstance(current, CncRequest) or
            (current.fixture_revision, current.route, current.request, current.function_code) !=
            (fixture.revision, route, request, code)):
        pending.pop(instruction_index, None)
        current = None
    response = fixture.lookup(51, 437, request, cycle)
    if response is None:
        future = [item for item in fixture.responses if item.sub_id == 51 and
                  item.function_code == 437 and item.request == request and item.effective_cycle > cycle]
        if not future:
            raise ValueError("WINDR/437 has no matching custom-macro variable fixture")
        due = min(future, key=lambda item: item.effective_cycle)
        if due.delay_cycles <= 0:
            raise ValueError("WINDR/437 is low-speed and requires a delayed response fixture")
        if current is None:
            pending[instruction_index] = CncRequest(51, instruction_index, fixture.revision,
                437, request, route, cycle, due.effective_cycle, fixture.provenance or due.provenance)
        return False
    if current is None or response.delay_cycles <= 0 or response.effective_cycle != current.due_cycle or \
            response.delay_cycles != current.due_cycle - current.submitted_cycle:
        raise ValueError("WINDR/437 response timing does not match a pending request")
    if response.completion not in {0, 3, 5, 6}:
        raise ValueError("WINDR/437 fixture has an undocumented completion code")
    if expected_completion is not None and response.completion != expected_completion:
        raise ValueError(f"WINDR/437 request requires completion {expected_completion}")
    if response.completion == 0:
        if len(response.data) != 6:
            raise ValueError("WINDR/437 success response must contain a 4-byte mantissa and 2-byte decimal count")
        mantissa, result_decimals = struct.unpack("<ih", response.data)
        if not (mantissa == 0 and result_decimals == -1) and result_decimals != decimals:
            raise ValueError("WINDR/437 result decimal count must match M except for the null value")
    elif response.data:
        raise ValueError("WINDR/437 error response cannot contain result data")
    total = 12 + len(response.data)
    memory._offset(control, total, write=True)
    updated = bytearray(memory.snapshot_bytes(control.area, control.byte, total))
    updated[2:4] = struct.pack("<H", response.completion)
    updated[4:6] = struct.pack("<H", len(response.data))
    if response.data:
        updated[12:] = response.data
    memory.write_bytes(control, bytes(updated))
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True


def execute_windr_tool_life_extended(memory: MemoryStore, control: Address,
                                     fixture: CncFixtureSet | None, cycle: int) -> bool:
    """High-speed eight-digit tool-life reads (§5.6.25–26)."""
    code = memory.read(control, 2)
    memory._offset(control, 12, write=False)
    head = memory.snapshot_bytes(control.area, control.byte, 12)
    _, _, _, number, tool_number = struct.unpack("<HHHHI", head)
    if code in {200} and number != 0:
        raise ValueError("WINDR/200 requires data number N=0")
    if fixture is None or "window" not in fixture.options:
        raise ValueError(f"WINDR/{code} requires an explicit window fixture")
    request = struct.pack("<HI", number, tool_number)
    if "tool-life-management" not in fixture.options:
        response = CncResponse(51, code, request, b"", 6, 0,
                               "manual tool-life-management option absent")
    else:
        response = fixture.lookup(51, code, request, cycle)
        if response is None:
            raise ValueError(f"WINDR/{code} has no matching eight-digit tool-life fixture")
    if response.delay_cycles != 0:
        raise ValueError(f"WINDR/{code} is high-speed and requires a same-scan fixture")
    allowed = {0, 4, 5, 6} if code == 200 else {0, 3, 4, 5, 6}
    if response.completion not in allowed:
        raise ValueError(f"WINDR/{code} fixture has an undocumented completion code")
    if response.completion == 0:
        if code == 200:
            if not 4 <= len(response.data) <= 128 or len(response.data) % 4:
                raise ValueError("WINDR/200 success fixture must contain 1..32 four-byte group numbers")
        elif len(response.data) != 4 or (code == 201 and
                struct.unpack("<I", response.data)[0] not in {0, 1, 2, 3}):
            raise ValueError(f"WINDR/{code} success fixture must contain a valid four-byte tool value")
    elif response.data:
        raise ValueError(f"WINDR/{code} error response cannot contain result data")
    total = 12 + len(response.data)
    memory._offset(control, total, write=True)
    updated = bytearray(memory.snapshot_bytes(control.area, control.byte, total))
    updated[2:4] = struct.pack("<H", response.completion)
    updated[4:6] = struct.pack("<H", len(response.data))
    if response.data:
        updated[12:] = response.data
    memory.write_bytes(control, bytes(updated))
    return True


def execute_windr321(memory: MemoryStore, control: Address,
                     fixture: CncFixtureSet | None, cycle: int) -> bool:
    """Read real-type parameters using a 16-bit decimal plus 32-bit value per axis."""
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDR/321 requires an explicit window fixture")
    header = memory.snapshot_bytes(control.area, control.byte, 12)
    code, _, _, number = struct.unpack("<HHHi", header[:10])
    axis = struct.unpack("<h", header[10:12])[0]
    if fixture.axis_coordinates is not None:
        axis_count = len(fixture.axis_coordinates)
    elif fixture.path_axis_coordinates is not None:
        axis_count = len(fixture.path_axis_coordinates[0])
    else:
        axis_count = 0
    invalid_axis = axis != 0 and (
        axis_count == 0 or (axis != -1 and not 1 <= axis <= axis_count))
    if invalid_axis:
        request = header[:2] + header[6:12]
        response = CncResponse(51, 321, request, b"", 4, 0,
                               "manual 5.4.8 invalid axis-selection result")
        selected_axes = 0
        decimals = b""
    else:
        selected_axes = axis_count if axis == -1 else 1
        decimals = memory.snapshot_bytes(control.area, control.byte + 12, 2 * selected_axes)
        request = header[:2] + header[6:12] + decimals
        response = fixture.lookup(51, 321, request, cycle)
        if response is None:
            future = any(item.sub_id == 51 and item.function_code == 321 and
                         item.request == request and item.effective_cycle > cycle
                         for item in fixture.responses)
            if future:
                raise ValueError("WINDR/321 is high-speed and cannot wait for a delayed fixture")
            raise ValueError("WINDR/321 has no matching real-parameter fixture")
    if response.delay_cycles != 0 or response.completion not in {0, 3, 4, 5}:
        raise ValueError("WINDR/321 fixture has an invalid high-speed completion")
    if response.completion != 0 and response.data:
        raise ValueError("WINDR/321 error response cannot contain parameter data")
    if response.completion == 0:
        if len(response.data) != 6 * selected_axes:
            raise ValueError("WINDR/321 fixture must return six bytes per selected axis")
        expected_decimals = [struct.unpack_from("<h", decimals, offset)[0]
                             for offset in range(0, len(decimals), 2)]
        actual_decimals = [struct.unpack_from("<h", response.data, offset)[0]
                           for offset in range(0, len(response.data), 6)]
        if actual_decimals != expected_decimals:
            raise ValueError("WINDR/321 response decimal positions must echo the request")
    total = 12 + len(response.data)
    memory._offset(control, total, write=True)
    updated = bytearray(memory.snapshot_bytes(control.area, control.byte, total))
    updated[2:4] = struct.pack("<H", response.completion)
    updated[4:6] = struct.pack("<H", len(response.data))
    if response.data:
        updated[12:] = response.data
    memory.write_bytes(control, bytes(updated))
    return True


def execute_windr206(memory: MemoryStore, control: Address, fixture: CncFixtureSet | None,
                     number: int, cycle: int, instruction_index: int,
                     pending: dict, completed: dict) -> bool:
    """Read/reset chopping data using the low-speed §5.5.15 contract."""
    if control.bit is not None:
        raise ValueError("WINDR/206 control data requires a byte address")
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDR/206 requires an explicit window fixture")
    request = struct.pack('<h', number)
    key = (fixture.revision, number, request)
    if completed.get(instruction_index) == key:
        return True
    current_pending = pending.get(instruction_index)
    if current_pending is not None and (not isinstance(current_pending, CncRequest) or
            (current_pending.fixture_revision, current_pending.route,
             current_pending.request, current_pending.function_code) !=
            (fixture.revision, (number,), request, 206)):
        pending.pop(instruction_index, None)
        current_pending = None
    expected_error = (3 if number not in {0, 1, 2, 3, 4} else
                      6 if "chopping" not in fixture.options else None)
    response = fixture.lookup(51, 206, request, cycle)
    if response is None:
        future = [item for item in fixture.responses if item.sub_id == 51 and
                  item.function_code == 206 and item.request == request and
                  item.effective_cycle > cycle]
        if future:
            due = min(future, key=lambda item: item.effective_cycle)
            if due.delay_cycles <= 0:
                raise ValueError("WINDR/206 is low-speed and needs a delayed response fixture")
            if current_pending is None:
                pending[instruction_index] = CncRequest(51, instruction_index,
                    fixture.revision, 206, request, (number,), cycle, due.effective_cycle,
                    fixture.provenance or due.provenance)
            return False
        raise ValueError(f"WINDR/206 has no response fixture for data number {number}")
    if expected_error is not None and response.completion != expected_error:
        raise ValueError(f"WINDR/206 expected manual completion {expected_error} for this request")
    if response.completion not in {0, 1, 3, 6}:
        raise ValueError("WINDR/206 fixture has an undocumented completion code")
    if number == 0:
        expected_size = 0
    elif number == 1:
        expected_size = 2
    else:
        expected_size = 4
    if (response.completion == 0 and len(response.data) != expected_size) or (
            response.completion != 0 and response.data):
        raise ValueError("WINDR/206 fixture data width does not match data number/completion")
    if response.delay_cycles > 0:
        if current_pending is None or response.effective_cycle != current_pending.due_cycle or (
                response.delay_cycles != current_pending.due_cycle - current_pending.submitted_cycle):
            raise ValueError("WINDR/206 response timing does not match its pending request")
    else:
        raise ValueError("WINDR/206 low-speed responses require an explicit delayed fixture")
    memory._offset(control, 10 + len(response.data), write=True)
    updated = bytearray(memory.snapshot_bytes(control.area, control.byte, 10 + len(response.data)))
    updated[2:4] = struct.pack('<H', response.completion)
    updated[4:6] = struct.pack('<H', len(response.data))
    if response.data:
        updated[10:] = response.data
    memory.write_bytes(control, bytes(updated))
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True


def execute_windr413(memory: MemoryStore, control: Address, fixture: CncFixtureSet | None,
                     point: int, compensation_axis: int, cycle: int, instruction_index: int,
                     pending: dict, completed: dict) -> bool:
    """Read three-dimensional compensation values through a low-speed fixture."""
    if control.bit is not None:
        raise ValueError("WINDR/413 control data requires a byte address")
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDR/413 requires an explicit window fixture")
    if fixture.compensation_point_count is None:
        raise ValueError("WINDR/413 requires the configured compensation-point count")
    request = struct.pack('<hh', point, compensation_axis)
    key = (fixture.revision, point, compensation_axis, request)
    if completed.get(instruction_index) == key:
        return True
    current_pending = pending.get(instruction_index)
    if current_pending is not None and (not isinstance(current_pending, CncRequest) or
            (current_pending.fixture_revision, current_pending.route,
             current_pending.request, current_pending.function_code) !=
            (fixture.revision, (point, compensation_axis), request, 413)):
        pending.pop(instruction_index, None)
        current_pending = None
    response = fixture.lookup(51, 413, request, cycle)
    if response is None:
        future = [item for item in fixture.responses if item.sub_id == 51 and
                  item.function_code == 413 and item.request == request and item.effective_cycle > cycle]
        if not future:
            raise ValueError("WINDR/413 has no response fixture for compensation point/axis")
        due = min(future, key=lambda item: item.effective_cycle)
        if due.delay_cycles <= 0:
            raise ValueError("WINDR/413 is low-speed and needs a delayed response fixture")
        if current_pending is None:
            pending[instruction_index] = CncRequest(51, instruction_index, fixture.revision,
                413, request, (point, compensation_axis), cycle, due.effective_cycle,
                fixture.provenance or due.provenance)
        return False
    if current_pending is None or response.delay_cycles <= 0 or response.effective_cycle <= 0:
        raise ValueError("WINDR/413 low-speed response arrived without a pending request")
    if (response.effective_cycle != current_pending.due_cycle or
            response.delay_cycles != current_pending.due_cycle - current_pending.submitted_cycle):
        raise ValueError("WINDR/413 response timing does not match the pending request")
    if response.completion not in {0, 1, 3, 4, 6}:
        raise ValueError("WINDR/413 fixture has an undocumented completion")
    valid_point = 1 <= point <= fixture.compensation_point_count
    valid_axis = compensation_axis == -1 or 1 <= compensation_axis <= 3
    option_enabled = "three-dimensional-error-compensation" in fixture.options
    invalid_conditions = sum((not valid_point, not valid_axis, not option_enabled))
    if invalid_conditions > 1:
        raise ValueError("WINDR/413 combined invalid conditions have undocumented completion priority")
    expected_error = 3 if not valid_point else 4 if not valid_axis else 6 if not option_enabled else None
    if expected_error is not None and response.completion != expected_error:
        raise ValueError(f"WINDR/413 request requires manual completion {expected_error}")
    if response.completion == 0:
        expected_size = 6 if compensation_axis == -1 else 2
        if not valid_point or not valid_axis or not option_enabled:
            raise ValueError("WINDR/413 fixture reports success for invalid point/axis/option")
        if len(response.data) != expected_size:
            raise ValueError("WINDR/413 fixture width does not match compensation-axis selection")
        values = struct.unpack('<' + 'h' * (expected_size // 2), response.data)
        if any(not -128 <= value <= 127 for value in values):
            raise ValueError("WINDR/413 compensation data is outside -128..127")
    elif response.data:
        raise ValueError("WINDR/413 error response cannot contain compensation values")
    memory._offset(control, 10 + len(response.data), write=True)
    updated = bytearray(memory.snapshot_bytes(control.area, control.byte, 10 + len(response.data)))
    updated[2:4] = struct.pack('<H', response.completion)
    updated[4:6] = struct.pack('<H', len(response.data))
    if response.data:
        updated[10:] = response.data
    memory.write_bytes(control, bytes(updated))
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True


def execute_windw152(memory: MemoryStore, control: Address, fixture: CncFixtureSet | None,
                     profile_name: str, profile_context, instruction_index: int, act: bool,
                     cycle: int, pending: dict, completed: dict) -> bool:
    """Write one torque-limit value using the low-speed WINDW/152 contract."""
    if not act:
        pending.pop(instruction_index, None)
        completed.pop(instruction_index, None)
        return False
    if control.bit is not None:
        raise ValueError("WINDW control data requires a byte address")
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDW requires an explicit window fixture")
    data = memory.snapshot_bytes(control.area, control.byte, 12)
    code, _, length, number, axis = struct.unpack("<HHHhh", data[:10])
    if code != 152:
        raise ValueError(f"WINDW function {code} has no handler")
    if length != 2 or number != 0:
        raise ValueError("WINDW/152 requires data length 2 and data number 0")
    if data[11] != 0:
        raise ValueError("WINDW/152 torque value must be 0..255 with its high byte zero")
    if fixture.axis_coordinates is not None:
        axis_count = len(fixture.axis_coordinates)
    elif fixture.path_axis_coordinates is not None:
        axis_count = len(fixture.path_axis_coordinates[0])
    else:
        raise ValueError("WINDW/152 requires the fixture's controlled-axis count")
    if not 1 <= axis <= axis_count:
        raise ValueError(f"WINDW/152 axis {axis} is outside the configured axis count")
    parameters = profile_context.parameters if profile_context is not None else {}
    raw_option = str(parameters.get("6286", "0"))
    try:
        option_enabled = bool(int(raw_option, 0) & 1)
    except ValueError:
        try:
            option_enabled = bool(int(raw_option, 10) & 1)
        except ValueError as exc:
            raise ValueError("CNC parameter 6286 must be an integer for WINDW/152") from exc

    # Completion is undefined for mismatched combined operands; reject rather
    # than invent an error priority or commit the CNC-side write.
    request = data[:2] + data[4:12]
    key = (axis, request)
    if completed.get(instruction_index) == key:
        return True
    current_pending = pending.get(instruction_index)
    if current_pending is not None and (not isinstance(current_pending, CncRequest) or
            (current_pending.fixture_revision, current_pending.route,
             current_pending.request, current_pending.function_code) !=
            (fixture.revision, (axis,), request, 152)):
        pending.pop(instruction_index, None)
        current_pending = None

    response = fixture.lookup(52, 152, request, cycle)
    if response is None:
        future = [item for item in fixture.responses if item.sub_id == 52 and
                  item.function_code == 152 and item.request == request and item.effective_cycle > cycle]
        if future:
            due_response = min(future, key=lambda item: item.effective_cycle)
            if due_response.delay_cycles <= 0:
                raise ValueError("WINDW/152 is low-speed and requires a delayed fixture response")
            if current_pending is None:
                pending[instruction_index] = CncRequest(52, instruction_index, fixture.revision,
                    152, request, (axis,), cycle, due_response.effective_cycle,
                    fixture.provenance or due_response.provenance)
            return False
        raise ValueError("WINDW/152 has no matching torque-limit response fixture")
    if response.delay_cycles <= 0 or response.effective_cycle <= 0:
        raise ValueError("WINDW/152 is low-speed and requires a delayed fixture response")
    if current_pending is None:
        raise ValueError("WINDW/152 response arrived without a pending request")
    if (response.effective_cycle != current_pending.due_cycle or
            response.delay_cycles != current_pending.due_cycle - current_pending.submitted_cycle):
        raise ValueError("WINDW/152 response timing does not match its pending request")
    if response.completion not in {0, 4, 113} or response.data:
        raise ValueError("WINDW/152 response has an undocumented completion or output payload")
    if not option_enabled and response.completion != 113:
        raise ValueError("WINDW/152 parameter 6286#0 is disabled; only completion 113 is valid")

    error_flag = Address("R" if profile_name.upper() in {"A", "B"} else "Z",
                         9000 if profile_name.upper() in {"A", "B"} else 0, 0)
    memory._offset(control, 12, write=True)
    memory._offset(error_flag, 1, write=True)
    updated = bytearray(data)
    updated[2:4] = struct.pack("<H", response.completion)
    memory.write_bytes(control, bytes(updated))
    memory.write_bit(error_flag, response.completion != 0)
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True


def execute_windw249(memory: MemoryStore, control: Address, fixture: CncFixtureSet | None,
                     profile_name: str, instruction_index: int, act: bool,
                     cycle: int, pending: dict, completed: dict) -> bool:
    """Preset relative coordinates using the low-speed §5.5.20 fixture contract."""
    if not act:
        pending.pop(instruction_index, None)
        completed.pop(instruction_index, None)
        return False
    if control.bit is not None:
        raise ValueError("WINDW/249 control data requires a byte address")
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDW/249 requires an explicit window fixture")
    header = memory.snapshot_bytes(control.area, control.byte, 10)
    code, _, length, number, axis = struct.unpack("<HHHhh", header)
    if code != 249:
        raise ValueError(f"WINDW function {code} has no handler")
    if fixture.axis_coordinates is not None:
        axis_count = len(fixture.axis_coordinates)
    elif fixture.path_axis_coordinates is not None:
        axis_count = len(fixture.path_axis_coordinates[0])
    else:
        raise ValueError("WINDW/249 requires the fixture's controlled-axis count")
    if number != 0:
        raise ValueError("WINDW/249 data number must be zero")
    if axis == -1:
        selected = axis_count
    elif 1 <= axis <= axis_count:
        selected = 1
    else:
        raise ValueError("WINDW/249 data attribute is outside the configured axis range")
    expected_length = selected * 4
    if length != expected_length:
        raise ValueError(f"WINDW/249 requires {expected_length} payload bytes for this axis selection")
    data = memory.snapshot_bytes(control.area, control.byte, 10 + length)
    values = tuple(struct.unpack_from("<i", data, 10 + index * 4)[0] for index in range(selected))
    route = tuple(range(1, axis_count + 1)) if axis == -1 else (axis,)
    request = data[:2] + data[4:]
    key = (fixture.revision, axis, values, request)
    if completed.get(instruction_index) == key:
        return True
    current_pending = pending.get(instruction_index)
    if current_pending is not None and (not isinstance(current_pending, CncRequest) or
            (current_pending.fixture_revision, current_pending.route,
             current_pending.request, current_pending.function_code) !=
            (fixture.revision, route, request, 249)):
        pending.pop(instruction_index, None)
        current_pending = None
    response = fixture.lookup(52, 249, request, cycle)
    if response is None:
        future = [item for item in fixture.responses if item.sub_id == 52 and
                  item.function_code == 249 and item.request == request and item.effective_cycle > cycle]
        if not future:
            raise ValueError("WINDW/249 has no matching relative-coordinate response fixture")
        due = min(future, key=lambda item: item.effective_cycle)
        if due.delay_cycles <= 0:
            raise ValueError("WINDW/249 is low-speed and requires a delayed response fixture")
        if current_pending is None:
            pending[instruction_index] = CncRequest(52, instruction_index, fixture.revision,
                249, request, route, cycle, due.effective_cycle, fixture.provenance or due.provenance)
        return False
    if current_pending is None or response.delay_cycles <= 0 or response.effective_cycle <= 0:
        raise ValueError("WINDW/249 low-speed response arrived without a pending request")
    if (response.effective_cycle != current_pending.due_cycle or
            response.delay_cycles != current_pending.due_cycle - current_pending.submitted_cycle):
        raise ValueError("WINDW/249 response timing does not match the pending request")
    if response.completion not in {0, 4, 5}:
        raise ValueError("WINDW/249 fixture has an undocumented completion")
    if response.completion == 0 and response.data != data[10:]:
        raise ValueError("WINDW/249 successful response must echo the preset values")
    if response.completion != 0 and response.data:
        raise ValueError("WINDW/249 error response cannot contain preset values")
    error_flag = Address("R" if profile_name.upper() in {"A", "B"} else "Z",
                         9000 if profile_name.upper() in {"A", "B"} else 0, 0)
    memory._offset(control, 10 + length, write=True)
    memory._offset(error_flag, 1, write=True)
    updated = bytearray(data)
    updated[2:4] = struct.pack("<H", response.completion)
    memory.write_bytes(control, bytes(updated))
    memory.write_bit(error_flag, response.completion != 0)
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True


def execute_windw(memory: MemoryStore, control: Address, fixture: CncFixtureSet | None,
                  profile_name: str, profile_context, instruction_index: int, act: bool,
                  cycle: int, pending: dict, completed: dict) -> bool:
    if control.bit is not None:
        raise ValueError("WINDW control data requires a byte address")
    if not act:
        pending.pop(instruction_index, None)
        completed.pop(instruction_index, None)
        return False
    code = memory.read(control, 2)
    legacy = is_legacy_controller(getattr(profile_context, "controller_type", None))
    if code == 16:
        return execute_windw_workpiece_offset(memory, control, fixture, profile_name,
                                              instruction_index, cycle, pending, completed,
                                              legacy=legacy)
    if code == 18:
        return execute_windw_integer_parameter(memory, control, fixture, profile_name,
                                               instruction_index, cycle, pending, completed,
                                               legacy=legacy)
    if code == 20:
        return execute_windw_setting_data(memory, control, fixture, profile_name,
                                          instruction_index, cycle, pending, completed,
                                          legacy=legacy)
    if code == 150:
        return execute_windw150(memory, control, fixture, profile_name,
                                instruction_index, cycle, pending, completed)
    if code == 139:
        return execute_windw139(memory, control, fixture, profile_name,
                                instruction_index, cycle, pending, completed)
    if code == 60:
        return execute_windw60(memory, control, fixture, profile_name,
                               instruction_index, cycle, pending, completed)
    if code == 22:
        return execute_windw22(memory, control, fixture, profile_name,
                               instruction_index, cycle, pending, completed)
    if code == 14:
        return execute_windw14(memory, control, fixture, profile_name,
                               instruction_index, cycle, pending, completed)
    if code == 323:
        return execute_windw323(memory, control, fixture, profile_name,
                                instruction_index, cycle, pending, completed)
    if code == 152:
        return execute_windw152(memory, control, fixture, profile_name,
                                profile_context, instruction_index, act, cycle, pending, completed)
    if code == 249:
        return execute_windw249(memory, control, fixture, profile_name,
                                instruction_index, act, cycle, pending, completed)
    if code == 414:
        return execute_windw414(memory, control, fixture, profile_name,
                                instruction_index, act, cycle, pending, completed)
    if code in {164, 165, 166, 327, 328}:
        return execute_windw_tool_life_scalar(memory, control, fixture, profile_name,
                                              instruction_index, cycle, pending, completed)
    if code in {167, 168, 169, 170, 171, 172, 173}:
        return execute_windw_tool_metadata(memory, control, fixture, profile_name,
                                           instruction_index, cycle, pending, completed)
    if code in {229, 230, 231}:
        return execute_windw_tool_metadata_extended(memory, control, fixture, profile_name,
                                                    instruction_index, cycle, pending, completed)
    if code == 202:
        return execute_windw_extended_registration(memory, control, fixture, profile_name,
                                                   instruction_index, cycle, pending, completed)
    if code in {324, 325, 326}:
        return execute_windw_tool_life_delete(memory, control, fixture, profile_name,
                                              instruction_index, cycle, pending, completed)
    if code == 396:
        return execute_windw_pitch_error(memory, control, fixture, profile_name,
                                         instruction_index, cycle, pending, completed)
    if code == 431:
        return execute_windw_tool_figure(memory, control, fixture, profile_name,
                                         profile_context, instruction_index, cycle,
                                         pending, completed)
    if code == 436:
        return execute_windw_interference_object(memory, control, fixture, profile_name,
                                                 instruction_index, cycle, pending, completed)
    if code == 438:
        return execute_windw_macro_extended(memory, control, fixture, profile_name,
                                            instruction_index, cycle, pending, completed)
    if code == 329:
        return execute_windw_magazine_exchange(memory, control, fixture, profile_name,
                                               instruction_index, cycle, pending, completed)
    if code == 367:
        return execute_windw_shift_magazine(memory, control, fixture, profile_name,
                                            instruction_index, cycle, pending, completed)
    if code == 333:
        return execute_windw_delete_tool_data(memory, control, fixture, profile_name,
                                              instruction_index, cycle, pending, completed)
    if code == 420:
        return execute_windw_delete_tool_data_by_search(memory, control, fixture, profile_name,
                                                        instruction_index, cycle, pending, completed)
    if code in {331, 332}:
        return execute_windw_tool_management_record_write(memory, control, fixture, profile_name,
                                                          instruction_index, cycle, pending,
                                                          completed)
    if code == 439:
        return execute_windw_edge_data(memory, control, fixture, profile_name,
                                       instruction_index, cycle, pending, completed)
    if code == 441:
        return execute_windw_each_edge_data(memory, control, fixture, profile_name,
                                             instruction_index, cycle, pending, completed)
    if code == 422:
        return execute_windw_each_tool_data_by_search(memory, control, fixture, profile_name,
                                                      instruction_index, cycle, pending,
                                                      completed)
    if code == 419:
        return execute_windw_tool_data_by_search(memory, control, fixture, profile_name,
                                                 instruction_index, cycle, pending, completed)
    if code == 430:
        return execute_windw_tool_geometry(memory, control, fixture, profile_name,
                                           instruction_index, cycle, pending, completed)
    if code == 432:
        return execute_windw_move_tool_data(memory, control, fixture, profile_name,
                                            instruction_index, cycle, pending, completed)
    if code == 335:
        return execute_windw_tool_data_typed(memory, control, fixture, profile_name,
                                             instruction_index, cycle, pending, completed)
    if code == 163:
        return execute_windw_register_tool_group(memory, control, fixture, profile_name,
                                                 instruction_index, cycle, pending, completed)
    if code == 423:
        return execute_windw_magazine_property(memory, control, fixture, profile_name,
                                                instruction_index, cycle, pending, completed)
    if code == 425:
        return execute_windw_pot_property(memory, control, fixture, profile_name,
                                          instruction_index, cycle, pending, completed)
    raise ValueError(f"WINDW function {code} has no handler")


def execute_windw_magazine_exchange(memory: MemoryStore, control: Address,
                                    fixture: CncFixtureSet | None, profile_name: str,
                                    instruction_index: int, cycle: int, pending: dict,
                                    completed: dict) -> bool:
    """Exchange two magazine tool-data numbers (Â§5.7.1, pp. 762-763)."""
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDW/329 requires an explicit window fixture")
    memory._offset(control, 22, write=False)
    original = memory.snapshot_bytes(control.area, control.byte, 22)
    code, _, length, number, exchange_type, number2 = struct.unpack("<HHHhhH", original[:12])
    detail_in = struct.unpack_from("<H", original, 12)[0]
    mag1, pot1, mag2, pot2 = struct.unpack_from("<hhhh", original, 14)
    if code != 329 or length != 8 or number != 0 or number2 != 0 or detail_in != 0:
        raise ValueError("WINDW/329 requires L=8, N=N2=0 and input detailed completion=0")
    if exchange_type not in {0, 1}:
        expected = (4, 0)
    elif "tool-pair" not in fixture.options:
        expected = (6, 0)
    elif exchange_type == 1 and "tool-storage-position-reservation" not in fixture.options:
        expected = (6, 0)
    elif exchange_type != 0 and "exchange-type-enabled" not in fixture.options:
        expected = (6, 0)
    else:
        invalid = []
        if mag1 <= 0: invalid.append((5, 21))
        if pot1 < 0: invalid.append((5, 22))
        if mag2 <= 0: invalid.append((5, 24))
        if pot2 < 0: invalid.append((5, 25))
        if len(invalid) > 1:
            raise ValueError("WINDW/329 combined invalid fields have undocumented completion priority")
        expected = invalid[0] if invalid else None
    request = original[:2] + original[4:12] + original[14:22]
    route = (exchange_type, mag1, pot1, mag2, pot2)
    key = (fixture.revision, route, request)
    if completed.get(instruction_index) == key:
        return True
    current = pending.get(instruction_index)
    if current is not None and (not isinstance(current, CncRequest) or
            (current.fixture_revision, current.route, current.request, current.function_code) !=
            (fixture.revision, route, request, code)):
        pending.pop(instruction_index, None)
        current = None
    response = fixture.lookup(52, 329, request, cycle)
    if response is None:
        future = [item for item in fixture.responses if item.sub_id == 52 and
                  item.function_code == 329 and item.request == request and item.effective_cycle > cycle]
        if not future:
            raise ValueError("WINDW/329 has no matching magazine-exchange fixture")
        due = min(future, key=lambda item: item.effective_cycle)
        if due.delay_cycles <= 0:
            raise ValueError("WINDW/329 is low-speed and requires a delayed response fixture")
        if current is None:
            pending[instruction_index] = CncRequest(52, instruction_index, fixture.revision,
                329, request, route, cycle, due.effective_cycle, fixture.provenance or due.provenance)
        return False
    if current is None or response.delay_cycles <= 0 or response.effective_cycle != current.due_cycle or \
            response.delay_cycles != current.due_cycle - current.submitted_cycle:
        raise ValueError("WINDW/329 response timing does not match a pending request")
    if response.completion not in {0, 2, 3, 4, 5, 6}:
        raise ValueError("WINDW/329 fixture has an undocumented completion code")
    if expected is not None and response.completion != expected[0]:
        raise ValueError(f"WINDW/329 request requires completion {expected[0]}")
    if response.completion == 5:
        if response.detailed_completion not in {21, 22, 24, 25, 27} or response.data:
            raise ValueError("WINDW/329 error requires a documented detailed completion and no data")
        if expected is not None and response.detailed_completion != expected[1]:
            raise ValueError(f"WINDW/329 request requires detailed completion {expected[1]}")
    elif response.detailed_completion != 0:
        raise ValueError("WINDW/329 detailed completion must be zero unless completion is 5")
    if response.completion == 0 and response.data != original[14:22]:
        raise ValueError("WINDW/329 success response must echo the magazine/pot selectors")
    if response.completion and response.data:
        raise ValueError("WINDW/329 error response cannot contain output data")
    error_flag = Address("R" if profile_name.upper() in {"A", "B"} else "Z",
                         9000 if profile_name.upper() in {"A", "B"} else 0, 0)
    memory._offset(control, 22, write=True)
    memory._offset(error_flag, 1, write=True)
    updated = bytearray(original)
    updated[2:4] = struct.pack("<H", response.completion)
    updated[12:14] = struct.pack("<H", response.detailed_completion)
    if response.data:
        updated[14:22] = response.data
    memory.write_bytes(control, bytes(updated))
    memory.write_bit(error_flag, response.completion != 0)
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True


def execute_windw_shift_magazine(memory: MemoryStore, control: Address,
                                 fixture: CncFixtureSet | None, profile_name: str,
                                 instruction_index: int, cycle: int, pending: dict,
                                 completed: dict) -> bool:
    """Shift pot assignments for a fixed-pot magazine (Â§5.7.9, pp. 789-790)."""
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDW/367 requires an explicit window fixture")
    memory._offset(control, 14, write=False)
    original = memory.snapshot_bytes(control.area, control.byte, 14)
    code, _, length, magazine, direction, count = struct.unpack("<HHHhhh", original[:12])
    detail_in = struct.unpack_from("<H", original, 12)[0]
    if code != 367 or length != 0 or detail_in != 0:
        raise ValueError("WINDW/367 requires L=0 and input detailed completion=0")
    expected = None
    if direction not in {-1, 1}:
        expected = (4, 0)
    elif "tool-pair" not in fixture.options:
        expected = (6, 0)
    elif magazine < 0:
        expected = (3, 1)
    elif count <= 0:
        expected = (3, 2)
    request = original[:2] + original[4:12]
    route = (magazine, direction, count)
    key = (fixture.revision, route, request)
    if completed.get(instruction_index) == key:
        return True
    current = pending.get(instruction_index)
    if current is not None and (not isinstance(current, CncRequest) or
            (current.fixture_revision, current.route, current.request, current.function_code) !=
            (fixture.revision, route, request, code)):
        pending.pop(instruction_index, None)
        current = None
    response = fixture.lookup(52, 367, request, cycle)
    if response is None:
        future = [item for item in fixture.responses if item.sub_id == 52 and
                  item.function_code == 367 and item.request == request and item.effective_cycle > cycle]
        if not future:
            raise ValueError("WINDW/367 has no matching magazine-shift fixture")
        due = min(future, key=lambda item: item.effective_cycle)
        if due.delay_cycles <= 0:
            raise ValueError("WINDW/367 is low-speed and requires a delayed response fixture")
        if current is None:
            pending[instruction_index] = CncRequest(52, instruction_index, fixture.revision,
                367, request, route, cycle, due.effective_cycle, fixture.provenance or due.provenance)
        return False
    if current is None or response.delay_cycles <= 0 or response.effective_cycle != current.due_cycle or \
            response.delay_cycles != current.due_cycle - current.submitted_cycle:
        raise ValueError("WINDW/367 response timing does not match a pending request")
    if response.completion not in {0, 3, 4, 6} or response.data:
        raise ValueError("WINDW/367 fixture has undocumented completion or unexpected data")
    if expected is not None and response.completion != expected[0]:
        raise ValueError(f"WINDW/367 request requires completion {expected[0]}")
    if response.completion == 3:
        if response.detailed_completion not in {1, 2}:
            raise ValueError("WINDW/367 completion 3 requires detailed code 1 or 2")
        if expected is not None and response.detailed_completion != expected[1]:
            raise ValueError(f"WINDW/367 request requires detailed completion {expected[1]}")
    elif response.detailed_completion != 0:
        raise ValueError("WINDW/367 detailed completion must be zero unless completion is 3")
    error_flag = Address("R" if profile_name.upper() in {"A", "B"} else "Z",
                         9000 if profile_name.upper() in {"A", "B"} else 0, 0)
    memory._offset(control, 14, write=True)
    memory._offset(error_flag, 1, write=True)
    updated = bytearray(original)
    updated[2:4] = struct.pack("<H", response.completion)
    updated[12:14] = struct.pack("<H", response.detailed_completion)
    memory.write_bytes(control, bytes(updated))
    memory.write_bit(error_flag, response.completion != 0)
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True


def execute_windw_delete_tool_data(memory: MemoryStore, control: Address,
                                   fixture: CncFixtureSet | None, profile_name: str,
                                   instruction_index: int, cycle: int, pending: dict,
                                   completed: dict) -> bool:
    """Delete tool-management data by magazine/pot or data number (Â§5.7.5, pp. 776-777)."""
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDW/333 requires an explicit window fixture")
    memory._offset(control, 14, write=False)
    original = memory.snapshot_bytes(control.area, control.byte, 14)
    code, _, length, magazine, attribute, selector = struct.unpack("<HHHhhh", original[:12])
    detail_in = struct.unpack_from("<H", original, 12)[0]
    if code != 333 or length != 0 or attribute != 0 or detail_in != 0:
        raise ValueError("WINDW/333 requires L=0, M=0 and input detailed completion=0")
    if magazine < 0:
        expected = (3, 21)
    elif selector < 0:
        expected = (3, 23 if magazine == 0 else 22)
    elif "tool-life-management" not in fixture.options:
        expected = (6, 0)
    else:
        expected = None
    request = original[:2] + original[4:12]
    route = (magazine, selector)
    key = (fixture.revision, route, request)
    if completed.get(instruction_index) == key:
        return True
    current = pending.get(instruction_index)
    if current is not None and (not isinstance(current, CncRequest) or
            (current.fixture_revision, current.route, current.request, current.function_code) !=
            (fixture.revision, route, request, code)):
        pending.pop(instruction_index, None)
        current = None
    response = fixture.lookup(52, 333, request, cycle)
    if response is None:
        future = [item for item in fixture.responses if item.sub_id == 52 and
                  item.function_code == 333 and item.request == request and item.effective_cycle > cycle]
        if not future:
            raise ValueError("WINDW/333 has no matching tool-data deletion fixture")
        due = min(future, key=lambda item: item.effective_cycle)
        if due.delay_cycles <= 0:
            raise ValueError("WINDW/333 is low-speed and requires a delayed response fixture")
        if current is None:
            pending[instruction_index] = CncRequest(52, instruction_index, fixture.revision,
                333, request, route, cycle, due.effective_cycle, fixture.provenance or due.provenance)
        return False
    if current is None or response.delay_cycles <= 0 or response.effective_cycle != current.due_cycle or \
            response.delay_cycles != current.due_cycle - current.submitted_cycle:
        raise ValueError("WINDW/333 response timing does not match a pending request")
    if response.completion not in {0, 3, 6, 7, 9} or response.data:
        raise ValueError("WINDW/333 fixture has undocumented completion or unexpected data")
    if expected is not None and response.completion != expected[0]:
        raise ValueError(f"WINDW/333 request requires completion {expected[0]}")
    if response.completion == 3:
        if response.detailed_completion not in {21, 22, 23}:
            raise ValueError("WINDW/333 completion 3 requires detailed code 21, 22 or 23")
        if expected is not None and response.detailed_completion != expected[1]:
            raise ValueError(f"WINDW/333 request requires detailed completion {expected[1]}")
    elif response.detailed_completion != 0:
        raise ValueError("WINDW/333 detailed completion must be zero unless completion is 3")
    error_flag = Address("R" if profile_name.upper() in {"A", "B"} else "Z",
                         9000 if profile_name.upper() in {"A", "B"} else 0, 0)
    memory._offset(control, 14, write=True)
    memory._offset(error_flag, 1, write=True)
    updated = bytearray(original)
    updated[2:4] = struct.pack("<H", response.completion)
    updated[12:14] = struct.pack("<H", response.detailed_completion)
    memory.write_bytes(control, bytes(updated))
    memory.write_bit(error_flag, response.completion != 0)
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True


def execute_windw_delete_tool_data_by_search(memory: MemoryStore, control: Address,
                                              fixture: CncFixtureSet | None, profile_name: str,
                                              instruction_index: int, cycle: int, pending: dict,
                                              completed: dict) -> bool:
    """Delete the lowest-numbered matching tool record (Â§5.7.13, pp. 801-802)."""
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDW/420 requires an explicit window fixture")
    memory._offset(control, 22, write=False)
    original = memory.snapshot_bytes(control.area, control.byte, 22)
    code, _, length, search_kind, attribute, number2 = struct.unpack("<HHHhhh", original[:12])
    detail_in = struct.unpack_from("<H", original, 12)[0]
    search1, search2 = struct.unpack_from("<ii", original, 14)
    if code != 420 or length != 0 or attribute != 0 or number2 != 0 or detail_in != 0:
        raise ValueError("WINDW/420 requires L=M=N2=input detail=0")
    expected = None
    if search_kind not in {0, 1, 2}:
        expected = (3, 100)
    elif search_kind == 0 and (search1 < 0 or search1 > 32767):
        expected = (3, 101)
    elif search_kind == 0 and (search2 < 0 or search2 > 32767):
        expected = (3, 102)
    elif search_kind == 1 and not 1 <= search1 <= 99_999_999:
        expected = (3, 101)
    elif search_kind == 2 and not 1 <= search1 <= 99_999_999:
        expected = (3, 101)
    elif search_kind == 2 and "tool-storage-position-reservation" not in fixture.options:
        expected = (6, 0)
    request = original[:2] + original[4:12] + original[14:22]
    route = (search_kind, search1, search2)
    key = (fixture.revision, route, request)
    if completed.get(instruction_index) == key:
        return True
    current = pending.get(instruction_index)
    if current is not None and (not isinstance(current, CncRequest) or
            (current.fixture_revision, current.route, current.request, current.function_code) !=
            (fixture.revision, route, request, code)):
        pending.pop(instruction_index, None)
        current = None
    response = fixture.lookup(52, 420, request, cycle)
    if response is None:
        future = [item for item in fixture.responses if item.sub_id == 52 and
                  item.function_code == 420 and item.request == request and item.effective_cycle > cycle]
        if not future:
            raise ValueError("WINDW/420 has no matching search-deletion fixture")
        due = min(future, key=lambda item: item.effective_cycle)
        if due.delay_cycles <= 0:
            raise ValueError("WINDW/420 is low-speed and requires a delayed response fixture")
        if current is None:
            pending[instruction_index] = CncRequest(52, instruction_index, fixture.revision,
                420, request, route, cycle, due.effective_cycle, fixture.provenance or due.provenance)
        return False
    if current is None or response.delay_cycles <= 0 or response.effective_cycle != current.due_cycle or \
            response.delay_cycles != current.due_cycle - current.submitted_cycle:
        raise ValueError("WINDW/420 response timing does not match a pending request")
    if response.completion not in {0, 3, 6, 7, 9} or response.data:
        raise ValueError("WINDW/420 fixture has undocumented completion or unexpected data")
    if expected is not None and (response.completion, response.detailed_completion) != expected:
        raise ValueError(f"WINDW/420 request requires completion {expected}")
    if response.completion == 3 and response.detailed_completion not in {100, 101, 102, 103}:
        raise ValueError("WINDW/420 completion 3 requires detail 100-103")
    if response.completion != 3 and response.detailed_completion != 0:
        raise ValueError("WINDW/420 detailed completion must be zero unless completion is 3")
    error_flag = Address("R" if profile_name.upper() in {"A", "B"} else "Z",
                         9000 if profile_name.upper() in {"A", "B"} else 0, 0)
    memory._offset(control, 22, write=True)
    memory._offset(error_flag, 1, write=True)
    updated = bytearray(original)
    updated[2:4] = struct.pack("<H", response.completion)
    updated[12:14] = struct.pack("<H", response.detailed_completion)
    memory.write_bytes(control, bytes(updated))
    memory.write_bit(error_flag, response.completion != 0)
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True


def execute_windw_tool_management_record_write(memory: MemoryStore, control: Address,
                                               fixture: CncFixtureSet | None, profile_name: str,
                                               instruction_index: int, cycle: int, pending: dict,
                                               completed: dict) -> bool:
    """Register or replace a full tool-management record (§§5.7.3-5.7.4)."""
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDW tool-management record write requires an explicit window fixture")
    code = memory.read(control, 2)
    memory._offset(control, 14, write=False)
    header = memory.snapshot_bytes(control.area, control.byte, 14)
    _, _, length, magazine, attribute, selector = struct.unpack("<HHHhhh", header[:12])
    detail_in = struct.unpack_from("<H", header, 12)[0]
    if code not in {331, 332} or attribute != 0 or detail_in != 0:
        raise ValueError(f"WINDW/{code} requires M=0 and input detailed completion=0")
    if "customized-data-5-40" in fixture.options:
        expected_length = 220
    elif "customized-data-5-20" in fixture.options:
        expected_length = 140
    else:
        expected_length = 76
    if length != expected_length:
        raise ValueError(f"WINDW/{code} requires L={expected_length} for configured customized-data options")
    total = 14 + length
    memory._offset(control, total, write=False)
    original = memory.snapshot_bytes(control.area, control.byte, total)
    payload = original[14:]
    if payload[32:36] != bytes(4) or payload[51:60] != bytes(9):
        raise ValueError(f"WINDW/{code} reserved record bytes must be zero")
    expected = None
    if magazine < 0:
        expected = (3, 21)
    elif selector < 0:
        expected = (3, 23 if magazine == 0 else 22)
    elif magazine == 0 and selector == 0:
        expected = (3, 23)
    elif magazine > 0 and selector == 0:
        expected = (3, 22)
    elif "tool-pair" not in fixture.options:
        expected = (6, 0)
    request = original[:2] + original[4:12] + payload
    route = (code, length, magazine, attribute, selector, payload)
    key = (fixture.revision, route, request)
    if completed.get(instruction_index) == key:
        return True
    current = pending.get(instruction_index)
    if current is not None and (not isinstance(current, CncRequest) or
            (current.fixture_revision, current.route, current.request, current.function_code) !=
            (fixture.revision, route, request, code)):
        pending.pop(instruction_index, None)
        current = None
    response = fixture.lookup(52, code, request, cycle)
    if response is None:
        future = [item for item in fixture.responses if item.sub_id == 52 and
                  item.function_code == code and item.request == request and item.effective_cycle > cycle]
        if not future:
            raise ValueError(f"WINDW/{code} has no matching full-record fixture")
        due = min(future, key=lambda item: item.effective_cycle)
        if due.delay_cycles <= 0:
            raise ValueError(f"WINDW/{code} is low-speed and requires a delayed response fixture")
        if current is None:
            pending[instruction_index] = CncRequest(52, instruction_index, fixture.revision,
                code, request, route, cycle, due.effective_cycle, fixture.provenance or due.provenance)
        return False
    if current is None or response.delay_cycles <= 0 or response.effective_cycle != current.due_cycle or \
            response.delay_cycles != current.due_cycle - current.submitted_cycle:
        raise ValueError(f"WINDW/{code} response timing does not match a pending request")
    allowed = {0, 2, 3, 5, 6, 7, 8, 13} if code == 331 else {0, 2, 3, 5, 6, 7, 9}
    if response.completion not in allowed:
        raise ValueError(f"WINDW/{code} fixture has undocumented completion")
    if response.completion == 0:
        if response.data != payload:
            raise ValueError(f"WINDW/{code} success fixture must echo the full record")
        if response.detailed_completion != 0:
            raise ValueError(f"WINDW/{code} success detail must be zero")
    elif response.data:
        raise ValueError(f"WINDW/{code} error response cannot contain record data")
    if response.completion == 3 and response.detailed_completion not in {21, 22, 23}:
        raise ValueError(f"WINDW/{code} completion 3 requires detail 21, 22 or 23")
    if response.completion == 5 and response.detailed_completion not in (
            set(range(1, 20)) | {27, 29, 94, 104} | set(range(31, 71))):
        raise ValueError(f"WINDW/{code} completion 5 requires a documented record detail")
    if response.completion not in {3, 5} and response.detailed_completion != 0:
        raise ValueError(f"WINDW/{code} detail must be zero except for completion 3 or 5")
    if expected is not None and (response.completion, response.detailed_completion) != expected:
        raise ValueError(f"WINDW/{code} request requires completion {expected}")
    error_flag = Address("R" if profile_name.upper() in {"A", "B"} else "Z",
                         9000 if profile_name.upper() in {"A", "B"} else 0, 0)
    memory._offset(control, total, write=True)
    memory._offset(error_flag, 1, write=True)
    updated = bytearray(original)
    updated[2:4] = struct.pack("<H", response.completion)
    updated[12:14] = struct.pack("<H", response.detailed_completion)
    memory.write_bytes(control, bytes(updated))
    memory.write_bit(error_flag, response.completion != 0)
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True


def execute_windw_edge_data(memory: MemoryStore, control: Address,
                            fixture: CncFixtureSet | None, profile_name: str,
                            instruction_index: int, cycle: int, pending: dict,
                            completed: dict) -> bool:
    """Write the full documented edge record (Â§5.7.25, pp. 832-834)."""
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDW/439 requires an explicit window fixture")
    memory._offset(control, 70, write=False)
    original = memory.snapshot_bytes(control.area, control.byte, 70)
    code, _, length, magazine, attribute, selector = struct.unpack("<HHHhhh", original[:12])
    detail_in = struct.unpack_from("<H", original, 12)[0]
    edge_position, reserved = struct.unpack_from("<iI", original, 14)
    payload = original[22:70]
    if code != 439 or length != 48 or attribute != 0 or detail_in != 0:
        raise ValueError("WINDW/439 requires L=48, M=0 and input detailed completion=0")
    if reserved != 0 or payload[14:16] != b"\0\0":
        raise ValueError("WINDW/439 reserved input bytes must be zero")
    if payload[12] not in {0, 1}:
        raise ValueError("WINDW/439 tool-life status must be 0 or 1")
    expected = None
    if "multi-edge-tools" not in fixture.options:
        expected = (6, 0)
    elif magazine < 0:
        expected = (3, 21)
    elif selector < 0:
        expected = (3, 23 if magazine == 0 else 22)
    elif edge_position < 0:
        expected = (3, 96)
    request = struct.pack("<HHhhhiI", code, length, magazine, attribute,
                          selector, edge_position, reserved) + payload
    route = (length, magazine, attribute, selector, edge_position, payload)
    key = (fixture.revision, route, request)
    if completed.get(instruction_index) == key:
        return True
    current = pending.get(instruction_index)
    if current is not None and (not isinstance(current, CncRequest) or
            (current.fixture_revision, current.route, current.request, current.function_code) !=
            (fixture.revision, route, request, code)):
        pending.pop(instruction_index, None)
        current = None
    response = fixture.lookup(52, 439, request, cycle)
    if response is None:
        future = [item for item in fixture.responses if item.sub_id == 52 and
                  item.function_code == 439 and item.request == request and item.effective_cycle > cycle]
        if not future:
            raise ValueError("WINDW/439 has no matching edge-data write fixture")
        due = min(future, key=lambda item: item.effective_cycle)
        if due.delay_cycles <= 0:
            raise ValueError("WINDW/439 is low-speed and requires a delayed response fixture")
        if current is None:
            pending[instruction_index] = CncRequest(52, instruction_index, fixture.revision,
                439, request, route, cycle, due.effective_cycle, fixture.provenance or due.provenance)
        return False
    if current is None or response.delay_cycles <= 0 or response.effective_cycle != current.due_cycle or \
            response.delay_cycles != current.due_cycle - current.submitted_cycle:
        raise ValueError("WINDW/439 response timing does not match a pending request")
    if response.completion not in {0, 2, 3, 5, 6, 7, 9}:
        raise ValueError("WINDW/439 fixture has undocumented completion")
    if response.completion == 0:
        if len(response.data) != 52 or response.data[4:] != payload:
            raise ValueError("WINDW/439 success fixture must return selected edge and echo the 48-byte record")
        returned_edge = struct.unpack_from("<i", response.data)[0]
        if ((edge_position != 0 and returned_edge != edge_position) or
                (edge_position == 0 and returned_edge <= 0) or response.detailed_completion != 0):
            raise ValueError("WINDW/439 fixture contradicts requested/written edge")
    elif response.data:
        raise ValueError("WINDW/439 error fixture cannot contain edge data")
    if response.completion == 3 and response.detailed_completion not in {21, 22, 23, 96}:
        raise ValueError("WINDW/439 completion 3 requires detail 21, 22, 23 or 96")
    if response.completion == 5 and response.detailed_completion not in {2, 3, 4, 5, 8, 9, 10, 11, 12, 13, 95, *range(31, 35)}:
        raise ValueError("WINDW/439 completion 5 requires documented edge-field detail")
    if response.completion not in {3, 5} and response.detailed_completion != 0:
        raise ValueError("WINDW/439 detail must be zero except for completion 3 or 5")
    if expected is not None and (response.completion, response.detailed_completion) != expected:
        raise ValueError(f"WINDW/439 request requires completion {expected}")
    error_flag = Address("R" if profile_name.upper() in {"A", "B"} else "Z",
                         9000 if profile_name.upper() in {"A", "B"} else 0, 0)
    memory._offset(error_flag, 1, write=True)
    updated = bytearray(original)
    updated[2:4] = struct.pack("<H", response.completion)
    updated[12:14] = struct.pack("<H", response.detailed_completion)
    if response.data:
        updated[18:70] = response.data
    memory.write_bytes(control, bytes(updated))
    memory.write_bit(error_flag, response.completion != 0)
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True


def execute_windw_each_edge_data(memory: MemoryStore, control: Address,
                                 fixture: CncFixtureSet | None, profile_name: str,
                                 instruction_index: int, cycle: int, pending: dict,
                                 completed: dict) -> bool:
    """Write one typed field on a selected multi-edge record (Â§5.7.27, pp. 838-840)."""
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDW/441 requires an explicit window fixture")
    memory._offset(control, 26, write=False)
    head = memory.snapshot_bytes(control.area, control.byte, 26)
    code, _, length, magazine, data_type, selector = struct.unpack("<HHHhhh", head[:12])
    detail_in = struct.unpack_from("<H", head, 12)[0]
    edge_position, reserved = struct.unpack_from("<iI", head, 14)
    valid_sizes = {2:4, 3:4, 4:4, 5:1, 6:1, 8:2, 9:2, 10:4, 11:4, 12:2, 13:2,
                   31:4, 32:4, 33:4, 34:4}
    if code != 441 or detail_in != 0:
        raise ValueError("WINDW/441 requires input detailed completion=0")
    required_size = valid_sizes.get(data_type)
    if required_size is not None and length != required_size:
        expected = (2, 0)
    elif required_size is None:
        expected = (4, 0)
    elif length not in {1, 2, 4}:
        expected = (2, 0)
    elif "multi-edge-tools" not in fixture.options:
        expected = (6, 0)
    elif magazine < 0:
        expected = (3, 21)
    elif selector < 0:
        expected = (3, 23 if magazine == 0 else 22)
    elif edge_position < 0:
        expected = (3, 96)
    else:
        expected = None
    total = 22 + length
    memory._offset(control, total, write=False)
    original = memory.snapshot_bytes(control.area, control.byte, total)
    payload = original[22:total]
    if reserved != 0 or any(original[18:22]):
        raise ValueError("WINDW/441 reserved input data-area-1 bytes must be zero")
    if len(payload) != length:
        raise ValueError("WINDW/441 typed input value does not match L")
    request = struct.pack("<HHhhhiI", code, length, magazine, data_type,
                           selector, edge_position, reserved) + payload
    route = (length, magazine, data_type, selector, edge_position, payload)
    key = (fixture.revision, route, request)
    if completed.get(instruction_index) == key:
        return True
    current = pending.get(instruction_index)
    if current is not None and (not isinstance(current, CncRequest) or
            (current.fixture_revision, current.route, current.request, current.function_code) !=
            (fixture.revision, route, request, code)):
        pending.pop(instruction_index, None)
        current = None
    response = fixture.lookup(52, 441, request, cycle)
    if response is None:
        future = [item for item in fixture.responses if item.sub_id == 52 and
                  item.function_code == 441 and item.request == request and item.effective_cycle > cycle]
        if not future:
            raise ValueError("WINDW/441 has no matching typed edge-data fixture")
        due = min(future, key=lambda item: item.effective_cycle)
        if due.delay_cycles <= 0:
            raise ValueError("WINDW/441 is low-speed and requires a delayed response fixture")
        if current is None:
            pending[instruction_index] = CncRequest(52, instruction_index, fixture.revision,
                441, request, route, cycle, due.effective_cycle, fixture.provenance or due.provenance)
        return False
    if current is None or response.delay_cycles <= 0 or response.effective_cycle != current.due_cycle or \
            response.delay_cycles != current.due_cycle - current.submitted_cycle:
        raise ValueError("WINDW/441 response timing does not match a pending request")
    if response.completion not in {0, 2, 3, 4, 5, 6, 7, 9}:
        raise ValueError("WINDW/441 fixture has undocumented completion")
    if expected is not None and response.completion != expected[0]:
        raise ValueError(f"WINDW/441 request requires completion {expected[0]}")
    if response.completion == 0:
        if len(response.data) != 4 + length or response.data[4:] != payload:
            raise ValueError("WINDW/441 success fixture must return selected edge and echo typed value")
        written_edge = struct.unpack_from("<i", response.data)[0]
        if ((edge_position != 0 and written_edge != edge_position) or
                (edge_position == 0 and written_edge <= 0) or response.detailed_completion != 0):
            raise ValueError("WINDW/441 fixture contradicts requested/written edge")
    elif response.data:
        raise ValueError("WINDW/441 error fixture cannot contain edge data")
    details = {2: {2}, 3: {3}, 4: {4}, 5: {5}, 6: {6}, 8: {8}, 9: {9},
               10: {10}, 11: {11}, 12: {12}, 13: {13}, 31: {31}, 32: {32},
               33: {33}, 34: {34}, 95: {95}}
    if response.completion == 3 and response.detailed_completion not in {21, 22, 23, 96}:
        raise ValueError("WINDW/441 completion 3 requires detail 21, 22, 23 or 96")
    if response.completion == 5 and response.detailed_completion not in {data_type, 95}:
        raise ValueError("WINDW/441 completion 5 requires documented field detail")
    if response.completion not in {3, 5} and response.detailed_completion != 0:
        raise ValueError("WINDW/441 detail must be zero except for completion 3 or 5")
    if expected is not None and (response.completion, response.detailed_completion) != expected:
        raise ValueError(f"WINDW/441 request requires completion/detail {expected}")
    error_flag = Address("R" if profile_name.upper() in {"A", "B"} else "Z",
                         9000 if profile_name.upper() in {"A", "B"} else 0, 0)
    memory._offset(control, total, write=True)
    memory._offset(error_flag, 1, write=True)
    updated = bytearray(original)
    updated[2:4] = struct.pack("<H", response.completion)
    updated[12:14] = struct.pack("<H", response.detailed_completion)
    if response.data:
        updated[18:22] = response.data[:4]
        updated[22:total] = response.data[4:]
    memory.write_bytes(control, bytes(updated))
    memory.write_bit(error_flag, response.completion != 0)
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True


def execute_windw_each_tool_data_by_search(memory: MemoryStore, control: Address,
                                           fixture: CncFixtureSet | None, profile_name: str,
                                           instruction_index: int, cycle: int, pending: dict,
                                           completed: dict) -> bool:
    """Search and write one typed tool-management field (Â§5.7.15, pp. 807-810)."""
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDW/422 requires an explicit window fixture")
    memory._offset(control, 22, write=False)
    head = memory.snapshot_bytes(control.area, control.byte, 22)
    code, _, length, search_kind, data_type, number2 = struct.unpack("<HHHhhh", head[:12])
    detail_in = struct.unpack_from("<H", head, 12)[0]
    search1, search2 = struct.unpack_from("<ii", head, 14)
    widths = {1:4,2:4,3:4,4:4,5:1,6:1,7:2,8:2,9:2,10:4,11:4,12:2,13:2,
              14:2,15:2,16:2,17:2,18:2,19:1, **{n:4 for n in range(31,71)},
              100:0,101:0}
    width = widths.get(data_type)
    expected = None
    if width is None:
        expected = (4, 0)
    elif length != width:
        expected = (2, 0)
    elif search_kind not in {0,1,2}:
        expected = (3, 100)
    elif search_kind == 0 and (search1 < 0 or search1 > 32767):
        expected = (3, 101)
    elif search_kind == 0 and (search2 < 0 or search2 > 32767):
        expected = (3, 102)
    elif search_kind == 1 and search2 != 0:
        expected = (3, 102)
    elif search_kind == 1 and not 1 <= search1 <= 99_999_999:
        expected = (3, 101)
    elif search_kind == 2 and not 1 <= search1 <= 99_999_999:
        expected = (3, 101)
    elif search_kind == 2 and "tool-storage-position-reservation" not in fixture.options:
        expected = (6, 0)
    elif data_type in {100,101} and search_kind != 0:
        expected = (3, 100)
    elif data_type == 14 and "oversize-tools" not in fixture.options:
        expected = (6, 0)
    elif data_type in {15,16} and "multi-edge-support" not in fixture.options:
        expected = (6, 0)
    elif data_type in {17,18} and "tool-storage-position-reservation" not in fixture.options:
        expected = (6, 0)
    elif data_type == 19 and "multi-edge-tools" not in fixture.options:
        expected = (6, 0)
    elif 35 <= data_type <= 50 and not ({"customized-data-5-20", "customized-data-5-40"} & fixture.options):
        expected = (6, 0)
    elif 51 <= data_type <= 70 and "customized-data-5-40" not in fixture.options:
        expected = (6, 0)
    elif "tool-pair" not in fixture.options:
        expected = (6, 0)
    if detail_in != 0 or number2 != 0:
        raise ValueError("WINDW/422 requires N2 and input detailed completion=0")
    total = 22 + length
    memory._offset(control, total, write=False)
    original = memory.snapshot_bytes(control.area, control.byte, total)
    value = original[22:total]
    request = original[:2] + original[4:12] + original[14:22] + value
    route = (length, search_kind, data_type, search1, search2, value)
    key = (fixture.revision, route, request)
    if completed.get(instruction_index) == key:
        return True
    current = pending.get(instruction_index)
    if current is not None and (not isinstance(current, CncRequest) or
            (current.fixture_revision, current.route, current.request, current.function_code) !=
            (fixture.revision, route, request, code)):
        pending.pop(instruction_index, None)
        current = None
    response = fixture.lookup(52, 422, request, cycle)
    if response is None:
        future = [item for item in fixture.responses if item.sub_id == 52 and
                  item.function_code == 422 and item.request == request and item.effective_cycle > cycle]
        if not future:
            raise ValueError("WINDW/422 has no matching search-and-write fixture")
        due = min(future, key=lambda item: item.effective_cycle)
        if due.delay_cycles <= 0:
            raise ValueError("WINDW/422 is low-speed and requires a delayed response fixture")
        if current is None:
            pending[instruction_index] = CncRequest(52, instruction_index, fixture.revision,
                422, request, route, cycle, due.effective_cycle, fixture.provenance or due.provenance)
        return False
    if current is None or response.delay_cycles <= 0 or response.effective_cycle != current.due_cycle or \
            response.delay_cycles != current.due_cycle - current.submitted_cycle:
        raise ValueError("WINDW/422 response timing does not match a pending request")
    if response.completion not in {0, 2, 3, 4, 5, 6, 7, 9}:
        raise ValueError("WINDW/422 fixture has undocumented completion")
    if response.completion == 0:
        if response.data != value or response.detailed_completion != 0:
            raise ValueError("WINDW/422 success fixture must echo typed data with detail zero")
    elif response.data:
        raise ValueError("WINDW/422 error fixture cannot contain output data")
    if response.completion == 3 and response.detailed_completion not in {100, 101, 102, 103}:
        raise ValueError("WINDW/422 completion 3 requires detail 100-103")
    if response.completion == 5 and response.detailed_completion not in (
            set(range(1,20)) | {27,29,94,104} | set(range(31,71))):
        raise ValueError("WINDW/422 completion 5 requires documented data-field detail")
    if response.completion not in {3,5} and response.detailed_completion != 0:
        raise ValueError("WINDW/422 detail must be zero except for completion 3 or 5")
    if expected is not None and (response.completion, response.detailed_completion) != expected:
        raise ValueError(f"WINDW/422 request requires completion/detail {expected}")
    error_flag = Address("R" if profile_name.upper() in {"A", "B"} else "Z",
                         9000 if profile_name.upper() in {"A", "B"} else 0, 0)
    memory._offset(control, total, write=True)
    memory._offset(error_flag, 1, write=True)
    updated = bytearray(original)
    updated[2:4] = struct.pack("<H", response.completion)
    updated[12:14] = struct.pack("<H", response.detailed_completion)
    memory.write_bytes(control, bytes(updated))
    memory.write_bit(error_flag, response.completion != 0)
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True


def _execute_tool_data_by_search(memory: MemoryStore, control: Address,
                                 fixture: CncFixtureSet | None, profile_name: str,
                                 instruction_index: int, cycle: int, pending: dict,
                                 completed: dict, *, write: bool) -> bool:
    code, sub_id = (419, 52) if write else (421, 51)
    if fixture is None or "window" not in fixture.options:
        raise ValueError(f"CNC/{code} requires an explicit window fixture")
    memory._offset(control, 22, write=False)
    head = memory.snapshot_bytes(control.area, control.byte, 22)
    actual, _, input_length, search_kind, attribute, number2 = struct.unpack("<HHHhhh", head[:12])
    detail_in = struct.unpack_from("<H", head, 12)[0]
    search1, search2 = struct.unpack_from("<ii", head, 14)
    if actual != code or attribute != 0 or number2 != 0 or detail_in != 0:
        raise ValueError(f"CNC/{code} requires M=N2=input detail=0")
    if "customized-data-5-40" in fixture.options:
        record_length = 220
    elif "customized-data-5-20" in fixture.options:
        record_length = 140
    else:
        record_length = 76
    wire_length = record_length + 8
    if write and input_length != wire_length:
        raise ValueError(f"WINDW/419 requires L={wire_length} for configured record options")
    if not write and input_length not in {0, wire_length}:
        raise ValueError("WINDR/421 input L is ignored and should be zero or the output record length")
    total = 22 + record_length
    memory._offset(control, total, write=write)
    original = memory.snapshot_bytes(control.area, control.byte, total)
    record = original[22:]
    if write and (record[32:36] != bytes(4) or record[51:60] != bytes(9)):
        raise ValueError("WINDW/419 reserved record bytes must be zero")
    expected = None
    if search_kind not in {0, 1, 2}:
        expected = (3, 100)
    elif search_kind == 0 and (search1 < 0 or search1 > 32767):
        expected = (3, 101)
    elif search_kind == 0 and (search2 < 0 or search2 > 32767):
        expected = (3, 102)
    elif search_kind in {1, 2} and not 1 <= search1 <= 99_999_999:
        expected = (3, 101)
    elif search_kind == 1 and search2 != 0:
        expected = (3, 102)
    elif search_kind == 2 and "tool-storage-position-reservation" not in fixture.options:
        expected = (6, 0)
    elif "tool-pair" not in fixture.options:
        expected = (6, 0)
    request = struct.pack("<HHhhhii", code, wire_length, search_kind,
                          attribute, number2, search1, search2)
    if write:
        request += record
    route = (wire_length, search_kind, search1, search2, record if write else b"")
    key = (fixture.revision, route, request)
    if completed.get(instruction_index) == key:
        return True
    current = pending.get(instruction_index)
    if current is not None and (not isinstance(current, CncRequest) or
            (current.fixture_revision, current.route, current.request, current.function_code) !=
            (fixture.revision, route, request, code)):
        pending.pop(instruction_index, None)
        current = None
    response = fixture.lookup(sub_id, code, request, cycle)
    if response is None:
        future = [item for item in fixture.responses if item.sub_id == sub_id and
                  item.function_code == code and item.request == request and item.effective_cycle > cycle]
        if not future:
            raise ValueError(f"CNC/{code} has no matching search and tool-data fixture")
        due = min(future, key=lambda item: item.effective_cycle)
        if due.delay_cycles <= 0:
            raise ValueError(f"CNC/{code} is low-speed and requires a delayed response fixture")
        if current is None:
            pending[instruction_index] = CncRequest(sub_id, instruction_index, fixture.revision,
                code, request, route, cycle, due.effective_cycle, fixture.provenance or due.provenance)
        return False
    if current is None or response.delay_cycles <= 0 or response.effective_cycle != current.due_cycle or \
            response.delay_cycles != current.due_cycle - current.submitted_cycle:
        raise ValueError(f"CNC/{code} response timing does not match a pending request")
    allowed = {0,3,6,7,9} if not write else {0,2,3,5,6,7,9}
    if response.completion not in allowed:
        raise ValueError(f"CNC/{code} fixture has undocumented completion")
    if response.completion == 0:
        if len(response.data) != record_length:
            raise ValueError(f"CNC/{code} success fixture must contain {record_length} record bytes")
        if response.data[32:36] != bytes(4) or response.data[51:60] != bytes(9):
            raise ValueError(f"CNC/{code} fixture must preserve documented record reserved bytes")
        if write and response.data != record:
            raise ValueError("WINDW/419 success fixture must echo written tool record")
        if response.detailed_completion != 0:
            raise ValueError(f"CNC/{code} success detail must be zero")
    elif response.data:
        raise ValueError(f"CNC/{code} error fixture cannot contain tool record data")
    if response.completion == 3 and response.detailed_completion not in {21,22,23,100,101,102,103}:
        raise ValueError(f"CNC/{code} completion 3 requires documented search/selector detail")
    if write and response.completion == 5 and response.detailed_completion not in (
            set(range(1,20)) | {27,29,94,104} | set(range(31,71))):
        raise ValueError("WINDW/419 completion 5 requires documented record-field detail")
    if response.completion not in {3,5} and response.detailed_completion != 0:
        raise ValueError(f"CNC/{code} detail must be zero except for completion 3 or 5")
    if expected is not None and (response.completion, response.detailed_completion) != expected:
        raise ValueError(f"CNC/{code} request requires completion/detail {expected}")
    updated = bytearray(original)
    updated[2:4] = struct.pack("<H", response.completion)
    updated[4:6] = struct.pack("<H", wire_length)
    updated[12:14] = struct.pack("<H", response.detailed_completion)
    if not write and response.data:
        updated[22:] = response.data
    error_flag = Address("R" if profile_name.upper() in {"A", "B"} else "Z",
                         9000 if profile_name.upper() in {"A", "B"} else 0, 0)
    memory._offset(error_flag, 1, write=True)
    memory.write_bytes(control, bytes(updated))
    memory.write_bit(error_flag, response.completion != 0)
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True


def execute_windw_tool_data_by_search(memory: MemoryStore, control: Address,
                                     fixture: CncFixtureSet | None, profile_name: str,
                                     instruction_index: int, cycle: int, pending: dict,
                                     completed: dict) -> bool:
    return _execute_tool_data_by_search(memory, control, fixture, profile_name,
                                        instruction_index, cycle, pending, completed, write=True)


def execute_windr_tool_data_by_search(memory: MemoryStore, control: Address,
                                      fixture: CncFixtureSet | None, profile_name: str,
                                      cycle: int, instruction_index: int, pending: dict,
                                      completed: dict) -> bool:
    return _execute_tool_data_by_search(memory, control, fixture, profile_name,
                                        instruction_index, cycle, pending, completed, write=False)


def execute_windw_tool_life_scalar(memory: MemoryStore, control: Address,
                                   fixture: CncFixtureSet | None, profile_name: str,
                                   instruction_index: int, cycle: int, pending: dict,
                                   completed: dict) -> bool:
    """Write tool-life value/counter/type for §5.6.15–17 using delayed fixtures."""
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDW tool-life write requires an explicit window fixture")
    memory._offset(control, 10, write=False)
    header = memory.snapshot_bytes(control.area, control.byte, 10)
    code, _, length, number, attribute = struct.unpack("<HHHhh", header)
    expected_length = 2 if code == 166 else 4
    if code not in {164, 165, 166, 327, 328}:
        raise ValueError(f"WINDW function {code} has no handler")
    if length != expected_length:
        raise ValueError(f"WINDW/{code} requires data length L={expected_length}")
    if number < 0 or attribute != 0:
        raise ValueError(f"WINDW/{code} requires a nonnegative group number and M=0")
    if code in {327, 328} and "tool-life-management-b" not in fixture.options:
        raise ValueError(f"WINDW/{code} requires the tool-life-management-B option")
    total = 10 + length
    memory._offset(control, total, write=False)
    original = memory.snapshot_bytes(control.area, control.byte, total)
    payload = original[10:]
    value = struct.unpack("<I" if length == 4 else "<H", payload)[0]
    invalid_value = code == 166 and value not in {1, 2}
    request = original[:2] + original[4:]
    route = (length, number, attribute, payload)
    key = (fixture.revision, route, request)
    if completed.get(instruction_index) == key:
        return True
    current = pending.get(instruction_index)
    if current is not None and (not isinstance(current, CncRequest) or
            (current.fixture_revision, current.route, current.request, current.function_code) !=
            (fixture.revision, route, request, code)):
        pending.pop(instruction_index, None)
        current = None
    response = fixture.lookup(52, code, request, cycle)
    if response is None:
        future = [item for item in fixture.responses if item.sub_id == 52 and
                  item.function_code == code and item.request == request and item.effective_cycle > cycle]
        if not future:
            raise ValueError(f"WINDW/{code} has no matching tool-life write fixture")
        due = min(future, key=lambda item: item.effective_cycle)
        if due.delay_cycles <= 0:
            raise ValueError(f"WINDW/{code} is low-speed and requires a delayed response fixture")
        if current is None:
            pending[instruction_index] = CncRequest(52, instruction_index, fixture.revision,
                code, request, route, cycle, due.effective_cycle, fixture.provenance or due.provenance)
        return False
    if current is None or response.delay_cycles <= 0 or response.effective_cycle != current.due_cycle or \
            response.delay_cycles != current.due_cycle - current.submitted_cycle:
        raise ValueError(f"WINDW/{code} response timing does not match a pending request")
    allowed = {164: {0, 3, 5, 6, 13}, 165: {0, 3, 5, 6}, 166: {0, 3, 5, 6},
               327: {0, 3, 5, 6}, 328: {0, 3, 5, 6}}[code]
    if response.completion not in allowed or (invalid_value and response.completion != 5):
        raise ValueError(f"WINDW/{code} fixture has an undocumented completion for this request")
    if response.completion == 0 and response.data != payload:
        raise ValueError(f"WINDW/{code} success response must echo the written value")
    if response.completion and response.data:
        raise ValueError(f"WINDW/{code} error response cannot contain output data")
    error_flag = Address("R" if profile_name.upper() in {"A", "B"} else "Z",
                         9000 if profile_name.upper() in {"A", "B"} else 0, 0)
    memory._offset(control, total, write=True)
    memory._offset(error_flag, 1, write=True)
    updated = bytearray(original)
    updated[2:4] = struct.pack("<H", response.completion)
    memory.write_bytes(control, bytes(updated))
    memory.write_bit(error_flag, response.completion != 0)
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True


def execute_windw_tool_metadata(memory: MemoryStore, control: Address,
                                fixture: CncFixtureSet | None, profile_name: str,
                                instruction_index: int, cycle: int, pending: dict,
                                completed: dict) -> bool:
    """Write tool offsets/status/number by group and tool/order (§5.6.18–24)."""
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDW tool metadata write requires an explicit window fixture")
    memory._offset(control, 10, write=False)
    header = memory.snapshot_bytes(control.area, control.byte, 10)
    code, _, length, number, attribute = struct.unpack("<HHHhh", header)
    expected_length = 2 if code in {171, 172} else 4
    if code not in {167, 168, 169, 170, 171, 172, 173}:
        raise ValueError(f"WINDW function {code} has no handler")
    if length != expected_length:
        raise ValueError(f"WINDW/{code} requires data length L={expected_length}")
    if number < 0 or attribute < 0:
        raise ValueError(f"WINDW/{code} requires nonnegative group and tool/order numbers")
    total = 10 + length
    memory._offset(control, total, write=False)
    original = memory.snapshot_bytes(control.area, control.byte, total)
    payload = original[10:]
    value = struct.unpack("<I" if length == 4 else "<H", payload)[0]
    if code in {167, 168, 169, 170} and not 1 <= value <= 255:
        raise ValueError(f"WINDW/{code} compensation values must be 1..255; manual has no defined error result outside range")
    if code in {171, 172} and value not in {1, 2}:
        raise ValueError(f"WINDW/{code} tool command must be 1 (clear) or 2 (skip)")
    if code == 173 and not 1 <= value <= 99_999_999:
        raise ValueError("WINDW/173 tool number must be 1..99999999")
    request = original[:2] + original[4:]
    route = (length, number, attribute, payload)
    key = (fixture.revision, route, request)
    if completed.get(instruction_index) == key:
        return True
    current = pending.get(instruction_index)
    if current is not None and (not isinstance(current, CncRequest) or
            (current.fixture_revision, current.route, current.request, current.function_code) !=
            (fixture.revision, route, request, code)):
        pending.pop(instruction_index, None)
        current = None
    response = fixture.lookup(52, code, request, cycle)
    if response is None:
        future = [item for item in fixture.responses if item.sub_id == 52 and
                  item.function_code == code and item.request == request and item.effective_cycle > cycle]
        if not future:
            raise ValueError(f"WINDW/{code} has no matching tool metadata write fixture")
        due = min(future, key=lambda item: item.effective_cycle)
        if due.delay_cycles <= 0:
            raise ValueError(f"WINDW/{code} is low-speed and requires a delayed response fixture")
        if current is None:
            pending[instruction_index] = CncRequest(52, instruction_index, fixture.revision,
                code, request, route, cycle, due.effective_cycle, fixture.provenance or due.provenance)
        return False
    if current is None or response.delay_cycles <= 0 or response.effective_cycle != current.due_cycle or \
            response.delay_cycles != current.due_cycle - current.submitted_cycle:
        raise ValueError(f"WINDW/{code} response timing does not match a pending request")
    allowed = {
        167: {0, 3, 4, 5, 6}, 168: {0, 3, 4, 6},
        169: {0, 3, 4, 5, 6}, 170: {0, 3, 4, 6},
        171: {0, 3, 4, 5, 6}, 172: {0, 3, 4, 6}, 173: {0, 3, 4, 6},
    }[code]
    if response.completion not in allowed:
        raise ValueError(f"WINDW/{code} fixture has an undocumented completion code")
    if response.completion == 0 and response.data != payload:
        raise ValueError(f"WINDW/{code} success response must echo the written value")
    if response.completion and response.data:
        raise ValueError(f"WINDW/{code} error response cannot contain output data")
    error_flag = Address("R" if profile_name.upper() in {"A", "B"} else "Z",
                         9000 if profile_name.upper() in {"A", "B"} else 0, 0)
    memory._offset(control, total, write=True)
    memory._offset(error_flag, 1, write=True)
    updated = bytearray(original)
    updated[2:4] = struct.pack("<H", response.completion)
    memory.write_bytes(control, bytes(updated))
    memory.write_bit(error_flag, response.completion != 0)
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True


def execute_windw_extended_registration(memory: MemoryStore, control: Address,
                                        fixture: CncFixtureSet | None, profile_name: str,
                                        instruction_index: int, cycle: int, pending: dict,
                                        completed: dict) -> bool:
    """Register an eight-digit tool and its group life settings (§5.6.27)."""
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDW/202 requires an explicit window fixture")
    memory._offset(control, 12, write=False)
    header = memory.snapshot_bytes(control.area, control.byte, 12)
    code, _, length, number, tool_number = struct.unpack("<HHHHI", header)
    if length != 8 or number != 0:
        raise ValueError("WINDW/202 requires L=8 and N=0")
    total = 20
    memory._offset(control, total, write=False)
    original = memory.snapshot_bytes(control.area, control.byte, total)
    payload = original[12:20]
    group, counter_type, life = struct.unpack("<HHI", payload)
    if "tool-life-management" not in fixture.options:
        raise ValueError("WINDW/202 requires the tool-life-management option")
    request = original[:2] + original[4:]
    route = (length, number, tool_number, payload)
    key = (fixture.revision, route, request)
    if completed.get(instruction_index) == key:
        return True
    current = pending.get(instruction_index)
    if current is not None and (not isinstance(current, CncRequest) or
            (current.fixture_revision, current.route, current.request, current.function_code) !=
            (fixture.revision, route, request, code)):
        pending.pop(instruction_index, None)
        current = None
    response = fixture.lookup(52, 202, request, cycle)
    if response is None:
        future = [item for item in fixture.responses if item.sub_id == 52 and
                  item.function_code == 202 and item.request == request and item.effective_cycle > cycle]
        if not future:
            raise ValueError("WINDW/202 has no matching eight-digit registration fixture")
        due = min(future, key=lambda item: item.effective_cycle)
        if due.delay_cycles <= 0:
            raise ValueError("WINDW/202 is low-speed and requires a delayed response fixture")
        if current is None:
            pending[instruction_index] = CncRequest(52, instruction_index, fixture.revision,
                202, request, route, cycle, due.effective_cycle, fixture.provenance or due.provenance)
        return False
    if current is None or response.delay_cycles <= 0 or response.effective_cycle != current.due_cycle or \
            response.delay_cycles != current.due_cycle - current.submitted_cycle:
        raise ValueError("WINDW/202 response timing does not match a pending request")
    if response.completion not in {0, 3, 4, 5, 6}:
        raise ValueError("WINDW/202 fixture has an undocumented completion code")
    if response.completion == 0:
        if not 1 <= group <= 1024 or counter_type not in {1, 2} or not 1 <= tool_number <= 99_999_999:
            raise ValueError("WINDW/202 success fixture contradicts documented registration ranges")
        if response.data != payload:
            raise ValueError("WINDW/202 success response must echo group, counter type, and life value")
    elif response.data:
        raise ValueError("WINDW/202 error response cannot contain output data")
    error_flag = Address("R" if profile_name.upper() in {"A", "B"} else "Z",
                         9000 if profile_name.upper() in {"A", "B"} else 0, 0)
    memory._offset(control, total, write=True)
    memory._offset(error_flag, 1, write=True)
    updated = bytearray(original)
    updated[2:4] = struct.pack("<H", response.completion)
    memory.write_bytes(control, bytes(updated))
    memory.write_bit(error_flag, response.completion != 0)
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True


def execute_windw_interference_object(memory: MemoryStore, control: Address,
                                      fixture: CncFixtureSet | None, profile_name: str,
                                      instruction_index: int, cycle: int, pending: dict,
                                      completed: dict) -> bool:
    """Change a 3D interference object and valid figure number (§5.4.33)."""
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDW/436 requires an explicit window fixture")
    memory._offset(control, 10, write=False)
    header = memory.snapshot_bytes(control.area, control.byte, 10)
    code, _, length, number, attribute = struct.unpack("<HHHhh", header)
    if code != 436:
        raise ValueError(f"WINDW function {code} has no handler")
    if attribute != 0:
        raise ValueError("WINDW/436 requires M=0")
    if length not in {0, 2}:
        raise ValueError("WINDW/436 requires data length L=2")
    total = 10 + length
    memory._offset(control, total, write=False)
    original = memory.snapshot_bytes(control.area, control.byte, total)
    payload = original[10:]
    figure = struct.unpack("<h", payload)[0] if length == 2 else 0
    errors = set()
    if length != 2:
        errors.add(2)
    if not 1 <= number <= 6:
        errors.add(3)
    if length == 2 and not 0 <= figure <= 10:
        errors.add(5)
    if "built-in-3d-interference" not in fixture.options:
        errors.add(6)
    if len(errors) > 1:
        raise ValueError("WINDW/436 combined invalid operands have undocumented completion priority")
    expected_completion = next(iter(errors), None)
    request = original[:2] + original[4:]
    route = (length, number, attribute, payload)
    key = (fixture.revision, route, request)
    if completed.get(instruction_index) == key:
        return True
    current = pending.get(instruction_index)
    if current is not None and (not isinstance(current, CncRequest) or
            (current.fixture_revision, current.route, current.request, current.function_code) !=
            (fixture.revision, route, request, code)):
        pending.pop(instruction_index, None)
        current = None
    response = fixture.lookup(52, 436, request, cycle)
    if response is None:
        future = [item for item in fixture.responses if item.sub_id == 52 and
                  item.function_code == 436 and item.request == request and item.effective_cycle > cycle]
        if not future:
            raise ValueError("WINDW/436 has no matching interference-object fixture")
        due = min(future, key=lambda item: item.effective_cycle)
        if due.delay_cycles <= 0:
            raise ValueError("WINDW/436 is low-speed and requires a delayed response fixture")
        if current is None:
            pending[instruction_index] = CncRequest(52, instruction_index, fixture.revision,
                436, request, route, cycle, due.effective_cycle, fixture.provenance or due.provenance)
        return False
    if current is None or response.delay_cycles <= 0 or response.effective_cycle != current.due_cycle or \
            response.delay_cycles != current.due_cycle - current.submitted_cycle:
        raise ValueError("WINDW/436 response timing does not match a pending request")
    if response.completion not in {0, 1, 2, 3, 5, 6}:
        raise ValueError("WINDW/436 fixture has an undocumented completion code")
    if expected_completion is not None and response.completion != expected_completion:
        raise ValueError(f"WINDW/436 request requires completion {expected_completion}")
    if response.completion == 0 and response.data != payload:
        raise ValueError("WINDW/436 success response must echo the valid figure number")
    if response.completion and response.data:
        raise ValueError("WINDW/436 error response cannot contain output data")
    error_flag = Address("R" if profile_name.upper() in {"A", "B"} else "Z",
                         9000 if profile_name.upper() in {"A", "B"} else 0, 0)
    memory._offset(control, total, write=True)
    memory._offset(error_flag, 1, write=True)
    updated = bytearray(original)
    updated[2:4] = struct.pack("<H", response.completion)
    memory.write_bytes(control, bytes(updated))
    memory.write_bit(error_flag, response.completion != 0)
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True


def execute_windw_tool_figure(memory: MemoryStore, control: Address,
                              fixture: CncFixtureSet | None, profile_name: str,
                              profile_context, instruction_index: int, cycle: int,
                              pending: dict, completed: dict) -> bool:
    """Request CNC generation of a tool figure for 3D interference check (§5.4.31)."""
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDW/431 requires an explicit window fixture")
    memory._offset(control, 10, write=False)
    head = memory.snapshot_bytes(control.area, control.byte, 10)
    code, _, length, number, attribute = struct.unpack("<HHHhh", head)
    if code != 431:
        raise ValueError(f"WINDW function {code} has no handler")
    if number != 0 or attribute != 0:
        raise ValueError("WINDW/431 requires N=0 and M=0")
    if length not in {0, 2}:
        raise ValueError("WINDW/431 supports a two-byte tool compensation number")
    total = 10 + length
    memory._offset(control, total, write=False)
    original = memory.snapshot_bytes(control.area, control.byte, total)
    payload = original[10:]
    value = struct.unpack("<h", payload)[0] if length == 2 else 0
    parameters = profile_context.parameters if profile_context is not None else {}
    try:
        if "TDITL" in parameters:
            tditl_enabled = bool(int(str(parameters["TDITL"]), 0))
        else:
            tditl_enabled = bool(int(str(parameters.get("10930", "0")), 0) & (1 << 2))
    except ValueError:
        raise ValueError("CNC parameter 10930#2 (TDITL) must be an integer for WINDW/431")
    expected_errors = set()
    if "tool-figure-making" not in fixture.options or tditl_enabled:
        expected_errors.add(6)
    if length != 2:
        expected_errors.add(2)
    elif value < 1:
        expected_errors.add(5)
    if len(expected_errors) > 1:
        raise ValueError("WINDW/431 combined invalid operands have undocumented completion priority")
    expected_completion = next(iter(expected_errors), None)
    request = original[:2] + original[4:]
    route = (length, number, attribute, payload)
    key = (fixture.revision, route, request)
    if completed.get(instruction_index) == key:
        return True
    current = pending.get(instruction_index)
    if current is not None and (not isinstance(current, CncRequest) or
            (current.fixture_revision, current.route, current.request, current.function_code) !=
            (fixture.revision, route, request, code)):
        pending.pop(instruction_index, None)
        current = None
    response = fixture.lookup(52, 431, request, cycle)
    if response is None:
        future = [item for item in fixture.responses if item.sub_id == 52 and
                  item.function_code == 431 and item.request == request and item.effective_cycle > cycle]
        if not future:
            raise ValueError("WINDW/431 has no matching tool-figure fixture")
        due = min(future, key=lambda item: item.effective_cycle)
        if due.delay_cycles <= 0:
            raise ValueError("WINDW/431 is low-speed and requires a delayed response fixture")
        if current is None:
            pending[instruction_index] = CncRequest(52, instruction_index, fixture.revision,
                431, request, route, cycle, due.effective_cycle, fixture.provenance or due.provenance)
        return False
    if current is None or response.delay_cycles <= 0 or response.effective_cycle != current.due_cycle or \
            response.delay_cycles != current.due_cycle - current.submitted_cycle:
        raise ValueError("WINDW/431 response timing does not match a pending request")
    if response.completion not in {0, 1, 2, 5, 6}:
        raise ValueError("WINDW/431 fixture has an undocumented completion code")
    if expected_completion is not None and response.completion != expected_completion:
        raise ValueError(f"WINDW/431 request requires completion {expected_completion}")
    if response.completion == 0 and response.data != payload:
        raise ValueError("WINDW/431 success response must echo tool compensation number")
    if response.completion and response.data:
        raise ValueError("WINDW/431 error response cannot contain output data")
    error_flag = Address("R" if profile_name.upper() in {"A", "B"} else "Z",
                         9000 if profile_name.upper() in {"A", "B"} else 0, 0)
    memory._offset(control, total, write=True)
    memory._offset(error_flag, 1, write=True)
    updated = bytearray(original)
    updated[2:4] = struct.pack("<H", response.completion)
    memory.write_bytes(control, bytes(updated))
    memory.write_bit(error_flag, response.completion != 0)
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True


def execute_windw_pitch_error(memory: MemoryStore, control: Address,
                              fixture: CncFixtureSet | None, profile_name: str,
                              instruction_index: int, cycle: int, pending: dict,
                              completed: dict) -> bool:
    """Write one pitch-error value using the low-speed §5.4.30 contract."""
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDW/396 requires an explicit window fixture")
    memory._offset(control, 10, write=False)
    head = memory.snapshot_bytes(control.area, control.byte, 10)
    code, _, length, number, attribute = struct.unpack("<HHHhh", head)
    if code != 396:
        raise ValueError(f"WINDW function {code} has no handler")
    if attribute != 0:
        raise ValueError("WINDW/396 requires data attribute M=0")
    if length not in {0, 1}:
        raise ValueError("WINDW/396 supports a one-byte value; larger malformed lengths are rejected")
    total = 10 + length
    memory._offset(control, total, write=False)
    original = memory.snapshot_bytes(control.area, control.byte, total)
    payload = original[10:]
    request = original[:2] + original[4:]
    route = (length, number, attribute, payload)
    key = (fixture.revision, route, request)
    if completed.get(instruction_index) == key:
        return True
    current = pending.get(instruction_index)
    if current is not None and (not isinstance(current, CncRequest) or
            (current.fixture_revision, current.route, current.request, current.function_code) !=
            (fixture.revision, route, request, code)):
        pending.pop(instruction_index, None)
        current = None
    response = fixture.lookup(52, 396, request, cycle)
    if response is None:
        future = [item for item in fixture.responses if item.sub_id == 52 and
                  item.function_code == 396 and item.request == request and item.effective_cycle > cycle]
        if not future:
            raise ValueError("WINDW/396 has no matching pitch-error write fixture")
        due = min(future, key=lambda item: item.effective_cycle)
        if due.delay_cycles <= 0:
            raise ValueError("WINDW/396 is low-speed and requires a delayed fixture")
        if current is None:
            pending[instruction_index] = CncRequest(52, instruction_index, fixture.revision,
                396, request, route, cycle, due.effective_cycle, fixture.provenance or due.provenance)
        return False
    if current is None or response.delay_cycles <= 0 or response.effective_cycle != current.due_cycle or \
            response.delay_cycles != current.due_cycle - current.submitted_cycle:
        raise ValueError("WINDW/396 response timing does not match a pending request")
    if length == 0 and response.completion != 2:
        raise ValueError("WINDW/396 L=0 requires documented invalid-length completion 2")
    if length == 1 and response.completion not in {0, 3}:
        raise ValueError("WINDW/396 fixture has an undocumented completion code")
    if response.completion == 0 and response.data != payload:
        raise ValueError("WINDW/396 success response must echo the pitch-error value")
    if response.completion and response.data:
        raise ValueError("WINDW/396 error response cannot contain output data")
    error_flag = Address("R" if profile_name.upper() in {"A", "B"} else "Z",
                         9000 if profile_name.upper() in {"A", "B"} else 0, 0)
    memory._offset(control, total, write=True)
    memory._offset(error_flag, 1, write=True)
    updated = bytearray(original)
    updated[2:4] = struct.pack("<H", response.completion)
    memory.write_bytes(control, bytes(updated))
    memory.write_bit(error_flag, response.completion != 0)
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True


def execute_windw_tool_life_delete(memory: MemoryStore, control: Address,
                                   fixture: CncFixtureSet | None, profile_name: str,
                                   instruction_index: int, cycle: int, pending: dict,
                                   completed: dict) -> bool:
    """Delete/clear tool-life records for §5.6.33–35; no data area is written."""
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDW tool-life delete requires an explicit window fixture")
    memory._offset(control, 10, write=False)
    original = memory.snapshot_bytes(control.area, control.byte, 10)
    code, _, length, number, attribute = struct.unpack("<HHHhh", original)
    if code not in {324, 325, 326}:
        raise ValueError(f"WINDW function {code} has no handler")
    if length != 0 or number < 0 or (code in {324, 326} and attribute != 0) or attribute < 0:
        raise ValueError(f"WINDW/{code} requires L=0 and manual-defined group/order selectors")
    if "tool-life-management" not in fixture.options:
        raise ValueError(f"WINDW/{code} requires the tool-life-management option")
    request = original[:2] + original[4:]
    route = (length, number, attribute)
    key = (fixture.revision, route, request)
    if completed.get(instruction_index) == key:
        return True
    current = pending.get(instruction_index)
    if current is not None and (not isinstance(current, CncRequest) or
            (current.fixture_revision, current.route, current.request, current.function_code) !=
            (fixture.revision, route, request, code)):
        pending.pop(instruction_index, None)
        current = None
    response = fixture.lookup(52, code, request, cycle)
    if response is None:
        future = [item for item in fixture.responses if item.sub_id == 52 and
                  item.function_code == code and item.request == request and item.effective_cycle > cycle]
        if not future:
            raise ValueError(f"WINDW/{code} has no matching tool-life delete fixture")
        due = min(future, key=lambda item: item.effective_cycle)
        if due.delay_cycles <= 0:
            raise ValueError(f"WINDW/{code} is low-speed and requires a delayed response fixture")
        if current is None:
            pending[instruction_index] = CncRequest(52, instruction_index, fixture.revision,
                code, request, route, cycle, due.effective_cycle, fixture.provenance or due.provenance)
        return False
    if current is None or response.delay_cycles <= 0 or response.effective_cycle != current.due_cycle or \
            response.delay_cycles != current.due_cycle - current.submitted_cycle:
        raise ValueError(f"WINDW/{code} response timing does not match a pending request")
    allowed = {324: {0, 3, 6}, 325: {0, 3, 4, 6}, 326: {0, 3, 6}}[code]
    if response.completion not in allowed or response.data:
        raise ValueError(f"WINDW/{code} fixture has invalid completion or unexpected data")
    error_flag = Address("R" if profile_name.upper() in {"A", "B"} else "Z",
                         9000 if profile_name.upper() in {"A", "B"} else 0, 0)
    memory._offset(control, 10, write=True)
    memory._offset(error_flag, 1, write=True)
    updated = bytearray(original)
    updated[2:4] = struct.pack("<H", response.completion)
    memory.write_bytes(control, bytes(updated))
    memory.write_bit(error_flag, response.completion != 0)
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True


def execute_windw_macro_extended(memory: MemoryStore, control: Address,
                                 fixture: CncFixtureSet | None, profile_name: str,
                                 instruction_index: int, cycle: int, pending: dict,
                                 completed: dict) -> bool:
    """Write an extended custom-macro variable using low-speed response (§5.4.15)."""
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDW/438 requires an explicit window fixture")
    memory._offset(control, 18, write=False)
    original = memory.snapshot_bytes(control.area, control.byte, 18)
    code, _, length, number, attribute = struct.unpack("<HHHiH", original[:12])
    payload = original[12:18]
    mantissa, decimals = struct.unpack("<ih", payload)
    if attribute != 0:
        raise ValueError("WINDW/438 requires data attribute M=0")
    if decimals != -1 and not 0 <= decimals <= 8:
        raise ValueError("WINDW/438 decimal count D2 must be -1 or 0..8")
    expected_errors = set()
    if length != 6:
        expected_errors.add(2)
    if "custom-macro-variables" not in fixture.options:
        expected_errors.add(6)
    if 100 <= number <= 999:
        addition = "custom-macro-common-variable-addition" in fixture.options
        embedded = "embedded-macros" in fixture.options
        common_ranges = [(100, 199 if addition else 149), (500, 999 if addition else 549)]
        if embedded:
            common_ranges.append((200, 499))
        if not any(lo <= number <= hi for lo, hi in common_ranges):
            expected_errors.add(3)
    if len(expected_errors) > 1:
        raise ValueError("WINDW/438 combined invalid length, variable, and option has undocumented priority")
    expected = next(iter(expected_errors), None)
    request = original[:2] + original[4:]
    route = (length, number, attribute, payload)
    key = (fixture.revision, route, request)
    if completed.get(instruction_index) == key:
        return True
    current = pending.get(instruction_index)
    if current is not None and (not isinstance(current, CncRequest) or
            (current.fixture_revision, current.route, current.request, current.function_code) !=
            (fixture.revision, route, request, code)):
        pending.pop(instruction_index, None)
        current = None
    response = fixture.lookup(52, 438, request, cycle)
    if response is None:
        future = [item for item in fixture.responses if item.sub_id == 52 and
                  item.function_code == 438 and item.request == request and item.effective_cycle > cycle]
        if not future:
            raise ValueError("WINDW/438 has no matching custom-macro write fixture")
        due = min(future, key=lambda item: item.effective_cycle)
        if due.delay_cycles <= 0:
            raise ValueError("WINDW/438 is low-speed and requires a delayed response fixture")
        if current is None:
            pending[instruction_index] = CncRequest(52, instruction_index, fixture.revision,
                438, request, route, cycle, due.effective_cycle, fixture.provenance or due.provenance)
        return False
    if current is None or response.delay_cycles <= 0 or response.effective_cycle != current.due_cycle or \
            response.delay_cycles != current.due_cycle - current.submitted_cycle:
        raise ValueError("WINDW/438 response timing does not match a pending request")
    if response.completion not in {0, 2, 3, 6} or (expected is not None and response.completion != expected):
        raise ValueError("WINDW/438 fixture has an undocumented completion for this request")
    if response.completion == 0 and response.data != payload:
        raise ValueError("WINDW/438 success response must echo mantissa and decimal count")
    if response.completion and response.data:
        raise ValueError("WINDW/438 error response cannot contain output data")
    error_flag = Address("R" if profile_name.upper() in {"A", "B"} else "Z",
                         9000 if profile_name.upper() in {"A", "B"} else 0, 0)
    memory._offset(control, 18, write=True)
    memory._offset(error_flag, 1, write=True)
    updated = bytearray(original)
    updated[2:4] = struct.pack("<H", response.completion)
    memory.write_bytes(control, bytes(updated))
    memory.write_bit(error_flag, response.completion != 0)
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True


def execute_windw_tool_metadata_extended(memory: MemoryStore, control: Address,
                                         fixture: CncFixtureSet | None, profile_name: str,
                                         instruction_index: int, cycle: int, pending: dict,
                                         completed: dict) -> bool:
    """Low-speed eight-digit tool metadata writes (§5.6.30–32)."""
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDW extended tool metadata requires an explicit window fixture")
    memory._offset(control, 12, write=False)
    original_header = memory.snapshot_bytes(control.area, control.byte, 12)
    code, _, length, number, tool_number = struct.unpack("<HHHHI", original_header)
    expected_length = 2 if code == 231 else 4
    if code not in {229, 230, 231}:
        raise ValueError(f"WINDW function {code} has no handler")
    if length != expected_length:
        raise ValueError(f"WINDW/{code} requires data length L={expected_length}")
    total = 12 + length
    memory._offset(control, total, write=False)
    original = memory.snapshot_bytes(control.area, control.byte, total)
    payload = original[12:]
    value = struct.unpack("<I" if length == 4 else "<H", payload)[0]
    if code in {229, 230} and not 1 <= value <= 255:
        raise ValueError(f"WINDW/{code} compensation number must be 1..255")
    if code == 231 and value not in {1, 2}:
        raise ValueError("WINDW/231 tool command must be 1 (clear) or 2 (skip)")
    request = original[:2] + original[4:]
    route = (length, number, tool_number, payload)
    key = (fixture.revision, route, request)
    if completed.get(instruction_index) == key:
        return True
    current = pending.get(instruction_index)
    if current is not None and (not isinstance(current, CncRequest) or
            (current.fixture_revision, current.route, current.request, current.function_code) !=
            (fixture.revision, route, request, code)):
        pending.pop(instruction_index, None)
        current = None
    response = fixture.lookup(52, code, request, cycle)
    if response is None:
        future = [item for item in fixture.responses if item.sub_id == 52 and
                  item.function_code == code and item.request == request and item.effective_cycle > cycle]
        if not future:
            raise ValueError(f"WINDW/{code} has no matching eight-digit tool metadata fixture")
        due = min(future, key=lambda item: item.effective_cycle)
        if due.delay_cycles <= 0:
            raise ValueError(f"WINDW/{code} is low-speed and requires a delayed response fixture")
        if current is None:
            pending[instruction_index] = CncRequest(52, instruction_index, fixture.revision,
                code, request, route, cycle, due.effective_cycle, fixture.provenance or due.provenance)
        return False
    if current is None or response.delay_cycles <= 0 or response.effective_cycle != current.due_cycle or \
            response.delay_cycles != current.due_cycle - current.submitted_cycle:
        raise ValueError(f"WINDW/{code} response timing does not match a pending request")
    if response.completion not in {0, 3, 4, 5, 6}:
        raise ValueError(f"WINDW/{code} fixture has an undocumented completion code")
    if response.completion == 0 and response.data != payload:
        raise ValueError(f"WINDW/{code} success response must echo the written value")
    if response.completion and response.data:
        raise ValueError(f"WINDW/{code} error response cannot contain output data")
    error_flag = Address("R" if profile_name.upper() in {"A", "B"} else "Z",
                         9000 if profile_name.upper() in {"A", "B"} else 0, 0)
    memory._offset(control, total, write=True)
    memory._offset(error_flag, 1, write=True)
    updated = bytearray(original)
    updated[2:4] = struct.pack("<H", response.completion)
    memory.write_bytes(control, bytes(updated))
    memory.write_bit(error_flag, response.completion != 0)
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True


def execute_windw150(memory: MemoryStore, control: Address, fixture: CncFixtureSet | None,
                     profile_name: str, instruction_index: int, cycle: int,
                     pending: dict, completed: dict) -> bool:
    """Enter a tool number on the CNC program-check screen (Â§5.4.26)."""
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDW/150 requires an explicit window fixture")
    if "program-check-screen-input" not in fixture.options:
        raise ValueError("WINDW/150 requires parameter 3108#2 and 13200#1 enabled in the fixture")
    memory._offset(control, 10, write=False)
    header = memory.snapshot_bytes(control.area, control.byte, 10)
    code, _, length, number, attribute = struct.unpack("<HHHhh", header)
    if code != 150:
        raise ValueError(f"WINDW function {code} has no handler")
    if attribute != 0:
        raise ValueError("WINDW/150 requires M=0")
    invalid_length = length != 4
    invalid_number = number not in {0, 1}
    if invalid_length and invalid_number:
        raise ValueError("WINDW/150 simultaneous invalid length and N have undocumented priority")
    total = 10 + length
    memory._offset(control, total, write=False)
    original = memory.snapshot_bytes(control.area, control.byte, total)
    payload = original[10:]
    request = original[:2] + original[4:]
    expected_error = 2 if invalid_length else 3 if invalid_number else None
    route = (length, number, attribute, payload)
    key = (fixture.revision, route, request)
    if completed.get(instruction_index) == key:
        return True
    current = pending.get(instruction_index)
    if current is not None and (not isinstance(current, CncRequest) or
            (current.fixture_revision, current.route, current.request, current.function_code) !=
            (fixture.revision, route, request, 150)):
        pending.pop(instruction_index, None)
        current = None
    response = fixture.lookup(52, 150, request, cycle)
    if response is None:
        future = [item for item in fixture.responses if item.sub_id == 52 and
                  item.function_code == 150 and item.request == request and item.effective_cycle > cycle]
        if not future:
            raise ValueError("WINDW/150 has no matching program-check-screen fixture")
        due = min(future, key=lambda item: item.effective_cycle)
        if due.delay_cycles <= 0:
            raise ValueError("WINDW/150 is low-speed and requires a delayed response fixture")
        if current is None:
            pending[instruction_index] = CncRequest(52, instruction_index, fixture.revision,
                150, request, route, cycle, due.effective_cycle, fixture.provenance or due.provenance)
        return False
    if current is None or response.delay_cycles <= 0 or response.effective_cycle != current.due_cycle or \
            response.delay_cycles != current.due_cycle - current.submitted_cycle:
        raise ValueError("WINDW/150 response timing does not match a pending request")
    if response.completion not in {0, 2, 3}:
        raise ValueError("WINDW/150 fixture has an undocumented completion")
    if expected_error is not None and response.completion != expected_error:
        raise ValueError(f"WINDW/150 request requires completion {expected_error}")
    if response.completion == 0 and response.data != payload:
        raise ValueError("WINDW/150 success response must echo the unsigned four-byte tool number")
    if response.completion and response.data:
        raise ValueError("WINDW/150 error response cannot contain output data")
    error_flag = Address("R" if profile_name.upper() in {"A", "B"} else "Z",
                         9000 if profile_name.upper() in {"A", "B"} else 0, 0)
    memory._offset(control, total, write=True)
    memory._offset(error_flag, 1, write=True)
    updated = bytearray(original)
    updated[2:4] = struct.pack("<H", response.completion)
    memory.write_bytes(control, bytes(updated))
    memory.write_bit(error_flag, response.completion != 0)
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True


def execute_windw139(memory: MemoryStore, control: Address, fixture: CncFixtureSet | None,
                     profile_name: str, instruction_index: int, cycle: int,
                     pending: dict, completed: dict) -> bool:
    """Write CNC date/time using a fixture-timed low-speed response (Â§5.4.28)."""
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDW/139 requires an explicit window fixture")
    memory._offset(control, 10, write=False)
    head = memory.snapshot_bytes(control.area, control.byte, 10)
    code, _, length, number, attribute = struct.unpack("<HHHhh", head)
    if code != 139:
        raise ValueError(f"WINDW function {code} has no handler")
    if attribute != 0:
        raise ValueError("WINDW/139 requires M=0")
    number_valid = number in {-1, 0, 1}
    valid_layout = (length == 6 and number in {0, 1}) or (length == 12 and number == -1)
    invalid_length = (length not in {6, 12} or
                      (length == 6 and number == -1) or
                      (length == 12 and number in {0, 1}))
    invalid_number = not number_valid
    if invalid_length and invalid_number:
        raise ValueError("WINDW/139 simultaneous invalid length and N have undocumented priority")
    total = 10 + length
    memory._offset(control, total, write=False)
    original = memory.snapshot_bytes(control.area, control.byte, total)
    payload = original[10:]
    request = original[:2] + original[4:]
    values = struct.unpack("<" + "h" * (length // 2), payload) if length in {6, 12} else ()
    if valid_layout:
        if length == 6 and number == 1:
            valid_values = 0 <= values[0] <= 23 and 0 <= values[1] <= 59 and 0 <= values[2] <= 59
        elif length == 6:
            valid_values = 2000 <= values[0] <= 2096 and 1 <= values[1] <= 12 and 1 <= values[2] <= 31
        else:
            year, month, day, hour, minute, second = values
            valid_values = (2000 <= year <= 2096 and 1 <= month <= 12 and 1 <= day <= 31 and
                            0 <= hour <= 23 and 0 <= minute <= 59 and 0 <= second <= 59)
        if not valid_values:
            expected_error = 5
        else:
            expected_error = None
    else:
        expected_error = 2 if invalid_length else 3
    route = (length, number, attribute, payload)
    key = (fixture.revision, route, request)
    if completed.get(instruction_index) == key:
        return True
    current = pending.get(instruction_index)
    if current is not None and (not isinstance(current, CncRequest) or
            (current.fixture_revision, current.route, current.request, current.function_code) !=
            (fixture.revision, route, request, 139)):
        pending.pop(instruction_index, None)
        current = None
    response = fixture.lookup(52, 139, request, cycle)
    if response is None:
        future = [item for item in fixture.responses if item.sub_id == 52 and
                  item.function_code == 139 and item.request == request and item.effective_cycle > cycle]
        if not future:
            raise ValueError("WINDW/139 has no matching date/time write fixture")
        due = min(future, key=lambda item: item.effective_cycle)
        if due.delay_cycles <= 0:
            raise ValueError("WINDW/139 is low-speed and requires a delayed response fixture")
        if current is None:
            pending[instruction_index] = CncRequest(52, instruction_index, fixture.revision,
                139, request, route, cycle, due.effective_cycle, fixture.provenance or due.provenance)
        return False
    if current is None or response.delay_cycles <= 0 or response.effective_cycle != current.due_cycle or \
            response.delay_cycles != current.due_cycle - current.submitted_cycle:
        raise ValueError("WINDW/139 response timing does not match a pending request")
    if response.completion not in {0, 2, 3, 5}:
        raise ValueError("WINDW/139 fixture has an undocumented completion")
    if expected_error is not None and response.completion != expected_error:
        raise ValueError(f"WINDW/139 request requires completion {expected_error}")
    if response.completion == 0 and response.data != payload:
        raise ValueError("WINDW/139 success response must echo all date/time fields")
    if response.completion and response.data:
        raise ValueError("WINDW/139 error response cannot contain output data")
    error_flag = Address("R" if profile_name.upper() in {"A", "B"} else "Z",
                         9000 if profile_name.upper() in {"A", "B"} else 0, 0)
    memory._offset(control, total, write=True)
    memory._offset(error_flag, 1, write=True)
    updated = bytearray(original)
    updated[2:4] = struct.pack("<H", response.completion)
    memory.write_bytes(control, bytes(updated))
    memory.write_bit(error_flag, response.completion != 0)
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True


def execute_windw60(memory: MemoryStore, control: Address, fixture: CncFixtureSet | None,
                    profile_name: str, instruction_index: int, cycle: int,
                    pending: dict, completed: dict) -> bool:
    """Write a P-code macro value through a fixture-timed low-speed response."""
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDW/60 requires an explicit window fixture")
    memory._offset(control, 12, write=False)
    header = memory.snapshot_bytes(control.area, control.byte, 12)
    code, _, length = struct.unpack("<HHH", header[:6])
    number = struct.unpack("<i", header[6:10])[0]
    attribute = struct.unpack("<h", header[10:12])[0]
    if code != 60:
        raise ValueError(f"WINDW function {code} has no handler")
    total = 12 + length
    memory._offset(control, total, write=False)
    original = memory.snapshot_bytes(control.area, control.byte, total)
    request = original[:2] + original[4:]
    valid_number = 10000 <= number <= 19999 or 20000 <= number <= 89999
    if attribute != 0:
        raise ValueError("WINDW/60 nonzero M has no documented completion mapping")
    invalid_length = length != 6
    macro_available = "p-code-macro-executor" in fixture.options
    if sum((invalid_length, not valid_number, not macro_available)) > 1:
        raise ValueError("WINDW/60 combined invalid request/option priority is undocumented")
    expected_error = 2 if invalid_length else 3 if not valid_number else 6 if not macro_available else None
    route = (number, attribute, length, original[12:])
    key = (fixture.revision, route, request)
    if completed.get(instruction_index) == key:
        return True
    current = pending.get(instruction_index)
    if current is not None and (not isinstance(current, CncRequest) or
            (current.fixture_revision, current.route, current.request, current.function_code) !=
            (fixture.revision, route, request, 60)):
        pending.pop(instruction_index, None)
        current = None
    response = fixture.lookup(52, 60, request, cycle)
    if response is None:
        future = [item for item in fixture.responses if item.sub_id == 52 and
                  item.function_code == 60 and item.request == request and item.effective_cycle > cycle]
        if not future:
            raise ValueError("WINDW/60 has no matching P-code write fixture")
        due = min(future, key=lambda item: item.effective_cycle)
        if due.delay_cycles <= 0:
            raise ValueError("WINDW/60 is low-speed and requires a delayed response fixture")
        if current is None:
            pending[instruction_index] = CncRequest(52, instruction_index, fixture.revision,
                60, request, route, cycle, due.effective_cycle, fixture.provenance or due.provenance)
        return False
    if current is None or response.delay_cycles <= 0 or response.effective_cycle != current.due_cycle or \
            response.delay_cycles != current.due_cycle - current.submitted_cycle:
        raise ValueError("WINDW/60 response timing does not match a pending request")
    if response.completion not in {0, 2, 3, 6}:
        raise ValueError("WINDW/60 fixture has an undocumented completion")
    if expected_error is not None and response.completion != expected_error:
        raise ValueError(f"WINDW/60 request requires completion {expected_error}")
    if response.completion == 0 and response.data != original[12:18]:
        raise ValueError("WINDW/60 success response must echo the six-byte macro value")
    if response.completion and response.data:
        raise ValueError("WINDW/60 error response cannot contain output data")
    error_flag = Address("R" if profile_name.upper() in {"A", "B"} else "Z",
                         9000 if profile_name.upper() in {"A", "B"} else 0, 0)
    memory._offset(control, total, write=True)
    memory._offset(error_flag, 1, write=True)
    updated = bytearray(original)
    updated[2:4] = struct.pack("<H", response.completion)
    memory.write_bytes(control, bytes(updated))
    memory.write_bit(error_flag, response.completion != 0)
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True


def execute_windr59(memory: MemoryStore, control: Address, fixture: CncFixtureSet | None,
                    number: int, decimal_places: int, cycle: int) -> bool:
    """Read a P-code macro variable using an exact high-speed fixture."""
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDR/59 requires an explicit window fixture")
    valid_number = 10000 <= number <= 19999 or 20000 <= number <= 89999
    valid_decimal = decimal_places == 0 or 1 <= decimal_places <= 8
    if not valid_decimal:
        raise ValueError("WINDR/59 M must be 0 or 1..8; invalid M completion is undocumented")
    request = struct.pack("<ih", number, decimal_places)
    expected_error = 3 if not valid_number else None
    response = (CncResponse(51, 59, request, b"", expected_error, 0,
                            "manual 5.4.22 invalid data number") if expected_error is not None
                else fixture.lookup(51, 59, request, cycle))
    if response is None:
        if any(item.sub_id == 51 and item.function_code == 59 and item.request == request and
               item.effective_cycle > cycle for item in fixture.responses):
            raise ValueError("WINDR/59 is high-speed and cannot wait for a delayed fixture")
        raise ValueError("WINDR/59 has no matching P-code macro-variable fixture")
    if response.delay_cycles != 0 or response.completion not in {0, 3, 4}:
        raise ValueError("WINDR/59 fixture has an invalid high-speed completion")
    if expected_error is not None and response.completion != expected_error:
        raise ValueError(f"WINDR/59 request requires completion {expected_error}")
    if (response.completion == 0 and len(response.data) != 6) or (response.completion and response.data):
        raise ValueError("WINDR/59 success requires six bytes; error response must be empty")
    total = 12 + len(response.data)
    memory._offset(control, total, write=True)
    updated = bytearray(memory.snapshot_bytes(control.area, control.byte, total))
    updated[2:4] = struct.pack("<H", response.completion)
    updated[4:6] = struct.pack("<H", len(response.data))
    if response.data:
        updated[12:] = response.data
    memory.write_bytes(control, bytes(updated))
    return True


def execute_windw22(memory: MemoryStore, control: Address, fixture: CncFixtureSet | None,
                    profile_name: str, instruction_index: int,
                    cycle: int, pending: dict, completed: dict) -> bool:
    """Write one custom-macro common variable through a low-speed fixture."""
    if control.bit is not None:
        raise ValueError("WINDW/22 control data requires a byte address")
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDW/22 requires an explicit window fixture")
    header = memory.snapshot_bytes(control.area, control.byte, 10)
    code, _, length, number, attribute = struct.unpack("<HHHhh", header)
    if code != 22:
        raise ValueError(f"WINDW function {code} has no handler")
    if attribute != 0:
        raise ValueError("WINDW/22 requires data attribute M=0")
    total = 10 + length
    memory._offset(control, total, write=False)
    data = memory.snapshot_bytes(control.area, control.byte, total)
    request = data[:2] + data[4:]
    if length == 6:
        mantissa, decimal_places = struct.unpack("<ih", data[10:16])
    else:
        mantissa, decimal_places = 0, -1
    if length == 6 and decimal_places != -1 and not 0 <= decimal_places <= 8:
        raise ValueError("WINDW/22 decimal-place value must be -1 or 0..8")
    # The manual does not specify a universal writable common-variable range:
    # the range depends on installed macro options, so the fixture owns the
    # completion result for the selected variable.
    route = (number, attribute, mantissa, decimal_places, length)
    macro_option = "custom-macro-variables" in fixture.options
    extended_macro_range = "custom-macro-common-variable-addition" in fixture.options
    valid_macro_number = ((100 <= number <= (199 if extended_macro_range else 149)) or
                          (500 <= number <= (999 if extended_macro_range else 549)))
    if length != 6 and (not macro_option or not valid_macro_number):
        raise ValueError("WINDW/22 invalid-length and option/number completion priority is undocumented")
    if length == 6 and not macro_option and not valid_macro_number:
        raise ValueError("WINDW/22 invalid-number and missing-option completion priority is undocumented")
    expected_error = (2 if length != 6 else
                      6 if not macro_option else 3 if not valid_macro_number else None)
    key = (fixture.revision, route, request)
    if completed.get(instruction_index) == key:
        return True
    current_pending = pending.get(instruction_index)
    if current_pending is not None and (not isinstance(current_pending, CncRequest) or
            (current_pending.fixture_revision, current_pending.route,
             current_pending.request, current_pending.function_code) !=
            (fixture.revision, route, request, 22)):
        pending.pop(instruction_index, None)
        current_pending = None
    response = fixture.lookup(52, 22, request, cycle)
    if response is None:
        future = [item for item in fixture.responses if item.sub_id == 52 and
                  item.function_code == 22 and item.request == request and
                  item.effective_cycle > cycle]
        if not future:
            raise ValueError("WINDW/22 has no matching custom-macro write response fixture")
        due = min(future, key=lambda item: item.effective_cycle)
        if due.delay_cycles <= 0:
            raise ValueError("WINDW/22 is low-speed and requires a delayed response fixture")
        if current_pending is None:
            pending[instruction_index] = CncRequest(52, instruction_index, fixture.revision,
                22, request, route, cycle, due.effective_cycle, fixture.provenance or due.provenance)
        return False
    if current_pending is None or response.delay_cycles <= 0 or response.effective_cycle <= 0:
        raise ValueError("WINDW/22 low-speed response arrived without a pending request")
    if (response.effective_cycle != current_pending.due_cycle or
            response.delay_cycles != current_pending.due_cycle - current_pending.submitted_cycle):
        raise ValueError("WINDW/22 response timing does not match the pending request")
    if response.completion not in {0, 2, 3, 6, 7}:
        raise ValueError("WINDW/22 fixture has an undocumented completion")
    if expected_error is not None and response.completion != expected_error:
        raise ValueError(f"WINDW/22 request requires completion {expected_error}")
    if response.completion == 0 and response.data != data[10:16]:
        raise ValueError("WINDW/22 successful response must echo mantissa and decimal places")
    if response.completion != 0 and response.data:
        raise ValueError("WINDW/22 error response cannot contain output data")
    error_flag = Address("R" if profile_name.upper() in {"A", "B"} else "Z",
                         9000 if profile_name.upper() in {"A", "B"} else 0, 0)
    memory._offset(control, total, write=True)
    memory._offset(error_flag, 1, write=True)
    updated = bytearray(data)
    updated[2:4] = struct.pack("<H", response.completion)
    memory.write_bytes(control, bytes(updated))
    memory.write_bit(error_flag, response.completion != 0)
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True


def execute_windw14(memory: MemoryStore, control: Address, fixture: CncFixtureSet | None,
                    profile_name: str, instruction_index: int,
                    cycle: int, pending: dict, completed: dict) -> bool:
    """Write a tool offset via a fixture-timed low-speed CNC response."""
    if control.bit is not None:
        raise ValueError("WINDW/14 control data requires a byte address")
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDW/14 requires an explicit window fixture")
    if fixture.tool_offset_count is None or fixture.tool_offset_system is None:
        raise ValueError("WINDW/14 requires explicit tool-offset count and CNC system")
    header = memory.snapshot_bytes(control.area, control.byte, 10)
    code, _, length, number, offset_type = struct.unpack("<HHHhh", header)
    if code != 14:
        raise ValueError(f"WINDW function {code} has no handler")
    total = 10 + length
    memory._offset(control, total, write=False)
    data = memory.snapshot_bytes(control.area, control.byte, total)
    allowed_types = {
        "machining-center": {0, 1, 2, 3},
        "lathe": set(range(0, 10)) | set(range(11, 15)),
        "milling-turning": {1009, 1010, 1011, 1012, 1014, 1015, 1017, 1018,
                            1019, 1023, 1024},
    }[fixture.tool_offset_system]
    invalid_length = length != 4
    invalid_number = not 1 <= number <= fixture.tool_offset_count
    invalid_type = offset_type not in allowed_types
    invalid_conditions = sum((invalid_length, invalid_number, invalid_type))
    if invalid_conditions > 1:
        raise ValueError("WINDW/14 combined invalid length/number/type priority is undocumented")
    expected_error = 2 if invalid_length else 3 if invalid_number else 4 if invalid_type else None
    request = data[:2] + data[4:]
    route = (number, offset_type, length, data[10:])
    key = (fixture.revision, route, request)
    if completed.get(instruction_index) == key:
        return True
    current_pending = pending.get(instruction_index)
    if current_pending is not None and (not isinstance(current_pending, CncRequest) or
            (current_pending.fixture_revision, current_pending.route,
             current_pending.request, current_pending.function_code) !=
            (fixture.revision, route, request, 14)):
        pending.pop(instruction_index, None)
        current_pending = None
    response = fixture.lookup(52, 14, request, cycle)
    if response is None:
        future = [item for item in fixture.responses if item.sub_id == 52 and
                  item.function_code == 14 and item.request == request and
                  item.effective_cycle > cycle]
        if not future:
            raise ValueError("WINDW/14 has no matching tool-offset write fixture")
        due = min(future, key=lambda item: item.effective_cycle)
        if due.delay_cycles <= 0:
            raise ValueError("WINDW/14 is low-speed and requires a delayed response fixture")
        if current_pending is None:
            pending[instruction_index] = CncRequest(52, instruction_index, fixture.revision,
                14, request, route, cycle, due.effective_cycle, fixture.provenance or due.provenance)
        return False
    if current_pending is None or response.delay_cycles <= 0 or response.effective_cycle <= 0:
        raise ValueError("WINDW/14 low-speed response arrived without a pending request")
    if (response.effective_cycle != current_pending.due_cycle or
            response.delay_cycles != current_pending.due_cycle - current_pending.submitted_cycle):
        raise ValueError("WINDW/14 response timing does not match the pending request")
    if response.completion not in {0, 2, 3, 4, 5, 6, 116}:
        raise ValueError("WINDW/14 fixture has an undocumented completion")
    if expected_error is not None and response.completion != expected_error:
        raise ValueError(f"WINDW/14 request requires completion {expected_error}")
    if response.completion == 0 and response.data != data[10:]:
        raise ValueError("WINDW/14 successful response must echo the signed tool-offset value")
    if response.completion != 0 and response.data:
        raise ValueError("WINDW/14 error response cannot contain output data")
    error_flag = Address("R" if profile_name.upper() in {"A", "B"} else "Z",
                         9000 if profile_name.upper() in {"A", "B"} else 0, 0)
    memory._offset(control, total, write=True)
    memory._offset(error_flag, 1, write=True)
    updated = bytearray(data)
    updated[2:4] = struct.pack("<H", response.completion)
    memory.write_bytes(control, bytes(updated))
    memory.write_bit(error_flag, response.completion != 0)
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True


def execute_windw323(memory: MemoryStore, control: Address, fixture: CncFixtureSet | None,
                     profile_name: str, instruction_index: int,
                     cycle: int, pending: dict, completed: dict) -> bool:
    """Write real-type parameter values as low-speed per-axis decimal/value pairs."""
    if control.bit is not None:
        raise ValueError("WINDW/323 control data requires a byte address")
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDW/323 requires an explicit window fixture")
    header = memory.snapshot_bytes(control.area, control.byte, 12)
    code, _, length, number, axis = struct.unpack("<HHHih", header)
    if code != 323:
        raise ValueError(f"WINDW function {code} has no handler")
    total = 12 + length
    memory._offset(control, total, write=False)
    data = memory.snapshot_bytes(control.area, control.byte, total)
    if fixture.axis_coordinates is not None:
        axis_count = len(fixture.axis_coordinates)
    elif fixture.path_axis_coordinates is not None:
        axis_count = len(fixture.path_axis_coordinates[0])
    else:
        axis_count = 0
    if axis == 0:
        selected_axes = 1
        invalid_axis = False
    else:
        selected_axes = axis_count if axis == -1 else 1
        invalid_axis = axis_count == 0 or (axis != -1 and not 1 <= axis <= axis_count)
    invalid_length = length != 6 * selected_axes
    if invalid_axis and invalid_length:
        raise ValueError("WINDW/323 invalid-axis and invalid-length completion priority is undocumented")
    expected_error = 4 if invalid_axis else 2 if invalid_length else None
    request = data[:2] + data[4:]
    payload = data[12:]
    route = (number, axis, length, payload)
    key = (fixture.revision, route, request)
    if completed.get(instruction_index) == key:
        return True
    current_pending = pending.get(instruction_index)
    if current_pending is not None and (not isinstance(current_pending, CncRequest) or
            (current_pending.fixture_revision, current_pending.route,
             current_pending.request, current_pending.function_code) !=
            (fixture.revision, route, request, 323)):
        pending.pop(instruction_index, None)
        current_pending = None
    response = fixture.lookup(52, 323, request, cycle)
    if response is None:
        future = [item for item in fixture.responses if item.sub_id == 52 and
                  item.function_code == 323 and item.request == request and
                  item.effective_cycle > cycle]
        if not future:
            raise ValueError("WINDW/323 has no matching real-parameter write fixture")
        due = min(future, key=lambda item: item.effective_cycle)
        if due.delay_cycles <= 0:
            raise ValueError("WINDW/323 is low-speed and requires a delayed response fixture")
        if current_pending is None:
            pending[instruction_index] = CncRequest(52, instruction_index, fixture.revision,
                323, request, route, cycle, due.effective_cycle, fixture.provenance or due.provenance)
        return False
    if current_pending is None or response.delay_cycles <= 0 or response.effective_cycle <= 0:
        raise ValueError("WINDW/323 low-speed response arrived without a pending request")
    if (response.effective_cycle != current_pending.due_cycle or
            response.delay_cycles != current_pending.due_cycle - current_pending.submitted_cycle):
        raise ValueError("WINDW/323 response timing does not match the pending request")
    if response.completion not in {0, 2, 3, 4, 5, 6, 113}:
        raise ValueError("WINDW/323 fixture has an undocumented completion")
    if expected_error is not None and response.completion != expected_error:
        raise ValueError(f"WINDW/323 request requires completion {expected_error}")
    if response.completion == 0 and response.data != payload:
        raise ValueError("WINDW/323 successful response must echo all decimal/value pairs")
    if response.completion != 0 and response.data:
        raise ValueError("WINDW/323 error response cannot contain output data")
    error_flag = Address("R" if profile_name.upper() in {"A", "B"} else "Z",
                         9000 if profile_name.upper() in {"A", "B"} else 0, 0)
    memory._offset(control, total, write=True)
    memory._offset(error_flag, 1, write=True)
    updated = bytearray(data)
    updated[2:4] = struct.pack("<H", response.completion)
    memory.write_bytes(control, bytes(updated))
    memory.write_bit(error_flag, response.completion != 0)
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True


def execute_windw414(memory: MemoryStore, control: Address, fixture: CncFixtureSet | None,
                     profile_name: str, instruction_index: int, act: bool,
                     cycle: int, pending: dict, completed: dict) -> bool:
    """Write 3D error-compensation data through a low-speed fixture."""
    if not act:
        pending.pop(instruction_index, None)
        completed.pop(instruction_index, None)
        return False
    if control.bit is not None:
        raise ValueError("WINDW/414 control data requires a byte address")
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDW/414 requires an explicit window fixture")
    if fixture.compensation_point_count is None:
        raise ValueError("WINDW/414 requires the configured compensation-point count")
    header = memory.snapshot_bytes(control.area, control.byte, 10)
    code, _, length, point, compensation_axis = struct.unpack("<HHHhh", header)
    if code != 414:
        raise ValueError(f"WINDW function {code} has no handler")
    memory._offset(control, 10 + length, write=False)
    data = memory.snapshot_bytes(control.area, control.byte, 10 + length)
    expected_size = 6 if compensation_axis == -1 else 2
    route = (point, compensation_axis)
    request = data[:2] + data[4:]
    values = struct.unpack('<' + 'h' * (length // 2), data[10:]) if length % 2 == 0 else ()
    valid_point = 1 <= point <= fixture.compensation_point_count
    valid_axis = compensation_axis == -1 or 1 <= compensation_axis <= 3
    option_enabled = "three-dimensional-error-compensation" in fixture.options
    valid_length = length == expected_size
    valid_data = (not valid_length) or (
        len(values) == length // 2 and all(-128 <= value <= 127 for value in values))
    expected_error = (2 if not valid_length else 3 if not valid_point else
                      4 if not valid_axis else 5 if not valid_data else
                      6 if not option_enabled else None)
    if sum((not valid_length, not valid_point, not valid_axis,
            not valid_data, not option_enabled)) > 1:
        raise ValueError("WINDW/414 multiple invalid conditions have undocumented completion priority")
    key = (fixture.revision, route, request)
    if completed.get(instruction_index) == key:
        return True
    current_pending = pending.get(instruction_index)
    if current_pending is not None and (not isinstance(current_pending, CncRequest) or
            (current_pending.fixture_revision, current_pending.route,
             current_pending.request, current_pending.function_code) !=
            (fixture.revision, route, request, 414)):
        pending.pop(instruction_index, None)
        current_pending = None
    response = fixture.lookup(52, 414, request, cycle)
    if response is None:
        future = [item for item in fixture.responses if item.sub_id == 52 and
                  item.function_code == 414 and item.request == request and item.effective_cycle > cycle]
        if not future:
            raise ValueError("WINDW/414 has no matching compensation-write response fixture")
        due = min(future, key=lambda item: item.effective_cycle)
        if due.delay_cycles <= 0:
            raise ValueError("WINDW/414 is low-speed and requires a delayed response fixture")
        if current_pending is None:
            pending[instruction_index] = CncRequest(52, instruction_index, fixture.revision,
                414, request, route, cycle, due.effective_cycle, fixture.provenance or due.provenance)
        return False
    if current_pending is None or response.delay_cycles <= 0 or response.effective_cycle <= 0:
        raise ValueError("WINDW/414 low-speed response arrived without a pending request")
    if (response.effective_cycle != current_pending.due_cycle or
            response.delay_cycles != current_pending.due_cycle - current_pending.submitted_cycle):
        raise ValueError("WINDW/414 response timing does not match the pending request")
    if response.completion not in {0, 1, 2, 3, 4, 5, 6}:
        raise ValueError("WINDW/414 fixture has an undocumented completion")
    if expected_error is not None and response.completion != expected_error:
        raise ValueError(f"WINDW/414 request requires completion {expected_error}")
    if response.completion == 0 and response.data != data[10:]:
        raise ValueError("WINDW/414 successful response must echo the written compensation data")
    if response.completion != 0 and response.data:
        raise ValueError("WINDW/414 error response cannot contain output compensation data")
    error_flag = Address("R" if profile_name.upper() in {"A", "B"} else "Z",
                         9000 if profile_name.upper() in {"A", "B"} else 0, 0)
    memory._offset(control, 10 + length, write=True)
    memory._offset(error_flag, 1, write=True)
    updated = bytearray(data)
    updated[2:4] = struct.pack("<H", response.completion)
    memory.write_bytes(control, bytes(updated))
    memory.write_bit(error_flag, response.completion != 0)
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True


def execute_windr33(memory: MemoryStore, control: Address, fixture: CncFixtureSet | None,
                    number: int, axis: int, cycle: int, instruction_index: int,
                    pending: dict, completed: dict) -> bool:
    """Read diagnosis data through a low-speed response (Â§5.4.20)."""
    if control.bit is not None:
        raise ValueError("WINDR/33 control data requires a byte address")
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDR/33 requires an explicit window fixture")
    if fixture.diagnosis_widths is None:
        raise ValueError("WINDR/33 requires diagnosis-number width metadata from the CNC fixture")
    axis_count = (len(fixture.axis_coordinates) if fixture.axis_coordinates is not None else
                  len(fixture.path_axis_coordinates[0]) if fixture.path_axis_coordinates else None)
    valid_axis = axis == 0 or (axis_count is not None and
                               (axis == -1 or 1 <= axis <= axis_count))
    widths = dict(fixture.diagnosis_widths)
    valid_number = number in widths
    if not valid_number and not valid_axis:
        raise ValueError("WINDR/33 diagnosis-number and axis errors have no documented priority")
    expected_error = 3 if not valid_number else 4 if not valid_axis else None
    selected_axes = (axis_count if axis == -1 else 1)
    if axis == -1 and selected_axes is None:
        raise ValueError("WINDR/33 M=-1 requires the configured controlled-axis count")
    request = struct.pack("<hh", number, axis)
    key = (fixture.revision, number, axis, request)
    if completed.get(instruction_index) == key:
        return True
    current_pending = pending.get(instruction_index)
    expected_pending = (fixture.revision, (number, axis), request, 33)
    if current_pending is not None and (not isinstance(current_pending, CncRequest) or
            (current_pending.fixture_revision, current_pending.route,
             current_pending.request, current_pending.function_code) != expected_pending):
        pending.pop(instruction_index, None)
        current_pending = None
    response = fixture.lookup(51, 33, request, cycle)
    if response is None:
        future = [item for item in fixture.responses if item.sub_id == 51 and
                  item.function_code == 33 and item.request == request and
                  item.effective_cycle > cycle]
        if not future:
            raise ValueError(f"WINDR/33 has no response fixture for diagnosis {number}, axis {axis}")
        due = min(future, key=lambda item: item.effective_cycle)
        if due.delay_cycles <= 0:
            raise ValueError("WINDR/33 is low-speed and requires a delayed response fixture")
        if current_pending is None:
            pending[instruction_index] = CncRequest(
                51, instruction_index, fixture.revision, 33, request, (number, axis),
                cycle, due.effective_cycle, fixture.provenance or due.provenance)
        return False
    if current_pending is None or response.delay_cycles <= 0 or response.effective_cycle <= 0:
        raise ValueError("WINDR/33 low-speed response arrived without a pending request")
    if (response.effective_cycle != current_pending.due_cycle or
            response.delay_cycles != current_pending.due_cycle - current_pending.submitted_cycle):
        raise ValueError("WINDR/33 response timing does not match the pending request")
    if response.completion not in {0, 3, 4}:
        raise ValueError("WINDR/33 fixture has an undocumented completion")
    if expected_error is not None and response.completion != expected_error:
        raise ValueError(f"WINDR/33 request requires manual completion {expected_error}")
    if response.completion == 0:
        width = widths[number]
        expected_size = width * selected_axes
        if len(response.data) != expected_size:
            raise ValueError("WINDR/33 response width does not match diagnosis type and axis selection")
    elif response.data:
        raise ValueError("WINDR/33 error response cannot contain diagnosis data")
    length = 10 + len(response.data)
    memory._offset(control, length, write=True)
    updated = bytearray(memory.snapshot_bytes(control.area, control.byte, length))
    updated[2:4] = struct.pack("<H", response.completion)
    updated[4:6] = struct.pack("<H", len(response.data))
    if response.data:
        updated[10:] = response.data
    memory.write_bytes(control, bytes(updated))
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True


def execute_windr156(memory: MemoryStore, control: Address, fixture: CncFixtureSet | None,
                     number: int, axis: int, cycle: int) -> bool:
    """Read the documented high-speed spindle-position diagnosis (Â§5.4.21)."""
    if control.bit is not None:
        raise ValueError("WINDR/156 control data requires a byte address")
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDR/156 requires an explicit window fixture")
    axis_count = (len(fixture.axis_coordinates) if fixture.axis_coordinates is not None else
                  len(fixture.path_axis_coordinates[0]) if fixture.path_axis_coordinates else None)
    valid_axis = (axis == 0 or (axis_count is not None and
                                (axis == -1 or 1 <= axis <= axis_count)))
    valid_number = number == 445
    if not valid_number and not valid_axis:
        raise ValueError("WINDR/156 diagnosis-number and axis errors have no documented priority")
    expected_error = 3 if not valid_number else 4 if not valid_axis else None
    request = struct.pack("<hh", number, axis)
    if expected_error is not None:
        response = CncResponse(51, 156, request, b"", expected_error, 0,
                               "manual 5.4.21 invalid diagnosis/axis result")
    else:
        if axis == -1 and axis_count is None:
            raise ValueError("WINDR/156 M=-1 requires the configured controlled-axis count")
        response = fixture.lookup(51, 156, request, cycle)
        if response is None:
            future = any(item.sub_id == 51 and item.function_code == 156 and
                         item.request == request and item.effective_cycle > cycle
                         for item in fixture.responses)
            if future:
                raise ValueError("WINDR/156 is high-speed and cannot wait for a delayed fixture")
            raise ValueError("WINDR/156 has no matching spindle-position fixture")
    if response.delay_cycles != 0 or response.completion not in {0, 3, 4}:
        raise ValueError("WINDR/156 fixture has an invalid high-speed completion")
    if expected_error is not None and response.completion != expected_error:
        raise ValueError(f"WINDR/156 request requires manual completion {expected_error}")
    if response.completion == 0:
        selected = axis_count if axis == -1 else 1
        expected_size = 4 * selected
        if len(response.data) != expected_size:
            raise ValueError("WINDR/156 response width must be four bytes per selected spindle")
    elif response.data:
        raise ValueError("WINDR/156 error response cannot contain diagnosis data")
    length = 10 + len(response.data)
    memory._offset(control, length, write=True)
    updated = bytearray(memory.snapshot_bytes(control.area, control.byte, length))
    updated[2:4] = struct.pack("<H", response.completion)
    updated[4:6] = struct.pack("<H", len(response.data))
    if response.data:
        updated[10:] = response.data
    memory.write_bytes(control, bytes(updated))
    return True


def execute_windr32(memory: MemoryStore, control: Address, fixture: CncFixtureSet | None,
                    number: int, block: int, cycle: int) -> bool:
    """Read G-function modal information (Â§5.4.19)."""
    if control.bit is not None:
        raise ValueError("WINDR/32 control data requires a byte address")
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDR/32 requires an explicit window fixture")
    valid_number = number == -1 or 0 <= number <= 33
    valid_block = block in {0, 1}
    if not valid_number and not valid_block:
        raise ValueError("WINDR/32 invalid data-number and block errors have no documented priority")
    expected_error = 3 if not valid_number else 4 if not valid_block else None
    request = struct.pack("<hh", number, block)
    if expected_error is not None:
        response = CncResponse(51, 32, request, b"", expected_error, 0,
                               "manual 5.4.19 invalid modal request")
    else:
        response = fixture.lookup(51, 32, request, cycle)
        if response is None:
            future = any(item.sub_id == 51 and item.function_code == 32 and
                         item.request == request and item.effective_cycle > cycle
                         for item in fixture.responses)
            if future:
                raise ValueError("WINDR/32 is high-speed and cannot wait for a delayed fixture")
            raise ValueError("WINDR/32 has no matching modal-information fixture")
    if response.delay_cycles != 0 or response.completion not in {0, 3, 4}:
        raise ValueError("WINDR/32 fixture has an invalid high-speed completion")
    if expected_error is not None and response.completion != expected_error:
        raise ValueError(f"WINDR/32 request requires manual completion {expected_error}")
    if response.completion == 0:
        if number == -1:
            if not 2 <= len(response.data) <= 64 or len(response.data) % 2:
                raise ValueError("WINDR/32 collective response must contain 1..32 two-byte modal groups")
        elif len(response.data) != 2:
            raise ValueError("WINDR/32 individual modal response must contain exactly two bytes")
    elif response.data:
        raise ValueError("WINDR/32 error response cannot contain modal data")
    length = 10 + len(response.data)
    memory._offset(control, length, write=True)
    updated = bytearray(memory.snapshot_bytes(control.area, control.byte, length))
    updated[2:4] = struct.pack("<H", response.completion)
    updated[4:6] = struct.pack("<H", len(response.data))
    if response.data:
        updated[10:] = response.data
    memory.write_bytes(control, bytes(updated))
    return True


def _execute_tool_geometry(memory: MemoryStore, control: Address, fixture: CncFixtureSet | None,
                           cycle: int, instruction_index: int, pending: dict,
                           completed: dict, *, write: bool, profile_name: str | None = None) -> bool:
    code, sub_id = (430, 52) if write else (429, 51)
    if fixture is None or "window" not in fixture.options:
        raise ValueError(f"CNC tool geometry/{code} requires an explicit window fixture")
    memory._offset(control, 19, write=False)
    original = memory.snapshot_bytes(control.area, control.byte, 19)
    actual, _, length, number, attribute, number2 = struct.unpack("<HHHhhh", original[:12])
    detail = struct.unpack_from("<H", original, 12)[0]
    if actual != code or attribute != 0 or number2 != 0 or detail != 0:
        raise ValueError(f"CNC tool geometry/{code} requires M=N2=detailed completion=0")
    if write and length != 5:
        raise ValueError("WINDW/430 requires L=5")
    if not write and length != 0:
        raise ValueError("WINDR/429 does not use input data length")
    payload = original[14:19]
    invalid_detail = None
    if write:
        values = struct.unpack("<5b", payload)
        invalid_detail = next((i + 1 for i, value in enumerate(values[:4]) if not 0 <= value <= 4), None)
        if invalid_detail is None and values[4] not in {0, 1}:
            invalid_detail = 5
    expected = (3, 0) if not 1 <= number <= 20 else None
    if not {"tool-pair", "oversize-tools"}.issubset(fixture.options):
        expected = (6, 0)
    elif invalid_detail is not None:
        expected = (5, invalid_detail)
    request = original[:2] + original[4:12] + (payload if write else b"")
    route = (number, payload if write else b"")
    key = (fixture.revision, route, request)
    if completed.get(instruction_index) == key:
        return True
    current = pending.get(instruction_index)
    if current is not None and (not isinstance(current, CncRequest) or
            (current.fixture_revision, current.route, current.request, current.function_code) !=
            (fixture.revision, route, request, code)):
        pending.pop(instruction_index, None)
        current = None
    response = fixture.lookup(sub_id, code, request, cycle)
    if response is None:
        future = [item for item in fixture.responses if item.sub_id == sub_id and
                  item.function_code == code and item.request == request and item.effective_cycle > cycle]
        if not future:
            raise ValueError(f"CNC tool geometry/{code} has no matching fixture")
        due = min(future, key=lambda item: item.effective_cycle)
        if due.delay_cycles <= 0:
            raise ValueError(f"CNC tool geometry/{code} is low-speed and requires delayed response")
        if current is None:
            pending[instruction_index] = CncRequest(sub_id, instruction_index, fixture.revision,
                code, request, route, cycle, due.effective_cycle, fixture.provenance or due.provenance)
        return False
    if current is None or response.delay_cycles <= 0 or response.effective_cycle != current.due_cycle or \
            response.delay_cycles != current.due_cycle - current.submitted_cycle:
        raise ValueError(f"CNC tool geometry/{code} response timing does not match pending request")
    allowed = {0, 1, 3, 6, 5, 7} if write else {0, 1, 3, 6}
    if response.completion not in allowed:
        raise ValueError(f"CNC tool geometry/{code} fixture has undocumented completion")
    if expected is not None and response.completion != expected[0]:
        raise ValueError(f"CNC tool geometry/{code} request requires completion {expected[0]}")
    if response.completion == 5:
        if not write or response.detailed_completion not in {1, 2, 3, 4, 5} or response.data:
            raise ValueError("WINDW/430 completion 5 requires a documented detailed code and no data")
        if expected is not None and response.detailed_completion != expected[1]:
            raise ValueError(f"WINDW/430 request requires detailed completion {expected[1]}")
    elif response.detailed_completion != 0:
        raise ValueError(f"CNC tool geometry/{code} detailed completion must be zero")
    if response.completion == 0:
        if len(response.data) != 5:
            raise ValueError(f"CNC tool geometry/{code} success must return five geometry bytes")
        if write and response.data != payload:
            raise ValueError("WINDW/430 success response must echo geometry data")
        if not write:
            values = struct.unpack("<5b", response.data)
            if any(not 0 <= value <= 4 for value in values[:4]) or values[4] not in {0, 1}:
                raise ValueError("WINDR/429 fixture has invalid occupation counts or geometry")
    elif response.data:
        raise ValueError(f"CNC tool geometry/{code} error response cannot contain data")
    if write:
        error_flag = Address("R" if profile_name.upper() in {"A", "B"} else "Z",
                             9000 if profile_name.upper() in {"A", "B"} else 0, 0)
        memory._offset(control, 19, write=True)
        memory._offset(error_flag, 1, write=True)
    else:
        error_flag = None
        memory._offset(control, 19, write=True)
    updated = bytearray(original)
    updated[2:4] = struct.pack("<H", response.completion)
    updated[4:6] = struct.pack("<H", 5)
    updated[12:14] = struct.pack("<H", response.detailed_completion)
    if response.data:
        updated[14:19] = response.data
    memory.write_bytes(control, bytes(updated))
    if error_flag is not None:
        memory.write_bit(error_flag, response.completion != 0)
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True


def execute_windr_tool_geometry(memory: MemoryStore, control: Address,
                                fixture: CncFixtureSet | None, cycle: int,
                                instruction_index: int, pending: dict,
                                completed: dict) -> bool:
    return _execute_tool_geometry(memory, control, fixture, cycle, instruction_index,
                                  pending, completed, write=False)


def execute_windw_tool_geometry(memory: MemoryStore, control: Address,
                                fixture: CncFixtureSet | None, profile_name: str,
                                instruction_index: int, cycle: int, pending: dict,
                                completed: dict) -> bool:
    return _execute_tool_geometry(memory, control, fixture, cycle, instruction_index,
                                  pending, completed, write=True, profile_name=profile_name)


def execute_windw_move_tool_data(memory: MemoryStore, control: Address,
                                 fixture: CncFixtureSet | None, profile_name: str,
                                 instruction_index: int, cycle: int, pending: dict,
                                 completed: dict) -> bool:
    """Move tool-management data between magazine/pot selectors (Â§5.7.23, pp. 827-829)."""
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDW/432 requires an explicit window fixture")
    memory._offset(control, 22, write=False)
    original = memory.snapshot_bytes(control.area, control.byte, 22)
    code, _, length, number, attribute, number2 = struct.unpack("<HHHhhh", original[:12])
    detail_in = struct.unpack_from("<H", original, 12)[0]
    source_mag, source_pot, target_mag, target_pot = struct.unpack_from("<hhhh", original, 14)
    if (code, length, number, attribute, number2, detail_in) != (432, 8, 0, 0, 0, 0):
        raise ValueError("WINDW/432 requires L=8, N=M=N2=0 and detailed completion input=0")
    invalid = []
    if source_mag < 0: invalid.append(1)
    if source_pot < 0: invalid.append(2)
    if target_mag < 0: invalid.append(4)
    if target_pot < 0: invalid.append(5)
    if len(invalid) > 1:
        raise ValueError("WINDW/432 combined invalid selectors have undocumented completion priority")
    expected = (5, invalid[0]) if invalid else None
    if "tool-pair" not in fixture.options:
        expected = (6, 0)
    request = original[:2] + original[4:12] + original[14:22]
    route = (source_mag, source_pot, target_mag, target_pot)
    key = (fixture.revision, route, request)
    if completed.get(instruction_index) == key:
        return True
    current = pending.get(instruction_index)
    if current is not None and (not isinstance(current, CncRequest) or
            (current.fixture_revision, current.route, current.request, current.function_code) !=
            (fixture.revision, route, request, code)):
        pending.pop(instruction_index, None)
        current = None
    response = fixture.lookup(52, 432, request, cycle)
    if response is None:
        future = [item for item in fixture.responses if item.sub_id == 52 and
                  item.function_code == 432 and item.request == request and item.effective_cycle > cycle]
        if not future:
            raise ValueError("WINDW/432 has no matching tool-data move fixture")
        due = min(future, key=lambda item: item.effective_cycle)
        if due.delay_cycles <= 0:
            raise ValueError("WINDW/432 is low-speed and requires a delayed response fixture")
        if current is None:
            pending[instruction_index] = CncRequest(52, instruction_index, fixture.revision,
                432, request, route, cycle, due.effective_cycle, fixture.provenance or due.provenance)
        return False
    if current is None or response.delay_cycles <= 0 or response.effective_cycle != current.due_cycle or \
            response.delay_cycles != current.due_cycle - current.submitted_cycle:
        raise ValueError("WINDW/432 response timing does not match a pending request")
    if response.completion not in {0, 1, 5, 6, 7, 13}:
        raise ValueError("WINDW/432 fixture has an undocumented completion code")
    if expected is not None and response.completion != expected[0]:
        raise ValueError(f"WINDW/432 request requires completion {expected[0]}")
    if response.completion == 5:
        if response.detailed_completion not in {1, 2, 3, 4, 5, 6} or response.data:
            raise ValueError("WINDW/432 completion 5 requires detailed code 1..6 and no data")
        if expected is not None and response.detailed_completion != expected[1]:
            raise ValueError(f"WINDW/432 request requires detailed completion {expected[1]}")
    elif response.detailed_completion != 0:
        raise ValueError("WINDW/432 detailed completion must be zero unless completion is 5")
    if response.completion == 0 and response.data != original[14:22]:
        raise ValueError("WINDW/432 success response must echo the source/destination selectors")
    if response.completion and response.data:
        raise ValueError("WINDW/432 error response cannot contain data")
    error_flag = Address("R" if profile_name.upper() in {"A", "B"} else "Z",
                         9000 if profile_name.upper() in {"A", "B"} else 0, 0)
    memory._offset(control, 22, write=True)
    memory._offset(error_flag, 1, write=True)
    updated = bytearray(original)
    updated[2:4] = struct.pack("<H", response.completion)
    updated[12:14] = struct.pack("<H", response.detailed_completion)
    if response.data:
        updated[14:22] = response.data
    memory.write_bytes(control, bytes(updated))
    memory.write_bit(error_flag, response.completion != 0)
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True


def execute_windw_tool_data_typed(memory: MemoryStore, control: Address,
                                  fixture: CncFixtureSet | None, profile_name: str,
                                  instruction_index: int, cycle: int, pending: dict,
                                  completed: dict) -> bool:
    """Write one typed tool-management data item (Â§5.7.7, pp. 782-786)."""
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDW/335 requires an explicit window fixture")
    memory._offset(control, 14, write=False)
    header = memory.snapshot_bytes(control.area, control.byte, 14)
    code, _, length, magazine, data_type, selector = struct.unpack("<HHHhhh", header[:12])
    detail_in = struct.unpack_from("<H", header, 12)[0]
    widths = {1:4, 2:4, 3:4, 4:4, 5:1, 6:1, 7:2, 8:2, 9:2, 10:4, 11:4,
              12:2, 13:2, 14:2, 15:2, 16:2, 17:2, 18:2, 19:1, 100:0, 101:0}
    widths.update({n:4 for n in range(31,71)})
    type_invalid = data_type not in widths
    if type_invalid and length not in {0,1,2,4}:
        raise ValueError("WINDW/335 invalid data type still requires a documented L value 0, 1, 2, or 4")
    expected_length = length if type_invalid else widths[data_type]
    if code != 335 or detail_in != 0:
        raise ValueError("WINDW/335 requires input detailed completion=0")
    if length != expected_length:
        raise ValueError(f"WINDW/335 type {data_type} requires L={expected_length}")
    total = 14 + length
    memory._offset(control, total, write=False)
    original = memory.snapshot_bytes(control.area, control.byte, total)
    payload = original[14:]
    expected = None
    invalid = []
    if magazine < 0: invalid.append((3, 21))
    if selector < 0: invalid.append((3, 23 if magazine == 0 else 22))
    if len(invalid) > 1:
        raise ValueError("WINDW/335 combined invalid selectors have undocumented completion priority")
    if invalid:
        expected = invalid[0]
    if type_invalid:
        if expected is not None:
            raise ValueError("WINDW/335 combines invalid data type with another invalid field")
        expected = (4, 0)
    elif data_type >= 100:
        if "tool-storage-position-reservation" not in fixture.options: expected = (6, 0)
    elif data_type in {14}: 
        if "oversize-tools" not in fixture.options: expected = (6, 0)
    elif data_type in {15,16}:
        if "multi-edge-tools-support" not in fixture.options: expected = (6, 0)
    elif data_type == 19:
        if "multi-edge-tools" not in fixture.options: expected = (6, 0)
    elif data_type in {17,18}:
        if "tool-storage-position-reservation" not in fixture.options: expected = (6, 0)
    elif 35 <= data_type <= 50:
        if not ({"custom-data-extension-5-20", "custom-data-extension-5-40"} & set(fixture.options)):
            expected = (6, 0)
    elif 51 <= data_type <= 70:
        if "custom-data-extension-5-40" not in fixture.options: expected = (6, 0)
    elif "tool-life-management" not in fixture.options:
        expected = (6, 0)
    if data_type == 5 and payload and payload[0] not in {0,1}:
        expected = (5, 5)
    if data_type == 19 and payload and payload[0] not in {0,1,2,3,4,5}:
        expected = (5, 19)
    request = original[:2] + original[4:12] + payload
    route = (magazine, data_type, selector, payload)
    key = (fixture.revision, route, request)
    if completed.get(instruction_index) == key:
        return True
    current = pending.get(instruction_index)
    if current is not None and (not isinstance(current, CncRequest) or
            (current.fixture_revision, current.route, current.request, current.function_code) !=
            (fixture.revision, route, request, code)):
        pending.pop(instruction_index, None)
        current = None
    response = fixture.lookup(52, 335, request, cycle)
    if response is None:
        future = [item for item in fixture.responses if item.sub_id == 52 and
                  item.function_code == 335 and item.request == request and item.effective_cycle > cycle]
        if not future:
            raise ValueError("WINDW/335 has no matching typed tool-data fixture")
        due = min(future, key=lambda item: item.effective_cycle)
        if due.delay_cycles <= 0:
            raise ValueError("WINDW/335 is low-speed and requires a delayed response fixture")
        if current is None:
            pending[instruction_index] = CncRequest(52, instruction_index, fixture.revision,
                335, request, route, cycle, due.effective_cycle, fixture.provenance or due.provenance)
        return False
    if current is None or response.delay_cycles <= 0 or response.effective_cycle != current.due_cycle or \
            response.delay_cycles != current.due_cycle - current.submitted_cycle:
        raise ValueError("WINDW/335 response timing does not match a pending request")
    if response.completion not in {0,2,3,4,5,6,7,9}:
        raise ValueError("WINDW/335 fixture has undocumented completion")
    if expected is not None and response.completion != expected[0]:
        raise ValueError(f"WINDW/335 request requires completion {expected[0]}")
    if response.completion in {3,5}:
        allowed = {3:{21,22,23}, 5:set(range(1,20)) | {27,29,94,104} | set(range(31,71))}[response.completion]
        if response.detailed_completion not in allowed or response.data:
            raise ValueError("WINDW/335 error requires a documented detailed completion and no data")
        if expected is not None and response.detailed_completion != expected[1]:
            raise ValueError(f"WINDW/335 request requires detailed completion {expected[1]}")
    elif response.detailed_completion != 0:
        raise ValueError("WINDW/335 detailed completion must be zero for this result")
    if response.completion == 0 and response.data != payload:
        raise ValueError("WINDW/335 success response must echo the typed data")
    if response.completion and response.data:
        raise ValueError("WINDW/335 error response cannot contain data")
    error_flag = Address("R" if profile_name.upper() in {"A", "B"} else "Z",
                         9000 if profile_name.upper() in {"A", "B"} else 0, 0)
    memory._offset(control, total, write=True)
    memory._offset(error_flag, 1, write=True)
    updated = bytearray(original)
    updated[2:4] = struct.pack("<H", response.completion)
    updated[12:14] = struct.pack("<H", response.detailed_completion)
    memory.write_bytes(control, bytes(updated))
    memory.write_bit(error_flag, response.completion != 0)
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True


def execute_windw_register_tool_group(memory: MemoryStore, control: Address,
                                      fixture: CncFixtureSet | None, profile_name: str,
                                      instruction_index: int, cycle: int, pending: dict,
                                      completed: dict) -> bool:
    """Register tool number/life/counter type for a tool group (Â§5.6.14, pp. 726-727)."""
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDW/163 requires an explicit window fixture")
    memory._offset(control, 18, write=False)
    original = memory.snapshot_bytes(control.area, control.byte, 18)
    code, _, length, number, tool_number, group_number, counter_type = struct.unpack("<HHHhHHH", original[:14])
    life_value = struct.unpack_from("<I", original, 14)[0]
    if code != 163 or length != 8 or number != 0:
        raise ValueError("WINDW/163 requires L=8 and N=0")
    extended = "tool-life-management-b" in fixture.options
    max_tool_number = 99_999_999 if extended else 999_999
    max_life = ((600_000 if "tool-life-decimal-unit" in fixture.options else 100_000) if extended else
                (43_000 if "tool-life-decimal-unit" in fixture.options else 4_300)) if counter_type == 2 else (
                99_999_999 if extended else 65_535)
    invalids = []
    if not 1 <= group_number <= 1024: invalids.append((3, 0))
    if not 1 <= tool_number <= max_tool_number: invalids.append((4, 0))
    if counter_type not in {1, 2}: invalids.append((5, 0))
    if not 1 <= life_value <= max_life: invalids.append((5, 0))
    if len(invalids) > 1:
        raise ValueError("WINDW/163 combined invalid fields have undocumented completion priority")
    expected = invalids[0] if invalids else None
    if "tool-life-management" not in fixture.options:
        expected = (6, 0)
    request = original[:2] + original[4:]
    route = (group_number, tool_number, counter_type, life_value)
    key = (fixture.revision, route, request)
    if completed.get(instruction_index) == key:
        return True
    current = pending.get(instruction_index)
    if current is not None and (not isinstance(current, CncRequest) or
            (current.fixture_revision, current.route, current.request, current.function_code) !=
            (fixture.revision, route, request, code)):
        pending.pop(instruction_index, None)
        current = None
    response = fixture.lookup(52, 163, request, cycle)
    if response is None:
        future = [item for item in fixture.responses if item.sub_id == 52 and
                  item.function_code == 163 and item.request == request and item.effective_cycle > cycle]
        if not future:
            raise ValueError("WINDW/163 has no matching tool-group registration fixture")
        due = min(future, key=lambda item: item.effective_cycle)
        if due.delay_cycles <= 0:
            raise ValueError("WINDW/163 is low-speed and requires a delayed response fixture")
        if current is None:
            pending[instruction_index] = CncRequest(52, instruction_index, fixture.revision,
                163, request, route, cycle, due.effective_cycle, fixture.provenance or due.provenance)
        return False
    if current is None or response.delay_cycles <= 0 or response.effective_cycle != current.due_cycle or \
            response.delay_cycles != current.due_cycle - current.submitted_cycle:
        raise ValueError("WINDW/163 response timing does not match a pending request")
    if response.completion not in {0,3,4,5,6}:
        raise ValueError("WINDW/163 fixture has undocumented completion")
    if expected is not None and response.completion != expected[0]:
        raise ValueError(f"WINDW/163 request requires completion {expected[0]}")
    if response.completion == 0 and response.data != original[10:18]:
        raise ValueError("WINDW/163 response must echo group/type/life input fields")
    if response.detailed_completion != 0:
        raise ValueError("WINDW/163 does not use a detailed completion field")
    if response.completion and response.data:
        raise ValueError("WINDW/163 error response cannot contain data")
    error_flag = Address("R" if profile_name.upper() in {"A", "B"} else "Z",
                         9000 if profile_name.upper() in {"A", "B"} else 0, 0)
    memory._offset(control, 18, write=True)
    memory._offset(error_flag, 1, write=True)
    updated = bytearray(original)
    updated[2:4] = struct.pack("<H", response.completion)
    updated[4:6] = struct.pack("<H", 8)
    memory.write_bytes(control, bytes(updated))
    memory.write_bit(error_flag, response.completion != 0)
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True


def _execute_magazine_property(memory: MemoryStore, control: Address,
                               fixture: CncFixtureSet | None, cycle: int,
                               instruction_index: int, pending: dict, completed: dict,
                               *, write: bool, profile_name: str | None = None) -> bool:
    code, sub_id = (423, 52) if write else (424, 51)
    if fixture is None or "window" not in fixture.options:
        raise ValueError(f"WIND{ 'W' if write else 'R' }/{code} requires an explicit window fixture")
    memory._offset(control, 38, write=False)
    original = memory.snapshot_bytes(control.area, control.byte, 38)
    actual, _, length, magazine, attribute, number2 = struct.unpack("<HHHhhh", original[:12])
    detail_in = struct.unpack_from("<H", original, 12)[0]
    if actual != code or attribute != 0 or number2 != 0 or detail_in != 0:
        raise ValueError(f"CNC magazine-property/{code} requires M=N2=detailed completion=0")
    if write and length != 24:
        raise ValueError("WINDW/423 requires L=24")
    payload = original[14:38]
    if write and payload[1:8] != bytes(7):
        raise ValueError("WINDW/423 reserved and unused magazine-property bytes must be zero")
    expected = (3, 21) if magazine < 0 else None
    if "tool-pair" not in fixture.options:
        expected = (6, 0)
    request = original[:2] + original[4:12] + (payload if write else b"")
    route = (magazine, payload if write else b"")
    key = (fixture.revision, route, request)
    if completed.get(instruction_index) == key:
        return True
    current = pending.get(instruction_index)
    if current is not None and (not isinstance(current, CncRequest) or
            (current.fixture_revision, current.route, current.request, current.function_code) !=
            (fixture.revision, route, request, code)):
        pending.pop(instruction_index, None)
        current = None
    response = fixture.lookup(sub_id, code, request, cycle)
    if response is None:
        future = [item for item in fixture.responses if item.sub_id == sub_id and
                  item.function_code == code and item.request == request and item.effective_cycle > cycle]
        if not future:
            raise ValueError(f"CNC magazine-property/{code} has no matching fixture")
        due = min(future, key=lambda item: item.effective_cycle)
        if due.delay_cycles <= 0:
            raise ValueError(f"CNC magazine-property/{code} is low-speed and requires a delayed response")
        if current is None:
            pending[instruction_index] = CncRequest(sub_id, instruction_index, fixture.revision,
                code, request, route, cycle, due.effective_cycle, fixture.provenance or due.provenance)
        return False
    if current is None or response.delay_cycles <= 0 or response.effective_cycle != current.due_cycle or \
            response.delay_cycles != current.due_cycle - current.submitted_cycle:
        raise ValueError(f"CNC magazine-property/{code} response timing does not match pending request")
    allowed = {0,2,3,5,6} if write else {0,3,6}
    if response.completion not in allowed:
        raise ValueError(f"CNC magazine-property/{code} fixture has undocumented completion")
    if expected is not None and response.completion != expected[0]:
        raise ValueError(f"CNC magazine-property/{code} request requires completion {expected[0]}")
    if response.completion in {3,5}:
        codes = {3:{21},5:{1,11,12,13,14}}[response.completion]
        if response.detailed_completion not in codes or response.data:
            raise ValueError(f"CNC magazine-property/{code} error requires documented detail and no data")
        if expected is not None and response.detailed_completion != expected[1]:
            raise ValueError(f"CNC magazine-property/{code} requires detailed completion {expected[1]}")
    elif response.detailed_completion != 0:
        raise ValueError(f"CNC magazine-property/{code} detailed completion must be zero")
    if response.completion == 0:
        if len(response.data) != 24:
            raise ValueError(f"CNC magazine-property/{code} success must return 24 bytes")
        if response.data[1:8] != bytes(7):
            raise ValueError(f"CNC magazine-property/{code} reserved and unused output bytes must be zero")
        if write and response.data != payload:
            raise ValueError("WINDW/423 success response must echo magazine-property data")
    elif response.data:
        raise ValueError(f"CNC magazine-property/{code} error response cannot contain data")
    if write:
        error_flag = Address("R" if profile_name.upper() in {"A", "B"} else "Z",
                             9000 if profile_name.upper() in {"A", "B"} else 0, 0)
        memory._offset(error_flag, 1, write=True)
    else:
        error_flag = None
    memory._offset(control, 38, write=True)
    updated = bytearray(original)
    updated[2:4] = struct.pack("<H", response.completion)
    updated[4:6] = struct.pack("<H", 24)
    updated[12:14] = struct.pack("<H", response.detailed_completion)
    if response.data:
        updated[14:38] = response.data
    memory.write_bytes(control, bytes(updated))
    if error_flag is not None:
        memory.write_bit(error_flag, response.completion != 0)
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True


def execute_windw_magazine_property(memory: MemoryStore, control: Address,
                                    fixture: CncFixtureSet | None, profile_name: str,
                                    instruction_index: int, cycle: int, pending: dict,
                                    completed: dict) -> bool:
    return _execute_magazine_property(memory, control, fixture, cycle, instruction_index,
                                      pending, completed, write=True, profile_name=profile_name)


def execute_windr_magazine_property(memory: MemoryStore, control: Address,
                                    fixture: CncFixtureSet | None, cycle: int,
                                    instruction_index: int, pending: dict,
                                    completed: dict) -> bool:
    return _execute_magazine_property(memory, control, fixture, cycle, instruction_index,
                                      pending, completed, write=False)


def _execute_pot_property(memory: MemoryStore, control: Address,
                          fixture: CncFixtureSet | None, cycle: int,
                          instruction_index: int, pending: dict, completed: dict,
                          *, write: bool, profile_name: str | None = None) -> bool:
    code, sub_id = (425, 52) if write else (426, 51)
    if fixture is None or "window" not in fixture.options:
        raise ValueError(f"WIND{'W' if write else 'R'}/{code} requires an explicit window fixture")
    memory._offset(control, 62, write=False)
    original = memory.snapshot_bytes(control.area, control.byte, 62)
    actual, _, length, magazine, data_type, pot = struct.unpack("<HHHhhh", original[:12])
    detail_in = struct.unpack_from("<H", original, 12)[0]
    if actual != code or detail_in != 0:
        raise ValueError(f"CNC pot-property/{code} requires detailed completion input=0")
    invalid_length = write and length != 48
    if not write and data_type != 0:
        raise ValueError("WINDR/426 requires M=0")
    payload = original[14:62]
    if invalid_length:
        expected = (2, 0)
    elif write and data_type not in {0,1}:
        expected = (4,0)
    elif magazine < 0:
        expected = (3,21)
    elif pot < 0:
        expected = (3,22)
    else:
        expected = None
    if write and payload[6:8] != b"\0\0":
        raise ValueError("WINDW/425 reserved pot-property bytes must be zero")
    if "tool-pair" not in fixture.options:
        expected = (6,0)
    request = original[:2] + original[4:12] + (payload if write else b"")
    route = (magazine, data_type, pot, payload if write else b"")
    key = (fixture.revision, route, request)
    if completed.get(instruction_index) == key:
        return True
    current = pending.get(instruction_index)
    if current is not None and (not isinstance(current, CncRequest) or
            (current.fixture_revision, current.route, current.request, current.function_code) !=
            (fixture.revision, route, request, code)):
        pending.pop(instruction_index, None)
        current = None
    response = fixture.lookup(sub_id, code, request, cycle)
    if response is None:
        future = [item for item in fixture.responses if item.sub_id == sub_id and
                  item.function_code == code and item.request == request and item.effective_cycle > cycle]
        if not future:
            raise ValueError(f"CNC pot-property/{code} has no matching fixture")
        due = min(future, key=lambda item: item.effective_cycle)
        if due.delay_cycles <= 0:
            raise ValueError(f"CNC pot-property/{code} is low-speed and requires delayed response")
        if current is None:
            pending[instruction_index] = CncRequest(sub_id, instruction_index, fixture.revision,
                code, request, route, cycle, due.effective_cycle, fixture.provenance or due.provenance)
        return False
    if current is None or response.delay_cycles <= 0 or response.effective_cycle != current.due_cycle or \
            response.delay_cycles != current.due_cycle - current.submitted_cycle:
        raise ValueError(f"CNC pot-property/{code} response timing does not match pending request")
    allowed = {0,2,3,4,5,6} if write else {0,3,6}
    if response.completion not in allowed:
        raise ValueError(f"CNC pot-property/{code} fixture has undocumented completion")
    if expected is not None and response.completion != expected[0]:
        raise ValueError(f"CNC pot-property/{code} request requires completion {expected[0]}")
    if response.completion in {3,5}:
        codes = {3:{21,22},5:{1,2,3,4,*range(11,21)}}[response.completion]
        if response.detailed_completion not in codes or response.data:
            raise ValueError(f"CNC pot-property/{code} error requires detailed completion and no data")
        if expected is not None and response.detailed_completion != expected[1]:
            raise ValueError(f"CNC pot-property/{code} requires detailed completion {expected[1]}")
    elif response.detailed_completion != 0:
        raise ValueError(f"CNC pot-property/{code} detailed completion must be zero")
    if response.completion == 0:
        if len(response.data) != 48 or response.data[6:8] != b"\0\0":
            raise ValueError(f"CNC pot-property/{code} success must return 48 bytes with reserved bytes zero")
        if write and response.data != payload:
            raise ValueError("WINDW/425 success response must echo pot-property data")
    elif response.data:
        raise ValueError(f"CNC pot-property/{code} error response cannot contain data")
    if write:
        error_flag = Address("R" if profile_name.upper() in {"A", "B"} else "Z",
                             9000 if profile_name.upper() in {"A", "B"} else 0, 0)
        memory._offset(error_flag, 1, write=True)
    else:
        error_flag = None
    memory._offset(control, 62, write=True)
    updated = bytearray(original)
    updated[2:4] = struct.pack("<H", response.completion)
    updated[4:6] = struct.pack("<H", 48)
    updated[12:14] = struct.pack("<H", response.detailed_completion)
    if response.data:
        updated[14:62] = response.data
    memory.write_bytes(control, bytes(updated))
    if error_flag is not None:
        memory.write_bit(error_flag, response.completion != 0)
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True


def execute_windw_pot_property(memory: MemoryStore, control: Address,
                               fixture: CncFixtureSet | None, profile_name: str,
                               instruction_index: int, cycle: int, pending: dict,
                               completed: dict) -> bool:
    return _execute_pot_property(memory, control, fixture, cycle, instruction_index,
                                 pending, completed, write=True, profile_name=profile_name)


def execute_windr_pot_property(memory: MemoryStore, control: Address,
                               fixture: CncFixtureSet | None, cycle: int,
                               instruction_index: int, pending: dict,
                               completed: dict) -> bool:
    return _execute_pot_property(memory, control, fixture, cycle, instruction_index,
                                 pending, completed, write=False)


def execute_windr_tool_management_data(memory: MemoryStore, control: Address,
                                       fixture: CncFixtureSet | None, profile_name: str,
                                       cycle: int, instruction_index: int,
                                       pending: dict, completed: dict) -> bool:
    """Read a complete tool-management record (Â§5.7.6, pp. 778-780)."""
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDR/334 requires an explicit window fixture")
    memory._offset(control, 14, write=False)
    original = memory.snapshot_bytes(control.area, control.byte, 14)
    code, _, _, magazine, attribute, selector = struct.unpack("<HHHhhh", original[:12])
    detail_in = struct.unpack_from("<H", original, 12)[0]
    if code != 334 or attribute != 0 or detail_in != 0:
        raise ValueError("WINDR/334 requires M=0 and input detailed completion=0")
    if "customized-data-5-40" in fixture.options:
        length = 220
    elif "customized-data-5-20" in fixture.options:
        length = 140
    else:
        length = 76
    expected = None
    if magazine < 0 or selector < 0:
        expected = (3, 21 if magazine < 0 else (23 if magazine == 0 else 22))
    elif magazine == 0 and selector == 0:
        expected = (3, 23)
    elif magazine > 0 and selector == 0:
        expected = (3, 22)
    elif "tool-pair" not in fixture.options:
        expected = (6, 0)
    request = struct.pack("<Hhhh", code, magazine, attribute, selector)
    route = (length, magazine, attribute, selector)
    key = (fixture.revision, route, request)
    if completed.get(instruction_index) == key:
        return True
    current = pending.get(instruction_index)
    if current is not None and (not isinstance(current, CncRequest) or
            (current.fixture_revision, current.route, current.request, current.function_code) !=
            (fixture.revision, route, request, code)):
        pending.pop(instruction_index, None)
        current = None
    response = fixture.lookup(51, 334, request, cycle)
    if response is None:
        future = [item for item in fixture.responses if item.sub_id == 51 and
                  item.function_code == 334 and item.request == request and item.effective_cycle > cycle]
        if not future:
            raise ValueError("WINDR/334 has no matching tool-management data fixture")
        due = min(future, key=lambda item: item.effective_cycle)
        if due.delay_cycles <= 0:
            raise ValueError("WINDR/334 is low-speed and requires a delayed response fixture")
        if current is None:
            pending[instruction_index] = CncRequest(51, instruction_index, fixture.revision,
                334, request, route, cycle, due.effective_cycle, fixture.provenance or due.provenance)
        return False
    if current is None or response.delay_cycles <= 0 or response.effective_cycle != current.due_cycle or \
            response.delay_cycles != current.due_cycle - current.submitted_cycle:
        raise ValueError("WINDR/334 response timing does not match a pending request")
    if response.completion not in {0, 3, 6, 7, 9}:
        raise ValueError("WINDR/334 fixture has undocumented completion")
    if expected is not None and (response.completion, response.detailed_completion) != expected:
        raise ValueError(f"WINDR/334 request requires completion {expected}")
    if response.completion == 0:
        if len(response.data) != length:
            raise ValueError(f"WINDR/334 success fixture must return {length} record bytes")
        if response.data[32:36] != bytes(4) or response.data[51:60] != bytes(9):
            raise ValueError("WINDR/334 fixture must preserve documented reserved bytes as zero")
        if response.detailed_completion != 0:
            raise ValueError("WINDR/334 success detail must be zero")
    elif response.data:
        raise ValueError("WINDR/334 error fixture cannot contain record data")
    if response.completion == 3 and response.detailed_completion not in {21, 22, 23}:
        raise ValueError("WINDR/334 completion 3 requires detail 21, 22 or 23")
    if response.completion != 3 and response.detailed_completion != 0:
        raise ValueError("WINDR/334 detail must be zero unless completion is 3")
    total = 14 + (length if response.completion == 0 else 0)
    memory._offset(control, total, write=True)
    error_flag = Address("R" if profile_name.upper() in {"A", "B"} else "Z",
                         9000 if profile_name.upper() in {"A", "B"} else 0, 0)
    memory._offset(error_flag, 1, write=True)
    updated = bytearray(memory.snapshot_bytes(control.area, control.byte, total))
    updated[2:4] = struct.pack("<H", response.completion)
    updated[4:6] = struct.pack("<H", length if response.completion == 0 else 0)
    updated[12:14] = struct.pack("<H", response.detailed_completion)
    if response.data:
        updated[14:] = response.data
    memory.write_bytes(control, bytes(updated))
    memory.write_bit(error_flag, response.completion != 0)
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True


def execute_windr_edge_data(memory: MemoryStore, control: Address,
                            fixture: CncFixtureSet | None, profile_name: str, cycle: int,
                            instruction_index: int, pending: dict, completed: dict) -> bool:
    """Read one multi-edge record and selected edge (Â§5.7.26, pp. 835-836)."""
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDR/440 requires an explicit window fixture")
    memory._offset(control, 18, write=False)
    head = memory.snapshot_bytes(control.area, control.byte, 18)
    code, _, _, magazine, attribute, selector = struct.unpack("<HHHhhh", head[:12])
    detail_in = struct.unpack_from("<H", head, 12)[0]
    edge_position = struct.unpack_from("<i", head, 14)[0]
    if code != 440 or attribute != 0 or detail_in != 0:
        raise ValueError("WINDR/440 requires M=0 and input detailed completion=0")
    expected = None
    if "multi-edge-tools" not in fixture.options:
        expected = (6, 0)
    elif magazine < 0:
        expected = (3, 21)
    elif selector < 0:
        expected = (3, 23 if magazine == 0 else 22)
    elif edge_position < 0:
        expected = (3, 96)
    request = struct.pack("<Hhhhi", code, magazine, attribute, selector, edge_position)
    route = (magazine, attribute, selector, edge_position)
    key = (fixture.revision, route, request)
    if completed.get(instruction_index) == key:
        return True
    current = pending.get(instruction_index)
    if current is not None and (not isinstance(current, CncRequest) or
            (current.fixture_revision, current.route, current.request, current.function_code) !=
            (fixture.revision, route, request, code)):
        pending.pop(instruction_index, None)
        current = None
    response = fixture.lookup(51, 440, request, cycle)
    if response is None:
        future = [item for item in fixture.responses if item.sub_id == 51 and
                  item.function_code == 440 and item.request == request and item.effective_cycle > cycle]
        if not future:
            raise ValueError("WINDR/440 has no matching edge-data fixture")
        due = min(future, key=lambda item: item.effective_cycle)
        if due.delay_cycles <= 0:
            raise ValueError("WINDR/440 is low-speed and requires a delayed response fixture")
        if current is None:
            pending[instruction_index] = CncRequest(51, instruction_index, fixture.revision,
                440, request, route, cycle, due.effective_cycle, fixture.provenance or due.provenance)
        return False
    if current is None or response.delay_cycles <= 0 or response.effective_cycle != current.due_cycle or \
            response.delay_cycles != current.due_cycle - current.submitted_cycle:
        raise ValueError("WINDR/440 response timing does not match a pending request")
    if response.completion not in {0, 3, 5, 6, 7, 9}:
        raise ValueError("WINDR/440 fixture has undocumented completion")
    if expected is not None and (response.completion, response.detailed_completion) != expected:
        raise ValueError(f"WINDR/440 request requires completion {expected}")
    if response.completion == 0:
        if len(response.data) != 52:
            raise ValueError("WINDR/440 success fixture must contain edge position and 48-byte edge record")
        returned_edge = struct.unpack_from("<i", response.data)[0]
        data = response.data[4:]
        if ((edge_position != 0 and returned_edge != edge_position) or
                (edge_position == 0 and returned_edge <= 0) or data[14:16] != b"\0\0" or
                data[12] not in {0, 1}):
            raise ValueError("WINDR/440 fixture contradicts requested edge or documented record fields")
        if response.detailed_completion != 0:
            raise ValueError("WINDR/440 success detail must be zero")
    elif response.data:
        raise ValueError("WINDR/440 error fixture cannot contain edge data")
    if response.completion == 3 and response.detailed_completion not in {21, 22, 23, 96}:
        raise ValueError("WINDR/440 completion 3 requires detail 21, 22, 23 or 96")
    if response.completion == 5 and response.detailed_completion != 95:
        raise ValueError("WINDR/440 completion 5 requires detail 95")
    if response.completion not in {3, 5} and response.detailed_completion != 0:
        raise ValueError("WINDR/440 detail must be zero except for completion 3 or 5")
    memory._offset(control, 70, write=True)
    error_flag = Address("R" if profile_name.upper() in {"A", "B"} else "Z",
                         9000 if profile_name.upper() in {"A", "B"} else 0, 0)
    memory._offset(error_flag, 1, write=True)
    updated = bytearray(memory.snapshot_bytes(control.area, control.byte, 70))
    updated[2:4] = struct.pack("<H", response.completion)
    updated[4:6] = struct.pack("<H", 48)
    updated[12:14] = struct.pack("<H", response.detailed_completion)
    if response.data:
        updated[18:70] = response.data
    memory.write_bytes(control, bytes(updated))
    memory.write_bit(error_flag, response.completion != 0)
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True


def _fixture_axis_count(fixture: CncFixtureSet | None) -> int | None:
    if fixture is None:
        return None
    if fixture.axis_coordinates is not None:
        return len(fixture.axis_coordinates)
    if fixture.path_axis_coordinates is not None:
        return len(fixture.path_axis_coordinates[0])
    return None


def execute_windr_workpiece_offset(memory: MemoryStore, control: Address,
                                   fixture: CncFixtureSet | None, profile_name: str,
                                   cycle: int) -> bool:
    """Read one or all workpiece-origin offsets (§5.4.4, pp. 568-569)."""
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDR/15 requires an explicit window fixture")
    memory._offset(control, 10, write=False)
    code, _, _, group, axis = struct.unpack("<HHHhh", memory.snapshot_bytes(
        control.area, control.byte, 10))
    count = _fixture_axis_count(fixture)
    invalid_group = not 0 <= group <= 306 or (group > 6 and "workpiece-coordinate-pairs" not in fixture.options)
    invalid_axis = count is None or (axis != -1 and not 1 <= axis <= count)
    if invalid_group and invalid_axis:
        raise ValueError("WINDR/15 invalid offset group and axis have undocumented priority")
    request = struct.pack("<hh", group, axis)
    if invalid_group:
        response = CncResponse(51, 15, request, b"", 3, 0, "manual 5.4.4 invalid offset group")
    elif invalid_axis:
        response = CncResponse(51, 15, request, b"", 4, 0, "manual 5.4.4 invalid axis")
    else:
        response = fixture.lookup(51, 15, request, cycle)
        if response is None:
            raise ValueError("WINDR/15 has no matching workpiece-origin fixture")
    if response.delay_cycles != 0 or response.completion not in {0,3,4}:
        raise ValueError("WINDR/15 requires a high-speed completion 0, 3, or 4")
    expected_size = (count if axis == -1 else 1) * 4 if count is not None else 0
    if response.completion == 0 and len(response.data) != expected_size:
        raise ValueError("WINDR/15 fixture must return one signed value per selected axis")
    if response.completion != 0 and response.data:
        raise ValueError("WINDR/15 error fixture cannot contain offset data")
    expected_completion = 3 if invalid_group else 4 if invalid_axis else 0
    if response.completion != expected_completion:
        raise ValueError("WINDR/15 fixture contradicts invalid group/axis")
    total = 10 + len(response.data)
    memory._offset(control, total, write=True)
    updated = bytearray(memory.snapshot_bytes(control.area, control.byte, total))
    updated[2:4] = struct.pack("<H", response.completion)
    updated[4:6] = struct.pack("<H", len(response.data))
    if response.data:
        updated[10:] = response.data
    memory.write_bytes(control, bytes(updated))
    return True


def _run_delayed_window_write(memory: MemoryStore, control: Address,
                              fixture: CncFixtureSet, profile_name: str,
                              instruction_index: int, cycle: int, pending: dict,
                              completed: dict, *, code: int, request: bytes,
                              route: tuple, original: bytes, payload: bytes,
                              allowed: set[int], expected_completion: int | None = None,
                              legacy: bool = False) -> bool:
    key = (fixture.revision, route, request)
    if completed.get(instruction_index) == key:
        return True
    current = pending.get(instruction_index)
    if current is not None and (not isinstance(current, CncRequest) or
            (current.fixture_revision, current.route, current.request, current.function_code) !=
            (fixture.revision, route, request, code)):
        pending.pop(instruction_index, None)
        current = None
    response = fixture.lookup(52, code, request, cycle)
    if response is None:
        future = [item for item in fixture.responses if item.sub_id == 52 and
                  item.function_code == code and item.request == request and item.effective_cycle > cycle]
        if not future:
            if legacy:
                # Legacy PMC models (B-61863E/14) use an older CNC window
                # interface whose response data is not transcribed here. For
                # simulation only, acknowledge the write deterministically so
                # the ladder can continue instead of faulting.
                error_flag = Address("R" if profile_name.upper() in {"A", "B"} else "Z",
                                     9000 if profile_name.upper() in {"A", "B"} else 0, 0)
                memory._offset(control, len(original), write=True)
                updated = bytearray(original)
                updated[2:4] = struct.pack("<H", 0)
                memory.write_bytes(control, bytes(updated))
                memory.write_bit(error_flag, False)
                pending.pop(instruction_index, None)
                completed[instruction_index] = key
                return True
            raise ValueError(f"WINDW/{code} has no matching response fixture")
        due = min(future, key=lambda item: item.effective_cycle)
        if due.delay_cycles <= 0:
            raise ValueError(f"WINDW/{code} is low-speed and needs a delayed response")
        if current is None:
            pending[instruction_index] = CncRequest(52, instruction_index, fixture.revision,
                code, request, route, cycle, due.effective_cycle, fixture.provenance or due.provenance)
        return False
    if current is None or response.delay_cycles <= 0 or response.effective_cycle != current.due_cycle or \
            response.delay_cycles != current.due_cycle - current.submitted_cycle:
        raise ValueError(f"WINDW/{code} response timing does not match pending request")
    if response.completion not in allowed:
        raise ValueError(f"WINDW/{code} fixture has undocumented completion")
    if expected_completion is not None and response.completion != expected_completion:
        raise ValueError(f"WINDW/{code} request requires completion {expected_completion}")
    if response.completion == 0:
        if response.data != payload:
            raise ValueError(f"WINDW/{code} success fixture must echo the written data")
    elif response.data:
        raise ValueError(f"WINDW/{code} error fixture cannot contain output data")
    error_flag = Address("R" if profile_name.upper() in {"A", "B"} else "Z",
                         9000 if profile_name.upper() in {"A", "B"} else 0, 0)
    memory._offset(control, len(original), write=True)
    memory._offset(error_flag, 1, write=True)
    updated = bytearray(original)
    updated[2:4] = struct.pack("<H", response.completion)
    memory.write_bytes(control, bytes(updated))
    memory.write_bit(error_flag, response.completion != 0)
    pending.pop(instruction_index, None)
    completed[instruction_index] = key
    return True


def execute_windw_workpiece_offset(memory: MemoryStore, control: Address,
                                   fixture: CncFixtureSet | None, profile_name: str,
                                   instruction_index: int, cycle: int, pending: dict,
                                   completed: dict, legacy: bool = False) -> bool:
    """Write one or all workpiece-origin offsets (§5.4.5, pp. 570-571)."""
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDW/16 requires an explicit window fixture")
    memory._offset(control, 10, write=False)
    head = memory.snapshot_bytes(control.area, control.byte, 10)
    code, _, length, group, axis = struct.unpack("<HHHhh", head)
    count = _fixture_axis_count(fixture)
    invalid_group = not 0 <= group <= 306
    missing_pair_option = group > 6 and "workpiece-coordinate-pairs" not in fixture.options
    invalid_axis = count is None or (axis != -1 and not 1 <= axis <= count)
    selected = count if axis == -1 else 1
    expected_length = (selected or 0) * 4
    if sum((invalid_group, invalid_axis, length != expected_length, missing_pair_option)) > 1:
        raise ValueError("WINDW/16 combined invalid group/axis/length priority is undocumented")
    expected = (2 if length != expected_length else 3 if invalid_group else
                4 if invalid_axis else 6 if missing_pair_option else None)
    total = 10 + length
    memory._offset(control, total, write=False)
    original = memory.snapshot_bytes(control.area, control.byte, total)
    payload = original[10:]
    request = original[:2] + original[4:]
    return _run_delayed_window_write(memory, control, fixture, profile_name,
        instruction_index, cycle, pending, completed, code=16, request=request,
        route=(group, axis, length, payload), original=original, payload=payload,
        allowed={0,2,3,4,5,6}, expected_completion=expected, legacy=legacy)


def execute_windw_integer_parameter(memory: MemoryStore, control: Address,
                                    fixture: CncFixtureSet | None, profile_name: str,
                                    instruction_index: int, cycle: int, pending: dict,
                                    completed: dict, legacy: bool = False) -> bool:
    """Write a typed integer/bit CNC parameter (§5.4.7, pp. 574-575)."""
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDW/18 requires an explicit window fixture")
    memory._offset(control, 10, write=False)
    head = memory.snapshot_bytes(control.area, control.byte, 10)
    code, _, length, number, axis = struct.unpack("<HHHhh", head)
    count = _fixture_axis_count(fixture)
    widths = dict(fixture.parameter_widths or ())
    width = widths.get(number)
    invalid_axis = count is None or (axis != 0 and axis != -1 and not 1 <= axis <= count)
    selected = (count if axis == -1 else 1) if axis != 0 else 1
    invalid_parameter = width not in {1,2,4}
    expected_length = width * (selected or 0) if not invalid_parameter else None
    invalid_length = expected_length is not None and length != expected_length
    if sum((invalid_axis, invalid_parameter, invalid_length)) > 1:
        raise ValueError("WINDW/18 combined invalid parameter/axis/length priority is undocumented")
    expected = 3 if invalid_parameter else 4 if invalid_axis else 2 if invalid_length else None
    total = 10 + length
    memory._offset(control, total, write=False)
    original = memory.snapshot_bytes(control.area, control.byte, total)
    payload = original[10:]
    request = original[:2] + original[4:]
    return _run_delayed_window_write(memory, control, fixture, profile_name,
        instruction_index, cycle, pending, completed, code=18, request=request,
        route=(number, axis, length, payload), original=original, payload=payload,
        allowed={0,2,3,4,5,6,113}, expected_completion=expected, legacy=legacy)


def execute_windr_setting_data(memory: MemoryStore, control: Address,
                               fixture: CncFixtureSet | None, profile_name: str,
                               cycle: int, instruction_index: int, pending: dict,
                               completed: dict) -> bool:
    """Read setting bytes/words/dwords for one or all axes (§5.4.10, pp. 584-585)."""
    code = memory.read(control, 2)
    if fixture is None or "window" not in fixture.options:
        raise ValueError(f"WINDR/{code} requires an explicit window fixture")
    memory._offset(control, 10, write=False)
    _, _, _, number, axis = struct.unpack("<HHHhh", memory.snapshot_bytes(
        control.area, control.byte, 10))
    count = _fixture_axis_count(fixture)
    invalid_axis = count is None or (axis != 0 and axis != -1 and not 1 <= axis <= count)
    if number < 0 and invalid_axis:
        raise ValueError(f"WINDR/{code} invalid setting number/axis priority is undocumented")
    request = struct.pack("<hh", number, axis)
    if number < 0:
        response = CncResponse(51, code, request, b"", 3, 0, "manual setting number invalid")
    elif invalid_axis:
        response = CncResponse(51, code, request, b"", 4, 0, "manual setting axis invalid")
    else:
        response = fixture.lookup(51, code, request, cycle)
        if response is None:
            raise ValueError(f"WINDR/{code} has no matching setting-data fixture")
    if response.delay_cycles != 0 or response.completion not in {0,3,4}:
        raise ValueError(f"WINDR/{code} is high-speed and only allows completion 0, 3, or 4")
    expected_axes = count if axis == -1 else 1
    if response.completion == 0:
        if not any(len(response.data) == width * expected_axes for width in (1,2,4)):
            raise ValueError(f"WINDR/{code} data must be 1, 2, or 4 bytes per selected axis")
    elif response.data:
        raise ValueError(f"WINDR/{code} error fixture cannot contain setting data")
    total = 10 + len(response.data)
    memory._offset(control, total, write=True)
    updated = bytearray(memory.snapshot_bytes(control.area, control.byte, total))
    updated[2:4] = struct.pack("<H", response.completion)
    updated[4:6] = struct.pack("<H", len(response.data))
    if response.data:
        updated[10:] = response.data
    memory.write_bytes(control, bytes(updated))
    return True


def execute_windw_setting_data(memory: MemoryStore, control: Address,
                               fixture: CncFixtureSet | None, profile_name: str,
                               instruction_index: int, cycle: int, pending: dict,
                               completed: dict, legacy: bool = False) -> bool:
    """Write setting bytes/words/dwords for one or all axes (§5.4.11, p. 586)."""
    if fixture is None or "window" not in fixture.options:
        raise ValueError("WINDW/20 requires an explicit window fixture")
    memory._offset(control, 10, write=False)
    head = memory.snapshot_bytes(control.area, control.byte, 10)
    code, _, length, number, axis = struct.unpack("<HHHhh", head)
    count = _fixture_axis_count(fixture)
    invalid_axis = count is None or (axis != 0 and axis != -1 and not 1 <= axis <= count)
    expected_sizes = ({count * width for width in (1,2,4)} if axis == -1 and count is not None
                      else {1,2,4})
    invalid_length = length not in expected_sizes
    if invalid_axis and invalid_length:
        raise ValueError("WINDW/20 invalid axis and length priority is undocumented")
    expected = 4 if invalid_axis else 2 if invalid_length else 3 if number < 0 else None
    total = 10 + length
    memory._offset(control, total, write=False)
    original = memory.snapshot_bytes(control.area, control.byte, total)
    payload = original[10:]
    request = original[:2] + original[4:]
    return _run_delayed_window_write(memory, control, fixture, profile_name,
        instruction_index, cycle, pending, completed, code=20, request=request,
        route=(number, axis, length, payload), original=original, payload=payload,
        allowed={0,2,3,4,5,6,113}, expected_completion=expected, legacy=legacy)
