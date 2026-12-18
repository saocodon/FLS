"""Timer timing and reset checks derived from FANUC Chapter 4.3."""
import unittest

from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession


class TimerConformanceTests(unittest.TestCase):
    def make_session(self, cycle_ms, sub_id=24, number=1, preset=16):
        source = (f"SUB 1\nRD X0.0\nSUB {sub_id}\n{number}\n{preset}\n"
                  "WRT Y0.0\nSUB 2\nSUB 64")
        result = compile_source(source)
        self.assertTrue(result.valid, result.diagnostics)
        session = RuntimeSession(cycle_ms=cycle_ms)
        session.load(result.program, MemoryStore(memory_profile("D").areas))
        session.set_input(Address("X", 0, 0), True)
        return session

    def test_tmrb_threshold_is_measured_from_invocation_time_at_4_and_8_ms(self):
        for cycle_ms in (4, 8):
            with self.subTest(cycle_ms=cycle_ms):
                session = self.make_session(cycle_ms)
                scans_before = 16 // cycle_ms + 1
                session.run(scans_before)
                self.assertEqual(session.virtual_time_ms, 16 + cycle_ms)
                self.assertEqual(session.memory.read_bit(Address("Y", 0, 0)), 1)

    def test_tmrb_resets_start_timestamp_when_act_falls(self):
        session = self.make_session(4, preset=8)
        session.run()
        session.run()
        session.set_input(Address("X", 0, 0), False)
        session.run()
        self.assertEqual(session.memory.read_bit(Address("Y", 0, 0)), 0)
        session.set_input(Address("X", 0, 0), True)
        session.run()
        self.assertEqual(session.memory.read_bit(Address("Y", 0, 0)), 0)
        session.run()
        self.assertEqual(session.memory.read_bit(Address("Y", 0, 0)), 0)
        session.run()
        self.assertEqual(session.memory.read_bit(Address("Y", 0, 0)), 1)


if __name__ == "__main__":
    unittest.main()
