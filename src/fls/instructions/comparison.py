"""Chapter 4.7 signed binary and BCD comparison semantics."""
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.instructions.registry import SIGNED_COMPARISONS


def _read_signed(memory: MemoryStore, address: Address, width: int, read_byte) -> int:
    memory._offset(address, width)
    raw = bytes(read_byte(Address(address.area, address.byte + n)) for n in range(width))
    return int.from_bytes(raw, "little", signed=True)


def execute_signed(op: str, args: tuple, memory: MemoryStore, read_byte, act: bool) -> bool:
    if not act:
        return False
    _, width, operation = SIGNED_COMPARISONS[op]
    values = [operand if isinstance(operand, int) else _read_signed(memory, operand, width, read_byte)
              for operand in args]
    first, second = values[:2]
    return {
        "eq": lambda: first == second,
        "ne": lambda: first != second,
        "gt": lambda: first > second,
        "lt": lambda: first < second,
        "ge": lambda: first >= second,
        "le": lambda: first <= second,
        "range": lambda: min(first, second) <= values[2] <= max(first, second),
    }[operation]()


def _bcd(memory: MemoryStore, operand, width: int, read_byte, label: str) -> int:
    if isinstance(operand, int):
        if not 0 <= operand < 10 ** (width * 2):
            raise ValueError(f"{label}: hằng số vượt độ rộng BCD")
        return operand
    memory._offset(operand, width)
    raw = int.from_bytes(bytes(read_byte(Address(operand.area, operand.byte + n)) for n in range(width)), "little")
    value = 0
    for n in range(width * 2):
        digit = (raw >> (n * 4)) & 15
        if digit > 9:
            raise ValueError(f"{label}: dữ liệu BCD không hợp lệ")
        value += digit * 10**n
    return value


def execute_bcd(op: str, args: tuple, memory: MemoryStore, read_byte,
                byt: bool, act: bool, prior_output: bool) -> bool:
    if not act:
        return prior_output
    _, input_value, comparison = args
    width = 2 if byt else 1
    left = _bcd(memory, input_value, width, read_byte, op)
    right = _bcd(memory, comparison, width, read_byte, op)
    return left <= right if op == "COMP" else left == right
