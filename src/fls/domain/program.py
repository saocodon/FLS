"""Immutable source and compiled-program structures."""
from __future__ import annotations
from dataclasses import dataclass, field
from hashlib import sha256
from typing import TYPE_CHECKING, Mapping
import re
from .addresses import Address
from .diagnostics import SourceSpan
from .immutable import FrozenMapping

if TYPE_CHECKING:
    from .fanuc_document import MessageEntry, ProfileMetadata


@dataclass(frozen=True, slots=True)
class SourceDocument:
    text: str
    path: str | None = None
    edit_revision: int = 0
    saved_revision: int = 0

    def __post_init__(self) -> None:
        if self.edit_revision < 0 or self.saved_revision < 0:
            raise ValueError("Source revisions cannot be negative")

    @property
    def dirty(self) -> bool:
        return self.edit_revision != self.saved_revision


@dataclass(frozen=True, slots=True)
class FunctionalBlockContinuation:
    """A functional SUB block and all source rows consumed by its schema."""
    sub_id: int
    span: SourceSpan
    source_lines: tuple[str, ...]
    network_id: str | None = None


@dataclass(frozen=True, slots=True)
class CncRequest:
    """A pending deterministic CNC operation tied to one fixture revision."""
    sub_id: int
    instruction_index: int
    fixture_revision: int
    function_code: int | None
    request: bytes
    route: tuple[int, ...]
    submitted_cycle: int
    due_cycle: int
    provenance: str

    def __post_init__(self) -> None:
        if self.sub_id not in {41, 42, 50, 51, 52, 53, 63}:
            raise ValueError("Unknown CNC request SUB ID")
        if min(self.instruction_index, self.fixture_revision, self.submitted_cycle, self.due_cycle) < 0:
            raise ValueError("CNC request indexes, revision and cycles cannot be negative")
        if self.due_cycle < self.submitted_cycle:
            raise ValueError("CNC request due cycle precedes submission")
        if not isinstance(self.request, bytes) or not self.route or not self.provenance.strip():
            raise ValueError("CNC request needs bytes, a route and provenance")


@dataclass(frozen=True, slots=True)
class NetworkSource:
    """Stable, source-preserving identity for one numbered Ladder network."""
    network_id: str
    number: int | None
    span: SourceSpan
    source_lines: tuple[str, ...]
    comment: str = ""
    blocks: tuple[FunctionalBlockContinuation, ...] = ()
    original_bytes: bytes | None = None

    def __post_init__(self) -> None:
        if not self.network_id:
            raise ValueError("Network identity cannot be empty")
        if not self.source_lines:
            raise ValueError("A network must retain at least one source line")


@dataclass(frozen=True, slots=True)
class NetworkEdit:
    """One validated, network-scoped source edit suitable for undo/redo."""
    network_id: str
    before: str
    after: str
    after_network_id: str | None = None

    def __post_init__(self) -> None:
        if not self.network_id:
            raise ValueError("Network edit requires a stable network identity")
        if not self.after:
            raise ValueError("Network edit cannot replace a network with empty text")


