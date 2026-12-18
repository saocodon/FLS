"""Independent conversion cases for the conversion forms present in HIEN.txt."""
import unittest
import json
from pathlib import Path

from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession


class HienConversionTests(unittest.TestCase):
    def run_program(self, source, seed=(), inputs=()):
        result = compile_source(source)
        self.assertTrue(result.valid, result.diagnostics)
        memory = MemoryStore(memory_profile().areas)
        for address, value, width in seed:
            memory.write(address, value, width, signed=value < 0)
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory)
        for address in inputs:
            session.set_input(address, True)
        session.run()
        return memory

    def test_manual_decode_and_extended_conversion_fixture_matrix(self):
        fixture = json.loads((Path(__file__).parents[1] / "fixtures" /
                              "chapter4-decode-convert-14-25-27-31.json").read_text(encoding="utf-8"))
        for case in fixture["cases"]:
            with self.subTest(case=case["id"]):
                result = compile_source(case["source"])
                self.assertTrue(result.valid, result.diagnostics)
                memory = MemoryStore(memory_profile().areas)
                for seed in case["seed"]:
                    area, byte, value, width, *flags = seed
                    memory.write(Address(area, byte), value, width, signed=bool(flags and flags[0]))
                session = RuntimeSession(memory=memory)
                session.load(result.program, memory)
                for address in case["inputs"]:
                    session.set_input(Address.parse(address), True)
                session.run()
                for area, byte, width, expected_hex in case["expected"]:
                    if area == "Y":
                        self.assertEqual(memory.read_bit(Address(area, byte, width)),
                                         expected_hex)
                    else:
                        self.assertEqual(memory.snapshot_bytes(area, byte, width),
                                         bytes.fromhex(expected_hex))

    def test_direct_dec_consumes_two_rows_and_decodes_requested_digit(self):
        memory = self.run_program("SUB 1\nRD X0.0\nDEC R200\n3011\nWRT Y0.0\nSUB 2\nSUB 64",
                                  ((Address("R", 200), 0x31, 1),), (Address("X", 0, 0),))
        self.assertEqual(memory.read_bit(Address("Y", 0, 0)), 0)

    def test_codb_converts_variable_length_signed_constant_table(self):
        source = ("SUB 1\nRD X0.0\nRD.STK X0.1\nSUB 27\n1\n2\nR0\nR10\n"
                  "-201\n7\nWRT Y0.0\nPOP\nSUB 2\nSUB 64")
        memory = self.run_program(source, ((Address("R", 0), 0, 1),), (Address("X", 0, 1),))
        self.assertEqual(memory.read(Address("R", 10)), 55)

    def test_decb_extended_conversion_and_inactive_reset(self):
        source = "SUB 1\nRD X0.0\nSUB 25\n0022\nR0\n62\nR10\nSUB 2\nSUB 64"
        result = compile_source(source)
        self.assertTrue(result.valid, result.diagnostics)
        memory = MemoryStore(memory_profile().areas)
        memory.write(Address("R", 0), 77, 2, signed=True)
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory)
        session.set_input(Address("X", 0, 0), True)
        session.run()
        self.assertEqual(memory.snapshot_bytes("R", 10, 2), b"\x00\x80")
        session.set_input(Address("X", 0, 0), False)
        session.run()
        self.assertEqual(memory.snapshot_bytes("R", 10, 2), b"\x00\x00")

    def test_dcnv_and_dcnvb_both_convert_and_report_signed_overflow(self):
        for sub_id, width, source_rows, seed, expected in (
            (14, 1, "R0\nR10", ((Address("R", 0), 42, 1),), 0x42),
            (31, 1, "1\nR0\nR10", ((Address("R", 0), -42, 1),), 0x42),
        ):
            with self.subTest(sub_id=sub_id):
                source = ("SUB 1\nRD X0.0\nRD.STK X0.1\nRD.STK X0.2\nRD.STK X0.3\n"
                          f"SUB {sub_id}\n{source_rows}\nWRT Y0.0\nPOP\nPOP\nPOP\nSUB 2\nSUB 64")
                memory = self.run_program(source, seed, (Address("X", 0, 3),))
                self.assertEqual(memory.read(Address("R", 10), width), expected)


if __name__ == "__main__":
    unittest.main()
