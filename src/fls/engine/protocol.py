"""Versioned, picklable worker command and result messages."""
from dataclasses import dataclass
from enum import StrEnum
from queue import Full
from typing import Any


PROTOCOL_VERSION = 1


class CommandKind(StrEnum):
    VALIDATE = "Validate"
    LOAD = "Load"
    RUN = "Run"
    PAUSE = "Pause"
    STOP = "Stop"
    RESET = "Reset"
    SET_INPUT = "SetInput"
    PRESS_INPUT = "PressInput"
    RELEASE_INPUT = "ReleaseInput"
    SET_FORCE = "SetForce"
    RELEASE_FORCE = "ReleaseForce"
    RELEASE_ALL_FORCES = "ReleaseAllForces"
    SCHEDULE_PULSE = "SchedulePulse"
    READ_MEMORY = "ReadMemory"
    WRITE_MEMORY = "WriteMemory"
    SET_CNC_FIXTURE = "SetCncFixture"
    SHUTDOWN = "Shutdown"


@dataclass(frozen=True, slots=True)
class Command:
    command_id: int
    kind: CommandKind
    payload: dict[str, Any]
    expected_session_revision: int = 0
    protocol_version: int = PROTOCOL_VERSION


@dataclass(frozen=True, slots=True)
class Ack:
    command_id: int
    accepted: bool
    message: str = ""
    session_revision: int = 0
    result: Any = None
    protocol_version: int = PROTOCOL_VERSION


@dataclass(frozen=True, slots=True)
class CncFixtureAck:
    fixture_revision: int


@dataclass(frozen=True, slots=True)
class MemoryPageResult:
    area: str
    start: int
    values: tuple[tuple[int, int, int | None], ...]


@dataclass(frozen=True, slots=True)
class Observation:
    session_revision: int
    state: str
    virtual_time_ms: int
    cycle: int
    values: dict[str, tuple[int, int, int | None]]
    forces: tuple[tuple[str, bool], ...]
    latest_writer: tuple[tuple[str, int], ...]
    fault: str | None = None
    protocol_version: int = PROTOCOL_VERSION
    trace: tuple[tuple[int, bool, bool], ...] = ()
    marks: tuple[tuple[int, str], ...] = ()
    displayed_messages: tuple[tuple[str, str], ...] = ()
    cnc_fixture_revision: int | None = None
    cnc_fixture_provenance: tuple[str, ...] = ()
    cnc_results: tuple[tuple[str, str, int, bytes], ...] = ()
    cnc_states: tuple[tuple[str, str, int], ...] = ()
    cnc_fixture_options: tuple[str, ...] = ()
    partial_cycle: bool = False
    timer_states: tuple[tuple[str, int | None, int, bool], ...] = ()
    counter_states: tuple[tuple[str, int | None, bool], ...] = ()


def enqueue_command(queue, command: Command) -> bool:
    """Submit without blocking the UI; return False when the bounded queue is full."""
    try:
        queue.put_nowait(command)
    except Full:
        return False
    return True


def observation_is_current(observation: Observation, session_revision: int) -> bool:
    return (observation.protocol_version == PROTOCOL_VERSION and
            observation.session_revision == session_revision)
