"""Spawned worker process entry; owns simulation state and publication pacing."""
from queue import Empty, Queue
from dataclasses import replace
import time
from threading import Event, Thread

from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import controller_profile, is_known_controller, memory_profile
from fls.engine.protocol import Ack, CncFixtureAck, CommandKind, MemoryPageResult, Observation
from fls.engine.session import OperationCancelled, RuntimeSession, SessionState
from fls.engine.cnc_fixture import CncFixtureSet
from fls.domain.program import CncRequest


def _observation(session, revision, observed):
    force_masks = {}
    for force in session.forces.items():
        address, value = force.address, force.value
        key = (address.area, address.byte)
        on_mask, off_mask = force_masks.get(key, (0, 0))
        mask = 1 << address.bit
        force_masks[key] = ((on_mask | mask, off_mask) if value else (on_mask, off_mask | mask))
    shown = {}
    visible = dict(observed)
    for force in session.forces.items():
        address = force.address
        byte_address = Address(address.area, address.byte)
        visible[f"{address.area}{address.byte}"] = byte_address
    for key, address in visible.items():
        raw = session.memory.read(address)
        on_mask, off_mask = force_masks.get((address.area, address.byte), (0, 0))
        effective = (raw | on_mask) & ~off_mask
        sampled = session.inputs.sampled.get((address.area, address.byte)) if session.inputs else None
        if sampled is not None:
            sampled = (sampled | on_mask) & ~off_mask
        shown[key] = (raw, effective, sampled)
    fixture = session.cnc_fixtures
    provenance = ()
    if fixture is not None:
        provenance = tuple(dict.fromkeys(
            value for value in (fixture.provenance, *(response.provenance for response in fixture.responses))
            if value))
    cnc_states = ()
    timer_states, counter_states = {}, {}
    if session.program is not None:
        states = []
        for index, instruction in enumerate(session.program.instructions):
            op, args = instruction.opcode, instruction.operands
            output = bool(session.trace.get(index, (False, False))[1])
            if op == "TMR":
                number = int(args[0])
                started = session.variable_timers.get(number)
                elapsed = max(0, session.virtual_time_ms - started) if started is not None else 0
                timer_states[f"TMR/{number}"] = (started, elapsed, output)
            elif op in {"TMRB", "TMRBF"}:
                number = int(args[0])
                _active, started, output = session.fixed_timers.get(number, (False, None, False))
                elapsed = max(0, session.virtual_time_ms - started) if started is not None else 0
                timer_states[f"{op}/{number}"] = (started, elapsed, bool(output))
            elif op == "TMRC":
                started = session.variable_timers.get(("TMRC", index))
                elapsed = max(0, session.virtual_time_ms - started) if started is not None else 0
                timer_states[f"TMRC/{index}"] = (started, elapsed, output)
            elif op in {"TMRST", "TMRSS"}:
                register = args[1]
                current = session.memory.read(register, 4, signed=True)
                started = session.stopwatch_timers.get(index, (False, None, 0))[1]
                timer_states[f"{op}/{index}"] = (started, current, output)
            elif op in {"CTR", "CTRB", "CTRC", "CTRD"}:
                if op == "CTR":
                    number = int(args[0]); address = Address("C", (number - 1) * 4 + 2); width = 2
                elif op == "CTRB":
                    number = int(args[0]); address = Address("C", 5000 + (number - 1) * 2); width = 2
                else:
                    number, address = int(args[0]), args[1]
                    width = 2 if op == "CTRC" else 4
                current = session.memory.read(address, width)
                key = number if op in {"CTR", "CTRB"} else (op, number)
                _previous, done = session.counters.get(key, (False, False))
                counter_states[f"{op}/{number}"] = (current, bool(done))
        for index in sorted(set(session.cnc_pending) | set(session.cnc_completed)):
            instruction = session.program.instructions[index]
            state = "pending" if index in session.cnc_pending else "completed"
            pending = session.cnc_pending.get(index)
            fixture_revision = pending.fixture_revision if state == "pending" and isinstance(pending, CncRequest) else (
                fixture.revision if fixture is not None else 0)
            states.append((f"{instruction.opcode}/{instruction.sub_id}", state, fixture_revision))
        cnc_states = tuple(states)
    return Observation(revision, session.state.value, session.virtual_time_ms,
        session.virtual_time_ms // session.cycle_ms, shown,
        tuple((str(force.address), force.value) for force in session.forces.items()),
        tuple((str(address), writer) for address, writer in session.latest_writer.items()),
        session.fault,
        trace=tuple((index, condition, output) for index, (condition, output) in session.trace.items()),
        marks=tuple(session.marks.items()),
        displayed_messages=tuple((address, session.program.message_context[address].text
                                  if address in session.program.message_context else '')
                                 for address in session.displayed_messages),
        cnc_fixture_revision=fixture.revision if fixture is not None else None,
        cnc_fixture_provenance=provenance,
        cnc_results=session.cnc_results,
        cnc_states=cnc_states,
        cnc_fixture_options=tuple(sorted(fixture.options)) if fixture is not None else (),
        partial_cycle=session.partial_cycle,
        timer_states=tuple((name, started, current, output)
                           for name, (started, current, output) in sorted(timer_states.items())),
        counter_states=tuple((name, current, done)
                             for name, (current, done) in sorted(counter_states.items())))


