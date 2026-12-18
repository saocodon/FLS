"""Position-signal fixtures from B-64513EN/01 sections 4.11.6–4.11.7."""
import unittest

from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.cnc_fixture import CncFixtureSet
from fls.engine.session import RuntimeSession


def session_for(source, coords, *, output_seed=0, fixture=None):
    result = compile_source(source)
    if not result.valid:
        raise AssertionError(result.diagnostics)
    memory = MemoryStore(memory_profile("D").areas)
    memory.write(Address("R", 100), 1)
    memory.write(Address("R", 101), -100, 4, signed=True)
    memory.write(Address("R", 105), 100, 4, signed=True)
    memory.write(Address("R", 200), 1)
    for index, value in enumerate((-100, -50, 0, 50, 100, 150, 200)):
        memory.write(Address("R", 201 + index * 4), value, 4, signed=True)
    memory.write(Address("R", 240), output_seed)
    fixture = fixture or CncFixtureSet(1, ("position",), (), axis_coordinates=coords, provenance="manual fixture")
    session = RuntimeSession(memory=memory, cnc_fixtures=fixture)
    session.load(result.program, memory, cnc_fixtures=fixture)
    session.set_input(Address("X", 0, 0), True)
    return session, memory


class PositionSignalTests(unittest.TestCase):
    def test_psgn2_basic_format_inclusive_range_and_error_flag(self):
        source = "SUB 1\nRD X0.0\nSUB 63\nR100\nWRT Y0.0\nSUB 2\nSUB 64"
        session, memory = session_for(source, (100,))
        session.run()
        self.assertEqual(memory.read_bit(Address("Y", 0, 0)), 1)
        self.assertEqual(memory.read_bit(Address("Z", 0, 0)), 0)
        session.cnc_fixtures = CncFixtureSet(2, ("position",), (), axis_coordinates=(101,), provenance="range miss")
        session.run()
        self.assertEqual(memory.read_bit(Address("Y", 0, 0)), 0)

    def test_psgn2_extended_format_supports_path_one_and_rejects_other_paths(self):
        source = "SUB 1\nRD X0.0\nSUB 63\nR300\nWRT Y0.0\nSUB 2\nSUB 64"
        session, memory = session_for(source, (0,))
        memory.write(Address("R", 300), 0, 2)
        memory.write(Address("R", 302), 0)  # path 0 is the manual's path-1 alias
        memory.write(Address("R", 303), 1)
        memory.write(Address("R", 304), -1, 4, signed=True)
        memory.write(Address("R", 308), 1, 4, signed=True)
        session.run()
        self.assertEqual(memory.read_bit(Address("Y", 0, 0)), 1)
        memory.write(Address("R", 302), 2)
        session.run()
        self.assertEqual(memory.read_bit(Address("Y", 0, 0)), 0)
        self.assertEqual(memory.read_bit(Address("Z", 0, 0)), 1)

    def test_psgnl_maps_eight_ordered_regions_to_output_bits(self):
        source = "SUB 1\nRD X0.0\nSUB 50\nR200\nR240\nWRT Y0.0\nSUB 2\nSUB 64"
        for coordinate, expected in ((-101, 0x80), (-100, 0x80), (-75, 0x40),
                                     (-50, 0x40), (25, 0x10), (200, 0x02), (201, 0x01)):
            with self.subTest(coordinate=coordinate):
                session, memory = session_for(source, (coordinate,))
                session.run()
                self.assertEqual(memory.read(Address("R", 240)), expected)
                self.assertEqual(memory.read_bit(Address("Z", 0, 0)), 0)

    def test_psgnl_invalid_axis_clears_output_and_sets_operation_flag(self):
        source = "SUB 1\nRD X0.0\nSUB 50\nR200\nR240\nWRT Y0.0\nSUB 2\nSUB 64"
        session, memory = session_for(source, (50,), output_seed=0xFF)
        memory.write(Address("R", 200), 2)
        session.run()
        self.assertEqual(memory.read(Address("R", 240)), 0)
        self.assertEqual(memory.read_bit(Address("Z", 0, 0)), 1)

    def test_position_instructions_require_an_explicit_fixture_at_load(self):
        compiled = compile_source("SUB 1\nRD X0.0\nSUB 63\nR100\nWRT Y0.0\nSUB 2\nSUB 64")
        self.assertTrue(compiled.valid, compiled.diagnostics)
        with self.assertRaisesRegex(ValueError, "fixture CNC"):
            RuntimeSession().load(compiled.program, MemoryStore(memory_profile().areas))

    def test_psgn2_extended_multi_path_uses_the_selected_paths_axis_fixture(self):
        source = "SUB 1\nRD X0.0\nSUB 63\nR300\nWRT Y0.0\nSUB 2\nSUB 64"
        fixture = CncFixtureSet(3, ("position",), (), provenance="two-path coordinate fixture",
                                supported_paths=2, path_axis_coordinates=((-10,), (100, 200)))
        session, memory = session_for(source, (), fixture=fixture)
        memory.write(Address("R", 300), 0, 2)
        memory.write(Address("R", 302), 2)
        memory.write(Address("R", 303), 1)
        memory.write(Address("R", 304), 90, 4, signed=True)
        memory.write(Address("R", 308), 110, 4, signed=True)
        session.run()
        self.assertEqual(memory.read_bit(Address("Y", 0, 0)), 1)
        self.assertEqual(memory.read_bit(Address("Z", 0, 0)), 0)

    def test_psgn2_invalid_zero_axis_sets_error_and_clears_w1(self):
        source = "SUB 1\nRD X0.0\nSUB 63\nR300\nWRT Y0.0\nSUB 2\nSUB 64"
        session, memory = session_for(source, (0,))
        memory.write(Address("R", 300), 0, 2)
        memory.write(Address("R", 302), 0)
        memory.write(Address("R", 303), 0)
        memory.write(Address("R", 304), -1, 4, signed=True)
        memory.write(Address("R", 308), 1, 4, signed=True)
        session.run()
        self.assertEqual(memory.read_bit(Address("Y", 0, 0)), 0)
        self.assertEqual(memory.read_bit(Address("Z", 0, 0)), 1)

    def test_psgn2_act_zero_clears_w1_without_updating_operation_flag(self):
        source = "SUB 1\nRD X0.0\nSUB 63\nR100\nWRT Y0.0\nSUB 2\nSUB 64"
        session, memory = session_for(source, (0,))
        session.set_input(Address("X", 0, 0), False)
        memory.write_bit(Address("Z", 0, 0), True)
        session.run()
        self.assertEqual(memory.read_bit(Address("Y", 0, 0)), 0)
        self.assertEqual(memory.read_bit(Address("Z", 0, 0)), 1)

    def test_psgnl_is_rejected_on_a_multi_path_cnc_and_clears_output(self):
        source = "SUB 1\nRD X0.0\nSUB 50\nR200\nR240\nWRT Y0.0\nSUB 2\nSUB 64"
        fixture = CncFixtureSet(4, ("position",), (), provenance="two-path coordinate fixture",
                                supported_paths=2, path_axis_coordinates=((50,), (75,)))
        session, memory = session_for(source, (), output_seed=0xFF, fixture=fixture)
        session.run()
        self.assertEqual(memory.read(Address("R", 240)), 0)
        self.assertEqual(memory.read_bit(Address("Z", 0, 0)), 1)

    def test_psgnl_act_zero_leaves_output_and_operation_flag_unchanged(self):
        source = "SUB 1\nRD X0.0\nSUB 50\nR200\nR240\nWRT Y0.0\nSUB 2\nSUB 64"
        session, memory = session_for(source, (50,), output_seed=0xA5)
        session.set_input(Address("X", 0, 0), False)
        memory.write_bit(Address("Z", 0, 0), True)
        session.run()
        self.assertEqual(memory.read(Address("R", 240)), 0xA5)
        self.assertEqual(memory.read_bit(Address("Z", 0, 0)), 1)


if __name__ == "__main__":
    unittest.main()
