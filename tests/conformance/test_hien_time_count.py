"""Independent timer/counter witnesses for the instruction families used by HIEN."""
import unittest

from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession


class HienTimeCountTests(unittest.TestCase):
    def test_direct_tmr_advances_from_virtual_time_at_four_and_eight_ms(self):
        for period in (4, 8):
            with self.subTest(period_ms=period):
                source = "SUB 1\nRD X0.0\nTMR 9\nWRT Y0.0\nSUB 2\nSUB 64"
                result = compile_source(source)
                self.assertTrue(result.valid, result.diagnostics)
                memory = MemoryStore(memory_profile().areas)
                memory.write(Address("T", 16), 2, 2)
                session = RuntimeSession(cycle_ms=period, memory=memory)
                session.load(result.program, memory)
                session.set_input(Address("X", 0, 0), True)
                observed = []
                for _ in range(16 // period + 1):
                    session.run()
                    observed.append(memory.read_bit(Address("Y", 0, 0)))
                self.assertEqual(observed[-1], 1)

    def test_tmrb_fixed_delay_completes_on_due_virtual_cycle(self):
        source = "SUB 1\nRD X0.0\nSUB 24\n1\n16\nWRT Y0.0\nSUB 2\nSUB 64"
        result = compile_source(source)
        self.assertTrue(result.valid, result.diagnostics)
        memory = MemoryStore(memory_profile().areas)
        session = RuntimeSession(cycle_ms=8, memory=memory)
        session.load(result.program, memory)
        session.set_input(Address("X", 0, 0), True)
        session.run(3)
        self.assertEqual(session.virtual_time_ms, 24)
        self.assertEqual(memory.read_bit(Address("Y", 0, 0)), 1)

    def test_ctr_counts_only_act_edges_and_resets_to_zero(self):
        source = ("SUB 1\nRD X0.0\nRD.STK X0.1\nRD.STK X0.2\nRD.STK X0.3\n"
                  "SUB 5\n1\nWRT Y0.0\nPOP\nPOP\nPOP\nSUB 2\nSUB 64")
        result = compile_source(source)
        self.assertTrue(result.valid, result.diagnostics)
        memory = MemoryStore(memory_profile().areas)
        memory.write(Address("C", 0), 2, 2)
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory)
        session.set_input(Address("X", 0, 3), True)
        session.run()
        self.assertEqual(memory.read(Address("C", 2), 2), 1)
        self.assertEqual(memory.read_bit(Address("Y", 0, 0)), 0)
        session.run()  # held ACT is not a second count edge
        self.assertEqual(memory.read(Address("C", 2), 2), 1)
        session.set_input(Address("X", 0, 3), False)
        session.run()
        session.set_input(Address("X", 0, 3), True)
        session.run()
        self.assertEqual(memory.read(Address("C", 2), 2), 2)
        self.assertEqual(memory.read_bit(Address("Y", 0, 0)), 1)
        session.set_input(Address("X", 0, 2), True)
        session.run()
        self.assertEqual(memory.read(Address("C", 2), 2), 0)
        self.assertEqual(memory.read_bit(Address("Y", 0, 0)), 0)


if __name__ == "__main__":
    unittest.main()
