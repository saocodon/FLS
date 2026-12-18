"""Stopwatch behavior from B-64513EN/01 section 4.3.5."""
import unittest

from fls.compiler.validator import compile_source
from fls.compiler.ladder_graph import build_rungs
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession


class StopwatchTests(unittest.TestCase):
    def make_session(self, number=221, threshold=16):
        source = (f'N1: SUB 1\nN2: RD X0.0\nRD.STK X0.1\nSUB {number}\n'
                  f'{threshold}\nD0\nR0\nWRT Y0.0\nN3: SUB 2\nN4: SUB 64')
        result = compile_source(source)
        self.assertTrue(result.valid, result.diagnostics)
        self.assertEqual([n.address for n in build_rungs(result.program)[0].control_inputs], ['X0.0', 'X0.1'])
        memory = MemoryStore(memory_profile().areas)
        session = RuntimeSession()
        session.load(result.program, memory)
        return session, memory

    def test_accumulates_through_off_cycle_and_reset_has_priority(self):
        session, memory = self.make_session()
        session.set_input(Address('X', 0, 1), True)
        session.run()
        self.assertEqual(memory.read(Address('D', 0), 4), 0)
        session.run()
        self.assertEqual(memory.read(Address('D', 0), 4), 8)
        session.set_input(Address('X', 0, 1), False)
        session.run()
        self.assertEqual(memory.read(Address('D', 0), 4), 16)
        self.assertEqual(memory.read(Address('Y', 0, 0)), 1)
        session.run()
        self.assertEqual(memory.read(Address('D', 0), 4), 16)
        session.set_input(Address('X', 0, 0), True)
        session.set_input(Address('X', 0, 1), True)
        session.run()
        self.assertEqual(memory.read(Address('D', 0), 4), 0)
        self.assertEqual(memory.read(Address('Y', 0, 0)), 0)

    def test_seconds_retain_fraction_during_pause(self):
        session, memory = self.make_session(222, 1)
        session.set_input(Address('X', 0, 1), True)
        for _ in range(126): session.run()
        self.assertEqual(memory.read(Address('D', 0), 4), 1)
        self.assertEqual(memory.read(Address('Y', 0, 0)), 1)

    def test_missing_output_rejected(self):
        source = 'N1: SUB 1\nN2: RD X0.0\nRD.STK X0.1\nSUB 221\n1\nD0\nR0\nN3: SUB 2\nN4: SUB 64'
        self.assertIn('TIMER_OUTPUT_REQUIRED', [d.code for d in compile_source(source).diagnostics])

    def test_tmrc_minimum_delay_and_reset(self):
        source = 'N1: SUB 1\nN2: RD X0.0\nSUB 54\n0\nD0\nR0\nWRT Y0.0\nN3: SUB 2\nN4: SUB 64'
        result = compile_source(source)
        self.assertTrue(result.valid, result.diagnostics)
        memory = MemoryStore(memory_profile().areas)
        session = RuntimeSession()
        session.load(result.program, memory)
        session.set_input(Address('X', 0, 0), True)
        session.run()
        self.assertEqual(memory.read(Address('Y', 0, 0)), 0)
        session.run()
        self.assertEqual(memory.read(Address('Y', 0, 0)), 1)
        session.set_input(Address('X', 0, 0), False)
        session.run()
        self.assertEqual(memory.read(Address('Y', 0, 0)), 0)

    def test_tmrc_invalid_accuracy_rejected(self):
        source = 'N1: SUB 1\nN2: RD X0.0\nSUB 54\n8\nD0\nR0\nWRT Y0.0\nN3: SUB 2\nN4: SUB 64'
        self.assertFalse(compile_source(source).valid)

    def test_tmrbf_keeps_relay_on_until_fixed_off_delay_expires(self):
        source = 'SUB 1\nRD X0.0\nSUB 77\n1\n16\nWRT Y0.0\nSUB 2\nSUB 64'
        result = compile_source(source)
        self.assertTrue(result.valid, result.diagnostics)
        memory = MemoryStore(memory_profile('B').areas)
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory, profile_name='B')
        session.set_input(Address('X', 0, 0), True)
        session.run(1)
        self.assertTrue(memory.read_bit(Address('Y', 0, 0)))

        session.set_input(Address('X', 0, 0), False)
        session.run(1)
        self.assertTrue(memory.read_bit(Address('Y', 0, 0)))
        session.run(1)
        self.assertTrue(memory.read_bit(Address('Y', 0, 0)))
        session.run(1)
        self.assertFalse(memory.read_bit(Address('Y', 0, 0)))
