"""Stable, viewport-painted Ladder rows with live state and force menus."""
from __future__ import annotations

from dataclasses import dataclass
from bisect import bisect_left
from functools import lru_cache
import os
from pathlib import Path
import re

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QFontDatabase, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import QGraphicsItem, QGraphicsLineItem, QGraphicsScene, QGraphicsView, QMenu

from fls.compiler.ladder_graph import Contact, Parallel, Series, build_rungs
from fls.compiler.lexer import lex
from fls.domain.addresses import Address
from fls.domain.fanuc_document import SymbolInfo
from fls.instructions.registry import SIGNED_ARITHMETIC, SIGNED_COMPARISONS, BITWISE_FUNCTIONS, BIT_POSITION_FUNCTIONS, BIT_SCAN_FUNCTIONS, TRANSFER_SCHEMAS

BG = QColor("#0d151b")
WIRE = QColor("#657986")
LIVE = QColor("#4df6a5")
TEXT = QColor("#edf4f5")
MUTED = QColor("#91a5ae")
FORCED = QColor("#ffd166")
FUNCTION = QColor("#162a36")
FUNCTION_EDGE = QColor("#48b9e8")
FUNCTION_WIDTH = 250
_FONT_REGISTERED = False


@lru_cache(maxsize=32)
def _cached_pen(rgba, width):
    return QPen(QColor.fromRgba(rgba), width, Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap)


def _pen(color, width):
    return _cached_pen(color.rgba(), width)


@lru_cache(maxsize=32)
def _font(size, bold=False):
    font = QFont("Consolas", size)
    font.setStyleHint(QFont.StyleHint.Monospace)
    font.setBold(bold)
    return font


def register_ladder_font():
    global _FONT_REGISTERED
    if _FONT_REGISTERED:
        return
    _FONT_REGISTERED = True
    if "Consolas" in QFontDatabase.families():
        return
    windows_dir = Path(os.environ.get("WINDIR", "C:/Windows"))
    font_path = windows_dir / "Fonts" / "consola.ttf"
    if font_path.is_file():
        QFontDatabase.addApplicationFont(str(font_path))


def _size(expr):
    if expr is None:
        return 110, 86
    if isinstance(expr, Contact):
        return 220, 160
    sizes = [_size(child) for child in expr.children]
    if isinstance(expr, Series):
        return sum(width for width, _ in sizes), max(height for _, height in sizes)
    return max(width for width, _ in sizes) + 150, sum(height for _, height in sizes) + 30 * (len(sizes) - 1)


def _contacts(expr):
    if isinstance(expr, Contact):
        return (expr,)
    if expr is None:
        return ()
    return tuple(contact for child in expr.children for contact in _contacts(child))


def _control_positions(rung, center):
    heights = [_size(expr)[1] for expr in rung.control_inputs]
    total = sum(heights) + 20 * max(0, len(heights) - 1)
    top = center - total / 2
    positions = []
    for height in heights:
        positions.append(top + height / 2)
        top += height + 20
    return positions


def _rung_expression_width(rung):
    return max((_size(expr)[0] for expr in rung.control_inputs), default=_size(rung.expression)[0])


@dataclass(frozen=True, slots=True)
class _ContactGeometry:
    contact: Contact
    cx: float
    y: float
    hitbox: QRectF


def rung_edit_targets(rung, program):
    """Return source-backed edit targets exposed by a rendered rung."""
    targets = []
    expression = rung.expression
    contacts = _contacts(expression)
    for contact in contacts:
        targets.append((f"Contact {contact.address} · line {contact.line}", contact.line))
    def parallel_branches(expr):
        if isinstance(expr, Parallel):
            yield expr
            for child in expr.children:
                yield from parallel_branches(child)
        elif isinstance(expr, Series):
            for child in expr.children:
                yield from parallel_branches(child)
    branches = tuple(parallel_branches(expression))
    if branches:
        branch_contacts = tuple(contact for branch in branches
                                 for child in branch.children[1:]
                                 for contact in _contacts(child))
        for contact in branch_contacts:
            targets.append((f"Branch logic · line {contact.line}", contact.line))
    if 0 <= rung.coil_index < len(program.instructions):
        targets.append((f"Coil {rung.coil_address or rung.coil_opcode} · line {rung.line}", rung.line))
    if rung.function_index is not None and 0 <= rung.function_index < len(program.instructions):
        targets.append((f"{rung.function_opcode} block / operand · line {program.instructions[rung.function_index].span.line}",
                        program.instructions[rung.function_index].span.line))
    if rung.net_comment and rung.network_id:
        current_network = None
        for line in lex(program.source):
            header = re.match(r"^\s*(N\d+)\s*:", line.text, re.IGNORECASE)
            if header:
                current_network = header.group(1).upper()
            if current_network == rung.network_id.upper() and line.net_comment:
                targets.append((f"Network comment · line {line.number}", line.number))
    # Keep target order but avoid duplicate menu items when a contact line is
    # also the originating network/comment line.
    return tuple(dict.fromkeys(targets))


