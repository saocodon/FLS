"""Small deterministic runtime for basic PMC instructions."""
from dataclasses import dataclass, field
from enum import StrEnum
import re
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.program import CompiledProgram
from fls.engine.force import ForceTable
from fls.engine.inputs import InputController
from fls.engine.scheduler import DeterministicScheduler, ExecutionLevel, SchedulerConfig
from fls.engine.cnc_fixture import CncFixtureSet
from fls.instructions.cnc_window import execute_windr28, execute_windw
from fls.instructions.cnc_display import execute_dispb
from fls.instructions.cnc_external import execute_exin
from fls.instructions.cnc_axis import execute_axctl
from fls.instructions.cnc_position import execute_position_signal
from fls.instructions.tables import TABLE_WIDTHS, execute_table
from fls.instructions.transfer import execute_indexed, execute_movbt
from fls.instructions.comparison import execute_bcd, execute_signed
from fls.instructions.bitwise import (execute_bitwise, execute_edge, execute_pari,
                                      execute_logic_word, execute_position, execute_scan, execute_sft)
from fls.instructions.conversion import (execute_cod, execute_codb, execute_dcnv,
                                         execute_dcnvb, execute_dec, execute_decb,
                                         execute_word_bcd)
from fls.instructions.arithmetic import execute_bcd_arithmetic, execute_signed_arithmetic
from fls.instructions.counters import execute_counter
from fls.instructions.control import build_control_index
from fls.instructions.basic import execute_basic
from fls.instructions.timers import (execute_fixed_timer, execute_stopwatch,
                                     execute_tmrc, execute_variable_timer)
from fls.instructions.registry import (SIGNED_ARITHMETIC, SIGNED_COMPARISONS,
                                       BITWISE_FUNCTIONS, BIT_POSITION_FUNCTIONS,
                                       BIT_SCAN_FUNCTIONS, HIEN_SUB_SCHEMAS,
                                       resolve_hien_runtime_opcode)


class SessionState(StrEnum):
    STOPPED = "Stopped"
    RUNNING = "Running"
    PAUSED = "Paused"
    FAULTED = "Faulted"


class OperationCancelled(Exception):
    """A worker control command cancelled a bounded large data operation."""


@dataclass(frozen=True, slots=True)
class SeedPatch:
    area: str
    start: int
    data: bytes

    def __post_init__(self) -> None:
        object.__setattr__(self, "area", self.area.upper())
        if self.start < 0 or not self.data:
            raise ValueError("Seed patch requires a non-negative start and non-empty bytes")


@dataclass(frozen=True, slots=True)
class SimulationConfig:
    base_period_ms: int = 8
    level2_instruction_quota: int = 10_000
    level3_enabled: bool = False
    level3_instruction_budget: int = 1_000
    watchdog_instructions_per_cycle: int = 100_000
    scheduler_policy: str = "deterministic-work-v1"
    pacing: str = "real"

    def __post_init__(self) -> None:
        if self.base_period_ms not in (4, 8):
            raise ValueError("Base period must be 4 or 8 ms")
        if self.level2_instruction_quota <= 0 or self.level3_instruction_budget <= 0:
            raise ValueError("Instruction quotas must be positive")
        if self.watchdog_instructions_per_cycle <= 0:
            raise ValueError("Watchdog budget must be positive")
        if self.scheduler_policy != "deterministic-work-v1":
            raise ValueError("Unsupported scheduler policy")
        if self.pacing not in {"slow", "real", "fast"}:
            raise ValueError("Pacing must be slow, real or fast")


