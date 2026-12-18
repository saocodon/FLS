"""Chapter 4.6 table read/write/search instructions."""
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore


TABLE_WIDTHS = {
    **{op: width for op, width in (("TBLRB", 1), ("TBLRW", 2), ("TBLRD", 4),
                                    ("TBLWB", 1), ("TBLWW", 2), ("TBLWD", 4))},
    **{f"D{prefix}{suffix}": width for prefix in ("SEQ", "SNE", "SGT", "SLT", "SGE", "SLE")
       for suffix, width in (("B", 1), ("W", 2), ("D", 4))},
    **{op: width for op, width in (("DMAXB", 1), ("DMAXW", 2), ("DMAXD", 4),
                                    ("DMINB", 1), ("DMINW", 2), ("DMIND", 4))},
}


def _signed_input(memory: MemoryStore, value, width: int, read_byte) -> int:
    if not isinstance(value, Address):
        return value
    memory._offset(value, width)
    raw = bytes(read_byte(Address(value.area, value.byte + offset)) for offset in range(width))
    return int.from_bytes(raw, "little", signed=True)


def _check_range(memory: MemoryStore, address: Address, width: int, *, write=False):
    memory._offset(address, width, write=write)


def _check_no_overlap(left: Address, left_width: int, right: Address, right_width: int):
    if left.area == right.area and left.byte < right.byte + right_width and right.byte < left.byte + left_width:
        raise ValueError("Vùng bảng và vùng kết quả chồng lấn, không bảo đảm theo manual 4.6")


def execute_table(op: str, args: tuple, memory: MemoryStore, read_byte, act: bool,
                  checkpoint=None) -> bool:
    """Execute one complete table SUB. Invalid positions return W1=0 per manual."""
    if not act:
        return False
    width = TABLE_WIDTHS.get(op)
    if op in {"TBLRB", "TBLRW", "TBLRD"}:
        count, table, position, destination = args
        position = _signed_input(memory, position, 2, read_byte)
        _check_range(memory, table, count * width)
        if not 0 <= position < count:
            return False
        offset, span = position * width, width
        _check_range(memory, Address(table.area, table.byte + offset), span)
        _check_range(memory, destination, span, write=True)
        data = bytes(read_byte(Address(table.area, table.byte + offset + n)) for n in range(span))
        memory.write_bytes(destination, data)
        return True
    if op == "TBLRN":
        count, size, table, position, destination = args
        position = _signed_input(memory, position, 2, read_byte)
        _check_range(memory, table, count * size)
        if not 0 <= position < count:
            return False
        offset = position * size
        result = Address(table.area, table.byte + offset)
        _check_range(memory, result, size)
        _check_range(memory, destination, size, write=True)
        _check_no_overlap(table, count * size, destination, size)
        data = bytes(read_byte(Address(table.area, table.byte + offset + n)) for n in range(size))
        memory.write_bytes(destination, data)
        return True
    if op in {"TBLWB", "TBLWW", "TBLWD"}:
        count, table, position, source = args
        position = _signed_input(memory, position, 2, read_byte)
        _check_range(memory, table, count * width, write=True)
        if not 0 <= position < count:
            return False
        destination = Address(table.area, table.byte + position * width)
        _check_range(memory, destination, width, write=True)
        if isinstance(source, Address):
            _check_range(memory, source, width)
            data = bytes(read_byte(Address(source.area, source.byte + n)) for n in range(width))
        else:
            data = int(source).to_bytes(width, "little", signed=True)
        memory.write_bytes(destination, data)
        return True
    if op == "TBLWN":
        count, size, table, position, source = args
        position = _signed_input(memory, position, 2, read_byte)
        _check_range(memory, table, count * size, write=True)
        if not 0 <= position < count:
            return False
        destination = Address(table.area, table.byte + position * size)
        _check_range(memory, destination, size, write=True)
        _check_range(memory, source, size)
        _check_no_overlap(table, count * size, source, size)
        data = bytes(read_byte(Address(source.area, source.byte + n)) for n in range(size))
        memory.write_bytes(destination, data)
        return True
    if op.startswith(("DSEQ", "DSNE", "DSGT", "DSLT", "DSGE", "DSLE")):
        count, table, start, target, output = args
        start = _signed_input(memory, start, 2, read_byte)
        target = _signed_input(memory, target, width, read_byte)
        _check_range(memory, table, count * width)
        _check_range(memory, output, 2, write=True)
        if not 0 <= start < count:
            memory.write(output, -1, 2, signed=True)
            return False
        operation = op[1:4]
        predicates = {"SEQ": lambda a, b: a == b, "SNE": lambda a, b: a != b,
                      "SGT": lambda a, b: a > b, "SLT": lambda a, b: a < b,
                      "SGE": lambda a, b: a >= b, "SLE": lambda a, b: a <= b}
        found = -1
        for index in range(start, count):
            if checkpoint is not None and (index - start) % 256 == 0:
                checkpoint()
            address = Address(table.area, table.byte + index * width)
            raw = bytes(read_byte(Address(address.area, address.byte + n)) for n in range(width))
            item = int.from_bytes(raw, "little", signed=True)
            if predicates[operation](item, target):
                found = index
                break
        memory.write(output, found, 2, signed=True)
        return found >= 0
    if op.startswith(("DMAX", "DMIN")):
        count, table, search_count, value_output, index_output = args
        search_count = _signed_input(memory, search_count, 2, read_byte)
        _check_range(memory, table, count * width)
        _check_range(memory, value_output, width, write=True)
        _check_range(memory, index_output, 2, write=True)
        _check_no_overlap(value_output, width, index_output, 2)
        if not 1 <= search_count <= count:
            memory.write_many(((value_output, bytes(width)),
                               (index_output, (-1).to_bytes(2, "little", signed=True))))
            return False
        values = []
        for index in range(search_count):
            if checkpoint is not None and index % 256 == 0:
                checkpoint()
            address = Address(table.area, table.byte + index * width)
            raw = bytes(read_byte(Address(address.area, address.byte + n)) for n in range(width))
            values.append(int.from_bytes(raw, "little", signed=True))
        best = (max if op.startswith("DMAX") else min)(values)
        position = values.index(best)
        memory.write_many(((value_output, best.to_bytes(width, "little", signed=True)),
                           (index_output, position.to_bytes(2, "little", signed=True))))
        return True
    raise ValueError(f"SUB bảng chưa hỗ trợ: {op}")
