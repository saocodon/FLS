"""Build a drawable contact/coil network from the supported basic mnemonics."""
from __future__ import annotations

from dataclasses import dataclass, replace
import re
from fls.domain.program import CompiledProgram
from fls.instructions.registry import SIGNED_ARITHMETIC, SIGNED_COMPARISONS, BITWISE_FUNCTIONS, BIT_POSITION_FUNCTIONS, BIT_SCAN_FUNCTIONS, TRANSFER_SCHEMAS
from fls.compiler.lexer import lex

TABLE_BLOCK_OPS = {name for sub_id, (name, _kinds, _width, _page) in TRANSFER_SCHEMAS.items()
                   if 233 <= sub_id <= 264}


@dataclass(frozen=True, slots=True)
class Contact:
    index: int
    opcode: str
    address: str
    line: int


@dataclass(frozen=True, slots=True)
class Series:
    children: tuple[Expression, ...]


@dataclass(frozen=True, slots=True)
class Parallel:
    children: tuple[Expression, ...]


Expression = Contact | Series | Parallel


@dataclass(frozen=True, slots=True)
class Rung:
    number: int
    expression: Expression | None
    coil_index: int
    coil_opcode: str
    coil_address: str
    line: int
    function_index: int | None = None
    function_opcode: str | None = None
    function_operands: tuple[object, ...] = ()
    control_inputs: tuple[Expression | None, ...] = ()
    net_comment: str = ""
    network_id: str | None = None

    @property
    def node_id(self) -> str:
        """Stable source identity for the rendered graph node across scans."""
        return f"{self.network_id or 'source'}:{self.coil_index}"

    @property
    def input_pins(self) -> tuple[str, ...]:
        def addresses(expression):
            if isinstance(expression, Contact):
                return (expression.address,)
            if isinstance(expression, (Series, Parallel)):
                return tuple(address for child in expression.children for address in addresses(child))
            return ()
        return tuple(address for expression in ((self.expression,) + self.control_inputs)
                     for address in addresses(expression))

    @property
    def output_pin(self) -> str | None:
        return self.coil_address or None


def _combine(cls, left, right):
    if left is None:
        return right
    children = left.children if isinstance(left, cls) else (left,)
    return cls((*children, right))


