"""Chapter 4.5 indexed table moves, searches, and bit transfer."""
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore


def execute_movbt(args: tuple, memory: MemoryStore, read_byte, act: bool, checkpoint=None) -> bool:
    count, source, source_bit, destination, destination_bit = args
    if not act:
        return False
    source_bytes = (source_bit + count + 7) // 8
    destination_bytes = (destination_bit + count + 7) // 8
    memory._offset(source, source_bytes)
    memory._offset(destination, destination_bytes, write=True)
    values = []
    for n in range(count):
        if checkpoint is not None and n % 256 == 0:
            checkpoint()
        values.append(bool(read_byte(Address(source.area, source.byte + (source_bit + n) // 8)) &
                           (1 << ((source_bit + n) % 8))))
    output = bytearray(memory.snapshot_bytes(destination.area, destination.byte, destination_bytes))
    for n, value in enumerate(values):
        if checkpoint is not None and n % 256 == 0:
            checkpoint()
        bit = destination_bit + n
        mask = 1 << (bit % 8)
        byte = bit // 8
        output[byte] = output[byte] | mask if value else output[byte] & ~mask
    memory.write_many(((destination, bytes(output)),))
    return True


def _read(memory: MemoryStore, address: Address, width: int, read_byte) -> bytes:
    memory._offset(address, width)
    return bytes(read_byte(Address(address.area, address.byte + n)) for n in range(width))


def _number(memory: MemoryStore, address: Address, width: int, read_byte) -> int:
    return int.from_bytes(_read(memory, address, width, read_byte), "little")


def _write_number(memory: MemoryStore, address: Address, value: int, width: int) -> None:
    memory.write_bytes(address, value.to_bytes(width, "little"))


def _decode_bcd(raw: int, width: int) -> int:
    result = 0
    for digit_index in range(width * 2):
        digit = (raw >> (digit_index * 4)) & 15
        if digit > 9:
            raise ValueError("DSCH: bảng chứa chữ số BCD không hợp lệ")
        result += digit * 10**digit_index
    return result


def execute_indexed(op: str, args: tuple, memory: MemoryStore, read_byte,
                    controls: tuple[bool, ...], prior_output: bool, act: bool,
                    checkpoint=None) -> bool:
    """Execute XMOV/XMOVB and DSCH/DSCHB; controls are low-to-high ST inputs."""
    if op in {"XMOV", "XMOVB"}:
        if op == "XMOV":
            count, table, data, index_address = args
            byt, read_write, reset = controls
            width = 2 if byt else 1
            multiple = 1
        else:
            format_value, count_address, table, data, index_address = args
            width, multiple = format_value % 10, format_value // 10 % 100
            if width not in (1, 2, 4):
                return True
            if not 2 <= multiple <= 99:
                multiple = 1
            count = _number(memory, count_address, width, read_byte)
            byt, read_write, reset = (width == 2), controls[0], controls[1]
        if reset:
            return False
        if not act:
            return prior_output
        if not 1 <= count <= (99 if op == "XMOV" and not byt else 9999 if op == "XMOV" else 255 if width == 1 else 16384):
            return True
        _range(memory, table, count * width, write=bool(read_write))
        _range(memory, data, multiple * width, write=bool(not read_write))
        _range(memory, index_address, multiple * width)
        indices = []
        for n in range(multiple):
            if checkpoint is not None and n % 256 == 0:
                checkpoint()
            indices.append(_number(memory, Address(index_address.area, index_address.byte + n * width), width, read_byte))
        bad = any(index >= count for index in indices)
        pending_writes = []
        for n, index in enumerate(indices):
            if checkpoint is not None and n % 256 == 0:
                checkpoint()
            if index >= count:
                continue
            table_item = Address(table.area, table.byte + index * width)
            data_item = Address(data.area, data.byte + n * width)
            if read_write:
                payload = _read(memory, data_item, width, read_byte)
                pending_writes.append((table_item, payload))
            else:
                payload = _read(memory, table_item, width, read_byte)
                pending_writes.append((data_item, payload))
        memory.write_many(pending_writes)
        return bad

    if op in {"DSCH", "DSCHB"}:
        if op == "DSCH":
            count, table, search_address, result_address = args
            byt, reset = controls
            width = 2 if byt else 1
            maximum = 9999 if byt else 99
        else:
            width, count_address, table, search_address, result_address = args
            reset = controls[0]
            count = _number(memory, count_address, width, read_byte)
            maximum = 255 if width == 1 else 16384
        if reset:
            return False
        if not act:
            return prior_output
        if width not in (1, 2, 4) or not 1 <= count <= maximum:
            return True
        _range(memory, table, count * width)
        sought_raw = _number(memory, search_address, width, read_byte)
        if op == "DSCH":
            sought = _decode_bcd(sought_raw, width)
            values = []
            for n in range(count):
                if checkpoint is not None and n % 256 == 0:
                    checkpoint()
                values.append(_decode_bcd(_number(memory, Address(table.area, table.byte + n * width), width, read_byte), width))
        else:
            sought = sought_raw
            values = []
            for n in range(count):
                if checkpoint is not None and n % 256 == 0:
                    checkpoint()
                values.append(_number(memory, Address(table.area, table.byte + n * width), width, read_byte))
        try:
            index = values.index(sought)
        except ValueError:
            return True
        memory._offset(result_address, width, write=True)
        _write_number(memory, result_address, index, width)
        return False
    raise ValueError(f"Unsupported indexed transfer: {op}")


def _range(memory: MemoryStore, address: Address, size: int, write: bool = False) -> None:
    memory._offset(address, size, write=write)
