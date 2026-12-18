"""AXCTL/53 fixtures derived from FANUC manual 4.11.5, pp. 503-508."""
import unittest

from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.cnc_fixture import CncFixtureSet, CncResponse
from fls.engine.session import RuntimeSession


SOURCE = "SUB 1\nRD X0.0\nRD.STK X0.1\nSUB 53\n1\nR100\nWRT Y0.0\nSUB 2\nSUB 64"
CONTROL = b"\x00\x01\x00\x00\x00\x00\x00\x00"


def make_session(fixture, source=SOURCE, control=CONTROL):
    compiled = compile_source(source)
    if not compiled.valid:
        raise AssertionError(compiled.diagnostics)
    memory = MemoryStore(memory_profile("B").areas)
    session = RuntimeSession(memory=memory)
    session.load(compiled.program, memory, profile_name="B", cnc_fixtures=fixture)
    memory.write_bytes(Address("R", 100), control)
    return session, memory


class CncAxctlConformanceTests(unittest.TestCase):
    def test_act_zero_does_not_issue_request_or_set_w1(self):
        fixture = CncFixtureSet(1, ("axis-control",), ())
        session, memory = make_session(fixture)
        session.run(1)
        self.assertFalse(memory.read_bit(Address("Y", 0, 0)))
        self.assertFalse(memory.read_bit(Address("G", 142, 6)))

    def test_rst_has_priority_over_act_asserts_eclr_and_cancels_pending(self):
        due = CncResponse(53, 1, CONTROL, b"", 0, 1,
                          "manual-derived axis-control request", effective_cycle=1)
        fixture = CncFixtureSet(2, ("axis-control",), (due,))
        session, memory = make_session(fixture)
        session.set_input(Address("X", 0, 0), False)
        session.set_input(Address("X", 0, 1), True)
        session.run(1)
        self.assertTrue(session.cnc_pending)
        # RST is raised on the next scan while ACT remains on.
        session.set_input(Address("X", 0, 0), True)
        session.run(1)
        self.assertTrue(memory.read_bit(Address("G", 142, 6)))
        self.assertFalse(memory.read_bit(Address("Y", 0, 0)))
        self.assertFalse(session.cnc_pending)

    def test_delayed_success_sets_w1_only_when_fixture_is_due(self):
        response = CncResponse(53, 1, CONTROL, b"", 0, 0,
                               "manual-derived delayed axis-control fixture", effective_cycle=2)
        fixture = CncFixtureSet(3, ("axis-control",), (response,))
        session, memory = make_session(fixture)
        session.set_input(Address("X", 0, 1), True)
        session.run(2)
        self.assertTrue(session.cnc_pending)
        self.assertFalse(memory.read_bit(Address("Y", 0, 0)))
        session.run(1)
        self.assertFalse(session.cnc_pending)
        self.assertTrue(memory.read_bit(Address("Y", 0, 0)))

    def test_reset_on_same_scan_as_act_wins_and_no_fixture_response_is_needed(self):
        fixture = CncFixtureSet(1, ("axis-control",), ())
        session, memory = make_session(fixture)
        session.set_input(Address("X", 0, 0), True)
        session.set_input(Address("X", 0, 1), True)
        session.run(1)
        self.assertTrue(memory.read_bit(Address("G", 142, 6)))
        self.assertFalse(memory.read_bit(Address("Y", 0, 0)))

    def test_error_response_sets_verified_operation_error_bit_and_completes(self):
        response = CncResponse(53, 1, CONTROL, b"", 1, 0,
                               "manual-derived AXCTL operation-error fixture")
        fixture = CncFixtureSet(4, ("axis-control",), (response,))
        session, memory = make_session(fixture)
        session.set_input(Address("X", 0, 1), True)
        session.run(1)
        self.assertTrue(memory.read_bit(Address("R", 9000, 0)))
        self.assertTrue(memory.read_bit(Address("Y", 0, 0)))

    def test_bad_group_and_control_area_fault_before_command_is_written(self):
        no_rst_stack = compile_source(
            "SUB 1\nRD X0.0\nSUB 53\n1\nR100\nWRT Y0.0\nSUB 2\nSUB 64")
        self.assertFalse(no_rst_stack.valid)
        self.assertIn("AXCTL_CONTROL_INPUTS", {item.code for item in no_rst_stack.diagnostics})
        bad_group = SOURCE.replace("\n1\nR100", "\n5\nR100")
        result = compile_source(bad_group)
        self.assertFalse(result.valid)
        self.assertIn("SUB_OPERANDS", {item.code for item in result.diagnostics})
        fixture = CncFixtureSet(1, ("axis-control",), ())
        compiled = compile_source(SOURCE.replace("R100", "R7998"))
        self.assertTrue(compiled.valid, compiled.diagnostics)
        memory = MemoryStore(memory_profile("B").areas)
        session = RuntimeSession(memory=memory)
        session.load(compiled.program, memory, profile_name="B", cnc_fixtures=fixture)
        session.set_input(Address("X", 0, 1), True)
        with self.assertRaises(ValueError):
            session.run(1)
        self.assertEqual(memory.snapshot_bytes("G", 142, 1), b"\x00")

    def test_command_code_not_in_chapter_four_table_is_rejected(self):
        fixture = CncFixtureSet(1, ("axis-control",), ())
        invalid = b"\x00\xff" + bytes(6)
        session, memory = make_session(fixture, control=invalid)
        session.set_input(Address("X", 0, 1), True)
        with self.assertRaisesRegex(ValueError, "not listed in manual 4.11.5"):
            session.run(1)
        self.assertFalse(memory.read_bit(Address("Y", 0, 0)))

    def test_stop_cancels_pending_axis_request(self):
        response = CncResponse(53, 1, CONTROL, b"", 0, 0,
                               "manual-derived cancel fixture", effective_cycle=4)
        fixture = CncFixtureSet(5, ("axis-control",), (response,))
        session, memory = make_session(fixture)
        session.set_input(Address("X", 0, 1), True)
        session.run(1)
        self.assertTrue(session.cnc_pending)
        session.stop()
        self.assertFalse(session.cnc_pending)
        self.assertFalse(memory.read_bit(Address("Y", 0, 0)))

    def test_manual_group_number_mapping_covers_forty_groups(self):
        response = CncResponse(53, 9004, CONTROL, b"", 0, 0,
                               "manual-derived path 10 fixture")
        fixture = CncFixtureSet(6, ("axis-control",), (response,), supported_paths=10)
        source = SOURCE.replace("\n1\nR100", "\n9004\nR100")
        session, memory = make_session(fixture, source)
        session.set_input(Address("X", 0, 1), True)
        session.run(1)
        self.assertTrue(memory.read_bit(Address("Y", 0, 0)))

    def test_axctl_control_block_exactly_fits_last_R_byte(self):
        response = CncResponse(53, 1, CONTROL, b"", 0, 0,
                               "manual 4.11.5 eight-byte control block at memory boundary")
        fixture = CncFixtureSet(7, ("axis-control",), (response,), supported_paths=10)
        source = SOURCE.replace("R100", "R9492")
        compiled = compile_source(source)
        self.assertTrue(compiled.valid, compiled.diagnostics)
        memory = MemoryStore(memory_profile("B").areas)
        session = RuntimeSession(memory=memory)
        session.load(compiled.program, memory, profile_name="B", cnc_fixtures=fixture)
        memory.write_bytes(Address("R", 9492), CONTROL)
        session.set_input(Address("X", 0, 1), True)
        session.run(1)
        self.assertEqual(memory.snapshot_bytes("R", 9492, 8), CONTROL)
        self.assertTrue(memory.read_bit(Address("Y", 0, 0)))


if __name__ == "__main__":
    unittest.main()
