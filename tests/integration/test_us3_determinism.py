"""US3 manual-derived virtual-time repeatability at supported scan periods."""
import unittest

from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession
from fls.engine.session import SimulationConfig


class US3DeterminismTests(unittest.TestCase):
    def make_session(self, cycle_ms, pacing="real"):
        source = "SUB 1\nRD X0.0\nSUB 24\n1\n16\nWRT Y0.0\nSUB 2\nSUB 64"
        compiled = compile_source(source)
        self.assertTrue(compiled.valid, compiled.diagnostics)
        session = RuntimeSession(config=SimulationConfig(base_period_ms=cycle_ms, pacing=pacing))
        session.load(compiled.program, MemoryStore(memory_profile("D").areas))
        session.set_input(Address("X", 0, 0), True)
        return session

    def test_repeated_scans_have_same_timer_timestamp_and_output_at_4_and_8_ms(self):
        for cycle_ms in (4, 8):
            with self.subTest(cycle_ms=cycle_ms):
                left, right = self.make_session(cycle_ms), self.make_session(cycle_ms)
                left.run(100)
                right.run(100)
                self.assertEqual(left.virtual_time_ms, right.virtual_time_ms)
                self.assertEqual(left.virtual_time_ms, 100 * cycle_ms)
                self.assertEqual(left.fixed_timers, right.fixed_timers)
                self.assertEqual(left.trace, right.trace)
                self.assertEqual(left.memory.read_bit(Address("Y", 0, 0)), 1)

    def test_slow_real_and_fast_pacing_preserve_identical_virtual_scan_results(self):
        for cycle_ms in (4, 8):
            sessions = [self.make_session(cycle_ms, pacing) for pacing in ("slow", "real", "fast")]
            for session in sessions:
                session.run(100)
            expected_time = 100 * cycle_ms
            for session in sessions:
                self.assertEqual(session.virtual_time_ms, expected_time)
                self.assertEqual(session.memory.read_bit(Address("Y", 0, 0)), 1)
            self.assertEqual([session.trace for session in sessions],
                             [sessions[0].trace] * len(sessions))
            self.assertEqual([session.fixed_timers for session in sessions],
                             [sessions[0].fixed_timers] * len(sessions))

    def test_wall_clock_period_changes_only_with_pacing(self):
        values = {mode: RuntimeSession(config=SimulationConfig(base_period_ms=4, pacing=mode)).wall_clock_period_seconds
                  for mode in ("slow", "real", "fast")}
        self.assertEqual(values, {"slow": 0.008, "real": 0.004, "fast": 0.0})


if __name__ == "__main__":
    unittest.main()
