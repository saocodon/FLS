"""Execution of the 24 basic contact, coil and ST-stack instructions."""


CONTACTS = {"RD", "RD.NOT", "AND", "AND.NOT", "OR", "OR.NOT", "RD.STK", "RD.NOT.STK",
            "RDPT", "ANDPT", "ORPT", "RDPT.STK", "RDNT", "ANDNT", "ORNT", "RDNT.STK"}
COILS = {"WRT", "WRT.NOT", "SET", "RST"}


def execute_basic(session, index: int, instruction) -> bool:
    """Execute one basic instruction and report whether it handled the opcode."""
    if instruction.sub_id is not None:
        return False
    op = instruction.opcode
    if op in {"PUSH", "POP"}:
        if op == "PUSH":
            if len(session.stack) >= 8:
                raise RuntimeError("Ngăn xếp logic vượt giới hạn ST0–ST8")
            session.stack.append(session.accumulator)
        else:
            if not session.stack:
                raise RuntimeError("Ngăn xếp ST rỗng")
            session.accumulator = session.stack.pop()
        return True

    if op in {"AND.STK", "OR.STK"}:
        if not session.stack:
            raise RuntimeError("Ngăn xếp ST rỗng")
        previous = session.stack.pop()
        session.accumulator = (previous and session.accumulator if op == "AND.STK"
                               else previous or session.accumulator)
        return True

    if op in CONTACTS:
        value = session.read_bit(instruction.operands[0])
        if op in {"RD.NOT", "AND.NOT", "OR.NOT", "RD.NOT.STK"}:
            value = not value
        if op in {"RDPT", "RDPT.STK", "RDNT", "RDNT.STK", "ANDPT", "ORPT", "ANDNT", "ORNT"}:
            previous = session.edges.get(index, False)
            rising = value and not previous
            falling = previous and not value
            session.edges[index] = value
            value = rising if "PT" in op else falling
        condition = value
        if op.startswith("RD"):
            if op.endswith(".STK"):
                if len(session.stack) >= 8:
                    raise RuntimeError("Ngăn xếp logic vượt giới hạn ST0–ST8")
                session.stack.append(session.accumulator)
            session.accumulator = value
        elif op.startswith("AND"):
            session.accumulator = session.accumulator and value
        else:
            session.accumulator = session.accumulator or value
        session.trace[index] = (condition, session.accumulator)
        return True

    if op in COILS:
        value = session.accumulator
        if op == "WRT.NOT":
            value = not value
        address = instruction.operands[0]
        if op == "SET":
            value = session.read_bit(address) or session.accumulator
        elif op == "RST":
            value = session.read_bit(address) and not session.accumulator
        if not session.common_coil_enabled:
            value = False
        session._write_raw(address, int(value))
        session.latest_writer[address] = index
        session.trace[index] = (session.accumulator, value)
        return True

    return False
