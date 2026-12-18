"""Readable diagnostics with full-options network and manual context."""
from __future__ import annotations

import re


def format_diagnostics(diagnostics, source: str) -> tuple[str, str]:
    lines = source.splitlines()
    network_by_line = {}
    network = None
    for number, line in enumerate(lines, 1):
        match = re.match(r"^\s*(N\d+)\s*:", line, re.IGNORECASE)
        if match:
            network = match.group(1).upper()
        network_by_line[number] = network
    errors = [item for item in diagnostics if getattr(item.severity, "value", item.severity) == "error"]
    warnings = [item for item in diagnostics if getattr(item.severity, "value", item.severity) == "warning"]
    summary = f"{len(errors)} lỗi · {len(warnings)} cảnh báo" if errors or warnings else "Không có lỗi."
    detail = []
    for item in diagnostics:
        span = item.span
        line_number = span.line if span else None
        location = []
        if line_number is not None:
            location.append(f"dòng {line_number}")
            if network_by_line.get(line_number):
                location.append(network_by_line[line_number])
        manual = (f"§{item.manual_section}" if item.manual_section else "")
        if item.manual_page:
            manual += f" trang {item.manual_page}"
        prefix = f"{item.severity.value.upper()} {item.code}"
        if location:
            prefix += " · " + " · ".join(location)
        detail.append(prefix + ": " + item.message + (f" · {manual}" if manual else ""))
        if item.remediation:
            detail.append("  Cách khắc phục: " + item.remediation)
    return summary, "\n".join(detail)
