"""DIFU/DIFD behavior from manual sections 4.8.1–4.8.2."""
import unittest

from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession


class FunctionalEdgeTests(unittest.TestCase):
    def test_rising_and_falling_are_one_scan(self):
        for sub, values, expected in ((57, [0, 1, 1, 0], [0, 1, 0, 0]),
                                      (58, [0, 1, 1, 0, 0], [0, 0, 0, 1, 0])):
            result = compile_source(f'SUB 1\nRD X0.0\nSUB {sub}\n1\nWRT Y0.0\nSUB 2\nSUB 64')
            self.assertTrue(result.valid, result.diagnostics)
            memory = MemoryStore(memory_profile().areas)
            session = RuntimeSession(memory=memory)
            session.load(result.program, memory)
            actual = []
            for value in values:
                session.set_input(Address('X', 0, 0), bool(value))
                session.run()
                actual.append(memory.read_bit(Address('Y', 0, 0)))
            self.assertEqual(actual, expected)

    def test_duplicate_number_is_not_accepted(self):
        result = compile_source('SUB 1\nRD X0.0\nSUB 57\n1\nWRT Y0.0\n'
                                'RD X0.1\nSUB 58\n1\nWRT Y0.1\nSUB 2\nSUB 64')
        self.assertFalse(result.valid)
