"""DEC examples and modes from B-64513EN/01, section 4.9.5."""
import unittest
from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession


class DecodeTests(unittest.TestCase):
    def test_bcd_decode_and_act(self):
        result = compile_source('SUB 1\nRD X0.0\nDEC R200\n3011\nWRT Y0.0\nSUB 2\nSUB 64')
        self.assertTrue(result.valid, result.diagnostics)
        memory = MemoryStore(memory_profile().areas)
        memory.write(Address('R', 200), 0x30)
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory)
        session.run()
        self.assertEqual(memory.read_bit(Address('Y', 0, 0)), 0)
        session.set_input(Address('X', 0, 0), True)
        session.run()
        self.assertEqual(memory.read_bit(Address('Y', 0, 0)), 1)
        memory.write(Address('R', 200), 0x31)
        session.run()
        self.assertEqual(memory.read_bit(Address('Y', 0, 0)), 0)

    def test_alias_and_bad_mode(self):
        self.assertTrue(compile_source('SUB 1\nRD X0.0\nD R0\n511\nWRT Y0.0\nSUB 2\nSUB 64').valid)
        self.assertFalse(compile_source('SUB 1\nRD X0.0\nDEC R0\n512\nWRT Y0.0\nSUB 2\nSUB 64').valid)

    def test_decb_extended_and_inactive_clears_output(self):
        source = 'SUB 1\nRD X0.0\nSUB 25\n0022\nR0\n62\nR10\nSUB 2\nSUB 64'
        result = compile_source(source)
        self.assertTrue(result.valid, result.diagnostics)
        memory = MemoryStore(memory_profile().areas)
        memory.write(Address('R', 0), 77, 2, signed=True)
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory)
        session.set_input(Address('X', 0, 0), True)
        session.run()
        self.assertEqual(memory.snapshot_bytes('R', 10, 2), b'\x00\x80')
        session.set_input(Address('X', 0, 0), False)
        session.run()
        self.assertEqual(memory.snapshot_bytes('R', 10, 2), b'\x00\x00')
