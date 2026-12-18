"""Syntax highlighting for the FANUC mnemonic source editor."""
import re

from PySide6.QtGui import QColor, QSyntaxHighlighter, QTextCharFormat


class MnemonicHighlighter(QSyntaxHighlighter):
    """Highlight instructions, operands, symbols, and FANUC document comments."""

    def __init__(self, document):
        super().__init__(document)
        self.rules = []
        self._add(r"^\s*(?:SUB\s+\d+|N\d+\s*:)", "#72c7ff", bold=True)
        self._add(r"\b(?:RD(?:\.NOT)?(?:\.STK)?|AND(?:\.NOT|\.STK)?|OR(?:\.NOT|\.STK)?|"
                  r"WRT(?:\.NOT)?|SET|RST|RDPT(?:\.STK)?|RDNT(?:\.STK)?|ANDPT|ORPT|ANDNT|ORNT|PUSH|POP)\b",
                  "#f0c674", bold=True)
        self._add(r"\b(?:[XYFMGNR EATCKDZ]\d+(?:\.\d+)?|K\d+|#\d+)\b".replace(" ", ""),
                  "#8bd49c")
        self._add(r"\b(?:TMR|TMRB|CTR|CTRC|CTRD|CTRB|DISPB|WINDR|WINDW|PARI|SFT)\b",
                  "#d7a8ff", bold=True)
        self._add(r"\$\d+\s+'[^']*'", "#91a7a0")
        self._add(r"\([^()]*\)", "#91a7a0")
        self._add(r";.*$", "#91a7a0")
        self._add(r"'[^']*'", "#91a7a0")

    def _add(self, pattern, color, *, bold=False):
        fmt = QTextCharFormat()
        fmt.setForeground(QColor(color))
        if bold:
            fmt.setFontWeight(700)
        self.rules.append((re.compile(pattern, re.IGNORECASE), fmt))

    def highlightBlock(self, text):
        for pattern, fmt in self.rules:
            for match in pattern.finditer(text):
                self.setFormat(match.start(), match.end() - match.start(), fmt)


def manual_pdf_page(printed_page: int) -> int:
    """Convert the manual's printed page number to its 1-based PDF page."""
    if printed_page < 1:
        raise ValueError("Printed page must be positive")
    # The supplied B-64513EN/01 PDF has 22 pages of front matter before
    # the manual's printed pagination begins (verified at pp. 210 and 499).
    return printed_page + 22
