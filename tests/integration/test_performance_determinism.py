"""Large repeated scans must stay deterministic after runtime optimizations."""
import unittest

from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession


class PerformanceDeterminismTests(unittest.TestCase):
    def make_session(self):
        source = "\n".join(("RD X0.0", "AND.NOT X0.1", "RD.STK X0.2", "OR.STK",
                             "WRT Y0.0", "SUB 1", "SUB 2", "SUB 64"))
        result = compile_source(source)
        self.assertTrue(result.valid, result.diagnostics)
        memory = MemoryStore(memory_profile("D").areas)
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory)
        session.set_input(Address("X", 0, 0), True)
        session.set_input(Address("X", 0, 2), True)
        return session

    def test_one_thousand_scans_match_with_bulk_sampled_images(self):
        left, right = self.make_session(), self.make_session()
        left.run(1000)
        right.run(1000)
        self.assertEqual(left.virtual_time_ms, 8000)
        self.assertEqual(left.memory.read(Address("Y", 0)), right.memory.read(Address("Y", 0)))
        self.assertEqual(left.memory.read(Address("Y", 0)), 1)
        self.assertEqual(left.inputs.sampled.get(("X", 0)), right.inputs.sampled.get(("X", 0)))
        self.assertEqual(left.trace, right.trace)


if __name__ == "__main__":
    unittest.main()