class NetworkEditHistory:
    """Transactional source editor with stable network IDs and bounded history.

    The caller supplies the compiler as validator. Text outside the selected
    network is spliced byte-for-character unchanged, and failed edits never
    enter the undo stack.
    """
    _header = re.compile(r"^\s*(N\d+)\s*:", re.IGNORECASE)

    def __init__(self, source: str = "", *, limit: int = 100):
        if limit < 1:
            raise ValueError("Edit history limit must be positive")
        self.source = source
        self.limit = limit
        self.undo_stack: list[NetworkEdit] = []
        self.redo_stack: list[NetworkEdit] = []

    @classmethod
    def _ranges(cls, source: str) -> dict[str, tuple[int, int]]:
        lines = source.splitlines(keepends=True)
        offsets, cursor = [], 0
        for line in lines:
            match = cls._header.match(line.rstrip("\r\n"))
            if match:
                offsets.append((match.group(1).upper(), cursor))
            cursor += len(line)
        ranges = {}
        for index, (identity, start) in enumerate(offsets):
            end = offsets[index + 1][1] if index + 1 < len(offsets) else len(source)
            if identity in ranges:
                raise ValueError(f"Duplicate network identity {identity}")
            ranges[identity] = (start, end)
        return ranges

    @property
    def can_undo(self) -> bool:
        return bool(self.undo_stack)

    @property
    def can_redo(self) -> bool:
        return bool(self.redo_stack)

    def commit_source(self, candidate: str, validate) -> bool:
        """Record an editor draft only when exactly one numbered network changed."""
        if candidate == self.source:
            return False
        old_ranges, new_ranges = self._ranges(self.source), self._ranges(candidate)
        if list(old_ranges) != list(new_ranges):
            return False
        if old_ranges:
            if self.source[:old_ranges[next(iter(old_ranges))][0]] != candidate[:new_ranges[next(iter(new_ranges))][0]]:
                return False
        elif candidate != self.source:
            return False
        changed = [identity for identity in old_ranges
                   if self.source[slice(*old_ranges[identity])] != candidate[slice(*new_ranges[identity])]]
        if len(changed) != 1:
            return False
        identity = changed[0]
        replacement = candidate[slice(*new_ranges[identity])]
        self.replace(identity, replacement, validate)
        return True

    def replace(self, network_id: str, replacement: str, validate) -> str:
        identity = network_id.upper()
        ranges = self._ranges(self.source)
        if identity not in ranges:
            raise KeyError(identity)
        start, end = ranges[identity]
        before = self.source[start:end]
        headers = [match.group(1).upper() for line in replacement.splitlines()
                   if (match := self._header.match(line))]
        if headers != [identity]:
            raise ValueError("Replacement must retain exactly the selected network ID")
        if before.endswith(("\n", "\r")) and not replacement.endswith(("\n", "\r")):
            replacement += "\n"
        candidate = self.source[:start] + replacement + self.source[end:]
        if not validate(candidate):
            raise ValueError("Network edit failed compile validation")
        edit = NetworkEdit(identity, before, replacement)
        self.source = candidate
        self.undo_stack.append(edit)
        del self.undo_stack[:-self.limit]
        self.redo_stack.clear()
        return self.source

    def copy_network(self, network_id: str) -> str:
        ranges = self._ranges(self.source)
        start, end = ranges[network_id.upper()]
        return self.source[start:end]

    def paste_copy(self, after_network_id: str, new_network_id: str, content: str, validate) -> str:
        target = after_network_id.upper()
        new_identity = new_network_id.upper()
        if not re.fullmatch(r"N\d+", new_identity):
            raise ValueError("Pasted network identity must look like N123")
        ranges = self._ranges(self.source)
        if target not in ranges or new_identity in ranges:
            raise ValueError("Paste target must exist and new network identity must be unique")
        lines = content.splitlines(keepends=True)
        if not lines or not self._header.match(lines[0].rstrip("\r\n")):
            raise ValueError("Copied network has no numbered header")
        lines[0] = self._header.sub(new_identity + ":", lines[0], count=1)
        replacement = "".join(lines)
        if not replacement.endswith(("\n", "\r")):
            replacement += "\n"
        _start, end = ranges[target]
        candidate = self.source[:end] + replacement + self.source[end:]
        if not validate(candidate):
            raise ValueError("Pasted network failed compile validation")
        edit = NetworkEdit(new_identity, "", replacement, target)
        self.source = candidate
        self.undo_stack.append(edit)
        del self.undo_stack[:-self.limit]
        self.redo_stack.clear()
        return self.source

    def undo(self) -> str:
        if not self.undo_stack:
            return self.source
        edit = self.undo_stack.pop()
        ranges = self._ranges(self.source)
        start, end = ranges[edit.network_id]
        self.source = self.source[:start] + edit.before + self.source[end:]
        self.redo_stack.append(edit)
        return self.source

    def redo(self) -> str:
        if not self.redo_stack:
            return self.source
        edit = self.redo_stack.pop()
        if edit.before:
            ranges = self._ranges(self.source)
            start, end = ranges[edit.network_id]
            self.source = self.source[:start] + edit.after + self.source[end:]
        else:
            ranges = self._ranges(self.source)
            if edit.after_network_id not in ranges:
                raise ValueError("Cannot redo paste because its anchor network was removed")
            target_end = ranges[edit.after_network_id][1]
            self.source = self.source[:target_end] + edit.after + self.source[target_end:]
        self.undo_stack.append(edit)
        return self.source


@dataclass(frozen=True, slots=True)
class Instruction:
    opcode: str
    operands: tuple[Address | int | str, ...]
    span: SourceSpan
    source_lines: tuple[str, ...] = ()
    sub_id: int | None = None


@dataclass(frozen=True, slots=True)
class ControlFlowTarget:
    source_instruction: int
    target_instruction: int
    kind: str
    scope_id: str

    def __post_init__(self) -> None:
        if self.source_instruction < 0 or self.target_instruction < 0:
            raise ValueError("Control-flow instruction indexes cannot be negative")
        if self.kind not in {"jump", "call", "return", "level-end", "case"}:
            raise ValueError(f"Unknown control-flow edge kind: {self.kind}")
        if not self.scope_id:
            raise ValueError("Control-flow target requires a scope identity")


@dataclass(frozen=True, slots=True)
class CompiledProgram:
    source: str
    instructions: tuple[Instruction, ...]
    networks: tuple[NetworkSource, ...] = ()
    profile_context: ProfileMetadata | None = None
    message_context: Mapping[str, MessageEntry] = field(default_factory=dict)
    source_revision: int = 0
    load_revision: int = 0
    control_flow: tuple[ControlFlowTarget, ...] = ()
    digest: str = field(init=False)

    def __post_init__(self) -> None:
        if self.source_revision < 0 or self.load_revision < 0:
            raise ValueError("Program revisions cannot be negative")
        object.__setattr__(self, "digest", sha256(self.source.encode("utf-8")).hexdigest())
        object.__setattr__(self, "message_context", FrozenMapping(self.message_context))


@dataclass(frozen=True, slots=True)
class LadderNode:
    node_id: str
    kind: str
    instruction_index: int
    label: str
    address: Address | None
    span: SourceSpan
    rung: int


@dataclass(frozen=True, slots=True)
class LadderGraph:
    nodes: tuple[LadderNode, ...]


@dataclass(frozen=True, slots=True)
class CompileResult:
    program: CompiledProgram | None
    graph: LadderGraph | None
    diagnostics: tuple[object, ...]

    @property
    def valid(self) -> bool:
        return self.program is not None
