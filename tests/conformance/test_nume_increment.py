"""NUME constant definition, B-64513EN/01 section 4.10.10."""
import unittest
from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession


class NumeTests(unittest.TestCase):
    def test_four_digit_constant_and_inactive(self):
        source = ('N00001: SUB 1\nN00002: RD X0.0\nRD.STK X0.1\nSUB 23\n1234\nR10\n'
                  'N00003: SUB 2\nN00004: SUB 64')
        result = compile_source(source)
        self.assertTrue(result.valid, result.diagnostics)
        memory = MemoryStore(memory_profile().areas)
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory)
        session.set_input(Address('X', 0, 0), True)
        session.run()
        self.assertEqual(memory.read(Address('R', 10), 2), 0)
        session.set_input(Address('X', 0, 1), True)
        session.run()
        self.assertEqual(memory.read(Address('R', 10), 2), 0x1234)
