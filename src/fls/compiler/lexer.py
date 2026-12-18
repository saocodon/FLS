"""Line-preserving lexical helpers for FANUC mnemonic source."""
from dataclasses import dataclass
import re
from fls.domain.diagnostics import SourceSpan


@dataclass(frozen=True, slots=True)
class SourceLine:
    number: int
    text: str
    code: str
    column: int
    symbol: str = ""
    relay_comment: str = ""
    net_comment: str = ""
    comment_column: int | None = None
    annotation_error: str | None = None

    @property
    def span(self) -> SourceSpan:
        return SourceSpan(self.number, self.column)


def lex(source: str) -> tuple[SourceLine, ...]:
    if source.startswith("\ufeff"):
        source = source[1:]
    if len(source.encode("utf-8")) > 2_000_000:
        raise ValueError("Mã nguồn vượt giới hạn 2 MB")
    result = []
    for number, original in enumerate(source.splitlines(), 1):
        semicolon = original.find(";")
        raw_code = original if semicolon < 0 else original[:semicolon]
        annotations = "" if semicolon < 0 else original[semicolon + 1:]
        prefix = re.match(r"^\s*N\d+:\s*", raw_code, flags=re.IGNORECASE)
        prefix_length = prefix.end() if prefix else 0
        body = raw_code[prefix_length:]
        leading = len(body) - len(body.lstrip())
        code = body.strip()
        symbol = relay_comment = net_comment = ""
        annotation_error = None
        if semicolon >= 0:
            quoted_matches = re.findall(r'"((?:[^"]|"")*)"', annotations)
            unquoted = re.sub(r'"(?:[^"]|"")*"', " ", annotations)
            symbol_matches = re.findall(r"\(([^()]*)\)", unquoted)
            net_matches = re.findall(r"\[([^\]]*)\]", unquoted)
            malformed = (unquoted.count("(") != unquoted.count(")") or
                         unquoted.count("[") != unquoted.count("]") or
                         annotations.count('"') % 2 != 0)
            if len(symbol_matches) > 1 or len(net_matches) > 1 or len(quoted_matches) > 1 or malformed:
                annotation_error = "Conflicting or malformed inline comment fields."
            symbol = symbol_matches[0].strip() if symbol_matches else ""
            net_comment = net_matches[0].strip() if net_matches else ""
            relay_comment = quoted_matches[0].replace('""', '"') if quoted_matches else ""
        if code or net_comment:
            result.append(SourceLine(number, original, code,
                prefix_length + leading + 1, symbol, relay_comment, net_comment,
                semicolon + 2 if semicolon >= 0 else None, annotation_error))
    return tuple(result)
