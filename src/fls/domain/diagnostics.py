"""Stable diagnostics shared by compiler, engine and UI."""
from dataclasses import dataclass
from enum import StrEnum


class Severity(StrEnum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


@dataclass(frozen=True, slots=True)
class SourceSpan:
    line: int
    column: int = 1
    end_line: int | None = None
    end_column: int | None = None

    def __post_init__(self) -> None:
        if self.line < 1 or self.column < 1:
            raise ValueError("Vị trí nguồn phải bắt đầu từ 1")


@dataclass(frozen=True, slots=True)
class Diagnostic:
    code: str
    severity: Severity
    message: str
    span: SourceSpan | None = None
    manual_section: str | None = None
    manual_page: int | None = None
    remediation: str | None = None

    @property
    def blocks_load(self) -> bool:
        return self.severity is Severity.ERROR
