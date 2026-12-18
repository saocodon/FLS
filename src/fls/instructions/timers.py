"""Virtual-time timer and stopwatch operations from FANUC Chapter 4.3."""
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore


def execute_variable_timer(number: int, memory: MemoryStore, profile_name: str,
                           virtual_time_ms: int, act: bool, states: dict) -> bool:
    maximum = {"A": 40, "B": 250, "C": 500, "D": 500}[profile_name]
    if number > maximum:
        raise ValueError(f"TMR {number} exceeds Memory-{profile_name} timer count")
    offset = 2 * (number - 1)
    setting = memory.read(Address("T", offset), 2)
    precision = memory.read(Address("T", 9000 + offset), 2)
    if setting > 32767 or precision not in range(6):
        raise ValueError(f"TMR {number}: invalid time setting or precision")
    unit = (48 if number <= 8 else 8) if precision == 0 else (1, 10, 100, 1000, 60000)[precision - 1]
    if act:
        started = states.setdefault(number, virtual_time_ms)
        return virtual_time_ms - started >= setting * unit
    states.pop(number, None)
    return False


def execute_tmrc(args: tuple, memory: MemoryStore, virtual_time_ms: int,
                 act: bool, states: dict, site: int) -> bool:
    accuracy, setting_address, register = args
    memory._offset(register, 4, write=True)
    setting = memory.read(setting_address, 2)
    if setting > 32767:
        raise ValueError("TMRC: setting exceeds 32767")
    if not act:
        states.pop(("TMRC", site), None)
        return False
    started = states.setdefault(("TMRC", site), virtual_time_ms)
    unit = (8, 48, 1000, 10000, 60000, 1, 10, 100)[accuracy]
    return virtual_time_ms - started >= max(1, setting) * unit


def execute_stopwatch(op: str, args: tuple, memory: MemoryStore, virtual_time_ms: int,
                      controls: tuple[bool, ...], act: bool, states: dict, site: int) -> bool:
    if not controls:
        raise ValueError(f"{op}: missing RST condition")
    setting, integration, register = args
    memory._offset(integration, 4, write=True)
    memory._offset(register, 2)
    if integration.area == register.area and integration.byte < register.byte + 2 and register.byte < integration.byte + 4:
        raise ValueError(f"{op}: integration and timer-register areas overlap")
    threshold = memory.read(setting, 4, signed=True) if isinstance(setting, Address) else setting
    value = memory.read(integration, 4, signed=True)
    if value < 0:
        raise ValueError(f"{op}: negative integration time")
    reset = bool(controls[-1])
    previous, last_time, remainder = states.get(site, (False, virtual_time_ms, 0))
    if reset:
        value, remainder = 0, 0
    elif previous:
        unit = 1 if op == "TMRST" else 1000
        elapsed = remainder + virtual_time_ms - last_time
        increment, remainder = divmod(elapsed, unit)
        value = min(2147483647, value + increment)
    memory.write(integration, value, 4, signed=True)
    states[site] = (act and not reset, virtual_time_ms, remainder)
    return not reset and threshold >= 0 and value >= threshold


def execute_fixed_timer(op: str, timer_number: int, preset_ms: int, profile_name: str,
                        virtual_time_ms: int, act: bool, states: dict) -> bool:
    maximum = {"A": 100, "B": 500, "C": 1000, "D": 1500}[profile_name]
    if timer_number > maximum:
        raise ValueError(f"{op}: timer number exceeds Memory-{profile_name}")
    previous_act, started_at, output = states.get(timer_number, (False, None, False))
    if op == "TMRB":
        if act:
            if not previous_act or started_at is None:
                started_at = virtual_time_ms
            output = virtual_time_ms - started_at >= preset_ms
        else:
            started_at, output = None, False
    else:
        if act:
            started_at, output = None, True
        elif previous_act:
            started_at, output = virtual_time_ms, True
        elif started_at is not None:
            output = virtual_time_ms - started_at < preset_ms
        else:
            output = False
    states[timer_number] = (act, started_at, output)
    return output
