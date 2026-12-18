"""BCD and numeric conversion operations from Chapter 4.9."""
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore


def _decode_bcd(raw: int, width: int, op: str) -> int:
    value = 0
    for index in range(width * 2):
        digit = (raw >> (index * 4)) & 15
        if digit > 9:
            raise ValueError(f"{op}: BCD không hợp lệ")
        value += digit * 10**index
    return value


def _encode_bcd(value: int, width: int) -> bytes:
    raw = 0
    for index in range(width * 2):
        value, digit = divmod(value, 10)
        raw |= digit << (index * 4)
    return raw.to_bytes(width, "little")


def execute_cod(args: tuple, memory: MemoryStore, read_byte,
                byt: bool, reset: bool, act: bool, prior_output: bool) -> bool:
    if reset:
        return False
    if not act:
        return prior_output
    count, source, destination, *table = args
    memory._offset(source, 1)
    index = _decode_bcd(read_byte(source), 1, "COD")
    if index >= count:
        return True
    width = 2 if byt else 1
    value = table[index]
    if value >= 10 ** (width * 2):
        return True
    memory._offset(destination, width, write=True)
    memory.write_bytes(destination, _encode_bcd(value, width))
    return False


def execute_codb(args: tuple, memory: MemoryStore, read_byte, reset: bool, act: bool,
                 prior_output: bool) -> bool:
    if reset:
        return False
    if not act:
        return prior_output
    width, count, source, destination, *table = args
    index = read_byte(source)
    if index >= count:
        return True
    memory._offset(destination, width, write=True)
    mask = (1 << (width * 8)) - 1
    value = table[index] & mask
    memory.write_bytes(destination, value.to_bytes(width, "little"))
    return False


def execute_word_bcd(op: str, args: tuple, memory: MemoryStore, read_byte, act: bool) -> bool:
    source, destination = args
    width = {"B": 1, "W": 2, "D": 4}[op[-1]]
    if not act:
        return False
    if isinstance(source, Address):
        memory._offset(source, width)
        raw_bytes = bytes(read_byte(Address(source.area, source.byte + n)) for n in range(width))
        raw = int.from_bytes(raw_bytes, "little")
        if op.startswith("TBCD"):
            value = int.from_bytes(raw_bytes, "little", signed=True)
        else:
            try:
                value = _decode_bcd(raw, width, op)
            except ValueError:
                return False
    else:
        value = source
    if not 0 <= value < 10 ** (width * 2):
        return False
    memory._offset(destination, width, write=True)
    data = _encode_bcd(value, width) if op.startswith("TBCD") else value.to_bytes(width, "little")
    memory.write_bytes(destination, data)
    return True


def execute_dcnv(args: tuple, memory: MemoryStore, read_byte,
                 byt: bool, conversion: bool, reset: bool, act: bool, prior_output: bool) -> bool:
    if reset:
        return False
    if not act:
        return prior_output
    source, destination = args
    width = 2 if byt else 1
    memory._offset(source, width)
    data = bytes(read_byte(Address(source.area, source.byte + n)) for n in range(width))
    raw = int.from_bytes(data, "little")
    if conversion:
        try:
            value = _decode_bcd(raw, width, "DCNV")
        except ValueError:
            return True
        encoded = value.to_bytes(width, "little")
    else:
        if raw >= 10 ** (width * 2):
            return True
        encoded = _encode_bcd(raw, width)
    memory._offset(destination, width, write=True)
    memory.write_bytes(destination, encoded)
    return False


def execute_dcnvb(args: tuple, memory: MemoryStore, read_byte, profile_name: str,
                  sign: bool, conversion: bool, reset: bool, act: bool,
                  prior_output: bool) -> bool:
    if reset:
        return False
    if not act:
        return prior_output
    width, source, destination = args
    memory._offset(source, width)
    memory._offset(destination, width, write=True)
    data = bytes(read_byte(Address(source.area, source.byte + n)) for n in range(width))
    raw = int.from_bytes(data, "little")
    negative = overflow = invalid = False
    if conversion:
        digits = [(raw >> (4 * n)) & 15 for n in range(width * 2)]
        invalid = any(digit > 9 for digit in digits)
        magnitude = sum(digit * 10**n for n, digit in enumerate(digits))
        value = -magnitude if sign else magnitude
        limit = 1 << (width * 8 - 1)
        overflow = not -limit <= value < limit
        encoded = (value & ((1 << (width * 8)) - 1)).to_bytes(width, "little")
    else:
        value = int.from_bytes(data, "little", signed=True)
        negative = value < 0
        magnitude = abs(value)
        overflow = magnitude >= 10 ** (width * 2)
        encoded = _encode_bcd(magnitude, width)
    flag_area = "R" if profile_name in {"A", "B"} else "Z"
    base = 9000 if flag_area == "R" else 0
    memory.write_bit(Address(flag_area, base, 1), negative)
    memory.write_bit(Address(flag_area, base, 5), overflow)
    if invalid or overflow:
        return True
    memory.write_bytes(destination, encoded)
    return False


def execute_dec(args: tuple, read_byte, act: bool) -> bool:
    if not act:
        return False
    address, specification = args
    raw = read_byte(address)
    high, low = raw >> 4, raw & 15
    if high > 9 or low > 9:
        raise ValueError("DEC: dữ liệu BCD không hợp lệ")
    mode, target = specification % 100, specification // 100
    number = (high * 10 if mode in (10, 11) else 0) + (low if mode in (1, 11) else 0)
    return number == target


def execute_decb(args: tuple, memory: MemoryStore, read_byte, act: bool) -> bool:
    format_value, source, designation, destination = args
    width, count = format_value % 10, max(1, format_value // 10)
    memory._offset(destination, count, write=True)
    output = bytearray(count)
    if act:
        memory._offset(source, width)
        data = bytes(read_byte(Address(source.area, source.byte + n)) for n in range(width))
        index = int.from_bytes(data, "little", signed=True) - designation
        if 0 <= index < count * 8:
            output[index // 8] = 1 << (index % 8)
    memory.write_bytes(destination, output)
    return act
