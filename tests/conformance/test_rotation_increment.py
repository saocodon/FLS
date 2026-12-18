"""ROT shortest-path example based on manual section 4.13.1."""
import unittest
from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession


class RotationTests(unittest.TestCase):
    def test_shortest_reverse_distance(self):
        source = ('N00001: SUB 1\nN00002: RD X0.0\nRD.STK X0.1\nRD.STK X0.2\n'
                  'RD.STK X0.3\nRD.STK X0.4\nRD.STK X0.5\nSUB 6\n12\nR0\nR1\nR2\n'
                  'WRT Y0.0\nN00003: SUB 2\nN00004: SUB 64')
        result = compile_source(source)
        self.assertTrue(result.valid, result.diagnostics)
        memory = MemoryStore(memory_profile().areas)
        memory.write(Address('R', 0), 0x02)
        memory.write(Address('R', 1), 0x11)
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory)
        for bit in (0, 2, 4, 5): session.set_input(Address('X', 0, bit), True)
        session.run()
        self.assertEqual(memory.read(Address('R', 2)), 3)
        self.assertEqual(memory.read_bit(Address('Y', 0, 0)), 1)

    def test_rno_forward_path_position_before_target_and_equal_position(self):
        def run(current, target, *, rno, direction, position, incremental):
            source = ('SUB 1\nRD X0.0\nRD.STK X0.1\nRD.STK X0.2\nRD.STK X0.3\n'
                      'RD.STK X0.4\nRD.STK X0.5\nSUB 6\n12\nR0\nR1\nR2\n'
                  'WRT Y0.0\nPOP\nPOP\nPOP\nPOP\nPOP\nSUB 2\nSUB 64')
            result = compile_source(source)
            self.assertTrue(result.valid, result.diagnostics)
            memory = MemoryStore(memory_profile().areas)
            memory.write(Address('R', 0), current)
            memory.write(Address('R', 1), target)
            session = RuntimeSession(memory=memory)
            session.load(result.program, memory)
            for bit, value in ((0, rno), (1, False), (2, direction), (3, position),
                               (4, incremental), (5, True)):
                session.set_input(Address('X', 0, bit), value)
            session.run()
            return memory
        reverse = run(0x03, 0x11, rno=True, direction=True, position=True, incremental=False)
        self.assertEqual(reverse.read_bcd(Address('R', 2), 1), 12)
        self.assertEqual(reverse.read_bit(Address('Y', 0, 0)), 1)
        forward = run(0x03, 0x11, rno=True, direction=False, position=False, incremental=True)
        self.assertEqual(forward.read(Address('R', 2)), 8)
        self.assertEqual(forward.read_bit(Address('Y', 0, 0)), 0)
        equal = run(0x05, 0x05, rno=False, direction=False, position=False, incremental=True)
        self.assertEqual(equal.read(Address('R', 2)), 0)

    def test_shortest_path_tie_is_rejected_and_current_boundary_is_checked(self):
        source = ('SUB 1\nRD X0.0\nRD.STK X0.1\nRD.STK X0.2\nRD.STK X0.3\n'
                  'RD.STK X0.4\nRD.STK X0.5\nSUB 6\n8\nR0\nR1\nR2\n'
                  'WRT Y0.0\nPOP\nPOP\nPOP\nPOP\nPOP\nSUB 2\nSUB 64')
        result = compile_source(source)
        self.assertTrue(result.valid, result.diagnostics)
        memory = MemoryStore(memory_profile().areas)
        memory.write(Address('R', 0), 1)
        memory.write(Address('R', 1), 5)
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory)
        for bit in (0, 2, 5):
            session.set_input(Address('X', 0, bit), True)
        with self.assertRaisesRegex(ValueError, 'bằng nhau'):
            session.run()

        memory.write(Address('R', 0), 9)
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory)
        session.set_input(Address('X', 0, 0), True)
        with self.assertRaisesRegex(ValueError, 'ngoài số vị trí'):
            session.run()
