"""Parser for the basic mnemonic set and atomic numeric SUB blocks."""
import re
from fls.compiler.lexer import lex
from fls.domain.addresses import Address
from fls.domain.diagnostics import Diagnostic, Severity
from fls.domain.program import Instruction
from fls.instructions.registry import (AXCTL_GROUPS, BASIC_ALIASES, BASIC_ARITY,
    FUNCTIONAL_INSTRUCTIONS, LEGACY_NOP_SUBS, TRANSFER_SCHEMAS)

SUB_HEADER = re.compile(r"^SUB\s+(\d+)\s*$", re.IGNORECASE)
PRM_INTEGER = re.compile(r"^([+-]?\d+)\s*$")
DEC_ADDRESS = re.compile(r"^(?:[A-Z]\d+(?:\.\d+)?|[+-]?\d+)$", re.IGNORECASE)
FIXED_TIMER_SUBS = {24: "TMRB", 77: "TMRBF"}
CONTROL_OPS = {"END1", "END2", "END3", "END"}


def _is_instruction_boundary(text: str) -> bool:
    head = text.split(None, 1)[0].upper() if text.split() else ""
    return (head in BASIC_ARITY or head in CONTROL_OPS or head in {"TMR", "T", "DEC", "D"}
            or bool(SUB_HEADER.fullmatch(text)))


