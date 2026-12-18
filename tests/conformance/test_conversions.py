"""Manual-derived conversion checks for Chapter 4.9."""
import unittest

from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession


class ConversionConformanceTests(unittest.TestCase):
    def test_cod_bcd_table_lookup_width_error_hold_and_reset(self):
        source = ("SUB 1\nRD X0.0\nRD.STK X0.1\nRD.STK X0.2\nSUB 7\n"
                  "2\nR10\nR30\n137\n42\nWRT Y0.0\nPOP\nPOP\nSUB 2\nSUB 64")
        compiled = compile_source(source)
        self.assertTrue(compiled.valid, compiled.diagnostics)
        memory = MemoryStore(memory_profile().areas)
        memory.write(Address("R", 10), 0x01)  # BCD index 1
        session = RuntimeSession(memory=memory)
        session.load(compiled.program, memory)
        session.set_input(Address("X", 0, 0), True)   # BYT=2-digit table values
        session.set_input(Address("X", 0, 1), False)  # RST off
        session.set_input(Address("X", 0, 2), True)   # ACT on
        session.run()
        self.assertEqual(memory.read(Address("R", 30), 2), 0x0042)
        self.assertFalse(memory.read_bit(Address("Y", 0, 0)))

        memory.write(Address("R", 10), 0x09)
        session.run()
        self.assertTrue(memory.read_bit(Address("Y", 0, 0)))
        memory.write(Address("R", 10), 0x01)
        session.set_input(Address("X", 0, 2), False)  # inactive preserves W1
        session.run()
        self.assertTrue(memory.read_bit(Address("Y", 0, 0)))
        session.set_input(Address("X", 0, 1), True)   # reset has priority
        session.run()
        self.assertFalse(memory.read_bit(Address("Y", 0, 0)))

    def test_cod_rejects_incomplete_table_and_bad_bcd_index_at_runtime(self):
        bad_source = "SUB 1\nRD X0.0\nRD.STK X0.1\nRD.STK X0.2\nSUB 7\n2\nR10\nR30\n137\nWRT Y0.0\nPOP\nPOP\nSUB 2\nSUB 64"
        self.assertFalse(compile_source(bad_source).valid)
        source = ("SUB 1\nRD X0.0\nRD.STK X0.1\nRD.STK X0.2\nSUB 7\n"
                  "1\nR10\nR30\n42\nWRT Y0.0\nPOP\nPOP\nSUB 2\nSUB 64")
        compiled = compile_source(source)
        self.assertTrue(compiled.valid, compiled.diagnostics)
        memory = MemoryStore(memory_profile().areas)
        memory.write(Address("R", 10), 0x1A)
        session = RuntimeSession(memory=memory)
        session.load(compiled.program, memory)
        session.set_input(Address("X", 0, 0), False)
        session.set_input(Address("X", 0, 1), False)
        session.set_input(Address("X", 0, 2), True)
        with self.assertRaisesRegex(ValueError, "BCD"):
            session.run()


if __name__ == "__main__":
    unittest.main()