class LadderRungItem(QGraphicsItem):
    """One stable scene item per rung; Qt clips paint calls to the viewport."""

    def __init__(self, rung, right, height, coil_x, expression_width):
        super().__init__()
        self.rung = rung
        self.right = right
        self.height = height
        self.center = height / 2
        self.coil_x = coil_x
        self.expression_width = expression_width
        self.function_index = rung.function_index
        self.function_opcode = rung.function_opcode
        self.function_operands = rung.function_operands
        self.contacts = (tuple(contact for expr in rung.control_inputs for contact in _contacts(expr))
                         if rung.control_inputs else _contacts(rung.expression))
        self.contact_geometry: list[_ContactGeometry] = []
        self.local_hitboxes: list[tuple[QRectF, str, int]] = []
        self.label_bounds: dict[str, QRectF] = {}
        self.paint_count = 0
        self.last_live_segment_count = 0
        self._data = None
        self._signature = None
        self.symbols = {}
        self.label_mode = 2
        if rung.control_inputs:
            for expr, y in zip(rung.control_inputs, _control_positions(rung, self.center)):
                self._layout_expr(expr, 148, y)
        else:
            self._layout_expr(rung.expression, 148, self.center)
        coil_hit = QRectF(coil_x - 72, self.center - 78, 144, 132)
        if rung.coil_opcode != "FUNCTION":
            self.local_hitboxes.append((coil_hit, rung.coil_address, rung.line))
            self.label_bounds[rung.coil_address] = QRectF(coil_x - 54, self.center - 76, 138, 26)
        self.setPos(0, 0)

    def _layout_expr(self, expr, x, y):
        if expr is None:
            return
        width, height = _size(expr)
        if isinstance(expr, Contact):
            cx = x + width / 2
            hitbox = QRectF(cx - 75, y - 70, 150, 112)
            self.contact_geometry.append(_ContactGeometry(expr, cx, y, hitbox))
            self.local_hitboxes.append((hitbox, expr.address, expr.line))
            self.label_bounds[expr.address] = QRectF(cx - 55, y - 69, 112, 25)
        elif isinstance(expr, Series):
            cursor = x
            for child in expr.children:
                self._layout_expr(child, cursor, y)
                cursor += _size(child)[0]
        else:
            heights = [_size(child)[1] for child in expr.children]
            top = y - height / 2
            branch_x = x + 42
            for child, child_height in zip(expr.children, heights):
                cy = top + child_height / 2
                self._layout_expr(child, branch_x + 24, cy)
                top += child_height + 30

    def boundingRect(self):
        return QRectF(0, 0, self.right + 1, self.height)

    def address_at(self, point):
        local = self.mapFromScene(point)
        for rect, address, line in reversed(self.local_hitboxes):
            if rect.contains(local):
                return address, line
        return None

    @staticmethod
    def _bit(values, address, index):
        if not values or "." not in address:
            return None
        byte_key, bit = address.rsplit(".", 1)
        state = values.get(byte_key)
        return bool(state[index] & (1 << int(bit))) if state else None

    def set_observation(self, data):
        signature = []
        for contact in self.contacts:
            signature.extend((contact.index, data["trace"].get(contact.index),
                              data["marks"].get(contact.index),
                              self._bit(data["values"], contact.address, 0),
                              self._bit(data["values"], contact.address, 1),
                              data["forces"].get(contact.address, "absent")))
        signature.extend((data["values"].get(self.rung.coil_address.rsplit(".", 1)[0]),
                          data["marks"].get(self.rung.coil_index),
                          data["forces"].get(self.rung.coil_address, "absent"),
                          data["cycle"] > 0))
        if self.function_index is not None:
            signature.extend((data["trace_results"].get(self.function_index, False),
                              data["marks"].get(self.function_index)))
        signature = tuple(signature)
        self._data = data
        if signature != self._signature:
            self._signature = signature
            self.update()

    def _pen(self, color, width=4):
        return _pen(color, width + (1 if color == LIVE else 0))

    def _line(self, painter, x1, y1, x2, y2, live=False, width=4):
        color = LIVE if live else WIRE
        painter.setPen(self._pen(color, width))
        painter.drawLine(QPointF(x1, y1), QPointF(x2, y2))
        if live:
            self.last_live_segment_count += 1

    def _text(self, painter, x, y, value, size=18, color=TEXT, bold=False):
        font = _font(size, bold)
        painter.setFont(font)
        painter.setPen(color)
        painter.drawText(QPointF(x, y), value)

    def _trace_condition(self, contact):
        trace = self._data["trace"] if self._data else {}
        return bool(trace.get(contact.index, False))

    def _metadata(self, painter, address, x, y):
        info = self.symbols.get(address)
        if not info:
            return
        label = (info.symbol or info.inline_symbol) if self.label_mode in (1, 2, 3) else ""
        if label:
            font = _font(13)
            painter.setFont(font)
            painter.setPen(MUTED)
            painter.drawText(QPointF(x, y), QFontMetrics(font).elidedText(label, Qt.TextElideMode.ElideRight, 175))
        if self.label_mode == 3:
            comment = " · ".join(dict.fromkeys(part for part in
                (info.comment1, info.comment2, info.inline_comment) if part))
            if comment:
                font = _font(11)
                painter.setFont(font)
                painter.setPen(MUTED)
                painter.drawText(QPointF(x, y - 19), QFontMetrics(font).elidedText(comment, Qt.TextElideMode.ElideRight, 175))

    def _draw_expr(self, painter, expr, x, y, incoming):
        width, height = _size(expr)
        if expr is None:
            self._line(painter, x, y, x + width, y, incoming)
            return x + width, incoming
        if isinstance(expr, Contact):
            condition = self._trace_condition(expr)
            outgoing = incoming and condition
            cx = x + width / 2
            self._line(painter, x, y, cx - 28, y, incoming)
            self._line(painter, cx + 28, y, x + width, y, outgoing)
            self._line(painter, cx - 25, y - 26, cx - 25, y + 26, outgoing, 5)
            self._line(painter, cx + 25, y - 26, cx + 25, y + 26, outgoing, 5)
            if ".NOT" in expr.opcode:
                painter.setPen(self._pen(LIVE if outgoing else WIRE, 4))
                painter.drawLine(QPointF(cx - 34, y + 32), QPointF(cx + 34, y - 32))
            else:
                symbol = "↑" if "PT" in expr.opcode else "↓" if "NT" in expr.opcode else ""
                if symbol:
                    self._text(painter, cx - 10, y - 18, symbol, 19, LIVE if outgoing else MUTED)
            data = self._data
            forced = bool(data and expr.address in data["forces"])
            self._text(painter, cx - 55, y - 47, expr.address, 19,
                       FORCED if forced else TEXT, True)
            self._metadata(painter, expr.address, cx - 75, y - 68)
            executed = data is not None and expr.index in data["trace"]
            skipped = data is not None and data["marks"].get(expr.index) == "skipped"
            raw = self._bit(data["values"], expr.address, 0) if data else None
            if skipped:
                label = f"SKIP · I={int(raw)}" if raw is not None else "SKIP"
            elif executed and raw is not None:
                label = f"I={int(raw)} · {'CLOSED' if condition else 'OPEN'}"
            else:
                label = ("ON" if outgoing else "OFF") if executed else "—"
            self._text(painter, cx - 23, y + 65, label,
                       16, LIVE if raw is not None and raw else MUTED, True)
            if forced:
                self._text(painter, cx - 38, y + 48, "FORCE", 16, FORCED, True)
            return x + width, outgoing
        if isinstance(expr, Series):
            cursor, power = x, incoming
            for child in expr.children:
                cursor, power = self._draw_expr(painter, child, cursor, y, power)
            return cursor, power

        heights = [_size(child)[1] for child in expr.children]
        top = y - height / 2
        branch_x, join_x = x + 42, x + width - 42
        ys, outputs = [], []
        for child, child_height in zip(expr.children, heights):
            cy = top + child_height / 2
            ys.append(cy)
            self._line(painter, branch_x, cy, branch_x + 24, cy, incoming)
            end_x, branch_power = self._draw_expr(painter, child, branch_x + 24, cy, incoming)
            self._line(painter, end_x, cy, join_x, cy, branch_power)
            outputs.append(branch_power)
            top += child_height + 30
        self._line(painter, x, y, branch_x, y, incoming)
        self._line(painter, branch_x, min(ys), branch_x, max(ys), incoming)
        self._line(painter, join_x, min(ys), join_x, max(ys), any(outputs))
        self._line(painter, join_x, y, x + width, y, any(outputs))
        return x + width, any(outputs)

    def paint(self, painter, option, widget=None):
        self.paint_count += 1
        self.last_live_segment_count = 0
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        center = self.center
        number = f"{self.rung.number:02}"
        self._text(painter, 36, center + 5, number, 15, MUTED, True)
        if self.rung.net_comment:
            label = f"{self.rung.network_id or 'NETWORK'} · {self.rung.net_comment}"
            font = _font(13)
            painter.setFont(font)
            painter.setPen(MUTED)
            painter.drawText(QPointF(148, 19), QFontMetrics(font).elidedText(
                label, Qt.TextElideMode.ElideRight, max(150, self.right - 300)))
        active = bool(self._data and self._data["cycle"] > 0)
        if self.rung.control_inputs:
            end_x = 148 + _rung_expression_width(self.rung)
            flow = False
            for expr, y in zip(self.rung.control_inputs, _control_positions(self.rung, center)):
                self._line(painter, 108, y, 148, y, active)
                expr_end, input_flow = self._draw_expr(painter, expr, 148, y, active)
                self._line(painter, expr_end, y, end_x + 28, y, input_flow)
                flow = input_flow
        else:
            self._line(painter, 108, center, 148, center, active)
            end_x, flow = self._draw_expr(painter, self.rung.expression, 148, center, active)
        if self.function_index is not None:
            block_x = end_x + 28
            output = bool(self._data and self._data["trace_results"].get(self.function_index, False))
            if not self.rung.control_inputs:
                self._line(painter, end_x, center, block_x, center, flow)
            control_positions = _control_positions(self.rung, center)
            block = (QRectF(block_x, control_positions[0] - 55, FUNCTION_WIDTH,
                            control_positions[-1] - control_positions[0] + 110)
                     if control_positions else QRectF(block_x, center - 58, FUNCTION_WIDTH, 116))
            painter.setPen(_pen(LIVE if output else FUNCTION_EDGE, 4))
            painter.setBrush(FUNCTION)
            painter.drawRoundedRect(block, 5, 5)
            if control_positions:
                labels = (("CNO", "UPD", "RST", "ACT") if self.function_opcode in {"CTR", "CTRB", "CTRC", "CTRD"} else
                          ("RNO", "BYT", "DIR", "POS", "INC", "ACT") if self.function_opcode == "ROT" else
                          ("BYT", "CNV", "RST", "ACT") if self.function_opcode == "DCNV" else
                          ("SIN", "CNV", "RST", "ACT") if self.function_opcode == "DCNVB" else
                          ("RST", "ACT") if self.function_opcode in {"CODB", "ADDB", "SUBB", "TMRST", "TMRSS"} else ("BYT", "ACT"))
                for label, y in zip(labels, control_positions):
                    self._text(painter, block_x + 7, y - 6, label, 14, MUTED, True)
            mnemonic = self.function_opcode
            if mnemonic == "CTR":
                sub_id = 5
                details = (f"COUNTER {self.function_operands[0]}", "CNO UPD RST ACT")
            elif mnemonic == "CTRB":
                sub_id = 56
                details = (f"COUNTER {self.function_operands[0]}", f"PRESET {self.function_operands[1]}")
            elif mnemonic in {"CTRC", "CTRD"}:
                sub_id = 55 if mnemonic == "CTRC" else 223
                details = (f"PRESET {self.function_operands[0]}", f"REGISTER {self.function_operands[1]}")
            elif mnemonic == "TMR":
                sub_id = 3
                details = (f"TIMER {self.function_operands[0]}", "PRESET T")
            elif mnemonic in {"TMRB", "TMRBF"}:
                sub_id = 24 if mnemonic == "TMRB" else 77
                timer_number, preset_ms = self.function_operands
                details = (f"TIMER {timer_number}", f"SET {preset_ms} ms")
            elif mnemonic == "TMRC":
                sub_id = 54
                details = (f"SET {self.function_operands[1]} / {self.function_operands[0]}",
                           f"REGISTER {self.function_operands[2]}")
            elif mnemonic in {"TMRST", "TMRSS"}:
                sub_id = 221 if mnemonic == "TMRST" else 222
                details = (f"SET {self.function_operands[0]} → {self.function_operands[1]}",
                           f"REGISTER {self.function_operands[2]}")
            elif mnemonic in {entry[0] for entry in TRANSFER_SCHEMAS.values()}:
                sub_id = next(number for number, entry in TRANSFER_SCHEMAS.items() if entry[0] == mnemonic)
                operands = self.function_operands
                details = (" ".join(map(str, operands[:3])), " ".join(map(str, operands[3:])) or "ACT → W1")
            elif mnemonic in {"DIFU", "DIFD"}:
                sub_id = 57 if mnemonic == "DIFU" else 58
                details = (f"EDGE {self.function_operands[0]}", "ACT → OUT")
            elif mnemonic == "DEC":
                sub_id = 4
                details = (f"SOURCE {self.function_operands[0]}", f"DECODE {self.function_operands[1]:04d}")
            elif mnemonic in {"COMP", "COIN"}:
                sub_id = 15 if mnemonic == "COMP" else 16
                details = (f"{self.function_operands[1]}, {self.function_operands[2]}", "BCD")
            elif mnemonic == "COD":
                sub_id = 7
                count, source, destination, *table = self.function_operands
                details = (f"{source} → {destination}", f"TABLE {count} VALUES")
            elif mnemonic == "CODB":
                sub_id = 27
                width, count, source, destination = self.function_operands[:4]
                details = (f"{source} → {destination}", f"{count} VALUES / {width}B")
            elif mnemonic == "DCNV":
                sub_id = 14
                details = (f"{self.function_operands[0]} → {self.function_operands[1]}", "BCD ↔ BIN")
            elif mnemonic == "DCNVB":
                sub_id = 31
                details = (f"{self.function_operands[1]} → {self.function_operands[2]}", f"{self.function_operands[0]}B")
            elif mnemonic == "WINDR":
                sub_id = 51
                details = (f"CONTROL {self.function_operands[0]}", "CNC SIMULATED")
            elif mnemonic in {"ADDB", "SUBB"}:
                sub_id = 36 if mnemonic == "ADDB" else 37
                details = (f"{self.function_operands[1]}, {self.function_operands[2]}", f"→ {self.function_operands[3]}")
            elif mnemonic == "ROT":
                sub_id = 6
                details = (f"{self.function_operands[1]} → {self.function_operands[2]}",
                           f"N {self.function_operands[0]} → {self.function_operands[3]}")
            elif mnemonic in {"TBCDB", "TBCDW", "TBCDD", "FBCDB", "FBCDW", "FBCDD"}:
                sub_id = {"TBCDB": 313, "TBCDW": 314, "TBCDD": 315,
                          "FBCDB": 316, "FBCDW": 317, "FBCDD": 318}[mnemonic]
                details = (f"{self.function_operands[0]} → {self.function_operands[1]}", "ACT → W1")
            elif mnemonic in SIGNED_ARITHMETIC or mnemonic in BITWISE_FUNCTIONS:
                sub_id = (SIGNED_ARITHMETIC if mnemonic in SIGNED_ARITHMETIC else BITWISE_FUNCTIONS)[mnemonic][0]
                operands = self.function_operands
                details = ((str(operands[0]) if len(operands) == 1 else ", ".join(map(str, operands[:-1]))),
                           f"→ {operands[-1]}")
            elif mnemonic in SIGNED_COMPARISONS:
                sub_id = SIGNED_COMPARISONS[mnemonic][0]
                details = (", ".join(map(str, self.function_operands)), "ACT → W1")
            elif mnemonic in BIT_POSITION_FUNCTIONS:
                sub_id = BIT_POSITION_FUNCTIONS[mnemonic][0]
                details = (f"DATA {self.function_operands[-2]}", f"BIT {self.function_operands[-1]}")
            elif mnemonic in BIT_SCAN_FUNCTIONS:
                sub_id = BIT_SCAN_FUNCTIONS[mnemonic][0]
                details = (f"{self.function_operands[-2]} → {self.function_operands[-1]}", "ACT → W1")
            else:
                sub_id = {"MOVB": 43, "MOVW": 44, "MOVD": 47, "MOVN": 45, "MOVBT": 224,
                          "MOVE": 8, "MOVOR": 28, "XCHGB": 228, "XCHGW": 229,
                          "XCHGD": 230, "SETNB": 225, "SETNW": 226, "SETND": 227,
                          "SWAPW": 231, "SWAPD": 232, "NUME": 23, "NUMEB": 40, "DECB": 25,
                          "CALL": 65, "CALLU": 66, "COMPB": 32, "DISPB": 41,
                          "EXIN": 42, "AXCTL": 53}[mnemonic]
                details = (" → ".join(map(str, self.function_operands[-2:])),
                           f"LENGTH {self.function_operands[0]}" if mnemonic == "MOVN" else
                           f"BITS {self.function_operands[0]} · {self.function_operands[2]} → {self.function_operands[4]}" if mnemonic == "MOVBT" else
                           f"MASK {self.function_operands[0]:04b}{self.function_operands[1]:04b}" if mnemonic == "MOVE" else
                           f"OR {self.function_operands[1]}" if mnemonic == "MOVOR" else
                           f"COUNT {self.function_operands[0]}" if mnemonic.startswith(("SETN", "SWAP")) else
                           f"FORMAT {self.function_operands[0]:04d}" if mnemonic in {"NUMEB", "DECB"} else "ACT")
                if mnemonic == "DECB":
                    fmt, source, base, destination = self.function_operands
                    details = (f"{source} → {destination}", f"BASE {base} F {fmt:04d}")
            self._text(painter, block_x + 12, center - 27, f"SUB {sub_id} · {mnemonic}", 18,
                       LIVE if output else TEXT, True)
            self._text(painter, block_x + 12, center + 4, details[0], 16, TEXT)
            self._text(painter, block_x + 12, center + 31, details[1], 16, TEXT)
            if self.rung.coil_opcode == "FUNCTION":
                self._line(painter, block_x + FUNCTION_WIDTH, center, self.right, center, output)
                return
            self._line(painter, block_x + FUNCTION_WIDTH, center,
                       block_x + FUNCTION_WIDTH + 26, center, output)
            self._text(painter, block_x + FUNCTION_WIDTH + 5, center - 12, "W1", 14,
                       LIVE if output else MUTED, True)
            end_x = block_x + FUNCTION_WIDTH + 26
            flow = output
        coil_x = self.coil_x
        self._line(painter, end_x, center, coil_x - 34, center, flow)
        energized = bool(self._data and self._bit(self._data["values"], self.rung.coil_address, 1))
        forced = bool(self._data and self.rung.coil_address in self._data["forces"])
        marker = "S" if self.rung.coil_opcode == "SET" else "R" if self.rung.coil_opcode == "RST" else "/" if self.rung.coil_opcode == "WRT.NOT" else ""
        self._text(painter, coil_x - 32, center + 7, f"({marker})" if marker else "( )",
                   23, LIVE if energized else WIRE, True)
        self._text(painter, coil_x - 54, center - 50, self.rung.coil_address, 20,
                   FORCED if forced else TEXT, True)
        self._metadata(painter, self.rung.coil_address, coil_x - 75, center - 71)
        if forced:
            self._text(painter, coil_x - 42, center + 65, "FORCE", 16, FORCED, True)
        skipped = self._data is not None and self._data["marks"].get(self.rung.coil_index) == "skipped"
        state = "SKIP" if skipped else ("ON" if energized else "OFF") if self._data else "—"
        self._text(painter, coil_x - 20, center + 82, state,
                   16, LIVE if energized else MUTED, True)
        self._line(painter, coil_x + 30, center, self.right, center, flow)


