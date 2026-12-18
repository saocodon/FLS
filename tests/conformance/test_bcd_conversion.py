"""Binary/BCD conversion cases from manual 4.9.7 and 4.9.8."""
import json
from pathlib import Path
import unittest
from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession


class ConversionTests(unittest.TestCase):
    def make_session(self, sub, source='R0'):
        compiled = compile_source(f'SUB 1\nRD X0.0\nSUB {sub}\n{source}\nR10\nWRT Y0.0\nSUB 2\nSUB 64')
        self.assertTrue(compiled.valid, compiled.diagnostics)
        memory = MemoryStore(memory_profile().areas)
        session = RuntimeSession(memory=memory)
        session.load(compiled.program, memory)
        session.set_input(Address('X', 0, 0), True)
        return session, memory

    def test_binary_to_bcd_and_invalid_negative(self):
        for sub, width, number in ((313, 1, 42), (314, 2, 1234), (315, 4, 12345678)):
            session, memory = self.make_session(sub)
            memory.write(Address('R', 0), number, width, signed=True)
            session.run()
            self.assertEqual(memory.read_bcd(Address('R', 10), width), number)
            self.assertEqual(memory.read_bit(Address('Y', 0, 0)), 1)
            memory.write(Address('R', 0), -1, width, signed=True)
            session.run()
            self.assertEqual(memory.read_bcd(Address('R', 10), width), number)
            self.assertEqual(memory.read_bit(Address('Y', 0, 0)), 0)

    def test_independent_binary_bcd_conversion_313_to_318_manual_fixture_matrix(self):
        fixture_path = Path(__file__).parents[1] / "fixtures" / "chapter4-binary-bcd-conversion-313-318.json"
        fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
        self.assertEqual(fixture["fixture_id"], "CH4-BINARY-BCD-CONVERSION-313-318")
        self.assertEqual(len(fixture["cases"]), 18)
        self.assertEqual({case["sub_id"] for case in fixture["cases"]}, set(range(313, 319)))
        for case in fixture["cases"]:
            with self.subTest(case=case["id"]):
                width = case["width_bytes"]
                session, memory = self.make_session(case["sub_id"])
                if case["direction"] == "to_bcd":
                    memory.write(Address("R", 0), case["source_value"], width, signed=True)
                    if "initial_output" in case:
                        packed = int(str(case["initial_output"]), 16)
                        memory.write(Address("R", 10), packed, width)
                else:
                    memory.write(Address("R", 0), case["source_value"], width)
                    if "initial_output" in case:
                        memory.write(Address("R", 10), case["initial_output"], width, signed=True)
                session.run()
                if case["direction"] == "to_bcd":
                    actual = memory.read_bcd(Address("R", 10), width)
                else:
                    actual = memory.read(Address("R", 10), width, signed=True)
                self.assertEqual(actual, case["expected_value"])
                self.assertEqual(memory.read_bit(Address("Y", 0, 0)), bool(case["expected_w1"]))

    def test_bcd_to_binary_and_invalid_nibble(self):
        for sub, width, raw, number in ((316, 1, 0x42, 42), (317, 2, 0x1234, 1234), (318, 4, 0x12345678, 12345678)):
            session, memory = self.make_session(sub)
            memory.write(Address('R', 0), raw, width)
            session.run()
            self.assertEqual(memory.read(Address('R', 10), width, signed=True), number)
            memory.write(Address('R', 0), 0xFA, width)
            session.run()
            self.assertEqual(memory.read(Address('R', 10), width, signed=True), number)
            self.assertEqual(memory.read_bit(Address('Y', 0, 0)), 0)
