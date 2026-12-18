"""Independent comparison and arithmetic fixtures for HIEN's Chapter 4 forms."""
import unittest

from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession


class HienMathConformanceTests(unittest.TestCase):
    def test_comp_and_coin_compare_bcd_constant_and_operand(self):
        for sub, raw, expected in ((15, 0x25, 1), (16, 0x25, 1), (16, 0x26, 0)):
            with self.subTest(sub=sub, raw=raw):
                source = (f"SUB 1\nRD X0.0\nRD.STK X0.1\nSUB {sub}\n0\n25\nR0\n"
                          "WRT Y0.0\nPOP\nSUB 2\nSUB 64")
                result = compile_source(source)
                self.assertTrue(result.valid, result.diagnostics)
                memory = MemoryStore(memory_profile().areas)
                memory.write(Address("R", 0), raw)
                session = RuntimeSession(memory=memory)
                session.load(result.program, memory)
                session.set_input(Address("X", 0, 1), True)
                session.run()
                self.assertEqual(memory.read_bit(Address("Y", 0, 0)), expected)

    def test_compb_sets_shared_negative_result_and_addb_subb_write_signed_data(self):
        compare = compile_source("SUB 1\nRD X0.0\nSUB 32\n1\n-1\nR0\nSUB 2\nSUB 64")
        self.assertTrue(compare.valid, compare.diagnostics)
        memory = MemoryStore(memory_profile("B").areas)
        memory.write(Address("R", 0), 0)
        session = RuntimeSession(memory=memory)
        session.load(compare.program, memory, profile_name="B")
        session.set_input(Address("X", 0, 0), True)
        session.run()
        self.assertEqual(memory.read(Address("R", 9000)) & 0x23, 0x02)

        for sub, expected in ((36, 9), (37, 1)):
            with self.subTest(sub=sub):
                source = (f"SUB 1\nRD X0.0\nRD.STK X0.1\nSUB {sub}\n1\nR0\n4\nR10\n"
                          "WRT Y0.0\nPOP\nSUB 2\nSUB 64")
                result = compile_source(source)
                self.assertTrue(result.valid, result.diagnostics)
                memory = MemoryStore(memory_profile().areas)
                memory.write(Address("R", 0), 5)
                session = RuntimeSession(memory=memory)
                session.load(result.program, memory)
                session.set_input(Address("X", 0, 1), True)
                session.run()
                self.assertEqual(memory.read(Address("R", 10)), expected)


if __name__ == "__main__":
    unittest.main()
