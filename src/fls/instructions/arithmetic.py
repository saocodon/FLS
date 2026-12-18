"""Binary and BCD arithmetic helpers backed by FANUC Chapter 4.10."""
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.instructions.registry import SIGNED_ARITHMETIC


def _signed_value(operand, width: int, memory: MemoryStore, read_byte) -> int:
    if isinstance(operand, int):
        return operand
    memory._offset(operand, width)
    data = bytes(read_byte(Address(operand.area, operand.byte + n)) for n in range(width))
    return int.from_bytes(data, "little", signed=True)


def execute_signed_arithmetic(op: str, args: tuple, memory: MemoryStore, read_byte,
                              act: bool, prior_output: bool = False) -> bool:
    """Execute signed B/W/D arithmetic with saturating results and W1 status."""
    if not act:
        return prior_output
    _, width, operation = SIGNED_ARITHMETIC[op]
    if operation in {"increment", "decrement"}:
        left, = args
        destination, right = left, None
    elif operation in {"absolute", "negate"}:
        left, destination = args
        right = None
    else:
        left, right, destination = args
    a = _signed_value(left, width, memory, read_byte)
    b = _signed_value(right, width, memory, read_byte) if right is not None else None
    minimum, maximum = -(1 << (width * 8 - 1)), (1 << (width * 8 - 1)) - 1
    if operation in {"divide", "modulo"}:
        if b == 0:
            value = maximum if a >= 0 else minimum
            success = False
        else:
            quotient = (abs(a) // abs(b)) * (-1 if (a < 0) != (b < 0) else 1)
            value = quotient if operation == "divide" else a - quotient * b
            success = minimum <= value <= maximum
    elif operation in {"absolute", "negate", "increment", "decrement"}:
        value = (abs(a) if operation == "absolute" else -a if operation == "negate"
                 else a + 1 if operation == "increment" else a - 1)
        success = minimum <= value <= maximum
    else:
        value = a + b if operation == "add" else a - b if operation == "subtract" else a * b
        success = minimum <= value <= maximum
    value = min(maximum, max(minimum, value))
    memory._offset(destination, width, write=True)
    memory.write(destination, value, width, signed=True)
    return success


def _read_bcd_operand(memory: MemoryStore, operand, width: int, read_byte) -> int:
    if isinstance(operand, int):
        value = operand
        limit = 10 ** (width * 2)
        if not 0 <= value < limit:
            raise ValueError("Hằng BCD vượt độ rộng dữ liệu")
        return value
    memory._offset(operand, width)
    raw = sum(read_byte(Address(operand.area, operand.byte + i)) << (8 * i)
              for i in range(width))
    digits = [(raw >> (4 * i)) & 0xF for i in range(width * 2)]
    if any(digit > 9 for digit in digits):
        raise ValueError("BCD không hợp lệ")
    return sum(digit * 10**i for i, digit in enumerate(digits))


def execute_bcd_arithmetic(op: str, args: tuple, memory: MemoryStore, read_byte,
                           byt: bool, reset: bool, act: bool, prior_output: bool) -> bool:
    """Execute ADD/SUB/MUL/DIV. Return the instruction's W1 output."""
    if reset:
        return False
    if not act:
        return prior_output
    fmt, first_address, second, destination = args
    width = 2 if byt else 1
    # Validate all address spans before reading or writing so a bad destination
    # cannot leave partially modified state.
    memory._offset(first_address, width)
    memory._offset(destination, width, write=True)
    first = _read_bcd_operand(memory, first_address, width, read_byte)
    second_value = _read_bcd_operand(memory, second, width, read_byte)
    maximum = 10 ** (width * 2) - 1
    if op == "ADD":
        value = first + second_value
        error = value > maximum
    elif op == "SUB":
        error = first < second_value
        value = first - second_value if not error else first
    elif op == "MUL":
        value = first * second_value
        error = value > maximum
    elif op == "DIV":
        error = second_value == 0
        value = first // second_value if second_value else first
    else:
        raise ValueError(f"Lệnh BCD không hỗ trợ: {op}")
    if not error:
        packed = 0
        for index in range(width * 2):
            packed |= (value % 10) << (index * 4)
            value //= 10
        memory.write(destination, packed, width)
    return error

