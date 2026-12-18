"""Chapter 4.8 bit and shift-register instruction support."""
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.instructions.registry import BITWISE_FUNCTIONS, BIT_POSITION_FUNCTIONS, BIT_SCAN_FUNCTIONS


def execute_logic_word(op: str, args: tuple, memory: MemoryStore, read_byte, act: bool) -> bool:
    """Execute Chapter 4.8.3-4.8.6 byte/word/dword logical data operations."""
    if not act:
        return False
    if op == "NOT":
        width, source, destination = args
        second = None
    else:
        format_spec, source, second, destination = args
        width = format_spec % 1000
    if width not in (1, 2, 4):
        raise ValueError(f"{op}: unsupported data width")
    memory._offset(source, width)
    memory._offset(destination, width, write=True)
    if second is not None and isinstance(second, Address):
        memory._offset(second, width)
    def read_operand(operand):
        if isinstance(operand, Address):
            return sum(read_byte(Address(operand.area, operand.byte + index)) << (index * 8)
                       for index in range(width))
        return operand & ((1 << (width * 8)) - 1)
    first_value = read_operand(source)
    mask = (1 << (width * 8)) - 1
    second_value = read_operand(second) if second is not None else 0
    value = {"EOR": first_value ^ second_value, "AND": first_value & second_value,
             "OR": first_value | second_value, "NOT": ~first_value & mask}[op]
    memory.write(destination, value, width)
    return True


def execute_pari(args: tuple, memory: MemoryStore, read_byte,
                 even_odd: bool, reset: bool, act: bool, prior_output: bool) -> bool:
    if reset:
        return False
    if not act:
        return prior_output
    address, = args
    memory._offset(address, 1)
    odd_count = read_byte(address).bit_count() & 1
    # OE=0 checks even parity; OE=1 checks odd parity.
    return bool(odd_count != int(even_odd))


def execute_sft(args: tuple, memory: MemoryStore, read_byte,
                direction: bool, fill: bool, reset: bool, act: bool, prior_output: bool) -> bool:
    if reset:
        return False
    if not act:
        return prior_output
    address, = args
    memory._offset(address, 2, write=True)
    value = read_byte(address) | (read_byte(Address(address.area, address.byte + 1)) << 8)
    if direction:  # DIR=1 shifts toward bit 0.
        shifted_out = bool(value & 1)
        value = (value >> 1) | (int(fill) << 15)
    else:  # DIR=0 shifts toward bit 15.
        shifted_out = bool(value & 0x8000)
        value = ((value << 1) & 0xFFFF) | int(fill)
    memory.write_bytes(address, value.to_bytes(2, "little"))
    return shifted_out


def execute_scan(op: str, args: tuple, memory: MemoryStore, read_byte, act: bool) -> tuple[bool, bool]:
    output = False
    if act:
        _, width, operation = BIT_SCAN_FUNCTIONS[op]
        if op.endswith("N"):
            data_width, source, destination = args
            result_width = 4
        else:
            source, destination = args
            data_width = result_width = width
        memory._offset(source, data_width)
        raw = bytes(read_byte(Address(source.area, source.byte + n)) for n in range(data_width))
        value = int.from_bytes(raw, "little")
        result = value.bit_count() if operation == "count" else (value & -value).bit_length() - 1 if value else -1
        memory.write(destination, result, result_width, signed=True)
        output = operation == "count" or value != 0
    return bool(output), bool(output)


def execute_position(op: str, args: tuple, memory: MemoryStore, read_byte,
                     read_bit, act: bool) -> tuple[bool, bool]:
    output = False
    if act:
        _, width, operation = BIT_POSITION_FUNCTIONS[op]
        if op.endswith("N"):
            data_width, address, position = args
            position_width = 4
        else:
            address, position = args
            data_width = position_width = width
        if isinstance(position, Address):
            memory._offset(position, position_width)
            raw = bytes(read_byte(Address(position.area, position.byte + n)) for n in range(position_width))
            position = int.from_bytes(raw, "little", signed=True)
        if 0 <= position < data_width * 8:
            memory._offset(address, data_width, write=operation != "test")
            bit_address = Address(address.area, address.byte + position // 8, position % 8)
            if operation == "test":
                output = read_bit(bit_address)
            else:
                memory.write_bit(bit_address, operation == "set")
                output = True
    return bool(output), bool(output)


def execute_bitwise(op: str, args: tuple, memory: MemoryStore, read_byte, act: bool) -> tuple[bool, bool]:
    output = act
    if act:
        _, width, operation = BITWISE_FUNCTIONS[op]
        if op.endswith("N"):
            width, source, count_operand, destination = args
            operands = (source, count_operand, destination)
        else:
            operands = args
        values = []
        for position, operand in enumerate(operands[:-1]):
            if isinstance(operand, int):
                values.append(operand)
            else:
                operand_width = 4 if op.endswith("N") and position == 1 else width
                memory._offset(operand, operand_width)
                data = bytes(read_byte(Address(operand.area, operand.byte + n)) for n in range(operand_width))
                values.append(int.from_bytes(data, "little", signed=not (op.endswith("N") and position == 0)))
        first = values[0]
        bits = width * 8
        mask = (1 << bits) - 1
        if operation in {"rotate-left", "rotate-right"}:
            count, raw = values[1], first & mask
            if count > 0:
                shift = count % bits
                value = (((raw << shift) | (raw >> (bits - shift))) if operation == "rotate-left"
                         else ((raw >> shift) | (raw << (bits - shift)))) & mask
                output = bool(value & (1 if operation == "rotate-left" else 1 << (bits - 1)))
            else:
                value, output = raw, False
        elif operation in {"shift-left", "shift-right"}:
            count = values[1]
            raw = first & mask
            output = False
            if count > 0:
                output = bool((raw >> (bits - count if operation == "shift-left" else count - 1)) & 1) if count <= bits else False
                value = (raw << count if operation == "shift-left" else raw >> count) if count <= bits else 0
            else:
                value = raw
        else:
            value = (~first if operation == "not" else first ^ values[1] if operation == "xor"
                     else first & values[1] if operation == "and" else first | values[1])
        memory.write_bytes(operands[-1], (value & mask).to_bytes(width, "little"))
    return bool(output), bool(output)


def execute_edge(op: str, args: tuple, edges: dict[int, bool], profile_name: str,
                 act: bool) -> tuple[bool, bool]:
    number = args[0]
    maximum = {"A": 256, "B": 1000, "C": 2000, "D": 3000}[profile_name]
    if number > maximum:
        raise ValueError(f"{op}: số cạnh vượt giới hạn Memory-{profile_name}")
    previous = edges.get(number, False)
    edges[number] = act
    output = act and not previous if op == "DIFU" else previous and not act
    return bool(output), bool(output)
