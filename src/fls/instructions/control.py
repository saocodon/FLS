"""Static control-flow indices for Chapter 4.12 label and case operations."""
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ControlIndex:
    label_targets: dict[tuple[int | None, int], int]
    instruction_scopes: tuple[int | None, ...]
    case_targets: dict[int, tuple[tuple[int, ...], int]]
    jump_end_targets: dict[int, int]
    common_end_targets: dict[int, int]


def build_control_index(instructions) -> ControlIndex:
    labels: dict[tuple[int | None, int], int] = {}
    scopes: list[int | None] = []
    cases: dict[int, tuple[tuple[int, ...], int]] = {}
    jump_ends: dict[int, int] = {}
    common_ends: dict[int, int] = {}
    scope = None
    open_cases: list[int] = []
    open_jumps: list[int] = []
    open_common: list[int] = []
    for index, instruction in enumerate(instructions):
        if instruction.opcode == "SP":
            scope = instruction.operands[0].byte
        scopes.append(scope)
        if instruction.opcode == "LBL":
            labels[(scope, instruction.operands[0].byte)] = index
        elif instruction.opcode == "CS":
            open_cases.append(index)
        elif instruction.opcode == "CM" and open_cases:
            case_index = open_cases[-1]
            selected, _end = cases.get(case_index, ((), -1))
            cases[case_index] = (selected + (instruction.operands[0].byte,), -1)
        elif instruction.opcode == "CE" and open_cases:
            case_index = open_cases.pop()
            selected, _ = cases.get(case_index, ((), -1))
            cases[case_index] = (selected, index)
        elif instruction.opcode == "JMP":
            open_jumps.append(index)
        elif instruction.opcode == "JMPE" and open_jumps:
            jump_ends[open_jumps.pop()] = index
        elif instruction.opcode == "COM":
            open_common.append(index)
        elif instruction.opcode == "COME" and open_common:
            common_ends[open_common.pop()] = index
        if instruction.opcode == "SPE":
            scope = None
    return ControlIndex(labels, tuple(scopes), cases, jump_ends, common_ends)