def _publish(frames, frame):
    try:
        while True:
            frames.get_nowait()
    except Empty:
        pass
    frames.put(frame)


def worker_main(commands, acknowledgements, frames) -> None:
    ready_commands = Queue()
    stop_reader = Event()
    cancel_large_operation = Event()

    def receive_commands():
        while not stop_reader.is_set():
            try:
                incoming = commands.get(timeout=0.02)
            except Empty:
                continue
            if incoming.kind in {CommandKind.STOP, CommandKind.RESET, CommandKind.SHUTDOWN}:
                cancel_large_operation.set()
            ready_commands.put(incoming)

    reader = Thread(target=receive_commands, name="fls-command-reader", daemon=True)
    reader.start()
    profile = memory_profile("D")
    memory = MemoryStore(profile.areas)
    session = RuntimeSession(memory=memory)
    def operation_checkpoint():
        if cancel_large_operation.is_set():
            raise OperationCancelled("Large Ladder data operation cancelled by worker command")
    session.operation_checkpoint = operation_checkpoint
    revision, last_id = 0, 0
    observed = (("X0", Address("X", 0)), ("Y0", Address("Y", 0)),
                ("R0", Address("R", 0)))
    continuous = False
    next_scan_at = 0.0
    last_published = 0.0
    running = True
    while running:
        try:
            timeout = max(0.0, min(0.01, next_scan_at - time.monotonic())) if continuous else 0.01
            command = ready_commands.get(timeout=timeout)
        except Empty:
            if not continuous or session.program is None:
                continue
            try:
                session.run(1)
            except Exception:
                continuous = False
            else:
                # RuntimeSession.run() always returns at a scan boundary in
                # PAUSED state. Continuous mode is owned by this worker loop,
                # so restore RUNNING for the next scan instead of treating
                # that normal boundary state as a request to stop.
                session.state = SessionState.RUNNING
            now = time.monotonic()
            period = session.wall_clock_period_seconds
            next_scan_at = now if period == 0 else max(next_scan_at + period, now)
            if not continuous or now - last_published >= 0.05:
                _publish(frames, _observation(session, revision, observed))
                last_published = now
            continue

        if command.protocol_version != 1 or command.command_id <= last_id:
            acknowledgements.put(Ack(command.command_id, False, "Lệnh cũ hoặc phiên bản giao thức không hợp lệ.", revision))
            continue
        last_id = command.command_id
        if command.expected_session_revision != revision and command.kind not in {CommandKind.VALIDATE, CommandKind.SHUTDOWN}:
            acknowledgements.put(Ack(command.command_id, False, "Phiên mô phỏng đã thay đổi; hãy thử lại.", revision))
            continue
        result, accepted, message = None, True, ""
        try:
            kind = command.kind
            if kind is CommandKind.VALIDATE:
                result = compile_source(command.payload.get("source", ""), profile_context=command.payload.get("profile"),
                                        message_context=command.payload.get("messages"),
                                        cnc_fixtures=command.payload.get("cnc_fixtures"))
            elif kind is CommandKind.LOAD:
                candidate_config = replace(session.config, pacing=command.payload.get("pacing", "real"))
                context = command.payload.get("profile")
                target_name = "D"
                target_profile = memory_profile("D")
                if context is not None:
                    target_profile = controller_profile(context.controller_type)
                    if target_profile is None:
                        if not is_known_controller(context.controller_type):
                            raise ValueError(f"Không nhận diện profile PMC: {context.controller_type or '(thiếu)'}")
                        # Controller-only metadata (for example "0I-F") does not
                        # identify memory capacity; keep the Memory-D default.
                        target_profile = memory_profile("D")
                    target_name = target_profile.name
                result = compile_source(command.payload.get("source", ""), profile_context=context,
                                        message_context=command.payload.get("messages"),
                                        cnc_fixtures=command.payload.get("cnc_fixtures"))
                if not result.valid:
                    raise ValueError("Nguồn có lỗi; không nạp chương trình.")
                candidate_memory = MemoryStore(target_profile.areas)
                for patch in command.payload.get("seed_patches", ()):
                    candidate_memory.write_bytes(Address(patch.area, patch.start), patch.data)
                session.load(result.program, candidate_memory, profile_name=target_profile.name,
                             cnc_fixtures=command.payload.get("cnc_fixtures"))
                session.config = candidate_config
                memory, profile = candidate_memory, target_profile
                addresses = {("X", 0), ("Y", 0), ("R", 0)}
                for instruction in result.program.instructions:
                    for operand in instruction.operands:
                        if isinstance(operand, Address):
                            addresses.add((operand.area, operand.byte))
                observed = tuple((f"{area}{byte}", Address(area, byte))
                                 for area, byte in sorted(addresses))
                revision += 1
                continuous = False
            elif kind is CommandKind.RUN:
                if command.payload.get("continuous", False):
                    continuous = True
                    session.state = SessionState.RUNNING
                    next_scan_at = time.monotonic()
                else:
                    session.run(int(command.payload.get("cycles", 1)))
            elif kind is CommandKind.PAUSE:
                continuous = False
                if session.state is SessionState.RUNNING:
                    session.state = SessionState.PAUSED
            elif kind is CommandKind.STOP:
                continuous = False
                session.stop()
            elif kind is CommandKind.RESET:
                continuous = False
                session.reset()
                revision += 1
            elif kind is CommandKind.SET_CNC_FIXTURE:
                fixture = command.payload.get("fixture")
                if not isinstance(fixture, CncFixtureSet):
                    raise ValueError("SetCncFixture requires a typed CncFixtureSet")
                current = session.cnc_fixtures
                if current is not None and fixture.revision <= current.revision:
                    raise ValueError("Stale CNC fixture revision")
                if session.program is not None:
                    required = {"display" if ins.opcode == "DISPB" else
                                "external-input" if ins.opcode == "EXIN" else
                                "axis-control" if ins.opcode == "AXCTL" else
                                "position" if ins.opcode in {"PSGNL", "PSGN2"} else "window"
                                for ins in session.program.instructions
                                if ins.opcode in {"DISPB", "EXIN", "WINDR", "WINDW", "AXCTL", "PSGNL", "PSGN2"}}
                    if not required.issubset(fixture.options):
                        raise ValueError("Updated CNC fixture is missing options: " +
                                         ", ".join(sorted(required - set(fixture.options))))
                # A configuration revision invalidates delayed responses submitted by
                # the previous fixture; completed handshakes remain latched.
                session.cnc_pending.clear()
                session.cnc_fixtures = fixture
                revision += 1
                result = CncFixtureAck(fixture.revision)
            elif kind is CommandKind.SET_INPUT:
                session.set_input(Address.parse(command.payload["address"], bit_required=True), bool(command.payload["value"]))
            elif kind is CommandKind.PRESS_INPUT:
                session.press_input(Address.parse(command.payload["address"], bit_required=True),
                                    str(command.payload["token"]))
            elif kind is CommandKind.RELEASE_INPUT:
                session.release_input(str(command.payload["token"]))
            elif kind is CommandKind.SET_FORCE:
                session.set_force(Address.parse(command.payload["address"], bit_required=True), bool(command.payload["value"]), command.command_id)
            elif kind is CommandKind.RELEASE_FORCE:
                session.forces.release(Address.parse(command.payload["address"], bit_required=True))
            elif kind is CommandKind.RELEASE_ALL_FORCES:
                session.forces.release_all()
            elif kind is CommandKind.SCHEDULE_PULSE:
                session.schedule_pulse(Address.parse(command.payload["address"], bit_required=True),
                    int(command.payload["start_cycle"]), int(command.payload["duration_cycles"]))
            elif kind is CommandKind.READ_MEMORY:
                area = str(command.payload["area"]).upper()
                start, count = int(command.payload["start"]), int(command.payload["count"])
                if not 1 <= count <= 256:
                    raise ValueError("Memory page size must be between 1 and 256 bytes")
                raw = memory.snapshot_bytes(area, start, count)
                masks = {}
                for force in session.forces.items():
                    address = force.address
                    key = (address.area, address.byte)
                    on_mask, off_mask = masks.get(key, (0, 0))
                    bit_mask = 1 << address.bit
                    masks[key] = ((on_mask | bit_mask, off_mask) if force.value
                                  else (on_mask, off_mask | bit_mask))
                values = []
                for offset, value in enumerate(raw):
                    byte = start + offset
                    on_mask, off_mask = masks.get((area, byte), (0, 0))
                    effective = (value | on_mask) & ~off_mask
                    sampled = session.inputs.sampled.get((area, byte)) if session.inputs else None
                    if sampled is not None:
                        sampled = (sampled | on_mask) & ~off_mask
                    values.append((value, effective, sampled))
                result = MemoryPageResult(area, start, tuple(values))
            elif kind is CommandKind.WRITE_MEMORY:
                address = Address.parse(command.payload["address"])
                width = int(command.payload.get("width", 1))
                value = int(command.payload["value"])
                signed = command.payload.get("signed", False)
                if not isinstance(signed, bool):
                    raise ValueError("signed must be a boolean")
                session.write_memory(address, value, width, signed=signed)
            elif kind is CommandKind.SHUTDOWN:
                continuous = False
                running = False
                stop_reader.set()
            else:
                raise ValueError("Loại lệnh chưa hỗ trợ.")
        except Exception as exc:
            accepted, message = False, str(exc)
        acknowledgements.put(Ack(command.command_id, accepted, message, revision, result))
        if command.kind in {CommandKind.STOP, CommandKind.RESET, CommandKind.SHUTDOWN}:
            cancel_large_operation.clear()

        if command.kind is CommandKind.VALIDATE and result is not None:
            pass
        publish_now = (not continuous or command.kind in {
            CommandKind.LOAD, CommandKind.RUN, CommandKind.PAUSE,
            CommandKind.STOP, CommandKind.RESET, CommandKind.SET_CNC_FIXTURE,
            CommandKind.SHUTDOWN})
        if session.program and (publish_now or session.fault):
            _publish(frames, _observation(session, revision, observed))
            last_published = time.monotonic()
