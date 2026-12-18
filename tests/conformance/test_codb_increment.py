"""CODB variable table and reset behavior, manual 4.9.2 and HIEN syntax."""
import unittest
from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession


class CodeConversionTests(unittest.TestCase):
    def test_table_and_reset_priority(self):
        source = ('N00001: SUB 1\nN00002: RD X0.0\nRD.STK X0.1\nSUB 27\n1\n2\nR0\nR10\n'
                  '-201\n7\nWRT Y0.0\nN00003: SUB 2\nN00004: SUB 64')
        result = compile_source(source)
        self.assertTrue(result.valid, result.diagnostics)
        memory = MemoryStore(memory_profile().areas)
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory)
        session.set_input(Address('X', 0, 1), True)
        session.run()
        self.assertEqual(memory.read(Address('R', 10)), 55)
        memory.write(Address('R', 0), 2)
        session.run()
        self.assertEqual(memory.read_bit(Address('Y', 0, 0)), 1)
        session.set_input(Address('X', 0, 0), True)
        session.run()
        self.assertEqual(memory.read_bit(Address('Y', 0, 0)), 0)
        self.assertEqual(memory.read(Address('R', 10)), 55)

    def test_truncated_table_keeps_following_instruction(self):
        source = 'SUB 1\nRD X0.0\nSUB 27\n1\n2\nR0\nR1\n7\nWRT Y0.0\nSUB 2\nSUB 64'
        result = compile_source(source)
        self.assertIn('SUB_OPERANDS', {d.code for d in result.diagnostics})
