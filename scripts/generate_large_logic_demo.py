"""Generate the checked-in, 300-rung advanced logic demo."""
from pathlib import Path


lines = [
    "; Large logic demo: 300 rung-equivalent outputs, parallel branches and stack ops.",
    "; SUB 1 marks the empty first level; SUB 2 ends level 2; SUB 64 ends the program.",
    "SUB 1",
    "; Fixed on-delay: input X0.0 starts timer 1; W1 is written to Y20.0.",
    "RD X0.0",
    "SUB 24",
    "1",
    "800",
    "WRT Y20.0",
    "; Fixed off-delay: input X0.1 holds W1 on at Y20.1, then delays turn-off.",
    "RD X0.1",
    "SUB 77",
    "2",
    "600",
    "WRT Y20.1",
]

for rung in range(298):
    byte_a = rung % 38
    byte_b = (rung * 7 + 3) % 38
    bit_a = rung % 8
    bit_b = (rung // 3) % 8
    out_byte = rung % 20
    out_bit = (rung // 20) % 8
    lines.append(f"; Network {rung + 1:03d} — grouped OR branch and interlock")
    if rung == 0:
        lines.extend((
            "RD X0.0",
            "OR X11.2",
            "AND.NOT X3.0",
        ))
    elif rung % 3 == 0:
        lines.extend((
            f"RD X{byte_a}.{bit_a}",
            f"AND.NOT X{byte_b}.{bit_b}",
            f"RD.STK X{(byte_a + 11) % 38}.{(bit_a + 2) % 8}",
            f"AND X{(byte_b + 5) % 38}.{(bit_b + 1) % 8}",
            "OR.STK",
            f"AND X{(byte_a + 19) % 38}.{(bit_a + 4) % 8}",
        ))
    elif rung % 3 == 1:
        lines.extend((
            f"RD X{byte_a}.{bit_a}",
            f"OR X{byte_b}.{bit_b}",
            f"AND.NOT X{(byte_a + 9) % 38}.{(bit_a + 3) % 8}",
            f"RD.STK X{(byte_b + 13) % 38}.{(bit_b + 5) % 8}",
            "OR.STK",
        ))
    else:
        lines.extend((
            f"RD.NOT X{byte_a}.{bit_a}",
            f"AND X{byte_b}.{bit_b}",
            f"RD.STK X{(byte_a + 17) % 38}.{(bit_a + 1) % 8}",
            "OR.STK",
            f"OR.NOT X{(byte_b + 23) % 38}.{(bit_b + 6) % 8}",
        ))
    lines.append(f"WRT Y{out_byte}.{out_bit}")

lines.extend(("SUB 2", "SUB 64", ""))
Path("examples/large-logic-300.mnemonic").write_text("\n".join(lines), encoding="utf-8")
print(f"Wrote examples/large-logic-300.mnemonic ({300} networks, {len(lines)} lines)")
