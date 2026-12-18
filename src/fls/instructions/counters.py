"""Variable and fixed counter families from Chapter 4.4."""
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore


def execute_counter(op: str, args: tuple, memory: MemoryStore, profile_name: str,
                    encoding: str, controls: tuple[bool, ...], act: bool,
                    states: dict) -> bool:
    number = args[0]
    maximum = {"A": 20, "B": 100, "C": 200, "D": 300}[profile_name]
    counter_id = number if op in {"CTR", "CTRB"} else (op, number)
    if (op in {"CTR", "CTRB"} and number > maximum) or len(controls) < 3:
        raise ValueError(f"{op}: number or CNO/UPD/RST control condition is invalid")
    cno, down, reset = controls[-3:]
    if op == "CTR":
        preset_address, current_address, width = Address("C", (number - 1) * 4), Address("C", (number - 1) * 4 + 2), 2
    elif op == "CTRB":
        preset_address, current_address, width = None, Address("C", 5000 + (number - 1) * 2), 2
    else:
        preset_address, current_address = args
        width = 2 if op == "CTRC" else 4
    previous, output = states.get(counter_id, (False, False))
    if reset or (act and not previous):
        bcd = op == "CTR" and encoding == "bcd"
        preset = args[1] if op == "CTRB" else memory.read_bcd(preset_address, 2) if bcd else memory.read(preset_address, width)
        register_width = 2 if op in {"CTR", "CTRB"} else (4 if op == "CTRC" else 6)
        memory._offset(current_address, register_width, write=True)
        current = memory.read_bcd(current_address, 2) if bcd else memory.read(current_address, width)
        limit = (9999 if bcd else 32767) if width == 2 else 2147483647
        if preset > limit or current > limit:
            raise ValueError("CTR: preset or current value is outside the supported range")
        initial = 1 if cno else 0
        if preset < initial:
            raise ValueError("CTR: preset is less than the initial value")
        if reset:
            current, output = (preset if down else initial), False
        else:
            current = (preset if current <= initial else current - 1) if down else (initial if current >= preset else current + 1)
            output = current == (initial if down else preset)
        if bcd:
            encoded = sum((current // (10 ** n) % 10) << (n * 4) for n in range(4))
            memory.write(current_address, encoded, 2)
        else:
            memory.write(current_address, current, width)
    states[counter_id] = (act, output)
    return output
