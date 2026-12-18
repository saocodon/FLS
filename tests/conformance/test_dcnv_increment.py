"""DCNV conversion and reset per B-64513EN/01 section 4.9.3."""
import json
from pathlib import Path
import unittest
from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession


class DataConversionTests(unittest.TestCase):
    def test_decode_convert_manual_fixture_cases(self):
        fixture = json.loads((Path(__file__).parents[1] / "fixtures" /
                              "chapter4-decode-convert-14-25-27-31.json").read_text(
                                  encoding="utf-8"))
        for case in fixture["cases"]:
            with self.subTest(case=case["id"]):
                compiled = compile_source(case["source"])
                self.assertTrue(compiled.valid, compiled.diagnostics)
                memory = MemoryStore(memory_profile().areas)
                for seed in case.get("seed", []):
                    area, byte, value, width, *signed = seed
                    memory.write(Address(area, byte), value, width,
                                 signed=bool(signed and signed[0]))
                session = RuntimeSession(memory=memory)
                session.load(compiled.program, memory)
                for input_address in case.get("inputs", []):
                    area, position = input_address[0], input_address[1:]
                    byte, bit = position.split(".")
                    session.set_input(Address(area, int(byte), int(bit)), True)
                session.run()
                for area, byte, width, expected in case.get("expected", []):
                    if area == "Y":
                        self.assertEqual(memory.read_bit(Address(area, byte, width)), expected)
                    else:
                        if isinstance(expected, str):
                            self.assertEqual(memory.snapshot_bytes(area, byte, width),
                                             bytes.fromhex(expected))
                        else:
                            self.assertEqual(memory.read(Address(area, byte), width),
                                             expected)

    def test_both_directions_and_reset_priority(self):
        source = ('N00001: SUB 1\nN00002: RD X0.0\nRD.STK X0.1\nRD.STK X0.2\n'
                  'RD.STK X0.3\nSUB 14\nR0\nR10\nWRT Y0.0\nN00003: SUB 2\nN00004: SUB 64')
        result = compile_source(source)
        self.assertTrue(result.valid, result.diagnostics)
        memory = MemoryStore(memory_profile().areas)
        memory.write(Address('R', 0), 42)
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory)
        session.set_input(Address('X', 0, 3), True)
        session.run()
        self.assertEqual(memory.read(Address('R', 10)), 0x42)
        session.set_input(Address('X', 0, 1), True)
        memory.write(Address('R', 0), 0xFA)
        session.run()
        self.assertEqual(memory.read_bit(Address('Y', 0, 0)), 1)
        self.assertEqual(memory.read(Address('R', 10)), 0x42)
        session.set_input(Address('X', 0, 2), True)
        session.run()
        self.assertEqual(memory.read_bit(Address('Y', 0, 0)), 0)

    def test_dcnvb_signed_conversion_and_overflow_flags(self):
        source = ('N00001: SUB 1\nN00002: RD X0.0\nRD.STK X0.1\nRD.STK X0.2\n'
                  'RD.STK X0.3\nSUB 31\n1\nR0\nR10\nWRT Y0.0\nN00003: SUB 2\nN00004: SUB 64')
        result = compile_source(source)
        self.assertTrue(result.valid, result.diagnostics)
        memory = MemoryStore(memory_profile().areas)
        memory.write(Address('R', 0), -42, signed=True)
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory)
        session.set_input(Address('X', 0, 3), True)
        session.run()
        self.assertEqual(memory.read(Address('R', 10)), 0x42)
        self.assertTrue(memory.read_bit(Address('Z', 0, 1)))
        self.assertFalse(memory.read_bit(Address('Z', 0, 5)))
        memory.write(Address('R', 0), -128, signed=True)
        session.run()
        self.assertTrue(memory.read_bit(Address('Y', 0, 0)))
        self.assertTrue(memory.read_bit(Address('Z', 0, 5)))
