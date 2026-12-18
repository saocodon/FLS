"""Search HIEN mnemonic, symbol/comment metadata and simulated messages."""
from dataclasses import dataclass
import re

from fls.compiler.lexer import lex
from fls.domain.addresses import Address


@dataclass(frozen=True, slots=True)
class SearchHit:
    line: int
    address: str | None = None
    category: str = "source"


def search_source(source: str, query: str, *, symbols=None, messages=None) -> SearchHit | None:
    needle = query.strip().casefold()
    if not needle:
        return None
    lines = lex(source)
    try:
        normalized_address = str(Address.parse(query.strip()))
    except ValueError:
        normalized_address = None
    if normalized_address:
        pattern = re.compile(rf"\b{re.escape(normalized_address)}\b", re.IGNORECASE)
        source_line = next((line for line in lines if pattern.search(line.code)), None)
        if source_line:
            return SearchHit(source_line.number, normalized_address, "address")

    matched_message = next((address for address, message in (messages or {}).items()
                            if needle in address.casefold() or needle in message.text.casefold()), None)
    if matched_message:
        display_line = next((line for line in lines
                             if re.match(r"^SUB\s+41\b", line.code, re.IGNORECASE)), None)
        if display_line:
            return SearchHit(display_line.number, matched_message, "message")

    for address, info in (symbols or {}).items():
        values = (address, getattr(info, "symbol", ""), getattr(info, "comment1", ""),
                  getattr(info, "comment2", ""))
        if any(needle in value.casefold() for value in values if value):
            pattern = re.compile(rf"\b{re.escape(address)}\b", re.IGNORECASE)
            source_line = next((line for line in lines if pattern.search(line.text)), None)
            if source_line:
                return SearchHit(source_line.number, address, "symbol")

    for line in lines:
        if needle in line.text.casefold():
            match = re.search(r"\b([A-Za-z]\d+(?:\.[0-7])?)\b", line.code)
            address = None
            if match:
                try:
                    address = str(Address.parse(match.group(1)))
                except ValueError:
                    pass
            return SearchHit(line.number, address, "source")
    return None
