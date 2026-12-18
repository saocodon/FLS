"""COMP and COIN behavior per B-64513EN/01 sections 4.7.9–4.7.10."""
import unittest
from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession


class BcdComparisonTests(unittest.TestCase):
    def test_compare_and_retained_output(self):
        for sub, constant, expected in ((15, 12, 1), (15, 13, 0), (16, 12, 1), (16, 11, 0)):
            source = (f'N00001: SUB 1\nN00002: RD X0.0\nRD.STK X0.1\nSUB {sub}\n0\n{constant}\nR10\n'
                      'WRT Y0.0\nN00003: SUB 2\nN00004: SUB 64')
            result = compile_source(source)
            self.assertTrue(result.valid, result.diagnostics)
            memory = MemoryStore(memory_profile().areas)
            memory.write(Address('R', 10), 0x12)
            session = RuntimeSession(memory=memory)
            session.load(result.program, memory)
            session.set_input(Address('X', 0, 1), True)
            session.run()
            self.assertEqual(memory.read_bit(Address('Y', 0, 0)), expected)
            session.set_input(Address('X', 0, 1), False)
            memory.write(Address('R', 10), 0x99)
            session.run()
            self.assertEqual(memory.read_bit(Address('Y', 0, 0)), expected)
