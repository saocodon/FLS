"""Counter memory layouts and edge behavior from manual 4.4.3/4.4.4."""
import unittest

from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession


class ExtendedCounterTests(unittest.TestCase):
    def make(self, sub, preset, register):
        source = (f'N00001: SUB 1\nN00002: RD X0.0\nRD.STK X0.1\nRD.STK X0.2\nRD.STK X0.3\n'
                  f'SUB {sub}\n{preset}\n{register}\nWRT Y0.0\nN00003: SUB 2\nN00004: SUB 64')
        result = compile_source(source)
        self.assertTrue(result.valid, result.diagnostics)
        memory = MemoryStore(memory_profile().areas)
        session = RuntimeSession()
        session.load(result.program, memory)
        return session, memory

    def pulse(self, session):
        session.set_input(Address('X', 0, 3), True)
        session.run()
        session.set_input(Address('X', 0, 3), False)
        session.run()

    def test_ctrc_addressed_preset_and_four_byte_register(self):
        session, memory = self.make(55, 'D0', 'D2')
        memory.write(Address('D', 0), 2, 2)
        for expected in (1, 2):
            self.pulse(session)
            self.assertEqual(memory.read(Address('D', 2), 2), expected)
            self.assertEqual(memory.read(Address('Y', 0, 0)), int(expected == 2))
        session.set_input(Address('X', 0, 2), True)
        session.run()
        self.assertEqual(memory.read(Address('D', 2), 4), 0)
        self.assertEqual(memory.read(Address('Y', 0, 0)), 0)

    def test_ctrd_four_byte_preset_six_byte_register_preserves_work_bytes(self):
        session, memory = self.make(223, 'D0', 'D4')
        memory.write(Address('D', 0), 2, 4)
        memory.write(Address('D', 8), 0xBEEF, 2)
        for expected in (1, 2):
            self.pulse(session)
            self.assertEqual(memory.read(Address('D', 4), 4), expected)
            self.assertEqual(memory.read(Address('Y', 0, 0)), int(expected == 2))
        self.assertEqual(memory.read(Address('D', 8), 2), 0xBEEF)

    def test_counter_must_have_w1_coil(self):
        source = 'N00001: SUB 1\nN00002: RD X0.0\nRD.STK X0.1\nRD.STK X0.2\nRD.STK X0.3\nSUB 55\nD0\nD2\nN00003: SUB 2\nN00004: SUB 64'
        self.assertIn('COUNTER_OUTPUT_REQUIRED', [d.code for d in compile_source(source).diagnostics])

    def test_ctrd_down_counter_wrap_and_reset(self):
        session, memory = self.make(223, 'D0', 'D4')
        memory.write(Address('D', 0), 2, 4)
        session.set_input(Address('X', 0, 1), True)  # UPDOWN
        session.set_input(Address('X', 0, 2), True)  # RST
        session.run()
        self.assertEqual(memory.read(Address('D', 4), 4), 2)
        self.assertEqual(memory.read(Address('Y', 0, 0)), 0)
        session.set_input(Address('X', 0, 2), False)
        for expected, output in ((1, 0), (0, 1), (2, 0)):
            self.pulse(session)
            self.assertEqual(memory.read(Address('D', 4), 4), expected)
            self.assertEqual(memory.read(Address('Y', 0, 0)), output)


if __name__ == '__main__': unittest.main()
