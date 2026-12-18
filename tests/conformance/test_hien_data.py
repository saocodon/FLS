"""Independent data and counter checks for the supported HIEN instruction families."""
import unittest

from fls.compiler.ladder_graph import build_rungs
from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession


class HienDataConformanceTests(unittest.TestCase):
    def test_movb_is_a_ladder_function_block_and_commits_expected_byte(self):
        result = compile_source("SUB 1\nRD X0.0\nSUB 43\nR0\nR10\nWRT Y0.0\nSUB 2\nSUB 64")
        self.assertTrue(result.valid, result.diagnostics)
        rungs = build_rungs(result.program)
        self.assertTrue(any(rung.function_opcode == "MOVB" and rung.function_operands ==
                            (Address("R", 0), Address("R", 10)) for rung in rungs))
        memory = MemoryStore(memory_profile("B").areas)
        memory.write(Address("R", 0), 0xA7)
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory, profile_name="B")
        session.set_input(Address("X", 0, 0), True)
        session.run()
        self.assertEqual(memory.read(Address("R", 10)), 0xA7)
        self.assertEqual(memory.read_bit(Address("Y", 0, 0)), 1)

    def test_ctrc_uses_independent_count_edges_and_w1_coil(self):
        source = ("SUB 1\nRD X0.0\nRD.STK X0.1\nRD.STK X0.2\nRD.STK X0.3\n"
                  "SUB 55\nD0\nD2\nWRT Y0.0\nPOP\nPOP\nPOP\nSUB 2\nSUB 64")
        result = compile_source(source)
        self.assertTrue(result.valid, result.diagnostics)
        memory = MemoryStore(memory_profile("B").areas)
        memory.write(Address("D", 0), 2, 2)
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory, profile_name="B")
        session.set_input(Address("X", 0, 3), True)  # ACT count edge
        session.run()
        self.assertEqual(memory.read(Address("D", 2), 2), 1)
        self.assertEqual(memory.read_bit(Address("Y", 0, 0)), 0)
        session.set_input(Address("X", 0, 3), False)
        session.run()
        session.set_input(Address("X", 0, 3), True)
        session.run()
        self.assertEqual(memory.read(Address("D", 2), 2), 2)
        self.assertEqual(memory.read_bit(Address("Y", 0, 0)), 1)

    def test_counter_without_w1_coil_is_rejected(self):
        source = "SUB 1\nRD X0.0\nRD.STK X0.1\nRD.STK X0.2\nRD.STK X0.3\nSUB 55\nD0\nD2\nSUB 2\nSUB 64"
        result = compile_source(source)
        self.assertIn("COUNTER_OUTPUT_REQUIRED", {item.code for item in result.diagnostics})

    def test_hien_move_nume_and_numeb_values_follow_manual_formats(self):
        cases = (
            ("MOVE", "RD X0.0\nSUB 8\n1111\n0000\nR0\nR10", ((Address("R", 0), 0xA5),),
             ((Address("R", 10), 1, 0xA0),)),
            ("NUMEB", "RD X0.0\nSUB 40\n21\n-5\nD100", (),
             ((Address("D", 100), 1, 0xFB), (Address("D", 101), 1, 0xFB))),
            ("NUME", "RD X0.0\nRD.STK X0.1\nSUB 23\n1234\nD200", (),
             ((Address("D", 200), 2, 0x1234),)),
        )
        for name, body, seeds, expected in cases:
            with self.subTest(instruction=name):
                source = f"SUB 1\n{body}\nWRT Y0.0\nPOP\nSUB 2\nSUB 64" if name == "NUME" else f"SUB 1\n{body}\nWRT Y0.0\nSUB 2\nSUB 64"
                result = compile_source(source)
                self.assertTrue(result.valid, result.diagnostics)
                memory = MemoryStore(memory_profile("B").areas)
                for address, value in seeds:
                    memory.write(address, value)
                if name == "MOVE":
                    memory.write(Address("R", 0), 0xA5)
                session = RuntimeSession(memory=memory)
                session.load(result.program, memory, profile_name="B")
                for bit in ((0, True), (1, True)) if name == "NUME" else ((0, True),):
                    session.set_input(Address("X", 0, bit[0]), bit[1])
                session.run()
                for address, width, value in expected:
                    self.assertEqual(memory.read(address, width), value)
                self.assertEqual(memory.read_bit(Address("Y", 0, 0)), 1)

    def test_extended_numeb_validates_full_destination_before_any_write(self):
        result = compile_source("SUB 1\nRD X0.0\nSUB 40\n21\n-5\nD59999\nSUB 2\nSUB 64")
        self.assertTrue(result.valid, result.diagnostics)
        memory = MemoryStore(memory_profile("D").areas)
        memory.write(Address("D", 59999), 0x77)
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory, profile_name="D")
        session.set_input(Address("X", 0, 0), True)
        with self.assertRaises(ValueError):
            session.run()
        self.assertEqual(memory.read(Address("D", 59999)), 0x77)


if __name__ == "__main__":
    unittest.main()
