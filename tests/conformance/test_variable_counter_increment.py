"""CTR memory layout and basic ring behavior, manual 2.2.8 and 4.4.1."""
import unittest
from dataclasses import replace
from fls.compiler.validator import compile_source
from fls.compiler.ladder_graph import build_rungs
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession
from fls.domain.fanuc_document import ProfileMetadata


class VariableCounterTests(unittest.TestCase):
    def test_fixed_counter_uses_c5000_and_binary_preset(self):
        source = ('N1: SUB 1\nN2: RD X0.0\nRD.STK X0.1\nRD.STK X0.2\n'
                  'RD.STK X0.3\nSUB 56\n1\n2\nWRT Y0.0\nN3: SUB 2\nN4: SUB 64')
        result = compile_source(source)
        self.assertTrue(result.valid, result.diagnostics)
        memory = MemoryStore(memory_profile().areas)
        session = RuntimeSession()
        session.load(result.program, memory)
        act = Address('X', 0, 3)
        for expected in (1, 2, 0):
            session.set_input(act, True)
            session.run()
            self.assertEqual(memory.read(Address('C', 5000), 2), expected)
            self.assertEqual(memory.read(Address('Y', 0, 0)), int(expected == 2))
            session.set_input(act, False)
            session.run()

    def test_count_reset_and_wrap(self):
        source = ('N00001: SUB 1\nN00002: RD X0.0\nRD.STK X0.1\nRD.STK X0.2\n'
                  'RD.STK X0.3\nSUB 5\n1\nWRT Y0.0\nN00003: SUB 2\nN00004: SUB 64')
        result = compile_source(source)
        self.assertTrue(result.valid, result.diagnostics)
        self.assertEqual([node.address for node in build_rungs(result.program)[0].control_inputs],
                         ['X0.0', 'X0.1', 'X0.2', 'X0.3'])
        memory = MemoryStore(memory_profile().areas)
        memory.write(Address('C', 0), 2, 2)
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory)
        act, out = Address('X', 0, 3), Address('Y', 0, 0)
        for count, expected_output in ((1, 0), (2, 1), (0, 0)):
            session.set_input(act, True)
            session.run()
            self.assertEqual(memory.read(Address('C', 2), 2), count)
            self.assertEqual(memory.read_bit(out), expected_output)
            session.set_input(act, False)
            session.run()
        session.set_input(Address('X', 0, 2), True)
        session.run()
        self.assertEqual(memory.read(Address('C', 2), 2), 0)
        self.assertEqual(memory.read_bit(out), 0)

    def test_bcd_down_counter_wraps_to_preset(self):
        source = ('N00001: SUB 1\nN00002: RD X0.0\nRD.STK X0.1\nRD.STK X0.2\n'
                  'RD.STK X0.3\nSUB 5\n1\nWRT Y0.0\nN00003: SUB 2\nN00004: SUB 64')
        result = compile_source(source)
        self.assertTrue(result.valid, result.diagnostics)
        program = replace(result.program, profile_context=ProfileMetadata('test', 'BCD', {}, 'test'))
        memory = MemoryStore(memory_profile().areas)
        memory.write(Address('C', 0), 0x12, 2)
        memory.write(Address('C', 2), 0x01, 2)
        session = RuntimeSession(memory=memory)
        session.load(program, memory)
        session.set_input(Address('X', 0, 0), True)
        session.set_input(Address('X', 0, 1), True)
        session.set_input(Address('X', 0, 3), True)
        session.run()
        self.assertEqual(memory.read(Address('C', 2), 2), 0x12)
