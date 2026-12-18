"""DISPB request/status behavior, B-64513EN/01 section 4.11.1."""
import unittest
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.cnc_fixture import CncFixtureSet, CncResponse
from fls.instructions.cnc_display import execute_dispb


class MessageDisplayTests(unittest.TestCase):
    def test_sub41_legacy_operand_100_integrates_with_profile_messages(self):
        from fls.compiler.validator import compile_source
        from fls.engine.session import RuntimeSession
        result = compile_source("SUB 1\nRD X0.0\nSUB 41\n100\nSUB 2\nSUB 64")
        self.assertTrue(result.valid, result.diagnostics)
        memory = MemoryStore(memory_profile('B').areas)
        memory.write_bit(Address('A', 0, 0), True)
        fixture = CncFixtureSet(1, ('display',), (), display_capacity=1, provenance='HIEN test')
        session = RuntimeSession(memory=memory, cnc_fixtures=fixture)
        session.load(result.program, memory, profile_name='B', cnc_fixtures=fixture)
        session.set_input(Address('X', 0, 0), True)
        session.run()
        self.assertEqual(session.displayed_messages, ('A0.0',))
        self.assertTrue(memory.read_bit(Address('A', 9000, 0)))

    def test_explicit_display_response_updates_status(self):
        memory = MemoryStore(memory_profile('B').areas)
        memory.write_bit(Address('A', 0, 0), True)
        request = bytes([1]) + bytes(249)
        response = CncResponse(41, None, request, request, 0, 0, 'test')
        fixture = CncFixtureSet(1, ('display',), (response,))
        displayed = execute_dispb(memory, fixture, 'B', True, 0)
        self.assertEqual(displayed, ('A0.0',))
        self.assertTrue(memory.read_bit(Address('A', 9000, 0)))
        self.assertIsNone(execute_dispb(memory, None, 'B', False, 0))

    def test_missing_fixture_leaves_status_unchanged(self):
        memory = MemoryStore(memory_profile('B').areas)
        with self.assertRaisesRegex(ValueError, 'fixture'):
            execute_dispb(memory, None, 'B', True, 0)
        self.assertEqual(memory.read(Address('A', 9000)), 0)

    def test_capacity_configuration_shows_requested_messages(self):
        memory = MemoryStore(memory_profile('B').areas)
        memory.write_bit(Address('A', 1, 2), True)
        fixture = CncFixtureSet(1, ('display',), (), display_capacity=2, provenance='test')
        self.assertEqual(execute_dispb(memory, fixture, 'B', True, 0), ('A1.2',))
