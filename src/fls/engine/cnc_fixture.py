"""Explicit, versioned responses for an offline CNC simulation."""
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CncResponse:
    sub_id: int
    function_code: int | None
    request: bytes
    data: bytes
    completion: int
    delay_cycles: int
    provenance: str
    effective_cycle: int = 0
    detailed_completion: int = 0

    def __post_init__(self):
        if self.sub_id not in {41, 42, 50, 51, 52, 53, 63}:
            raise ValueError("CNC fixture có SUB không hợp lệ")
        if self.function_code is not None and not 0 <= self.function_code <= 65535:
            raise ValueError("Mã function CNC không hợp lệ")
        if not isinstance(self.request, bytes) or not isinstance(self.data, bytes):
            raise TypeError("Request và response phải là bytes")
        if (not 0 <= self.completion <= 65535 or self.delay_cycles < 0 or
                self.effective_cycle < 0 or not 0 <= self.detailed_completion <= 65535):
            raise ValueError("Mã hoàn tất hoặc thời điểm response không hợp lệ")
        if not self.provenance.strip():
            raise ValueError("CNC fixture cần nguồn gốc dữ liệu")


@dataclass(frozen=True, slots=True)
class CncFixtureSet:
    revision: int
    options: tuple[str, ...]
    responses: tuple[CncResponse, ...]
    axis_coordinates: tuple[int, ...] | None = None
    display_capacity: int | None = None
    provenance: str = ""
    supported_paths: int = 1
    path_axis_coordinates: tuple[tuple[int, ...], ...] | None = None
    spindle_count: int | None = None
    fine_torque_axes: tuple[int, ...] | None = None
    fine_torque_sample_preservation: bool = False
    compensation_point_count: int | None = None
    tool_offset_count: int | None = None
    tool_offset_system: str | None = None
    parameter_widths: tuple[tuple[int, int], ...] | None = None
    diagnosis_widths: tuple[tuple[int, int], ...] | None = None

    def __post_init__(self):
        if self.revision < 0:
            raise ValueError("Revision CNC fixture không được âm")
        if not 1 <= self.supported_paths <= 10:
            raise ValueError("CNC fixture must expose between 1 and 10 paths")
        if self.spindle_count is not None and (
                not isinstance(self.spindle_count, int) or not 1 <= self.spindle_count <= 4):
            raise ValueError("CNC spindle fixture must expose between 1 and 4 serial spindles")
        if self.fine_torque_axes is not None:
            axes = tuple(self.fine_torque_axes)
            if not 1 <= len(axes) <= 4 or any(not isinstance(value, int) or value <= 0 for value in axes) or len(set(axes)) != len(axes):
                raise ValueError("Fine torque fixture must declare 1-4 unique positive target axes")
            object.__setattr__(self, "fine_torque_axes", axes)
        if not isinstance(self.fine_torque_sample_preservation, bool):
            raise ValueError("Fine torque sample-preservation flag must be boolean")
        if self.compensation_point_count is not None and (
                not isinstance(self.compensation_point_count, int) or
                not 1 <= self.compensation_point_count <= 32767):
            raise ValueError("Compensation fixture point count must be in 1..32767")
        if self.tool_offset_count is not None and (
                not isinstance(self.tool_offset_count, int) or not 1 <= self.tool_offset_count <= 32767):
            raise ValueError("Tool-offset fixture count must be in 1..32767")
        if self.tool_offset_system is not None and self.tool_offset_system not in {
                "machining-center", "lathe", "milling-turning"}:
            raise ValueError("Tool-offset system must be machining-center, lathe, or milling-turning")
        if (self.tool_offset_count is None) != (self.tool_offset_system is None):
            raise ValueError("Tool-offset fixture must declare both count and machine system")
        if self.parameter_widths is not None:
            widths = tuple((int(number), int(width)) for number, width in self.parameter_widths)
            if (len({number for number, _ in widths}) != len(widths) or
                    any(not 0 <= number <= 32767 or width not in {1, 2, 4}
                        for number, width in widths)):
                raise ValueError("CNC parameter-width fixture needs unique numbers and 1/2/4-byte widths")
            object.__setattr__(self, "parameter_widths", widths)
        if self.diagnosis_widths is not None:
            widths = tuple((int(number), int(width)) for number, width in self.diagnosis_widths)
            if (len({number for number, _ in widths}) != len(widths) or
                    any(not 0 <= number <= 32767 or width not in {1, 2, 4, 6}
                        for number, width in widths)):
                raise ValueError("CNC diagnosis-width fixture needs unique numbers and 1/2/4/6-byte widths")
            object.__setattr__(self, "diagnosis_widths", widths)
        object.__setattr__(self, "options", tuple(self.options))
        object.__setattr__(self, "responses", tuple(self.responses))
        if self.axis_coordinates is not None:
            axes = tuple(self.axis_coordinates)
            if not axes or any(not isinstance(value, int) or not -(1 << 31) <= value < (1 << 31) for value in axes):
                raise ValueError("Tọa độ trục phải là số nguyên 32 bit và không rỗng")
            object.__setattr__(self, "axis_coordinates", axes)
        if self.path_axis_coordinates is not None:
            paths = tuple(tuple(axes) for axes in self.path_axis_coordinates)
            if len(paths) != self.supported_paths or any(
                    not axes or any(not isinstance(value, int) or not -(1 << 31) <= value < (1 << 31)
                                    for value in axes) for axes in paths):
                raise ValueError("Each supported CNC path needs non-empty signed 32-bit axis coordinates")
            object.__setattr__(self, "path_axis_coordinates", paths)
        if self.display_capacity is not None and self.display_capacity < 0:
            raise ValueError("Sức chứa hiển thị không được âm")
        if (self.axis_coordinates is not None or self.display_capacity is not None
                or self.path_axis_coordinates is not None or self.spindle_count is not None
                or self.fine_torque_axes is not None or self.compensation_point_count is not None
                or self.tool_offset_count is not None or self.tool_offset_system is not None
                or self.parameter_widths is not None or self.diagnosis_widths is not None) and not self.provenance.strip():
            raise ValueError("Cấu hình CNC giả lập cần nguồn gốc")
        keys = [(item.sub_id, item.function_code, item.request, item.effective_cycle)
                for item in self.responses]
        if len(keys) != len(set(keys)):
            raise ValueError("CNC fixture có response trùng request và thời điểm")

    def lookup(self, sub_id: int, function_code: int | None, request: bytes,
               cycle: int = 0) -> CncResponse | None:
        if cycle < 0:
            raise ValueError("Chu kỳ CNC fixture không được âm")
        matches = (item for item in self.responses
                   if item.sub_id == sub_id and item.function_code == function_code
                   and item.request == request and item.effective_cycle <= cycle)
        return max(matches, key=lambda item: item.effective_cycle, default=None)
