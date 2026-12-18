"""Lossless access to sections of a FANUC full-options mnemonic file.

The original bytes are retained: decoding is only used for the editable ladder
and for display metadata. Unknown sections are never interpreted or rewritten.
"""
from __future__ import annotations

from dataclasses import dataclass
from difflib import SequenceMatcher, unified_diff
from typing import Mapping
import re

from fls.domain.addresses import Address
from fls.domain.immutable import FrozenMapping


_MARKER = re.compile(rb"^%@([^\r\n]*)\s*$")
_ENTRY = re.compile(r"^\s*([A-Za-z]\d+(?:\.[0-7])?)(?:\s+(.*?))?\s*$")
_COMMENT = re.compile(r"^\s*\$([12])\s+'((?:\$'|\$\$|[^'])*)'(?:\s+'((?:\$'|\$\$|[^'])*)')?")
_NETWORK = re.compile(r"^\s*N(\d+)\s*:", re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class SymbolInfo:
    symbol: str = ""
    comment1: str = ""
    comment2: str = ""
    inline_symbol: str = ""
    inline_comment: str = ""
    net_comment: str = ""
    source_conflicts: tuple[str, ...] = ()
    inline_source_span: tuple[int, int] | None = None


@dataclass(frozen=True, slots=True)
class ProfileMetadata:
    controller_type: str | None
    counter_data_type: str | None
    parameters: Mapping[str, str]
    encoding_confidence: str


@dataclass(frozen=True, slots=True)
class MessageEntry:
    address: str
    code: int
    text: str


@dataclass(frozen=True, slots=True)
class Section:
    name: str
    start: int
    content_start: int
    content_end: int
    end: int


class FanucDocument:
    """A full-options document; only the ladder section can be replaced."""

    def __init__(self, raw: bytes, *, encoding: str | None = None):
        self.raw = raw
        if not raw.startswith(b"%@A"):
            raise ValueError("Không phải tệp FANUC full-options (%@A).")
        if encoding is None:
            try:
                raw.decode("utf-8")
                encoding = "utf-8"
                encoding_confidence = "utf-8-validated"
            except UnicodeDecodeError:
                # A lossless byte-to-character mapping; it does not claim to
                # identify the machine's actual legacy code page.
                encoding = "latin-1"
                encoding_confidence = "unknown-legacy-codepage"
        else:
            encoding_confidence = "explicit"
        self.encoding = encoding
        self.encoding_confidence = encoding_confidence
        lines = raw.splitlines(keepends=True)
        sections = []
        offset = 0
        open_section = None
        for line in lines:
            stripped = line.rstrip(b"\r\n")
            marker = _MARKER.fullmatch(stripped)
            if open_section is not None:
                if stripped == b"%":
                    name, start, content_start = open_section
                    sections.append(Section(name, start, content_start, offset, offset + len(line)))
                    open_section = None
                elif marker:
                    raise ValueError("Section FANUC chưa kết thúc trước marker tiếp theo.")
            elif marker:
                name = marker.group(1).decode("ascii", errors="strict")
                if name not in {"A", "E"}:
                    open_section = (name, offset, offset + len(line))
            offset += len(line)
        if open_section is not None:
            raise ValueError("Section FANUC chưa có dòng kết thúc %.")
        self.sections = tuple(sections)
        ladder = [section for section in sections if section.name == "3"]
        if len(ladder) != 1:
            raise ValueError("Tệp phải có đúng một section Ladder %@3.")
        self.ladder_section = ladder[0]
        self.ladder_bytes = raw[ladder[0].content_start:ladder[0].content_end]
        self.ladder_text = self.ladder_bytes.decode(encoding)
        self.symbols = self._read_symbols()
        self.profile = self._read_profile()
        self.messages = self._read_messages()

    @property
    def editor_text(self) -> str:
        # QTextDocument normalizes line endings.
        return self.ladder_text.replace("\r\n", "\n").replace("\r", "\n")

    def _read_symbols(self) -> dict[str, SymbolInfo]:
        result: dict[str, SymbolInfo] = {}
        for section in self.sections:
            if section.name != "2-C2":
                continue
            current = None
            text = self.raw[section.content_start:section.content_end].decode(self.encoding)
            for line in text.splitlines():
                comment = _COMMENT.match(line)
                if comment and current is not None:
                    old = result[current]
                    value = comment.group(2).replace("$'", "'").replace("$$", "$")
                    second = comment.group(3)
                    if second is not None:
                        second = second.replace("$'", "'").replace("$$", "$")
                    result[current] = SymbolInfo(old.symbol,
                        value if comment.group(1) == "1" else old.comment1,
                        value if comment.group(1) == "2" else (second if second is not None else old.comment2))
                    continue
                entry = _ENTRY.match(line)
                if entry:
                    try:
                        current = str(Address.parse(entry.group(1)))
                    except ValueError:
                        current = None
                        continue
                    result[current] = SymbolInfo((entry.group(2) or "").strip())
                else:
                    current = None
        return result

    def _section_text(self, name: str) -> str:
        for section in self.sections:
            if section.name == name:
                return self.raw[section.content_start:section.content_end].decode(self.encoding)
        return ""

    def _read_profile(self) -> ProfileMetadata:
        parameters: dict[str, str] = {}
        for line in self._section_text("0").splitlines():
            match = re.match(r"^\s*(\d+)\s+(.+?)\s*$", line)
            if match:
                parameters[match.group(1)] = match.group(2)
        return ProfileMetadata(
            controller_type=parameters.get("4"),
            counter_data_type=parameters.get("2"),
            parameters=FrozenMapping(parameters),
            encoding_confidence=self.encoding_confidence,
        )

    def _read_messages(self) -> Mapping[str, MessageEntry]:
        result: dict[str, MessageEntry] = {}
        for line in self._section_text("4").splitlines():
            match = re.match(r"^\s*([A-Za-z]\d+(?:\.[0-7])?)\s+(\d+)\s*(.*?)\s*$", line)
            if not match:
                continue
            try:
                address = str(Address.parse(match.group(1), bit_required=True))
            except ValueError:
                continue
            result[address] = MessageEntry(address, int(match.group(2)), match.group(3))
        return FrozenMapping(result)

    def to_bytes(self, ladder_text: str | None = None) -> bytes:
        if ladder_text is None or ladder_text == self.editor_text:
            return self.raw
        original_lines = self.ladder_bytes.splitlines(keepends=True)
        old_lines = [line.rstrip(b"\r\n").decode(self.encoding) for line in original_lines]
        new_lines = ladder_text.replace("\r\n", "\n").replace("\r", "\n").splitlines()
        newline = b"\r\n" if b"\r\n" in self.ladder_bytes else b"\n"
        old_networks = self._network_ranges(old_lines)
        new_networks = self._network_ranges(new_lines)
        if old_networks:
            old_ids = [item[0] for item in old_networks]
            new_ids = [item[0] for item in new_networks]
            if old_ids != new_ids:
                raise ValueError("Network IDs and order must be preserved by full-options Save As")
            result = bytearray()
            old_cursor = new_cursor = 0
            for (network_id, old_start, old_end), (_, new_start, new_end) in zip(old_networks, new_networks):
                result.extend(self._splice_lines(original_lines[old_cursor:old_start],
                                                 old_lines[old_cursor:old_start],
                                                 new_lines[new_cursor:new_start], newline))
                result.extend(self._splice_lines(original_lines[old_start:old_end],
                                                 old_lines[old_start:old_end],
                                                 new_lines[new_start:new_end], newline))
                old_cursor, new_cursor = old_end, new_end
            result.extend(self._splice_lines(original_lines[old_cursor:], old_lines[old_cursor:],
                                             new_lines[new_cursor:], newline))
        else:
            result = self._splice_lines(original_lines, old_lines, new_lines, newline)
        if result and not result.endswith((b"\n", b"\r")):
            result.extend(newline)
        section = self.ladder_section
        return self.raw[:section.content_start] + bytes(result) + self.raw[section.content_end:]

    def network_diff(self, ladder_text: str) -> tuple[dict[str, object], ...]:
        """Describe changed numbered networks without rewriting protected data."""
        original_lines = self.ladder_bytes.splitlines(keepends=True)
        old_lines = [line.rstrip(b"\r\n").decode(self.encoding) for line in original_lines]
        new_lines = ladder_text.replace("\r\n", "\n").replace("\r", "\n").splitlines()
        old_networks, new_networks = self._network_ranges(old_lines), self._network_ranges(new_lines)
        if [item[0] for item in old_networks] != [item[0] for item in new_networks]:
            raise ValueError("Network IDs and order must be preserved by full-options Save As")
        changes = []
        for (network_number, old_start, old_end), (_, new_start, new_end) in zip(old_networks, new_networks):
            identity = f"N{network_number}"
            before = old_lines[old_start:old_end]
            after = new_lines[new_start:new_end]
            if before == after:
                continue
            diff = tuple(unified_diff(before, after, fromfile=f"{identity} original",
                                      tofile=f"{identity} edited", lineterm=""))
            changes.append({"network_id": identity,
                "before_bytes": sum(len(line) for line in original_lines[old_start:old_end]),
                "after_bytes": sum(len(line.encode(self.encoding) +
                    (b"\r\n" if b"\r\n" in self.ladder_bytes else b"\n")) for line in after),
                "diff": diff})
        return tuple(changes)

    @staticmethod
    def _network_ranges(lines: list[str]) -> list[tuple[str, int, int]]:
        starts = []
        for index, line in enumerate(lines):
            match = _NETWORK.match(line)
            if match:
                starts.append((match.group(1), index))
        return [(network_id, start, starts[n + 1][1] if n + 1 < len(starts) else len(lines))
                for n, (network_id, start) in enumerate(starts)]

    def _splice_lines(self, original_bytes: list[bytes], old_lines: list[str],
                      new_lines: list[str], fallback_newline: bytes) -> bytearray:
        result = bytearray()
        matcher = SequenceMatcher(None, old_lines, new_lines, autojunk=False)
        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag == "equal":
                result.extend(b"".join(original_bytes[i1:i2]))
                continue
            if tag == "delete":
                continue
            ending = next((line[len(line.rstrip(b"\r\n")):] for line in original_bytes[i1:i2]
                           if line.endswith((b"\r\n", b"\n", b"\r"))), fallback_newline)
            for line in new_lines[j1:j2]:
                result.extend(line.encode(self.encoding) + ending)
        return result
