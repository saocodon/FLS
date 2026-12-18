"""COM/COME and JMP/JMPE range behavior from Chapter 4.12.1-4.12.4."""
import unittest

from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession


class ControlRegionTests(unittest.TestCase):
    def run_source(self, source, inputs=(), seed=None):
        result = compile_source(source)
        self.assertTrue(result.valid, result.diagnostics)
        memory = MemoryStore(memory_profile().areas)
        if seed:
            seed(memory)
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory)
        for bit in inputs:
            session.set_input(Address('X', 0, bit), True)
        session.run()
        return memory, session

    def test_com_gates_coils_but_functional_processing_still_runs(self):
        source = ('SUB 1\nRD X0.0\nSUB 9\n0\nRD X0.1\nSUB 8\n0001\n1111\nR0\nR10\n'
                  'WRT Y0.0\nSUB 29\nSUB 2\nSUB 64')
        memory, _ = self.run_source(source, inputs=(1,), seed=lambda m: m.write(Address('R', 0), 0xA5))
        self.assertEqual(memory.read(Address('R', 10)), 5)
        self.assertEqual(memory.read_bit(Address('Y', 0, 0)), 0)
        active, _ = self.run_source(source, inputs=(0, 1), seed=lambda m: m.write(Address('R', 0), 0xA5))
        self.assertEqual(active.read_bit(Address('Y', 0, 0)), 1)

    def test_jmp_skips_to_jmpe_and_execution_continues_after_range(self):
        source = ('SUB 1\nRD X0.0\nSUB 10\n0\nRD X0.1\nWRT Y0.0\n'
                  'SUB 30\nRD X0.2\nWRT Y0.1\nSUB 2\nSUB 64')
        skipped, session = self.run_source(source, inputs=(0, 1, 2))
        self.assertEqual(skipped.read_bit(Address('Y', 0, 0)), 0)
        self.assertEqual(skipped.read_bit(Address('Y', 0, 1)), 1)
        self.assertIn('skipped', session.marks.values())
        normal, _ = self.run_source(source, inputs=(1, 2))
        self.assertEqual(normal.read_bit(Address('Y', 0, 0)), 1)

    def test_missing_or_unmatched_region_end_is_a_compile_error(self):
        for source, code in (
            ('SUB 1\nRD X0.0\nSUB 9\n0\nSUB 2\nSUB 64', 'COM_FUNCTION_MISSING'),
            ('SUB 1\nRD X0.0\nSUB 10\n0\nSUB 2\nSUB 64', 'JUMP_FUNCTION_MISSING'),
            ('SUB 1\nSUB 29\nSUB 2\nSUB 64', 'UNMATCHED_COME'),
            ('SUB 1\nSUB 30\nSUB 2\nSUB 64', 'UNMATCHED_JMPE'),
        ):
            self.assertIn(code, {d.code for d in compile_source(source).diagnostics})

