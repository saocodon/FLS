"""WINDR/28 response layout from manual sections 4.11.3 and 5.5.3."""
import struct
import unittest
from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.cnc_fixture import CncFixtureSet, CncResponse
from fls.instructions.cnc_window import execute_windr28
from fls.domain.diagnostics import SourceSpan
from fls.domain.program import CompiledProgram, Instruction
from fls.engine.session import RuntimeSession


class WindowReadTests(unittest.TestCase):
    def memory(self):
        memory = MemoryStore(memory_profile().areas)
        memory.write(Address('R', 700), 28, 2)
        memory.write(Address('R', 708), 1, 2, signed=True)
        return memory

    def test_one_axis_response_and_error_flag(self):
        memory = self.memory()
        response = CncResponse(51, 28, struct.pack('<h', 1), struct.pack('<i', -321), 0, 0, 'test')
        fixture = CncFixtureSet(1, ('window',), (response,))
        self.assertTrue(execute_windr28(memory, Address('R', 700), fixture, 'D', True, 0))
        self.assertEqual(memory.read(Address('R', 702), 2), 0)
        self.assertEqual(memory.read(Address('R', 704), 2), 4)
        self.assertEqual(memory.read(Address('R', 710), 4, signed=True), -321)
        self.assertFalse(memory.read_bit(Address('Z', 0, 0)))

    def test_missing_fixture_does_not_mutate_control_data(self):
        memory = self.memory()
        before = memory.snapshot_bytes('R', 700, 14)
        with self.assertRaisesRegex(ValueError, 'fixture'):
            execute_windr28(memory, Address('R', 700), None, 'D', True, 0)
        self.assertEqual(memory.snapshot_bytes('R', 700, 14), before)

    def test_runtime_exposes_completion_as_w1(self):
        span = SourceSpan(1)
        instructions = (Instruction('END1', (), span), Instruction('RD', (Address('X', 0, 0),), span),
                        Instruction('WINDR', (Address('R', 700),), span, sub_id=51),
                        Instruction('WRT', (Address('Y', 0, 0),), span), Instruction('END2', (), span))
        memory = self.memory()
        response = CncResponse(51, 28, struct.pack('<h', 1), struct.pack('<i', 10), 0, 0, 'test')
        session = RuntimeSession(memory=memory, cnc_fixtures=CncFixtureSet(1, ('window',), (response,)))
        session.load(CompiledProgram('test', instructions), memory)
        session.set_input(Address('X', 0, 0), True)
        session.run()
        self.assertEqual(memory.read_bit(Address('Y', 0, 0)), 1)

    def test_hien_sub51_r700_one_axis_request_commits_coordinate_and_w1(self):
        result = compile_source("SUB 1\nRD X0.0\nSUB 51\nR700\nWRT Y0.0\nSUB 2\nSUB 64")
        self.assertTrue(result.valid, result.diagnostics)
        memory = self.memory()
        response = CncResponse(51, 28, struct.pack('<h', 1), struct.pack('<i', -321), 0, 0,
                               'manual FANUC B-64513EN/01 section 5.5.3 HIEN single-axis fixture')
        fixture = CncFixtureSet(1, ('window',), (response,),
                                provenance='manual section 5.5.3 HIEN request/result')
        session = RuntimeSession(memory=memory, cnc_fixtures=fixture)
        session.load(result.program, memory, profile_name='D', cnc_fixtures=fixture)
        session.set_input(Address('X', 0, 0), True)
        session.run()
        self.assertEqual(memory.read(Address('R', 710), 4, signed=True), -321)
        self.assertEqual(memory.read_bit(Address('Y', 0, 0)), 1)

    def test_manual_one_axis_response_across_profiles(self):
        request = struct.pack('<h', 1)
        response = CncResponse(51, 28, request, struct.pack('<i', -321), 0, 0,
                               'manual FANUC B-64513EN/01 section 5.5.3 single-axis response')
        fixture = CncFixtureSet(2800, ('window',), (response,),
                                provenance='manual section 5.5.3 one-axis fixture')
        for profile in ('A', 'B', 'C', 'D'):
            with self.subTest(profile=profile):
                memory = MemoryStore(memory_profile(profile).areas)
                memory.write(Address('R', 700), 28, 2)
                memory.write(Address('R', 708), 1, 2, signed=True)
                self.assertTrue(execute_windr28(memory, Address('R', 700), fixture,
                                                profile, True, 0))
                self.assertEqual(memory.read(Address('R', 702), 2), 0)
                self.assertEqual(memory.read(Address('R', 704), 2), 4)
                self.assertEqual(memory.read(Address('R', 710), 4, signed=True), -321)
                self.assertFalse(memory.read_bit(Address('R', 9000, 0)
                    if profile in {'A', 'B'} else Address('Z', 0, 0)))

    def test_windr28_manual_all_axes_coordinate_response_across_profiles(self):
        fixture = CncFixtureSet(2801, ('window',), (), axis_coordinates=(-12, 100),
                                provenance='FANUC B-64513EN/01 §5.5.3 all-axis coordinates')
        for profile in ('A', 'B', 'C', 'D'):
            with self.subTest(profile=profile):
                memory = MemoryStore(memory_profile(profile).areas)
                memory.write(Address('R', 700), 28, 2)
                memory.write(Address('R', 708), -1, 2, signed=True)
                self.assertTrue(execute_windr28(memory, Address('R', 700), fixture,
                                                profile, True, 0))
                self.assertEqual(memory.read(Address('R', 702), 2), 0)
                self.assertEqual(memory.read(Address('R', 704), 2), 8)
                self.assertEqual(memory.read(Address('R', 710), 4, signed=True), -12)
                self.assertEqual(memory.read(Address('R', 714), 4, signed=True), 100)

    def test_invalid_axis_completion_is_asserted_on_all_memory_profiles(self):
        for profile in ("A", "B", "C", "D"):
            with self.subTest(profile=profile):
                memory = MemoryStore(memory_profile(profile).areas)
                memory.write(Address("R", 700), 28, 2)
                memory.write(Address("R", 706), 0, 2, signed=True)
                memory.write(Address("R", 708), 99, 2, signed=True)
                before = memory.snapshot_bytes("R", 700, 14)
                fixture = CncFixtureSet(28 + ord(profile), ("window",), (),
                    axis_coordinates=(10, 20), provenance="FANUC B-64513EN/01 §5.5.3 invalid axis")
                self.assertTrue(execute_windr28(memory, Address("R", 700), fixture,
                                                profile, True, 0))
                self.assertEqual(memory.read(Address("R", 702), 2), 4)
                self.assertEqual(memory.read(Address("R", 704), 2), 0)
                self.assertEqual(memory.snapshot_bytes("R", 710, 4), before[10:14])
                flag = Address("R", 9000, 0) if profile in {"A", "B"} else Address("Z", 0, 0)
                self.assertTrue(memory.read_bit(flag))
