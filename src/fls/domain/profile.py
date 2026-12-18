"""PMC A/B/C/D profile address ranges transcribed from manual table 2.1.6."""
from __future__ import annotations
import re
from dataclasses import dataclass
from fls.domain.memory import AreaSpec
from fls.domain.immutable import FrozenMapping


# Legacy PMC models documented in B-61863E/14. Their ladder language is the
# predecessor of the 0i-F/30i-B catalog; for simulation they use Memory-A
# address ranges (the smallest transcribed profile) plus machine-managed I/O
# passthrough for X/Y 1000..1127, and do not enable the extended SUB 221..345
# option.
LEGACY_PMC_MODELS = frozenset({
    "PMC-RA1", "PMC-RA2",
    "PMC-PA1", "PMC-PA3",
    "PMC-SA1", "PMC-SA2", "PMC-SA3", "PMC-SA5",
    "PMC-SB", "PMC-SB2", "PMC-SB3", "PMC-SB4", "PMC-SB5", "PMC-SB6", "PMC-SB7",
    "PMC-SC", "PMC-SC3", "PMC-SC4",
    "PMC-NB", "PMC-NB2", "PMC-NB6",
})

_MODERN_CONTROLLER = re.compile(
    r"(?:0I-F|30I-B|31I-B|32I-B|35I-B)\s+PMC\(MEM-([ABCD])\)")


MODERN_PMC_CONTROLLERS = ("0I-F", "30I-B", "31I-B", "32I-B", "35I-B")


def is_known_controller(controller_type: str | None) -> bool:
    """Return whether the controller name is a recognized modern or legacy PMC."""
    controller = (controller_type or "").upper()
    if controller in LEGACY_PMC_MODELS:
        return True
    return any(controller == name or controller.startswith(name + " ")
               for name in MODERN_PMC_CONTROLLERS)


def is_legacy_controller(controller_type: str | None) -> bool:
    """Return whether a full-options controller identifies a legacy PMC model."""
    return (controller_type or "").upper() in LEGACY_PMC_MODELS


def controller_profile(controller_type: str | None) -> PMCProfile | None:
    """Resolve a full-options controller name to a simulated memory profile."""
    controller = (controller_type or "").upper()
    match = _MODERN_CONTROLLER.fullmatch(controller)
    if match:
        return memory_profile(match.group(1),
                              machine_managed_io_passthrough=controller.startswith("0I-F PMC("))
    if controller in LEGACY_PMC_MODELS:
        return memory_profile("A", extended=False, machine_managed_io_passthrough=True)
    return None


# B-64513EN/01, §2.1.9 (printed pp. 66–69): SUB 221 through 345 are
# marked with the Extended PMC Ladder Instruction Function symbol.  This is
# a distinct option from memory capacity and from the D10000 persistence
# expansion option.
EXTENDED_PMC_LADDER_SUBS = frozenset(range(221, 346))


def sub_available(sub_id: int, *, extended_ladder: bool) -> bool:
    """Return whether a catalogued SUB's manual option predicate is met."""
    if sub_id < 0:
        raise ValueError("SUB identifier must be non-negative")
    return sub_id not in EXTENDED_PMC_LADDER_SUBS or extended_ladder


@dataclass(frozen=True, slots=True)
class PMCProfile:
    name: str
    areas: FrozenMapping[str, AreaSpec]
    extended: bool = True
    timers: tuple[tuple[int, int], ...] = ()
    counters: tuple[tuple[int, int], ...] = ()
    version: str = "B-64513EN-01-table-2.1.6"
    manual_section: str = "2.1.6"
    manual_page: int = 54
    machine_managed_io_passthrough: bool = False
    nonvolatile_expansion_40kb: bool = False

    def supports_sub(self, sub_id: int) -> bool:
        """Evaluate instruction option availability independently of memory size."""
        return sub_available(sub_id, extended_ladder=self.extended)

    @property
    def result_register_base(self) -> str:
        """System byte used by Chapter 4 arithmetic/compare result flags."""
        return "R9000" if self.name in {"A", "B"} else "Z0"


def _area(intervals: tuple[tuple[int, int], ...], writable=True) -> AreaSpec:
    return AreaSpec(min(x[0] for x in intervals), max(x[1] for x in intervals), writable, intervals)


def memory_profile(name: str = "D", *, extended: bool = True,
                   machine_managed_io_passthrough: bool = False,
                   nonvolatile_expansion_40kb: bool = False) -> PMCProfile:
    name = name.upper()
    if name not in {"A", "B", "C", "D"}:
        raise ValueError("Profile phải là A, B, C hoặc D")
    if nonvolatile_expansion_40kb and name not in {"C", "D"}:
        raise ValueError("Tùy chọn Nonvolatile PMC data table area expansion 40KB chỉ áp dụng cho Memory-C/D")
    ios = ((0, 127), (200, 327), (400, 527), (600, 727))
    f_g = ((0, 767),) + tuple((i * 1000, i * 1000 + 767) for i in range(1, 10))
    max_r = {"A": 1499, "B": 7999, "C": 15999, "D": 59999}[name]
    max_d = {"A": 2999, "B": 9999, "C": 19999, "D": 59999}[name]
    max_a = {"A": 249, "B": 249, "C": 499, "D": 749}[name]
    max_t = {"A": 79, "B": 499, "C": 999, "D": 999}[name]
    max_c = {"A": 79, "B": 399, "C": 799, "D": 1199}[name]
    max_fixed_c = {"A": 5039, "B": 5199, "C": 5399, "D": 5599}[name]
    max_k = {"A": 19, "B": 99, "C": 199, "D": 299}[name]
    max_p = 512 if name == "A" else 5000
    areas = {
        "X": AreaSpec(0, 1127 if machine_managed_io_passthrough else 727, True,
                      ios + (((1000, 1127),) if machine_managed_io_passthrough else ())),
        "Y": AreaSpec(0, 1127 if machine_managed_io_passthrough else 727, True,
                      ios + (((1000, 1127),) if machine_managed_io_passthrough else ())),
        "F": _area(f_g), "G": _area(f_g),
        "M": _area(((0, 767),)), "N": _area(((0, 767),)),
        "R": _area(((0, max_r),) if name in {"A", "B"} else ((0, max_r),) + (((9000, 9499),) if name == "B" else ()),
                  writable=name not in {"A", "B"}),
        "E": _area(((0, 9999),)), "A": _area(((0, max_a),) + ((9000, 9000 + max_a),)),
        "T": _area(((0, max_t), (9000, 9000 + max_t))),
        "C": _area(((0, max_c), (5000, max_fixed_c))),
        "K": _area(((0, max_k), (900, 999))), "D": _area(((0, max_d),)),
        "L": _area(((1, 9999),), writable=False), "P": _area(((1, max_p),), writable=False),
    }
    if name != "A": areas["S"] = _area(((1, 2000),), writable=False)
    if name in {"A", "B"}:
        areas["R"] = _area(((0, max_r), (9000, 9499)), writable=True)
    else:
        areas["Z"] = _area(((0, 499),), writable=True)
    # X/Y 1000..1127 are reserved to PMC management, not ordinary I/O.
    # Timer/counter ordinary and fixed ranges are included in their descriptors.
    timer_ranges = ((0, max_t), (9000, 9000 + max_t))
    counter_ranges = ((0, max_c), (5000, max_fixed_c))
    return PMCProfile(name, FrozenMapping(areas), extended, timer_ranges, counter_ranges,
                      machine_managed_io_passthrough=machine_managed_io_passthrough,
                      nonvolatile_expansion_40kb=nonvolatile_expansion_40kb)