@dataclass
class RuntimeSession:
    program: CompiledProgram | None = None
    memory: MemoryStore | None = None
    state: SessionState = SessionState.STOPPED
    cycle_ms: int = 8
    virtual_time_ms: int = 0
    forces: ForceTable = field(default_factory=ForceTable)
    inputs: InputController | None = None
    accumulator: bool = False
    stack: list[bool] = field(default_factory=list)
    edges: dict[int, bool] = field(default_factory=dict)
    latest_writer: dict[Address, int] = field(default_factory=dict)
    marks: dict[int, str] = field(default_factory=dict)
    trace: dict[int, tuple[bool, bool]] = field(default_factory=dict)
    fault: str | None = None
    seed_bytes: dict[str, bytes] = field(default_factory=dict)
    profile_name: str = "D"
    fixed_timers: dict[int, tuple[bool, int | None, bool]] = field(default_factory=dict)
    variable_timers: dict[int, int] = field(default_factory=dict)
    stopwatch_timers: dict[int, tuple[bool, int, int]] = field(default_factory=dict)
    functional_edges: dict[int, bool] = field(default_factory=dict)
    counters: dict[int, tuple[bool, bool]] = field(default_factory=dict)
    functional_outputs: dict[int, bool] = field(default_factory=dict)
    common_coil_enabled: bool = True
    counter_encoding: str = "binary"
    network_starts: frozenset[int] = frozenset()
    config: SimulationConfig | None = None
    cnc_fixtures: CncFixtureSet | None = None
    displayed_messages: tuple[str, ...] = ()
    cnc_results: tuple[tuple[str, str, int, bytes], ...] = ()
    cnc_pending: dict[int, object] = field(default_factory=dict)
    cnc_completed: dict[int, object] = field(default_factory=dict)
    level2_slices_last_cycle: int = 0
    level3_pc: int | None = None
    level3_runtime_context: tuple | None = None
    partial_cycle: bool = False
    operation_checkpoint: object | None = None
    _jump_ends: dict[int, int] = field(default_factory=dict, repr=False)
    _control_index: object | None = field(default=None, repr=False)
    _subprogram_targets: dict[int, int] = field(default_factory=dict, repr=False)
    _call_targets: dict[int, int] = field(default_factory=dict, repr=False)
    _end3_index: int | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        if self.config is None:
            self.config = SimulationConfig(base_period_ms=self.cycle_ms)
        else:
            self.cycle_ms = self.config.base_period_ms

    @property
    def wall_clock_period_seconds(self) -> float:
        """Continuous-run pacing; virtual time always follows the base period."""
        multiplier = {"slow": 2.0, "real": 1.0, "fast": 0.0}[self.config.pacing]
        return self.cycle_ms * multiplier / 1000

    def load(self, program: CompiledProgram, memory: MemoryStore, *, profile_name: str = "D",
             cnc_fixtures: CncFixtureSet | None = None) -> None:
        if self.state is not SessionState.STOPPED:
            raise RuntimeError("Chỉ nạp chương trình khi đã Stop")
        encoding = program.profile_context.counter_data_type if program.profile_context else None
        counter_encoding = encoding.lower() if encoding else "binary"
        if counter_encoding not in {"binary", "bcd"}:
            raise ValueError("Kiểu counter phải là binary hoặc BCD")
        fixtures = cnc_fixtures if cnc_fixtures is not None else self.cnc_fixtures
        required = {"display" if ins.opcode == "DISPB" else
                    "external-input" if ins.opcode == "EXIN" else
                    "axis-control" if ins.opcode == "AXCTL" else
                    "position" if ins.opcode in {"PSGNL", "PSGN2"} else "window"
                    for ins in program.instructions
                    if ins.opcode in {"DISPB", "EXIN", "WINDR", "WINDW", "AXCTL", "PSGNL", "PSGN2"}}
        if required and (fixtures is None or not required.issubset(fixtures.options)):
            raise ValueError("Chưa cấu hình fixture CNC: " + ", ".join(sorted(required)))
        self.program, self.memory = program, memory
        jump_ends: dict[int, int] = {}
        pending_jumps: list[int] = []
        for index, instruction in enumerate(program.instructions):
            if instruction.opcode == "JMP":
                pending_jumps.append(index)
            elif instruction.opcode == "JMPE" and pending_jumps:
                jump_ends[pending_jumps.pop()] = index
        self._jump_ends = jump_ends
        self._control_index = build_control_index(program.instructions)
        self._subprogram_targets = {
            instruction.operands[0].byte: index + 1
            for index, instruction in enumerate(program.instructions)
            if instruction.opcode == "SP"
        }
        self._call_targets = {edge.source_instruction: edge.target_instruction
                              for edge in program.control_flow if edge.kind == "call"}
        self._end3_index = next((n for n, item in enumerate(program.instructions)
                                 if item.opcode == "END3"), None)
        self.counter_encoding = counter_encoding
        self.cnc_fixtures = fixtures
        self.network_starts = frozenset(i for i, instruction in enumerate(program.instructions)
                                        if instruction.source_lines and re.match(r"^\s*N\d+\s*:", instruction.source_lines[0], re.IGNORECASE))
        self.profile_name = profile_name.upper()
        self.displayed_messages = ()
        self.cnc_results = ()
        self.cnc_pending.clear()
        self.cnc_completed.clear()
        self.forces = ForceTable("R" if profile_name.upper() in {"A", "B"} else "Z")
        self.seed_bytes = {area: bytes(data) for area, data in memory.data.items()}
        self.inputs = InputController(memory, self.cycle_ms)
        self.virtual_time_ms = 0
        self.forces.release_all()
        self.fault = None
        self._clear_execution()

    def set_input(self, address: Address, value: bool) -> None:
        if address.bit is None or address.area not in {"X", "F", "M"}:
            raise ValueError("Chỉ X/F/M bit là đầu vào ngoài")
        if self.inputs is not None:
            self.inputs.set_input(address, value)
            return
        self._write_raw(address, int(value))

    def press_input(self, address: Address, token: str) -> None:
        if self.inputs is None:
            raise RuntimeError("Chưa khởi tạo bộ quản lý đầu vào")
        self.inputs.press(address, token)

    def release_input(self, token: str) -> bool:
        if self.inputs is None:
            return False
        return self.inputs.release_press(token)

    def set_force(self, address: Address, value: bool, command_id: int = 0) -> None:
        self.forces.set(address, value, command_id, self.virtual_time_ms // self.cycle_ms)

    def schedule_pulse(self, address: Address, start_cycle: int, duration_cycles: int):
        if self.inputs is None: raise RuntimeError("Chưa khởi tạo bộ quản lý đầu vào")
        current_cycle = self.virtual_time_ms // self.cycle_ms
        if self.state is not SessionState.STOPPED: current_cycle += 1
        return self.inputs.schedule_pulse(address, start_cycle, duration_cycles, now_cycle=current_cycle)

    def read_bit(self, address: Address) -> bool:
        return bool(self._read_effective_byte(address) & (1 << address.bit))

    def write_memory(self, address: Address, value: int, width: int = 1, *, signed: bool = False) -> None:
        """Apply one typed manual memory edit at a worker command boundary."""
        if self.fault:
            raise RuntimeError("Reset is required before editing a faulted session")
        if address.bit is not None:
            raise ValueError("Manual numeric memory writes require a byte address")
        if address.area in {"X", "F", "M"}:
            raise ValueError("Use the input controls to edit X/F/M bytes")
        if width not in (1, 2, 4):
            raise ValueError("Manual memory writes support 1, 2, or 4 bytes")
        self._memory().write(address, value, width, signed=signed)

    def _record_cnc_result(self, instruction: str, control: str, completion: int, data: bytes) -> None:
        key = (instruction, control)
        self.cnc_results = tuple(item for item in self.cnc_results if item[:2] != key) + (
            (instruction, control, completion, bytes(data)),)

    def run(self, cycles: int = 1) -> None:
        if self.program is None:
            raise RuntimeError("Chưa nạp chương trình")
        if self.fault:
            raise RuntimeError("Đã khóa do lỗi; Reset trước khi chạy")
        if cycles <= 0:
            raise ValueError("Số chu kỳ phải dương")
        self.state = SessionState.RUNNING
        try:
            scheduler = DeterministicScheduler(SchedulerConfig(
                cycle_ms=self.cycle_ms,
                level2_quota=self.config.level2_instruction_quota,
                level3_budget=self.config.level3_instruction_budget,
                watchdog=self.config.watchdog_instructions_per_cycle,
                level3_enabled=self.config.level3_enabled,
            ), virtual_time_ms=self.virtual_time_ms,
               cycle_number=self.virtual_time_ms // self.cycle_ms)
            jump_ends = self._jump_ends
            control_index = self._control_index
            subprogram_targets = self._subprogram_targets
            call_targets = self._call_targets
            end3_index = self._end3_index
            for _ in range(cycles):
                scheduler.begin_cycle()
                self.partial_cycle = True
                self.common_coil_enabled = True
                if self.inputs:
                    self.inputs.begin_cycle(self.virtual_time_ms // self.cycle_ms)
                self.trace.clear()
                for index in self.marks:
                    self.marks[index] = "skipped"
                i = 0
                call_stack = []
                level2_started = False
                level3_started = False
                previous_opcode = None
                while i < len(self.program.instructions):
                    level = (ExecutionLevel.LEVEL3 if level3_started else
                             ExecutionLevel.LEVEL2 if level2_started else ExecutionLevel.LEVEL1)
                    budget_status = scheduler.consume_one(level)
                    if budget_status == "watchdog":
                        raise RuntimeError(f"Watchdog vượt giới hạn tại lệnh {i + 1}")
                    if budget_status == "level2-quota":
                        scheduler.finish_level2_slice(scan_complete=False)
                        scheduler.begin_level2_scan()
                        continue
                    if budget_status == "level3-budget":
                        self.level3_pc = i
                        self.level3_runtime_context = (
                            self.accumulator, list(self.stack), self.common_coil_enabled,
                            list(call_stack))
                        break
                    ins = self.program.instructions[i]
                    if (ins.opcode in {"RD", "RD.NOT"} and
                            previous_opcode in {"WRT", "WRT.NOT", "SET", "RST"}):
                        # FANUC clears the logic stack when a new rung begins
                        # after a coil; flat exports may omit N-number markers.
                        self.stack.clear()
                    previous_opcode = ins.opcode
                    if ins.opcode == "END1":
                        level2_started = True
                    if i in self.network_starts:
                        self.stack.clear()
                    self.marks[i] = "executed"
                    if ins.opcode == "JMP" and self.accumulator:
                        target = jump_ends.get(i)
                        if target is None:
                            raise RuntimeError("JMP has no validated JMPE target")
                        for skipped in range(i + 1, target + 1):
                            self.marks[skipped] = "skipped"
                        i = target + 1
                        continue
                    if ins.opcode in {"JMPB", "JMPC"}:
                        act = bool(self.accumulator)
                        self.trace[i] = (act, act)
                        if act:
                            label = ins.operands[0].byte
                            scope = None if ins.opcode == "JMPC" else control_index.instruction_scopes[i]
                            target = control_index.label_targets.get((scope, label))
                            if target is None:
                                raise RuntimeError(f"{ins.opcode}: missing label L{label} in required program unit")
                            if ins.opcode == "JMPC":
                                if not call_stack:
                                    raise RuntimeError("JMPC can only return from a subprogram")
                                _return, self.accumulator, self.stack = call_stack.pop()
                            i = target + 1
                            continue
                    if ins.opcode == "CS":
                        case_values, case_end = control_index.case_targets.get(i, ((), -1))
                        if case_end < 0:
                            raise RuntimeError("CS has no validated CE range")
                        case = self._memory().read(ins.operands[0], 2, signed=True)
                        self.trace[i] = (True, True)
                        if 0 <= case <= 255 and case < len(case_values):
                            target = subprogram_targets.get(case_values[case])
                            if target is None:
                                raise RuntimeError(f"CS: missing P{case_values[case]} subprogram")
                            if len(call_stack) >= 8:
                                raise RuntimeError("CS exceeded the 8-level call limit")
                            call_stack.append((case_end + 1, self.accumulator, list(self.stack)))
                            i = target
                        else:
                            i = case_end + 1
                        continue
                    if ins.opcode in {"CM", "CE", "LBL"}:
                        self.trace[i] = (bool(self.accumulator), bool(self.accumulator))
                        i += 1
                        continue
                    if ins.opcode == "COM":
                        self.common_coil_enabled = bool(self.accumulator)
                    elif ins.opcode == "COME":
                        self.common_coil_enabled = True
                    if ins.opcode in {"CALL", "CALLU"}:
                        condition = bool(self.accumulator) if ins.opcode == "CALL" else True
                        self.trace[i] = (condition, condition)
                        if ins.opcode == "CALLU" or self.accumulator:
                            if len(call_stack) >= 8:
                                raise RuntimeError("CALL vượt giới hạn 8 mức")
                            if i not in call_targets:
                                raise RuntimeError("CALL thiếu subprogram đã kiểm tra")
                            call_stack.append((i + 1, self.accumulator, list(self.stack)))
                            i = call_targets[i]
                            continue
                        i += 1
                        continue
                    elif ins.opcode == "SPE":
                        if not call_stack:
                            raise RuntimeError("SPE không có CALL tương ứng")
                        i, self.accumulator, self.stack = call_stack.pop()
                        continue
                    elif ins.opcode == "END2":
                        if ins.opcode == "END2":
                            scheduler.finish_level2_slice(scan_complete=True)
                        if (end3_index is not None and self.config.level3_enabled):
                            scheduler.begin_level3_window(level2_scan_complete=True)
                            level3_started = True
                            if self.level3_pc is not None:
                                i = self.level3_pc
                                if self.level3_runtime_context is not None:
                                    (self.accumulator, saved_stack, self.common_coil_enabled,
                                     saved_calls) = self.level3_runtime_context
                                    self.stack = list(saved_stack)
                                    call_stack = list(saved_calls)
                            else:
                                self.accumulator = False
                                self.stack.clear()
                                self.common_coil_enabled = True
                                i += 1
                            continue
                        break
                    elif ins.opcode == "END3":
                        self.level3_pc = None
                        self.level3_runtime_context = None
                        break
                    elif ins.opcode == "END":
                        break
                    self._execute(i, ins)
                    i += 1
                scheduler.finish_cycle()
                self.level2_slices_last_cycle = scheduler.level2_slices_this_scan
                self.virtual_time_ms = scheduler.virtual_time_ms
                self.partial_cycle = False
            self.state = SessionState.PAUSED
        except OperationCancelled:
            if "scheduler" in locals():
                self.level2_slices_last_cycle = scheduler.level2_slices_this_scan
            # The large operation stages its writes and commits only when all
            # bounded work is complete, so cancellation cannot expose a prefix.
            self.state = SessionState.PAUSED
            self.partial_cycle = True
            return
        except Exception as exc:
            if "scheduler" in locals():
                self.level2_slices_last_cycle = scheduler.level2_slices_this_scan
            self.state, self.fault = SessionState.FAULTED, str(exc)
            raise

    def stop(self) -> None:
        self.state = SessionState.STOPPED
        self.partial_cycle = False
        if self.inputs: self.inputs.stop()
        self.cnc_pending.clear()
        self.cnc_completed.clear()
        self._clear_execution()

    def reset(self) -> None:
        self.state = SessionState.STOPPED
        if self.inputs:
            self.inputs.stop()
        if self.memory:
            for area, seed in self.seed_bytes.items(): self.memory.data[area][:] = seed
        self.virtual_time_ms = 0
        self.displayed_messages = ()
        self.cnc_results = ()
        self.cnc_pending.clear()
        self.cnc_completed.clear()
        self.forces.release_all()
        if self.inputs:
            self.inputs = InputController(self._memory(), self.cycle_ms)
        self.fault = None
        self.partial_cycle = False
        self._clear_execution()

    def _execute(self, i, ins) -> None:
        op = ins.opcode
        if ins.sub_id in HIEN_SUB_SCHEMAS:
            # Route HIEN corpus instructions through the shared schema registry
            # before the operation family executes. Registry/schema drift and
            # missing handlers become a runtime fault, never a silent NOP.
            op = resolve_hien_runtime_opcode(ins.sub_id, op)
        args = ins.operands
        if execute_basic(self, i, ins):
            return
        if op in {"COM", "COME", "JMP", "JMPE", "JMPB", "JMPC", "LBL", "CM", "CE"}:
            self.trace[i] = (bool(self.accumulator), bool(self.accumulator))
        elif ins.sub_id in {59, 60, 61, 62}:
            act = bool(self.accumulator)
            execute_logic_word(op, args, self._memory(), self._read_effective_byte, act)
            self.trace[i] = (act, act)
        elif op in BIT_SCAN_FUNCTIONS:
            act = bool(self.accumulator)
            self.accumulator, output = execute_scan(op, args, self._memory(), self._read_effective_byte, act)
            self.trace[i] = (act, output)
        elif op in BIT_POSITION_FUNCTIONS:
            act = bool(self.accumulator)
            self.accumulator, output = execute_position(op, args, self._memory(), self._read_effective_byte,
                                                        self.read_bit, act)
            self.trace[i] = (act, output)
        elif op in BITWISE_FUNCTIONS:
            act = bool(self.accumulator)
            self.accumulator, output = execute_bitwise(op, args, self._memory(), self._read_effective_byte, act)
            self.trace[i] = (act, output)
        elif op in SIGNED_COMPARISONS:
            act = bool(self.accumulator)
            result = execute_signed(op, args, self._memory(), self._read_effective_byte, act)
            self.accumulator = result
            self.trace[i] = (act, result)
        elif op in SIGNED_ARITHMETIC:
            act = bool(self.accumulator)
            success = execute_signed_arithmetic(op, args, self._memory(), self._read_effective_byte,
                                                act, self.functional_outputs.get(i, False))
            if act:
                self.functional_outputs[i] = success
            self.accumulator = success
            self.trace[i] = (act, success)
        elif op in {"TBCDB", "TBCDW", "TBCDD", "FBCDB", "FBCDW", "FBCDD"}:
            act = bool(self.accumulator)
            success = execute_word_bcd(op, args, self._memory(), self._read_effective_byte, act)
            self.accumulator = success
            self.trace[i] = (act, success)
        elif op == "DECB":
            act = bool(self.accumulator)
            output = execute_decb(args, self._memory(), self._read_effective_byte, act)
            self.trace[i] = (act, output)
        elif op == "DEC":
            act = bool(self.accumulator)
            self.accumulator = execute_dec(args, self._read_effective_byte, act)
            self.trace[i] = (act, bool(self.accumulator))
        elif op == "DISPB":
            act = bool(self.accumulator)
            shown = execute_dispb(self._memory(), self.cnc_fixtures, self.profile_name, act,
                                  self.virtual_time_ms // self.cycle_ms, self._read_effective_byte)
            if shown is not None:
                self.displayed_messages = shown
                status_bytes = {'A': 250, 'B': 250, 'C': 500, 'D': 750}[self.profile_name.upper()]
                self._record_cnc_result("DISPB/41", "A9000", 0,
                                        self._memory().snapshot_bytes("A", 9000, status_bytes))
            self.trace[i] = (act, act)
        elif op == "EXIN":
            act = bool(self.accumulator)
            self.accumulator = execute_exin(
                self._memory(), args[0], self.cnc_fixtures, self.profile_name,
                self.program.profile_context, i, act,
                self.virtual_time_ms // self.cycle_ms, self.cnc_pending, self.cnc_completed)
            if act and i in self.cnc_completed:
                control = args[0]
                extended = bool(self.program.profile_context and
                                int(str(self.program.profile_context.parameters.get("6300", "0")), 0) & (1 << 7))
                header = self._memory().snapshot_bytes(control.area, control.byte, 6 if extended else 4)
                selector = header[0]
                path = 1 if selector in {0, 1} else selector
                request = header[1:6 if extended else 4]
                response = self.cnc_fixtures.lookup(42, None, request,
                    self.virtual_time_ms // self.cycle_ms)
                completion = response.completion if response is not None else int(
                    self._memory().read_bit(Address("R" if self.profile_name in {"A", "B"} else "Z",
                        9000 if self.profile_name in {"A", "B"} else 0, 0)))
                output_size = 5 if extended else 3
                output = self._memory().snapshot_bytes("G", (path - 1) * 1000, output_size)
                self._record_cnc_result("EXIN/42", str(control), completion, output)
            self.trace[i] = (act, bool(self.accumulator))
        elif op == "AXCTL":
            act = bool(self.accumulator)
            if not self.stack:
                raise ValueError("AXCTL requires an ST stack input for RST")
            reset = bool(self.stack.pop())
            self.accumulator = execute_axctl(
                self._memory(), int(args[0]), args[1], self.cnc_fixtures,
                self.profile_name, i, act, reset,
                self.virtual_time_ms // self.cycle_ms,
                self.cnc_pending, self.cnc_completed)
            if act and not reset and i in self.cnc_completed:
                control_data = self._memory().snapshot_bytes(args[1].area, args[1].byte, 8)
                response = self.cnc_fixtures.lookup(53, int(args[0]), control_data,
                    self.virtual_time_ms // self.cycle_ms)
                self._record_cnc_result("AXCTL/53", str(args[1]),
                                        response.completion if response is not None else 0, b"")
            self.trace[i] = (act or reset, bool(self.accumulator))
        elif op == "WINDR":
            act = bool(self.accumulator)
            self.accumulator = execute_windr28(self._memory(), args[0], self.cnc_fixtures,
                                                self.profile_name, act, self.virtual_time_ms // self.cycle_ms,
                                                i, self.cnc_pending, self.cnc_completed)
            if act:
                control = args[0]
                code = self._memory().read(control, 2)
            else:
                code = None
            if act and (code not in {33, 206, 413} or i in self.cnc_completed):
                control = args[0]
                completion = self._memory().read(Address(control.area, control.byte + 2), 2)
                length = self._memory().read(Address(control.area, control.byte + 4), 2)
                data_offset = 12 if code in {59, 321} else 10
                data = (self._memory().snapshot_bytes(control.area, control.byte + data_offset, length)
                        if length else b"")
                self._record_cnc_result(f"WINDR/{code}", str(control), completion, data)
            self.trace[i] = (act, bool(self.accumulator))
        elif op == "WINDW":
            act = bool(self.accumulator)
            self.accumulator = execute_windw(
                self._memory(), args[0], self.cnc_fixtures, self.profile_name,
                self.program.profile_context, i, act,
                self.virtual_time_ms // self.cycle_ms, self.cnc_pending, self.cnc_completed)
            if act and i in self.cnc_completed:
                control = args[0]
                code = self._memory().read(control, 2)
                completion = self._memory().read(Address(control.area, control.byte + 2), 2)
                length = self._memory().read(Address(control.area, control.byte + 4), 2)
                data_offset = 12 if code in {60, 323} else 10
                payload = self._memory().snapshot_bytes(control.area, control.byte + data_offset, length)
                self._record_cnc_result(f"WINDW/{code}", str(control), completion, payload)
            self.trace[i] = (act, bool(self.accumulator))
        elif op in {"PSGNL", "PSGN2"}:
            act = bool(self.accumulator)
            self.accumulator = execute_position_signal(op, args, self._memory(),
                self._read_effective_byte, self.cnc_fixtures, self.profile_name, act)
            if act:
                control = args[0]
                error = Address("R", 9000, 0) if self.profile_name in {"A", "B"} else Address("Z", 0, 0)
                completion = int(self._memory().read_bit(error))
                data = (self._memory().snapshot_bytes(args[1].area, args[1].byte, 1)
                        if op == "PSGNL" else bytes((int(bool(self.accumulator)),)))
                self._record_cnc_result(f"{op}/{ins.sub_id}", str(control), completion, data)
            self.trace[i] = (act, bool(self.accumulator))
        elif op in {"ROT", "ROTB"}:
            controls = 5 if op == "ROT" else 4
            if len(self.stack) < controls:
                raise ValueError(f"{op} thiếu điều kiện điều khiển")
            if op == "ROT":
                rno, byt, direction, position, incremental = self.stack[-5:]
                width = 2 if byt else 1
            else:
                rno, direction, position, incremental = self.stack[-4:]
                width = args[0]
            act = bool(self.accumulator)
            output = self.functional_outputs.get(i, False)
            if act:
                if op == "ROT":
                    count, current_address, target_address, destination = args
                    count = int(count)
                else:
                    _, count_address, current_address, target_address, destination = args
                    self._memory()._offset(count_address, width)
                    count = sum(self._read_effective_byte(Address(count_address.area, count_address.byte + n)) << (8 * n)
                                for n in range(width))
                base = 1 if rno else 0
                def read_position(address):
                    self._memory()._offset(address, width)
                    raw = sum(self._read_effective_byte(Address(address.area, address.byte + n)) << (n * 8)
                              for n in range(width))
                    if op == "ROTB":
                        return raw
                    digits = [(raw >> (4 * n)) & 15 for n in range(width * 2)]
                    if any(d > 9 for d in digits):
                        raise ValueError("ROT: vị trí BCD không hợp lệ")
                    return sum(d * 10 ** n for n, d in enumerate(digits))
                current, target = read_position(current_address), read_position(target_address)
                if not (base <= current < base + count and base <= target < base + count):
                    raise ValueError(f"{op}: vị trí ngoài số vị trí rotor")
                forward, reverse = (target - current) % count, (current - target) % count
                if direction and forward == reverse and forward != 0:
                    raise ValueError("ROT: manual không xác định hướng khi hai đường bằng nhau")
                output = bool(direction and reverse < forward)
                distance = reverse if output else forward
                if position and distance == 0:
                    raise ValueError("ROT: manual không xác định vị trí trước đích khi đang ở đích")
                steps = distance - 1 if position else distance
                value = steps if incremental else ((current - base + (-steps if output else steps)) % count) + base
                if op == "ROTB":
                    if not 0 <= value < 1 << (width * 8):
                        raise ValueError("ROTB: kết quả vượt độ rộng nhị phân")
                    encoded = value
                else:
                    if value >= 10 ** (width * 2):
                        raise ValueError("ROT: kết quả vượt độ rộng BCD")
                    encoded = sum((value // (10 ** n) % 10) << (n * 4) for n in range(width * 2))
                self._memory().write(destination, encoded, width)
                self.functional_outputs[i] = output
            self.accumulator = output
            self.trace[i] = (act, output)
        elif op in {"COMPB", "ADDB", "SUBB", "MULB", "DIVB"}:
            act = bool(self.accumulator)
            if op != "COMPB" and not self.stack:
                raise ValueError(f"{op} cần điều kiện RST và ACT")
            reset = op != "COMPB" and bool(self.stack[-1])
            output = self.functional_outputs.get(i, False)
            if reset:
                output = False
            elif act:
                width = args[0] % 1000
                first, second = args[1:3]
                mask = (1 << (width * 8)) - 1
                sign_bit = 1 << (width * 8 - 1)
                def signed_binary(operand):
                    if isinstance(operand, Address):
                        self._memory()._offset(operand, width)
                        value = sum(self._read_effective_byte(Address(operand.area, operand.byte + n)) << (n * 8)
                                    for n in range(width))
                    else:
                        value = operand & mask
                    return value - (mask + 1) if value & sign_bit else value
                a, b = signed_binary(first), signed_binary(second)
                if op == "COMPB":
                    value = a - b
                elif op == "ADDB":
                    value = a + b
                elif op == "SUBB":
                    value = a - b
                elif op == "MULB":
                    value = a * b
                elif b == 0:
                    # FANUC defines W1 as the arithmetic error output for DIVB.
                    # Keep the destination unchanged on a zero divisor.
                    output = True
                    value = a
                else:
                    value = abs(a) // abs(b) * (-1 if (a < 0) != (b < 0) else 1)
                remainder = a - value * b if op == "DIVB" and b != 0 else 0
                overflow = not -sign_bit <= value < sign_bit
                raw = value & mask
                flag_area = "R" if self.profile_name in {"A", "B"} else "Z"
                flag_base = 9000 if flag_area == "R" else 0
                flags = Address(flag_area, flag_base)
                memory = self._memory()
                memory._offset(flags, 1, write=True)
                if op != "COMPB" and not (op == "DIVB" and b == 0):
                    memory._offset(args[3], width, write=True)
                    if op == "DIVB":
                        memory._offset(Address(flag_area, flag_base + 2), width, write=True)
                    memory.write_bytes(args[3], raw.to_bytes(width, 'little'))
                    if op == "DIVB":
                        memory.write_bytes(Address(flag_area, flag_base + 2),
                                           (remainder & mask).to_bytes(width, 'little'))
                current = memory.read(flags) & ~0x23
                if overflow:
                    current |= 0x20
                if not overflow or op != "COMPB":
                    current |= int(raw == 0) | (int(bool(raw & sign_bit)) << 1)
                memory.write(flags, current)
                if op != "COMPB" and not (op == "DIVB" and b == 0):
                    output = overflow
            if op != "COMPB":
                self.functional_outputs[i] = output
                self.accumulator = output
            self.trace[i] = (act, output if op != "COMPB" else act)
        elif op in {"ADD", "SUB", "MUL", "DIV"}:
            if len(self.stack) < 2:
                raise ValueError(f"{op} cần BYT, RST và ACT")
            byt, reset = self.stack[-2:]
            act = bool(self.accumulator)
            output = execute_bcd_arithmetic(op, args, self._memory(), self._read_effective_byte,
                                            bool(byt), bool(reset), bool(act),
                                            self.functional_outputs.get(i, False))
            self.functional_outputs[i] = output
            self.accumulator = output
            self.trace[i] = (bool(act), output)
        elif op == "DCNVB":
            if len(self.stack) < 3:
                raise ValueError("DCNVB cần điều kiện SIN, CNV, RST và ACT")
            sign, conversion, reset = self.stack[-3:]
            act = bool(self.accumulator)
            output = execute_dcnvb(args, self._memory(), self._read_effective_byte, self.profile_name,
                                   sign, conversion, reset, act, self.functional_outputs.get(i, False))
            self.functional_outputs[i] = output
            self.accumulator = output
            self.trace[i] = (act, output)
        elif op == "DCNV":
            if len(self.stack) < 3:
                raise ValueError("DCNV cần điều kiện BYT, CNV, RST và ACT")
            byt, conversion, reset = self.stack[-3:]
            act = bool(self.accumulator)
            output = execute_dcnv(args, self._memory(), self._read_effective_byte,
                                  byt, conversion, reset, act, self.functional_outputs.get(i, False))
            self.functional_outputs[i] = output
            self.accumulator = output
            self.trace[i] = (act, output)
        elif op == "CODB":
            if not self.stack:
                raise ValueError("CODB cần điều kiện RST và ACT")
            act, reset = bool(self.accumulator), bool(self.stack[-1])
            output = execute_codb(args, self._memory(), self._read_effective_byte,
                                  reset, act, self.functional_outputs.get(i, False))
            self.functional_outputs[i] = output
            self.accumulator = output
            self.trace[i] = (act, output)
        elif op == "COD":
            if len(self.stack) < 2:
                raise ValueError("COD cần điều kiện BYT, RST và ACT")
            act = bool(self.accumulator)
            byt, reset = (bool(value) for value in self.stack[-2:])
            output = execute_cod(args, self._memory(), self._read_effective_byte,
                                 byt, reset, act, self.functional_outputs.get(i, False))
            self.functional_outputs[i] = output
            self.accumulator = output
            self.trace[i] = (act, output)
        elif op in {"COMP", "COIN"}:
            if not self.stack:
                raise ValueError(f"{op} cần điều kiện BYT và ACT")
            act = bool(self.accumulator)
            output = execute_bcd(op, args, self._memory(), self._read_effective_byte,
                                 bool(self.stack[-1]), act, self.functional_outputs.get(i, False))
            self.functional_outputs[i] = output
            self.accumulator = output
            self.trace[i] = (act, output)
        elif op == "NUME":
            if not self.stack:
                raise ValueError("NUME cần điều kiện BYT và ACT")
            if self.accumulator:
                value, destination = args
                width = 2 if self.stack[-1] else 1
                if value >= 10 ** (2 * width):
                    raise ValueError("NUME: hằng số vượt số chữ số BYT")
                raw = sum((value // (10 ** n) % 10) << (4 * n) for n in range(width * 2))
                self._memory().write(destination, raw, width)
            self.trace[i] = (bool(self.accumulator), bool(self.accumulator))
        elif op in TABLE_WIDTHS or op in {"TBLRN", "TBLWN"}:
            act = bool(self.accumulator)
            self.accumulator = execute_table(op, args, self._memory(), self._read_effective_byte, act,
                                             self._operation_checkpoint)
            self.trace[i] = (act, bool(self.accumulator))
        elif op == "MOVBT":
            act = bool(self.accumulator)
            self.accumulator = execute_movbt(args, self._memory(), self._read_effective_byte, act,
                                             self._operation_checkpoint)
            self.trace[i] = (act, bool(self.accumulator))
        elif op in {"PARI", "SFT"}:
            act = bool(self.accumulator)
            count = 2 if op == "PARI" else 3
            if len(self.stack) < count:
                raise ValueError(f"{op} thiếu điều kiện điều khiển ST")
            controls = tuple(bool(value) for value in self.stack[-count:])
            previous = self.functional_outputs.get(i, False)
            output = (execute_pari(args, self._memory(), self._read_effective_byte,
                                   controls[0], controls[1], act, previous) if op == "PARI" else
                      execute_sft(args, self._memory(), self._read_effective_byte,
                                  controls[0], controls[1], controls[2], act, previous))
            self.functional_outputs[i] = output
            self.accumulator = output
            self.trace[i] = (act, output)
        elif op in {"XMOV", "XMOVB", "DSCH", "DSCHB"}:
            act = bool(self.accumulator)
            controls_count = {"XMOV": 3, "XMOVB": 2, "DSCH": 2, "DSCHB": 1}[op]
            if len(self.stack) < controls_count:
                raise ValueError(f"{op} cần các điều kiện điều khiển ST")
            controls = tuple(bool(value) for value in self.stack[-controls_count:])
            output = execute_indexed(op, args, self._memory(), self._read_effective_byte,
                                     controls, self.functional_outputs.get(i, False), act,
                                     self._operation_checkpoint)
            self.functional_outputs[i] = output
            self.accumulator = output
            self.trace[i] = (act, output)
        elif op == "NUMEB":
            if self.accumulator:
                format_value, value, destination = args
                width = format_value % 10
                count = max(1, format_value // 10)
                encoded = (value & ((1 << (width * 8)) - 1)).to_bytes(width, 'little', signed=False)
                self._memory().write_bytes(destination, encoded * count)
            self.trace[i] = (bool(self.accumulator), bool(self.accumulator))
        elif op in {"DIFU", "DIFD"}:
            current = bool(self.accumulator)
            self.accumulator, output = execute_edge(op, args, self.functional_edges, self.profile_name, current)
            self.trace[i] = (current, output)
        elif op in {"SWAPW", "SWAPD"}:
            if self.accumulator:
                width = 2 if op == "SWAPW" else 4
                count, source, destination = args
                length = width * count
                if (source.area == destination.area and source.byte != destination.byte
                        and source.byte < destination.byte + length
                        and destination.byte < source.byte + length):
                    raise ValueError(f"{op}: vùng nguồn và đích chồng một phần")
                memory = self._memory()
                memory._offset(source, length)
                memory._offset(destination, length, write=True)
                data = bytes(self._read_effective_byte(Address(source.area, source.byte + n))
                             for n in range(length))
                half = width // 2
                result = b''.join(data[n + half:n + width] + data[n:n + half]
                                  for n in range(0, length, width))
                memory.write_bytes(destination, result)
            self.trace[i] = (bool(self.accumulator), bool(self.accumulator))
        elif op in {"SETNB", "SETNW", "SETND"}:
            if self.accumulator:
                width = {"SETNB": 1, "SETNW": 2, "SETND": 4}[op]
                count, setting, destination = args
                memory = self._memory()
                memory._offset(destination, count * width, write=True)
                if isinstance(setting, Address):
                    memory._offset(setting, width)
                    value = bytes(self._read_effective_byte(Address(setting.area, setting.byte + n))
                                  for n in range(width))
                else:
                    value = setting.to_bytes(width, 'little', signed=True)
                memory.write_bytes(destination, value * count)
            self.trace[i] = (bool(self.accumulator), bool(self.accumulator))
        elif op in {"XCHGB", "XCHGW", "XCHGD"}:
            if self.accumulator:
                width = {"XCHGB": 1, "XCHGW": 2, "XCHGD": 4}[op]
                first, second = args
                if (first.area == second.area and first.byte < second.byte + width
                        and second.byte < first.byte + width):
                    raise ValueError(f"{op}: vùng trao đổi chồng nhau")
                memory = self._memory()
                memory._offset(first, width, write=True)
                memory._offset(second, width, write=True)
                first_data = bytes(self._read_effective_byte(Address(first.area, first.byte + n)) for n in range(width))
                second_data = bytes(self._read_effective_byte(Address(second.area, second.byte + n)) for n in range(width))
                memory.write_many(((first, second_data), (second, first_data)))
            self.trace[i] = (bool(self.accumulator), bool(self.accumulator))
        elif op in {"MOVE", "MOVOR"}:
            if self.accumulator:
                if op == "MOVE":
                    high, low, source, destination = args
                    value = self._read_effective_byte(source) & ((high << 4) | low)
                else:
                    source, mask, destination = args
                    value = self._read_effective_byte(source) | self._read_effective_byte(mask)
                self._memory().write(destination, value)
            self.trace[i] = (bool(self.accumulator), bool(self.accumulator))
        elif op in {"MOVB", "MOVW", "MOVD", "MOVN"}:
            if op == "MOVN":
                width, source, destination = args
            else:
                width = {"MOVB": 1, "MOVW": 2, "MOVD": 4}[op]
                source, destination = args
            if self.accumulator:
                if (width > 1 and source.area == destination.area
                        and source.byte < destination.byte + width
                        and destination.byte < source.byte + width):
                    raise ValueError(f"{op}: vùng nguồn và đích chồng nhau")
                memory = self._memory()
                memory._offset(source, width)
                memory._offset(destination, width, write=True)
                data = bytes(self._read_effective_byte(Address(source.area, source.byte + n))
                             for n in range(width))
                memory.write_bytes(destination, data)
            self.trace[i] = (bool(self.accumulator), bool(self.accumulator))
        elif op == "MOVBT":
            count, source, source_bit, destination, destination_bit = args
            act = bool(self.accumulator)
            if act:
                memory = self._memory()
                source_bytes = (source_bit + count + 7) // 8
                destination_bytes = (destination_bit + count + 7) // 8
                memory._offset(source, source_bytes)
                memory._offset(destination, destination_bytes, write=True)
                # Read the complete source first: the manual explicitly permits overlap.
                values = [bool(self._read_effective_byte(
                    Address(source.area, source.byte + (source_bit + n) // 8)) &
                    (1 << ((source_bit + n) % 8))) for n in range(count)]
                for n, value in enumerate(values):
                    bit = destination_bit + n
                    address = Address(destination.area, destination.byte + bit // 8, bit % 8)
                    memory.write_bit(address, value)
            self.trace[i] = (act, act)
        elif op in {"CTR", "CTRB", "CTRC", "CTRD"}:
            act = bool(self.accumulator)
            output = execute_counter(op, args, self._memory(), self.profile_name,
                                     self.counter_encoding, tuple(self.stack), act, self.counters)
            self.accumulator = output
            self.trace[i] = (act, output)
        elif op == "TMRC":
            act = bool(self.accumulator)
            self.accumulator = execute_tmrc(args, self._memory(), self.virtual_time_ms, act,
                                            self.variable_timers, i)
            self.trace[i] = (act, bool(self.accumulator))
        elif op in {"TMRST", "TMRSS"}:
            act = bool(self.accumulator)
            self.accumulator = execute_stopwatch(op, args, self._memory(), self.virtual_time_ms,
                                                 tuple(self.stack), act, self.stopwatch_timers, i)
            self.trace[i] = (act, bool(self.accumulator))
        elif op == "TMR":
            act = bool(self.accumulator)
            self.accumulator = execute_variable_timer(args[0], self._memory(), self.profile_name,
                                                      self.virtual_time_ms, act, self.variable_timers)
            self.trace[i] = (act, bool(self.accumulator))
        elif op in {"TMRB", "TMRBF"}:
            timer_number, preset_ms = args
            act = bool(self.accumulator)
            output = execute_fixed_timer(op, timer_number, preset_ms, self.profile_name,
                                         self.virtual_time_ms, act, self.fixed_timers)
            self.accumulator = output
            self.trace[i] = (act, output)
        elif op in {"NOP", "END1", "END2", "END3", "END"}:
            return
        else:
            raise RuntimeError(f"Lệnh chưa có bộ thực thi: {op}")

    def _memory(self):
        if self.memory is None: raise RuntimeError("Chưa khởi tạo bộ nhớ")
        return self.memory

    def _operation_checkpoint(self):
        callback = self.operation_checkpoint
        if callback is not None:
            callback()

    def _read_effective_byte(self, address):
        value = self._memory().read(Address(address.area, address.byte))
        if address.area in {"X", "F", "M"} and self.inputs:
            sampled = self.inputs.sampled.get((address.area, address.byte))
            if sampled is not None: value = sampled
        return self.forces.apply_byte(address.area, address.byte, value)

    def _write_raw(self, address, value):
        self._memory().write(address, value)

    def _clear_execution(self):
        self.accumulator = False
        self.level2_slices_last_cycle = 0
        self.level3_pc = None
        self.level3_runtime_context = None
        self.partial_cycle = False
        self.common_coil_enabled = True
        self.stack.clear()
        self.edges.clear()
        self.marks.clear()
        self.trace.clear()
        self.fixed_timers.clear()
        self.variable_timers.clear()
        self.stopwatch_timers.clear()
        self.functional_edges.clear()
        self.counters.clear()
        self.functional_outputs.clear()
