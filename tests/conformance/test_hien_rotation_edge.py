"""Independent HIEN ROT and DIFD state/output cases from Chapter 4."""
import unittest

from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession


class HienRotationEdgeTests(unittest.TestCase):
    def test_rot_writes_shortest_reverse_distance_and_w1(self):
        source = ("SUB 1\nRD X0.0\nRD.STK X0.1\nRD.STK X0.2\nRD.STK X0.3\n"
                  "RD.STK X0.4\nRD.STK X0.5\nSUB 6\n12\nR0\nR1\nR2\n"
                  "WRT Y0.0\nPOP\nPOP\nPOP\nPOP\nPOP\nSUB 2\nSUB 64")
        result = compile_source(source)
        self.assertTrue(result.valid, result.diagnostics)
        memory = MemoryStore(memory_profile().areas)
        memory.write(Address("R", 0), 2)
        memory.write(Address("R", 1), 0x11)
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory)
        for bit in (0, 2, 4, 5):
            session.set_input(Address("X", 0, bit), True)
        session.run()
        self.assertEqual(memory.read(Address("R", 2)), 3)
        self.assertEqual(memory.read_bit(Address("Y", 0, 0)), 1)

    def test_difd_emits_only_one_scan_on_falling_transition(self):
        result = compile_source("SUB 1\nRD X0.0\nSUB 58\n1\nWRT Y0.0\nSUB 2\nSUB 64")
        self.assertTrue(result.valid, result.diagnostics)
        memory = MemoryStore(memory_profile().areas)
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory)
        observed = []
        for active in (False, True, True, False, False):
            session.set_input(Address("X", 0, 0), active)
            session.run()
            observed.append(memory.read_bit(Address("Y", 0, 0)))
        self.assertEqual(observed, [0, 0, 0, 1, 0])


if __name__ == "__main__":
    unittest.main()