def build_rungs(program: CompiledProgram) -> tuple[Rung, ...]:
    rungs, logic, stack, function = [], None, [], None
    pending_net_comment, current_network = "", None
    network_comments = {}
    comment_network = None
    for source_line in lex(program.source):
        header = re.match(r"^\s*N(\d+)\s*:", source_line.text, re.IGNORECASE)
        if header:
            comment_network = f"N{header.group(1)}"
        if source_line.net_comment and comment_network:
            network_comments.setdefault(comment_network, []).append(source_line.net_comment)
    commented_networks = set()
    def append_rung(rung):
        nonlocal pending_net_comment
        if current_network:
            comments = network_comments.get(current_network, ())
            comment = comments if current_network not in commented_networks else ()
            comment = " · ".join(dict.fromkeys((*comment, *((pending_net_comment,) if pending_net_comment else ()))))
            rung = replace(rung, net_comment=comment, network_id=current_network)
            commented_networks.add(current_network)
        elif pending_net_comment:
            rung = replace(rung, net_comment=pending_net_comment)
        pending_net_comment = ""
        rungs.append(rung)

    for index, ins in enumerate(program.instructions):
        if ins.source_lines and re.match(r"^\s*N\d+\s*:", ins.source_lines[0], re.IGNORECASE):
            logic, stack, function = None, [], None
            header = re.match(r"^\s*N(\d+)\s*:", ins.source_lines[0], re.IGNORECASE)
            current_network = f"N{header.group(1)}" if header else None
            annotations = lex(ins.source_lines[0])
            pending_net_comment = annotations[0].net_comment if annotations else ""
        op = ins.opcode
        if op in {"END1", "END2", "END"}:
            logic, stack = None, []
        elif op in {"RD", "RD.NOT", "AND", "AND.NOT", "OR", "OR.NOT", "RD.STK", "RD.NOT.STK",
                    "RDPT", "ANDPT", "ORPT", "RDPT.STK", "RDNT", "ANDNT", "ORNT", "RDNT.STK"}:
            if op.endswith(".STK"):
                stack.append(logic)
            contact = Contact(index, op, str(ins.operands[0]), ins.span.line)
            if op.startswith("RD"):
                logic = contact
            elif op.startswith("AND"):
                logic = _combine(Series, logic, contact)
            else:
                logic = _combine(Parallel, logic, contact)
        elif op == "PUSH":
            stack.append(logic)
        elif op == "POP":
            logic = stack.pop() if stack else logic
        elif op in {"AND.STK", "OR.STK"}:
            prior = stack.pop() if stack else None
            if logic is not None:
                logic = _combine(Series if op == "AND.STK" else Parallel, prior, logic)
        elif op in {"EXIN", "WINDR", "WINDW", "AXCTL", "PSGNL", "PSGN2", "ROT", "CTR", "CTRB", "CTRC", "CTRD", "TMR", "TMRB", "TMRBF", "TMRC", "TMRST", "TMRSS", "DIFU", "DIFD", "DEC", "COMP", "COIN", "COD", "CODB", "DCNV", "DCNVB", "ADDB", "SUBB", "TBCDB", "TBCDW", "TBCDD", "FBCDB", "FBCDW", "FBCDD", "XMOV", "XMOVB", "DSCH", "DSCHB", "PARI", "SFT"} or op in SIGNED_ARITHMETIC or op in SIGNED_COMPARISONS or op in BITWISE_FUNCTIONS or op in BIT_POSITION_FUNCTIONS or op in BIT_SCAN_FUNCTIONS or op in TABLE_BLOCK_OPS:
            controls = ((*stack[-5:], logic) if op == "ROT" and len(stack) >= 5 else
                        (*stack[-3:], logic) if op in {"CTR", "CTRB", "CTRC", "CTRD", "DCNV", "DCNVB"} and len(stack) >= 3 else
                        (*stack[-3:], logic) if op == "XMOV" and len(stack) >= 3 else
                        (*stack[-2:], logic) if op in {"XMOVB", "DSCH"} and len(stack) >= 2 else
                        (*stack[-2:], logic) if op == "COD" and len(stack) >= 2 else
                        (stack[-1], logic) if op in {"AXCTL", "COMP", "COIN", "CODB", "ADDB", "SUBB", "TMRST", "TMRSS", "DSCHB"} and stack else ())
            if op == "PARI" and len(stack) >= 2:
                controls = (*stack[-2:], logic)
            elif op == "SFT" and len(stack) >= 3:
                controls = (*stack[-3:], logic)
            function = (index, op, ins.operands, controls)
            if (op in TABLE_BLOCK_OPS or op in {"XMOV", "XMOVB", "DSCH", "DSCHB"}) and (index + 1 >= len(program.instructions) or
                                        program.instructions[index + 1].opcode not in {"WRT", "WRT.NOT", "SET", "RST"}):
                append_rung(Rung(len(rungs) + 1, logic, index, "FUNCTION", "",
                                  ins.span.line, index, op, ins.operands, controls))
                function = None
        elif op in {"DISPB", "CALL", "CALLU", "COMPB", "MOVB", "MOVW", "MOVD", "MOVN", "MOVBT", "MOVE", "MOVOR", "XCHGB", "XCHGW", "XCHGD", "SETNB", "SETNW", "SETND", "SWAPW", "SWAPD", "NUME", "NUMEB", "DECB"}:
            controls = (stack[-1], logic) if op == "NUME" and stack else ()
            append_rung(Rung(len(rungs) + 1, logic, index, "FUNCTION", "",
                              ins.span.line, index, op, ins.operands, controls))
        elif op in {"WRT", "WRT.NOT", "SET", "RST"}:
            append_rung(Rung(len(rungs) + 1, logic, index, op,
                              str(ins.operands[0]), ins.span.line,
                              *(function or (None, None, (), ()))))
            function = None
    return tuple(rungs)
