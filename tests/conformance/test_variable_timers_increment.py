"""Variable on-delay TMR from manual sections 4.3.1 and 2.3.2."""
import unittest
from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession


class VariableTimerTests(unittest.TestCase):
    def test_setting_and_precision_memory_drive_delay(self):
        result = compile_source('SUB 1\nRD X0.0\nTMR 9\nWRT Y0.0\nSUB 2\nSUB 64')
        self.assertTrue(result.valid, result.diagnostics)
        memory = MemoryStore(memory_profile().areas)
        memory.write(Address('T', 16), 3, 2)  # 3 × 8 ms default
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory)
        session.set_input(Address('X', 0, 0), True)
        for expected in (0, 0, 0, 1):
            session.run()
            self.assertEqual(memory.read_bit(Address('Y', 0, 0)), expected)
        session.set_input(Address('X', 0, 0), False)
        session.run()
        self.assertEqual(memory.read_bit(Address('Y', 0, 0)), 0)

    def test_alternate_precision_and_invalid_setting(self):
        result = compile_source('SUB 1\nRD X0.0\nT 1\nWRT Y0.0\nSUB 2\nSUB 64')
        self.assertTrue(result.valid, result.diagnostics)
        memory = MemoryStore(memory_profile().areas)
        memory.write(Address('T', 0), 2, 2)
        memory.write(Address('T', 9000), 2, 2)  # 2 × 10 ms
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory)
        session.set_input(Address('X', 0, 0), True)
        session.run(3)
        self.assertEqual(memory.read_bit(Address('Y', 0, 0)), 0)
        session.run()
        self.assertEqual(memory.read_bit(Address('Y', 0, 0)), 1)

    def test_duplicate_and_missing_output_are_rejected(self):
        duplicate = compile_source('SUB 1\nRD X0.0\nTMR 9\nWRT Y0.0\nRD X0.1\nTMR 9\nWRT Y0.1\nSUB 2\nSUB 64')
        self.assertIn('DUPLICATE_TIMER', {d.code for d in duplicate.diagnostics})
        missing = compile_source('SUB 1\nRD X0.0\nTMR 9\nSUB 2\nSUB 64')
        self.assertIn('TIMER_OUTPUT_REQUIRED', {d.code for d in missing.diagnostics})
