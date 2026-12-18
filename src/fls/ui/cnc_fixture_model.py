"""Presentation helpers for deterministic CNC fixture results."""
import json

from fls.engine.cnc_fixture import CncFixtureSet, CncResponse


DEFAULT_CNC_FIXTURE_JSON = '''{
  "options": ["window", "external-input", "axis-control", "position", "display"],
  "supported_paths": 1,
  "spindle_count": 2,
  "axis_coordinates": [0, 1000, -250],
  "tool_offset_count": 20,
  "tool_offset_system": "machining-center",
  "parameter_widths": {"500": 2},
  "display_capacity": 20,
  "provenance": "offline simulated placeholder; values are not actual machine data",
  "responses": [
    {"sub_id": 51, "function_code": 0, "request_hex": "00000000", "data_hex": "53494D554C415445442D30692D46", "completion": 0, "delay_cycles": 0, "effective_cycle": 0, "provenance": "simulated WINDR/0 system identity"},
    {"sub_id": 51, "function_code": 28, "request_hex": "0100", "data_hex": "00000000", "completion": 0, "delay_cycles": 0, "effective_cycle": 0, "provenance": "simulated position response"},
    {"sub_id": 42, "request_hex": "000000", "data_hex": "000000", "completion": 0, "delay_cycles": 0, "effective_cycle": 0, "provenance": "simulated external input response"}
  ]
}'''


def fixture_from_json(source: str, revision: int) -> CncFixtureSet:
    """Parse the explicit, editable CNC fixture payload shown in the UI."""
    data = json.loads(source)
    if not isinstance(data, dict):
        raise ValueError("CNC fixture JSON must be an object")
    allowed = {"options", "responses", "axis_coordinates", "path_axis_coordinates",
               "supported_paths", "display_capacity", "provenance", "spindle_count",
               "fine_torque_axes", "fine_torque_sample_preservation", "compensation_point_count"}
    allowed.update({"tool_offset_count", "tool_offset_system", "parameter_widths", "diagnosis_widths"})
    unknown = set(data) - allowed
    if unknown:
        raise ValueError("Unknown CNC fixture fields: " + ", ".join(sorted(unknown)))
    responses = []
    for item in data.get("responses", []):
        if not isinstance(item, dict):
            raise ValueError("Each CNC response must be an object")
        allowed_response_fields = {"sub_id", "function_code", "request_hex", "data_hex", "completion",
                                   "delay_cycles", "effective_cycle", "detailed_completion", "provenance"}
        unknown_response_fields = set(item) - allowed_response_fields
        if unknown_response_fields:
            raise ValueError("Unknown CNC response fields: " + ", ".join(sorted(unknown_response_fields)))
        if not {"sub_id", "request_hex", "data_hex", "provenance"}.issubset(item):
            raise ValueError("CNC response needs sub_id, request_hex, data_hex, and provenance")
        request = bytes.fromhex(item.get("request_hex", ""))
        payload = bytes.fromhex(item.get("data_hex", ""))
        responses.append(CncResponse(
            sub_id=int(item["sub_id"]),
            function_code=None if item.get("function_code") is None else int(item["function_code"]),
            request=request, data=payload, completion=int(item.get("completion", 0)),
            delay_cycles=int(item.get("delay_cycles", 0)),
            provenance=str(item["provenance"]),
            effective_cycle=int(item.get("effective_cycle", 0)),
            detailed_completion=int(item.get("detailed_completion", 0))))
    axes = data.get("axis_coordinates")
    paths = data.get("path_axis_coordinates")
    raw_parameter_widths = data.get("parameter_widths")
    if raw_parameter_widths is not None and not isinstance(raw_parameter_widths, dict):
        raise ValueError("parameter_widths must map CNC parameter numbers to byte widths")
    raw_diagnosis_widths = data.get("diagnosis_widths")
    if raw_diagnosis_widths is not None and not isinstance(raw_diagnosis_widths, dict):
        raise ValueError("diagnosis_widths must map CNC diagnosis numbers to byte widths")
    return CncFixtureSet(
        revision=revision, options=tuple(data.get("options", ())), responses=tuple(responses),
        axis_coordinates=tuple(axes) if axes is not None else None,
        display_capacity=data.get("display_capacity"),
        provenance=str(data.get("provenance", "")),
        supported_paths=int(data.get("supported_paths", 1)),
        path_axis_coordinates=tuple(tuple(path) for path in paths) if paths is not None else None,
        spindle_count=data.get("spindle_count"),
        fine_torque_axes=tuple(data["fine_torque_axes"]) if data.get("fine_torque_axes") is not None else None,
        fine_torque_sample_preservation=data.get("fine_torque_sample_preservation", False),
        compensation_point_count=data.get("compensation_point_count"),
        tool_offset_count=data.get("tool_offset_count"),
        tool_offset_system=data.get("tool_offset_system"),
        parameter_widths=(tuple((int(number), int(width)) for number, width in
                                raw_parameter_widths.items())
                          if raw_parameter_widths is not None else None),
        diagnosis_widths=(tuple((int(number), int(width)) for number, width in
                                raw_diagnosis_widths.items())
                          if raw_diagnosis_widths is not None else None))


def format_cnc_results(results) -> str:
    entries = []
    for instruction, control, completion, data in results:
        raw = bytes(data)
        preview = raw[:24].hex(" ") + (" …" if len(raw) > 24 else "")
        entries.append(f"{instruction} {control} · completion={completion} · {len(raw)} bytes · {preview}")
    return "\n".join(entries)


def format_cnc_states(states) -> str:
    return "\n".join(f"{instruction} {state} · fixture r{revision}"
                     for instruction, state, revision in states)