class LadderSectionItem(QGraphicsItem):
    """Visible program-level marker for END1/END2/END SUB instructions."""

    LABELS = {
        "END1": "SUB 1  ·  END1  ·  kết thúc Level 1",
        "END2": "SUB 2  ·  END2  ·  kết thúc Level 2",
        "END": "SUB 64  ·  END  ·  kết thúc chương trình",
    }

    def __init__(self, opcode, width, label=None):
        super().__init__()
        self.opcode = opcode
        self.width = width
        self.label = label if label is not None else self.LABELS[opcode]

    def boundingRect(self):
        return QRectF(0, 0, self.width, 48)

    def paint(self, painter, option, widget=None):
        painter.setPen(_pen(QColor("#315165"), 2))
        painter.setBrush(QColor("#14232d"))
        painter.drawRoundedRect(QRectF(112, 4, self.width - 124, 38), 6, 6)
        painter.setPen(QColor("#82d8ff"))
        font = _font(16, True)
        painter.setFont(font)
        painter.drawText(QPointF(130, 30), self.label)


class LadderView(QGraphicsView):
    address_action = Signal(str, str)
    source_line = Signal(int)
    viewport_source_line = Signal(int)
    network_status_changed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        register_ladder_font()
        self.setScene(QGraphicsScene(self))
        self.setBackgroundBrush(BG)
        self.setRenderHints(self.renderHints() | QPainter.RenderHint.Antialiasing)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.MinimalViewportUpdate)
        self.setOptimizationFlag(QGraphicsView.OptimizationFlag.DontSavePainterState, True)
        self.setStyleSheet("border: 1px solid #2d414d; border-radius: 7px; background: #0d151b")
        self._address_source_hit_boxes: dict[tuple[str, int], QRectF] = {}
        self._coil_hit_boxes: dict[str, list[tuple[QRectF, int, str]]] = {}
        self._rung_centers: list[float] = []
        self._network_ids: list[str] = []
        self.network_count = 0
        self._source_scroll_timer = QTimer(self)
        self._source_scroll_timer.setSingleShot(True)
        self._source_scroll_timer.setInterval(30)
        self._source_scroll_timer.timeout.connect(self._emit_viewport_source_line)
        self.verticalScrollBar().valueChanged.connect(self._schedule_viewport_source_line)
        self.program = None
        self.frame = None
        self.rungs = ()
        self.rung_items: list[LadderRungItem] = []
        self.hit_boxes: list[tuple[QRectF, str, int]] = []
        self.address_hit_boxes: dict[str, QRectF] = {}
        self.address_label_bounds = {}
        self.section_labels: list[str] = []
        self.frame_index_builds = 0
        self.symbols = {}
        self.document_symbols = {}
        self.label_mode = 2
        self.setMouseTracking(True)
        self.viewport().setMouseTracking(True)
        self.render_ladder()

    def set_symbols(self, symbols):
        self.document_symbols = dict(symbols)
        self._refresh_symbols()
        for item in self.rung_items:
            item.symbols = self.symbols
            item.update()

    def set_label_mode(self, mode):
        self.label_mode = mode
        for item in self.rung_items:
            item.label_mode = mode
            item.update()

    @property
    def label_texts(self):
        return set(self.address_label_bounds)

    def set_program(self, program):
        self.program = program
        self.frame = None
        self._refresh_symbols()
        self.render_ladder()
        QTimer.singleShot(0, self._emit_viewport_source_line)

    def _refresh_symbols(self):
        from dataclasses import replace
        self.symbols = dict(self.document_symbols)
        if self.program is None:
            return
        source_lines = {line.number: line for line in lex(self.program.source)}
        for instruction in self.program.instructions:
            annotation = source_lines.get(instruction.span.line)
            address = next((str(value) for value in instruction.operands
                            if isinstance(value, Address)), None)
            if annotation is None or not address:
                continue
            if not (annotation.symbol or annotation.relay_comment or annotation.net_comment):
                continue
            old = self.symbols.get(address, SymbolInfo())
            conflicts = list(old.source_conflicts)
            if old.symbol and annotation.symbol and old.symbol != annotation.symbol:
                conflicts.append(f"symbol: document={old.symbol}; inline={annotation.symbol}")
            external_comment = old.comment1 or old.comment2
            if external_comment and annotation.relay_comment and external_comment != annotation.relay_comment:
                conflicts.append(f"comment: document={external_comment}; inline={annotation.relay_comment}")
            self.symbols[address] = replace(old,
                inline_symbol=annotation.symbol or old.inline_symbol,
                inline_comment=annotation.relay_comment or old.inline_comment,
                net_comment=annotation.net_comment or old.net_comment,
                source_conflicts=tuple(dict.fromkeys(conflicts)),
                inline_source_span=(annotation.number, annotation.comment_column or annotation.column))

    def set_frame(self, frame):
        self.frame = frame
        self.frame_index_builds += 1
        data = {"trace": {index: condition for index, condition, _ in frame.trace},
                "trace_results": {index: result for index, _, result in frame.trace},
                "marks": dict(frame.marks), "forces": dict(frame.forces),
                "values": frame.values, "cycle": frame.cycle}
        for item in self.rung_items:
            item.set_observation(data)

    def scroll_to_address(self, address, source_line=None):
        address = str(address).upper()
        target = (self._address_source_hit_boxes.get((address, source_line))
                  if source_line is not None else None)
        if target is None:
            target = self.address_hit_boxes.get(address)
        if target is None:
            return False
        self.centerOn(target.center())
        return True

    def visible_source_line_at_center(self):
        if not self.rung_items:
            return None
        center_y = self.mapToScene(self.viewport().rect().center()).y()
        index = bisect_left(self._rung_centers, center_y)
        if index == 0:
            nearest = 0
        elif index >= len(self._rung_centers):
            nearest = len(self._rung_centers) - 1
        else:
            nearest = min((index - 1, index),
                          key=lambda candidate: abs(self._rung_centers[candidate] - center_y))
        return self.rung_items[nearest].rung.line

    def network_status_at_viewport(self):
        if not self.rung_items:
            return "NET 0/0"
        top_y = self.mapToScene(self.viewport().rect().topLeft()).y()
        bottom_y = self.mapToScene(self.viewport().rect().bottomLeft()).y()
        first = bisect_left(self._rung_centers, top_y)
        last = bisect_left(self._rung_centers, bottom_y)
        if first >= len(self.rung_items):
            first = len(self.rung_items) - 1
        if last < first:
            center_y = self.mapToScene(self.viewport().rect().center()).y()
            last = first = min(range(len(self._rung_centers)),
                               key=lambda index: abs(self._rung_centers[index] - center_y))
        else:
            last = min(last, len(self.rung_items) - 1)
        first_id = self._network_ids[first]
        last_id = self._network_ids[last]
        total = self.network_count
        if first_id == last_id:
            return f"NET {first_id}/{total}"
        return f"NET {first_id}–{last_id}/{total}"

    def _schedule_viewport_source_line(self, _value=None):
        if not self._source_scroll_timer.isActive():
            self._source_scroll_timer.start()

    def _emit_viewport_source_line(self, _value=None):
        line = self.visible_source_line_at_center()
        if line is not None:
            self.viewport_source_line.emit(line)
        self.network_status_changed.emit(self.network_status_at_viewport())

    def render_ladder(self):
        scene = self.scene()
        scene.clear()
        self.rung_items.clear()
        self.hit_boxes.clear()
        self.address_hit_boxes.clear()
        self._address_source_hit_boxes.clear()
        self._coil_hit_boxes.clear()
        self.address_label_bounds.clear()
        self.section_labels.clear()
        self._rung_centers.clear()
        self._network_ids.clear()
        self.rungs = build_rungs(self.program) if self.program else ()
        if not self.rungs:
            scene.setSceneRect(0, 0, 900, 520)
            return
        marker_events = {}
        for index, instruction in enumerate(self.program.instructions):
            if instruction.opcode in {"END1", "END2", "END", "SP", "SPE"}:
                prior_rungs = sum(rung.coil_index < index for rung in self.rungs)
                label = (f"SUB 71  ·  SP {instruction.operands[0]}" if instruction.opcode == "SP" else
                         "SUB 72  ·  SPE" if instruction.opcode == "SPE" else
                         LadderSectionItem.LABELS[instruction.opcode])
                marker_events.setdefault(prior_rungs, []).append((instruction.span.line, instruction.opcode, label))
        source_lines = lex(self.program.source)
        self.network_count = len({match.group(1).upper() for source_line in source_lines
                                  if (match := re.match(r"^\s*(N\d+)\s*:", source_line.text,
                                                        re.IGNORECASE))})
        if not self.network_count:
            self.network_count = len(self.rungs)
        net_comments = {}
        current_net = None
        for source_line in source_lines:
            header = re.match(r"^\s*(N\d+)\s*:", source_line.text, re.IGNORECASE)
            if header:
                current_net = header.group(1).upper()
            if current_net and source_line.net_comment:
                net_comments.setdefault(current_net, []).append(source_line.net_comment)
        current_net = None
        for source_line in source_lines:
            header = re.match(r"^\s*(N\d+)\s*:", source_line.text, re.IGNORECASE)
            if header:
                current_net = header.group(1).upper()
                instruction_index = next((i for i, ins in enumerate(self.program.instructions)
                                          if ins.span.line == source_line.number), len(self.program.instructions))
                prior_rungs = sum(rung.coil_index < instruction_index for rung in self.rungs)
                comment = " · ".join(dict.fromkeys(net_comments.get(current_net, ())))
                marker_events.setdefault(prior_rungs, []).append((source_line.number, "NETWORK",
                    f"{current_net}{'  ·  ' + comment if comment else ''}"))
        entries = []
        for index in range(len(self.rungs) + 1):
            events = sorted(marker_events.get(index, ()), key=lambda event: event[0])
            entries.extend(("section", (opcode, label)) for _line, opcode, label in events)
            if index < len(self.rungs):
                entries.append(("rung", self.rungs[index]))
        row_heights = [48 if kind == "section" else max(155 if value.function_index is not None else 130,
                                                            (sum(_size(expr)[1] for expr in value.control_inputs)
                                                             + 20 * (len(value.control_inputs) - 1) + 50)
                                                            if value.control_inputs else _size(value.expression)[1] + 50)
                       + (46 if kind == "rung" and value.net_comment else 0)
                       for kind, value in entries]
        right = max(_rung_expression_width(rung) +
                    (FUNCTION_WIDTH + 80 if rung.function_index is not None else 0)
                    for rung in self.rungs) + 380
        centers, tops, y = [], [], 100
        for height in row_heights:
            tops.append(y)
            centers.append(y + height / 2)
            y += height + 32
        rail_top = centers[0] - row_heights[0] / 2
        rail_bottom = centers[-1] + row_heights[-1] / 2
        for x in (108, right):
            rail = QGraphicsLineItem(x, rail_top, x, rail_bottom)
            rail.setPen(_pen(WIRE, 6))
            rail.setZValue(-1)
            scene.addItem(rail)
        for (kind, value), top, height in zip(entries, tops, row_heights):
            if kind == "section":
                opcode, label = value
                section = LadderSectionItem(opcode if opcode != "NETWORK" else "END", right, label)
                section.setPos(0, top)
                scene.addItem(section)
                self.section_labels.append(label)
                continue
            rung = value
            item = LadderRungItem(rung, right, height, right - 112, _size(rung.expression)[0])
            item.symbols = self.symbols
            item.label_mode = self.label_mode
            item.setPos(0, top)
            scene.addItem(item)
            self.rung_items.append(item)
            self._rung_centers.append(item.sceneBoundingRect().center().y())
            network_id = rung.network_id or str(rung.number)
            self._network_ids.append(network_id)
            for rect, address, line in item.local_hitboxes:
                scene_rect = QRectF(rect).translated(0, top)
                self.hit_boxes.append((scene_rect, address, line))
                self._address_source_hit_boxes.setdefault((address.upper(), line), scene_rect)
                self.address_hit_boxes.setdefault(address, scene_rect)
                if rung.coil_opcode != "FUNCTION" and address.upper() == rung.coil_address.upper() and line == rung.line:
                    self._coil_hit_boxes.setdefault(address.upper(), []).append(
                        (scene_rect, len(self.rung_items) - 1, rung.node_id))
            for address, rect in item.label_bounds.items():
                self.address_label_bounds.setdefault(address, rect.translated(0, top))
        scene.setSceneRect(0, 0, right + 80, y + 25)

    def contact_label(self, address):
        for item in self.rung_items:
            if any(contact.address == address for contact in item.contacts):
                data = item._data
                for contact in item.contacts:
                    if contact.address != address:
                        continue
                    condition = item._trace_condition(contact)
                    raw = item._bit(data["values"], address, 0) if data else None
                    if data and data["marks"].get(contact.index) == "skipped":
                        return f"SKIP · I={int(raw)}" if raw is not None else "SKIP"
                    if data and contact.index in data["trace"] and raw is not None:
                        return f"I={int(raw)} · {'CLOSED' if condition else 'OPEN'}"
                    if data and contact.index in data["trace"]:
                        return "ON" if condition else "OFF"
                    return "—"
        return None

    def contextMenuEvent(self, event):
        point = self.mapToScene(event.pos())
        item = self.itemAt(event.pos())
        if isinstance(item, LadderRungItem):
            target = item.address_at(point)
            if target:
                self.show_context_menu_for_address(target[0], event.globalPos(), item)
                return
            targets = rung_edit_targets(item.rung, self.program) if self.program else ()
            if targets:
                menu = QMenu(self)
                menu.addSection("Edit Ladder source")
                actions = {menu.addAction(label): line for label, line in targets}
                menu.triggered.connect(lambda chosen: self.source_line.emit(actions[chosen]))
                self._active_menu = menu
                menu.popup(event.globalPos())
                return
        return super().contextMenuEvent(event)

    def show_context_menu_for_address(self, address, global_pos=None, rung_item=None):
        target_rect = self.address_hit_boxes.get(address)
        if global_pos is None and target_rect is None:
            return
        if global_pos is None:
            viewport_point = self.mapFromScene(target_rect.center())
            global_pos = self.viewport().mapToGlobal(viewport_point)
        menu = QMenu(self)
        raw = effective = None
        if self.frame and "." in address:
            byte_key, bit = address.rsplit(".", 1)
            values = self.frame.values.get(byte_key)
            if values:
                raw = bool(values[0] & (1 << int(bit)))
                effective = bool(values[1] & (1 << int(bit)))
        forced = dict(self.frame.forces).get(address) if self.frame else None
        summary = address
        if raw is not None:
            summary += f" · raw {int(raw)} · hiệu lực {int(effective)}"
        if forced is not None:
            summary += f" · FORCE {'ON' if forced else 'OFF'}"
        menu.addSection(summary)
        action_on = menu.addAction("Force ON")
        action_off = menu.addAction("Force OFF")
        action_release = menu.addAction("Release force")
        input_on = input_off = None
        if address.startswith(("X", "F", "M")):
            menu.addSeparator()
            input_on = menu.addAction("Đặt input ON")
            input_off = menu.addAction("Đặt input OFF")
        actions = {action_on: "force_on", action_off: "force_off", action_release: "release",
                   input_on: "input_on", input_off: "input_off"}
        find_coil_action = None
        if rung_item is not None and address.upper() in {
                value.upper() for value in rung_item.rung.input_pins}:
            find_coil_action = menu.addAction("Find Coil")
            find_coil_action.setEnabled(bool(self._coil_hit_boxes.get(address.upper())))
        edit_actions = {}
        if rung_item is not None and self.program is not None:
            menu.addSeparator()
            menu.addSection("Edit Ladder source")
            edit_actions = {menu.addAction(label): line
                            for label, line in rung_edit_targets(rung_item.rung, self.program)}
        def selected(chosen):
            if chosen in edit_actions:
                self.source_line.emit(edit_actions[chosen])
            elif chosen is find_coil_action:
                self.scroll_to_coil(address, rung_item.rung.node_id)
            elif chosen in actions:
                self.address_action.emit(address, actions[chosen])
        menu.triggered.connect(selected)
        self._active_menu = menu
        menu.popup(global_pos)

    def scroll_to_coil(self, address, near_node_id=None):
        matches = self._coil_hit_boxes.get(str(address).upper(), ())
        if not matches:
            return False
        if near_node_id:
            near_index = next((index for index, item in enumerate(self.rung_items)
                               if item.rung.node_id == near_node_id), 0)
            target, _index, _node_id = min(matches, key=lambda match: abs(match[1] - near_index))
        else:
            target, _index, _node_id = matches[0]
        self.centerOn(target.center())
        return True

    def mouseDoubleClickEvent(self, event):
        point = self.mapToScene(event.pos())
        item = self.itemAt(event.pos())
        if isinstance(item, LadderRungItem):
            target = item.address_at(point)
            if target:
                self.source_line.emit(target[1])
        super().mouseDoubleClickEvent(event)

    def mouseMoveEvent(self, event):
        item = self.itemAt(event.pos())
        target = item.address_at(self.mapToScene(event.pos())) if isinstance(item, LadderRungItem) else None
        if target:
            address = target[0]
            info = self.symbols.get(address)
            text = "\n".join(part for part in (address, info.symbol if info else "",
                info.inline_symbol if info else "", info.comment1 if info else "",
                info.comment2 if info else "", info.inline_comment if info else "",
                info.net_comment if info else "",
                "CONFLICT: " + "; ".join(info.source_conflicts) if info and info.source_conflicts else "") if part)
            self.viewport().setToolTip(text)
        else:
            self.viewport().setToolTip("")
        super().mouseMoveEvent(event)

    def wheelEvent(self, event):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            factor = 1.15 if event.angleDelta().y() > 0 else 1 / 1.15
            self.scale(factor, factor)
            self._schedule_viewport_source_line()
            event.accept()
        else:
            super().wheelEvent(event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "_source_scroll_timer"):
            self._schedule_viewport_source_line()
