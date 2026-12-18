"""COMPB and ADDB/SUBB shared flags, manual sections 4.7.8 and 4.10.1–2."""
import unittest
from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession


class LegacyBinaryTests(unittest.TestCase):
    def test_compare_byte_constant_with_same_raw_byte(self):
        source = 'N00001: SUB 1\nN00002: RD X0.0\nSUB 32\n1\n200\nR1\nN00003: SUB 2\nN00004: SUB 64'
        result = compile_source(source)
        self.assertTrue(result.valid, result.diagnostics)
        memory = MemoryStore(memory_profile().areas)
        memory.write(Address('R', 1), 200)
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory)
        session.set_input(Address('X', 0, 0), True)
        session.run()
        self.assertTrue(memory.read_bit(Address('Z', 0, 0)))
        self.assertFalse(memory.read_bit(Address('Z', 0, 5)))

    def test_add_overflow_writes_low_bits_and_flags(self):
        source = ('N00001: SUB 1\nN00002: RD X0.0\nRD.STK X0.1\nSUB 36\n1\nR0\n1\nR10\n'
                  'WRT Y0.0\nN00003: SUB 2\nN00004: SUB 64')
        result = compile_source(source)
        self.assertTrue(result.valid, result.diagnostics)
        memory = MemoryStore(memory_profile().areas)
        memory.write(Address('R', 0), 127)
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory)
        session.set_input(Address('X', 0, 1), True)
        session.run()
        self.assertEqual(memory.read(Address('R', 10)), 0x80)
        self.assertTrue(memory.read_bit(Address('Z', 0, 5)))
        self.assertTrue(memory.read_bit(Address('Y', 0, 0)))
        session.set_input(Address('X', 0, 0), True)
        session.run()
        self.assertFalse(memory.read_bit(Address('Y', 0, 0)))