def parse(source: str):
    lines = lex(source)
    ins, diagnostics = [], []
    for line in lines:
        if line.annotation_error:
            diagnostics.append(Diagnostic("INLINE_COMMENT_CONFLICT", Severity.ERROR,
                line.annotation_error,
                type(line.span)(line.number, line.comment_column or line.column),
                "2.1.8", 62))
    i = 0
    while i < len(lines):
        line = lines[i]
        text = line.code
        if not text:
            i += 1
            continue
        header = SUB_HEADER.fullmatch(text)
        if header:
            sub_id = int(header.group(1))
            definition = FUNCTIONAL_INSTRUCTIONS.get(sub_id)
            if definition is None:
                diagnostics.append(Diagnostic("UNKNOWN_SUB", Severity.ERROR,
                    f"SUB {sub_id} không có trong danh mục FANUC đã chép.", line.span, "2.1.9", 64))
                i += 1
                while i < len(lines) and not _is_instruction_boundary(lines[i].code): i += 1
                continue
            if sub_id in LEGACY_NOP_SUBS or sub_id in {1, 2, 48, 64, 70}:
                opcode = {1: "END1", 2: "END2", 48: "END3", 64: "END", 70: "NOP"}.get(sub_id, "NOP")
                ins.append(Instruction(opcode, (), line.span, (line.text,), sub_id))
                if sub_id in LEGACY_NOP_SUBS:
                    diagnostics.append(Diagnostic("LEGACY_NOP", Severity.WARNING,
                        f"SUB {sub_id} được giữ tương thích và không mô phỏng phần cứng.", line.span, "4.14", 547))
                i += 1
                continue
            if sub_id == 72:
                ins.append(Instruction("SPE", (), line.span, (line.text,), sub_id))
                i += 1
                continue
            if sub_id in {65, 66, 71, 75}:
                next_line = lines[i + 1] if i + 1 < len(lines) else None
                try:
                    operand = Address.parse(next_line.code) if next_line else None
                    if operand is None or operand.area != "P" or operand.bit is not None or not 1 <= operand.byte <= 5000:
                        raise ValueError()
                except ValueError:
                    diagnostics.append(Diagnostic("SUBPROGRAM_OPERAND", Severity.ERROR,
                        f"SUB {sub_id} cần địa chỉ P1–P5000.", line.span, "4.12", 529))
                    i += 1
                    continue
                span = type(line.span)(line.number, line.column, next_line.number, len(next_line.text) + 1)
                ins.append(Instruction({65: "CALL", 66: "CALLU", 71: "SP", 75: "CM"}[sub_id], (operand,), span,
                                       (line.text, next_line.text), sub_id))
                i += 2
                continue
            if sub_id == 27:
                j = i + 1
                try:
                    header = []
                    for _ in range(4):
                        if j >= len(lines) or _is_instruction_boundary(lines[j].code):
                            raise ValueError("Thiếu tham số đầu CODB")
                        header.append(lines[j].code)
                        j += 1
                    if not all(PRM_INTEGER.fullmatch(value) for value in header[:2]):
                        raise ValueError("Định dạng và số phần tử phải là số nguyên")
                    width, count = map(int, header[:2])
                    if width not in (1, 2, 4) or not 1 <= count <= 256:
                        raise ValueError("Độ rộng phải là 1/2/4; bảng phải có 1–256 phần tử")
                    source, destination = (Address.parse(value) for value in header[2:])
                    if source.bit is not None or destination.bit is not None:
                        raise ValueError("CODB cần địa chỉ byte")
                    table = []
                    for _ in range(count):
                        if j >= len(lines) or _is_instruction_boundary(lines[j].code) or not PRM_INTEGER.fullmatch(lines[j].code):
                            raise ValueError("Bảng CODB thiếu phần tử")
                        value = int(lines[j].code)
                        if not -(1 << 31) <= value < (1 << 31):
                            raise ValueError("Giá trị bảng vượt miền 32 bit")
                        table.append(value)
                        j += 1
                except ValueError as exc:
                    diagnostics.append(Diagnostic("SUB_OPERANDS", Severity.ERROR,
                        f"SUB 27 CODB: {exc}", line.span, "4.9.2", 425))
                    i = j
                    continue
                end = lines[j - 1]
                span = type(line.span)(line.number, line.column, end.number, len(end.text) + 1)
                ins.append(Instruction("CODB", (width, count, source, destination, *table), span,
                                       tuple(item.text for item in lines[i:j]), 27))
                i = j
                continue
            if sub_id == 7:
                j = i + 1
                try:
                    if j + 2 >= len(lines) or any(_is_instruction_boundary(lines[k].code) for k in range(j, j + 3)):
                        raise ValueError("Thiếu số phần tử bảng, địa chỉ chỉ mục hoặc địa chỉ đích")
                    if not PRM_INTEGER.fullmatch(lines[j].code):
                        raise ValueError("Số phần tử bảng phải là hằng số")
                    count = int(lines[j].code)
                    if not 1 <= count <= 100:
                        raise ValueError("COD nhận từ 1 đến 100 phần tử")
                    source, destination = (Address.parse(lines[j + n].code) for n in (1, 2))
                    if source.bit is not None or destination.bit is not None:
                        raise ValueError("COD cần địa chỉ byte")
                    j += 3
                    table = []
                    for _ in range(count):
                        if j >= len(lines) or _is_instruction_boundary(lines[j].code) or not PRM_INTEGER.fullmatch(lines[j].code):
                            raise ValueError("Bảng COD thiếu dữ liệu")
                        value = int(lines[j].code)
                        if not 0 <= value <= 9999:
                            raise ValueError("Giá trị COD phải là BCD từ 0 đến 9999")
                        table.append(value)
                        j += 1
                except ValueError as exc:
                    diagnostics.append(Diagnostic("SUB_OPERANDS", Severity.ERROR,
                        f"SUB 7 COD: {exc}", line.span, "4.9.1", 422))
                    i = j
                    continue
                end = lines[j - 1]
                span = type(line.span)(line.number, line.column, end.number, len(end.text) + 1)
                ins.append(Instruction("COD", (count, source, destination, *table), span,
                                       tuple(item.text for item in lines[i:j]), 7))
                i = j
                continue
            if sub_id == 5:
                next_line = lines[i + 1] if i + 1 < len(lines) else None
                match = PRM_INTEGER.fullmatch(next_line.code) if next_line else None
                if not match or not 1 <= int(match.group(1)) <= 300:
                    diagnostics.append(Diagnostic("CTR_OPERAND", Severity.ERROR,
                        "CTR cần số counter từ 1 đến 300.", line.span, "4.4.1", 258))
                    i += 1
                    continue
                span = type(line.span)(line.number, line.column, next_line.number, len(next_line.text) + 1)
                ins.append(Instruction("CTR", (int(match.group(1)),), span, (line.text, next_line.text), 5))
                i += 2
                continue
            if sub_id == 3:
                next_line = lines[i + 1] if i + 1 < len(lines) else None
                match = PRM_INTEGER.fullmatch(next_line.code) if next_line else None
                if not match or not 1 <= int(match.group(1)) <= 500:
                    diagnostics.append(Diagnostic("TMR_OPERAND", Severity.ERROR,
                        "SUB 3 cần số timer từ 1 đến 500.", line.span, "4.3.1", 242))
                    i += 1
                    continue
                span = type(line.span)(line.number, line.column, next_line.number, len(next_line.text) + 1)
                ins.append(Instruction("TMR", (int(match.group(1)),), span, (line.text, next_line.text), 3))
                i += 2
                continue
            if sub_id in {57, 58}:
                next_line = lines[i + 1] if i + 1 < len(lines) else None
                match = PRM_INTEGER.fullmatch(next_line.code) if next_line else None
                if not match or not 1 <= int(match.group(1)) <= 3000:
                    diagnostics.append(Diagnostic("SUB_OPERANDS", Severity.ERROR,
                        f"SUB {sub_id} cần số cạnh từ 1 đến 3000.", line.span, "4.8", 348 if sub_id == 57 else 349))
                    i += 1
                    continue
                span = type(line.span)(line.number, line.column, next_line.number, len(next_line.text) + 1)
                ins.append(Instruction("DIFU" if sub_id == 57 else "DIFD", (int(match.group(1)),),
                                       span, (line.text, next_line.text), sub_id))
                i += 2
                continue
            if sub_id == 4:
                if i + 2 >= len(lines) or _is_instruction_boundary(lines[i + 1].code) or not PRM_INTEGER.fullmatch(lines[i + 2].code):
                    diagnostics.append(Diagnostic("DEC_OPERANDS", Severity.ERROR,
                        "SUB 4 cần địa chỉ byte và mã giải mã.", line.span, "4.9.5", 431))
                    i += 1
                    continue
                try:
                    address = Address.parse(lines[i + 1].code)
                    if address.bit is not None:
                        raise ValueError()
                except ValueError:
                    diagnostics.append(Diagnostic("DEC_OPERANDS", Severity.ERROR,
                        "SUB 4 cần địa chỉ byte hợp lệ.", line.span, "4.9.5", 431))
                    i += 3
                    continue
                end = lines[i + 2]
                span = type(line.span)(line.number, line.column, end.number, len(end.text) + 1)
                ins.append(Instruction("DEC", (address, int(end.code)), span,
                                       tuple(item.text for item in lines[i:i + 3]), 4))
                i += 3
                continue
            if sub_id in FIXED_TIMER_SUBS:
                params = []
                for offset in (1, 2):
                    if i + offset >= len(lines):
                        break
                    match = PRM_INTEGER.fullmatch(lines[i + offset].code)
                    if not match:
                        break
                    params.append(int(match.group(1)))
                if len(params) != 2:
                    diagnostics.append(Diagnostic("SUB_OPERANDS", Severity.ERROR,
                        f"SUB {sub_id} {FIXED_TIMER_SUBS[sub_id]} cần hai dòng tham số: số timer và thời gian ms.",
                        line.span, "4.3", 244 if sub_id == 24 else 246))
                    i += 1 + len(params)
                    continue
                timer_number, preset_ms = params
                if timer_number < 1 or preset_ms < 1 or preset_ms > 32_760_000:
                    diagnostics.append(Diagnostic("SUB_PARAMETER_RANGE", Severity.ERROR,
                        "Số timer phải dương và thời gian phải từ 1 đến 32.760.000 ms.",
                        line.span, "4.3", 245 if sub_id == 24 else 247))
                    i += 3
                    continue
                ins.append(Instruction(FIXED_TIMER_SUBS[sub_id], (timer_number, preset_ms),
                                       line.span, tuple(item.text for item in lines[i:i + 3]), sub_id))
                i += 3
                continue
            if sub_id in TRANSFER_SCHEMAS:
                opcode, kinds, fixed_width, page = TRANSFER_SCHEMAS[sub_id]
                params = []
                j = i + 1
                try:
                    for kind in kinds:
                        if j >= len(lines) or _is_instruction_boundary(lines[j].code):
                            raise ValueError("Thiếu tham số")
                        token = lines[j].code
                        j += 1
                        if kind == "table-count":
                            if not PRM_INTEGER.fullmatch(token) or not 1 <= int(token) <= 9999:
                                raise ValueError("Số phần tử bảng phải từ 1 đến 9999")
                            params.append(int(token))
                        elif kind == "bit-count":
                            if not PRM_INTEGER.fullmatch(token) or not 1 <= int(token) <= 256:
                                raise ValueError("MOVBT cần số bit từ 1 đến 256")
                            params.append(int(token))
                        elif kind == "bit-position":
                            if not PRM_INTEGER.fullmatch(token) or not 0 <= int(token) <= 7:
                                raise ValueError("Vị trí bit MOVBT phải từ 0 đến 7")
                            params.append(int(token))
                        elif kind == "table-size":
                            if not PRM_INTEGER.fullmatch(token) or not 1 <= int(token) <= 256:
                                raise ValueError("Kích thước dữ liệu bảng phải từ 1 đến 256 byte")
                            params.append(int(token))
                        elif kind == "table-index":
                            if PRM_INTEGER.fullmatch(token):
                                value = int(token)
                                if not -32768 <= value <= 32767:
                                    raise ValueError("Chỉ số bảng hằng phải vừa số có dấu 16 bit")
                                params.append(value)
                            else:
                                address = Address.parse(token)
                                if address.bit is not None:
                                    raise ValueError("Chỉ số bảng cần địa chỉ byte")
                                params.append(address)
                        elif kind == "table-data":
                            address = Address.parse(token)
                            if address.bit is not None:
                                raise ValueError("Dữ liệu bảng cần địa chỉ byte")
                            params.append(address)
                        elif kind == "counter-number":
                            if not PRM_INTEGER.fullmatch(token) or not 1 <= int(token) <= 300:
                                raise ValueError("Số counter phải từ 1 đến 300")
                            params.append(int(token))
                        elif kind == "counter-preset":
                            if not PRM_INTEGER.fullmatch(token) or not 0 <= int(token) <= 32767:
                                raise ValueError("Giá trị đặt counter phải từ 0 đến 32767")
                            params.append(int(token))
                        elif kind == "timer-accuracy":
                            if not PRM_INTEGER.fullmatch(token) or not 0 <= int(token) <= 7:
                                raise ValueError("Độ chính xác TMRC phải từ 0 đến 7")
                            params.append(int(token))
                        elif kind == "length":
                            if not PRM_INTEGER.fullmatch(token) or not 1 <= int(token) <= 9999:
                                raise ValueError("Độ dài phải từ 1 đến 9999 byte")
                            params.append(int(token))
                        elif kind == "nibble":
                            if not re.fullmatch(r"[01]{1,4}", token):
                                raise ValueError("Mặt nạ phải gồm tối đa bốn bit 0 hoặc 1")
                            params.append(int(token, 2))
                        elif kind == "count":
                            if not PRM_INTEGER.fullmatch(token) or not 1 <= int(token) <= 256:
                                raise ValueError("Số phần tử phải từ 1 đến 256")
                            params.append(int(token))
                        elif kind == "rot-count":
                            if not PRM_INTEGER.fullmatch(token) or not 1 <= int(token) <= 9999:
                                raise ValueError("Số vị trí rotor phải từ 1 đến 9999")
                            params.append(int(token))
                        elif kind == "display-setting":
                            if not PRM_INTEGER.fullmatch(token) or not 0 <= int(token) <= 2000:
                                raise ValueError("DISPB nhận tham số tương thích từ 0 đến 2000")
                            params.append(int(token))
                        elif kind == "axis-group":
                            if not PRM_INTEGER.fullmatch(token) or int(token) not in AXCTL_GROUPS:
                                raise ValueError("AXCTL group phải thuộc các giá trị manual 1-4 hoặc 1001-9004 theo path")
                            params.append(int(token))
                        elif kind == "numeb-format":
                            if (not re.fullmatch(r"\d{1,4}", token) or int(token) > 999
                                    or int(token) % 10 not in (1, 2, 4)):
                                raise ValueError("Định dạng phải là 0nn1, 0nn2 hoặc 0nn4")
                            params.append(int(token))
                        elif kind == "numeb-constant":
                            if not PRM_INTEGER.fullmatch(token):
                                raise ValueError("Cần hằng số nguyên thập phân")
                            width = params[0] % 10
                            value = int(token)
                            # FANUC LADDER-III exports positive binary constants in
                            # unsigned form (for example 128 for one byte) while the
                            # project also accepts negative two's-complement input.
                            if not -(1 << (width * 8 - 1)) <= value <= (1 << (width * 8)) - 1:
                                raise ValueError("Hằng số vượt miền số có dấu/không dấu của byte đã chọn")
                            params.append(value)
                        elif kind == "bcd-constant":
                            if not PRM_INTEGER.fullmatch(token) or not 0 <= int(token) <= 9999:
                                raise ValueError("NUME cần hằng BCD từ 0 đến 9999")
                            params.append(int(token))
                        elif kind == "format01":
                            if token not in {"0", "1", "00", "01", "0000", "0001"}:
                                raise ValueError("Định dạng phải là 0 hoặc 1")
                            params.append(int(token))
                        elif kind == "fixed-width":
                            if not PRM_INTEGER.fullmatch(token) or int(token) not in (1, 2, 4):
                                raise ValueError("Độ rộng phải là 1, 2 hoặc 4 byte")
                            params.append(int(token))
                        elif kind == "zero":
                            if not PRM_INTEGER.fullmatch(token) or int(token) != 0:
                                raise ValueError("Lệnh vùng COM/JMP yêu cầu tham số 0")
                            params.append(0)
                        elif kind == "label-address":
                            address = Address.parse(token)
                            if address.area != "L" or address.bit is not None:
                                raise ValueError("Label jump requires an L1-L9999 label address")
                            params.append(address)
                        elif kind == "legacy-format":
                            if not PRM_INTEGER.fullmatch(token) or int(token) not in {1, 2, 4, 1001, 1002, 1004}:
                                raise ValueError("Định dạng phải là 0001/0002/0004 hoặc 1001/1002/1004")
                            params.append(int(token))
                        elif kind == "legacy-input":
                            if params[0] >= 1000:
                                address = Address.parse(token)
                                if address.bit is not None:
                                    raise ValueError("Cần địa chỉ byte")
                                params.append(address)
                            else:
                                if not PRM_INTEGER.fullmatch(token) or not -(1 << 31) <= int(token) < (1 << 32):
                                    raise ValueError("Hằng nhị phân vượt miền 32 bit")
                                params.append(int(token))
                        elif kind == "bcd-input":
                            if params[0] == 0:
                                if not PRM_INTEGER.fullmatch(token) or not 0 <= int(token) <= 9999:
                                    raise ValueError("Cần hằng BCD từ 0 đến 9999")
                                params.append(int(token))
                            else:
                                address = Address.parse(token)
                                if address.bit is not None:
                                    raise ValueError("Cần địa chỉ byte")
                                params.append(address)
                        elif kind == "signed-or-address" and PRM_INTEGER.fullmatch(token):
                            value = int(token)
                            if not -(1 << (fixed_width * 8 - 1)) <= value < (1 << (fixed_width * 8 - 1)):
                                raise ValueError("Hằng số vượt miền số có dấu")
                            params.append(value)
                        elif kind == "signed-or-address":
                            if PRM_INTEGER.fullmatch(token):
                                value = int(token)
                                if not -(1 << (fixed_width * 8 - 1)) <= value < (1 << (fixed_width * 8 - 1)):
                                    raise ValueError("Hằng số vượt miền số có dấu")
                                params.append(value)
                            else:
                                address = Address.parse(token)
                                if address.bit is not None:
                                    raise ValueError("Cần địa chỉ byte")
                                params.append(address)
                        else:
                            address = Address.parse(token)
                            if address.bit is not None:
                                raise ValueError("Cần địa chỉ byte")
                            params.append(address)
                except ValueError as exc:
                    section = ("4.9.6" if sub_id == 25 else "4.9.7" if sub_id in {313, 314, 315}
                               else "4.9.8" if sub_id in {316, 317, 318}
                               else f"4.7.{1 + (sub_id - 200) // 3}" if 200 <= sub_id <= 220
                               else f"4.8.{9 + (sub_id - 265) // 3}" if 265 <= sub_id <= 276
                               else "4.8.13" if 277 <= sub_id <= 279
                               else "4.8.14" if sub_id == 280
                               else "4.8.15" if 281 <= sub_id <= 283
                               else "4.8.16" if sub_id == 284
                               else "4.8.17" if 285 <= sub_id <= 287
                               else "4.8.18" if sub_id == 288
                               else "4.8.19" if 289 <= sub_id <= 291
                               else "4.8.20" if sub_id == 292
                               else "4.8.21" if 293 <= sub_id <= 295
                               else "4.8.22" if sub_id == 296
                               else "4.8.23" if 297 <= sub_id <= 299
                               else "4.8.24" if sub_id == 300
                               else "4.8.25" if 301 <= sub_id <= 303
                               else "4.8.26" if sub_id == 304
                               else "4.8.27" if 305 <= sub_id <= 307
                               else "4.8.28" if sub_id == 308
                               else "4.8.29" if 309 <= sub_id <= 311
                               else "4.8.30" if sub_id == 312
                               else f"4.10.{11 + (sub_id - 319) // 3}" if 319 <= sub_id <= 345
                               else "4.10.10" if sub_id == 23
                               else "4.7.9" if sub_id == 15
                               else "4.7.10" if sub_id == 16
                               else "4.9.3" if sub_id == 14
                               else "4.9.4" if sub_id == 31
                               else "4.7.8" if sub_id == 32
                               else "4.10.1" if sub_id == 36
                               else "4.10.2" if sub_id == 37
                               else "4.6" if 233 <= sub_id <= 264
                               else "4.13.1" if sub_id == 6
                               else "4.11.1" if sub_id == 41
                               else "4.11.3" if sub_id == 51
                               else "4.10.9" if sub_id == 40 else "4.5")
                    diagnostics.append(Diagnostic("SUB_OPERANDS", Severity.ERROR,
                        f"SUB {sub_id} {opcode}: {exc}", line.span, section, page))
                    i = j
                    continue
                end = lines[j - 1]
                span = type(line.span)(line.number, line.column, end.number, len(end.text) + 1)
                ins.append(Instruction(opcode, tuple(params), span,
                                       tuple(item.text for item in lines[i:j]), sub_id))
                i = j
                continue
            diagnostics.append(Diagnostic("UNSUPPORTED_SUB", Severity.ERROR,
                f"SUB {sub_id} chưa được hỗ trợ trong bản hiện tại.", line.span, "4.2", 236,
                "Dùng lệnh cơ bản đang hỗ trợ hoặc chờ triển khai schema SUB này."))
            i += 1
            while i < len(lines) and not _is_instruction_boundary(lines[i].code): i += 1
            continue
        if re.match(r"^SUB\b", text, re.IGNORECASE):
            diagnostics.append(Diagnostic("SUB_SYNTAX", Severity.ERROR, "Cú pháp SUB phải là SUB <số>.", line.span))
            i += 1; continue
        # Direct timer and decimal instructions are not SUB blocks. DEC owns
        # exactly one following numeric parameter row; keep its full span.
        if re.match(r"^(?:TMR|T)\b", text, re.IGNORECASE):
            parts = text.split(None, 1)
            try:
                timer_number = int(parts[1]) if len(parts) == 2 else 0
            except ValueError:
                timer_number = 0
            if timer_number < 1:
                diagnostics.append(Diagnostic("TMR_OPERAND", Severity.ERROR,
                    "TMR direct c\u1ea7n s\u1ed1 timer nguy\u00ean d\u01b0\u01a1ng.", line.span, "4.3", 242))
                i += 1
            else:
                ins.append(Instruction("TMR", (timer_number,), line.span, (line.text,)))
                i += 1
            continue
        if re.match(r"^(?:DEC|D)\b", text, re.IGNORECASE):
            parts = text.split(None, 1)
            arg = parts[1].strip() if len(parts) == 2 else ""
            continuation = lines[i + 1] if i + 1 < len(lines) else None
            prm = PRM_INTEGER.fullmatch(continuation.code) if continuation else None
            if not arg or not DEC_ADDRESS.fullmatch(arg) or prm is None:
                diagnostics.append(Diagnostic("DEC_OPERANDS", Severity.ERROR,
                    "DEC c\u1ea7n \u0111\u1ecba ch\u1ec9 v\u00e0 d\u00f2ng tham s\u1ed1 s\u1ed1 nguy\u00ean k\u1ebf ti\u1ebfp.", line.span, "4.4", 251))
                i += 1
                continue
            try:
                operand: Address | int = Address.parse(arg)
            except ValueError:
                operand = int(arg)
            value = int(prm.group(1))
            ins.append(Instruction("DEC", (operand, value),
                type(line.span)(line.number, line.column, continuation.number, len(continuation.text) + 1),
                (line.text, continuation.text)))
            i += 2
            continue
        parts = text.split(None, 1)
        op = parts[0].upper()
        if op == "RD.STK.NOT":
            op = "RD.NOT.STK"
        op = BASIC_ALIASES.get(op, op)
        if op not in BASIC_ARITY:
            diagnostics.append(Diagnostic("UNKNOWN_OPCODE", Severity.ERROR, f"Không nhận diện được lệnh '{parts[0]}'.", line.span))
            i += 1; continue
        arity = BASIC_ARITY[op]
        arg = parts[1].strip() if len(parts) > 1 else ""
        if arity == 0 and arg:
            diagnostics.append(Diagnostic("UNEXPECTED_OPERAND", Severity.ERROR, f"Lệnh {op} không nhận tham số.", line.span))
        elif arity == 1:
            try:
                address = Address.parse(arg, bit_required=True)
                ins.append(Instruction(op, (address,), line.span, (line.text,)))
            except ValueError:
                diagnostics.append(Diagnostic("INVALID_BIT_ADDRESS", Severity.ERROR, f"Địa chỉ bit không hợp lệ: '{arg}'. Bit phải từ 0 đến 7.", line.span))
        else:
            ins.append(Instruction(op, (), line.span, (line.text,)))
        i += 1
    return tuple(ins), tuple(diagnostics)
