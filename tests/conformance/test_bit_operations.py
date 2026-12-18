"""Manual-derived parity, shift-register, and edge cases for Chapter 4.8."""
import json
from pathlib import Path
import unittest

from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession


def compile_runtime(source, profile="D"):
    compiled = compile_source(source)
    if not compiled.valid:
        raise AssertionError(compiled.diagnostics)
    memory = MemoryStore(memory_profile(profile).areas)
    session = RuntimeSession(memory=memory)
    session.load(compiled.program, memory, profile_name=profile)
    return memory, session


class BitOperationConformanceTests(unittest.TestCase):
    def test_independent_fixed_bitwise_265_to_276_manual_fixture_matrix(self):
        # FANUC B-64513EN/01 §§4.8.9-4.8.12 define these fixed-width operations
        # and state that an executed instruction sets W1 to one.
        fixture_path = Path(__file__).parents[1] / "fixtures" / "chapter4-fixed-bitwise.json"
        fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
        self.assertEqual(fixture["fixture_id"], "CH4-FIXED-BITWISE-265-276")
        self.assertEqual(len(fixture["cases"]), 24)
        self.assertEqual({case["sub_id"] for case in fixture["cases"]}, set(range(265, 277)))
        for case in fixture["cases"]:
            with self.subTest(case=case["id"]):
                parameters = "\n".join(str(value) for value in case["arguments"])
                parameters += "\nR10"
                memory = self.run_sub(case["sub_id"], parameters)
                self.assertEqual(memory.read(Address("R", 10), case["width_bytes"], signed=True),
                                 case["expected_result"])
                self.assertEqual(memory.read_bit(Address("Y", 0, 0)), bool(case["expected_w1"]))

    def test_independent_shift_rotate_277_to_292_manual_fixture_matrix(self):
        # FANUC B-64513EN/01 §§4.8.13-4.8.20 define shift fill, shifted-out
        # W1, rotate result bits, and arbitrary-length count limits.
        fixture_path = Path(__file__).parents[1] / "fixtures" / "chapter4-bit-shift-rotate.json"
        fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
        self.assertEqual(fixture["fixture_id"], "CH4-BIT-SHIFT-ROTATE-277-292")
        self.assertEqual(len(fixture["cases"]), 68)
        self.assertEqual({case["sub_id"] for case in fixture["cases"]}, set(range(277, 293)))
        for case in fixture["cases"]:
            with self.subTest(case=case["id"]):
                if "length_bytes" in case:
                    parameters = f"{case['length_bytes']}\nR0\n{case['count']}\nR4"
                    memory = self.run_sub(
                        case["sub_id"], parameters,
                        lambda store, data=bytes.fromhex(case["source_hex"]):
                            store.write_bytes(Address("R", 0), data))
                    actual = memory.read(Address("R", 4), case["length_bytes"])
                else:
                    parameters = f"{case['source_data']}\n{case['count']}\nR10"
                    memory = self.run_sub(case["sub_id"], parameters)
                    actual = memory.read(Address("R", 10), case["width_bytes"])
                self.assertEqual(actual, case["expected_result"])
                self.assertEqual(memory.read_bit(Address("Y", 0, 0)), bool(case["expected_w1"]))

    def test_independent_bit_set_reset_test_search_count_293_to_312_manual_fixture_matrix(self):
        # FANUC B-64513EN/01 §§4.8.21-4.8.30 define bit numbering from the
        # least-significant bit, invalid-position results, search order and count.
        fixture_path = Path(__file__).parents[1] / "fixtures" / "chapter4-bit-search-count-set-reset.json"
        fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
        self.assertEqual(fixture["fixture_id"], "CH4-BIT-SEARCH-COUNT-SET-RESET-293-312")
        self.assertEqual(len(fixture["cases"]), 39)
        self.assertEqual({case["sub_id"] for case in fixture["cases"]}, set(range(293, 313)))
        for case in fixture["cases"]:
            with self.subTest(case=case["id"]):
                arguments = [str(argument) for argument in case["arguments"]]
                parameters = "\n".join(arguments)
                width = case.get("width_bytes", 4)
                if case["op"] in {"set", "reset", "test"}:
                    address = Address("R", 10)
                else:
                    address = Address("R", 0)

                def seed(store, initial=bytes.fromhex(case["seed_hex"]), addr=address):
                    store.write_bytes(addr, initial)

                memory = self.run_sub(case["sub_id"], parameters, seed)
                if case["op"] in {"set", "reset", "test"}:
                    expected_bytes = bytes.fromhex(case["expected_hex"])
                    self.assertEqual(memory.read(address, len(expected_bytes)),
                                     int(case["expected_hex"], 16))
                else:
                    self.assertEqual(memory.read(Address("R", 10), width, signed=True),
                                     case["expected_value"])
                self.assertEqual(memory.read_bit(Address("Y", 0, 0)), bool(case["expected_w1"]))

    def test_independent_constant_bitwise_59_to_62_manual_fixture_matrix(self):
        fixture_path = Path(__file__).parents[1] / "fixtures" / "chapter4-constant-bitwise-59-62.json"
        fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
        self.assertEqual(fixture["fixture_id"], "CH4-CONSTANT-BITWISE-59-62")
        self.assertEqual(len(fixture["cases"]), 16)
        self.assertEqual({case["sub_id"] for case in fixture["cases"]}, {59, 60, 61, 62})
        for case in fixture["cases"]:
            with self.subTest(case=case["id"]):
                parameters = "\n".join(str(value) for value in case["args"])
                memory = self.run_sub(
                    case["sub_id"], parameters,
                    lambda store, value=case["source_value"], width=case["width_bytes"]:
                        store.write(Address("R", 0), value, width))
                self.assertEqual(memory.read(Address("R", 10), case["width_bytes"]),
                                 case["expected_result"])

    def test_independent_edge_pulse_57_58_manual_fixture_sequences(self):
        fixture_path = Path(__file__).parents[1] / "fixtures" / "chapter4-edge-pulse-57-58.json"
        fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
        self.assertEqual(fixture["fixture_id"], "CH4-EDGE-PULSE-57-58")
        self.assertEqual({case["sub_id"] for case in fixture["cases"]}, {57, 58})
        for case in fixture["cases"]:
            with self.subTest(case=case["id"]):
                source = (f"SUB 1\nRD X0.0\nSUB {case['sub_id']}\n{case['edge_number']}\n"
                          "WRT Y0.0\nSUB 2\nSUB 64")
                memory, session = compile_runtime(source)
                actual = []
                for value in case["input_sequence"]:
                    session.set_input(Address("X", 0, 0), value)
                    session.run()
                    actual.append(memory.read_bit(Address("Y", 0, 0)))
                self.assertEqual(actual, case["expected_w1_sequence"])

    def test_independent_parity_shift_register_11_33_manual_fixture_cases(self):
        fixture_path = Path(__file__).parents[1] / "fixtures" / "chapter4-parity-shift-register-11-33.json"
        fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
        self.assertEqual(fixture["fixture_id"], "CH4-PARITY-SHIFT-REGISTER-11-33")
        self.assertEqual({case["sub_id"] for case in fixture["cases"]}, {11, 33})
        for case in fixture["cases"]:
            with self.subTest(case=case["id"]):
                if case["op"] == "pari":
                    source = ("SUB 1\nRD X0.0\nRD.STK X0.1\nRD.STK X0.2\n"
                              "SUB 11\nR10\nWRT Y0.0\nPOP\nPOP\nSUB 2\nSUB 64")
                    memory, session = compile_runtime(source)
                    memory.write(Address("R", 10), case["data_value"])
                    actual = []
                    for index, act in enumerate(case["act_sequence"]):
                        session.set_input(Address("X", 0, 0), bool(case["oe"]))
                        session.set_input(Address("X", 0, 1), bool(case.get("reset", 0)
                                                                     if "reset_sequence" not in case
                                                                     else case["reset_sequence"][index]))
                        session.set_input(Address("X", 0, 2), bool(act))
                        session.run()
                        actual.append(memory.read_bit(Address("Y", 0, 0)))
                    self.assertEqual(actual, case["expected_w1_sequence"])
                else:
                    source = ("SUB 1\nRD X0.0\nRD.STK X0.1\nRD.STK X0.2\nRD.STK X0.3\n"
                              "SUB 33\nR20\nWRT Y0.0\nPOP\nPOP\nPOP\nSUB 2\nSUB 64")
                    memory, session = compile_runtime(source)
                    memory.write(Address("R", 20), case["initial_value"], 2)
                    for bit, value in enumerate((case["dir"], case["cont"], case["reset"], 1)):
                        session.set_input(Address("X", 0, bit), bool(value))
                    session.run()
                    self.assertEqual(memory.read(Address("R", 20), 2), case["expected_value"])
                    self.assertEqual(memory.read_bit(Address("Y", 0, 0)), bool(case["expected_w1"]))

    def test_functional_eor_and_or_not_word_subs(self):
        for width in (1, 2, 4):
            for sub_id, operator in ((59, lambda a, b: a ^ b),
                                     (60, lambda a, b: a & b),
                                     (61, lambda a, b: a | b)):
                source = (f'SUB 1\nRD X0.0\nSUB {sub_id}\n{width}\nR0\n15\nR10\n'
                          'WRT Y0.0\nSUB 2\nSUB 64')
                result = compile_source(source)
                self.assertTrue(result.valid, result.diagnostics)
                memory = MemoryStore(memory_profile().areas)
                memory.write(Address('R', 0), 0x55, width)
                session = RuntimeSession(memory=memory)
                session.load(result.program, memory)
                session.set_input(Address('X', 0, 0), True)
                session.run()
                self.assertEqual(memory.read(Address('R', 10), width), operator(0x55, 15))
            source = f'SUB 1\nRD X0.0\nSUB 62\n{width}\nR0\nR10\nWRT Y0.0\nSUB 2\nSUB 64'
            result = compile_source(source)
            self.assertTrue(result.valid, result.diagnostics)
            memory = MemoryStore(memory_profile().areas)
            memory.write(Address('R', 0), 0x55, width)
            session = RuntimeSession(memory=memory)
            session.load(result.program, memory)
            session.set_input(Address('X', 0, 0), True)
            session.run()
            self.assertEqual(memory.read(Address('R', 10), width), ~0x55 & ((1 << (width * 8)) - 1))

    def run_sub(self, sub_id, parameters, seed=None):
        source = f"SUB 1\nRD X0.0\nSUB {sub_id}\n{parameters}\nWRT Y0.0\nSUB 2\nSUB 64"
        memory, session = compile_runtime(source)
        if seed:
            seed(memory)
        session.set_input(Address("X", 0, 0), True)
        session.run()
        return memory

    def test_all_fixed_width_bitwise_and_complement_families(self):
        cases = ((265, 1, 85 ^ 15), (266, 2, 85 ^ 15), (267, 4, 85 ^ 15),
                 (268, 1, 85 & 15), (269, 2, 85 & 15), (270, 4, 85 & 15),
                 (271, 1, 85 | 15), (272, 2, 85 | 15), (273, 4, 85 | 15),
                 (274, 1, ~15 & 0xFF), (275, 2, ~15 & 0xFFFF), (276, 4, ~15 & 0xFFFFFFFF))
        for sub_id, width, expected in cases:
            with self.subTest(sub_id=sub_id):
                params = "15\nR10" if sub_id >= 274 else f"85\n15\nR10"
                memory = self.run_sub(sub_id, params)
                self.assertEqual(memory.read(Address("R", 10), width), expected)

    def test_fixed_width_shift_and_rotate_families(self):
        for index, (shift_left, shift_right, rotate_left, rotate_right, width) in enumerate(
                ((277, 281, 285, 289, 1), (278, 282, 286, 290, 2), (279, 283, 287, 291, 4))):
            bits = width * 8
            raw = (1 << (bits - 1)) | 1
            for sub_id, operation in ((shift_left, "shl"), (shift_right, "shr"),
                                      (rotate_left, "rol"), (rotate_right, "ror")):
                with self.subTest(sub_id=sub_id):
                    memory = self.run_sub(sub_id, "R0\n1\nR10",
                                          lambda m: m.write(Address("R", 0), raw, width))
                    expected = {"shl": (raw << 1) & ((1 << bits) - 1),
                                "shr": raw >> 1,
                                "rol": ((raw << 1) | (raw >> (bits - 1))) & ((1 << bits) - 1),
                                "ror": ((raw >> 1) | (raw << (bits - 1))) & ((1 << bits) - 1)}[operation]
                    self.assertEqual(memory.read(Address("R", 10), width), expected)

    def test_variable_length_shift_and_rotate_families(self):
        for sub_id, operation in ((280, "shl"), (284, "shr"), (288, "rol"), (292, "ror")):
            with self.subTest(sub_id=sub_id):
                width, raw = 4, 0x80000001
                memory = self.run_sub(sub_id, "4\nR0\n1\nR10",
                                      lambda m: m.write(Address("R", 0), raw, width))
                expected = {"shl": 2, "shr": raw >> 1,
                            "rol": ((raw << 1) | (raw >> 31)) & 0xFFFFFFFF,
                            "ror": ((raw >> 1) | (raw << 31)) & 0xFFFFFFFF}[operation]
                self.assertEqual(memory.read(Address("R", 10), width), expected)

    def test_rising_and_falling_edge_memory(self):
        for sub_id, initial, edge_value, held_value, released_value in (
                (57, False, True, False, False), (58, True, True, False, False)):
            with self.subTest(sub_id=sub_id):
                source = f"SUB 1\nRD X0.0\nSUB {sub_id}\n1\nWRT Y0.0\nSUB 2\nSUB 64"
                memory, session = compile_runtime(source)
                session.set_input(Address("X", 0, 0), initial)
                session.run()
                session.set_input(Address("X", 0, 0), not initial)
                session.run()
                self.assertEqual(memory.read_bit(Address("Y", 0, 0)), edge_value)
                session.run()
                self.assertEqual(memory.read_bit(Address("Y", 0, 0)), held_value)
                session.set_input(Address("X", 0, 0), initial)
                session.run()
                self.assertEqual(memory.read_bit(Address("Y", 0, 0)), released_value)

    def test_bit_set_reset_test_search_and_count_fixed_and_n_widths(self):
        positions = ((293, 297, 301, 1), (294, 298, 302, 2), (295, 299, 303, 4))
        for set_sub, reset_sub, test_sub, width in positions:
            with self.subTest(width=width):
                bit = width * 8 - 1
                memory = self.run_sub(set_sub, f"R10\n{bit}")
                self.assertEqual(memory.read(Address("R", 10), width), 1 << bit)
                memory = self.run_sub(reset_sub, f"R10\n{bit}",
                                      lambda m: m.write(Address("R", 10), 1 << bit, width))
                self.assertEqual(memory.read(Address("R", 10), width), 0)
                memory = self.run_sub(test_sub, f"R10\n{bit}",
                                      lambda m: m.write(Address("R", 10), 1 << bit, width))
                self.assertTrue(memory.read_bit(Address("Y", 0, 0)))
        for set_sub, reset_sub, test_sub in ((296, 300, 304),):
            self.assertEqual(self.run_sub(set_sub, "1\nR10\n7").read(Address("R", 10)), 0x80)
            self.assertEqual(self.run_sub(reset_sub, "1\nR10\n7", lambda m: m.write(Address("R", 10), 0x80)).read(Address("R", 10)), 0)
            self.assertTrue(self.run_sub(test_sub, "1\nR10\n7", lambda m: m.write(Address("R", 10), 0x80)).read_bit(Address("Y", 0, 0)))

        for width, pos_sub, count_sub in ((1, 305, 309), (2, 306, 310), (4, 307, 311)):
            raw = 0b10100
            with self.subTest(scan_width=width):
                memory = self.run_sub(pos_sub, "R0\nR10", lambda m: m.write(Address("R", 0), raw, width))
                self.assertEqual(memory.read(Address("R", 10), width, signed=True), 2)
                memory = self.run_sub(count_sub, "R0\nR10", lambda m: m.write(Address("R", 0), raw, width))
                self.assertEqual(memory.read(Address("R", 10), width, signed=True), 2)
        self.assertEqual(self.run_sub(308, "1\nR0\nR10", lambda m: m.write(Address("R", 0), 0b10100)).read(Address("R", 10), 4, signed=True), 2)
        self.assertEqual(self.run_sub(312, "1\nR0\nR10", lambda m: m.write(Address("R", 0), 0b10100)).read(Address("R", 10), 4, signed=True), 2)

    def test_pari_even_odd_error_reset_and_inactive_retention(self):
        source = ("SUB 1\nRD X0.0\nRD.STK X0.1\nRD.STK X0.2\n"
                  "SUB 11\nR10\nWRT Y0.0\nPOP\nPOP\nSUB 2\nSUB 64")
        memory, session = compile_runtime(source)
        memory.write(Address("R", 10), 0b00000111)
        session.set_input(Address("X", 0, 0), False)  # OE=even
        session.set_input(Address("X", 0, 1), False)  # RST off
        session.set_input(Address("X", 0, 2), True)   # ACT on
        session.run()
        self.assertTrue(memory.read_bit(Address("Y", 0, 0)))
        session.set_input(Address("X", 0, 0), True)   # OE=odd, same data is valid
        session.run()
        self.assertFalse(memory.read_bit(Address("Y", 0, 0)))
        memory.write(Address("R", 10), 0b00000111)
        session.set_input(Address("X", 0, 0), False)
        session.run()
        self.assertTrue(memory.read_bit(Address("Y", 0, 0)))
        session.set_input(Address("X", 0, 2), False)  # ACT off preserves W1
        session.run()
        self.assertTrue(memory.read_bit(Address("Y", 0, 0)))
        session.set_input(Address("X", 0, 1), True)   # reset wins
        session.run()
        self.assertFalse(memory.read_bit(Address("Y", 0, 0)))

    def test_sft_left_right_fill_shifted_out_and_reset(self):
        source = ("SUB 1\nRD X0.0\nRD.STK X0.1\nRD.STK X0.2\nRD.STK X0.3\n"
                  "SUB 33\nR20\nWRT Y0.0\nPOP\nPOP\nPOP\nSUB 2\nSUB 64")
        memory, session = compile_runtime(source)
        memory.write(Address("R", 20), 0x8001, 2)
        session.set_input(Address("X", 0, 0), False)  # DIR=left
        session.set_input(Address("X", 0, 1), False)  # CONT=zero fill
        session.set_input(Address("X", 0, 2), False)  # RST off
        session.set_input(Address("X", 0, 3), True)   # ACT on
        session.run()
        self.assertEqual(memory.read(Address("R", 20), 2), 0x0002)
        self.assertTrue(memory.read_bit(Address("Y", 0, 0)))

        memory.write(Address("R", 20), 0x0001, 2)
        session.set_input(Address("X", 0, 0), True)   # right shift
        session.set_input(Address("X", 0, 1), True)   # shift in one
        session.run()
        self.assertEqual(memory.read(Address("R", 20), 2), 0x8000)
        self.assertTrue(memory.read_bit(Address("Y", 0, 0)))

        session.set_input(Address("X", 0, 2), True)
        session.run()
        self.assertEqual(memory.read(Address("R", 20), 2), 0x8000)
        self.assertFalse(memory.read_bit(Address("Y", 0, 0)))


if __name__ == "__main__":
    unittest.main()
