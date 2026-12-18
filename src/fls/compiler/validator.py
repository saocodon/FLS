"""Transactional compile validation; unsupported SUBs are never NOP fallback."""
import re
from fls.compiler.parser import parse
from fls.domain.diagnostics import Diagnostic, Severity
from fls.domain.program import CompiledProgram, CompileResult, LadderGraph, LadderNode, ControlFlowTarget
from fls.instructions.control import build_control_index
from fls.domain.addresses import Address
from fls.instructions.registry import HIEN_FORM_SCHEMAS
from fls.domain.profile import controller_profile, is_known_controller, is_legacy_controller


def compile_source(source: str, *, profile_context=None, message_context=None,
                  cnc_fixtures=None) -> CompileResult:
    try:
        instructions, diagnostics = parse(source)
    except (ValueError, UnicodeError) as exc:
        return CompileResult(None, None, (Diagnostic("SOURCE_LIMIT", Severity.ERROR, str(exc)),))
    positions = {name: [i for i, ins in enumerate(instructions) if ins.opcode == name]
                 for name in ("END1", "END2", "END3", "END")}
    # Full-options files carry a concrete PMC model. Validate every parsed
    # address against that model before producing a loadable program; source
    # entered without a profile keeps the documented Memory-D default at load.
    if profile_context is not None:
        controller = (getattr(profile_context, "controller_type", None) or "").upper()
        profile = controller_profile(controller)
        if profile is None:
            if not is_known_controller(controller):
                diagnostics += (Diagnostic("PROFILE_UNRECOGNIZED", Severity.ERROR,
                    f"Không nhận diện được profile PMC: {controller or '(thiếu)' }", None, "2.1.6", 54),)
        else:
            for instruction in instructions:
                for operand in instruction.operands:
                    if not isinstance(operand, Address):
                        continue
                    area = profile.areas.get(operand.area)
                    if area is None or not area.contains(operand.byte):
                        diagnostics += (Diagnostic("PROFILE_ADDRESS_RANGE", Severity.ERROR,
                            f"Địa chỉ {operand} không thuộc vùng PMC Memory-{profile.name} của profile đã chọn.",
                            instruction.span, "2.1.6", 54),)
        # A controller-only metadata value is useful for option checks, but
        # does not identify PMC memory capacity. Do not guess A/B/C/D bounds.
    if cnc_fixtures is not None:
        required_cnc_options = {41: ("display", "4.11.1", 483),
                                42: ("external-input", "4.11.2", 494),
                                50: ("position", "4.11.7", 512),
                                51: ("window", "4.11.3", 499),
                                52: ("window", "4.11.4", 501),
                                53: ("axis-control", "4.11.5", 503),
                                63: ("position", "4.11.6", 509)}
        for instruction in instructions:
            option_data = required_cnc_options.get(instruction.sub_id)
            if option_data is not None and option_data[0] not in cnc_fixtures.options:
                option, section, page = option_data
                diagnostics += (Diagnostic("CNC_FIXTURE_OPTION_MISSING", Severity.ERROR,
                    f"SUB {instruction.sub_id} cần CNC fixture option '{option}'.",
                    instruction.span, section, page),)
    sub_form_schemas = {item["sub_id"]: item for item in HIEN_FORM_SCHEMAS if item["kind"] == "sub"}
    direct_form_schemas = {item["mnemonic"]: item for item in HIEN_FORM_SCHEMAS if item["kind"] == "direct"}
    for instruction in instructions:
        schema = (sub_form_schemas.get(instruction.sub_id) if instruction.sub_id is not None
                  else direct_form_schemas.get(instruction.opcode))
        if schema is None:
            continue
        arity = schema["arity"]
        minimum = arity["minimum"] if isinstance(arity, dict) else arity
        maximum = arity["maximum"] if isinstance(arity, dict) else arity
        count = len(instruction.operands)
        if not minimum <= count <= maximum:
            diagnostics += (Diagnostic("HIEN_SCHEMA_ARITY", Severity.ERROR,
                f"{schema['mnemonic']} expects {minimum}..{maximum} operands; parsed {count}.",
                instruction.span, schema["manual"]["section"], schema["manual"]["pages"][0]),)
        elif instruction.sub_id == 27 and count != 4 + instruction.operands[1]:
            diagnostics += (Diagnostic("HIEN_SCHEMA_TABLE_COUNT", Severity.ERROR,
                "CODB requires exactly the declared number of conversion-table rows.",
                instruction.span, schema["manual"]["section"], schema["manual"]["pages"][0]),)
    legacy_ends = (profile_context is not None and
                   is_legacy_controller(getattr(profile_context, "controller_type", None)))
    required_ends = ("END1", "END2") if legacy_ends else ("END1", "END2", "END")
    for name, code, page in (("END1", "MISSING_END1", 532), ("END2", "MISSING_END2", 533), ("END", "MISSING_END", 534)):
        if name in required_ends and len(positions[name]) != 1:
            diagnostics += (Diagnostic(code, Severity.ERROR, f"Chương trình cần đúng một SUB tương ứng với {name}.",
                                       instructions[0].span if instructions else None, "4.12", page),)
    if legacy_ends:
        # Legacy PMC ladders terminate with END1/END2; SUB 64 END is optional.
        if len(positions["END1"]) == 1 and len(positions["END2"]) == 1:
            end1, end2 = positions["END1"][0], positions["END2"][0]
            if not end1 < end2 or end2 != len(instructions) - 1:
                diagnostics += (Diagnostic("INVALID_END_ORDER", Severity.ERROR,
                    "Thứ tự kết thúc phải là END1 rồi END2 ở cuối chương trình.",
                    instructions[end2].span, "4.12", 532),)
        end3s = positions["END3"]
        if len(end3s) > 1:
            diagnostics += (Diagnostic("END3_ORDER", Severity.ERROR,
                "END3 chỉ được xuất hiện tối đa một lần.",
                instructions[end3s[1]].span, "4.12.14", 533),)
    elif all(len(positions[name]) == 1 for name in ("END1", "END2", "END")):
        end1, end2, end = (positions[name][0] for name in ("END1", "END2", "END"))
        if not end1 < end2 < end or end != len(instructions) - 1:
            diagnostics += (Diagnostic("INVALID_END_ORDER", Severity.ERROR,
                "Thứ tự kết thúc phải là END1, END2 rồi END ở cuối chương trình.",
                instructions[end].span if end < len(instructions) else None, "4.12", 532),)
        end3s = positions["END3"]
        if len(end3s) > 1 or (end3s and not end2 < end3s[0] < end):
            diagnostic_index = end3s[0] if end3s else end
            diagnostics += (Diagnostic("END3_ORDER", Severity.ERROR,
                "END3 chỉ được xuất hiện tối đa một lần giữa END2 và END.",
                instructions[diagnostic_index].span, "4.12.14", 533),)
    open_com = None
    open_jump = None
    for index, ins in enumerate(instructions):
        if ins.opcode == "COM":
            if open_com is not None or open_jump is not None:
                diagnostics += (Diagnostic("NESTED_COM_JMP", Severity.ERROR,
                    "COM/JMP control regions may not be nested or crossed.", ins.span, "4.12.1", 518),)
            open_com = index
        elif ins.opcode == "COME":
            if open_com is None:
                diagnostics += (Diagnostic("UNMATCHED_COME", Severity.ERROR,
                    "COME has no preceding COM region.", ins.span, "4.12.2", 519),)
            else:
                open_com = None
        elif ins.opcode == "JMP":
            if open_jump is not None or open_com is not None:
                diagnostics += (Diagnostic("NESTED_COM_JMP", Severity.ERROR,
                    "COM/JMP control regions may not be nested or crossed.", ins.span, "4.12.3", 521),)
            open_jump = index
        elif ins.opcode == "JMPE":
            if open_jump is None:
                diagnostics += (Diagnostic("UNMATCHED_JMPE", Severity.ERROR,
                    "JMPE has no preceding JMP region.", ins.span, "4.12.4", 523),)
            else:
                open_jump = None
    if open_com is not None:
        diagnostics += (Diagnostic("COM_FUNCTION_MISSING", Severity.ERROR,
            "COM requires a closing COME instruction.", instructions[open_com].span, "4.12.1", 518),)
    if open_jump is not None:
        diagnostics += (Diagnostic("JUMP_FUNCTION_MISSING", Severity.ERROR,
            "JMP requires a closing JMPE instruction.", instructions[open_jump].span, "4.12.3", 521),)
    timer_ids = set()
    variable_timer_ids = set()
    counter_ids = set()
    fixed_counter_ids = set()
    edge_ids = set()
    for index, ins in enumerate(instructions):
        if ins.opcode in {"CTRB", "CTRC", "CTRD"}:
            if ins.operands[0] in fixed_counter_ids:
                diagnostics += (Diagnostic("DUPLICATE_COUNTER", Severity.ERROR,
                    f"Số counter {ins.opcode} bị dùng trùng.", ins.span, "4.4", 262),)
            fixed_counter_ids.add(ins.operands[0])
            if index + 1 >= len(instructions) or instructions[index + 1].opcode != "WRT":
                diagnostics += (Diagnostic("COUNTER_OUTPUT_REQUIRED", Severity.ERROR,
                    f"{ins.opcode} phải nối WRT cho ngõ ra W1.", ins.span, "4.4", 262),)
        if ins.opcode in {"TMRC", "TMRST", "TMRSS"} and (index + 1 >= len(instructions) or instructions[index + 1].opcode != "WRT"):
            diagnostics += (Diagnostic("TIMER_OUTPUT_REQUIRED", Severity.ERROR,
                f"{ins.opcode} phải nối WRT cho ngõ ra W1.", ins.span, "4.3.5", 254),)
        if ins.opcode == "CTR":
            number = ins.operands[0]
            if number in counter_ids:
                diagnostics += (Diagnostic("DUPLICATE_COUNTER", Severity.ERROR,
                    f"Số counter {number} bị dùng trùng bởi CTR.", ins.span, "4.4.1", 258),)
            counter_ids.add(number)
            if index + 1 >= len(instructions) or instructions[index + 1].opcode != "WRT":
                diagnostics += (Diagnostic("COUNTER_OUTPUT_REQUIRED", Severity.ERROR,
                    "CTR phải nối WRT cho ngõ ra W1.", ins.span, "4.4.1", 258),)
        if ins.opcode == "DEC":
            address, specification = ins.operands
            if (not hasattr(address, "area") or address.bit is not None or specification < 0
                    or specification // 100 > 99 or specification % 100 not in {1, 10, 11}):
                diagnostics += (Diagnostic("DEC_OPERANDS", Severity.ERROR,
                    "DEC cần địa chỉ byte và mã gồm số 00–99 cùng chế độ 01, 10 hoặc 11.", ins.span, "4.9.5", 432),)
        if ins.opcode in {"DIFU", "DIFD"}:
            if ins.operands[0] in edge_ids:
                diagnostics += (Diagnostic("DUPLICATE_EDGE", Severity.ERROR,
                    f"Số cạnh {ins.operands[0]} bị dùng trùng bởi DIFU/DIFD.", ins.span, "4.8", 348),)
            edge_ids.add(ins.operands[0])
        if ins.opcode == "TMR":
            number = ins.operands[0]
            if number in variable_timer_ids:
                diagnostics += (Diagnostic("DUPLICATE_TIMER", Severity.ERROR,
                    f"Số timer {number} bị dùng trùng bởi TMR.", ins.span, "4.3.1", 242),)
            if number > 500:
                diagnostics += (Diagnostic("TMR_OPERAND", Severity.ERROR,
                    "Số timer TMR vượt giới hạn tối đa 500.", ins.span, "4.3.1", 243),)
            variable_timer_ids.add(number)
            if index + 1 >= len(instructions) or instructions[index + 1].opcode != "WRT":
                diagnostics += (Diagnostic("TIMER_OUTPUT_REQUIRED", Severity.ERROR,
                    "TMR phải nối WRT cho ngõ ra W1.", ins.span, "4.3.1", 242),)
        if ins.opcode not in {"TMRB", "TMRBF"}:
            continue
        timer_id = ins.operands[0]
        if timer_id in timer_ids:
            diagnostics += (Diagnostic("DUPLICATE_TIMER", Severity.ERROR,
                f"Số timer {timer_id} chỉ được dùng một lần cho TMRB/TMRBF.", ins.span, "4.3", 247),)
        timer_ids.add(timer_id)
        if index + 1 >= len(instructions) or instructions[index + 1].opcode != "WRT":
            diagnostics += (Diagnostic("TIMER_OUTPUT_REQUIRED", Severity.ERROR,
                f"{ins.opcode} phải nối ngay WRT để ghi đầu ra timer W1.", ins.span, "4.3", 244),)
    stack_depth = 0
    previous_opcode = None
    # Network labels such as "N2:" are stripped by the parser. When the source
    # carries no explicit labels (typical FANUC full-options exports), infer
    # rung boundaries from RD/RD.NOT after a coil instead.
    flat_source = re.search(r"^\s*N\d+\s*:", source, re.MULTILINE) is None
    network_start = re.compile(r"^\s*N\d+\s*:", re.IGNORECASE)
    numbered = any(ins.source_lines and network_start.match(ins.source_lines[0]) for ins in instructions)
    for ins in instructions:
        if ins.source_lines and network_start.match(ins.source_lines[0]):
            stack_depth = 0
        # A new rung starts with RD/RD.NOT after a coil; FANUC clears the
        # logic stack there even when the flat export has no N-number markers.
        if (flat_source and ins.opcode in {"RD", "RD.NOT"}
                and previous_opcode in {"WRT", "WRT.NOT", "SET", "RST"}):
            stack_depth = 0
        if ins.opcode in {"PUSH", "RD.STK", "RD.NOT.STK", "RDPT.STK", "RDNT.STK"}: stack_depth += 1
        elif ins.opcode in {"POP", "AND.STK", "OR.STK"}: stack_depth -= 1
        elif ins.opcode == "AXCTL":
            if stack_depth < 1:
                diagnostics += (Diagnostic("AXCTL_CONTROL_INPUTS", Severity.ERROR,
                    "AXCTL requires the preceding ST stack value for its RST control input.",
                    ins.span, "4.11.5", 503),)
            else:
                stack_depth -= 1
        if stack_depth < 0:
            diagnostics += (Diagnostic("STACK_UNDERFLOW", Severity.ERROR, "POP không có PUSH tương ứng.", ins.span, "4.1", 206),)
            stack_depth = 0
        if stack_depth > 8:
            diagnostics += (Diagnostic("STACK_OVERFLOW", Severity.ERROR, "Ngăn xếp logic vượt giới hạn ST0–ST8.", ins.span, "4.1", 206),)
            stack_depth = 8
        previous_opcode = ins.opcode
    if stack_depth and not numbered:
        diagnostics += (Diagnostic("STACK_UNBALANCED", Severity.ERROR, "PUSH chưa được đóng bằng POP.", instructions[-1].span if instructions else None),)
    subprograms, calls, open_sub = {}, [], None
    end1 = positions['END1'][0] if len(positions['END1']) == 1 else -1
    end2 = positions['END2'][0] if len(positions['END2']) == 1 else -1
    for index, ins in enumerate(instructions):
        if ins.opcode == 'SP':
            number = ins.operands[0].byte
            if open_sub is not None or (end2 >= 0 and index < end2):
                diagnostics += (Diagnostic('INVALID_SUBPROGRAM_SCOPE', Severity.ERROR, 'SP phải nằm sau END2 và không được lồng định nghĩa.', ins.span, '1.4.4', 21),)
            if number in subprograms:
                diagnostics += (Diagnostic('DUPLICATE_SUBPROGRAM', Severity.ERROR, f'P{number} bị định nghĩa trùng.', ins.span, '4.12.10', 531),)
            subprograms[number] = index
            open_sub = number
        elif ins.opcode == 'SPE':
            if open_sub is None:
                diagnostics += (Diagnostic('UNMATCHED_SPE', Severity.ERROR, 'SPE không có SP tương ứng.', ins.span, '4.12.11', 532),)
            open_sub = None
        elif ins.opcode in {'CALL', 'CALLU'}:
            calls.append((index, ins.operands[0].byte, open_sub))
            if index < end1 or (end2 >= 0 and index > end2 and open_sub is None):
                diagnostics += (Diagnostic('INVALID_CALL_SCOPE', Severity.ERROR, 'CALL chỉ được dùng trong level 2 hoặc subprogram.', ins.span, '1.4.4', 21),)
    if open_sub is not None:
        diagnostics += (Diagnostic('MISSING_SPE', Severity.ERROR, f'P{open_sub} thiếu SPE.', instructions[subprograms[open_sub]].span, '4.12.11', 532),)
    control_index = build_control_index(instructions)
    seen_labels = set()
    labels_per_unit = {}
    for index, ins in enumerate(instructions):
        if ins.opcode == 'LBL':
            scope = control_index.instruction_scopes[index]
            key = (scope, ins.operands[0].byte)
            if key in seen_labels:
                diagnostics += (Diagnostic('DUPLICATE_LABEL', Severity.ERROR,
                    f'L{ins.operands[0].byte} is defined more than once in this program unit.',
                    ins.span, '4.12.7', 530),)
            seen_labels.add(key)
            labels_per_unit[scope] = labels_per_unit.get(scope, 0) + 1
        elif ins.opcode == 'JMPB':
            scope = control_index.instruction_scopes[index]
            if (scope, ins.operands[0].byte) not in control_index.label_targets:
                diagnostics += (Diagnostic('MISSING_LABEL', Severity.ERROR,
                    f'JMPB destination L{ins.operands[0].byte} is not defined in this program unit.',
                    ins.span, '4.12.5', 524),)
        elif ins.opcode == 'JMPC':
            label = ins.operands[0].byte
            if control_index.instruction_scopes[index] is None:
                diagnostics += (Diagnostic('INVALID_JMPC_SCOPE', Severity.ERROR,
                    'JMPC must be used inside a subprogram.', ins.span, '4.12.6', 526),)
            if (None, label) not in control_index.label_targets:
                diagnostics += (Diagnostic('MISSING_LABEL', Severity.ERROR,
                    f'JMPC destination L{label} is not defined in the main program.',
                    ins.span, '4.12.6', 526),)
        elif ins.opcode == 'CS':
            case_values, case_end = control_index.case_targets.get(index, ((), -1))
            inside_com = any(start < index < end for start, end in control_index.common_end_targets.items())
            if not (end1 < index < end2) or inside_com:
                diagnostics += (Diagnostic('INVALID_CS_SCOPE', Severity.ERROR,
                    'CS is only valid in level 2 and outside COM/COME.', ins.span, '4.12.17', 535),)
            if case_end < 0 or not case_values:
                diagnostics += (Diagnostic('INVALID_CASE_BLOCK', Severity.ERROR,
                    'CS requires one or more consecutive CM entries followed by CE.', ins.span, '4.12.17', 535),)
            if case_end >= 0:
                cm_indexes = list(range(index + 1, case_end))
                if any(instructions[cm].opcode != 'CM' for cm in cm_indexes):
                    diagnostics += (Diagnostic('INVALID_CASE_BLOCK', Severity.ERROR,
                        'Only CM instructions may appear between CS and CE.', ins.span, '4.12.18', 538),)
                for cm in cm_indexes:
                    if instructions[cm].operands[0].byte not in subprograms:
                        diagnostics += (Diagnostic('MISSING_SUBPROGRAM', Severity.ERROR,
                            f"Case block references missing P{instructions[cm].operands[0].byte}.",
                            instructions[cm].span, '4.12.18', 538),)
        elif ins.opcode in {'CM', 'CE'} and not any(start < index <= end for start, end in
                ((case, control_index.case_targets.get(case, ((), -1))[1])
                 for case in control_index.case_targets if control_index.case_targets[case][1] >= 0)):
            diagnostics += (Diagnostic('INVALID_CASE_BLOCK', Severity.ERROR,
                f'{ins.opcode} must be inside a CS/CE block.', ins.span, '4.12.18', 538),)
    for scope, count in labels_per_unit.items():
        if count > 256:
            diagnostics += (Diagnostic('LABEL_LIMIT', Severity.ERROR,
                f'Program unit exceeds the 256-label limit ({count}).',
                instructions[0].span if instructions else None, '4.12.7', 530),)
    edges = []
    for index, number, scope in calls:
        if number not in subprograms:
            diagnostics += (Diagnostic('MISSING_SUBPROGRAM', Severity.ERROR, f'Không tìm thấy subprogram P{number}.', instructions[index].span, '4.12.8', 529),)
        else:
            edges.append(ControlFlowTarget(index, subprograms[number] + 1, 'call', f'P{scope}' if scope else 'level2'))
    for index, ins in enumerate(instructions):
        if ins.opcode in {'JMPB', 'JMPC'}:
            scope = None if ins.opcode == 'JMPC' else control_index.instruction_scopes[index]
            label_index = control_index.label_targets.get((scope, ins.operands[0].byte))
            if label_index is not None:
                edges.append(ControlFlowTarget(index, label_index + 1, 'jump', f'P{scope}' if scope else 'main'))
        elif ins.opcode == 'CS':
            case_values, _case_end = control_index.case_targets.get(index, ((), -1))
            if len(case_values) > 256:
                diagnostics += (Diagnostic('CASE_LIMIT', Severity.ERROR,
                    'A CS block may contain at most 256 CM entries.', ins.span, '4.12.17', 535),)
            for number in case_values:
                if number in subprograms:
                    edges.append(ControlFlowTarget(index, subprograms[number] + 1, 'case', 'level2'))
    graph = {number: set() for number in subprograms}
    for _, number, scope in calls:
        if scope is not None and number in graph:
            graph[scope].add(number)
    colors, longest = {}, {}
    has_cycle = False
    for root in graph:
        if colors.get(root, 0):
            continue
        colors[root] = 1
        pending = [(root, iter(graph[root]))]
        while pending:
            node, children = pending[-1]
            child = next(children, None)
            if child is None:
                longest[node] = 1 + max((longest.get(c, 0) for c in graph[node]), default=0)
                colors[node] = 2
                pending.pop()
            elif colors.get(child, 0) == 1:
                has_cycle = True
            elif not colors.get(child, 0):
                colors[child] = 1
                pending.append((child, iter(graph[child])))
    if has_cycle:
        diagnostics += (Diagnostic('RECURSIVE_CALL', Severity.ERROR, 'Không cho phép subprogram gọi đệ quy.', None, '1.4.4', 21),)
    elif any(depth > 8 for depth in longest.values()):
        diagnostics += (Diagnostic('CALL_DEPTH', Severity.ERROR, 'Subprogram vượt giới hạn lồng 8 mức.', None, '1.4.4', 21),)
    errors = any(d.severity is Severity.ERROR for d in diagnostics)
    if errors or not instructions:
        if not instructions and not errors:
            diagnostics += (Diagnostic("EMPTY_SOURCE", Severity.ERROR, "Nguồn mnemonic đang trống."),)
        return CompileResult(None, None, diagnostics)
    program = CompiledProgram(source, instructions, profile_context=profile_context,
                              message_context=message_context or {}, control_flow=tuple(edges))
    nodes, rung = [], 0
    for index, ins in enumerate(instructions):
        kind = "coil" if ins.opcode in {"WRT", "WRT.NOT", "SET", "RST"} else "branch" if ins.opcode in {"PUSH", "POP", "AND.STK", "OR.STK"} else "contact"
        address = ins.operands[0] if ins.operands and hasattr(ins.operands[0], "area") else None
        nodes.append(LadderNode(f"{program.digest[:12]}:{index}", kind, index, ins.opcode, address, ins.span, rung))
        if kind == "coil": rung += 1
    return CompileResult(program, LadderGraph(tuple(nodes)), diagnostics)
