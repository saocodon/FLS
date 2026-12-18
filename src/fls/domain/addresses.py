"""Canonical PMC memory addresses and typed source operands."""
from dataclasses import dataclass
import re

AREAS = frozenset("ABCDEFGIJKLMNPRSTUVWXYZ")
BIT_RE = re.compile(r"^([A-Z])\s*(\d+)\s*\.\s*([0-7])$", re.IGNORECASE)
BYTE_RE = re.compile(r"^([A-Z])\s*(\d+)$", re.IGNORECASE)


@dataclass(frozen=True, order=True, slots=True)
class Address:
    area: str
    byte: int
    bit: int | None = None

    def __post_init__(self) -> None:
        area = self.area.upper()
        if area not in AREAS or self.byte < 0 or (self.bit is not None and not 0 <= self.bit <= 7):
            raise ValueError("Địa chỉ PMC không hợp lệ")
        object.__setattr__(self, "area", area)

    @property
    def is_bit(self) -> bool:
        return self.bit is not None

    def __str__(self) -> str:
        return f"{self.area}{self.byte}" + (f".{self.bit}" if self.bit is not None else "")

    @classmethod
    def parse(cls, text: str, *, bit_required: bool | None = None) -> "Address":
        text = text.strip()
        match = BIT_RE.fullmatch(text)
        if match:
            return cls(match.group(1).upper(), int(match.group(2)), int(match.group(3)))
        match = BYTE_RE.fullmatch(text)
        if match and bit_required is not True:
            return cls(match.group(1).upper(), int(match.group(2)))
        raise ValueError(f"Địa chỉ không hợp lệ: {text}")


@dataclass(frozen=True, slots=True)
class IntegerOperand:
    value: int


@dataclass(frozen=True, slots=True)
class LabelOperand:
    value: int


def checked_range(start: int, width: int, limit: int) -> range:
    if start < 0 or width <= 0 or start > limit or width > limit - start:
        raise ValueError("Dải địa chỉ vượt giới hạn")
    return range(start, start + width)
